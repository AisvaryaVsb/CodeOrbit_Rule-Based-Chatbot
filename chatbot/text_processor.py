"""Deterministic text preprocessing, normalization, spelling correction, and keyword extraction."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List


@dataclass
class ProcessedText:
    """Structured output of text preprocessing."""

    raw_text: str
    normalized_text: str
    corrected_text: str
    tokens: List[str]
    keywords: List[str]
    corrections_applied: Dict[str, str]


class TextProcessor:
    """Handles case-insensitive normalization, punctuation cleanup, and typo fixes."""

    def __init__(self, keywords_path: str | Path) -> None:
        self.keywords_path = Path(keywords_path)
        self.spelling_corrections: Dict[str, str] = {}
        self.stop_words: set[str] = set()
        self.reload()

    def reload(self) -> None:
        """Load spelling correction dictionary and stop words from JSON."""
        if not self.keywords_path.exists():
            return
        with self.keywords_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        self.spelling_corrections = {
            k.lower(): v.lower() for k, v in data.get("spelling_corrections", {}).items()
        }
        self.stop_words = {w.lower() for w in data.get("stop_words", [])}

    @staticmethod
    def normalize(text: str) -> str:
        """Lowercase, normalize apostrophes/whitespace, and strip outer punctuation."""
        if not text:
            return ""
        cleaned = text.strip().lower()
        cleaned = cleaned.replace("’", "'").replace("`", "'")
        # Keep word chars, whitespace, hyphens, apostrophes, and +/# for C++/C#
        cleaned = re.sub(r"[^\w\s'+#-]", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def correct_spelling(self, normalized_text: str) -> tuple[str, Dict[str, str]]:
        """Apply dictionary-based spelling correction token by token."""
        if not normalized_text:
            return "", {}
        words = normalized_text.split()
        corrected_words: List[str] = []
        applied: Dict[str, str] = {}
        for word in words:
            stripped = word.strip("'-")
            if stripped in self.spelling_corrections:
                replacement = self.spelling_corrections[stripped]
                applied[word] = replacement
                corrected_words.append(replacement)
            else:
                corrected_words.append(word)
        return " ".join(corrected_words), applied

    def extract_keywords(self, tokens: List[str]) -> List[str]:
        """Extract meaningful non-stop-word tokens preserving order and uniqueness."""
        seen: set[str] = set()
        result: List[str] = []
        for token in tokens:
            clean = token.strip("'-")
            if not clean or clean in self.stop_words:
                continue
            if clean not in seen:
                seen.add(clean)
                result.append(clean)
        return result

    def process(self, text: str) -> ProcessedText:
        """Run full deterministic preprocessing pipeline on raw user input."""
        raw = text or ""
        normalized = self.normalize(raw)
        corrected, applied = self.correct_spelling(normalized)
        tokens = [t for t in corrected.split() if t]
        keywords = self.extract_keywords(tokens)
        return ProcessedText(
            raw_text=raw,
            normalized_text=normalized,
            corrected_text=corrected,
            tokens=tokens,
            keywords=keywords,
            corrections_applied=applied,
        )
