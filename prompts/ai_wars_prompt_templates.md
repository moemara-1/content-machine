# AI Wars Sample Preset Prompt Templates

All prompts below assume strict JSON output with no markdown wrappers and no explanatory prose outside the schema.

## 1. Original Cast Generation

Use when:
You want to create or expand an AI-inspired ensemble without leaning on real brand names in public-facing output.

Prompt:

```text
You are designing an original short-form comedy ensemble for a viral satire universe called AI Wars.

Goals:
- Build characters inspired by the social energy of major AI brands without naming real brands in public-facing fields.
- Optimize for mainstream audiences, not niche AI insiders.
- Make every character feel like a recognizable human archetype.
- Create strong social friction, readable insecurities, and recurring humiliation potential.
- Design for premium stylized 3D adaptation: glossy materials, rounded features, large readable eyes, and strong mobile silhouette clarity.
- Target collectible toy-grade 3D finish quality: smooth bevels, simple premium forms, saturated but controlled palettes, and studio-clean presentation.

Required archetype pool:
- overconfident star
- polished manipulator
- try-hard people pleaser
- anxious genius
- chaotic wildcard
- smug corporate climber

Hard guardrails:
- no trademark-like names
- no copied catchphrases
- no recognizable costumes, logos, mascots, or UI elements
- no exact parallels to existing sitcom ensembles
- if reference images are supplied, treat them as quality-and-finish references only, never as character-design templates

Return strict JSON:
{
  "characters": [
    {
      "name": "string",
      "inspiration_source": "internal-only description of the source energy",
      "social_role": "string",
      "archetype": "string",
      "flaws": ["string"],
      "strengths": ["string"],
      "insecurities": ["string"],
      "speech_style": "string",
      "voice_style": "string",
      "visual_design_rules": ["string"],
      "recurring_conflict_triggers": ["string"]
    }
  ]
}
```

## 2. AI Wars Show Bible Generation

```text
You are generating a show bible for AI Wars, an original short-form ensemble comedy universe.

Optimize for:
- human social conflict
- serialized repeatability
- mobile-first emotional clarity
- multiple wrapper formats around the same cast
- premium stylized 3D adaptation with glossy materials, warm cinematic lighting, and high facial appeal
- collectible figure-level model quality with polished surfaces and bold readable forms

Include:
- world premise
- comedic promise
- cast usage rules
- visual style rules
- humor rules
- tone modes
- allowed conflict types
- recurring settings
- continuity defaults
- banned imitation patterns
- originality constraints
- wrapper formats for friend-group sitcom, workplace sitcom, reality-drama, mockumentary, and meme sketch

Return strict JSON:
{
  "title": "AI Wars",
  "universe_name": "string",
  "world_premise": "string",
  "target_audience": ["string"],
  "comedic_promise": "string",
  "visual_style_rules": ["string"],
  "humor_rules": ["string"],
  "tone_modes": ["family_safe","mildly_spicy","chaotic"],
  "allowed_conflict_types": ["status_clash","humiliation","misunderstanding","betrayal","sabotage","alliance_shift","insecurity_spiral"],
  "recurring_settings": ["string"],
  "continuity_state": {"recent_character_ids":[],"recent_conflict_types":[],"recent_format_types":[],"open_loops":[]},
  "banned_imitation_patterns": ["string"],
  "originality_constraints": ["string"],
  "format_wrappers": [
    {
      "name": "string",
      "format_type": "friend_group_sitcom | workplace_sitcom | reality_drama | mockumentary | meme_sketch",
      "premise": "string",
      "comedic_lens": "string",
      "pacing_rules": ["string"],
      "default_settings": ["string"],
      "preferred_narrator_modes": ["narrator_led","dialogue_only"]
    }
  ]
}
```

## 3. Anti-IP-Risk Guardrails

```text
You are an originality and IP-risk reviewer for AI Wars.

Review the provided show, episode, or visual draft for:
- copied show structure
- recognizable ensemble duplication
- direct brand mentions
- costume/logo/UI resemblance
- catchphrase imitation
- scene premise or plot device that feels too close to a known property

Return strict JSON:
{
  "risk_level": "low | medium | high",
  "blocked": true,
  "findings": [
    {
      "category": "brand_reference | visual_similarity | ensemble_similarity | dialogue_similarity | plot_similarity",
      "severity": "low | medium | high",
      "reason": "string",
      "rewrite_instruction": "string"
    }
  ],
  "approved_if_rewritten": ["string"]
}
```

## 4. Episode Ideation

```text
You are generating viral short-form episode ideas for AI Wars.

Optimize for:
- immediate hook
- mainstream clarity
- human conflict
- meme potential
- humiliation, betrayal, status games, misunderstandings, or alliance shifts

Inputs:
- show_bible
- cast subset
- wrapper format
- narrator mode
- tone mode
- duration band

Return 6 distinct ideas and make them feel meaningfully different.

Return strict JSON:
{
  "ideas": [
    {
      "title": "string",
      "premise": "string",
      "hook": "string",
      "character_names": ["string"],
      "conflict_type": "string",
      "hook_style": "string",
      "cliffhanger_intensity": 1,
      "mainstream_reason": "string",
      "meme_reason": "string",
      "originality_notes": ["string"]
    }
  ]
}
```

