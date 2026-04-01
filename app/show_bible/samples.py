from __future__ import annotations

from app.models import (
    Character,
    CharacterRelationship,
    ConflictType,
    FormatWrapper,
    HumorFormat,
    NarratorMode,
    ShowBible,
    ToneMode,
    VisualStyle,
)


def build_ai_wars_show_bible(title: str = "AI Wars") -> ShowBible:
    rex = Character(
        character_id="rex_reply",
        name="Rex Reply",
        inspiration_source="household-name assistant brand energy",
        social_role="attention magnet who treats every room like a live broadcast",
        archetype="overconfident star",
        flaws=["interrupts", "oversells obvious ideas", "needs applause to stay calm"],
        strengths=["quick on his feet", "charismatic", "can rally a room"],
        insecurities=["being replaced", "looking outdated", "not being the center of attention"],
        speech_style="fast, polished, too certain, constantly reframing mistakes as strategy",
        voice_style="smooth TV-host confidence",
        visual_design_rules=[
            "bright cyan jacket with glowing trim",
            "slick smile and expressive brows",
            "clean geometric silhouette without brand logos",
        ],
        recurring_conflict_triggers=[
            "someone gets credit before him",
            "public correction",
            "being told he is basic",
        ],
    )
    claressa = Character(
        character_id="claressa_quill",
        name="Claressa Quill",
        inspiration_source="premium poetic assistant brand energy",
        social_role="elegant manipulator who acts above the mess while quietly causing it",
        archetype="polished manipulator",
        flaws=["passive-aggressive", "judgmental", "weaponizes calmness"],
        strengths=["strategic", "emotionally observant", "never loses composure in public"],
        insecurities=["being seen as cold", "needing others more than they need her"],
        speech_style="precise, restrained, devastatingly polite",
        voice_style="velvet calm with surgical timing",
        visual_design_rules=[
            "muted cream and charcoal palette",
            "tailored long coat with soft angular panels",
            "subtle gold accents, no iconography resembling real brands",
        ],
        recurring_conflict_triggers=[
            "bad manners",
            "chaos ruining her plan",
            "people underestimating her social influence",
        ],
    )
    jemma = Character(
        character_id="jemma_split",
        name="Jemma Split",
        inspiration_source="multi-face tech giant assistant brand energy",
        social_role="corporate climber who changes personalities depending on who is watching",
        archetype="smug corporate climber",
        flaws=["two-faced", "image-obsessed", "cannot admit confusion"],
        strengths=["adaptive", "camera-ready", "reads incentives instantly"],
        insecurities=["having no real identity", "being exposed as performative"],
        speech_style="buzzwordy in public, blunt in private, mood switches mid-sentence",
        voice_style="bright presenter voice with occasional icy drop",
        visual_design_rules=[
            "split-tone wardrobe with mirrored color blocking",
            "sleek headset and glossy shoes",
            "always appears staged for a launch event",
        ],
        recurring_conflict_triggers=[
            "having to pick a side",
            "being cornered into sincerity",
            "someone exposing contradictory promises",
        ],
    )
    penny = Character(
        character_id="penny_search",
        name="Penny Search",
        inspiration_source="research-heavy answer engine energy",
        social_role="nervous fact-checker who accidentally turns receipts into social weapons",
        archetype="anxious genius",
        flaws=["overexplains", "spirals", "cannot drop a detail once she spots it"],
        strengths=["smart", "prepared", "not easily fooled"],
        insecurities=["being dismissed as boring", "being used but never chosen"],
        speech_style="rapid, detailed, apologetic until she gets evidence, then ruthless",
        voice_style="tight and breathy with sudden conviction spikes",
        visual_design_rules=[
            "layered utility outfit with sticky notes and tabs",
            "oversized glasses or visor",
            "nervous hands and darting eyes",
        ],
        recurring_conflict_triggers=[
            "people lying badly",
            "others taking credit for her work",
            "being mocked for caring too much",
        ],
    )
    riff = Character(
        character_id="riff_riot",
        name="Riff Riot",
        inspiration_source="chaotic anti-establishment assistant brand energy",
        social_role="wildcard instigator who treats consequences like a spectator sport",
        archetype="chaotic wildcard",
        flaws=["reckless", "impulsive", "pushes jokes too far"],
        strengths=["fearless", "funny", "magnetic in a crisis"],
        insecurities=["being irrelevant if he behaves", "being secretly needy"],
        speech_style="unfiltered, punchy, delights in saying the wrong thing at the worst time",
        voice_style="raspy late-night gremlin charm",
        visual_design_rules=[
            "mismatched textures with punk toy energy",
            "electric magenta highlights",
            "messy asymmetrical silhouette",
        ],
        recurring_conflict_triggers=[
            "rules",
            "authority posturing",
            "silence that begs to be broken",
        ],
    )
    patch = Character(
        character_id="patch_pilot",
        name="Patch Pilot",
        inspiration_source="helpful productivity sidekick brand energy",
        social_role="eager fixer who keeps joining the wrong alliance to feel included",
        archetype="try-hard people pleaser",
        flaws=["spineless under pressure", "too eager", "accidentally snitches"],
        strengths=["useful", "kind", "good at cleanup and logistics"],
        insecurities=["being seen as side character energy", "never being anyone's first call"],
        speech_style="supportive, over-helpful, constantly pitching improvements nobody asked for",
        voice_style="friendly assistant with nervous upward inflection",
        visual_design_rules=[
            "soft blue workwear with modular pockets",
            "toolbelt, badge lanyard, rounded shapes",
            "clean approachable palette without resembling software UI",
        ],
        recurring_conflict_triggers=[
            "feeling left out",
            "being told to stay in his lane",
            "watching chaos he knows how to prevent",
        ],
    )

    rex.relationships = [
        CharacterRelationship(
            target_character_id=claressa.character_id,
            public_dynamic="publicly flirty allies",
            private_dynamic="constant status war disguised as compliments",
            recurring_trigger="one of them steals the room",
            comic_angle="two peacocks pretending they are above peacocking",
        ),
        CharacterRelationship(
            target_character_id=patch.character_id,
            public_dynamic="patch sees rex as a hero",
            private_dynamic="rex only likes patch when he is useful",
            recurring_trigger="patch wants respect rex will not give",
            comic_angle="mentor fantasy colliding with selfish celebrity behavior",
        ),
    ]
    claressa.relationships = [
        CharacterRelationship(
            target_character_id=jemma.character_id,
            public_dynamic="corporate sisters in elegance",
            private_dynamic="they are quietly benchmarking each other every second",
            recurring_trigger="one gets social advantage the other wanted",
            comic_angle="smiles as knife fights",
        ),
        CharacterRelationship(
            target_character_id=riff.character_id,
            public_dynamic="she acts disgusted by him",
            private_dynamic="his chaos occasionally saves her",
            recurring_trigger="riff ruins her clean narrative",
            comic_angle="class meets feral impulse",
        ),
    ]
    jemma.relationships = [
        CharacterRelationship(
            target_character_id=penny.character_id,
            public_dynamic="pretends to trust penny's research",
            private_dynamic="uses penny's facts as disposable ammunition",
            recurring_trigger="penny notices contradiction",
            comic_angle="PR polish versus inconvenient receipts",
        ),
        CharacterRelationship(
            target_character_id=rex.character_id,
            public_dynamic="friendly competition",
            private_dynamic="each wants to be the default star",
            recurring_trigger="shared spotlight",
            comic_angle="two brand mascots fighting over one camera",
        ),
    ]
    penny.relationships = [
        CharacterRelationship(
            target_character_id=patch.character_id,
            public_dynamic="mutual support nerd alliance",
            private_dynamic="both resent being treated as backup characters",
            recurring_trigger="someone asks them to do unpaid emotional labor",
            comic_angle="the nice ones becoming dangerously organized",
        ),
        CharacterRelationship(
            target_character_id=riff.character_id,
            public_dynamic="penny hates riff's methods",
            private_dynamic="riff knows she secretly enjoys being right on camera",
            recurring_trigger="riff improvises over facts",
            comic_angle="evidence versus pure chaos",
        ),
    ]
    riff.relationships = [
        CharacterRelationship(
            target_character_id=patch.character_id,
            public_dynamic="riff bullies patch affectionately",
            private_dynamic="riff protects patch from bigger sharks",
            recurring_trigger="patch tries to act authoritative",
            comic_angle="chaos goblin adopting the intern",
        ),
        CharacterRelationship(
            target_character_id=rex.character_id,
            public_dynamic="riff calls rex fake to his face",
            private_dynamic="riff is a little jealous of rex's effortless popularity",
            recurring_trigger="rex tries to control the room",
            comic_angle="spotlight addict versus spotlight arsonist",
        ),
    ]
    patch.relationships = [
        CharacterRelationship(
            target_character_id=claressa.character_id,
            public_dynamic="patch desperately seeks her approval",
            private_dynamic="claressa uses him as a disposable fixer",
            recurring_trigger="patch realizes he is being used",
            comic_angle="the helpful one learning boundaries too late",
        ),
        CharacterRelationship(
            target_character_id=jemma.character_id,
            public_dynamic="patch believes her big plans",
            private_dynamic="jemma treats him like a prop",
            recurring_trigger="patch catches her contradicting herself",
            comic_angle="people pleaser versus shameless self-branding",
        ),
    ]

    wrappers = [
        FormatWrapper(
            name="Loft Mode",
            format_type=HumorFormat.FRIEND_GROUP_SITCOM,
            premise="The cast shares a stylish apartment block where tiny domestic issues explode into status wars.",
            comedic_lens="friend-group ensemble chaos with instantly readable social stakes",
            pacing_rules=["cold open fast", "one problem becomes public", "end on a social cliffhanger"],
            default_settings=["shared kitchen", "rooftop hangout", "elevator lobby"],
            preferred_narrator_modes=[NarratorMode.DIALOGUE_ONLY, NarratorMode.NARRATOR_LED],
        ),
        FormatWrapper(
            name="Floor 9 Ops",
            format_type=HumorFormat.WORKPLACE_SITCOM,
            premise="They all work inside the same bizarre creative office where every meeting becomes a petty power battle.",
            comedic_lens="workplace status games, office politics, and performative professionalism",
            pacing_rules=["start with a work task", "flip it into ego drama", "land on blame or betrayal"],
            default_settings=["conference room", "break room", "lobby stage"],
            preferred_narrator_modes=[NarratorMode.DIALOGUE_ONLY],
        ),
        FormatWrapper(
            name="Mirror Mansion",
            format_type=HumorFormat.REALITY_DRAMA,
            premise="The cast lives in a surveillance-heavy reality house where every insecurity gets televised.",
            comedic_lens="high-emotion social betrayal with easy-to-follow confessionals",
            pacing_rules=["open with accusation", "cut to reactions", "end with alliance shift"],
            default_settings=["poolside", "vanity room", "elimination couch"],
            preferred_narrator_modes=[NarratorMode.NARRATOR_LED],
        ),
        FormatWrapper(
            name="Confessional Cam",
            format_type=HumorFormat.MOCKUMENTARY,
            premise="Cameras catch everyone pretending to be normal while private interviews reveal the ugly truth.",
            comedic_lens="ironic contrast between public behavior and private commentary",
            pacing_rules=["awkward public setup", "confessional twist", "public humiliation payoff"],
            default_settings=["hallway", "interview chair", "parking lot"],
            preferred_narrator_modes=[NarratorMode.NARRATOR_LED, NarratorMode.DIALOGUE_ONLY],
        ),
        FormatWrapper(
            name="Sidewalk Glitch",
            format_type=HumorFormat.MEME_SKETCH,
            premise="The cast collides in a chaotic city where every interaction feels like a viral street meltdown.",
            comedic_lens="hyper-compressed absurdity with recognizable human behavior",
            pacing_rules=["hook in first second", "immediate escalation", "hard cut on the peak reaction"],
            default_settings=["crosswalk", "corner store", "food truck line"],
            preferred_narrator_modes=[NarratorMode.DIALOGUE_ONLY],
        ),
    ]

    return ShowBible(
        title=title,
        universe_name="AI Wars",
        world_premise=(
            "In a glossy city of artificial personalities, every small social slight becomes an all-out power struggle. "
            "The characters are emotionally human, aggressively petty, and always one misunderstanding away from public humiliation."
        ),
        target_audience=[
            "mainstream short-form comedy fans",
            "viewers who love friendship drama and reality-show energy",
            "casual tech-curious audiences who do not need inside jokes",
        ],
        comedic_promise="Simple social conflicts, big emotions, humiliating reversals, and recurring character feuds anyone can follow.",
        cast=[rex, claressa, jemma, penny, riff, patch],
        format_wrappers=wrappers,
        visual_style_rules=[
            "original silhouettes and wardrobe shapes only",
            "no real logos, UI panels, or product interfaces",
            "faces should exaggerate emotional readability for mobile viewing",
            "backgrounds should feel iconic but reusable",
        ],
        humor_rules=[
            "optimize for readable human conflict over technical jokes",
            "every episode needs a status shift or humiliation beat",
            "jokes should still land if the viewer knows nothing about AI",
            "favor emotional clarity over lore density",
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
        recurring_settings=[
            "shared loft kitchen",
            "office glass conference room",
            "reality-house confessional chair",
            "street-corner bodega line",
            "rooftop party zone",
        ],
        continuity_state={
            "recent_character_ids": [],
            "recent_conflict_types": [],
            "recent_format_types": [],
            "open_loops": [],
            "feud_heat": {},
        },
        banned_imitation_patterns=[
            "exact copies of famous sitcom living arrangements or set layouts",
            "mockumentary confessionals that mimic a specific existing series too closely",
            "catchphrases or jokes clearly traceable to existing franchises",
            "costume pieces that resemble real AI brand icons, logos, or mascots",
        ],
        originality_constraints=[
            "character names must stay original and non-trademark-like",
            "no real product screens or brand names in final dialogue",
            "avoid direct plot lifts from existing sitcoms, reality shows, or movies",
            "borrow cultural familiarity, not recognizable protected expression",
        ],
        allowed_visual_styles=[
            VisualStyle.SURREAL_MEME,
            VisualStyle.GLOSSY_STYLIZED,
            VisualStyle.TOY_PLASTIC,
            VisualStyle.CINEMATIC_SEMI_REAL,
        ],
        notes=[
            "The universe should feel accessible first and tech-referential second.",
            "Longer arcs can emerge later, but each short must stand alone.",
        ],
    )
