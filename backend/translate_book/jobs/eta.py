from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class EtaEstimate:
    seconds: int | None
    confidence: str


def estimate_remaining(
    mode: bool,
    chunks_remaining: int,
    recent_durations: Sequence[float],
    historical_duration: float | None,
    historical_samples: int = 0,
) -> EtaEstimate:
    if chunks_remaining <= 0:
        return EtaEstimate(0, "high")

    durations = [max(0.1, float(value)) for value in recent_durations if value > 0]
    if durations:
        smoothed = durations[0]
        for duration in durations[1:]:
            smoothed = 0.3 * duration + 0.7 * smoothed
        confidence = "high" if len(durations) >= 10 else "medium" if len(durations) >= 3 else "low"
        return EtaEstimate(max(1, round(smoothed * chunks_remaining)), confidence)

    if historical_duration is not None and historical_duration > 0:
        confidence = "high" if historical_samples >= 30 else "medium" if historical_samples >= 8 else "low"
        return EtaEstimate(max(1, round(historical_duration * chunks_remaining)), confidence)

    # Cold-start seed from the previous per-character rates, applied per pipeline chunk.
    translate_seconds_per_chunk = 1000 / 165
    seed = translate_seconds_per_chunk + (1000 / 21.66 if mode else 0)
    return EtaEstimate(max(1, round(seed * chunks_remaining)), "low")
