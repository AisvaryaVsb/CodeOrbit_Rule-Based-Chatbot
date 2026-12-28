"""Unit tests for ResponseEngine covering all 17 core rule-based scenarios."""

from pathlib import Path

from chatbot.response_engine import ResponseEngine

RULES_DIR = Path(__file__).resolve().parent.parent / "rules"


def _make_engine(custom_rules=None):
    if custom_rules is None:
        return ResponseEngine(RULES_DIR)
    return ResponseEngine(RULES_DIR, rule_provider=lambda: custom_rules)


def test_simple_greeting_and_variations():
    engine = _make_engine()
    for phrase in ["Hello!", "Good morning", "Hey there", "Namaste"]:
        res = engine.process_message(phrase)
        assert res["intent_id"] == "greetings"
        assert res["is_unknown"] is False
        assert res["rule_id"].startswith("RULE_GREET")


def test_general_knowledge_and_programming():
    engine = _make_engine()
    gk = engine.process_message("What is the capital of India?")
    assert gk["intent_id"] == "general_knowledge"
    assert "New Delhi" in gk["response"]

    prog = engine.process_message("What is Python?")
    assert prog["intent_id"] == "programming"
    assert "Python" in prog["response"]

    flask_res = engine.process_message("Explain Flask")
    assert flask_res["intent_id"] == "programming"
    assert "Flask" in flask_res["response"]


def test_spelling_correction_and_multi_intent():
    engine = _make_engine()
    typo_res = engine.process_message("waht is pyhton?")
    assert typo_res["intent_id"] == "programming"
    assert "pyhton" in typo_res["explanation"]["corrections_applied"]

    multi_res = engine.process_message("Hello! What is Python?")
    intent_ids = [i["intent_id"] for i in multi_res["multi_intents"]]
    assert "greetings" in intent_ids
    assert "programming" in intent_ids
    assert "Python" in multi_res["response"]


def test_unknown_and_empty_messages():
    engine = _make_engine()
    empty_res = engine.process_message("   ")
    assert empty_res["rule_id"] == "RULE_EMPTY_INPUT"

    unk_res = engine.process_message("Explain quantum teleportation protocols across hypercubes")
    assert unk_res["is_unknown"] is True
    assert unk_res["intent_id"] == "unknown"
    assert unk_res["rule_id"] == "RULE_FALLBACK_000"


def test_repeated_messages_vary_response():
    engine = _make_engine()
    res1 = engine.process_message("Hello!")
    res2 = engine.process_message("Hello!", context=res1["context"], last_bot_response=res1["response"])
    assert res1["response"] != res2["response"]


def test_context_aware_memory_and_followup():
    engine = _make_engine()
    r1 = engine.process_message("My name is Aisvarya.")
    assert "Aisvarya" in r1["response"]
    assert r1["context"]["user_name"] == "Aisvarya"

    r2 = engine.process_message("What is my name?", context=r1["context"])
    assert r2["response"] == "Your name is Aisvarya."

    r3 = engine.process_message("What is Python?", context=r2["context"])
    r4 = engine.process_message("Tell me more", context=r3["context"])
    assert "programming" in r4["response"].lower()


def test_sentiment_classification():
    engine = _make_engine()
    pos = engine.process_message("Thank you, this is awesome and very helpful!")
    assert pos["sentiment"]["label"] == "Positive"

    neg = engine.process_message("I am stressed, frustrated, and this is broken")
    assert neg["sentiment"]["label"] == "Negative"


def test_overlapping_priority_and_disabled_rules():
    rules = [
        {
            "rule_id": "RULE_LOW",
            "intent_id": "programming",
            "name": "Low Priority Python",
            "keywords": ["python"],
            "phrases": [],
            "patterns": [],
            "responses": ["Low priority reply"],
            "priority": 40,
            "enabled": True,
        },
        {
            "rule_id": "RULE_HIGH",
            "intent_id": "programming",
            "name": "High Priority Python",
            "keywords": ["python"],
            "phrases": [],
            "patterns": [],
            "responses": ["High priority reply"],
            "priority": 95,
            "enabled": True,
        },
        {
            "rule_id": "RULE_DISABLED",
            "intent_id": "programming",
            "name": "Disabled Rule",
            "keywords": ["rust"],
            "phrases": [],
            "patterns": [],
            "responses": ["Should never appear"],
            "priority": 99,
            "enabled": False,
        },
    ]
    engine = _make_engine(custom_rules=rules)

    res_overlap = engine.process_message("Tell me about python")
    assert res_overlap["rule_id"] == "RULE_HIGH"
    assert res_overlap["response"] == "High priority reply"

    res_disabled = engine.process_message("Tell me about rust")
    assert res_disabled["is_unknown"] is True
