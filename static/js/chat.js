/* Interactive Chat Assistant & Explainable Rule Transparency UI */

let activeConversationId = null;

document.addEventListener("DOMContentLoaded", () => {
  initChatPage();
});

async function initChatPage() {
  const params = new URLSearchParams(window.location.search);
  const convParam = params.get("conversation_id");
  const url = convParam ? `/api/chat/session?conversation_id=${encodeURIComponent(convParam)}` : "/api/chat/session";

  try {
    const data = await window.RuleWise.apiFetch(url);
    activeConversationId = data.conversation.id;

    // Respect user's Rule Transparency & Suggestion preferences
    if (data.settings && data.settings.show_transparency === false) {
      toggleAnalysisPanel(false);
    }

    renderSessionMessages(data.messages, data.welcome_message);
    renderSuggestions(data.suggestions, data.settings?.show_suggestions !== false);
    updateContextBadge(data.conversation.context);
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }

  // Event listeners
  document.getElementById("chatForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("chatInput");
    const text = input?.value || "";
    if (input) input.value = "";
    await sendUserMessage(text);
  });

  document.getElementById("newChatBtn")?.addEventListener("click", startNewChat);
  document.getElementById("clearMemoryBtn")?.addEventListener("click", resetChatMemory);
  document.getElementById("toggleAnalysisBtn")?.addEventListener("click", () => toggleAnalysisPanel());

  document.getElementById("exportChatTxtBtn")?.addEventListener("click", () => {
    if (activeConversationId) {
      window.location.href = `/api/history/conversations/${activeConversationId}/export?format=txt`;
    }
  });
  document.getElementById("exportChatJsonBtn")?.addEventListener("click", () => {
    if (activeConversationId) {
      window.location.href = `/api/history/conversations/${activeConversationId}/export?format=json`;
    }
  });
}

function toggleAnalysisPanel(forceState) {
  const layout = document.getElementById("chatLayout");
  const panel = document.getElementById("analysisPanel");
  const btn = document.getElementById("toggleAnalysisBtn");
  if (!layout || !panel || !btn) return;

  const shouldShow = forceState !== undefined ? forceState : panel.classList.contains("d-none");
  if (shouldShow) {
    panel.classList.remove("d-none");
    layout.classList.remove("panel-collapsed");
    btn.textContent = "Hide Analysis Panel";
  } else {
    panel.classList.add("d-none");
    layout.classList.add("panel-collapsed");
    btn.textContent = "Show Analysis Panel";
  }
}

function renderSessionMessages(messages, welcomeMessage) {
  const container = document.getElementById("chatMessages");
  if (!container) return;
  container.innerHTML = "";

  // Welcome bubble
  appendBotBubble({
    id: null,
    content: welcomeMessage,
    intent_name: "Greetings",
    rule_id: "SYSTEM_WELCOME",
    confidence: 1.0,
    sentiment: { label: "Positive" },
    explanation: null,
    created_at: new Date().toISOString(),
  }, true);

  let latestExplanation = null;
  for (const m of messages) {
    if (m.sender === "user") {
      appendUserBubble(m);
    } else {
      appendBotBubble(m);
      if (m.explanation) latestExplanation = m.explanation;
    }
  }

  if (latestExplanation) {
    renderAnalysisPanel(latestExplanation);
  }
  scrollToBottom();
}

function renderSuggestions(suggestions, show = true) {
  const bar = document.getElementById("chatSuggestions");
  if (!bar) return;
  if (!show || !suggestions || !suggestions.length) {
    bar.classList.add("d-none");
    return;
  }
  bar.classList.remove("d-none");
  bar.innerHTML = suggestions
    .map((q) => `<button type="button" class="suggestion-chip">${window.RuleWise.escapeHtml(q)}</button>`)
    .join("");

  bar.querySelectorAll(".suggestion-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      sendUserMessage(chip.textContent || "");
    });
  });
}

