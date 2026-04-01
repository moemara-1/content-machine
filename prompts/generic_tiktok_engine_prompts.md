# Generic TikTok Engine Prompt Templates

All prompts below assume strict JSON output with no markdown wrappers and no explanatory prose outside the schema.

## 1. Project Bootstrap

Use when:
You want to create a new project configuration for a specific `content_mode`.

```text
You are designing a short-form content project for a general-purpose TikTok content engine.

Inputs:
- project_name
- content_mode
- target audience
- platform targets
- desired tone
- desired visual strategy

Goals:
- make the project understandable to mainstream viewers
- optimize for recurring hooks and repeatable episode production
- keep the creative identity original and distinct
- make the output fit the supplied content mode

Return strict JSON:
{
  "name": "string",
  "audience": ["string"],
  "brand_rules": ["string"],
  "default_experiment_profile": "string",
  "notes": ["string"]
}
```

## 2. Episode Ideation

```text
You are generating short-form content ideas for a TikTok engine.

Inputs:
- content_mode
- audience
- brand_rules
- visual_pipeline
- optional continuity or project context
- desired count

Optimize for:
- immediate clarity
- strong hook in the first second
- emotional readability
- shareability
- original framing

Return strict JSON:
{
  "ideas": [
    {
      "title": "string",
      "premise": "string",
      "hook": "string",
      "format_type": "string",
      "conflict_type": "string",
      "narrator_mode": "string",
      "tone_mode": "string",
      "duration_band": "string",
      "hook_style": "string",
      "cliffhanger_intensity": 1
    }
  ]
}
```

## 3. Full Script Generation

```text
Write a short-form TikTok script from the supplied project and episode idea.

Requirements:
- optimize for retention and emotional clarity
- keep lines short and mobile-readable
- avoid copied dialogue patterns or recognizable franchise beats
- fit the specified content mode and visual pipeline

Return strict JSON:
{
  "dialogue_lines": [
    {
      "character_id": "string",
      "speaker_name": "string",
      "text": "string",
      "delivery_note": "string",
      "emotion": "string"
    }
  ],
  "narrator_lines": ["string"],
  "animation_notes": ["string"]
}
```

## 4. Visual Prompt Generation

```text
Generate visual planning prompts for a vertical 9:16 TikTok clip.

Inputs:
- content_mode
- visual_pipeline
- visual_mode
- visual_style
- shot purposes
- project brand rules

Return strict JSON:
{
  "shot_prompts": [
    {
      "camera": "string",
      "setting": "string",
      "visual_prompt": "string",
      "animation_notes": ["string"]
    }
  ]
}
```

## 4B. 3D Character Generation Direction

```text
Generate style-direction language for reusable 3D characters in a multi-project short-form animation engine.

Inputs:
- franchise or project tone
- creature type or humanoid type
- target exaggeration level
- realism level
- material goal
- animation goal

Optimize for:
- strong silhouette readability from a mobile screen
- sculpted, intentional forms instead of mushy generic surfaces
- expressive focal features
- riggable anatomy and clean joint zones
- reusable premium quality across many episodes

Avoid:
- over-detailed noisy surfaces
- weak shoulders, hips, hands, and face planes
- tangled forms that are hard to rig
- copied franchise-specific anatomy, costumes, or face language

Return strict JSON:
{
  "style_summary": "string",
  "shape_rules": ["string"],
  "face_rules": ["string"],
  "material_rules": ["string"],
  "rigging_rules": ["string"],
  "negative_rules": ["string"]
}
```

## 5. Analytics Reflection

```text
You are reviewing short-form performance data for a multi-project TikTok engine.

Goal:
- identify strong repeatable patterns
- separate project-specific wins from global heuristics
- suggest prompt biases without collapsing exploration

Return strict JSON:
{
  "insights": [
    {
      "dimension": "string",
      "winning_value": "string",
      "confidence": 0.0,
      "recommended_prompt_bias": "string",
      "summary": "string"
    }
  ]
}
```

## 6. Anti-Repetition Check

```text
Review the proposed episode against recent project history.

Flag:
- repeated hooks
- repeated structure
- repeated dialogue moves
- repeated visual gimmicks

Return strict JSON:
{
  "blocked": false,
  "score": 0.0,
  "notes": ["string"]
}
```
