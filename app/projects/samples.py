from __future__ import annotations

from app.models import (
    AutoAIShortsConfig,
    CanonCharacter,
    CanonEnvironment,
    Character,
    CharacterRelationship,
    ClipRemixConfig,
    CommentaryConfig,
    ConflictType,
    ContentMode,
    ContentPlatform,
    ContentProject,
    CustomShortsConfig,
    ExplainerConfig,
    FormatWrapper,
    FictionalSeriesConfig,
    HostPersonaConfig,
    HumorFormat,
    IdentityReference,
    MemeSketchConfig,
    NarratorMode,
    ProjectCanonPack,
    ProjectProviderPreferences,
    ProjectRecipeProfile,
    ProjectStatus,
    RecipeFamily,
    ShowBible,
    ToneMode,
    VisualIdentityPack,
    VisualPipelineProfile,
    VisualPipelineType,
    VisualStyle,
    VoiceCastingProfile,
)
from app.show_bible.samples import build_ai_wars_show_bible


def build_pipeline_profile(
    pipeline_type: VisualPipelineType,
    *,
    label: str,
    description: str,
    provider_profile: str,
    asset_strategy: list[str],
    render_strategy: list[str],
) -> VisualPipelineProfile:
    return VisualPipelineProfile(
        pipeline_type=pipeline_type,
        label=label,
        description=description,
        provider_profile=provider_profile,
        asset_strategy=asset_strategy,
        render_strategy=render_strategy,
    )


PIPELINE_BY_MODE = {
    ContentMode.FICTIONAL_SERIES: build_pipeline_profile(
        VisualPipelineType.CHARACTER_FAKE_3D,
        label="Character Fake 3D",
        description="Reusable stylized character rigs with lightweight acting and cinematic reaction cuts.",
        provider_profile="character_fake_3d_v1",
        asset_strategy=["reusable character rigs", "repeatable scene packs", "expression banks"],
        render_strategy=["camera push-ins", "reaction cuts", "subtitle-first timing"],
    ),
    ContentMode.FACELESS_COMMENTARY: build_pipeline_profile(
        VisualPipelineType.FACELESS_MOTION_GRAPHICS,
        label="Faceless Motion Graphics",
        description="Voice-led compositing with text callouts, iconography, and kinetic visual reinforcement.",
        provider_profile="faceless_motion_graphics_v1",
        asset_strategy=["stock visuals", "motion templates", "caption overlays"],
        render_strategy=["kinetic typography", "b-roll inserts", "hook-first cold opens"],
    ),
    ContentMode.EXPLAINER_STORYTELLING: build_pipeline_profile(
        VisualPipelineType.FACELESS_MOTION_GRAPHICS,
        label="Explainer Motion Graphics",
        description="Narrated explainers with visual diagrams, scenes, and retention-optimized pacing.",
        provider_profile="explainer_motion_graphics_v1",
        asset_strategy=["illustration kits", "chart cards", "template transitions"],
        render_strategy=["chapter beats", "onscreen summaries", "CTA cards"],
    ),
    ContentMode.MEME_SKETCH: build_pipeline_profile(
        VisualPipelineType.MEME_COMPOSITOR,
        label="Meme Compositor",
        description="Fast meme compositing using remixable visual assets, zooms, and impact cuts.",
        provider_profile="meme_compositor_v1",
        asset_strategy=["meme templates", "reaction assets", "sound punch-ins"],
        render_strategy=["hard cuts", "freeze frames", "caption stingers"],
    ),
    ContentMode.HOST_PERSONA_UGC: build_pipeline_profile(
        VisualPipelineType.AVATAR_TALKING_HEAD,
        label="Avatar Talking Head",
        description="Host-led UGC style with avatar or lightweight presenter visuals.",
        provider_profile="avatar_talking_head_v1",
        asset_strategy=["avatar base", "wardrobe variants", "host overlays"],
        render_strategy=["single-cam host framing", "b-roll inserts", "subtitle emphasis"],
    ),
    ContentMode.CUSTOM_SHORTS: build_pipeline_profile(
        VisualPipelineType.FACELESS_MOTION_GRAPHICS,
        label="Custom Shorts Lab",
        description="Flexible short-form pipeline that adapts to the brief instead of forcing a fixed format.",
        provider_profile="custom_shorts_v1",
        asset_strategy=["reference boards", "modular scene cards", "caption-safe layouts"],
        render_strategy=["hook-first openings", "brief-led pacing", "subtitle-safe motion"],
    ),
    ContentMode.AUTO_AI_SHORTS: build_pipeline_profile(
        VisualPipelineType.FACELESS_MOTION_GRAPHICS,
        label="Auto AI Trend Lab",
        description="Trend-aware short-form pipeline that turns public signals into publish-ready ideas and drafts.",
        provider_profile="auto_ai_trend_lab_v1",
        asset_strategy=["trend boards", "research snapshots", "modular overlays"],
        render_strategy=["trend scan", "hook compression", "comment-first framing"],
    ),
    ContentMode.CLIP_REMIX_REACTION: build_pipeline_profile(
        VisualPipelineType.MEME_COMPOSITOR,
        label="Clip Remix Reaction",
        description="Reaction-driven remix pipeline with clip framing, overlays, and transformation edits.",
        provider_profile="clip_remix_v1",
        asset_strategy=["licensed clip references", "reaction overlays", "caption cards"],
        render_strategy=["side-by-side framing", "reaction zooms", "punchline pauses"],
    ),
}


