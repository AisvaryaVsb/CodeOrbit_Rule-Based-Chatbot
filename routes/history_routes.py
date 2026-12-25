"""Conversation history search, inspection, deletion, and TXT/JSON export routes."""

from __future__ import annotations

import json

from flask import Blueprint, Response, current_app, jsonify, request

history_bp = Blueprint("history_api", __name__, url_prefix="/api/history")


@history_bp.route("/conversations", methods=["GET"])
def list_conversations():
    """List conversations with optional search term and date filter (YYYY-MM-DD)."""
    db = current_app.extensions["db"]
    search = request.args.get("search", "").strip()
    date_filter = request.args.get("date", "").strip()
    limit = request.args.get("limit", default=50, type=int)
    rows = db.list_conversations(search=search, date_filter=date_filter, limit=min(limit, 200))
    return jsonify({"conversations": rows})


@history_bp.route("/conversations/<int:conv_id>", methods=["GET"])
def get_conversation_detail(conv_id: int):
    """Fetch a single conversation and all its messages."""
    db = current_app.extensions["db"]
    conv = db.get_conversation(conv_id)
    if not conv:
        return jsonify({"error": "Conversation not found."}), 404
    messages = db.get_conversation_messages(conv_id)
    return jsonify({"conversation": conv, "messages": messages})


@history_bp.route("/conversations/<int:conv_id>", methods=["DELETE"])
def delete_conversation(conv_id: int):
    """Delete a conversation from SQLite."""
    db = current_app.extensions["db"]
    deleted = db.delete_conversation(conv_id)
    if not deleted:
        return jsonify({"error": "Conversation not found."}), 404
    return jsonify({"status": "ok", "deleted_id": conv_id})


@history_bp.route("/conversations/<int:conv_id>/export", methods=["GET"])
def export_conversation(conv_id: int):
    """Export a conversation transcript in TXT or JSON format."""
    db = current_app.extensions["db"]
    conv = db.get_conversation(conv_id)
    if not conv:
        return jsonify({"error": "Conversation not found."}), 404

    messages = db.get_conversation_messages(conv_id)
    fmt = request.args.get("format", "json").lower()

    if fmt == "txt":
        lines = [
            "RuleWise AI — Conversation Export",
            f"Title: {conv['title']}",
            f"Conversation ID: {conv['id']}",
            f"Created: {conv['created_at']}",
            "-" * 60,
        ]
        for m in messages:
            role = "User" if m["sender"] == "user" else "RuleWise AI"
            meta = []
            if m.get("intent_name"):
                meta.append(f"Intent: {m['intent_name']}")
            if m.get("rule_id"):
                meta.append(f"Rule: {m['rule_id']}")
            if m.get("sentiment"):
                meta.append(f"Sentiment: {m['sentiment']}")
            meta_str = f" [{' | '.join(meta)}]" if meta else ""
            lines.append(f"[{m['created_at']}] {role}{meta_str}:")
            lines.append(m["content"])
            lines.append("")
        body = "\n".join(lines)
        return Response(
            body,
            mimetype="text/plain; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename=rulewise_chat_{conv_id}.txt"},
        )

    export_payload = {
        "application": "RuleWise AI",
        "conversation": conv,
        "messages": messages,
    }
    return Response(
        json.dumps(export_payload, indent=2),
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=rulewise_chat_{conv_id}.json"},
    )
