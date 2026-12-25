/* Conversation History search, date filter, preview, delete & export */

document.addEventListener("DOMContentLoaded", () => {
  const params = new URLSearchParams(window.location.search);
  const initialSearch = params.get("search") || "";
  const searchInput = document.getElementById("historySearch");
  if (searchInput && initialSearch) searchInput.value = initialSearch;

  loadHistoryList();

  document.getElementById("historyFilterBtn")?.addEventListener("click", loadHistoryList);
  document.getElementById("historyResetBtn")?.addEventListener("click", () => {
    document.getElementById("historySearch").value = "";
    document.getElementById("historyDate").value = "";
    loadHistoryList();
  });
  searchInput?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadHistoryList();
  });
});

async function loadHistoryList() {
  const search = document.getElementById("historySearch")?.value.trim() || "";
  const dateVal = document.getElementById("historyDate")?.value || "";
  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (dateVal) qs.set("date", dateVal);

  const listEl = document.getElementById("historyList");
  const countLabel = document.getElementById("historyCountLabel");

  try {
    const data = await window.RuleWise.apiFetch(`/api/history/conversations?${qs.toString()}`);
    const rows = data.conversations || [];
    if (countLabel) countLabel.textContent = `${rows.length} session(s)`;

    if (!rows.length) {
      listEl.innerHTML = `
        <div class="text-center py-5 text-secondary small">
          <div class="fw-semibold mb-1">No matching conversations found</div>
          <div>Try clearing filters or start a new chat.</div>
        </div>`;
      return;
    }

    listEl.innerHTML = rows
      .map(
        (c) => `
        <button type="button" class="conv-row-card text-start w-100 border-0 hist-item" data-id="${c.id}">
          <div style="min-width:0;">
            <div class="fw-bold text-truncate">${window.RuleWise.escapeHtml(c.title)}</div>
            <div class="small text-secondary text-truncate">${window.RuleWise.escapeHtml(c.last_message || "Empty conversation")}</div>
            <div class="mt-1 d-flex gap-2 align-items-center">
              <span class="intent-pill">${window.RuleWise.escapeHtml(c.last_intent_name || "General")}</span>
              <span class="text-secondary" style="font-size:0.72rem;">${c.message_count} msgs · ${window.RuleWise.formatTimestamp(c.updated_at)}</span>
            </div>
          </div>
        </button>`
      )
      .join("");

    listEl.querySelectorAll(".hist-item").forEach((btn) => {
      btn.addEventListener("click", () => loadConversationDetail(btn.dataset.id));
    });
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}

async function loadConversationDetail(convId) {
  const detailEl = document.getElementById("historyDetailCard");
  try {
    const data = await window.RuleWise.apiFetch(`/api/history/conversations/${convId}`);
    const conv = data.conversation;
    const msgs = data.messages || [];

    const msgsHtml = msgs.length
      ? msgs
          .map((m) => {
            const isUser = m.sender === "user";
            return `
            <div class="p-3 rounded-4 ${isUser ? "" : "bg-mint"}" style="${isUser ? "background:var(--bg-subtle);" : ""}">
              <div class="d-flex justify-content-between align-items-center mb-1 small">
                <strong>${isUser ? "User" : "RuleWise AI"}</strong>
                <div class="d-flex gap-2 align-items-center">
                  ${m.intent_name && !isUser ? `<span class="intent-pill">${window.RuleWise.escapeHtml(m.intent_name)}</span>` : ""}
                  <span class="sentiment-pill sentiment-${m.sentiment}">${m.sentiment}</span>
                  <span class="text-secondary">${window.RuleWise.formatTimestamp(m.created_at)}</span>
                </div>
              </div>
              <div class="small">${window.RuleWise.escapeHtml(m.content)}</div>
            </div>`;
          })
          .join("")
      : '<div class="text-secondary small text-center py-4">No messages recorded in this session yet.</div>';

    detailEl.innerHTML = `
      <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 pb-3 mb-3 border-bottom">
        <div>
          <h3 class="h6 fw-bold mb-1">${window.RuleWise.escapeHtml(conv.title)}</h3>
          <div class="small text-secondary">Created ${window.RuleWise.formatTimestamp(conv.created_at)}</div>
        </div>
        <div class="d-flex flex-wrap gap-2">
          <a href="/chat?conversation_id=${conv.id}" class="btn-teal">Open in Chat</a>
          <a href="/api/history/conversations/${conv.id}/export?format=txt" class="btn-soft">Export TXT</a>
          <a href="/api/history/conversations/${conv.id}/export?format=json" class="btn-soft">Export JSON</a>
          <button type="button" class="btn-soft text-danger" id="deleteHistConvBtn">Delete</button>
        </div>
      </div>
      <div class="d-flex flex-column gap-2" style="max-height: 460px; overflow-y: auto;">
        ${msgsHtml}
      </div>
    `;

    document.getElementById("deleteHistConvBtn")?.addEventListener("click", async () => {
      if (!confirm("Delete this conversation permanently?")) return;
      await window.RuleWise.apiFetch(`/api/history/conversations/${conv.id}`, { method: "DELETE" });
      window.RuleWise.showToast("Conversation deleted.");
      detailEl.innerHTML = '<div class="text-center py-5 text-secondary small">Conversation deleted. Select another session from the left.</div>';
      loadHistoryList();
    });
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}
