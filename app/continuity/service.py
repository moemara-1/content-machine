from __future__ import annotations

from collections import Counter

from app.models.episode import Episode, EpisodeIdea
from app.models.project import ContentProject
from app.models.show import Character, ShowBible


class ContinuityService:
    def choose_characters(self, show: ShowBible, desired_count: int = 3) -> list[Character]:
        recent_ids: list[str] = show.continuity_state.get("recent_character_ids", [])
        recency_rank = {character_id: index for index, character_id in enumerate(recent_ids)}
        sorted_cast = sorted(show.cast, key=lambda item: recency_rank.get(item.character_id, -1))
        return sorted_cast[:desired_count]

    def rotation_penalty(self, show: ShowBible, character_ids: list[str]) -> float:
        recent_ids = set(show.continuity_state.get("recent_character_ids", [])[:4])
        overlaps = len(recent_ids.intersection(character_ids))
        return overlaps / max(len(character_ids), 1)

    def register_idea(self, show: ShowBible, idea: EpisodeIdea) -> ShowBible:
        recent_character_ids = [*idea.character_ids, *show.continuity_state.get("recent_character_ids", [])]
        recent_conflicts = [idea.conflict_type.value, *show.continuity_state.get("recent_conflict_types", [])]
        recent_formats = [idea.format_type, *show.continuity_state.get("recent_format_types", [])]
        show.continuity_state["recent_character_ids"] = recent_character_ids[:8]
        show.continuity_state["recent_conflict_types"] = recent_conflicts[:8]
        show.continuity_state["recent_format_types"] = recent_formats[:8]
        return show

    def register_episode(self, show: ShowBible, episode: Episode) -> ShowBible:
        self.register_idea(
            show,
            EpisodeIdea(
                project_id=episode.project_id,
                content_mode=episode.content_mode,
                title=episode.title,
                premise=episode.premise,
                hook=episode.hook,
                format_wrapper_id=episode.format_wrapper_id,
                format_type=episode.format_type,
                character_ids=episode.character_ids,
                conflict_type=episode.conflict_type,
                narrator_mode=episode.narrator_mode,
                tone_mode=episode.tone_mode,
                duration_band=episode.duration_band,
                hook_style=episode.hook_style,
                visual_pipeline=episode.visual_pipeline,
                cliffhanger_intensity=episode.cliffhanger_intensity,
                originality_notes=[],
            ),
        )
        feud_heat = Counter(show.continuity_state.get("feud_heat", {}))
        for character_id in episode.character_ids:
            feud_heat[character_id] += 1
        show.continuity_state["feud_heat"] = dict(feud_heat)
        show.continuity_state.setdefault("open_loops", []).append(
            f"{episode.title}: unresolved social fallout around {episode.conflict_type.value}"
        )
        show.continuity_state["open_loops"] = show.continuity_state["open_loops"][-10:]
        return show

    def register_project_episode(self, project: ContentProject, episode: Episode) -> ContentProject:
        if project.show_bible:
            updated = self.register_episode(project.show_bible, episode)
            project.config.show_bible = updated
        return project
