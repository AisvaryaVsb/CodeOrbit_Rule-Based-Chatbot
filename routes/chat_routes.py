"""Chat, context memory, feedback, and user personalization API routes."""

from __future__ import annotations

import uuid
from typing import Any, Dict

from flask import Blueprint, current_app, jsonify, request, session

chat_bp = Blueprint("chat_api", __name__, url_prefix="/api")


def get_session_key() -> str:
    """Ensure every browser visitor has a stable session key."""
    if "session_key" not in session:
        session["session_key"] = str(uuid.uuid4())
    return str(session["session_key"])


def _build_welcome_message(nickname: str | None) -> str:
    if nickname:
        return (
            f"Welcome back, {nickname}! I'm RuleWise AI — Smart Conversations. "
            "Clear Responses. No Guesswork. Ask me anything or click 'Why this response?' on any reply."
        )
    return (
        "Hello! Welcome to RuleWise AI — Smart Conversations. Clear Responses. No Guesswork. "
        "Ask me about programming, technology, study tips, or tell me your name!"
    )


@chat_bp.route("/chat/session", methods=["GET"])
def get_chat_session():
    """Return active conversation state, messages, suggestions, and settings."""
    db = current_app.extensions["db"]
    engine = current_app.extensions["engine"]
    skey = get_session_key()
    settings = db.get_settings(skey)

    conv_id = request.args.get("conversation_id", type=int) or session.get("active_conversation_id")
    conversation = db.get_conversation(conv_id) if conv_id else None

    if not conversation:
        init_ctx = engine.context_manager.empty_context()
        if settings.get("nickname"):
            init_ctx["user_name"] = settings["nickname"]
        conv_id = db.create_conversation(
            session_key=skey,
            title="New Conversation",
            user_name=init_ctx.get("user_name"),
            context=init_ctx,
        )
        session["active_conversation_id"] = conv_id
        conversation = db.get_conversation(conv_id)
    else:
        session["active_conversation_id"] = conversation["id"]

    messages = db.get_conversation_messages(conversation["id"])
    return jsonify(
        {
            "conversation": conversation,
            "messages": messages,
            "welcome_message": _build_welcome_message(
                conversation["context"].get("user_name") or settings.get("nickname")
            ),
            "suggestions": engine.suggested_questions,
            "settings": settings,
        }
    )


@chat_bp.route("/chat/message", methods=["POST"])
def send_message():
    """Process a user message through the deterministic rule engine and persist to SQLite."""
    db = current_app.extensions["db"]
    engine = current_app.extensions["engine"]
    skey = get_session_key()
    settings = db.get_settings(skey)

    payload: Dict[str, Any] = request.get_json(silent=True) or {}
    raw_message = str(payload.get("message", ""))
    conv_id = payload.get("conversation_id") or session.get("active_conversation_id")

    conversation = db.get_conversation(int(conv_id)) if conv_id else None
    if not conversation:
        init_ctx = engine.context_manager.empty_context()
        if settings.get("nickname"):
            init_ctx["user_name"] = settings["nickname"]
        conv_id = db.create_conversation(
            session_key=skey,
            title="New Conversation",
            user_name=init_ctx.get("user_name"),
            context=init_ctx,
        )
        conversation = db.get_conversation(conv_id)
    conv_id = conversation["id"]
    session["active_conversation_id"] = conv_id

    # Retrieve last bot message to avoid duplicate consecutive template variations
    existing_msgs = db.get_conversation_messages(conv_id)
    last_bot_msg = None
    for m in reversed(existing_msgs):
        if m["sender"] == "bot":
            last_bot_msg = m["content"]
            break

    context = conversation.get("context") or engine.context_manager.empty_context()
    if not context.get("user_name") and settings.get("nickname"):
        context["user_name"] = settings["nickname"]

    result = engine.process_message(
        raw_message,
        context=context,
        last_bot_response=last_bot_msg,
    )

    save_history = settings.get("save_history", True)
    user_msg_id = None
    bot_msg_id = None

    if raw_message.strip() and save_history:
        user_msg_id = db.add_message(
            conversation_id=conv_id,
            sender="user",
            content=raw_message.strip(),
            intent_id=result["intent_id"],
            intent_name=result["intent_name"],
            sentiment=result["sentiment"]["label"],
        )
        bot_msg_id = db.add_message(
            conversation_id=conv_id,
            sender="bot",
            content=result["response"],
            intent_id=result["intent_id"],
            intent_name=result["intent_name"],
            rule_id=result["rule_id"],
            confidence=result["confidence"],
            sentiment=result["sentiment"]["label"],
            is_unknown=result["is_unknown"],
            explanation=result["explanation"],
        )

        # Update conversation title from first substantive user message
        new_title = None
        if conversation["title"] == "New Conversation":
            trimmed = raw_message.strip()
            new_title = trimmed[:55] + ("..." if len(trimmed) > 55 else "")
        db.update_conversation_context(
            conversation_id=conv_id,
            context=result["context"],
            last_intent=result["intent_name"],
            title=new_title,
        )

        if result["is_unknown"]:
            db.log_unknown_query(raw_message.strip(), result["explanation"]["normalized_input"])
        elif result["rule_id"] not in ("RULE_EMPTY_INPUT", "RULE_FALLBACK_000"):
            db.increment_rule_usage(result["rule_id"])
    else:
        # Even if history saving is paused or message was empty, persist updated context
        db.update_conversation_context(
            conversation_id=conv_id,
            context=result["context"],
            last_intent=result["intent_name"],
        )

    return jsonify(
        {
            "conversation_id": conv_id,
            "user_message": {
                "id": user_msg_id,
                "sender": "user",
                "content": raw_message.strip(),
                "sentiment": result["sentiment"]["label"],
            },
            "bot_message": {
                "id": bot_msg_id,
                "sender": "bot",
                "content": result["response"],
                "intent_id": result["intent_id"],
                "intent_name": result["intent_name"],
                "multi_intents": result["multi_intents"],
                "rule_id": result["rule_id"],
                "confidence": result["confidence"],
                "is_unknown": result["is_unknown"],
                "sentiment": result["sentiment"],
                "explanation": result["explanation"],
                "feedback": 0,
            },
            "suggestions": result["suggestions"],
            "context": result["context"],
        }
    )


