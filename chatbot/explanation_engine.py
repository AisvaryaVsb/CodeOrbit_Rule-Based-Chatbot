"""Builds transparent execution traces explaining every chatbot response."""

from __future__ import annotations

from typing import Any, Dict, List


class ExplanationEngine:
    """Produces verifiable, execution-trace-backed explanations for responses."""

    @staticmethod
    def build_explanation(
        user_input: str,
        normalized_input: str,
        corrections_applied: Dict[str, str],
        extracted_keywords: List[str],
        detected_intent_id: str,
        detected_intent_name: str,
        multi_intents: List[Dict[str, Any]],
        matching_rule_id: str,
        matching_rule_name: str,
        matching_condition: str,
        matching_method: str,
        selected_response: str,
        rule_priority: int,
        confidence_score: float,
        candidate_rules: List[Dict[str, Any]],
        sentiment: Dict[str, Any],
        context_snapshot: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Assemble the structured 'Why this response?' explanation payload."""
        return {
            "user_input": user_input,
            "normalized_input": normalized_input,
            "corrections_applied": corrections_applied,
            "extracted_keywords": extracted_keywords,
            "detected_intent": detected_intent_name,
            "detected_intent_id": detected_intent_id,
            "multi_intents": multi_intents,
            "matching_rule_id": matching_rule_id,
            "matching_rule_name": matching_rule_name,
            "matching_condition": matching_condition,
            "matching_method": matching_method,
            "selected_response": selected_response,
            "rule_priority": rule_priority,
            "confidence_score": round(confidence_score, 2),
            "confidence_percent": int(round(confidence_score * 100)),
            "candidate_rules": candidate_rules,
            "sentiment": sentiment,
            "context_used": {
                "user_name": context_snapshot.get("user_name"),
                "previous_intent": context_snapshot.get("previous_intent"),
                "preferences": context_snapshot.get("preferences", {}),
            },
        }
