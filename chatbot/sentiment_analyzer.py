"""Rule-based sentiment analyzer using curated lexicons and simple negation checks."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass
class SentimentResult:
    """Result of deterministic rule-based sentiment classification."""

    label: str  # Positive | Negative | Neutral
    score: int
    positive_matches: List[str]
    negative_matches: List[str]


class SentimentAnalyzer:
    """Classifies text as Positive, Negative, or Neutral using keyword rules."""

    NEGATIONS = {"not", "no", "never", "neither", "isn't", "isnt", "don't", "dont", "can't", "cant"}

    def __init__(self, keywords_path: str | Path) -> None:
        self.keywords_path = Path(keywords_path)
        self.positive_words: set[str] = set()
        self.negative_words: set[str] = set()
        self.reload()

    def reload(self) -> None:
        """Reload sentiment keyword lists from keywords.json."""
        if not self.keywords_path.exists():
            return
        with self.keywords_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        sentiment_cfg = data.get("sentiment", {})
        self.positive_words = {w.lower() for w in sentiment_cfg.get("positive", [])}
        self.negative_words = {w.lower() for w in sentiment_cfg.get("negative", [])}

    def analyze(self, text: str) -> SentimentResult:
        """Determine sentiment purely through keyword matching and immediate negation."""
        if not text or not text.strip():
            return SentimentResult(label="Neutral", score=0, positive_matches=[], negative_matches=[])

        tokens = re.findall(r"[a-zA-Z']+", text.lower())
        pos_matches: List[str] = []
        neg_matches: List[str] = []
        score = 0

        for idx, token in enumerate(tokens):
            prev_negated = idx > 0 and tokens[idx - 1] in self.NEGATIONS
            if token in self.positive_words:
                if prev_negated:
                    neg_matches.append(f"not {token}")
                    score -= 1
                else:
                    pos_matches.append(token)
                    score += 1
            elif token in self.negative_words:
                if prev_negated:
                    pos_matches.append(f"not {token}")
                    score += 1
                else:
                    neg_matches.append(token)
                    score -= 1

        if score > 0:
            label = "Positive"
        elif score < 0:
            label = "Negative"
        else:
            label = "Neutral"

        return SentimentResult(
            label=label,
            score=score,
            positive_matches=pos_matches,
            negative_matches=neg_matches,
        )
