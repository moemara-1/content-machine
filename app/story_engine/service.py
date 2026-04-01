from __future__ import annotations

from statistics import mean

from app.continuity.service import ContinuityService
from app.models.common import ContentMode, DurationBand, VisualMode, VisualStyle
from app.models.episode import DialogueLine, Episode, EpisodeBeat, EpisodeIdea, ShotPlan
from app.models.project import ContentProject
from app.providers.base import ScriptGenerationProvider
from app.scoring.service import ScoreService
from app.story_engine.generators import GENERATOR_BY_MODE
from app.story_engine.originality import OriginalityGuardrailService


class StoryEngineService:
    def __init__(
        self,
        continuity_service: ContinuityService,
        score_service: ScoreService,
        originality_guard: OriginalityGuardrailService,
        script_provider: ScriptGenerationProvider,
    ) -> None:
        self.continuity_service = continuity_service
        self.score_service = score_service
        self.originality_guard = originality_guard
        self.script_provider = script_provider
        self.generators = {
            content_mode: generator_cls(continuity_service)
            for content_mode, generator_cls in GENERATOR_BY_MODE.items()
        }

    def generate_episode_ideas(
        self,
        project: ContentProject,
        *,
        count: int,
        format_types: list[str] | None = None,
        narrator_modes: list[str] | None = None,
        tone_modes: list[str] | None = None,
        duration_bands: list[str] | None = None,
        hook_styles: list[str] | None = None,
    ) -> list[EpisodeIdea]:
        generator = self.generators[project.content_mode]
        ideas = generator.generate_ideas(
            project,
            count=count,
            format_types=format_types,
            narrator_modes=narrator_modes,
            tone_modes=tone_modes,
            duration_bands=duration_bands,
            hook_styles=hook_styles,
        )
        for idea in ideas:
            rewritten = self.script_provider.generate_idea_text(project, idea, {"candidate_count": count})
            idea.title = rewritten.get("title", idea.title)
            idea.premise = rewritten.get("premise", idea.premise)
            idea.hook = rewritten.get("hook", idea.hook)
            report = self.originality_guard.screen(project, idea.title, idea.premise, idea.hook)
            idea.originality_notes = report.notes
            idea.score_breakdown = self.score_service.score_idea(project, idea)
        ideas.sort(key=lambda item: item.score_breakdown.get("total", 0.0), reverse=True)
        return ideas

    def create_episode(
        self,
        project: ContentProject,
        idea: EpisodeIdea,
        *,
        visual_mode: VisualMode = VisualMode.CHEAP,
        visual_style: VisualStyle = VisualStyle.GLOSSY_STYLIZED,
        variant_id: str | None = None,
    ) -> Episode:
        generator = self.generators[project.content_mode]
        characters = []
        if project.show_bible:
            characters = [character for character in project.show_bible.cast if character.character_id in idea.character_ids]
        beats = self._build_beats(project, idea)
        fallback_cta = generator.build_cta(project, idea)
        fallback_hashtags = generator.build_hashtags(project, idea)
        provider_output = self.script_provider.generate_script(
            project,
            idea,
            {
                "characters": characters,
                "beat_count": len(beats),
                "visual_mode": visual_mode.value,
                "visual_style": visual_style.value,
                "visual_pipeline": idea.visual_pipeline.value,
                "fallback_cta": fallback_cta,
                "fallback_hashtags": fallback_hashtags,
            },
        )
        dialogue_lines = self._build_dialogue(project, characters, beats, provider_output.get("dialogue_lines", []))
        narrator_lines = provider_output.get("narrator_lines", []) if idea.narrator_mode.value == "narrator_led" else []
        shot_plan = self._build_shot_plan(project, idea, beats, visual_style)
        fallback_subtitles = [line.text for line in dialogue_lines] + narrator_lines
        subtitle_lines = provider_output.get("subtitle_lines", fallback_subtitles) or fallback_subtitles
        script = self._compile_script(idea, beats, dialogue_lines, narrator_lines)
        report = self.originality_guard.screen(project, idea.title, idea.premise, idea.hook, script)
        if report.blocked:
            raise ValueError(f"Episode blocked by originality guardrails: {report.notes}")

        return Episode(
            project_id=project.project_id,
            content_mode=project.content_mode,
            source_idea_id=idea.idea_id,
            source_variant_id=variant_id,
            title=idea.title,
            premise=idea.premise,
            hook=idea.hook,
            format_wrapper_id=idea.format_wrapper_id,
            format_type=idea.format_type,
            narrator_mode=idea.narrator_mode,
            tone_mode=idea.tone_mode,
            duration_band=idea.duration_band,
            visual_mode=visual_mode,
            visual_style=visual_style,
            visual_pipeline=idea.visual_pipeline,
            hook_style=idea.hook_style,
            cliffhanger_intensity=idea.cliffhanger_intensity,
            script=script,
            dialogue=dialogue_lines,
            optional_narrator_track=narrator_lines,
            beats=beats,
            shot_plan=shot_plan,
            animation_notes=provider_output.get("animation_notes", []) + generator.shot_notes(project, idea),
            subtitle_lines=subtitle_lines,
            cta=provider_output.get("cta", fallback_cta) or fallback_cta,
            hashtags=provider_output.get("hashtags", fallback_hashtags) or fallback_hashtags,
            experiment_tags=idea.experiment_tags,
            analytics_tags=idea.analytics_tags,
            character_ids=idea.character_ids,
            conflict_type=idea.conflict_type,
            metadata={
                "originality_notes": report.notes,
                "score_breakdown": idea.score_breakdown,
                "script_provider": self.script_provider.name,
                "text_provider": self.script_provider.name,
                "script_model": getattr(getattr(self.script_provider, "profile", None), "model", None),
                "character_display_names": {
                    getattr(character, "character_id", ""): getattr(character, "name", getattr(character, "character_id", ""))
                    for character in characters
                    if getattr(character, "character_id", "")
                },
            },
        )

    def select_best_idea(self, ideas: list[EpisodeIdea]) -> EpisodeIdea:
        return max(ideas, key=lambda idea: idea.score_breakdown.get("total", 0.0))

    def _build_beats(self, project: ContentProject, idea: EpisodeIdea) -> list[EpisodeBeat]:
        duration_map = {
            DurationBand.ULTRA_SHORT: [3, 4, 4],
            DurationBand.SHORT_STORY: [4, 5, 5, 4],
            DurationBand.HIGH_DRAMA: [5, 6, 6, 6, 4],
        }
        beat_lengths = duration_map[idea.duration_band]
        if project.content_mode == ContentMode.FICTIONAL_SERIES:
            beat_purposes = ["Hook", "Setup", "Escalation", "Status Flip", "Cliffhanger"]
        else:
            beat_purposes = ["Hook", "Context", "Payoff", "CTA", "Punchline"]
        beats: list[EpisodeBeat] = []
        for index, seconds in enumerate(beat_lengths, start=1):
            purpose = beat_purposes[min(index - 1, len(beat_purposes) - 1)]
            beats.append(
                EpisodeBeat(
                    order=index,
                    purpose=purpose,
                    conflict_type=idea.conflict_type,
                    summary=f"{purpose} beat pushes the episode toward a clear payoff for {idea.format_type}.",
                    emotional_turn="tension to payoff" if index == len(beat_lengths) else "hook to escalation",
                    duration_seconds_target=seconds,
                )
            )
        return beats

    def _build_dialogue(
        self,
        project: ContentProject,
        characters: list[object],
        beats: list[EpisodeBeat],
        provider_lines: list[dict[str, str]],
    ) -> list[DialogueLine]:
        lines: list[DialogueLine] = []
        base_lines = provider_lines[:]
        fallback_templates = [
            "Here is the part everybody skips when they tell this story.",
            "That sounds clean on the surface, but the incentives underneath it are messy.",
            "The weirdest part is how normal everyone keeps acting about it.",
            "Once you notice the pattern, you cannot unsee it.",
        ]

        for beat_index, beat in enumerate(beats):
            if base_lines:
                seed_line = base_lines.pop(0)
                character_id = seed_line.get("character_id", "narrator")
                speaker_name = seed_line.get("speaker_name", project.name)
                delivery_note = seed_line.get("delivery_note", "clear")
                emotion = seed_line.get("emotion", "focused")
                text = seed_line.get("text", fallback_templates[beat_index % len(fallback_templates)])
            elif characters:
                speaker = characters[beat_index % len(characters)]
                character_id = getattr(speaker, "character_id", "speaker")
                speaker_name = getattr(speaker, "name", project.name)
                delivery_note = getattr(speaker, "speech_style", "performative")
                emotion = "heated" if beat.order > 1 else "guarded"
                text = fallback_templates[beat_index % len(fallback_templates)]
            else:
                character_id = "narrator"
                speaker_name = project.name
                delivery_note = "clear narrator cadence"
                emotion = "focused"
                text = fallback_templates[beat_index % len(fallback_templates)]
            lines.append(
                DialogueLine(
                    beat_id=beat.beat_id,
                    character_id=character_id,
                    speaker_name=speaker_name,
                    text=text,
                    delivery_note=delivery_note,
                    emotion=emotion,
                )
            )
        return lines

    def _build_shot_plan(
        self,
        project: ContentProject,
        idea: EpisodeIdea,
        beats: list[EpisodeBeat],
        visual_style: VisualStyle,
    ) -> list[ShotPlan]:
        shot_plan: list[ShotPlan] = []
        for beat in beats:
            if idea.visual_pipeline.value == "character_fake_3d":
                camera = "push-in closeup" if beat.order == 1 else "shot-reverse-shot"
                setting = "reusable character stage"
            elif idea.visual_pipeline.value == "faceless_motion_graphics":
                camera = "motion-graphics board"
                setting = "kinetic typography canvas"
            elif idea.visual_pipeline.value == "avatar_talking_head":
                camera = "center crop medium close"
                setting = "creator talking-head frame"
            else:
                camera = "meme hard-cut composite"
                setting = "remix board"
            shot_plan.append(
                ShotPlan(
                    beat_id=beat.beat_id,
                    order=beat.order,
                    setting=setting,
                    camera=camera,
                    visual_style=visual_style,
                    animation_notes=[
                        f"Align to pipeline {idea.visual_pipeline.value}.",
                        "Keep the first frame understandable on mobile.",
                    ],
                    subtitle_text=beat.summary,
                    estimated_duration_seconds=beat.duration_seconds_target,
                )
            )
        return shot_plan

    def _compile_script(
        self,
        idea: EpisodeIdea,
        beats: list[EpisodeBeat],
        dialogue_lines: list[DialogueLine],
        narrator_lines: list[str],
    ) -> str:
        beat_sections = [f"{beat.order}. {beat.purpose}: {beat.summary}" for beat in beats]
        dialogue_sections = [f"{line.speaker_name}: {line.text}" for line in dialogue_lines]
        sections = [f"HOOK: {idea.hook}", *beat_sections, *dialogue_sections]
        if narrator_lines:
            sections.extend([f"NARRATOR: {line}" for line in narrator_lines])
        return "\n".join(sections)
