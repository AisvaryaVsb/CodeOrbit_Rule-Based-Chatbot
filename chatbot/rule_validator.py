"""Rule validation and overlapping rule conflict detection."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple


class RuleValidator:
    """Validates chatbot rules and identifies keyword/phrase/regex overlaps."""

    @staticmethod
    def validate_rule(rule_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate rule structure, types, regex compilation, and required fields."""
        errors: List[str] = []

        rule_id = str(rule_data.get("rule_id", "")).strip()
        if not rule_id or not re.match(r"^[A-Za-z0-9_-]{3,50}$", rule_id):
            errors.append("Rule ID must be 3-50 characters using letters, numbers, underscores, or hyphens.")

        intent_id = str(rule_data.get("intent_id", "")).strip()
        if not intent_id:
            errors.append("Intent ID is required.")

        name = str(rule_data.get("name", "")).strip()
        if not name:
            errors.append("Rule name is required.")

        keywords = rule_data.get("keywords") or []
        phrases = rule_data.get("phrases") or []
        patterns = rule_data.get("patterns") or []

        if not any([keywords, phrases, patterns]):
            errors.append("At least one keyword, phrase, or regex pattern is required.")

        for pat in patterns:
            if not str(pat).strip():
                continue
            try:
                re.compile(pat)
            except re.error as exc:
                errors.append(f"Invalid regular expression '{pat}': {exc}")

        responses = [str(r).strip() for r in (rule_data.get("responses") or []) if str(r).strip()]
        if not responses:
            errors.append("At least one non-empty response template is required.")

        try:
            priority = int(rule_data.get("priority", 50))
            if not (1 <= priority <= 100):
                errors.append("Priority must be an integer between 1 and 100.")
        except (TypeError, ValueError):
            errors.append("Priority must be a valid integer between 1 and 100.")

        return len(errors) == 0, errors

    @staticmethod
    def detect_conflicts(rules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Identify overlapping keywords, phrases, or patterns across enabled rules."""
        enabled_rules = [r for r in rules if r.get("enabled", True)]
        conflicts: List[Dict[str, Any]] = []

        for i in range(len(enabled_rules)):
            r1 = enabled_rules[i]
            kw1 = {k.strip().lower() for k in r1.get("keywords", []) if k.strip()}
            ph1 = {p.strip().lower() for p in r1.get("phrases", []) if p.strip()}
            pt1 = {p.strip() for p in r1.get("patterns", []) if p.strip()}

            for j in range(i + 1, len(enabled_rules)):
                r2 = enabled_rules[j]
                kw2 = {k.strip().lower() for k in r2.get("keywords", []) if k.strip()}
                ph2 = {p.strip().lower() for p in r2.get("phrases", []) if p.strip()}
                pt2 = {p.strip() for p in r2.get("patterns", []) if p.strip()}

                shared_kw = sorted(kw1 & kw2)
                shared_ph = sorted(ph1 & ph2)
                shared_pt = sorted(pt1 & pt2)

                if shared_kw or shared_ph or shared_pt:
                    p1 = int(r1.get("priority", 50))
                    p2 = int(r2.get("priority", 50))
                    if p1 == p2:
                        severity = "high"
                        winner = f"Tie at priority {p1} (resolved by match specificity)"
                    else:
                        severity = "medium"
                        top_rule = r1["rule_id"] if p1 > p2 else r2["rule_id"]
                        winner = f"{top_rule} takes precedence (higher priority)"

                    conflicts.append(
                        {
                            "rule_a": r1["rule_id"],
                            "rule_a_name": r1.get("name", r1["rule_id"]),
                            "rule_a_priority": p1,
                            "rule_b": r2["rule_id"],
                            "rule_b_name": r2.get("name", r2["rule_id"]),
                            "rule_b_priority": p2,
                            "shared_keywords": shared_kw,
                            "shared_phrases": shared_ph,
                            "shared_patterns": shared_pt,
                            "severity": severity,
                            "resolution": winner,
                        }
                    )

        return conflicts
