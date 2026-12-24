"""Session and SQLite-backed conversational context manager."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional


FOLLOWUP_DETAILS = {
    "programming": (
        "Building on our programming topic: clean modular design, input validation, "
        "SQL parameterization, and automated unit tests (like pytest) are what elevate "
        "student code to production-ready software."
    ),
    "technology": (
        "Adding more on technology: deterministic rule-based systems excel in healthcare, "
        "banking compliance, and support triage because every decision can be audited line by line."
    ),
    "education": (
        "For your interview & academic prep: prepare a 60-second elevator pitch for RuleWise AI "
        "highlighting the rule engine, conflict detector, explainability trace, and real SQLite analytics."
    ),
    "motivation": (
        "Remember: consistency beats intensity. Even 30 minutes of deliberate coding every day "
        "compiles into massive confidence before placements."
    ),
    "general_knowledge": (
        "RuleWise AI combines JSON rule stores, SQLite persistence, Flask REST endpoints, and "
        "a pastel SaaS UI — all running locally with zero external LLM APIs."
    ),
}


class ContextManager:
    """Manages user memory, preferences, previous intent, and follow-up state."""

    NAME_PATTERNS = [
        re.compile(r"\bmy\s+name\s+is\s+([a-zA-Z][a-zA-Z\s]{0,30})", re.IGNORECASE),
        re.compile(r"\bcall\s+me\s+([a-zA-Z][a-zA-Z\s]{0,25})", re.IGNORECASE),
        re.compile(r"^\s*i\s+am\s+([a-zA-Z]{2,20})\s*[!.]*$", re.IGNORECASE),
    ]
    PREF_PATTERN = re.compile(
        r"\bmy\s+favorite\s+(language|topic|subject|color)\s+is\s+([a-zA-Z0-9+#.\s]{1,25})",
        re.IGNORECASE,
    )

    @staticmethod
    def empty_context() -> Dict[str, Any]:
        """Return a fresh default context dictionary."""
        return {
            "user_name": None,
            "preferences": {},
            "previous_intent": None,
            "last_topic": None,
            "last_rule_id": None,
            "turn_count": 0,
        }

    def extract_updates(self, raw_text: str, current_context: Dict[str, Any]) -> Dict[str, Any]:
        """Extract name or preference updates deterministically using regex."""
        ctx = dict(current_context or self.empty_context())
        ctx.setdefault("preferences", {})
        updates: Dict[str, Any] = {}

        for pattern in self.NAME_PATTERNS:
            match = pattern.search(raw_text)
            if match:
                candidate = " ".join(part.capitalize() for part in match.group(1).strip().split())
                # Avoid false positives for common adjectives/states like "I am fine/tired/stressed"
                stop_names = {"Fine", "Good", "Great", "Okay", "Ok", "Tired", "Stressed", "Happy", "Sad", "Bored", "Here"}
                if candidate and candidate not in stop_names:
                    ctx["user_name"] = candidate
                    updates["captured_name"] = candidate
                    break

        pref_match = self.PREF_PATTERN.search(raw_text)
        if pref_match:
            pref_key = pref_match.group(1).strip().lower()
            pref_val = pref_match.group(2).strip().rstrip(".!?")
            prefs = dict(ctx.get("preferences") or {})
            prefs[pref_key] = pref_val
            ctx["preferences"] = prefs
            updates["pref_key"] = pref_key
            updates["pref_value"] = pref_val

        return {"context": ctx, "updates": updates}

    @staticmethod
    def build_followup_text(previous_intent: Optional[str]) -> str:
        """Return a deterministic follow-up response based on previous intent."""
        if previous_intent and previous_intent in FOLLOWUP_DETAILS:
            return FOLLOWUP_DETAILS[previous_intent]
        return (
            "I'd be happy to elaborate! Ask me about a specific topic like Python, Flask, "
            "SQLite, Rule-Based Chatbots, or Interview Preparation so I can go deeper."
        )

    @staticmethod
    def format_preference_summary(context: Dict[str, Any]) -> str:
        """Summarize stored user preferences or prompt user to share one."""
        prefs = context.get("preferences") or {}
        if not prefs:
            return "You haven't shared any favorite preferences yet. Try saying 'My favorite language is Python'!"
        parts = [f"your favorite {k} is {v}" for k, v in prefs.items()]
        return "From what you told me, " + ", and ".join(parts) + "."
