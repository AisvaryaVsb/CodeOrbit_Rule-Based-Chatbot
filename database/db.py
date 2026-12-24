"""SQLite data access layer for RuleWise AI using parameterized queries."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from werkzeug.security import check_password_hash, generate_password_hash


class DatabaseManager:
    """Encapsulates all SQLite connections, initialization, and CRUD operations."""

    def __init__(self, db_path: str | Path, rules_dir: str | Path) -> None:
        self.db_path = Path(db_path)
        self.rules_dir = Path(rules_dir)
        self.schema_path = Path(__file__).resolve().parent / "schema.sql"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def get_connection(self) -> sqlite3.Connection:
        """Open a SQLite connection with Row factory and foreign keys enabled."""
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self, default_admin_user: str = "admin", default_admin_pass: str = "admin123") -> None:
        """Initialize schema, seed rules from JSON if empty, and seed default admin."""
        schema_sql = self.schema_path.read_text(encoding="utf-8")
        with self.get_connection() as conn:
            conn.executescript(schema_sql)

            rule_count = conn.execute("SELECT COUNT(*) FROM rules").fetchone()[0]
            if rule_count == 0:
                self._seed_rules_from_json(conn)

            admin_count = conn.execute("SELECT COUNT(*) FROM admin_users").fetchone()[0]
            if admin_count == 0:
                pw_hash = generate_password_hash(default_admin_pass)
                conn.execute(
                    "INSERT INTO admin_users (username, password_hash) VALUES (?, ?)",
                    (default_admin_user, pw_hash),
                )
            conn.commit()

    def _seed_rules_from_json(self, conn: sqlite3.Connection) -> None:
        """Load initial rule definitions from rules/responses.json into SQLite."""
        responses_file = self.rules_dir / "responses.json"
        if not responses_file.exists():
            return
        data = json.loads(responses_file.read_text(encoding="utf-8"))
        for rule in data.get("rules", []):
            conn.execute(
                """
                INSERT OR IGNORE INTO rules (
                    rule_id, intent_id, name, keywords_json, phrases_json,
                    patterns_json, responses_json, priority, enabled, usage_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    rule["rule_id"],
                    rule["intent_id"],
                    rule["name"],
                    json.dumps(rule.get("keywords", [])),
                    json.dumps(rule.get("phrases", [])),
                    json.dumps(rule.get("patterns", [])),
                    json.dumps(rule.get("responses", [])),
                    int(rule.get("priority", 50)),
                    1 if rule.get("enabled", True) else 0,
                ),
            )

    # ------------------------------------------------------------------
    # Rule Management
    # ------------------------------------------------------------------
    @staticmethod
    def _row_to_rule(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "rule_id": row["rule_id"],
            "intent_id": row["intent_id"],
            "name": row["name"],
            "keywords": json.loads(row["keywords_json"]),
            "phrases": json.loads(row["phrases_json"]),
            "patterns": json.loads(row["patterns_json"]),
            "responses": json.loads(row["responses_json"]),
            "priority": int(row["priority"]),
            "enabled": bool(row["enabled"]),
            "usage_count": int(row["usage_count"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_rules(self, include_disabled: bool = True) -> List[Dict[str, Any]]:
        """Return all rules ordered by priority descending."""
        query = "SELECT * FROM rules"
        if not include_disabled:
            query += " WHERE enabled = 1"
        query += " ORDER BY priority DESC, rule_id ASC"
        with self.get_connection() as conn:
            rows = conn.execute(query).fetchall()
        return [self._row_to_rule(r) for r in rows]

    def get_rule(self, rule_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a single rule by rule_id."""
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        return self._row_to_rule(row) if row else None

    def upsert_rule(self, rule_data: Dict[str, Any], is_new: bool = False) -> Dict[str, Any]:
        """Insert or update a rule in SQLite."""
        rule_id = rule_data["rule_id"].strip()
        with self.get_connection() as conn:
            existing = conn.execute("SELECT rule_id FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
            if is_new and existing:
                raise ValueError(f"Rule ID '{rule_id}' already exists.")
            if existing:
                conn.execute(
                    """
                    UPDATE rules
                    SET intent_id = ?, name = ?, keywords_json = ?, phrases_json = ?,
                        patterns_json = ?, responses_json = ?, priority = ?, enabled = ?,
                        updated_at = datetime('now', 'localtime')
                    WHERE rule_id = ?
                    """,
                    (
                        rule_data["intent_id"].strip(),
                        rule_data["name"].strip(),
                        json.dumps(rule_data.get("keywords", [])),
                        json.dumps(rule_data.get("phrases", [])),
                        json.dumps(rule_data.get("patterns", [])),
                        json.dumps(rule_data.get("responses", [])),
                        int(rule_data.get("priority", 50)),
                        1 if rule_data.get("enabled", True) else 0,
                        rule_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO rules (
                        rule_id, intent_id, name, keywords_json, phrases_json,
                        patterns_json, responses_json, priority, enabled, usage_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        rule_id,
                        rule_data["intent_id"].strip(),
                        rule_data["name"].strip(),
                        json.dumps(rule_data.get("keywords", [])),
                        json.dumps(rule_data.get("phrases", [])),
                        json.dumps(rule_data.get("patterns", [])),
                        json.dumps(rule_data.get("responses", [])),
                        int(rule_data.get("priority", 50)),
                        1 if rule_data.get("enabled", True) else 0,
                    ),
                )
            conn.commit()
        return self.get_rule(rule_id)  # type: ignore[return-value]

    def set_rule_enabled(self, rule_id: str, enabled: bool) -> bool:
        """Toggle enabled flag for a rule."""
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE rules SET enabled = ?, updated_at = datetime('now', 'localtime') WHERE rule_id = ?",
                (1 if enabled else 0, rule_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def delete_rule(self, rule_id: str) -> bool:
        """Delete a rule by ID."""
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM rules WHERE rule_id = ?", (rule_id,))
            conn.commit()
            return cur.rowcount > 0

    def increment_rule_usage(self, rule_id: str) -> None:
        """Increment usage counter when a stored rule produces a response."""
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE rules SET usage_count = usage_count + 1 WHERE rule_id = ?",
                (rule_id,),
            )
            conn.commit()

    # ------------------------------------------------------------------
    # Conversations & Messages
    # ------------------------------------------------------------------
    def create_conversation(
        self,
        session_key: str,
        title: str = "New Conversation",
        user_name: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Create a new conversation record and return its ID."""
        ctx_json = json.dumps(context or {})
        with self.get_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO conversations (session_key, title, user_name, context_json)
                VALUES (?, ?, ?, ?)
                """,
                (session_key, title[:80], user_name, ctx_json),
            )
            conn.commit()
            return int(cur.lastrowid)

    def get_conversation(self, conversation_id: int) -> Optional[Dict[str, Any]]:
        """Get conversation metadata and context."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "session_key": row["session_key"],
            "title": row["title"],
            "user_name": row["user_name"],
            "last_intent": row["last_intent"],
            "context": json.loads(row["context_json"] or "{}"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def update_conversation_context(
        self,
        conversation_id: int,
        context: Dict[str, Any],
        last_intent: Optional[str] = None,
        title: Optional[str] = None,
    ) -> None:
        """Persist updated conversation context and metadata."""
        user_name = context.get("user_name")
        with self.get_connection() as conn:
            if title:
                conn.execute(
                    """
                    UPDATE conversations
                    SET context_json = ?, user_name = ?, last_intent = ?, title = ?,
                        updated_at = datetime('now', 'localtime')
                    WHERE id = ?
                    """,
                    (json.dumps(context), user_name, last_intent, title[:80], conversation_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE conversations
                    SET context_json = ?, user_name = ?, last_intent = ?,
                        updated_at = datetime('now', 'localtime')
                    WHERE id = ?
                    """,
                    (json.dumps(context), user_name, last_intent, conversation_id),
                )
            conn.commit()

    def add_message(
        self,
        conversation_id: int,
        sender: str,
        content: str,
        intent_id: Optional[str] = None,
        intent_name: Optional[str] = None,
        rule_id: Optional[str] = None,
        confidence: float = 0.0,
        sentiment: str = "Neutral",
        is_unknown: bool = False,
        explanation: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Insert a user or bot message into SQLite and touch conversation updated_at."""
        with self.get_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO messages (
                    conversation_id, sender, content, intent_id, intent_name,
                    rule_id, confidence, sentiment, is_unknown, explanation_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    sender,
                    content,
                    intent_id,
                    intent_name,
                    rule_id,
                    float(confidence),
                    sentiment,
                    1 if is_unknown else 0,
                    json.dumps(explanation) if explanation else None,
                ),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = datetime('now', 'localtime') WHERE id = ?",
                (conversation_id,),
            )
            conn.commit()
            return int(cur.lastrowid)

    def get_conversation_messages(self, conversation_id: int) -> List[Dict[str, Any]]:
        """Return chronological messages for a conversation."""
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id ASC",
                (conversation_id,),
            ).fetchall()
        results: List[Dict[str, Any]] = []
        for r in rows:
            results.append(
                {
                    "id": r["id"],
                    "conversation_id": r["conversation_id"],
                    "sender": r["sender"],
                    "content": r["content"],
                    "intent_id": r["intent_id"],
                    "intent_name": r["intent_name"],
                    "rule_id": r["rule_id"],
                    "confidence": r["confidence"],
                    "sentiment": r["sentiment"],
                    "is_unknown": bool(r["is_unknown"]),
                    "explanation": json.loads(r["explanation_json"]) if r["explanation_json"] else None,
                    "feedback": int(r["feedback"]),
                    "created_at": r["created_at"],
                }
            )
        return results

    def list_conversations(
        self,
        search: str = "",
        date_filter: str = "",
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """List conversations with last message preview, search, and optional YYYY-MM-DD date filter."""
        sql = """
            SELECT c.id, c.title, c.user_name, c.last_intent, c.created_at, c.updated_at,
                   COUNT(m.id) AS message_count,
                   (SELECT content FROM messages m2 WHERE m2.conversation_id = c.id ORDER BY m2.id DESC LIMIT 1) AS last_message,
                   (SELECT intent_name FROM messages m3 WHERE m3.conversation_id = c.id AND m3.sender = 'bot' ORDER BY m3.id DESC LIMIT 1) AS last_intent_name
            FROM conversations c
            LEFT JOIN messages m ON m.conversation_id = c.id
            WHERE 1=1
        """
        params: List[Any] = []
        if search:
            like = f"%{search}%"
            sql += """
                AND (c.title LIKE ? OR EXISTS (
                    SELECT 1 FROM messages ms WHERE ms.conversation_id = c.id AND ms.content LIKE ?
                ))
            """
            params.extend([like, like])
        if date_filter:
            sql += " AND date(c.updated_at) = date(?)"
            params.append(date_filter)

        sql += " GROUP BY c.id ORDER BY c.updated_at DESC LIMIT ?"
        params.append(limit)

        with self.get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def delete_conversation(self, conversation_id: int) -> bool:
        """Delete a conversation and its messages via cascade."""
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            conn.commit()
            return cur.rowcount > 0

    def record_feedback(self, message_id: int, rating: int) -> bool:
        """Store thumbs up (1) or thumbs down (-1) feedback on a bot message."""
        if rating not in (-1, 0, 1):
            raise ValueError("Feedback rating must be -1, 0, or 1.")
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE messages SET feedback = ? WHERE id = ? AND sender = 'bot'",
                (rating, message_id),
            )
            conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Unknown Queries & Smart Fallback Tracking
    # ------------------------------------------------------------------
    def log_unknown_query(self, raw_query: str, normalized_query: str) -> None:
        """Record or increment frequency of an unanswered user query."""
        norm = (normalized_query or raw_query).strip().lower()
        if not norm:
            return
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO unknown_queries (query_text, normalized_query, hit_count, resolved)
                VALUES (?, ?, 1, 0)
                ON CONFLICT(normalized_query) DO UPDATE SET
                    hit_count = hit_count + 1,
                    query_text = excluded.query_text,
                    last_seen_at = datetime('now', 'localtime')
                """,
                (raw_query.strip(), norm),
            )
            conn.commit()

    def list_unknown_queries(self, include_resolved: bool = False) -> List[Dict[str, Any]]:
        """List frequently unanswered queries for admin review."""
        sql = "SELECT * FROM unknown_queries"
        if not include_resolved:
            sql += " WHERE resolved = 0"
        sql += " ORDER BY hit_count DESC, last_seen_at DESC"
        with self.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
        return [dict(r) for r in rows]

    def resolve_unknown_query(self, query_id: int, rule_id: str) -> bool:
        """Mark an unknown query as resolved once an admin creates a rule for it."""
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE unknown_queries SET resolved = 1, resolved_rule_id = ? WHERE id = ?",
                (rule_id, query_id),
            )
            conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Admin Authentication
    # ------------------------------------------------------------------
    def verify_admin(self, username: str, password: str) -> bool:
        """Verify administrator username and hashed password."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT password_hash FROM admin_users WHERE username = ?",
                (username.strip(),),
            ).fetchone()
        if not row:
            return False
        return check_password_hash(row["password_hash"], password)

    def update_admin_password(self, username: str, new_password: str) -> bool:
        """Update hashed password for an administrator."""
        pw_hash = generate_password_hash(new_password)
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE admin_users SET password_hash = ? WHERE username = ?",
                (pw_hash, username),
            )
            conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # User Settings
    # ------------------------------------------------------------------
    def get_settings(self, session_key: str) -> Dict[str, Any]:
        """Retrieve persisted user personalization settings for a session."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM user_settings WHERE session_key = ?", (session_key,)
            ).fetchone()
        if not row:
            return {
                "nickname": "",
                "theme": "light",
                "show_transparency": True,
                "show_suggestions": True,
                "save_history": True,
            }
        return {
            "nickname": row["nickname"],
            "theme": row["theme"],
            "show_transparency": bool(row["show_transparency"]),
            "show_suggestions": bool(row["show_suggestions"]),
            "save_history": bool(row["save_history"]),
        }

    def save_settings(self, session_key: str, settings: Dict[str, Any]) -> Dict[str, Any]:
        """Save user preferences into SQLite."""
        theme = "dark" if settings.get("theme") == "dark" else "light"
        nickname = str(settings.get("nickname", "")).strip()[:40]
        show_transparency = 1 if settings.get("show_transparency", True) else 0
        show_suggestions = 1 if settings.get("show_suggestions", True) else 0
        save_history = 1 if settings.get("save_history", True) else 0

        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO user_settings (
                    session_key, nickname, theme, show_transparency, show_suggestions, save_history
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_key) DO UPDATE SET
                    nickname = excluded.nickname,
                    theme = excluded.theme,
                    show_transparency = excluded.show_transparency,
                    show_suggestions = excluded.show_suggestions,
                    save_history = excluded.save_history,
                    updated_at = datetime('now', 'localtime')
                """,
                (session_key, nickname, theme, show_transparency, show_suggestions, save_history),
            )
            conn.commit()
        return self.get_settings(session_key)

    # ------------------------------------------------------------------
    # Real-Time Analytics Queries (No Fake Numbers)
    # ------------------------------------------------------------------
    def get_analytics_summary(self) -> Dict[str, Any]:
        """Compute live analytics metrics directly from SQLite tables."""
        with self.get_connection() as conn:
            total_conversations = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
            conversations_today = conn.execute(
                "SELECT COUNT(*) FROM conversations WHERE date(created_at) = date('now', 'localtime')"
            ).fetchone()[0]
            total_messages = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            messages_today = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE date(created_at) = date('now', 'localtime')"
            ).fetchone()[0]

            bot_total = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE sender = 'bot'"
            ).fetchone()[0]
            successful_matches = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE sender = 'bot' AND is_unknown = 0"
            ).fetchone()[0]
            unknown_responses = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE sender = 'bot' AND is_unknown = 1"
            ).fetchone()[0]
            unresolved_unknown_count = conn.execute(
                "SELECT COALESCE(SUM(hit_count), 0) FROM unknown_queries WHERE resolved = 0"
            ).fetchone()[0]

            pos_feedback = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE sender = 'bot' AND feedback = 1"
            ).fetchone()[0]
            neg_feedback = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE sender = 'bot' AND feedback = -1"
            ).fetchone()[0]
            total_feedback = pos_feedback + neg_feedback

            intent_rows = conn.execute(
                """
                SELECT COALESCE(intent_name, 'Unknown Intent') AS intent_name,
                       COUNT(*) AS count
                FROM messages
                WHERE sender = 'bot'
                GROUP BY COALESCE(intent_name, 'Unknown Intent')
                ORDER BY count DESC
                """
            ).fetchall()

            sentiment_rows = conn.execute(
                """
                SELECT sentiment, COUNT(*) AS count
                FROM messages
                WHERE sender = 'user'
                GROUP BY sentiment
                ORDER BY count DESC
                """
            ).fetchall()

            daily_rows = conn.execute(
                """
                SELECT date(created_at) AS day,
                       COUNT(DISTINCT conversation_id) AS conversations,
                       COUNT(*) AS messages
                FROM messages
                WHERE date(created_at) >= date('now', 'localtime', '-13 days')
                GROUP BY date(created_at)
                ORDER BY day ASC
                """
            ).fetchall()

            unknown_daily_rows = conn.execute(
                """
                SELECT date(created_at) AS day, COUNT(*) AS count
                FROM messages
                WHERE sender = 'bot' AND is_unknown = 1
                  AND date(created_at) >= date('now', 'localtime', '-13 days')
                GROUP BY date(created_at)
                ORDER BY day ASC
                """
            ).fetchall()

            top_rules = conn.execute(
                """
                SELECT rule_id, name, intent_id, usage_count, priority, enabled
                FROM rules
                ORDER BY usage_count DESC, priority DESC
                LIMIT 10
                """
            ).fetchall()

            least_used_rules = conn.execute(
                """
                SELECT rule_id, name, intent_id, usage_count, priority, enabled
                FROM rules
                WHERE enabled = 1
                ORDER BY usage_count ASC, priority ASC
                LIMIT 5
                """
            ).fetchall()

            faq_rows = conn.execute(
                """
                SELECT LOWER(TRIM(content)) AS question,
                       MAX(content) AS sample_question,
                       COUNT(*) AS count
                FROM messages
                WHERE sender = 'user' AND LENGTH(TRIM(content)) > 0
                GROUP BY LOWER(TRIM(content))
                ORDER BY count DESC
                LIMIT 6
                """
            ).fetchall()

            latest_feedback_row = conn.execute(
                """
                SELECT content, feedback, intent_name, created_at
                FROM messages
                WHERE sender = 'bot' AND feedback != 0
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()

            active_rules_count = conn.execute(
                "SELECT COUNT(*) FROM rules WHERE enabled = 1"
            ).fetchone()[0]
            total_rules_count = conn.execute("SELECT COUNT(*) FROM rules").fetchone()[0]

            calendar_activity_rows = conn.execute(
                """
                SELECT date(created_at) AS day, COUNT(*) AS count
                FROM messages
                WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now', 'localtime')
                GROUP BY date(created_at)
                """
            ).fetchall()

        success_rate = round((successful_matches / bot_total) * 100, 1) if bot_total else 0.0
        intent_recognition_rate = success_rate
        satisfaction_rate = round((pos_feedback / total_feedback) * 100, 1) if total_feedback else 0.0

        intent_dist = [dict(r) for r in intent_rows]
        most_detected_intent = intent_dist[0]["intent_name"] if intent_dist else "No data yet"
        faqs = [dict(r) for r in faq_rows]
        most_frequent_question = faqs[0]["sample_question"] if faqs else "No questions asked yet"

        latest_feedback = None
        if latest_feedback_row:
            latest_feedback = {
                "rating": "Positive" if latest_feedback_row["feedback"] == 1 else "Negative",
                "intent_name": latest_feedback_row["intent_name"],
                "content": latest_feedback_row["content"][:90],
                "created_at": latest_feedback_row["created_at"],
            }

        return {
            "total_conversations": total_conversations,
            "conversations_today": conversations_today,
            "total_messages": total_messages,
            "messages_today": messages_today,
            "rules_matched": successful_matches,
            "unknown_query_count": unknown_responses,
            "unresolved_unknown_hits": unresolved_unknown_count,
            "bot_responses_total": bot_total,
            "success_rate": success_rate,
            "intent_recognition_rate": intent_recognition_rate,
            "satisfaction_rate": satisfaction_rate,
            "positive_feedback": pos_feedback,
            "negative_feedback": neg_feedback,
            "total_feedback": total_feedback,
            "active_rules_count": active_rules_count,
            "total_rules_count": total_rules_count,
            "intent_distribution": intent_dist,
            "sentiment_distribution": [dict(r) for r in sentiment_rows],
            "daily_activity": [dict(r) for r in daily_rows],
            "unknown_daily": [dict(r) for r in unknown_daily_rows],
            "rule_usage": [dict(r) for r in top_rules],
            "least_used_rules": [dict(r) for r in least_used_rules],
            "frequent_questions": faqs,
            "most_detected_intent": most_detected_intent,
            "most_frequent_question": most_frequent_question,
            "latest_feedback": latest_feedback,
            "calendar_activity": {r["day"]: r["count"] for r in calendar_activity_rows},
        }