@chat_bp.route("/chat/new", methods=["POST"])
def new_chat():
    """Start a new conversation thread."""
    db = current_app.extensions["db"]
    engine = current_app.extensions["engine"]
    skey = get_session_key()
    settings = db.get_settings(skey)

    init_ctx = engine.context_manager.empty_context()
    if settings.get("nickname"):
        init_ctx["user_name"] = settings["nickname"]

    conv_id = db.create_conversation(
        session_key=skey,
        title="New Conversation",
        user_name=init_ctx.get("user_name"),
        context=init_ctx,
    )
    session["active_conversation_id"] = conv_id
    conversation = db.get_conversation(conv_id)

    return jsonify(
        {
            "conversation": conversation,
            "welcome_message": _build_welcome_message(settings.get("nickname")),
            "suggestions": engine.suggested_questions,
        }
    )


@chat_bp.route("/chat/reset-memory", methods=["POST"])
def reset_memory():
    """Clear stored conversational memory (name, preferences, previous intent)."""
    db = current_app.extensions["db"]
    engine = current_app.extensions["engine"]
    payload = request.get_json(silent=True) or {}
    conv_id = payload.get("conversation_id") or session.get("active_conversation_id")

    empty_ctx = engine.context_manager.empty_context()
    if conv_id and db.get_conversation(int(conv_id)):
        db.update_conversation_context(int(conv_id), empty_ctx, last_intent=None)

    return jsonify({"status": "ok", "context": empty_ctx, "message": "Conversation memory cleared."})


@chat_bp.route("/chat/feedback", methods=["POST"])
def submit_feedback():
    """Record thumbs-up (1) or thumbs-down (-1) quality feedback for a bot message."""
    db = current_app.extensions["db"]
    payload = request.get_json(silent=True) or {}
    message_id = payload.get("message_id")
    rating = payload.get("rating")

    if message_id is None or rating is None:
        return jsonify({"error": "message_id and rating are required."}), 400
    try:
        updated = db.record_feedback(int(message_id), int(rating))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not updated:
        return jsonify({"error": "Bot message not found."}), 404
    return jsonify({"status": "ok", "message_id": int(message_id), "rating": int(rating)})


@chat_bp.route("/settings", methods=["GET", "POST"])
def user_settings():
    """Get or update user personalization settings."""
    db = current_app.extensions["db"]
    skey = get_session_key()

    if request.method == "GET":
        return jsonify(db.get_settings(skey))

    payload = request.get_json(silent=True) or {}
    saved = db.save_settings(skey, payload)
    session["theme"] = saved["theme"]
    session["nickname"] = saved["nickname"]
    return jsonify({"status": "ok", "settings": saved})
