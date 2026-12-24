"""Deterministic multi-intent recognition engine."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List


class IntentDetector:
    """Detects primary and secondary intents from normalized text and rules."""

    def __init__(self, intents_path: str | Path) -> None:
        self.intents_path = Path(intents_path)
        self.intents: List[Dict[str, Any]] = []
        self.intent_map: Dict[str, Dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        """Load predefined intents from rules/intents.json."""
        if not self.intents_path.exists():
            self.intents = []
            self.intent_map = {}
            return
        with self.intents_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        self.intents = data.get("intents", [])
        self.intent_map = {item["intent_id"]: item for item in self.intents}

    def get_intent_name(self, intent_id: str) -> str:
        """Return display name for an intent ID."""
        if intent_id in self.intent_map:
            return self.intent_map[intent_id]["intent_name"]
        return intent_id.replace("_", " ").title()

    def detect(
        self,
        normalized_text: str,
        tokens: List[str],
        active_rules: List[Dict[str, Any]] | None = None,
    ) -> Dict[str, Any]:
        """Score all intents deterministically and return primary + multi-intent list."""
        if not normalized_text:
            unknown_name = self.get_intent_name("unknown")
            return {
                "primary_intent_id": "unknown",
                "primary_intent_name": unknown_name,
                "confidence": 0.0,
                "detected_intents": [],
            }

        scores: Dict[str, Dict[str, Any]] = {}

        def ensure_bucket(intent_id: str, priority: int) -> Dict[str, Any]:
            if intent_id not in scores:
                scores[intent_id] = {
                    "intent_id": intent_id,
                    "intent_name": self.get_intent_name(intent_id),
                    "score": 0,
                    "priority": priority,
                    "signals": [],
                }
            return scores[intent_id]

        # 1. Score using intent catalog definitions
        for intent in self.intents:
            iid = intent["intent_id"]
            if iid == "unknown":
                continue
            bucket = ensure_bucket(iid, int(intent.get("priority", 50)))

            for pat in intent.get("patterns", []):
                try:
                    if re.search(pat, normalized_text, re.IGNORECASE):
                        bucket["score"] += 45
                        bucket["signals"].append(f"pattern:{pat}")
                        break
                except re.error:
                    continue

            for kw in intent.get("keywords", []):
                kw_low = kw.lower().strip()
                if not kw_low:
                    continue
                if " " in kw_low:
                    if re.search(r"\b" + re.escape(kw_low) + r"\b", normalized_text):
                        bucket["score"] += 35
                        bucket["signals"].append(f"phrase:{kw_low}")
                else:
                    if re.search(r"\b" + re.escape(kw_low) + r"\b", normalized_text):
                        bucket["score"] += 25
                        bucket["signals"].append(f"keyword:{kw_low}")
                    elif any(len(tok) >= 4 and (kw_low.startswith(tok) or tok.startswith(kw_low)) for tok in tokens):
                        bucket["score"] += 10
                        bucket["signals"].append(f"partial:{kw_low}")

        # 2. Boost intent scores from custom/enabled rules so admin-added rules inform intent detection
        if active_rules:
            for rule in active_rules:
                if not rule.get("enabled", True):
                    continue
                iid = rule.get("intent_id", "general_knowledge")
                bucket = ensure_bucket(iid, int(rule.get("priority", 50)))
                for pat in rule.get("patterns", []):
                    try:
                        if pat and re.search(pat, normalized_text, re.IGNORECASE):
                            bucket["score"] += 40
                            bucket["signals"].append(f"rule_pattern:{rule['rule_id']}")
                            break
                    except re.error:
                        continue
                for phrase in rule.get("phrases", []):
                    p_low = phrase.lower().strip()
                    if p_low and p_low in normalized_text:
                        bucket["score"] += 30
                        bucket["signals"].append(f"rule_phrase:{p_low}")
                        break
                for kw in rule.get("keywords", []):
                    kw_low = kw.lower().strip()
                    if kw_low and re.search(r"\b" + re.escape(kw_low) + r"\b", normalized_text):
                        bucket["score"] += 22
                        bucket["signals"].append(f"rule_kw:{kw_low}")

        # Filter to meaningful matches
        matched = [item for item in scores.values() if item["score"] >= 20]
        matched.sort(key=lambda x: (x["score"], x["priority"]), reverse=True)

        if not matched:
            return {
                "primary_intent_id": "unknown",
                "primary_intent_name": self.get_intent_name("unknown"),
                "confidence": 0.15,
                "detected_intents": [],
            }

        top = matched[0]
        confidence = min(0.99, round(0.45 + (top["score"] / 120.0), 2))
        detected_list = [
            {
                "intent_id": m["intent_id"],
                "intent_name": m["intent_name"],
                "score": m["score"],
                "confidence": min(0.99, round(0.45 + (m["score"] / 120.0), 2)),
                "signals": m["signals"][:5],
            }
            for m in matched[:3]
        ]

        return {
            "primary_intent_id": top["intent_id"],
            "primary_intent_name": top["intent_name"],
            "confidence": confidence,
            "detected_intents": detected_list,
        }
