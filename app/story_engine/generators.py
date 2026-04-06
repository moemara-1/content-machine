from __future__ import annotations

from itertools import cycle

from app.continuity.service import ContinuityService
from app.models.common import ContentMode, ConflictType, DurationBand, HookStyle, NarratorMode, ToneMode
from app.models.episode import EpisodeIdea
from app.models.project import (
    AutoAIShortsConfig,
    ClipRemixConfig,
    CommentaryConfig,
    ContentProject,
    CustomShortsConfig,
    ExplainerConfig,
    FictionalSeriesConfig,
    HostPersonaConfig,
    MemeSketchConfig,
)

HOOK_OPENERS = {
    HookStyle.COLD_OPEN_SHOCK: "Everyone freezes when",
    HookStyle.CONFESSIONAL_BOMB: "The twist starts when",
    HookStyle.STATUS_FLIP: "The whole story flips when",
    HookStyle.ABSURD_REVEAL: "Nobody expects the moment when",
    HookStyle.ESCALATING_ARGUMENT: "What should have stayed small explodes when",
}

CONFLICT_PREMISES = {
    ConflictType.STATUS_CLASH: "a status fight becomes the real story",
    ConflictType.HUMILIATION: "someone's image collapses in public",
    ConflictType.MISUNDERSTANDING: "the entire situation gets misread and escalates",
    ConflictType.BETRAYAL: "private trust breaks at the worst possible moment",
    ConflictType.SABOTAGE: "someone rigs the outcome while acting innocent",
    ConflictType.ROMANTIC_FALLOUT: "mixed signals create social fallout",
    ConflictType.ALLIANCE_SHIFT: "the underdogs stop playing their assigned role",
    ConflictType.INSECURITY_SPIRAL: "one insecurity mutates into the whole episode",
}


