from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Sequence

from app.models.episode import DialogueLine, Episode, ShotPlan


@dataclass(frozen=True)
class CaptionSource:
    order: int
    text: str
    speaker_name: str | None = None
    beat_id: str | None = None
    kind: str = "dialogue"

    def normalized_text(self) -> str:
        return " ".join(self.text.split())


@dataclass(frozen=True)
class ShotWindow:
    shot_id: str
    order: int
    beat_id: str | None
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    setting: str
    camera: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class CaptionWindow:
    order: int
    text: str
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    speaker_name: str | None = None
    beat_id: str | None = None
    shot_id: str | None = None
    shot_order: int | None = None
    kind: str = "dialogue"
    weight: float = 1.0

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class CaptionTimeline:
    total_duration_seconds: float
    shot_windows: list[ShotWindow]
    caption_windows: list[CaptionWindow]
    fallback_used: bool
    source_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "total_duration_seconds": self.total_duration_seconds,
            "shot_windows": [window.to_dict() for window in self.shot_windows],
            "caption_windows": [window.to_dict() for window in self.caption_windows],
            "fallback_used": self.fallback_used,
            "source_count": self.source_count,
        }


def build_caption_timeline(
    episode: Episode,
    *,
    voice_duration_seconds: float | None = None,
    subtitle_lines: Sequence[str] | None = None,
) -> CaptionTimeline:
    if subtitle_lines is None:
        subtitle_lines = episode.subtitle_lines
    shot_windows = build_shot_windows(episode.shot_plan, voice_duration_seconds=voice_duration_seconds)
    sources = collect_caption_sources(episode, subtitle_lines=subtitle_lines)
    if not sources:
        sources = [
            CaptionSource(
                order=1,
                text=episode.hook or episode.title,
                speaker_name=episode.title,
                kind="fallback",
            )
        ]

    total_duration = shot_windows[-1].end_seconds if shot_windows else estimate_total_duration(
        episode.shot_plan,
        voice_duration_seconds=voice_duration_seconds,
        caption_count=len(sources),
    )
    caption_windows = distribute_caption_windows(sources, shot_windows, total_duration)
    return CaptionTimeline(
        total_duration_seconds=total_duration,
        shot_windows=shot_windows,
        caption_windows=caption_windows,
        fallback_used=not bool(episode.dialogue or episode.optional_narrator_track or subtitle_lines),
        source_count=len(sources),
    )


def collect_caption_sources(
    episode: Episode,
    *,
    subtitle_lines: Sequence[str] | None = None,
) -> list[CaptionSource]:
    sources: list[CaptionSource] = []
    ordered_dialogue = sorted(
        enumerate(episode.dialogue, start=1),
        key=lambda item: (
            shot_sort_key(item[1].beat_id, episode.shot_plan),
            item[0],
        ),
    )
    for order, line in ordered_dialogue:
        sources.append(
            CaptionSource(
                order=order,
                text=line.text,
                speaker_name=line.speaker_name,
                beat_id=line.beat_id,
                kind="dialogue",
            )
        )

    narrator_offset = len(sources)
    for index, line in enumerate(episode.optional_narrator_track, start=1):
        sources.append(
            CaptionSource(
                order=narrator_offset + index,
                text=line,
                speaker_name="Narrator",
                kind="narrator",
            )
        )

    if subtitle_lines and not sources:
        for index, line in enumerate(subtitle_lines, start=1):
            sources.append(
                CaptionSource(
                    order=index,
                    text=line,
                    speaker_name=None,
                    kind="subtitle",
                )
            )

    if subtitle_lines and sources and len(subtitle_lines) == len(sources):
        return [
            CaptionSource(
                order=index,
                text=subtitle_lines[index - 1],
                speaker_name=source.speaker_name,
                beat_id=source.beat_id,
                kind=source.kind,
            )
            for index, source in enumerate(sources, start=1)
        ]

    if subtitle_lines and sources and len(subtitle_lines) != len(sources):
        aligned = []
        for index, line in enumerate(subtitle_lines, start=1):
            aligned.append(
                CaptionSource(
                    order=index,
                    text=line,
                    speaker_name=sources[index - 1].speaker_name if index - 1 < len(sources) else None,
                    beat_id=sources[index - 1].beat_id if index - 1 < len(sources) else None,
                    kind=sources[index - 1].kind if index - 1 < len(sources) else "subtitle",
                )
            )
        return aligned

    return sources


def build_shot_windows(
    shot_plan: Sequence[ShotPlan],
    *,
    voice_duration_seconds: float | None = None,
) -> list[ShotWindow]:
    total_duration = estimate_total_duration(shot_plan, voice_duration_seconds=voice_duration_seconds)
    if not shot_plan:
        return []

    durations = _normalize_shot_durations(shot_plan, total_duration)
    windows: list[ShotWindow] = []
    current_start = 0.0
    for shot, duration in zip(shot_plan, durations, strict=True):
        start = round(current_start, 3)
        current_start += duration
        end = round(current_start, 3)
        windows.append(
            ShotWindow(
                shot_id=shot.shot_id,
                order=shot.order,
                beat_id=shot.beat_id,
                start_seconds=start,
                end_seconds=end,
                duration_seconds=round(duration, 3),
                setting=shot.setting,
                camera=shot.camera,
            )
        )
    if windows:
        correction = round(total_duration - windows[-1].end_seconds, 3)
        if correction:
            last = windows[-1]
            windows[-1] = ShotWindow(
                shot_id=last.shot_id,
                order=last.order,
                beat_id=last.beat_id,
                start_seconds=last.start_seconds,
                end_seconds=round(last.end_seconds + correction, 3),
                duration_seconds=round(last.duration_seconds + correction, 3),
                setting=last.setting,
                camera=last.camera,
            )
    return windows


