"""Core deterministic rule-based response engine for RuleWise AI."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from chatbot.context_manager import ContextManager
from chatbot.explanation_engine import ExplanationEngine
from chatbot.intent_detector import IntentDetector
from chatbot.rule_validator import RuleValidator
from chatbot.sentiment_analyzer import SentimentAnalyzer
from chatbot.text_processor import TextProcessor


METHOD_RANKS = {
    "regex_pattern": 4,
    "phrase_match": 3,
    "exact_keyword": 2,
    "partial_keyword": 1,
    "fallback": 0,
}


class ResponseEngine:
    """Evaluates rules deterministically with priority ranking, context, and explainability."""

    def __init__(
        self,
        rules_dir: str | Path,
        rule_provider: Optional[Callable[[], List[Dict[str, Any]]]] = None,
    ) -> None:
        self.rules_dir = Path(rules_dir)
        self.rule_provider = rule_provider
        self.text_processor = TextProcessor(self.rules_dir / "keywords.json")
        self.sentiment_analyzer = SentimentAnalyzer(self.rules_dir / "keywords.json")
        self.intent_detector = IntentDetector(self.rules_dir / "intents.json")
        self.context_manager = ContextManager()
        self.explanation_engine = ExplanationEngine()

        self.fallback_responses: List[str] = []
        self.suggested_questions: List[str] = []
        self._json_rules: List[Dict[str, Any]] = []
        self.reload_static_assets()

    def reload_static_assets(self) -> None:
        """Load fallback templates, suggested questions, and default JSON rules."""
        self.text_processor.reload()
        self.sentiment_analyzer.reload()
        self.intent_detector.reload()

        responses_path = self.rules_dir / "responses.json"
        if responses_path.exists():
            with responses_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            self._json_rules = data.get("rules", [])
            self.fallback_responses = data.get(
                "fallback_responses",
                ["I couldn't understand that question. Could you rephrase it?"],
            )
        else:
            self._json_rules = []
            self.fallback_responses = ["I couldn't understand that question. Could you rephrase it?"]

        keywords_path = self.rules_dir / "keywords.json"
        if keywords_path.exists():
            with keywords_path.open("r", encoding="utf-8") as fh:
                kw_data = json.load(fh)
            self.suggested_questions = kw_data.get("suggested_questions", [])

    def get_rules(self, include_disabled: bool = False) -> List[Dict[str, Any]]:
        """Retrieve active rules from SQLite provider or static JSON fallback."""
        rules = self.rule_provider() if self.rule_provider else list(self._json_rules)
        if include_disabled:
            return rules
        return [r for r in rules if r.get("enabled", True)]

    def _evaluate_rule(
        self,
        rule: Dict[str, Any],
        raw_text: str,
        corrected_text: str,
        tokens: List[str],
    ) -> Optional[Dict[str, Any]]:
        """Evaluate a single rule against user text and return match details if triggered."""
        best_method = None
        best_condition = None
        match_score = 0

        # 1. Regular expression matching (check raw and corrected text)
        for pat in rule.get("patterns", []):
            pat_str = str(pat).strip()
            if not pat_str:
                continue
            try:
                if re.search(pat_str, raw_text, re.IGNORECASE) or re.search(pat_str, corrected_text, re.IGNORECASE):
                    best_method = "regex_pattern"
                    best_condition = f"Regex matched: {pat_str}"
                    match_score = 95
                    break
            except re.error:
                continue

        # 2. Phrase matching
        if best_method is None:
            for phrase in rule.get("phrases", []):
                p_low = str(phrase).strip().lower()
                if not p_low:
                    continue
                if re.search(r"\b" + re.escape(p_low) + r"\b", corrected_text):
                    best_method = "phrase_match"
                    best_condition = f"Phrase matched: '{p_low}'"
                    match_score = 82
                    break

        # 3. Exact keyword matching
        matched_exact: List[str] = []
        for kw in rule.get("keywords", []):
            kw_low = str(kw).strip().lower()
            if not kw_low:
                continue
            if re.search(r"\b" + re.escape(kw_low) + r"\b", corrected_text):
                matched_exact.append(kw_low)

        if best_method is None and matched_exact:
            best_method = "exact_keyword"
            best_condition = "Exact keyword(s): " + ", ".join(matched_exact)
            match_score = min(88, 65 + 8 * len(matched_exact))

        # 4. Partial keyword matching (single-word keywords >= 4 chars with strong overlap)
        if best_method is None:
            matched_partial: List[str] = []
            for kw in rule.get("keywords", []):
                kw_low = str(kw).strip().lower()
                if " " in kw_low or len(kw_low) < 4:
                    continue
                for tok in tokens:
                    if len(tok) < 4:
                        continue
                    shorter, longer = min(len(tok), len(kw_low)), max(len(tok), len(kw_low))
                    if shorter / longer >= 0.65 and (kw_low.startswith(tok) or tok.startswith(kw_low)):
                        matched_partial.append(f"{tok}~{kw_low}")
                        break
            if matched_partial:
                best_method = "partial_keyword"
                best_condition = "Partial keyword(s): " + ", ".join(matched_partial)
                match_score = 52

        if best_method is None:
            return None

        priority = int(rule.get("priority", 50))
        method_rank = METHOD_RANKS[best_method]
        confidence = min(0.99, round((match_score * 0.65 + priority * 0.35) / 100.0, 2))

        return {
            "rule": rule,
            "rule_id": rule["rule_id"],
            "rule_name": rule.get("name", rule["rule_id"]),
            "intent_id": rule.get("intent_id", "general_knowledge"),
            "priority": priority,
            "method": best_method,
            "method_rank": method_rank,
            "condition": best_condition,
            "match_score": match_score,
            "confidence": confidence,
        }

    def _render_template(
        self,
        template: str,
        rule_id: str,
        context: Dict[str, Any],
        ctx_updates: Dict[str, Any],
    ) -> str:
        """Render response placeholders deterministically without LLM calls."""
        now = datetime.now()
        user_name = context.get("user_name")
        name_suffix = f", {user_name}" if user_name else ""

        if rule_id == "RULE_CTX_NAME_GET":
            if user_name:
                return f"Your name is {user_name}."
            return "I don't know your name yet! Tell me by saying 'My name is ...' and I'll remember it."

        if rule_id == "RULE_CTX_PREF_GET":
            return self.context_manager.format_preference_summary(context)

        if rule_id == "RULE_CTX_FOLLOWUP":
            return self.context_manager.build_followup_text(context.get("previous_intent"))

        replacements = {
            "user_name": user_name or "friend",
            "name_suffix": name_suffix,
            "captured_name": ctx_updates.get("captured_name") or user_name or "friend",
            "pref_key": ctx_updates.get("pref_key", "topic"),
            "pref_value": ctx_updates.get("pref_value", "Python"),
            "current_time": now.strftime("%I:%M %p"),
            "current_date": now.strftime("%B %d, %Y"),
            "current_day": now.strftime("%A"),
            "preference_summary": self.context_manager.format_preference_summary(context),
            "followup_response": self.context_manager.build_followup_text(context.get("previous_intent")),
        }

        rendered = template
        for key, value in replacements.items():
            rendered = rendered.replace("{" + key + "}", str(value))
        return rendered

    def _suggest_related_questions(self, keywords: List[str], intent_id: str) -> List[str]:
        """Recommend relevant predefined questions based on intent or keywords."""
        suggestions: List[str] = []
        if intent_id in self.intent_detector.intent_map:
            suggestions.extend(self.intent_detector.intent_map[intent_id].get("examples", []))

        for q in self.suggested_questions:
            if q not in suggestions:
                suggestions.append(q)

        if keywords:
            kw_set = set(keywords)
            prioritized = [q for q in suggestions if any(k in q.lower() for k in kw_set)]
            others = [q for q in suggestions if q not in prioritized]
            suggestions = prioritized + others

        return suggestions[:4]

    def process_message(
        self,
        user_message: str,
        context: Optional[Dict[str, Any]] = None,
        last_bot_response: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run the full deterministic pipeline and return reply, trace, context, and sentiment."""
        current_ctx = dict(context or self.context_manager.empty_context())
        raw = (user_message or "").strip()

        # Handle empty or whitespace-only messages safely
        if not raw:
            reply = "It looks like you sent an empty message. Please type a question or pick one of the suggested prompts!"
            explanation = self.explanation_engine.build_explanation(
                user_input=user_message or "",
                normalized_input="",
                corrections_applied={},
                extracted_keywords=[],
                detected_intent_id="help_support",
                detected_intent_name=self.intent_detector.get_intent_name("help_support"),
                multi_intents=[],
                matching_rule_id="RULE_EMPTY_INPUT",
                matching_rule_name="Empty Input Guard",
                matching_condition="Input string was empty after trimming whitespace",
                matching_method="input_validation",
                selected_response=reply,
                rule_priority=100,
                confidence_score=1.0,
                candidate_rules=[],
                sentiment={"label": "Neutral", "score": 0, "positive_matches": [], "negative_matches": []},
                context_snapshot=current_ctx,
            )
            return {
                "response": reply,
                "intent_id": "help_support",
                "intent_name": self.intent_detector.get_intent_name("help_support"),
                "multi_intents": [],
                "rule_id": "RULE_EMPTY_INPUT",
                "confidence": 1.0,
                "is_unknown": False,
                "sentiment": explanation["sentiment"],
                "explanation": explanation,
                "suggestions": self._suggest_related_questions([], "help_support"),
                "context": current_ctx,
            }

        # Step 1: Preprocessing (normalization, typo correction, keyword extraction)
        processed = self.text_processor.process(raw)

        # Step 2: Rule-based Sentiment Analysis
        sentiment_res = self.sentiment_analyzer.analyze(processed.corrected_text)
        sentiment_dict = {
            "label": sentiment_res.label,
            "score": sentiment_res.score,
            "positive_matches": sentiment_res.positive_matches,
            "negative_matches": sentiment_res.negative_matches,
        }

        # Step 3: Extract memory/context updates (e.g., user name, preferences)
        ctx_result = self.context_manager.extract_updates(raw, current_ctx)
        updated_ctx = ctx_result["context"]
        ctx_updates = ctx_result["updates"]

        # Step 4: Load enabled rules and evaluate all candidates
        active_rules = self.get_rules(include_disabled=False)
        candidates: List[Dict[str, Any]] = []
        for rule in active_rules:
            match = self._evaluate_rule(rule, raw, processed.corrected_text, processed.tokens)
            if match:
                candidates.append(match)

        # Priority-first sorting ensures overlapping rule priority always resolves deterministically
        candidates.sort(
            key=lambda c: (c["priority"], c["method_rank"], c["match_score"]),
            reverse=True,
        )

        # Step 5: Multi-intent detection across catalog + active rules
        intent_info = self.intent_detector.detect(
            processed.corrected_text, processed.tokens, active_rules=active_rules
        )

        candidate_summary = [
            {
                "rule_id": c["rule_id"],
                "rule_name": c["rule_name"],
                "intent_id": c["intent_id"],
                "priority": c["priority"],
                "method": c["method"],
                "condition": c["condition"],
                "confidence": c["confidence"],
            }
            for c in candidates[:6]
        ]

        # Step 6: Select winning rule or smart fallback
        if candidates:
            winner = candidates[0]
            rule_obj = winner["rule"]
            templates = rule_obj.get("responses") or ["I found a matching rule, but no response template was configured."]
            turn_idx = int(updated_ctx.get("turn_count", 0))
            chosen_template = templates[turn_idx % len(templates)]
            rendered = self._render_template(chosen_template, winner["rule_id"], updated_ctx, ctx_updates)

            # Avoid repeating exact previous reply if multiple variations exist
            if last_bot_response and rendered == last_bot_response and len(templates) > 1:
                chosen_template = templates[(turn_idx + 1) % len(templates)]
                rendered = self._render_template(chosen_template, winner["rule_id"], updated_ctx, ctx_updates)

            # Multi-intent enrichment when user combines greeting + substantive question
            multi_intents = intent_info["detected_intents"]
            if (
                len(multi_intents) >= 2
                and winner["intent_id"] != "greetings"
                and any(m["intent_id"] == "greetings" for m in multi_intents)
                and not rendered.lower().startswith(("hello", "hi", "hey"))
            ):
                user_name = updated_ctx.get("user_name")
                greet_prefix = f"Hello{', ' + user_name if user_name else ''}! "
                rendered = greet_prefix + rendered

            detected_intent_id = winner["intent_id"]
            detected_intent_name = self.intent_detector.get_intent_name(detected_intent_id)
            matching_rule_id = winner["rule_id"]
            matching_rule_name = winner["rule_name"]
            matching_condition = winner["condition"]
            matching_method = winner["method"]
            rule_priority = winner["priority"]
            confidence_score = winner["confidence"]
            is_unknown = False
        else:
            # Smart Fallback System (never fabricates rules or uses LLMs)
            turn_idx = int(updated_ctx.get("turn_count", 0))
            rendered = self.fallback_responses[turn_idx % len(self.fallback_responses)]
            detected_intent_id = "unknown"
            detected_intent_name = self.intent_detector.get_intent_name("unknown")
            matching_rule_id = "RULE_FALLBACK_000"
            matching_rule_name = "Smart Fallback Handler"
            matching_condition = "No enabled rule matched keywords, phrases, or regex patterns"
            matching_method = "fallback"
            rule_priority = 0
            confidence_score = 0.15
            is_unknown = True

        # Update conversational context
        if detected_intent_id not in ("unknown", "greetings", "farewells") and matching_rule_id != "RULE_CTX_FOLLOWUP":
            updated_ctx["previous_intent"] = detected_intent_id
        updated_ctx["last_rule_id"] = matching_rule_id
        updated_ctx["turn_count"] = int(updated_ctx.get("turn_count", 0)) + 1

        explanation = self.explanation_engine.build_explanation(
            user_input=raw,
            normalized_input=processed.corrected_text,
            corrections_applied=processed.corrections_applied,
            extracted_keywords=processed.keywords,
            detected_intent_id=detected_intent_id,
            detected_intent_name=detected_intent_name,
            multi_intents=intent_info["detected_intents"],
            matching_rule_id=matching_rule_id,
            matching_rule_name=matching_rule_name,
            matching_condition=matching_condition,
            matching_method=matching_method,
            selected_response=rendered,
            rule_priority=rule_priority,
            confidence_score=confidence_score,
            candidate_rules=candidate_summary,
            sentiment=sentiment_dict,
            context_snapshot=updated_ctx,
        )

        suggestions = self._suggest_related_questions(processed.keywords, detected_intent_id)

        return {
            "response": rendered,
            "intent_id": detected_intent_id,
            "intent_name": detected_intent_name,
            "multi_intents": intent_info["detected_intents"],
            "rule_id": matching_rule_id,
            "confidence": confidence_score,
            "is_unknown": is_unknown,
            "sentiment": sentiment_dict,
            "explanation": explanation,
            "suggestions": suggestions,
            "context": updated_ctx,
        }

    def check_rule_conflicts(self, include_disabled: bool = False) -> List[Dict[str, Any]]:
        """Run rule conflict detection across stored rules."""
        rules = self.get_rules(include_disabled=include_disabled)
        return RuleValidator.detect_conflicts(rules)
