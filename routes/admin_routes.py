"""Administrator authentication, rule management, conflict detection, and playground APIs."""

from __future__ import annotations

from functools import wraps
from typing import Any, Dict, List

from flask import Blueprint, current_app, jsonify, request, session

from chatbot.rule_validator import RuleValidator

admin_bp = Blueprint("admin_api", __name__, url_prefix="/api/admin")


def admin_required(fn):
    """Protect administrative endpoints using Flask session authentication."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return jsonify({"error": "Administrator authentication required."}), 401
        return fn(*args, **kwargs)

    return wrapper


def _normalize_rule_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize comma/newline-separated or list fields into clean rule lists."""

    def to_list(val: Any) -> List[str]:
        if isinstance(val, list):
            return [str(v).strip() for v in val if str(v).strip()]
        if isinstance(val, str):
            # Split by newline or comma
            parts = []
            for line in val.splitlines():
                for chunk in line.split(","):
                    cleaned = chunk.strip()
                    if cleaned:
                        parts.append(cleaned)
            return parts
        return []

    def to_lines(val: Any) -> List[str]:
        if isinstance(val, list):
            return [str(v).strip() for v in val if str(v).strip()]
        if isinstance(val, str):
            return [line.strip() for line in val.splitlines() if line.strip()]
        return []

    return {
        "rule_id": str(payload.get("rule_id", "")).strip(),
        "intent_id": str(payload.get("intent_id", "")).strip(),
        "name": str(payload.get("name", "")).strip(),
        "keywords": to_list(payload.get("keywords")),
        "phrases": to_list(payload.get("phrases")),
        "patterns": to_lines(payload.get("patterns")),
        "responses": to_lines(payload.get("responses")),
        "priority": payload.get("priority", 50),
        "enabled": bool(payload.get("enabled", True)),
    }


@admin_bp.route("/status", methods=["GET"])
def auth_status():
    """Return current administrator login status."""
    return jsonify(
        {
            "authenticated": bool(session.get("is_admin")),
            "username": session.get("admin_user") if session.get("is_admin") else None,
        }
    )


@admin_bp.route("/login", methods=["POST"])
def admin_login():
    """Authenticate an administrator using hashed credentials stored in SQLite."""
    db = current_app.extensions["db"]
    payload = request.get_json(silent=True) or {}
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))

    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400

    if not db.verify_admin(username, password):
        return jsonify({"error": "Invalid administrator credentials."}), 401

    session["is_admin"] = True
    session["admin_user"] = username
    return jsonify({"status": "ok", "username": username})


@admin_bp.route("/logout", methods=["POST"])
def admin_logout():
    """Sign out of the administrator session."""
    session.pop("is_admin", None)
    session.pop("admin_user", None)
    return jsonify({"status": "ok"})


@admin_bp.route("/change-password", methods=["POST"])
@admin_required
def change_password():
    """Allow an authenticated admin to rotate their password."""
    db = current_app.extensions["db"]
    payload = request.get_json(silent=True) or {}
    current_pw = str(payload.get("current_password", ""))
    new_pw = str(payload.get("new_password", ""))
    username = str(session.get("admin_user", "admin"))

    if len(new_pw) < 6:
        return jsonify({"error": "New password must be at least 6 characters."}), 400
    if not db.verify_admin(username, current_pw):
        return jsonify({"error": "Current password is incorrect."}), 401

    db.update_admin_password(username, new_pw)
    return jsonify({"status": "ok", "message": "Password updated successfully."})


@admin_bp.route("/intents", methods=["GET"])
def list_intents():
    """Return predefined intents catalog from intents.json."""
    engine = current_app.extensions["engine"]
    return jsonify({"intents": engine.intent_detector.intents})


@admin_bp.route("/rules", methods=["GET"])
def list_rules():
    """List all rules and detected conflicts."""
    db = current_app.extensions["db"]
    rules = db.list_rules(include_disabled=True)
    conflicts = RuleValidator.detect_conflicts(rules)
    return jsonify({"rules": rules, "conflicts": conflicts})


@admin_bp.route("/rules", methods=["POST"])
@admin_required
def create_rule():
    """Validate and insert a new chatbot rule."""
    db = current_app.extensions["db"]
    payload = request.get_json(silent=True) or {}
    rule_data = _normalize_rule_payload(payload)
    valid, errors = RuleValidator.validate_rule(rule_data)
    if not valid:
        return jsonify({"error": "Validation failed.", "details": errors}), 400

    try:
        created = db.upsert_rule(rule_data, is_new=True)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    unknown_query_id = payload.get("unknown_query_id")
    if unknown_query_id:
        db.resolve_unknown_query(int(unknown_query_id), created["rule_id"])

    conflicts = RuleValidator.detect_conflicts(db.list_rules(include_disabled=True))
    return jsonify({"status": "ok", "rule": created, "conflicts": conflicts}), 201


