/* Analytics Dashboard with Chart.js backed by real SQLite data */

const chartInstances = {};

document.addEventListener("DOMContentLoaded", () => {
  loadAnalytics();
  document.getElementById("refreshAnalyticsBtn")?.addEventListener("click", loadAnalytics);
});

function destroyChart(key) {
  if (chartInstances[key]) {
    chartInstances[key].destroy();
    delete chartInstances[key];
  }
}

async function loadAnalytics() {
  try {
    const data = await window.RuleWise.apiFetch("/api/analytics/summary");

    document.getElementById("anaTotalConv").textContent = data.total_conversations;
    document.getElementById("anaConvToday").textContent = `${data.conversations_today} today`;
    document.getElementById("anaTotalMsg").textContent = data.total_messages;
    document.getElementById("anaMsgToday").textContent = `${data.messages_today} today`;
    document.getElementById("anaSuccessRate").textContent = `${data.success_rate}%`;
    document.getElementById("anaUnknownCount").textContent = `${data.unknown_query_count} unknown queries`;
    document.getElementById("anaSatisfaction").textContent = `${data.satisfaction_rate}%`;
    document.getElementById("anaFeedbackCounts").textContent =
      `${data.positive_feedback} 👍 / ${data.negative_feedback} 👎`;

    if (typeof Chart !== "undefined") {
      renderDailyChart(data.daily_activity || []);
      renderIntentChart(data.intent_distribution || []);
      renderRuleUsageChart(data.rule_usage || []);
      renderSentimentChart(data.sentiment_distribution || []);
      renderUnknownTrendChart(data.unknown_daily || []);
    }

    renderFaqTable(data.frequent_questions || []);
    renderLeastUsedRules(data.least_used_rules || []);
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}

function renderDailyChart(daily) {
  destroyChart("daily");
  const ctx = document.getElementById("dailyActivityChart");
  if (!ctx) return;

  const labels = daily.length ? daily.map((d) => d.day) : ["No data yet"];
  const convCounts = daily.length ? daily.map((d) => d.conversations) : [0];
  const msgCounts = daily.length ? daily.map((d) => d.messages) : [0];

  chartInstances.daily = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Messages",
          data: msgCounts,
          borderColor: "#267B75",
          backgroundColor: "rgba(205, 229, 225, 0.45)",
          fill: true,
          tension: 0.35,
        },
        {
          label: "Conversations",
          data: convCounts,
          borderColor: "#B388EB",
          backgroundColor: "rgba(222, 210, 234, 0.35)",
          fill: false,
          tension: 0.35,
        },
      ],
    },
    options: { responsive: true, maintainAspectRatio: false },
  });
}

function renderIntentChart(intents) {
  destroyChart("intent");
  const ctx = document.getElementById("intentDoughnutChart");
  if (!ctx) return;

  const labels = intents.length ? intents.map((i) => i.intent_name) : ["No responses yet"];
  const values = intents.length ? intents.map((i) => i.count) : [1];
  const colors = ["#CDE5E1", "#F8D5E8", "#F9E5A5", "#DED2EA", "#A8D5CF", "#F4C2DC", "#B6E2DD"];

  chartInstances.intent = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{ data: values, backgroundColor: intents.length ? colors : ["#E9ECEF"], borderWidth: 2 }],
    },
    options: { responsive: true, maintainAspectRatio: false, cutout: "62%" },
  });
}

function renderRuleUsageChart(rules) {
  destroyChart("rules");
  const ctx = document.getElementById("ruleUsageBarChart");
  if (!ctx) return;

  const top = rules.slice(0, 8);
  chartInstances.rules = new Chart(ctx, {
    type: "bar",
    data: {
      labels: top.map((r) => r.rule_id.replace("RULE_", "")),
      datasets: [
        {
          label: "Trigger Count",
          data: top.map((r) => r.usage_count),
          backgroundColor: "#CDE5E1",
          borderColor: "#267B75",
          borderWidth: 1.5,
          borderRadius: 8,
        },
      ],
    },
    options: { responsive: true, maintainAspectRatio: false },
  });
}

function renderSentimentChart(sentiments) {
  destroyChart("sentiment");
  const ctx = document.getElementById("sentimentChart");
  if (!ctx) return;

  const labels = sentiments.length ? sentiments.map((s) => s.sentiment) : ["No messages"];
  const values = sentiments.length ? sentiments.map((s) => s.count) : [1];
  const mapColor = { Positive: "#CDE5E1", Negative: "#F8D5E8", Neutral: "#DED2EA" };

  chartInstances.sentiment = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels,
      datasets: [
        {
          data: values,
          backgroundColor: sentiments.length ? labels.map((l) => mapColor[l] || "#F9E5A5") : ["#E9ECEF"],
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { title: { display: true, text: "User Sentiment" } },
    },
  });
}

function renderUnknownTrendChart(unknownDaily) {
  destroyChart("unknown");
  const ctx = document.getElementById("unknownTrendChart");
  if (!ctx) return;

  chartInstances.unknown = new Chart(ctx, {
    type: "bar",
    data: {
      labels: unknownDaily.length ? unknownDaily.map((u) => u.day) : ["No unknown queries"],
      datasets: [
        {
          label: "Unknown Queries",
          data: unknownDaily.length ? unknownDaily.map((u) => u.count) : [0],
          backgroundColor: "#F8D5E8",
          borderRadius: 8,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { title: { display: true, text: "Daily Unknown Queries" } },
    },
  });
}

function renderFaqTable(faqs) {
  const el = document.getElementById("faqTableContainer");
  if (!el) return;
  if (!faqs.length) {
    el.innerHTML = '<div class="py-4 text-center">No user questions recorded yet.</div>';
    return;
  }
  el.innerHTML = faqs
    .map(
      (f) => `
      <div class="d-flex justify-content-between align-items-center p-2 mb-2 rounded-3" style="background: var(--bg-subtle);">
        <span class="fw-medium text-dark text-truncate me-2">${window.RuleWise.escapeHtml(f.sample_question)}</span>
        <span class="intent-pill flex-shrink-0">${f.count}x</span>
      </div>`
    )
    .join("");
}

function renderLeastUsedRules(rules) {
  const el = document.getElementById("leastUsedRulesContainer");
  if (!el) return;
  if (!rules.length) {
    el.innerHTML = '<div class="py-4 text-center">No active rules found.</div>';
    return;
  }
  el.innerHTML = rules
    .map(
      (r) => `
      <div class="d-flex justify-content-between align-items-center p-2 mb-2 rounded-3" style="background: var(--bg-subtle);">
        <div>
          <code class="fw-bold">${window.RuleWise.escapeHtml(r.rule_id)}</code>
          <span class="ms-2 text-dark">${window.RuleWise.escapeHtml(r.name)}</span>
        </div>
        <span class="badge bg-light text-dark border">${r.usage_count} hits</span>
      </div>`
    )
    .join("");
}
