from __future__ import annotations

from statistics import mean

from app.continuity.service import ContinuityService
from app.models.episode import EpisodeIdea, EpisodeVariant
from app.models.project import ContentProject
from app.story_engine.originality import OriginalityGuardrailService

JARGON_WORDS = {
    "llm",
    "token",
    "benchmark",
    "inference",
    "context window",
    "rag",
    "agentic",
}

HOOK_BASELINES = {
    "cold_open_shock": 0.86,
    "confessional_bomb": 0.78,
    "status_flip": 0.82,
    "absurd_reveal": 0.75,
    "escalating_argument": 0.8,
}

CONFLICT_BASELINES = {
    "status_clash": 0.84,
    "humiliation": 0.9,
    "misunderstanding": 0.72,
    "betrayal": 0.85,
    "sabotage": 0.83,
    "romantic_fallout": 0.76,
    "alliance_shift": 0.8,
    "insecurity_spiral": 0.7,
}


class ScoreService:
    def __init__(
        self,
        originality_guard: OriginalityGuardrailService,
        continuity_service: ContinuityService,
    ) -> None:
        self.originality_guard = originality_guard
        self.continuity_service = continuity_service

    def score_idea(self, project: ContentProject, idea: EpisodeIdea) -> dict[str, float]:
        jargon_hits = sum(1 for word in JARGON_WORDS if word in idea.premise.lower() or word in idea.hook.lower())
        clarity = max(0.35, 0.95 - 0.1 * jargon_hits)
        hook_strength = HOOK_BASELINES[idea.hook_style.value]
        meme_potential = min(
            0.96,
            0.58
            + (0.14 if idea.conflict_type.value in {"humiliation", "status_clash", "betrayal"} else 0.0)
            + (0.08 if idea.tone_mode.value == "chaotic" else 0.0),
        )
        conflict_intensity = min(0.98, CONFLICT_BASELINES[idea.conflict_type.value] + (idea.cliffhanger_intensity / 40))
        retention_potential = mean(
            [
                hook_strength,
                conflict_intensity,
                0.88 if idea.duration_band.value == "ultra_short" else 0.8 if idea.duration_band.value == "short_story" else 0.74,
            ]
        )
        originality = self.originality_guard.screen(project, idea.title, idea.premise, idea.hook).score
        relationship_fit = self._project_fit(project, idea.character_ids)
        rotation_penalty = self.continuity_service.rotation_penalty(project.show_bible, idea.character_ids) if project.show_bible else 0.0
        character_fit = max(0.3, relationship_fit - (rotation_penalty * 0.2))
        total = mean(
            [
                hook_strength,
                clarity,
                meme_potential,
                conflict_intensity,
                retention_potential,
                originality,
                character_fit,
            ]
        )
        return {
            "hook_strength": round(hook_strength, 3),
            "mainstream_clarity": round(clarity, 3),
            "meme_potential": round(meme_potential, 3),
            "conflict_intensity": round(conflict_intensity, 3),
            "retention_potential": round(retention_potential, 3),
            "originality": round(originality, 3),
            "character_fit": round(character_fit, 3),
            "total": round(total, 3),
        }

    def score_variant(self, project: ContentProject, idea: EpisodeIdea, variant: EpisodeVariant) -> dict[str, float]:
        proxy_idea = idea.model_copy(
            update={
                "format_type": variant.format_type,
                "narrator_mode": variant.narrator_mode,
                "tone_mode": variant.tone_mode,
                "duration_band": variant.duration_band,
                "hook_style": variant.hook_style,
                "visual_pipeline": variant.visual_pipeline,
            }
        )
        scores = self.score_idea(project, proxy_idea)
        scores["visual_bonus"] = round(
            0.05 if variant.visual_mode.value == "balanced" else 0.03 if variant.visual_mode.value == "cheap" else 0.07,
            3,
        )
        scores["total"] = round(min(0.999, scores["total"] + scores["visual_bonus"]), 3)
        return scores

    def _project_fit(self, project: ContentProject, character_ids: list[str]) -> float:
        if not project.show_bible:
            mode_bonus = {
                "faceless_commentary": 0.72,
                "explainer_storytelling": 0.74,
                "meme_sketch": 0.76,
                "host_persona_ugc": 0.78,
                "custom_shorts": 0.77,
                "auto_ai_shorts": 0.79,
                "clip_remix_reaction": 0.71,
            }
            return mode_bonus.get(project.content_mode.value, 0.68)

        show = project.show_bible
        selected = {character.character_id: character for character in show.cast if character.character_id in character_ids}
        if len(selected) < 2:
            return 0.35

        links = []
        for character in selected.values():
            for relationship in character.relationships:
                if relationship.target_character_id in selected:
                    links.append(relationship.tension_level / 10)
        return 0.55 + (mean(links) * 0.4 if links else 0.15)
