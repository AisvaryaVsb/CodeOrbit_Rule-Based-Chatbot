/* Dashboard page script backed by live SQLite analytics & history */

document.addEventListener("DOMContentLoaded", () => {
  loadDashboardData();
});

async function loadDashboardData() {
  try {
    const [summary, historyData] = await Promise.all([
      window.RuleWise.apiFetch("/api/analytics/summary"),
      window.RuleWise.apiFetch("/api/history/conversations?limit=5"),
    ]);

    // Activities Today cards
    document.getElementById("statTotalConversations").textContent = summary.total_conversations;
    document.getElementById("statConvTodayBadge").textContent = `${summary.conversations_today} today`;
    document.getElementById("statMessagesToday").textContent = summary.messages_today;
    document.getElementById("statTotalMsgsBadge").textContent = `${summary.total_messages} total`;
    document.getElementById("statRulesMatched").textContent = summary.rules_matched;
    document.getElementById("statActiveRulesBadge").textContent = `${summary.active_rules_count} active`;
    document.getElementById("statUnknownCount").textContent = summary.unknown_query_count;
    document.getElementById("statUnresolvedHits").textContent = `${summary.unresolved_unknown_hits} pending review`;

    // Chatbot Performance cards
    document.getElementById("perfSuccessVal").textContent = `${summary.success_rate}%`;
    document.getElementById("perfSuccessBar").style.width = `${summary.success_rate}%`;
    document.getElementById("perfSuccessNote").textContent =
      `${summary.rules_matched} of ${summary.bot_responses_total} bot replies matched`;

    document.getElementById("perfIntentVal").textContent = `${summary.intent_recognition_rate}%`;
    document.getElementById("perfIntentBar").style.width = `${summary.intent_recognition_rate}%`;

    document.getElementById("perfSatisfactionVal").textContent = `${summary.satisfaction_rate}%`;
    document.getElementById("perfSatisfactionBar").style.width = `${summary.satisfaction_rate}%`;
    document.getElementById("perfSatisfactionNote").textContent =
      summary.total_feedback > 0
        ? `${summary.positive_feedback} positive / ${summary.total_feedback} rated`
        : "No feedback ratings yet";

    // Recent Insights
    document.getElementById("insightTopIntent").textContent = summary.most_detected_intent;
    document.getElementById("insightTopFaq").textContent = summary.most_frequent_question;
    document.getElementById("insightUnknown").textContent =
      summary.unknown_query_count > 0
        ? `${summary.unknown_query_count} fallback responses (${summary.unresolved_unknown_hits} unresolved)`
        : "0 unanswered queries";
    document.getElementById("insightFeedback").textContent = summary.latest_feedback
      ? `${summary.latest_feedback.rating} on "${summary.latest_feedback.content}"`
      : "No feedback submitted yet";

    renderActivityCalendar(summary.calendar_activity || {});
    renderRecentConversations(historyData.conversations || []);
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}

function renderRecentConversations(conversations) {
  const container = document.getElementById("recentConversationsList");
  if (!container) return;

  if (!conversations.length) {
    container.innerHTML = `
      <div class="text-center py-4">
        <div class="fw-semibold mb-1">No conversations yet</div>
        <div class="text-secondary small mb-3">Start chatting with RuleWise AI to populate live activity and insights.</div>
        <a href="/chat" class="btn-teal">Start First Chat</a>
      </div>`;
    return;
  }

  container.innerHTML = conversations
    .map((c) => {
      const title = window.RuleWise.escapeHtml(c.title || "Conversation");
      const preview = window.RuleWise.escapeHtml(c.last_message || "No messages yet");
      const intent = window.RuleWise.escapeHtml(c.last_intent_name || c.last_intent || "General");
      const time = window.RuleWise.formatTimestamp(c.updated_at);
      return `
        <a href="/chat?conversation_id=${c.id}" class="conv-row-card">
          <div class="min-width-0" style="overflow:hidden;">
            <div class="fw-bold text-truncate">${title}</div>
            <div class="small text-secondary text-truncate">${preview}</div>
          </div>
          <div class="d-flex align-items-center gap-2 flex-shrink-0">
            <span class="intent-pill">${intent}</span>
            <span class="small text-secondary d-none d-sm-inline">${time}</span>
            <span class="nav-icon-circle" style="width:32px;height:32px;">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="9 18 15 12 9 6"/></svg>
            </span>
          </div>
        </a>`;
    })
    .join("");
}

function renderActivityCalendar(activityMap) {
  const grid = document.getElementById("activityCalendar");
  const label = document.getElementById("calendarMonthLabel");
  if (!grid) return;

  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth();
  const todayDate = now.getDate();

  if (label) {
    label.textContent = now.toLocaleString([], { month: "long", year: "numeric" });
  }

  const weekdays = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];
  let html = weekdays.map((d) => `<div class="cal-weekday">${d}</div>`).join("");

  const firstDayIdx = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  for (let i = 0; i < firstDayIdx; i++) {
    html += `<div class="cal-day empty"></div>`;
  }

  for (let day = 1; day <= daysInMonth; day++) {
    const mm = String(month + 1).padStart(2, "0");
    const dd = String(day).padStart(2, "0");
    const key = `${year}-${mm}-${dd}`;
    const count = activityMap[key] || 0;
    const classes = ["cal-day"];
    if (day === todayDate) classes.push("today");
    else if (count > 0) classes.push("active-day");

    const title = count > 0 ? `${key}: ${count} message(s)` : key;
    html += `<div class="${classes.join(" ")}" title="${title}">${day}</div>`;
  }

  grid.innerHTML = html;
}