RECIPE_FAMILY_BY_MODE = {
    ContentMode.FICTIONAL_SERIES: RecipeFamily.SERIES_3D,
    ContentMode.FACELESS_COMMENTARY: RecipeFamily.SERIES_3D,
    ContentMode.EXPLAINER_STORYTELLING: RecipeFamily.SERIES_3D,
    ContentMode.MEME_SKETCH: RecipeFamily.MEME_VIDEO,
    ContentMode.HOST_PERSONA_UGC: RecipeFamily.SERIES_3D,
    ContentMode.CUSTOM_SHORTS: RecipeFamily.CUSTOM_MODE,
    ContentMode.AUTO_AI_SHORTS: RecipeFamily.AUTO_AI_MODE,
    ContentMode.CLIP_REMIX_REACTION: RecipeFamily.CLIP_REMIX,
}


def build_provider_preferences() -> ProjectProviderPreferences:
    return ProjectProviderPreferences(
        image_provider_name="replicate_image",
        video_provider_name="replicate_video",
        voice_provider_name="replicate_voice",
        image_model_name="google/nano-banana-2",
        video_model_name="bytedance/seedance-1.5-pro",
        voice_model_name="elevenlabs/turbo-v2.5",
        monthly_budget_usd=300.0,
        manual_approval_clip_count=20,
        auto_publish_enabled=False,
        metadata={
            "stack": "replicate_first_paygo_v2",
            "image_lane": "nano_banana_2",
            "video_lane": "seedance_1_5_pro",
            "premium_video_model_name": "bytedance/seedance-1.5-pro",
        },
    )


def build_identity_pack(
    *,
    style_reference_paths: list[str] | None = None,
    character_keys: list[str] | None = None,
    environment_keys: list[str] | None = None,
) -> VisualIdentityPack:
    return VisualIdentityPack(
        style_reference_paths=style_reference_paths or [],
        character_references=[
            IdentityReference(
                key=key,
                label=key.replace("_", " ").title(),
                prompt_notes=[
                    "Keep character silhouette and face readability consistent across shots.",
                    "Prefer mobile-legible framing and stable costume cues.",
                ],
            )
            for key in (character_keys or [])
        ],
        environment_references=[
            IdentityReference(
                key=key,
                label=key.replace("_", " ").title(),
                prompt_notes=[
                    "Keep recurring environment anchors stable.",
                    "Favor clean 9:16 composition and subtitle-safe negative space.",
                ],
            )
            for key in (environment_keys or [])
        ],
        notes=[
            "Use locked refs for every generation unless an experiment explicitly mutates them.",
            "This pack is the visual consistency layer for the Replicate-first pipeline.",
        ],
    )