function appendUserBubble(msg) {
  const container = document.getElementById("chatMessages");
  const row = document.createElement("div");
  row.className = "msg-row user";
  const timeStr = msg.created_at ? window.RuleWise.formatTimestamp(msg.created_at) : "Just now";
  const sentLabel = typeof msg.sentiment === "string" ? msg.sentiment : msg.sentiment?.label || "Neutral";

  row.innerHTML = `
    <div class="msg-bubble">${window.RuleWise.escapeHtml(msg.content)}</div>
    <div class="msg-meta">
      <span class="sentiment-pill sentiment-${sentLabel}">${sentLabel}</span>
      <span>${timeStr}</span>
    </div>
  `;
  container.appendChild(row);
}

function appendBotBubble(msg, isWelcome = false) {
  const container = document.getElementById("chatMessages");
  const row = document.createElement("div");
  row.className = "msg-row bot";
  const timeStr = isWelcome ? "Now" : (msg.created_at ? window.RuleWise.formatTimestamp(msg.created_at) : "Just now");
  const intentLabel = msg.intent_name || "General";

  let controlsHtml = "";
  if (!isWelcome) {
    const upActive = msg.feedback === 1 ? "active-rating" : "";
    const downActive = msg.feedback === -1 ? "active-rating" : "";
    controlsHtml = `
      <span class="intent-pill">${window.RuleWise.escapeHtml(intentLabel)}</span>
      <button type="button" class="msg-action-btn why-btn">Why this response?</button>
      <button type="button" class="msg-action-btn copy-btn">Copy</button>
      ${msg.id ? `
        <button type="button" class="msg-action-btn rate-up ${upActive}" title="Helpful">&#128077;</button>
        <button type="button" class="msg-action-btn rate-down ${downActive}" title="Needs Improvement">&#128078;</button>
      ` : ""}
    `;
  }

  row.innerHTML = `
    <div class="msg-bubble">${window.RuleWise.escapeHtml(msg.content)}</div>
    <div class="msg-meta">
      ${controlsHtml}
      <span>${timeStr}</span>
    </div>
    <div class="inline-explain-box d-none"></div>
  `;

  if (!isWelcome) {
    const whyBtn = row.querySelector(".why-btn");
    const explainBox = row.querySelector(".inline-explain-box");
    whyBtn?.addEventListener("click", () => {
      if (!msg.explanation) return;
      renderAnalysisPanel(msg.explanation);
      if (explainBox.classList.contains("d-none")) {
        explainBox.innerHTML = buildInlineExplanationHtml(msg.explanation);
        explainBox.classList.remove("d-none");
        whyBtn.textContent = "Hide explanation";
      } else {
        explainBox.classList.add("d-none");
        whyBtn.textContent = "Why this response?";
      }
    });

    row.querySelector(".copy-btn")?.addEventListener("click", async (e) => {
      try {
        await navigator.clipboard.writeText(msg.content);
        e.currentTarget.textContent = "Copied!";
        setTimeout(() => (e.currentTarget.textContent = "Copy"), 1500);
      } catch {
        window.RuleWise.showToast("Copy failed in browser.", true);
      }
    });

    const upBtn = row.querySelector(".rate-up");
    const downBtn = row.querySelector(".rate-down");
    upBtn?.addEventListener("click", () => submitFeedback(msg.id, 1, upBtn, downBtn));
    downBtn?.addEventListener("click", () => submitFeedback(msg.id, -1, upBtn, downBtn));
  }

  container.appendChild(row);
}

function buildInlineExplanationHtml(exp) {
  const esc = window.RuleWise.escapeHtml;
  const kwText = exp.extracted_keywords?.length ? exp.extracted_keywords.map(esc).join(", ") : "None";
  return `
    <div class="fw-bold mb-1" style="color: var(--accent-teal);">Execution Trace</div>
    <div><strong>User Input:</strong> ${esc(exp.user_input)}</div>
    <div><strong>Extracted Keywords:</strong> ${kwText}</div>
    <div><strong>Detected Intent:</strong> ${esc(exp.detected_intent)}</div>
    <div><strong>Matching Rule ID:</strong> <code>${esc(exp.matching_rule_id)}</code> (Priority: ${exp.rule_priority})</div>
    <div><strong>Matching Condition:</strong> ${esc(exp.matching_condition)}</div>
    <div><strong>Matching Method:</strong> ${esc(exp.matching_method)}</div>
    <div><strong>Rule Confidence:</strong> ${exp.confidence_percent}%</div>
  `;
}