def distribute_caption_windows(
    sources: Sequence[CaptionSource],
    shot_windows: Sequence[ShotWindow],
    total_duration_seconds: float,
) -> list[CaptionWindow]:
    if not sources:
        return []

    weights = [_caption_weight(source) for source in sources]
    total_weight = sum(weights)
    durations = _allocate_durations(weights, total_duration_seconds)
    caption_windows: list[CaptionWindow] = []
    current_start = 0.0

    for index, (source, duration, weight) in enumerate(zip(sources, durations, weights, strict=True), start=1):
        start = round(current_start, 3)
        current_start += duration
        end = round(current_start, 3)
        shot_window = _shot_for_midpoint(shot_windows, midpoint=(start + end) / 2.0)
        caption_windows.append(
            CaptionWindow(
                order=index,
                text=source.normalized_text(),
                start_seconds=start,
                end_seconds=end,
                duration_seconds=round(duration, 3),
                speaker_name=source.speaker_name,
                beat_id=source.beat_id,
                shot_id=shot_window.shot_id if shot_window else None,
                shot_order=shot_window.order if shot_window else None,
                kind=source.kind,
                weight=round(weight / total_weight if total_weight else 1.0, 4),
            )
        )

    if caption_windows:
        correction = round(total_duration_seconds - caption_windows[-1].end_seconds, 3)
        if correction:
            last = caption_windows[-1]
            caption_windows[-1] = CaptionWindow(
                order=last.order,
                text=last.text,
                start_seconds=last.start_seconds,
                end_seconds=round(last.end_seconds + correction, 3),
                duration_seconds=round(last.duration_seconds + correction, 3),
                speaker_name=last.speaker_name,
                beat_id=last.beat_id,
                shot_id=last.shot_id,
                shot_order=last.shot_order,
                kind=last.kind,
                weight=last.weight,
            )
    return caption_windows


def estimate_total_duration(
    shot_plan: Sequence[ShotPlan],
    *,
    voice_duration_seconds: float | None = None,
    caption_count: int | None = None,
) -> float:
    if voice_duration_seconds and voice_duration_seconds > 0:
        return round(float(voice_duration_seconds), 3)
    if shot_plan:
        return round(sum(max(shot.estimated_duration_seconds, 0.1) for shot in shot_plan), 3)
    fallback_count = caption_count or 1
    return round(max(fallback_count * 2.0, 2.0), 3)


def _normalize_shot_durations(shot_plan: Sequence[ShotPlan], total_duration_seconds: float) -> list[float]:
    raw_durations = [max(shot.estimated_duration_seconds, 0.1) for shot in shot_plan]
    raw_total = sum(raw_durations)
    if raw_total <= 0:
        equal = total_duration_seconds / max(len(shot_plan), 1)
        return [equal for _ in shot_plan]
    scale = total_duration_seconds / raw_total
    durations = [max(round(duration * scale, 3), 0.1) for duration in raw_durations]
    correction = round(total_duration_seconds - sum(durations), 3)
    if durations:
        durations[-1] = round(durations[-1] + correction, 3)
    return durations


def _allocate_durations(weights: Sequence[float], total_duration_seconds: float) -> list[float]:
    total_weight = sum(weights)
    if total_weight <= 0:
        equal = total_duration_seconds / max(len(weights), 1)
        return [round(equal, 3) for _ in weights]

    min_duration = 0.8 if total_duration_seconds >= 4.0 else 0.5
    provisional = [max(total_duration_seconds * (weight / total_weight), min_duration) for weight in weights]
    provisional_total = sum(provisional)
    if provisional_total == 0:
        equal = total_duration_seconds / max(len(weights), 1)
        return [round(equal, 3) for _ in weights]

    scaled = [duration * (total_duration_seconds / provisional_total) for duration in provisional]
    rounded = [round(duration, 3) for duration in scaled]
    correction = round(total_duration_seconds - sum(rounded), 3)
    if rounded:
        rounded[-1] = round(rounded[-1] + correction, 3)
    return rounded


def _caption_weight(source: CaptionSource) -> float:
    text = source.normalized_text()
    token_count = max(len(text.split()), 1)
    punctuation_bonus = 0.0
    punctuation_bonus += 0.2 if "?" in text else 0.0
    punctuation_bonus += 0.2 if "!" in text else 0.0
    punctuation_bonus += 0.1 if "," in text else 0.0
    punctuation_bonus += 0.15 if source.kind == "narrator" else 0.0
    return round(token_count * 0.9 + punctuation_bonus, 3)


def _shot_for_midpoint(shot_windows: Sequence[ShotWindow], *, midpoint: float) -> ShotWindow | None:
    for shot_window in shot_windows:
        if shot_window.start_seconds <= midpoint <= shot_window.end_seconds:
            return shot_window
    if shot_windows:
        return shot_windows[-1]
    return None


def shot_sort_key(beat_id: str | None, shot_plan: Sequence[ShotPlan]) -> tuple[int, str]:
    if beat_id is None:
        return (len(shot_plan) + 1, "")
    for index, shot in enumerate(shot_plan):
        if shot.beat_id == beat_id:
            return (index, shot.shot_id)
    return (len(shot_plan) + 1, beat_id)