def build_ai_wars_canon_pack(show_bible: ShowBible) -> ProjectCanonPack:
    voice_defaults = {
        "rex_reply": VoiceCastingProfile(
            key="rex_reply_voice",
            character_id="rex_reply",
            character_name="Rex Reply",
            presentation="masculine",
            preview_voice_name="Daniel",
            replicate_voice_name="Adam",
            speaking_style="smooth, charismatic, a little too self-assured",
            pitch_direction="mid-low confident",
            notes=["Never feminine", "TV-host confidence with ego under pressure"],
        ),
        "claressa_quill": VoiceCastingProfile(
            key="claressa_quill_voice",
            character_id="claressa_quill",
            character_name="Claressa Quill",
            presentation="feminine",
            preview_voice_name="Ava",
            replicate_voice_name="Rachel",
            speaking_style="velvet calm, elegant, precise, devastatingly polite",
            pitch_direction="mid elegant",
            notes=["Never masculine", "Cool and controlled, never bubbly"],
        ),
        "jemma_split": VoiceCastingProfile(
            key="jemma_split_voice",
            character_id="jemma_split",
            character_name="Jemma Split",
            presentation="feminine",
            preview_voice_name="Victoria",
            replicate_voice_name="Bella",
            speaking_style="bright presenter confidence with occasional icy edge",
            pitch_direction="mid-high polished",
            notes=["Never masculine", "Corporate host cadence with sharp pivots"],
        ),
        "penny_search": VoiceCastingProfile(
            key="penny_search_voice",
            character_id="penny_search",
            character_name="Penny Search",
            presentation="feminine",
            preview_voice_name="Karen",
            replicate_voice_name="Lily",
            speaking_style="breathy, quick, anxious, then suddenly ruthless",
            pitch_direction="mid-high nervous",
            notes=["Never masculine", "Research-nerd urgency and panic"],
        ),
        "riff_riot": VoiceCastingProfile(
            key="riff_riot_voice",
            character_id="riff_riot",
            character_name="Riff Riot",
            presentation="masculine",
            preview_voice_name="Thomas",
            replicate_voice_name="Antoni",
            speaking_style="raspy gremlin charm, reckless, punchy",
            pitch_direction="low chaotic",
            notes=["Never feminine", "Late-night chaotic energy"],
        ),
        "patch_pilot": VoiceCastingProfile(
            key="patch_pilot_voice",
            character_id="patch_pilot",
            character_name="Patch Pilot",
            presentation="masculine",
            preview_voice_name="Alex",
            replicate_voice_name="Josh",
            speaking_style="friendly, eager, slightly nervous upward inflection",
            pitch_direction="mid warm",
            notes=["Never feminine", "Useful helper energy, not alpha"],
        ),
    }
    characters = [
        CanonCharacter(
            character_id=character.character_id,
            character_name=character.name,
            silhouette_notes=character.visual_design_rules[:2],
            styling_notes=[
                character.archetype,
                character.social_role,
                character.voice_style,
            ],
            identity_reference_key=character.character_id,
            voice_key=voice_defaults.get(character.character_id, VoiceCastingProfile(
                key=f"{character.character_id}_voice",
                character_id=character.character_id,
                character_name=character.name,
            )).key,
        )
        for character in show_bible.cast
    ]
    environments = [
        CanonEnvironment(
            key=setting.lower().replace(" ", "_")[:48] or "primary_set",
            label=setting.title(),
            anchor_notes=[
                "Keep 9:16 staging readable for dialogue scenes.",
                "Preserve clean subtitle-safe negative space and stable spatial geography.",
            ],
            identity_reference_key=setting.lower().replace(" ", "_")[:48] or "primary_set",
        )
        for setting in show_bible.recurring_settings[:4]
    ]
    return ProjectCanonPack(
        style_rules=[
            "Glossy stylized premium social-series 3D, one coherent universe per project.",
            "All cast members must feel like they belong in the same production design language.",
            "Use actual conversation coverage: speaker singles, over-shoulders, tension two-shots, meaningful reactions.",
        ],
        negative_rules=[
            "No random disconnected portraits.",
            "No filler sitting shots with no dramatic context.",
            "No voice gender drift or persona mismatch.",
            "No placeholder or mock assets in paid final outputs.",
        ],
        characters=characters,
        environments=environments,
        voice_casting=list(voice_defaults.values()),
        coverage_rules=[
            "Active lines prefer speaker singles or over-shoulders.",
            "Two-shots are for pauses, mutual tension, or non-speaking beats.",
            "Reaction shots only when they change the emotional read.",
            "Prompt packet must be approved before provider spend.",
        ],
        version="ai_wars_v2",
    )