class BaseContentGenerator:
    def __init__(self, continuity_service: ContinuityService) -> None:
        self.continuity_service = continuity_service

    def generate_ideas(
        self,
        project: ContentProject,
        *,
        count: int,
        format_types: list[str] | None,
        narrator_modes: list[str] | None,
        tone_modes: list[str] | None,
        duration_bands: list[str] | None,
        hook_styles: list[str] | None,
    ) -> list[EpisodeIdea]:
        narrator_cycle = cycle([NarratorMode(value) for value in narrator_modes] if narrator_modes else self.default_narrator_modes())
        tone_cycle = cycle([ToneMode(value) for value in tone_modes] if tone_modes else self.default_tone_modes())
        duration_cycle = cycle([DurationBand(value) for value in duration_bands] if duration_bands else list(DurationBand))
        hook_cycle = cycle([HookStyle(value) for value in hook_styles] if hook_styles else list(HookStyle))
        conflict_cycle = cycle(self.default_conflict_types())
        format_cycle = cycle(format_types if format_types else self.default_format_types(project))

        ideas: list[EpisodeIdea] = []
        for index in range(count):
            narrator_mode = next(narrator_cycle)
            tone_mode = next(tone_cycle)
            duration_band = next(duration_cycle)
            hook_style = next(hook_cycle)
            conflict_type = next(conflict_cycle)
            format_type = next(format_cycle)
            character_ids = self.character_ids(project, index)
            idea = EpisodeIdea(
                project_id=project.project_id,
                content_mode=project.content_mode,
                title=self.build_title(project, index, format_type, conflict_type, character_ids),
                premise=self.build_premise(project, format_type, conflict_type, character_ids),
                hook=self.build_hook(project, hook_style, format_type, conflict_type, character_ids),
                format_wrapper_id=self.format_wrapper_id(project, format_type),
                format_type=format_type,
                character_ids=character_ids,
                conflict_type=conflict_type,
                narrator_mode=narrator_mode,
                tone_mode=tone_mode,
                duration_band=duration_band,
                hook_style=hook_style,
                visual_pipeline=project.default_visual_pipeline.pipeline_type,
                cliffhanger_intensity=6 + (index % 4),
                originality_notes=[],
                experiment_tags=[
                    f"mode:{project.content_mode.value}",
                    f"format:{format_type}",
                    f"tone:{tone_mode.value}",
                    f"duration:{duration_band.value}",
                ],
                analytics_tags=[
                    f"project:{project.project_id}",
                    f"content_mode:{project.content_mode.value}",
                    f"hook:{hook_style.value}",
                ],
            )
            ideas.append(idea)
        return ideas

    def default_narrator_modes(self) -> list[NarratorMode]:
        return list(NarratorMode)

    def default_tone_modes(self) -> list[ToneMode]:
        return list(ToneMode)

    def default_conflict_types(self) -> list[ConflictType]:
        return [
            ConflictType.STATUS_CLASH,
            ConflictType.HUMILIATION,
            ConflictType.MISUNDERSTANDING,
            ConflictType.BETRAYAL,
        ]

    def default_format_types(self, project: ContentProject) -> list[str]:
        return [project.content_mode.value]

    def character_ids(self, project: ContentProject, index: int) -> list[str]:
        cast = project.active_characters
        if not cast:
            return []
        if len(cast) <= 3:
            return [character.character_id for character in cast]
        trio = [
            cast[index % len(cast)],
            cast[(index + 1) % len(cast)],
            cast[(index + 2) % len(cast)],
        ]
        return [character.character_id for character in trio]

    def format_wrapper_id(self, project: ContentProject, format_type: str) -> str | None:
        return None

    def build_title(self, project: ContentProject, index: int, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return f"{project.name} Episode {index + 1}: {conflict_type.value.replace('_', ' ').title()}"

    def build_premise(self, project: ContentProject, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return f"In {project.name}, {CONFLICT_PREMISES[conflict_type]} through the {format_type} lens."

    def build_hook(
        self,
        project: ContentProject,
        hook_style: HookStyle,
        format_type: str,
        conflict_type: ConflictType,
        character_ids: list[str],
    ) -> str:
        return f"{HOOK_OPENERS[hook_style]} the audience realizes this {format_type} story is really about how {conflict_type.value.replace('_', ' ')}."

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return "What part of this would people argue about most in the comments?"

    def build_hashtags(self, project: ContentProject, idea: EpisodeIdea) -> list[str]:
        project_tag = "#" + project.name.replace(" ", "")
        return [project_tag, "#TikTokSeries", f"#{project.content_mode.value}", f"#{idea.format_type.replace('-', '_')}"]

    def shot_notes(self, project: ContentProject, idea: EpisodeIdea) -> list[str]:
        return [f"Use the {project.default_visual_pipeline.pipeline_type.value} pipeline for this episode."]


class FictionalSeriesGenerator(BaseContentGenerator):
    def default_conflict_types(self) -> list[ConflictType]:
        return list(ConflictType)

    def default_format_types(self, project: ContentProject) -> list[str]:
        show_bible = project.show_bible
        if not show_bible:
            return ["fictional_series"]
        return [wrapper.format_type.value for wrapper in show_bible.format_wrappers]

    def character_ids(self, project: ContentProject, index: int) -> list[str]:
        show_bible = project.show_bible
        if not show_bible:
            return []
        ordered = self.continuity_service.choose_characters(show_bible, desired_count=min(len(show_bible.cast), 5))
        if len(ordered) < 3:
            return [character.character_id for character in ordered]
        trio = [
            ordered[index % len(ordered)],
            ordered[(index + 1) % len(ordered)],
            ordered[(index + 2) % len(ordered)],
        ]
        return [character.character_id for character in trio]

    def format_wrapper_id(self, project: ContentProject, format_type: str) -> str | None:
        show_bible = project.show_bible
        if not show_bible:
            return None
        for wrapper in show_bible.format_wrappers:
            if wrapper.format_type.value == format_type:
                return wrapper.wrapper_id
        return None

    def build_title(self, project: ContentProject, index: int, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        show_bible = project.show_bible
        if not show_bible or len(character_ids) < 2:
            return super().build_title(project, index, format_type, conflict_type, character_ids)
        selected = [character for character in show_bible.cast if character.character_id in character_ids]
        lead = selected[0].name.split()[0]
        rival = selected[1].name.split()[0]
        title_map = {
            ConflictType.STATUS_CLASH: f"{lead} and {rival} Fight for Main Character Energy",
            ConflictType.HUMILIATION: f"{lead}'s Cool Image Dies in Public",
            ConflictType.MISUNDERSTANDING: f"{lead} Hears One Wrong Thing and Starts a War",
            ConflictType.BETRAYAL: f"{rival} Exposes the Group's Fake Loyalty",
            ConflictType.SABOTAGE: f"{lead} Gets Set Up and Nobody Acts Innocent",
            ConflictType.ROMANTIC_FALLOUT: f"{lead} Misreads the Room and Makes It Worse",
            ConflictType.ALLIANCE_SHIFT: f"The Side Characters Finally Snap at {lead}",
            ConflictType.INSECURITY_SPIRAL: f"{lead}'s One Insecurity Ruins Everyone's Day",
        }
        return f"{title_map[conflict_type]} ({format_type})"

    def build_premise(self, project: ContentProject, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        show_bible = project.show_bible
        if not show_bible:
            return super().build_premise(project, format_type, conflict_type, character_ids)
        selected = [character.name for character in show_bible.cast if character.character_id in character_ids][:2]
        names = ", ".join(selected) if selected else "the cast"
        return f"In {project.name}, {names} collide when {CONFLICT_PREMISES[conflict_type]}. The setup stays mainstream and readable, but the social fallout snowballs fast."

    def build_hook(self, project: ContentProject, hook_style: HookStyle, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        show_bible = project.show_bible
        if not show_bible:
            return super().build_hook(project, hook_style, format_type, conflict_type, character_ids)
        selected = [character for character in show_bible.cast if character.character_id in character_ids]
        if len(selected) < 2:
            return super().build_hook(project, hook_style, format_type, conflict_type, character_ids)
        wrapper_setting = next(
            (wrapper.default_settings[0] for wrapper in show_bible.format_wrappers if wrapper.format_type.value == format_type),
            "the main set",
        )
        return f"{HOOK_OPENERS[hook_style]} {selected[0].name} realizes {selected[1].name} has turned a normal moment in {wrapper_setting} into {conflict_type.value.replace('_', ' ')}."

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return {
            ConflictType.STATUS_CLASH: "Who was actually embarrassing themselves here?",
            ConflictType.HUMILIATION: "Was this karma or was the group doing too much?",
            ConflictType.MISUNDERSTANDING: "Who misread the situation first?",
            ConflictType.BETRAYAL: "Would you forgive this or never speak again?",
            ConflictType.SABOTAGE: "Who do you think planned this whole mess?",
            ConflictType.ROMANTIC_FALLOUT: "Was this flirting or pure delusion?",
            ConflictType.ALLIANCE_SHIFT: "Did the side characters finally do the right thing?",
            ConflictType.INSECURITY_SPIRAL: "What insecurity started the whole disaster?",
        }[idea.conflict_type]

    def build_hashtags(self, project: ContentProject, idea: EpisodeIdea) -> list[str]:
        return [
            "#" + project.name.replace(" ", ""),
            "#ShortDrama",
            "#ComedySeries",
            f"#{idea.format_type}",
            f"#{idea.conflict_type.value}",
        ]


class FacelessCommentaryGenerator(BaseContentGenerator):
    def default_narrator_modes(self) -> list[NarratorMode]:
        return [NarratorMode.NARRATOR_LED]

    def build_title(self, project: ContentProject, index: int, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, CommentaryConfig)
        return f"{config.topic_domain.title()} Take {index + 1}: The Real Story Everyone Is Missing"

    def build_premise(self, project: ContentProject, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, CommentaryConfig)
        return f"A fast faceless commentary short about {config.topic_domain}, framed through a clear opinion and a strong social or product angle."

    def build_hook(self, project: ContentProject, hook_style: HookStyle, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return f"{HOOK_OPENERS[hook_style]} the viewer hears the one angle that instantly makes the headline look incomplete."

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return "What is the biggest thing people still get wrong about this?"


class ExplainerStorytellingGenerator(BaseContentGenerator):
    def default_narrator_modes(self) -> list[NarratorMode]:
        return [NarratorMode.NARRATOR_LED]

    def build_title(self, project: ContentProject, index: int, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, ExplainerConfig)
        return f"{config.topic_domain.title()} Explained in Under a Minute"

    def build_premise(self, project: ContentProject, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, ExplainerConfig)
        return f"A retention-optimized explainer that turns {config.topic_domain} into a simple narrative with clear stakes and payoff."

    def build_hook(self, project: ContentProject, hook_style: HookStyle, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return f"{HOOK_OPENERS[hook_style]} a complicated topic suddenly becomes simple enough to care about."

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return "What topic should get broken down this simply next?"


class MemeSketchGenerator(BaseContentGenerator):
    def build_title(self, project: ContentProject, index: int, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, MemeSketchConfig)
        topic = config.meme_topic_space[index % len(config.meme_topic_space)]
        return f"When {topic.title()} Energy Takes Over the Whole Timeline"

    def build_premise(self, project: ContentProject, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return "A high-speed meme sketch that escalates a familiar internet or social behavior into absurdity."

    def build_hook(self, project: ContentProject, hook_style: HookStyle, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return f"{HOOK_OPENERS[hook_style]} the joke escalates faster than anyone sensible would allow."

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return "Which part of this felt way too real?"


class HostPersonaGenerator(BaseContentGenerator):
    def default_narrator_modes(self) -> list[NarratorMode]:
        return [NarratorMode.DIALOGUE_ONLY]

    def build_title(self, project: ContentProject, index: int, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, HostPersonaConfig)
        return f"{config.host_name}: The Part Nobody Wants to Say Out Loud"

    def build_premise(self, project: ContentProject, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, HostPersonaConfig)
        return f"A direct-to-camera host short where {config.host_name} gives a sharp take with a personal creator voice."

    def build_hook(self, project: ContentProject, hook_style: HookStyle, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return "Stop scrolling because the next 20 seconds will say the thing everyone is dodging."

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return "Do you agree or is this completely off?"


class CustomShortsGenerator(BaseContentGenerator):
    def default_narrator_modes(self) -> list[NarratorMode]:
        return [NarratorMode.DIALOGUE_ONLY, NarratorMode.NARRATOR_LED]

    def default_format_types(self, project: ContentProject) -> list[str]:
        config = project.config
        assert isinstance(config, CustomShortsConfig)
        return config.format_preferences or ["story_led", "direct_take", "visual_hook", "creator_experiment"]

    def build_title(self, project: ContentProject, index: int, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        creative_direction = project.recipe_profile.master_brief or getattr(project.config, "creative_direction", project.name)
        theme = self._brief_theme(creative_direction, fallback=project.name)
        return f"{theme}: {format_type.replace('_', ' ').title()} Hook {index + 1}"

    def build_premise(self, project: ContentProject, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, CustomShortsConfig)
        return (
            f"A fully custom short-form concept built from the brief, using a {format_type.replace('_', ' ')} wrapper "
            f"and {config.narration_style} delivery."
        )

    def build_hook(self, project: ContentProject, hook_style: HookStyle, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return f"{HOOK_OPENERS[hook_style]} the brief turns into a custom {format_type.replace('_', ' ')} idea that still lands in the first second."

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return "Which version of this concept should get built next?"

    def _brief_theme(self, brief: str, *, fallback: str) -> str:
        tokens = [token for token in brief.replace("\n", " ").split(" ") if token.strip()]
        theme = " ".join(tokens[:5]).strip(" .,-")
        return theme or fallback


class AutoAIShortsGenerator(BaseContentGenerator):
    def default_narrator_modes(self) -> list[NarratorMode]:
        return [NarratorMode.NARRATOR_LED, NarratorMode.DIALOGUE_ONLY]

    def default_format_types(self, project: ContentProject) -> list[str]:
        return ["trend_breakdown", "creator_take", "comment_war", "why_it_popped"]

    def generate_ideas(
        self,
        project: ContentProject,
        *,
        count: int,
        format_types: list[str] | None,
        narrator_modes: list[str] | None,
        tone_modes: list[str] | None,
        duration_bands: list[str] | None,
        hook_styles: list[str] | None,
    ) -> list[EpisodeIdea]:
        research = project.recipe_profile.model_defaults.get("trend_research")
        if not isinstance(research, dict):
            return super().generate_ideas(
                project,
                count=count,
                format_types=format_types,
                narrator_modes=narrator_modes,
                tone_modes=tone_modes,
                duration_bands=duration_bands,
                hook_styles=hook_styles,
            )

        signals = research.get("signals")
        if not isinstance(signals, list) or not signals:
            return super().generate_ideas(
                project,
                count=count,
                format_types=format_types,
                narrator_modes=narrator_modes,
                tone_modes=tone_modes,
                duration_bands=duration_bands,
                hook_styles=hook_styles,
            )

        narrator_cycle = cycle([NarratorMode(value) for value in narrator_modes] if narrator_modes else self.default_narrator_modes())
        tone_cycle = cycle([ToneMode(value) for value in tone_modes] if tone_modes else self.default_tone_modes())
        duration_cycle = cycle([DurationBand(value) for value in duration_bands] if duration_bands else list(DurationBand))
        hook_cycle = cycle([HookStyle(value) for value in hook_styles] if hook_styles else list(HookStyle))
        conflict_cycle = cycle(self.default_conflict_types())
        format_cycle = cycle(format_types if format_types else self.default_format_types(project))

        ideas: list[EpisodeIdea] = []
        signal_cycle = cycle(signals)
        for index in range(count):
            signal = next(signal_cycle)
            if not isinstance(signal, dict):
                continue
            title = str(signal.get("title") or "").strip() or f"Trend Signal {index + 1}"
            source_name = str(signal.get("source") or "web").strip() or "web"
            query = str(signal.get("query") or project.name).strip() or project.name
            narrator_mode = next(narrator_cycle)
            tone_mode = next(tone_cycle)
            duration_band = next(duration_cycle)
            hook_style = next(hook_cycle)
            conflict_type = next(conflict_cycle)
            format_type = next(format_cycle)
            ideas.append(
                EpisodeIdea(
                    project_id=project.project_id,
                    content_mode=project.content_mode,
                    title=f"Why {title} Is Pulling People In",
                    premise=(
                        f"Turn the {source_name} signal about '{title}' into a short-form {format_type.replace('_', ' ')} "
                        f"that makes the trend understandable and comment-worthy fast."
                    ),
                    hook=f"{HOOK_OPENERS[hook_style]} the audience realizes '{title}' matters because the human angle is easier to feel than the headline.",
                    format_wrapper_id=None,
                    format_type=format_type,
                    character_ids=[],
                    conflict_type=conflict_type,
                    narrator_mode=narrator_mode,
                    tone_mode=tone_mode,
                    duration_band=duration_band,
                    hook_style=hook_style,
                    visual_pipeline=project.default_visual_pipeline.pipeline_type,
                    cliffhanger_intensity=6 + (index % 4),
                    originality_notes=[],
                    experiment_tags=[
                        f"mode:{project.content_mode.value}",
                        f"trend_source:{source_name}",
                        f"trend_query:{query}",
                        f"format:{format_type}",
                    ],
                    analytics_tags=[
                        f"project:{project.project_id}",
                        f"trend_source:{source_name}",
                        f"trend_query:{query}",
                    ],
                )
            )
        return ideas or super().generate_ideas(
            project,
            count=count,
            format_types=format_types,
            narrator_modes=narrator_modes,
            tone_modes=tone_modes,
            duration_bands=duration_bands,
            hook_styles=hook_styles,
        )

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return "Which of these trend angles would you actually watch a follow-up on?"


class ClipRemixReactionGenerator(BaseContentGenerator):
    def default_narrator_modes(self) -> list[NarratorMode]:
        return [NarratorMode.NARRATOR_LED, NarratorMode.DIALOGUE_ONLY]

    def build_title(self, project: ContentProject, index: int, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return f"Why This Clip Hit So Hard on the Timeline"

    def build_premise(self, project: ContentProject, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        config = project.config
        assert isinstance(config, ClipRemixConfig)
        return f"A remix/reaction short that transforms a source clip using {config.reaction_style} and fast editorial framing."

    def build_hook(self, project: ContentProject, hook_style: HookStyle, format_type: str, conflict_type: ConflictType, character_ids: list[str]) -> str:
        return "You think the clip is the story until the reaction changes what you notice."

    def build_cta(self, project: ContentProject, idea: EpisodeIdea) -> str:
        return "Would this still go viral without the reaction?"


GENERATOR_BY_MODE = {
    ContentMode.FICTIONAL_SERIES: FictionalSeriesGenerator,
    ContentMode.FACELESS_COMMENTARY: FacelessCommentaryGenerator,
    ContentMode.EXPLAINER_STORYTELLING: ExplainerStorytellingGenerator,
    ContentMode.MEME_SKETCH: MemeSketchGenerator,
    ContentMode.HOST_PERSONA_UGC: HostPersonaGenerator,
    ContentMode.CUSTOM_SHORTS: CustomShortsGenerator,
    ContentMode.AUTO_AI_SHORTS: AutoAIShortsGenerator,
    ContentMode.CLIP_REMIX_REACTION: ClipRemixReactionGenerator,
}