@admin_bp.route("/rules/<rule_id>", methods=["PUT"])
@admin_required
def update_rule(rule_id: str):
    """Validate and update an existing rule."""
    db = current_app.extensions["db"]
    if not db.get_rule(rule_id):
        return jsonify({"error": "Rule not found."}), 404

    payload = request.get_json(silent=True) or {}
    payload["rule_id"] = rule_id
    rule_data = _normalize_rule_payload(payload)
    valid, errors = RuleValidator.validate_rule(rule_data)
    if not valid:
        return jsonify({"error": "Validation failed.", "details": errors}), 400

    updated = db.upsert_rule(rule_data, is_new=False)
    conflicts = RuleValidator.detect_conflicts(db.list_rules(include_disabled=True))
    return jsonify({"status": "ok", "rule": updated, "conflicts": conflicts})


@admin_bp.route("/rules/<rule_id>/toggle", methods=["PATCH"])
@admin_required
def toggle_rule(rule_id: str):
    """Enable or disable a rule."""
    db = current_app.extensions["db"]
    rule = db.get_rule(rule_id)
    if not rule:
        return jsonify({"error": "Rule not found."}), 404

    payload = request.get_json(silent=True) or {}
    new_state = bool(payload.get("enabled", not rule["enabled"]))
    db.set_rule_enabled(rule_id, new_state)
    conflicts = RuleValidator.detect_conflicts(db.list_rules(include_disabled=True))
    return jsonify({"status": "ok", "rule_id": rule_id, "enabled": new_state, "conflicts": conflicts})


@admin_bp.route("/rules/<rule_id>", methods=["DELETE"])
@admin_required
def delete_rule(rule_id: str):
    """Delete a rule by ID."""
    db = current_app.extensions["db"]
    if not db.delete_rule(rule_id):
        return jsonify({"error": "Rule not found."}), 404
    conflicts = RuleValidator.detect_conflicts(db.list_rules(include_disabled=True))
    return jsonify({"status": "ok", "deleted_rule_id": rule_id, "conflicts": conflicts})


@admin_bp.route("/rules/preview", methods=["POST"])
@admin_required
def preview_rule():
    """Preview matching behavior of a draft rule against sample input before saving."""
    engine = current_app.extensions["engine"]
    payload = request.get_json(silent=True) or {}
    draft_rule = _normalize_rule_payload(payload.get("rule", {}))
    sample_text = str(payload.get("sample_text", "")).strip()

    valid, errors = RuleValidator.validate_rule(draft_rule)
    if not valid:
        return jsonify({"error": "Validation failed.", "details": errors}), 400

    processed = engine.text_processor.process(sample_text)
    match = engine._evaluate_rule(draft_rule, sample_text, processed.corrected_text, processed.tokens)

    existing_rules = engine.get_rules(include_disabled=True)
    # Replace or append draft to detect potential conflicts
    merged = [r for r in existing_rules if r["rule_id"] != draft_rule["rule_id"]] + [draft_rule]
    draft_conflicts = [
        c
        for c in RuleValidator.detect_conflicts(merged)
        if c["rule_a"] == draft_rule["rule_id"] or c["rule_b"] == draft_rule["rule_id"]
    ]

    return jsonify(
        {
            "matched": match is not None,
            "match_details": {
                "method": match["method"],
                "condition": match["condition"],
                "confidence": match["confidence"],
                "preview_response": draft_rule["responses"][0],
            }
            if match
            else None,
            "draft_conflicts": draft_conflicts,
            "extracted_keywords": processed.keywords,
        }
    )


@admin_bp.route("/playground/test", methods=["POST"])
def playground_test():
    """Test one or multiple sample sentences without mutating conversation analytics."""
    engine = current_app.extensions["engine"]
    payload = request.get_json(silent=True) or {}
    inputs = payload.get("inputs")
    if inputs is None:
        single = str(payload.get("input", ""))
        inputs = [single]
    elif not isinstance(inputs, list):
        inputs = [str(inputs)]

    ctx = payload.get("context") or engine.context_manager.empty_context()
    results = []
    for text in inputs[:15]:
        res = engine.process_message(str(text), context=dict(ctx))
        ctx = res["context"]
        results.append(
            {
                "input": str(text),
                "intent_id": res["intent_id"],
                "intent_name": res["intent_name"],
                "multi_intents": res["multi_intents"],
                "rule_id": res["rule_id"],
                "confidence": res["confidence"],
                "is_unknown": res["is_unknown"],
                "response": res["response"],
                "sentiment": res["sentiment"],
                "explanation": res["explanation"],
            }
        )

    return jsonify({"results": results})


@admin_bp.route("/unknown-queries", methods=["GET"])
def get_unknown_queries():
    """List frequently unanswered queries for Unknown Query Intelligence."""
    db = current_app.extensions["db"]
    include_resolved = request.args.get("include_resolved", "false").lower() == "true"
    queries = db.list_unknown_queries(include_resolved=include_resolved)
    return jsonify({"unknown_queries": queries})


@admin_bp.route("/unknown-queries/<int:qid>/resolve", methods=["POST"])
@admin_required
def resolve_unknown(qid: int):
    """Mark an unknown query as resolved/dismissed."""
    db = current_app.extensions["db"]
    payload = request.get_json(silent=True) or {}
    rule_id = str(payload.get("rule_id", "DISMISSED"))
    if not db.resolve_unknown_query(qid, rule_id):
        return jsonify({"error": "Unknown query not found."}), 404
    return jsonify({"status": "ok"})
