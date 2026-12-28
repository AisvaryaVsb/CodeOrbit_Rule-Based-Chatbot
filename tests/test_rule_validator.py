"""Unit tests for RuleValidator and conflict detection."""

from chatbot.rule_validator import RuleValidator


def test_validate_rule_accepts_valid_and_rejects_bad_regex():
    valid_rule = {
        "rule_id": "RULE_TEST_01",
        "intent_id": "programming",
        "name": "Valid Rule",
        "keywords": ["docker"],
        "phrases": [],
        "patterns": [r"\bdocker\b"],
        "responses": ["Docker packages apps into containers."],
        "priority": 75,
    }
    ok, errs = RuleValidator.validate_rule(valid_rule)
    assert ok is True
    assert errs == []

    bad_regex_rule = dict(valid_rule, patterns=["[unclosed("])
    ok2, errs2 = RuleValidator.validate_rule(bad_regex_rule)
    assert ok2 is False
    assert any("Invalid regular expression" in e for e in errs2)


def test_detect_overlapping_rule_conflicts():
    rules = [
        {
            "rule_id": "RULE_A",
            "name": "Rule A",
            "keywords": ["python", "flask"],
            "phrases": [],
            "patterns": [],
            "priority": 80,
            "enabled": True,
        },
        {
            "rule_id": "RULE_B",
            "name": "Rule B",
            "keywords": ["python"],
            "phrases": [],
            "patterns": [],
            "priority": 80,
            "enabled": True,
        },
    ]
    conflicts = RuleValidator.detect_conflicts(rules)
    assert len(conflicts) == 1
    assert conflicts[0]["severity"] == "high"
    assert "python" in conflicts[0]["shared_keywords"]
