/* Rule Testing Playground split-screen script */

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("runPlaygroundBtn")?.addEventListener("click", runPlaygroundTest);
  document.getElementById("clearPlaygroundBtn")?.addEventListener("click", () => {
    document.getElementById("playgroundInput").value = "";
    document.getElementById("playgroundResults").innerHTML =
      '<div class="p-4 rounded-4 text-center text-secondary small" style="background: var(--bg-subtle);">Enter test input on the left and click Evaluate Rules.</div>';
    document.getElementById("pgResultCount").textContent = "Ready";
  });

  document.querySelectorAll(".pg-preset").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.getElementById("playgroundInput").value = chip.dataset.text || "";
      runPlaygroundTest();
    });
  });
});

async function runPlaygroundTest() {
  const raw = document.getElementById("playgroundInput")?.value || "";
  const lines = raw
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.length > 0);
  const inputs = lines.length ? lines : [""];

  try {
    const data = await window.RuleWise.apiFetch("/api/admin/playground/test", {
      method: "POST",
      body: JSON.stringify({ inputs }),
    });
    renderPlaygroundResults(data.results || []);
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}

function renderPlaygroundResults(results) {
  const container = document.getElementById("playgroundResults");
  const countEl = document.getElementById("pgResultCount");
  if (countEl) countEl.textContent = `${results.length} query result(s)`;

  const esc = window.RuleWise.escapeHtml;
  container.innerHTML = results
    .map((r, idx) => {
      const exp = r.explanation;
      const kws = exp.extracted_keywords?.length ? exp.extracted_keywords.map(esc).join(", ") : "None";
      const candidates = (exp.candidate_rules || []).length
        ? exp.candidate_rules
            .map((c) => `<span class="badge bg-light text-dark border me-1">${esc(c.rule_id)} (P${c.priority})</span>`)
            .join("")
        : '<span class="text-secondary">None</span>';

      return `
      <div class="p-3 rounded-4 border" style="background: var(--bg-subtle);">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
          <span class="fw-bold small">#${idx + 1} Input: "${esc(r.input)}"</span>
          <div class="d-flex gap-2">
            <span class="intent-pill">${esc(r.intent_name)}</span>
            <span class="sentiment-pill sentiment-${esc(r.sentiment.label)}">${esc(r.sentiment.label)}</span>
          </div>
        </div>
        <div class="p-3 rounded-4 bg-mint mb-2 small">
          <strong>Chatbot Response:</strong> ${esc(r.response)}
        </div>
        <div class="small text-secondary d-grid gap-1">
          <div><strong>Extracted Keywords:</strong> ${kws}</div>
          <div><strong>Selected Rule:</strong> <code>${esc(r.rule_id)}</code> · Method: <strong>${esc(exp.matching_method)}</strong> · Priority: ${exp.rule_priority} · Confidence: ${exp.confidence_percent}%</div>
          <div><strong>Matching Condition:</strong> ${esc(exp.matching_condition)}</div>
          <div><strong>All Matching Candidates:</strong> ${candidates}</div>
        </div>
      </div>`;
    })
    .join("");
}
