"""Integration tests for Flask APIs, SQLite storage, Admin Auth, Analytics, and Exports."""

import json
import pytest

from app import create_app
from config import TestConfig


@pytest.fixture
def client(tmp_path):
    class TempTestConfig(TestConfig):
        DATABASE_PATH = str(tmp_path / "test_rulewise.db")

    flask_app = create_app(TempTestConfig)
    with flask_app.test_client() as test_client:
        yield test_client


def test_pages_render_successfully(client):
    for route in ["/", "/chat", "/history", "/analytics", "/rules", "/admin", "/playground", "/settings"]:
        resp = client.get(route)
        assert resp.status_code == 200


def test_chat_storage_context_feedback_analytics_and_exports(client):
    # 1. Start session & send context-setting message
    r1 = client.post("/api/chat/message", json={"message": "My name is Aisvarya."})
    assert r1.status_code == 200
    d1 = r1.get_json()
    conv_id = d1["conversation_id"]
    assert "Aisvarya" in d1["bot_message"]["content"]

    # 2. Ask follow-up recalling name
    r2 = client.post("/api/chat/message", json={"message": "What is my name?", "conversation_id": conv_id})
    d2 = r2.get_json()
    assert d2["bot_message"]["content"] == "Your name is Aisvarya."

    # 3. Unknown query logged
    r3 = client.post(
        "/api/chat/message",
        json={"message": "Explain hyperdimensional plasma lattices", "conversation_id": conv_id},
    )
    d3 = r3.get_json()
    assert d3["bot_message"]["is_unknown"] is True

    # 4. Submit positive feedback
    fb = client.post("/api/chat/feedback", json={"message_id": d2["bot_message"]["id"], "rating": 1})
    assert fb.status_code == 200

    # 5. Verify live SQLite analytics
    ana = client.get("/api/analytics/summary").get_json()
    assert ana["total_conversations"] == 1
    assert ana["total_messages"] == 6
    assert ana["rules_matched"] == 2
    assert ana["unknown_query_count"] == 1
    assert ana["satisfaction_rate"] == 100.0

    # 6. Verify TXT, JSON, and CSV exports
    txt_exp = client.get(f"/api/history/conversations/{conv_id}/export?format=txt")
    assert txt_exp.status_code == 200
    assert b"RuleWise AI" in txt_exp.data

    json_exp = client.get(f"/api/history/conversations/{conv_id}/export?format=json")
    assert json_exp.status_code == 200
    parsed = json.loads(json_exp.data.decode("utf-8"))
    assert len(parsed["messages"]) == 6

    csv_exp = client.get("/api/analytics/export")
    assert csv_exp.status_code == 200
    assert b"Total Conversations,1" in csv_exp.data


def test_admin_auth_and_rule_creation(client):
    # Unauthenticated rule creation must be rejected
    unauth = client.post(
        "/api/admin/rules",
        json={
            "rule_id": "RULE_DOCKER",
            "intent_id": "technology",
            "name": "Docker",
            "keywords": ["docker"],
            "responses": ["Docker packages apps."],
            "priority": 85,
        },
    )
    assert unauth.status_code == 401

    # Login with seeded default admin credentials
    login = client.post("/api/admin/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200

    # Now rule creation succeeds
    created = client.post(
        "/api/admin/rules",
        json={
            "rule_id": "RULE_DOCKER",
            "intent_id": "technology",
            "name": "Docker",
            "keywords": ["docker"],
            "responses": ["Docker packages apps into portable containers."],
            "priority": 85,
        },
    )
    assert created.status_code == 201

    # Chatbot immediately uses the newly created SQLite rule
    chat_res = client.post("/api/chat/message", json={"message": "What is Docker?"}).get_json()
    assert chat_res["bot_message"]["rule_id"] == "RULE_DOCKER"
    assert "containers" in chat_res["bot_message"]["content"]
