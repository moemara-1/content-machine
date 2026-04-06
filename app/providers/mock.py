from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from app.models.common import ConflictType, ContentMode
from app.models.episode import Episode, EpisodeIdea
from app.models.jobs import PublishJob
from app.models.project import ContentProject, HostPersonaConfig
from app.models.show import Character
from app.providers.base import (
    AnimationProvider,
    ImageGenerationProvider,
    LipSyncProvider,
    MusicSfxProvider,
    PublishingProvider,
    ScriptGenerationProvider,
    ScoringProvider,
    SubtitleProvider,
    VoiceProvider,
)


class TemplateScriptProvider(ScriptGenerationProvider):
    name = "template"

    def generate_character_blueprints(
        self,
        project: ContentProject,
        *,
        count: int,
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        seed_names = [
            "Nova Vale",
            "Rex Morrow",
            "Sable Quinn",
            "Juno Hart",
            "Kian Voss",
            "Mira Slate",
        ]
        archetypes = [
            "charismatic instigator",
            "guarded operator",
            "status climber",
            "chaotic truth teller",
            "quiet wildcard",
            "hyper-competent overthinker",
        ]
        roles = [
            "main character energy magnet",
            "best friend who turns into a rival",
            "social operator",
            "outsider with a sharp read on everyone",
            "unreliable romantic wildcard",
            "status-sensitive planner",
        ]
        triggers = [
            "being underestimated in public",
            "someone hijacking the spotlight",
            "mixed signals inside the group",
            "a private insult becoming public",
            "performative loyalty",
            "one tiny lie changing the room",
        ]
        blueprints: list[dict[str, Any]] = []
        for index in range(max(count, 1)):
            name = seed_names[index % len(seed_names)]
            blueprints.append(
                {
                    "name": name,
                    "inspiration_source": f"Original cast concept shaped by the brief for {project.name}.",
                    "social_role": roles[index % len(roles)],
                    "archetype": archetypes[index % len(archetypes)],
                    "flaws": ["too image-aware", "overreacts when status shifts"],
                    "strengths": ["instantly readable on screen", "pushes scenes into conflict quickly"],
                    "insecurities": ["afraid of looking unserious", "hates losing control of the room"],
                    "speech_style": "fast, conversational, emotionally legible on short-form video",
                    "voice_style": "clear distinct social-first cadence",
                    "visual_design_rules": [
                        "strong silhouette readable on mobile",
                        "distinct face shape and hair language",
                        "clean color blocking that stays recognizable across episodes",
                    ],
                    "recurring_conflict_triggers": [
                        triggers[index % len(triggers)],
                        "public embarrassment",
                    ],
                }
            )
        return blueprints[:count]

    def generate_script(self, project: ContentProject, idea: EpisodeIdea, context: dict[str, Any]) -> dict[str, Any]:
        characters = context["characters"]
        beat_count = int(context.get("beat_count") or 4)
        if project.content_mode == ContentMode.FICTIONAL_SERIES and len(characters) >= 2:
            lines = self._fictional_series_lines(project, idea, characters, beat_count)
            narrator = [f"Everyone in {project.name} says they hate drama. That is how you know the drama is about to get expensive."]
        elif project.content_mode == ContentMode.MEME_SKETCH:
            lines = self._meme_lines(project, idea, beat_count)
            narrator = [f"{project.name} turns one format into a fast, obvious punchline before the scroll moves on."]
        elif project.content_mode == ContentMode.HOST_PERSONA_UGC:
            host_name = project.config.host_name if isinstance(project.config, HostPersonaConfig) else project.name
            lines = [
                {
                    "character_id": "host",
                    "speaker_name": host_name,
                    "text": "Let me tell you the one part nobody is saying out loud yet.",
                    "delivery_note": "lean in fast",
                    "emotion": "confident",
                },
                {
                    "character_id": "host",
                    "speaker_name": host_name,
                    "text": "The story sounds simple until you notice who actually benefits from it.",
                    "delivery_note": "direct to camera",
                    "emotion": "knowing",
                },
            ]
            narrator = []
        else:
            lines = self._commentary_lines(project, idea, beat_count)
            narrator = [f"{project.name} breaks the topic down fast, clearly, and with a strong point of view."]
        return {
            "dialogue_lines": lines,
            "narrator_lines": narrator,
            "animation_notes": [
                f"Use the {context['visual_mode']} path with reusable assets first.",
                f"Align shots to the {context['visual_pipeline']} pipeline profile.",
            ],
        }

    def _fictional_series_lines(
        self,
        project: ContentProject,
        idea: EpisodeIdea,
        characters: list[Character],
        beat_count: int,
    ) -> list[dict[str, str]]:
        lead = characters[0]
        rival = characters[1]
        observer = characters[2] if len(characters) > 2 else lead
        scene_anchor = self._scene_anchor(idea)
        conflict_phrase = idea.conflict_type.value.replace("_", " ")

        lines_by_conflict: dict[ConflictType, list[tuple[Character, str, str, str]]] = {
            ConflictType.STATUS_CLASH: [
                (lead, f"This was supposed to be a normal {scene_anchor}, not a ranking contest with witnesses.", "tight control slipping", "annoyed"),
                (rival, "It became a ranking contest when you started performing like the room owed you applause.", "deadpan and cutting", "skeptical"),
                (observer, "The wild part is that everyone clocked the power play immediately and still pretended it was casual.", "observant and uneasy", "concerned"),
                (lead, "If people are already choosing sides, you cannot keep calling this a misunderstanding.", "precise and escalating", "heated"),
            ],
            ConflictType.HUMILIATION: [
                (lead, f"I can survive awkward, but I am not doing public humiliation in {scene_anchor}.", "trying to stay composed", "humiliated"),
                (rival, "Then stop acting shocked that the room reacted to the version you made public first.", "velvet calm", "cold"),
                (observer, "Everybody went quiet because they knew exactly when this stopped being funny.", "soft but blunt", "uneasy"),
                (lead, "The second this became a spectator sport, the apology option left the building.", "clipped and final", "angry"),
            ],
            ConflictType.MISUNDERSTANDING: [
                (lead, f"You heard one sentence in {scene_anchor} and built an entire war out of it.", "disbelieving", "frustrated"),
                (rival, "I built a war out of it because your version changed every time somebody new walked in.", "sharp and controlled", "suspicious"),
                (observer, "The problem is that both of you sound believable until the timeline shows up.", "nervous truth-telling", "concerned"),
                (lead, "Once the room starts filling in the blanks for us, nobody gets to act innocent anymore.", "fast and defensive", "tense"),
            ],
            ConflictType.BETRAYAL: [
                (lead, "So we are calling that loyalty now, because from where I am sitting it looked rehearsed.", "wounded but controlled", "betrayed"),
                (rival, "It only looked rehearsed because you keep assuming honesty is sabotage when it costs you status.", "measured and ruthless", "cold"),
                (observer, "The silence after that was the first honest thing anybody offered all day.", "quietly stunned", "shocked"),
                (lead, "If trust collapses this publicly, nobody gets to patch it with one tidy sentence.", "low and final", "hurt"),
            ],
        }
        default_lines = [
            (lead, f"This was supposed to stay small in {scene_anchor}, and now it is a full {conflict_phrase}.", "sharp and contained", "annoyed"),
            (rival, "It stopped being small when you started managing how the room would remember it.", "controlled and cutting", "skeptical"),
            (observer, "Everyone is pretending this is normal, which is how you know it absolutely is not.", "wary", "concerned"),
            (lead, "The room can keep pretending, but the pattern is obvious now.", "calm until the edge shows", "heated"),
        ]
        selected = lines_by_conflict.get(idea.conflict_type, default_lines)
        return [self._line_payload(character, text, delivery, emotion) for character, text, delivery, emotion in selected[: max(beat_count, 2)]]

    def _commentary_lines(self, project: ContentProject, idea: EpisodeIdea, beat_count: int) -> list[dict[str, str]]:
        premise_fragment = self._first_clause(idea.premise)
        hook_fragment = self._first_clause(idea.hook)
        lines = [
            {
                "character_id": "narrator",
                "speaker_name": project.name,
                "text": f"The headline version is clean, but {premise_fragment.lower()} is where the real story starts.",
                "delivery_note": "open with confidence",
                "emotion": "focused",
            },
            {
                "character_id": "narrator",
                "speaker_name": project.name,
                "text": f"{hook_fragment} only makes sense once you look at the incentive structure underneath it.",
                "delivery_note": "explain the hidden layer",
                "emotion": "confident",
            },
            {
                "character_id": "narrator",
                "speaker_name": project.name,
                "text": "The part most people skip is the part that actually changes what the story means.",
                "delivery_note": "tighten and land the point",
                "emotion": "knowing",
            },
        ]
        return lines[: max(beat_count, 2)]

    def _meme_lines(self, project: ContentProject, idea: EpisodeIdea, beat_count: int) -> list[dict[str, str]]:
        title_fragment = self._first_clause(idea.title)
        lines = [
            {
                "character_id": "format_host",
                "speaker_name": project.name,
                "text": f"This entire format works because {title_fragment.lower()} escalates faster than anybody expects.",
                "delivery_note": "fast setup",
                "emotion": "playful",
            },
            {
                "character_id": "format_host",
                "speaker_name": project.name,
                "text": "The joke lands when the confidence is too high and the reality shows up one beat later.",
                "delivery_note": "lean into the punchline",
                "emotion": "confident",
            },
            {
                "character_id": "format_host",
                "speaker_name": project.name,
                "text": "If the first second feels obvious and the second second feels worse, the meme is working.",
                "delivery_note": "meta and crisp",
                "emotion": "amused",
            },
        ]
        return lines[: max(beat_count, 2)]

    def _line_payload(self, character: Character, text: str, delivery_note: str, emotion: str) -> dict[str, str]:
        return {
            "character_id": character.character_id,
            "speaker_name": character.name,
            "text": text,
            "delivery_note": delivery_note,
            "emotion": emotion,
        }

    def _scene_anchor(self, idea: EpisodeIdea) -> str:
        match = re.search(r"normal moment in ([^.]*) into", idea.hook, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return idea.format_type.replace("_", " ")

    def _first_clause(self, text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            return "the real angle"
        return re.split(r"[.!?]", cleaned, maxsplit=1)[0][:90].strip() or cleaned[:90]


class HeuristicScoringProvider(ScoringProvider):
    name = "heuristic"

    def score_episode_idea(self, project: ContentProject, idea: EpisodeIdea) -> dict[str, float]:
        return {"provider_stub": 0.5}


class StubImageProvider(ImageGenerationProvider):
    name = "stub_image"

    def generate_character_asset(self, character: Character, visual_style: str, output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir) / f"{character.character_id}_{visual_style}_character.json"
        output_path.write_text(
            f'{{"character":"{character.name}","visual_style":"{visual_style}","kind":"character_asset_stub"}}',
            encoding="utf-8",
        )
        return {"path": str(output_path), "kind": "character_asset_stub"}

    def generate_scene_asset(self, prompt: str, output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir) / "scene_asset_stub.json"
        output_path.write_text(f'{{"prompt":"{prompt}","kind":"scene_asset_stub"}}', encoding="utf-8")
        return {"path": str(output_path), "kind": "scene_asset_stub"}


class StubAnimationProvider(AnimationProvider):
    name = "stub_animation"

    def animate_scene(self, shot_context: dict[str, Any], output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir) / f"{shot_context['shot_id']}_animation.json"
        output_path.write_text(str(shot_context), encoding="utf-8")
        return {"path": str(output_path), "kind": "animation_stub"}


class StubVoiceProvider(VoiceProvider):
    name = "stub_tts"

    def generate_voice(self, script_lines: list[dict[str, Any]], output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir) / "voice_stub.json"
        output_path.write_text(str(script_lines), encoding="utf-8")
        return {"path": str(output_path), "kind": "voice_stub", "lines": len(script_lines)}


class StubLipSyncProvider(LipSyncProvider):
    name = "stub_lipsync"

    def generate_lipsync(self, voice_asset: dict[str, Any], output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir) / "lipsync_stub.json"
        output_path.write_text(str(voice_asset), encoding="utf-8")
        return {"path": str(output_path), "kind": "lipsync_stub"}


class NativeSubtitleProvider(SubtitleProvider):
    name = "native_subtitles"

    def generate_subtitles(self, episode: Episode, output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir) / f"{episode.episode_id}.srt"
        subtitle_lines = []
        current_start = 0.0
        for index, line in enumerate(episode.subtitle_lines, start=1):
            current_end = current_start + 2.0
            subtitle_lines.extend(
                [
                    str(index),
                    f"{self._format_srt_timestamp(current_start)} --> {self._format_srt_timestamp(current_end)}",
                    line,
                    "",
                ]
            )
            current_start = current_end
        output_path.write_text("\n".join(subtitle_lines), encoding="utf-8")
        return {"path": str(output_path), "kind": "subtitle_srt"}

    def _format_srt_timestamp(self, seconds: float) -> str:
        milliseconds = int((seconds % 1) * 1000)
        whole_seconds = int(seconds)
        minutes, secs = divmod(whole_seconds, 60)
        hours, mins = divmod(minutes, 60)
        return f"{hours:02}:{mins:02}:{secs:02},{milliseconds:03}"


class StubMusicProvider(MusicSfxProvider):
    name = "stub_music"

    def generate_music_bed(self, mood: str, output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir) / "music_stub.json"
        output_path.write_text(f'{{"mood":"{mood}"}}', encoding="utf-8")
        return {"path": str(output_path), "kind": "music_stub"}


class TikTokStubPublishingProvider(PublishingProvider):
    name = "tiktok_stub"

    def initiate_upload(self, publish_job: PublishJob, asset_path: str) -> dict[str, Any]:
        return {
            "status": "draft_created",
            "external_id": f"draft_{publish_job.publish_job_id}",
            "asset_path": asset_path,
            "provider": self.name,
        }

    def check_status(self, publish_job: PublishJob) -> dict[str, Any]:
        return {"status": "posted" if publish_job.external_id else "pending_review", "provider": self.name}


class TikTokN8nManualPublishingProvider(PublishingProvider):
    name = "tiktok_n8n_manual"

    def initiate_upload(self, publish_job: PublishJob, asset_path: str) -> dict[str, Any]:
        return {
            "status": "draft_created",
            "external_id": f"n8n_{publish_job.publish_job_id}",
            "asset_path": asset_path,
            "provider": self.name,
            "manual_review_required": True,
            "orchestrator": "n8n",
        }

    def check_status(self, publish_job: PublishJob) -> dict[str, Any]:
        return {
            "status": "pending_review" if not publish_job.metadata.get("approved_for_publish") else "scheduled",
            "provider": self.name,
            "manual_review_required": True,
            "orchestrator": "n8n",
        }


class TikTokBrowserFallbackPublishingProvider(PublishingProvider):
    name = "tiktok_browser"

    def initiate_upload(self, publish_job: PublishJob, asset_path: str) -> dict[str, Any]:
        return {
            "status": "draft_created",
            "external_id": f"browser_{publish_job.publish_job_id}",
            "asset_path": asset_path,
            "provider": self.name,
            "manual_review_required": True,
            "automation_mode": "browser_fallback",
        }

    def check_status(self, publish_job: PublishJob) -> dict[str, Any]:
        return {
            "status": "pending_review" if not publish_job.metadata.get("approved_for_publish") else "scheduled",
            "provider": self.name,
            "manual_review_required": True,
            "automation_mode": "browser_fallback",
        }