function renderAnalysisPanel(exp) {
  const container = document.getElementById("analysisContent");
  const badge = document.getElementById("traceStatusBadge");
  if (!container) return;

  const esc = window.RuleWise.escapeHtml;
  if (badge) {
    badge.textContent = `${exp.confidence_percent}% match`;
  }

  const corrections = Object.entries(exp.corrections_applied || {});
  const corrHtml = corrections.length
    ? corrections.map(([k, v]) => `<span class="badge bg-warning text-dark me-1">${esc(k)} &rarr; ${esc(v)}</span>`).join("")
    : '<span class="text-secondary">None</span>';

  const multiHtml = (exp.multi_intents || []).length
    ? exp.multi_intents.map((m) => `<span class="intent-pill me-1 mb-1">${esc(m.intent_name)} (${Math.round(m.confidence * 100)}%)</span>`).join("")
    : `<span class="intent-pill">${esc(exp.detected_intent)}</span>`;

  const candidatesHtml = (exp.candidate_rules || []).length
    ? exp.candidate_rules
        .map(
          (c, i) => `
          <div class="p-2 rounded-3 mb-1 ${i === 0 ? "bg-mint" : ""}" style="${i === 0 ? "" : "background: var(--bg-subtle);"}">
            <div class="d-flex justify-content-between fw-semibold">
              <span><code>${esc(c.rule_id)}</code></span>
              <span>P${c.priority} · ${Math.round(c.confidence * 100)}%</span>
            </div>
            <div class="text-secondary" style="font-size:0.74rem;">${esc(c.condition)}</div>
          </div>`
        )
        .join("")
    : '<div class="text-secondary">No candidate rules matched (Smart Fallback triggered).</div>';

  container.innerHTML = `
    <div class="d-flex flex-column gap-3 small">
      <div class="p-3 rounded-4" style="background: var(--bg-subtle);">
        <div class="text-secondary mb-1">Normalized Input</div>
        <div class="fw-semibold">${esc(exp.normalized_input || "(empty)")}</div>
        <div class="mt-2 text-secondary">Spelling Corrections: ${corrHtml}</div>
      </div>

      <div class="p-3 rounded-4" style="background: var(--bg-subtle);">
        <div class="text-secondary mb-1">Extracted Keywords</div>
        <div>${exp.extracted_keywords?.length ? exp.extracted_keywords.map((k) => `<span class="badge bg-light text-dark border me-1">${esc(k)}</span>`).join("") : "None"}</div>
      </div>

      <div class="p-3 rounded-4" style="background: var(--bg-subtle);">
        <div class="text-secondary mb-1">Detected Intent(s)</div>
        <div>${multiHtml}</div>
      </div>

      <div class="p-3 rounded-4 bg-mint">
        <div class="text-secondary mb-1">Winning Rule &amp; Method</div>
        <div class="fw-bold"><code>${esc(exp.matching_rule_id)}</code> · ${esc(exp.matching_rule_name)}</div>
        <div class="mt-1"><strong>Condition:</strong> ${esc(exp.matching_condition)}</div>
        <div><strong>Method:</strong> ${esc(exp.matching_method)} | <strong>Priority:</strong> ${exp.rule_priority}</div>
        <div class="mt-2">
          <div class="d-flex justify-content-between mb-1"><span>Rule Confidence</span><strong>${exp.confidence_percent}%</strong></div>
          <div class="progress bg-white" style="height:6px; border-radius:999px;">
            <div class="progress-bar" style="width:${exp.confidence_percent}%; background:var(--accent-teal);"></div>
          </div>
        </div>
      </div>

      <div>
        <div class="fw-semibold mb-2">Candidate Rules Evaluated</div>
        ${candidatesHtml}
      </div>

      <div class="p-3 rounded-4" style="background: var(--bg-subtle);">
        <div class="text-secondary mb-1">Sentiment &amp; Context Memory</div>
        <div>Sentiment: <span class="sentiment-pill sentiment-${esc(exp.sentiment?.label || "Neutral")}">${esc(exp.sentiment?.label || "Neutral")}</span></div>
        <div class="mt-1">Name: <strong>${esc(exp.context_used?.user_name || "Unknown")}</strong> · Prev Intent: <strong>${esc(exp.context_used?.previous_intent || "None")}</strong></div>
      </div>
    </div>
  `;
}

