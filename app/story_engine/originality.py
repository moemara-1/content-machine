from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.project import ContentProject

DEFAULT_BANNED_REFERENCES = [
    "friends",
    "the office",
    "parks and recreation",
    "big bang theory",
    "succession",
    "mean girls",
    "love island",
    "keeping up with the kardashians",
    "chatgpt",
    "claude",
    "gemini",
    "openai",
    "anthropic",
    "google ai",
]


@dataclass
class OriginalityReport:
    score: float
    notes: list[str]
    blocked: bool


class OriginalityGuardrailService:
    def screen(self, project: ContentProject, *text_blocks: str) -> OriginalityReport:
        corpus = " ".join(block for block in text_blocks if block).lower()
        notes: list[str] = []
        risk_hits = 0

        for banned in DEFAULT_BANNED_REFERENCES:
            if banned in corpus:
                risk_hits += 1
                notes.append(f"Direct reference risk: '{banned}'")

        banned_patterns = project.show_bible.banned_imitation_patterns if project.show_bible else []
        for pattern in banned_patterns:
            trigger_words = [part for part in re.split(r"[^a-zA-Z]+", pattern.lower()) if len(part) > 4]
            if any(word in corpus for word in trigger_words[:2]):
                risk_hits += 0.5
                notes.append(f"Possible imitation drift around: '{pattern}'")

        for rule in project.brand_rules:
            if "no " in rule.lower() and any(token in corpus for token in rule.lower().split()):
                risk_hits += 0.2

        repeated_phrase_match = re.search(r"\b(\w+\s+\w+)\b(?:.*\b\1\b){2,}", corpus)
        if repeated_phrase_match:
            risk_hits += 0.5
            notes.append("Repeated catchphrase pattern detected")

        score = max(0.0, 1.0 - (0.18 * risk_hits))
        blocked = score < 0.45
        if not notes:
            notes.append("No obvious imitation risks detected in generated text.")
        return OriginalityReport(score=score, notes=notes, blocked=blocked)