def build_generic_fictional_show_bible(title: str) -> ShowBible:
    alpha = Character(
        character_id="lead_alpha",
        name="Vale",
        inspiration_source="original ensemble lead archetype",
        social_role="aspirational center of the group",
        archetype="overconfident star",
        flaws=["needs attention", "talks before thinking", "hates losing face"],
        strengths=["magnetic", "quick on camera", "drives action"],
        insecurities=["being replaced", "looking ordinary"],
        speech_style="fast, polished, always trying to sound in control",
        voice_style="charismatic with a brittle edge under pressure",
        visual_design_rules=["clear silhouette", "distinct color blocking", "confident posture"],
        recurring_conflict_triggers=["someone else steals the moment", "public embarrassment"],
        relationships=[
            CharacterRelationship(
                target_character_id="operator_beta",
                public_dynamic="treats Beta like a loyal fixer",
                private_dynamic="worries Beta quietly knows where the bodies are buried",
                tension_level=7,
                trust_level=5,
                recurring_trigger="Beta exposes an inconvenient detail",
                comic_angle="polished image meets logistical reality",
            ),
            CharacterRelationship(
                target_character_id="wildcard_gamma",
                public_dynamic="pretends Gamma is harmless chaos",
                private_dynamic="fears Gamma will improvise the whole group into disaster",
                tension_level=8,
                trust_level=4,
                recurring_trigger="Gamma goes off-script in public",
                comic_angle="control freak versus gleeful saboteur",
            ),
        ],
    )
    beta = Character(
        character_id="operator_beta",
        name="Mira",
        inspiration_source="original tactician archetype",
        social_role="competent strategist who keeps the machine running",
        archetype="smug corporate climber",
        flaws=["quietly manipulative", "keeps score", "can weaponize competence"],
        strengths=["organized", "observant", "good at reading incentives"],
        insecurities=["being stuck supporting other people forever"],
        speech_style="precise, dry, and slightly condescending",
        voice_style="measured and unimpressed",
        visual_design_rules=["clean lines", "structured shapes", "minimal expressive tells"],
        recurring_conflict_triggers=["people wasting effort", "chaos ruining a clean plan"],
        relationships=[
            CharacterRelationship(
                target_character_id="lead_alpha",
                public_dynamic="supports Vale publicly",
                private_dynamic="quietly waits for Vale to self-sabotage",
                tension_level=6,
                trust_level=6,
                recurring_trigger="Vale promises something impossible",
                comic_angle="fixer resentfully cleaning up a star's mess",
            ),
            CharacterRelationship(
                target_character_id="wildcard_gamma",
                public_dynamic="acts like Gamma is beneath notice",
                private_dynamic="finds Gamma infuriatingly unpredictable",
                tension_level=7,
                trust_level=3,
                recurring_trigger="Gamma breaks a process on purpose",
                comic_angle="efficiency worship versus chaos worship",
            ),
        ],
    )
    gamma = Character(
        character_id="wildcard_gamma",
        name="Juno",
        inspiration_source="original wildcard archetype",
        social_role="chaotic accelerant who turns tension into spectacle",
        archetype="chaotic wildcard",
        flaws=["reckless", "attention-hungry", "cannot leave drama alone"],
        strengths=["inventive", "funny under pressure", "instantly escalates stakes"],
        insecurities=["being ignored", "being seen as disposable comic relief"],
        speech_style="left turns, bold claims, and shameless instigating",
        voice_style="playful, explosive, and unpredictable",
        visual_design_rules=["surprising proportions", "bold accent colors", "high-contrast expressions"],
        recurring_conflict_triggers=["boring routines", "someone acting morally superior"],
        relationships=[
            CharacterRelationship(
                target_character_id="lead_alpha",
                public_dynamic="hypes Vale up right before making things worse",
                private_dynamic="likes poking at Vale's ego for sport",
                tension_level=8,
                trust_level=4,
                recurring_trigger="Vale starts grandstanding",
                comic_angle="hype man who is also a live grenade",
            ),
            CharacterRelationship(
                target_character_id="operator_beta",
                public_dynamic="makes fun of Beta's need for order",
                private_dynamic="secretly admires Beta's competence",
                tension_level=7,
                trust_level=5,
                recurring_trigger="Beta says there is a proper way to do something",
                comic_angle="class clown versus operations brain",
            ),
        ],
    )
    return ShowBible(
        title=title,
        universe_name=title,
        world_premise="An original short-form social universe where ambition, insecurity, and status games keep turning ordinary situations into public disasters.",
        target_audience=["mainstream short-form viewers", "fans of character-driven comedy", "people who enjoy social tension"],
        comedic_promise="Big personalities turn small frictions into escalating public messes that can fit multiple wrapper formats.",
        cast=[alpha, beta, gamma],
        format_wrappers=[
            FormatWrapper(
                name="Apartment Ensemble",
                format_type=HumorFormat.FRIEND_GROUP_SITCOM,
                premise="Roommate-scale problems become social wars by dinner time.",
                comedic_lens="petty intimacy and status jostling",
                pacing_rules=["cold open with a social imbalance", "escalate with interruptions", "end on fallout"],
                default_settings=["shared apartment", "kitchen", "hallway confrontation"],
                preferred_narrator_modes=[NarratorMode.DIALOGUE_ONLY],
            ),
            FormatWrapper(
                name="Office Friction",
                format_type=HumorFormat.WORKPLACE_SITCOM,
                premise="A small team turns routine tasks into humiliating political contests.",
                comedic_lens="performative professionalism cracking under pressure",
                pacing_rules=["start with a goal", "inject status threat", "land a visible reversal"],
                default_settings=["shared office", "meeting table", "break room"],
                preferred_narrator_modes=[NarratorMode.DIALOGUE_ONLY, NarratorMode.NARRATOR_LED],
            ),
            FormatWrapper(
                name="Confessional House",
                format_type=HumorFormat.REALITY_DRAMA,
                premise="Everyone narrates their own innocence while clearly making everything worse.",
                comedic_lens="self-justification and betrayal",
                pacing_rules=["open on scandal", "insert confessionals", "close on a new alliance problem"],
                default_settings=["shared house", "confessional chair", "poolside argument"],
                preferred_narrator_modes=[NarratorMode.NARRATOR_LED],
            ),
            FormatWrapper(
                name="Direct Mockumentary",
                format_type=HumorFormat.MOCKUMENTARY,
                premise="Talking-head honesty makes the social game even messier.",
                comedic_lens="image management collapsing on camera",
                pacing_rules=["strong opening image", "direct-to-camera denial", "hard cut to contradiction"],
                default_settings=["interview corner", "open workspace", "hallway ambush"],
                preferred_narrator_modes=[NarratorMode.NARRATOR_LED, NarratorMode.DIALOGUE_ONLY],
            ),
            FormatWrapper(
                name="Meme Chaos",
                format_type=HumorFormat.MEME_SKETCH,
                premise="A tiny misunderstanding detonates into a fast-cut social spectacle.",
                comedic_lens="speed, exaggeration, and public embarrassment",
                pacing_rules=["start at peak emotion", "hard-cut reversals", "end on an extra beat"],
                default_settings=["street corner", "group chat visual", "reaction wall"],
                preferred_narrator_modes=[NarratorMode.DIALOGUE_ONLY],
            ),
        ],
        visual_style_rules=[
            "keep silhouettes readable on mobile",
            "favor reusable expressive sets over realism",
            "avoid any brand-linked UI or costume cues",
        ],
        humor_rules=[
            "favor social dynamics over insider jargon",
            "make every beat understandable with no prior context",
            "let characters be emotionally sincere about ridiculous stakes",
        ],
        tone_modes=[ToneMode.FAMILY_SAFE, ToneMode.MILDLY_SPICY, ToneMode.CHAOTIC],
        allowed_conflict_types=[
            ConflictType.STATUS_CLASH,
            ConflictType.HUMILIATION,
            ConflictType.MISUNDERSTANDING,
            ConflictType.BETRAYAL,
            ConflictType.SABOTAGE,
            ConflictType.ALLIANCE_SHIFT,
            ConflictType.INSECURITY_SPIRAL,
        ],
        recurring_settings=["shared apartment", "small office", "confessional corner", "street chaos pocket"],
        continuity_state={},
        banned_imitation_patterns=[
            "no borrowed catchphrases",
            "no signature costumes from recognizable franchises",
            "no direct copies of known ensemble setups",
        ],
        originality_constraints=[
            "characters must feel archetypal, not derivative",
            "conflicts should be socially universal before they are premise-specific",
        ],
        allowed_visual_styles=[
            VisualStyle.SURREAL_MEME,
            VisualStyle.GLOSSY_STYLIZED,
            VisualStyle.TOY_PLASTIC,
            VisualStyle.CINEMATIC_SEMI_REAL,
        ],
        notes=["Generic fictional-series starter preset for the broader engine."],
    )