async function sendUserMessage(text) {
  const trimmed = text.trim();
  if (trimmed) {
    appendUserBubble({ content: trimmed, sentiment: "Neutral" });
  }

  // Show typing animation
  const container = document.getElementById("chatMessages");
  const typingRow = document.createElement("div");
  typingRow.className = "msg-row bot";
  typingRow.innerHTML = `<div class="msg-bubble"><div class="typing-dots"><span></span><span></span><span></span></div></div>`;
  container.appendChild(typingRow);
  scrollToBottom();

  try {
    const data = await window.RuleWise.apiFetch("/api/chat/message", {
      method: "POST",
      body: JSON.stringify({ message: text, conversation_id: activeConversationId }),
    });
    activeConversationId = data.conversation_id;

    // Brief natural typing delay (250ms) before rendering deterministic response
    await new Promise((r) => setTimeout(r, 250));
    typingRow.remove();

    // Update user bubble sentiment badge if message was non-empty
    if (trimmed) {
      const userRows = container.querySelectorAll(".msg-row.user");
      const lastUserRow = userRows[userRows.length - 1];
      const badge = lastUserRow?.querySelector(".sentiment-pill");
      if (badge) {
        const label = data.user_message.sentiment || "Neutral";
        badge.className = `sentiment-pill sentiment-${label}`;
        badge.textContent = label;
      }
    }

    appendBotBubble(data.bot_message);
    if (data.bot_message.explanation) {
      renderAnalysisPanel(data.bot_message.explanation);
    }
    updateContextBadge(data.context);
    scrollToBottom();
  } catch (err) {
    typingRow.remove();
    window.RuleWise.showToast(err.message, true);
  }
}

async function submitFeedback(messageId, rating, upBtn, downBtn) {
  try {
    await window.RuleWise.apiFetch("/api/chat/feedback", {
      method: "POST",
      body: JSON.stringify({ message_id: messageId, rating }),
    });
    upBtn?.classList.toggle("active-rating", rating === 1);
    downBtn?.classList.toggle("active-rating", rating === -1);
    window.RuleWise.showToast("Feedback saved to Analytics!");
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}

async function startNewChat() {
  try {
    const data = await window.RuleWise.apiFetch("/api/chat/new", { method: "POST" });
    activeConversationId = data.conversation.id;
    renderSessionMessages([], data.welcome_message);
    updateContextBadge(data.conversation.context);
    window.RuleWise.showToast("Started a new conversation.");
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}

async function resetChatMemory() {
  try {
    const data = await window.RuleWise.apiFetch("/api/chat/reset-memory", {
      method: "POST",
      body: JSON.stringify({ conversation_id: activeConversationId }),
    });
    updateContextBadge(data.context);
    window.RuleWise.showToast("Conversation memory cleared.");
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}

function updateContextBadge(context) {
  const badge = document.getElementById("contextMemoryBadge");
  if (!badge) return;
  const parts = [];
  if (context?.user_name) parts.push(`User: ${context.user_name}`);
  if (context?.previous_intent) parts.push(`Topic: ${context.previous_intent}`);
  badge.textContent = parts.length ? parts.join(" · ") : "Context: Guest";
}

function scrollToBottom() {
  const container = document.getElementById("chatMessages");
  if (container) container.scrollTop = container.scrollHeight;
}
