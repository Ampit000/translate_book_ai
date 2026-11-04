from __future__ import annotations

import os
import posixpath
import shutil
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


MIMETYPE_VALUE = b"application/epub+zip"
HTML_MEDIA_TYPES = {"application/xhtml+xml", "text/html"}


class EpubError(ValueError):
    """The uploaded archive is not a processable EPUB package."""


@dataclass(frozen=True)
class EpubMetadata:
    opf_path: str
    spine_paths: tuple[str, ...]
    member_paths: tuple[str, ...]


def inspect_epub(path: Path) -> EpubMetadata:
    if not path.is_file() or not zipfile.is_zipfile(path):
        raise EpubError("Файл не является ZIP-контейнером EPUB.")

    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = [info.filename for info in infos]
            if len(names) != len(set(names)):
                raise EpubError("В EPUB есть повторяющиеся имена файлов.")
            invalid_member = next((name for name in names if not _safe_member_path(name)), None)
            if invalid_member is not None:
                raise EpubError("В EPUB обнаружен небезопасный путь файла.")
            if any(stat.S_ISLNK(info.external_attr >> 16) for info in infos):
                raise EpubError("EPUB с символическими ссылками не поддерживается.")
            corrupt_member = archive.testzip()
            if corrupt_member is not None:
                raise EpubError(f"Архив повреждён: {corrupt_member}")
            try:
                mimetype = archive.read("mimetype")
            except KeyError as exc:
                raise EpubError("В EPUB отсутствует обязательный файл mimetype.") from exc
            if mimetype != MIMETYPE_VALUE:
                raise EpubError("Файл mimetype содержит неверный тип EPUB.")

            container_root = ElementTree.fromstring(archive.read("META-INF/container.xml"))
            rootfile = next(
                (
                    node.attrib.get("full-path")
                    for node in container_root.iter()
                    if _local_name(node.tag) == "rootfile" and node.attrib.get("full-path")
                ),
                None,
            )
            if not rootfile:
                raise EpubError("В META-INF/container.xml не указан OPF-файл книги.")
            opf_path = _normalized_member_path(rootfile)
            opf_root = ElementTree.fromstring(archive.read(opf_path))

            manifest: dict[str, tuple[str, str]] = {}
            for item in opf_root.iter():
                if _local_name(item.tag) != "item":
                    continue
                item_id, href = item.attrib.get("id"), item.attrib.get("href")
                if not item_id or not href:
                    continue
                item_path = _resolve_href(opf_path, href)
                manifest[item_id] = (item_path, item.attrib.get("media-type", ""))

            spine_paths: list[str] = []
            for itemref in opf_root.iter():
                if _local_name(itemref.tag) != "itemref":
                    continue
                item = manifest.get(itemref.attrib.get("idref", ""))
                if item is None:
                    raise EpubError("В EPUB есть ссылка spine на отсутствующий manifest-элемент.")
                item_path, media_type = item
                if media_type in HTML_MEDIA_TYPES or item_path.lower().endswith((".html", ".htm", ".xhtml")):
                    if item_path not in names:
                        raise EpubError(f"В EPUB отсутствует глава из spine: {item_path}")
                    if item_path not in spine_paths:
                        spine_paths.append(item_path)

            if not spine_paths:
                raise EpubError("В EPUB не найдено HTML/XHTML-содержимое книги.")
            return EpubMetadata(opf_path, tuple(spine_paths), tuple(names))
    except EpubError:
        raise
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, OSError) as exc:
        raise EpubError("Не удалось прочитать структуру EPUB. Проверьте файл и попробуйте снова.") from exc


def extract_epub(source: Path, original_dir: Path) -> EpubMetadata:
    metadata = inspect_epub(source)
    original_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as archive:
        for info in archive.infolist():
            member = PurePosixPath(info.filename)
            destination = original_dir.joinpath(*member.parts)
            if info.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise EpubError("EPUB с символическими ссылками не поддерживается.")
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info, "r") as source_file, destination.open("wb") as target_file:
                shutil.copyfileobj(source_file, target_file)
    return metadata


def create_working_copy(original_dir: Path, working_dir: Path) -> None:
    if working_dir.exists():
        raise FileExistsError(f"Рабочая папка уже существует: {working_dir}")
    shutil.copytree(original_dir, working_dir)


def restore_incomplete_files(
    original_dir: Path,
    working_dir: Path,
    metadata: EpubMetadata,
    completed_files: set[str],
) -> None:
    """Restore every uncheckpointed spine file before resuming a job."""
    for relative_path in metadata.spine_paths:
        if relative_path in completed_files:
            continue
        source = original_dir.joinpath(*PurePosixPath(relative_path).parts)
        destination = working_dir.joinpath(*PurePosixPath(relative_path).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def build_epub(working_dir: Path, output_path: Path) -> None:
    mimetype_path = working_dir / "mimetype"
    if not mimetype_path.is_file() or mimetype_path.read_bytes() != MIMETYPE_VALUE:
        raise EpubError("Рабочая копия EPUB не содержит корректный mimetype.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    try:
        with zipfile.ZipFile(temporary_path, "w") as archive:
            archive.write(mimetype_path, "mimetype", compress_type=zipfile.ZIP_STORED)
            for file_path in sorted(path for path in working_dir.rglob("*") if path.is_file() and path != mimetype_path):
                arcname = file_path.relative_to(working_dir).as_posix()
                archive.write(file_path, arcname, compress_type=zipfile.ZIP_DEFLATED)
        os.replace(temporary_path, output_path)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def _safe_member_path(name: str) -> bool:
    if not name or "\\" in name or name.startswith("/"):
        return False
    path = PurePosixPath(name)
    return not any(part in ("..", "") for part in path.parts) and not (path.parts and ":" in path.parts[0])


def _normalized_member_path(name: str) -> str:
    if not _safe_member_path(name):
        raise EpubError("В EPUB обнаружен небезопасный путь к OPF-файлу.")
    return posixpath.normpath(name)


def _resolve_href(opf_path: str, href: str) -> str:
    decoded_path = unquote(urlsplit(href).path)
    if not decoded_path:
        raise EpubError("В manifest EPUB обнаружена пустая ссылка.")
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(opf_path), decoded_path))
    if resolved == ".." or resolved.startswith("../") or resolved.startswith("/"):
        raise EpubError("В manifest EPUB обнаружена ссылка за пределы книги.")
    return _normalized_member_path(resolved)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]