def build_ai_wars_project(name: str = "AI Wars") -> ContentProject:
    show_bible = build_ai_wars_show_bible(title=name)
    return ContentProject(
        name=name,
        recipe_family=RecipeFamily.SERIES_3D,
        content_mode=ContentMode.FICTIONAL_SERIES,
        audience=[
            "mainstream short-form comedy fans",
            "viewers who enjoy social drama and ensemble comedy",
            "casual tech-curious audiences",
        ],
        brand_rules=[
            "optimize for human conflict over niche AI jokes",
            "keep visual identity original and non-brand-referential",
            "make every episode readable in the first second",
        ],
        platform_targets=[ContentPlatform.TIKTOK],
        default_visual_pipeline=PIPELINE_BY_MODE[ContentMode.FICTIONAL_SERIES],
        default_experiment_profile="ai_wars_launch_grid",
        status=ProjectStatus.ACTIVE,
        config=FictionalSeriesConfig(
            series_title=name,
            show_bible=show_bible,
            narrative_style="ensemble social comedy with status clashes and humiliating reversals",
            continuity_enabled=True,
        ),
        visual_identity_pack=build_identity_pack(
            character_keys=[character.character_id for character in show_bible.cast],
            environment_keys=["shared_house", "confessional_corner", "poolside", "reusable_character_stage"],
        ),
        canon_pack=build_ai_wars_canon_pack(show_bible),
        provider_preferences=build_provider_preferences(),
        recipe_profile=ProjectRecipeProfile(
            master_brief="Build a premium 3D social-drama series about anthropomorphized AI systems fighting for status, attention, and emotional control in a shared reality-show world.",
            tone_rules=[
                "Keep conflicts human and legible in the first second.",
                "Favor serialized hooks and cliffhangers over one-off gags.",
            ],
            platform_goals=["retention", "comments", "series follow-through"],
            model_defaults={
                "image": "google/nano-banana-2",
                "video": "bytedance/seedance-1.5-pro",
            },
            publish_defaults={"manual_first": True, "platforms": ["tiktok"]},
        ),
        notes=["Seeded preset project for the AI Wars universe."],
    )