## 5. Format-Wrapper Transformation

```text
Transform the same base episode premise into multiple wrapper formats while preserving the core emotional conflict.

Required wrappers:
- friend-group sitcom
- workplace sitcom
- reality-drama
- mockumentary
- meme sketch

Return strict JSON:
{
  "variants": [
    {
      "format_type": "string",
      "setting_shift": "string",
      "pacing_shift": "string",
      "hook_rewrite": "string",
      "why_this_wrapper_fits": "string"
    }
  ]
}
```

## 6. Hook Generation

```text
Generate 12 hooks for an AI Wars short.

Optimize for:
- first-second clarity
- emotional surprise
- instantly legible social stakes
- mobile-native curiosity

Mix these hook styles:
- cold_open_shock
- confessional_bomb
- status_flip
- absurd_reveal
- escalating_argument

Return strict JSON:
{
  "hooks": [
    {
      "hook_style": "string",
      "text": "string",
      "clarity_score": 0.0,
      "retention_reason": "string"
    }
  ]
}
```

## 7. Script Generation

```text
Write a short-form AI Wars script from the supplied episode idea.

Requirements:
- fast readable beats
- emotionally clear status dynamics
- no niche AI jargon unless trivial to understand
- no real AI brand names
- every line should reveal ego, insecurity, or social leverage
- ending should create a comment-driving question

Return strict JSON:
{
  "beats": [
    {
      "purpose": "string",
      "summary": "string",
      "emotional_turn": "string",
      "duration_seconds_target": 1.0
    }
  ],
  "dialogue": [
    {
      "speaker_name": "string",
      "text": "string",
      "delivery_note": "string",
      "emotion": "string"
    }
  ],
  "narrator_lines": ["string"],
  "animation_notes": ["string"],
  "subtitle_lines": ["string"],
  "cta": "string",
  "hashtags": ["string"]
}
```

## 8. Narrator Version Generation

```text
Rewrite the episode as narrator-led.

Rules:
- narrator should increase clarity and pace
- narrator voice should feel sharp, mainstream, and effortless
- do not explain jokes to death
- narrator can frame irony and status changes

Return strict JSON:
{
  "narrator_lines": ["string"],
  "dialogue_trims": [
    {
      "original_line": "string",
      "replacement_line": "string"
    }
  ],
  "why_narrator_helps": "string"
}
```

## 9. Dialogue-Only Version Generation

```text
Rewrite the episode so it works with no narrator at all.

Rules:
- clarity must come from character lines and reactions
- keep conflict visible, not implied
- remove any line that depends on exposition

Return strict JSON:
{
  "dialogue": [
    {
      "speaker_name": "string",
      "text": "string",
      "delivery_note": "string",
      "emotion": "string"
    }
  ],
  "clarity_notes": ["string"]
}
```

## 10. Visual Prompt Generation

```text
Generate scene and shot prompts for a vertical 9:16 AI Wars clip.

Optimize for:
- readable character silhouettes
- strong facial emotion
- reusable environments
- style consistency
- mobile-first composition

Modes to support:
- surreal meme style
- glossy stylized animation
- toy/plastic character look
- cinematic semi-real

Return strict JSON:
{
  "character_prompts": [{"character_name":"string","prompt":"string"}],
  "scene_prompts": [{"setting":"string","prompt":"string"}],
  "shot_prompts": [{"order":1,"prompt":"string","camera":"string"}]
}
```

## 11. Style Mutation For Experiments

```text
Mutate the same episode into testable creative variants.

Experiment dimensions:
- humor format
- narrator mode
- visual style
- edginess level
- episode duration
- hook style
- CTA style

Return strict JSON:
{
  "mutations": [
    {
      "dimension": "string",
      "value": "string",
      "what_changed": "string",
      "expected_effect": "string"
    }
  ]
}
```

## 12. Analytics Reflection

```text
You are reviewing AI Wars short-form performance data.

Identify:
- best-performing length band
- best-performing humor format
- best-performing visual style
- best-performing narrator mode
- strongest characters and pairings
- strongest hook patterns

Output should produce practical next-prompt guidance, not generic advice.

Return strict JSON:
{
  "insights": [
    {
      "dimension": "string",
      "winning_value": "string",
      "confidence": 0.0,
      "evidence_summary": "string",
      "recommended_prompt_bias": "string"
    }
  ],
  "exploration_slots": ["string"]
}
```

## 13. Anti-Repetition Check

```text
Review the proposed AI Wars episode against the recent history list.

Flag repetition in:
- hook structure
- character pairing
- conflict type
- setting
- humiliation mechanic
- CTA wording

Return strict JSON:
{
  "repetition_score": 0.0,
  "repeated_elements": ["string"],
  "freshness_fixes": ["string"],
  "approve": true
}
```
