# EPUB Translator

Веб-приложение для перевода книг EPUB. Vue-интерфейс отправляет книгу в API; отдельный worker переводит её через локальную модель llama.cpp. PostgreSQL хранит состояние и прогресс задач.

## Структура проекта

- `backend/` — FastAPI, worker, CLI и Python-пакет `translate_book`.
- `frontend/` — приложение Vue 3 и Vite.
- `docker-compose.yaml` — PostgreSQL, llama.cpp, API и worker.
- `docs/epub-ui-operations.md` — подробности о хранении, восстановлении и очистке задач.

## Требования

- Docker Engine с Docker Compose plugin.
- NVIDIA GPU и NVIDIA Container Toolkit для сервиса llama.cpp, настроенного на CUDA.
- Файл модели `Gemma-4-E4B-Uncensored-HauhauCS-Aggressive-Q6_K_P.gguf` в каталоге `llama.cpp/`.
- Node.js и npm для запуска Vue-интерфейса.

Сервис модели загружает файл из `./llama.cpp` в контейнер. Docker Compose не скачивает модель автоматически.

## Настройка

В корне проекта должен быть файл `.env`. Если его ещё нет, скопируйте шаблон:

```bash
cp .env.example .env
```

Задайте `POSTGRES_PASSWORD` и при необходимости измените порты, размер загрузки и срок хранения файлов задач. Локальный `.env` не должен попадать в Git.

## Запуск backend в Docker

Из корня проекта выполните:

```bash
docker compose up -d --build db llama-server api worker
```

Команда соберёт backend-образ и запустит PostgreSQL, модель, API и worker. API доступен по адресу [http://localhost:8000](http://localhost:8000), проверка состояния — [http://localhost:8000/api/health](http://localhost:8000/api/health).

Посмотреть состояние контейнеров и журналы:

```bash
docker compose ps
docker compose logs -f api worker llama-server
```

Чтобы запустить только API и worker вместе с PostgreSQL, используйте:

```bash
docker compose up -d --build db api worker
```

Без `llama-server` worker будет ждать модель, прежде чем начать перевод.

Остановить сервисы:

```bash
docker compose down
```

Задачи и EPUB-файлы хранятся в Docker-томах PostgreSQL и `translation_jobs`. Обычный `docker compose down` сохраняет эти тома. Не добавляйте `-v`, если нужно сохранить базу и файлы.

## Запуск frontend

В отдельном терминале:

```bash
cd frontend
npm install
npm run dev
```

Откройте [http://localhost:5173](http://localhost:5173). Vite проксирует API-запросы на `http://localhost:8000`. Активная задача восстанавливается из `localStorage`, поэтому можно вернуться к проверке прогресса после закрытия вкладки или браузера.

## Обработка EPUB

- Загрузка по умолчанию ограничена 500 МиБ; измените `MAX_EPUB_UPLOAD_BYTES` в `.env`, чтобы задать другой лимит в байтах.
- Для каждой задачи можно включить валидацию переведённого текста.
- Worker обрабатывает одну задачу за раз и сохраняет контрольную точку после завершения HTML/XHTML-файла. После перезапуска незаконченный файл восстанавливается из исходного EPUB.
- Готовый EPUB упаковывается с `mimetype` в первой позиции ZIP-архива без сжатия.
- Файлы завершённых и неудачных задач удаляются через 30 дней. Измените `JOB_RETENTION_DAYS`, чтобы задать другой срок; записи статуса остаются в PostgreSQL.

## Основные настройки `.env`

| Переменная | Назначение | Значение шаблона |
| --- | --- | --- |
| `POSTGRES_USER` | Пользователь PostgreSQL | `myuser` |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL | `change-me` |
| `POSTGRES_DB` | Имя базы данных | `mydatabase` |
| `API_PORT` | Порт API на хосте | `8000` |
| `MAX_EPUB_UPLOAD_BYTES` | Максимальный размер загрузки в байтах | `524288000` |
| `JOB_POLL_INTERVAL_SECONDS` | Интервал опроса очереди worker | `2` |
| `JOB_RETENTION_DAYS` | Срок хранения файлов задач | `30` |