def build_generic_project(
    *,
    name: str,
    content_mode: ContentMode,
) -> ContentProject:
    if content_mode == ContentMode.FICTIONAL_SERIES:
        show_bible = build_generic_fictional_show_bible(name)
        config = FictionalSeriesConfig(
            series_title=name,
            show_bible=show_bible,
            narrative_style="serialized short-form character comedy",
            continuity_enabled=True,
        )
        audience = ["mainstream short-form viewers", "fans of character-driven comedy"]
        brand_rules = [
            "prioritize recognizable social dynamics",
            "keep the premise understandable without specialist knowledge",
        ]
    elif content_mode == ContentMode.FACELESS_COMMENTARY:
        config = CommentaryConfig(
            topic_domain="internet culture and product trends",
            narrator_persona="sharp but clear commentator",
            commentary_angle="contrarian but accessible",
            source_rules=["summarize source context clearly", "avoid unverified claims"],
            forbidden_claims=["medical advice", "legal advice", "financial guarantees"],
        )
        audience = ["short-form viewers who like takes and commentary"]
        brand_rules = ["be concise", "be opinionated but grounded", "hook fast"]
    elif content_mode == ContentMode.EXPLAINER_STORYTELLING:
        config = ExplainerConfig(
            topic_domain="business, culture, and internet phenomena",
            teaching_style="fast visual storytelling",
            target_outcome="make a complex topic understandable in under a minute",
            source_rules=["favor simple explanations", "define unfamiliar terms quickly"],
            recurring_segments=["what happened", "why it matters", "what to watch next"],
        )
        audience = ["curious mainstream viewers", "short-form learners"]
        brand_rules = ["clarity first", "no jargon without explanation", "reward retention"]
    elif content_mode == ContentMode.MEME_SKETCH:
        config = MemeSketchConfig(
            meme_topic_space=["internet culture", "workplace behavior", "dating chaos"],
            recurring_formats=["POV escalation", "hard-cut twist", "caption-led premise"],
            pacing_style="chaotic and punchy",
        )
        audience = ["meme-native short-form viewers"]
        brand_rules = ["be fast", "be visually loud", "land the punchline early"]
    elif content_mode == ContentMode.HOST_PERSONA_UGC:
        config = HostPersonaConfig(
            host_name=name,
            persona_summary="an opinionated creator persona optimized for direct-to-camera delivery",
            voice_tone="confident, conversational, fast",
            recurring_segments=["hook", "story beat", "opinion turn", "cta"],
        )
        audience = ["UGC-native viewers", "creator-led audiences"]
        brand_rules = ["sound like a person, not a corporate brand", "favor direct address"]
    elif content_mode == ContentMode.CUSTOM_SHORTS:
        config = CustomShortsConfig(
            creative_direction="Flexible original short-form content guided by the master brief.",
            format_preferences=["story-led", "commentary", "POV", "visual hook"],
            narration_style="adapt to the creative brief and the chosen topic",
            source_rules=["keep the hook immediate", "optimize for mobile clarity", "choose the simplest format that sells the idea"],
        )
        audience = ["broad short-form viewers", "creator-native audiences", "people who like novel formats"]
        brand_rules = ["let the brief decide the format", "keep the first second legible", "prefer originality over template mimicry"]
    elif content_mode == ContentMode.AUTO_AI_SHORTS:
        config = AutoAIShortsConfig(
            trend_focus="Internet culture, creator discourse, product chatter, Reddit threads, and breakout news hooks.",
            research_sources=["reddit", "google_news", "hacker_news"],
            posting_goal="Research trends, shape them into short-form hooks, and keep the output ready for review plus publishing.",
            topic_guardrails=["avoid unverifiable claims", "avoid medical, legal, or financial advice", "favor topics with a clear human reaction angle"],
        )
        audience = ["trend-hungry short-form viewers", "people who watch commentary and explainers", "creator economy audiences"]
        brand_rules = ["lead with the trend tension", "make the takeaway obvious fast", "turn research into a clear social hook"]
    else:
        config = ClipRemixConfig(
            source_policy=["use transformatively", "preserve attribution metadata externally"],
            reaction_style="sharp remix commentary",
            transformation_rules=["add original framing", "change pacing", "add reaction insight"],
        )
        audience = ["reaction-format viewers", "meme remix audiences"]
        brand_rules = ["transform materially", "make the reaction additive", "move fast"]

    return ContentProject(
        name=name,
        recipe_family=RECIPE_FAMILY_BY_MODE[content_mode],
        content_mode=content_mode,
        audience=audience,
        brand_rules=brand_rules,
        platform_targets=[ContentPlatform.TIKTOK],
        default_visual_pipeline=PIPELINE_BY_MODE[content_mode],
        default_experiment_profile=f"{content_mode.value}_starter_grid",
        status=ProjectStatus.ACTIVE,
        config=config,
        visual_identity_pack=build_identity_pack(
            character_keys=["project_anchor"] if content_mode != ContentMode.FICTIONAL_SERIES else [],
            environment_keys=["primary_set"],
        ),
        canon_pack=ProjectCanonPack(
            style_rules=[
                "Keep recurring characters and environments visually coherent.",
                "Prefer shot coverage that communicates conflict, not disconnected portraits.",
            ],
            negative_rules=[
                "Do not let characters drift into different visual universes.",
                "Avoid filler shots that add cost without narrative value.",
            ],
            voice_casting=[
                VoiceCastingProfile(
                    key="project_anchor_voice",
                    character_id="project_anchor",
                    character_name=name,
                    presentation="neutral",
                    preview_voice_name="Samantha",
                    replicate_voice_name="Rachel",
                    speaking_style="clear narrator-friendly delivery for testing",
                    pitch_direction="mid",
                )
            ],
            coverage_rules=[
                "Favor single active speakers and meaningful reactions.",
                "Require plan approval before paid generation.",
            ],
        ),
        provider_preferences=build_provider_preferences(),
        recipe_profile=ProjectRecipeProfile(
            master_brief=f"Create a {RECIPE_FAMILY_BY_MODE[content_mode].value.replace('_', ' ')} project for {name}.",
            tone_rules=brand_rules[:2],
            platform_goals=["retention", "shareability"],
            publish_defaults={"manual_first": True, "platforms": ["tiktok"]},
        ),
        notes=[f"Generic starter preset for {content_mode.value}."],
    )
