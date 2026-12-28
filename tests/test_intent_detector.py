"""Unit tests for IntentDetector and TextProcessor."""

from pathlib import Path

from chatbot.intent_detector import IntentDetector
from chatbot.text_processor import TextProcessor

RULES_DIR = Path(__file__).resolve().parent.parent / "rules"


def test_intent_catalog_contains_14_intents():
    detector = IntentDetector(RULES_DIR / "intents.json")
    assert len(detector.intents) == 14
    ids = {i["intent_id"] for i in detector.intents}
    expected = {
        "greetings", "farewells", "general_knowledge", "programming",
        "technology", "education", "motivation", "date_time",
        "personal_intro", "help_support", "thanks", "casual_conversation",
        "feedback", "unknown",
    }
    assert expected == ids


def test_intent_detection_scoring():
    processor = TextProcessor(RULES_DIR / "keywords.json")
    detector = IntentDetector(RULES_DIR / "intents.json")

    processed = processor.process("How to prepare for placement interviews?")
    result = detector.detect(processed.corrected_text, processed.tokens)
    assert result["primary_intent_id"] == "education"
    assert result["confidence"] > 0.5
