"""Analytics API and CSV export backed by real SQLite metrics."""

from __future__ import annotations

import csv
import io

from flask import Blueprint, Response, current_app, jsonify

analytics_bp = Blueprint("analytics_api", __name__, url_prefix="/api/analytics")


@analytics_bp.route("/summary", methods=["GET"])
def analytics_summary():
    """Return real-time chatbot analytics computed from SQLite."""
    db = current_app.extensions["db"]
    summary = db.get_analytics_summary()
    return jsonify(summary)


@analytics_bp.route("/export", methods=["GET"])
def export_analytics_csv():
    """Export live analytics summary, intent breakdown, and rule stats as CSV."""
    db = current_app.extensions["db"]
    summary = db.get_analytics_summary()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["RuleWise AI Analytics Report"])
    writer.writerow(["Metric", "Value"])
    writer.writerow(["Total Conversations", summary["total_conversations"]])
    writer.writerow(["Conversations Today", summary["conversations_today"]])
    writer.writerow(["Total Messages", summary["total_messages"]])
    writer.writerow(["Messages Today", summary["messages_today"]])
    writer.writerow(["Successful Rule Matches", summary["rules_matched"]])
    writer.writerow(["Unknown Queries", summary["unknown_query_count"]])
    writer.writerow(["Success Rate (%)", summary["success_rate"]])
    writer.writerow(["User Satisfaction (%)", summary["satisfaction_rate"]])
    writer.writerow(["Positive Feedback", summary["positive_feedback"]])
    writer.writerow(["Negative Feedback", summary["negative_feedback"]])
    writer.writerow([])

    writer.writerow(["Intent Distribution"])
    writer.writerow(["Intent Name", "Responses"])
    for item in summary["intent_distribution"]:
        writer.writerow([item["intent_name"], item["count"]])
    writer.writerow([])

    writer.writerow(["Rule Usage Statistics"])
    writer.writerow(["Rule ID", "Rule Name", "Intent ID", "Priority", "Usage Count", "Enabled"])
    for rule in summary["rule_usage"]:
        writer.writerow(
            [
                rule["rule_id"],
                rule["name"],
                rule["intent_id"],
                rule["priority"],
                rule["usage_count"],
                "Yes" if rule["enabled"] else "No",
            ]
        )

    csv_data = output.getvalue()
    return Response(
        csv_data,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=rulewise_analytics.csv"},
    )
