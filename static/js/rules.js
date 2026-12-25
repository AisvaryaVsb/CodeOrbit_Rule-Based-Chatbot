/* Rule Management, Conflict Detection & Unknown Query Intelligence */

let allRules = [];
let allIntents = [];
let isAdminAuthenticated = false;
let ruleModalObj = null;
let loginModalObj = null;

document.addEventListener("DOMContentLoaded", async () => {
  const ruleModalEl = document.getElementById("ruleEditorModal");
  const loginModalEl = document.getElementById("adminLoginModal");
  if (ruleModalEl) ruleModalObj = new bootstrap.Modal(ruleModalEl);
  if (loginModalEl) loginModalObj = new bootstrap.Modal(loginModalEl);

  await refreshAdminStatus();
  await loadIntentsAndRules();
  await loadUnknownQueries();

  document.getElementById("ruleSearchInput")?.addEventListener("input", renderRulesTable);
  document.getElementById("ruleIntentFilter")?.addEventListener("change", renderRulesTable);
  document.getElementById("openAddRuleBtn")?.addEventListener("click", () => openRuleModal());
  document.getElementById("saveRuleBtn")?.addEventListener("click", saveRule);
  document.getElementById("runRulePreviewBtn")?.addEventListener("click", previewDraftRule);

  document.getElementById("adminLoginModalForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("modalLoginError");
    errEl?.classList.add("d-none");
    try {
      await window.RuleWise.apiFetch("/api/admin/login", {
        method: "POST",
        body: JSON.stringify({
          username: document.getElementById("modalAdminUser").value,
          password: document.getElementById("modalAdminPass").value,
        }),
      });
      loginModalObj?.hide();
      window.RuleWise.showToast("Signed in as administrator.");
      await refreshAdminStatus();
      renderRulesTable();
      await loadUnknownQueries();
    } catch (err) {
      if (errEl) {
        errEl.textContent = err.message;
        errEl.classList.remove("d-none");
      }
    }
  });
});

async function refreshAdminStatus() {
  const status = await window.RuleWise.apiFetch("/api/admin/status");
  isAdminAuthenticated = Boolean(status.authenticated);

  const addBtn = document.getElementById("openAddRuleBtn");
  const titleEl = document.getElementById("adminBannerTitle");
  const subEl = document.getElementById("adminBannerSub");
  const actionsEl = document.getElementById("adminBannerActions");

  if (addBtn) addBtn.disabled = !isAdminAuthenticated;

  if (isAdminAuthenticated) {
    titleEl.textContent = `Administrator Mode Active (${status.username})`;
    subEl.textContent = "You can create, edit, enable/disable, preview, and delete rules.";
    actionsEl.innerHTML = `<button class="btn-soft" id="bannerLogoutBtn">Sign Out</button>`;
    document.getElementById("bannerLogoutBtn")?.addEventListener("click", async () => {
      await window.RuleWise.apiFetch("/api/admin/logout", { method: "POST" });
      await refreshAdminStatus();
      renderRulesTable();
      await loadUnknownQueries();
      window.RuleWise.showToast("Signed out of admin mode.");
    });
  } else {
    titleEl.textContent = "Administrator Access Required for Edits";
    subEl.textContent = "Viewing rules in read-only mode. Sign in to add, edit, toggle, or delete rules.";
    actionsEl.innerHTML = `<button class="btn-teal" data-bs-toggle="modal" data-bs-target="#adminLoginModal">Admin Sign In</button>`;
  }
}

async function loadIntentsAndRules() {
  const [intentData, ruleData] = await Promise.all([
    window.RuleWise.apiFetch("/api/admin/intents"),
    window.RuleWise.apiFetch("/api/admin/rules"),
  ]);

  allIntents = intentData.intents || [];
  allRules = ruleData.rules || [];
  const conflicts = ruleData.conflicts || [];

  const filterSelect = document.getElementById("ruleIntentFilter");
  const modalSelect = document.getElementById("fieldIntentId");
  if (filterSelect && filterSelect.options.length <= 1) {
    for (const it of allIntents) {
      if (it.intent_id === "unknown") continue;
      filterSelect.add(new Option(it.intent_name, it.intent_id));
    }
  }
  if (modalSelect && modalSelect.options.length === 0) {
    for (const it of allIntents) {
      if (it.intent_id === "unknown") continue;
      modalSelect.add(new Option(it.intent_name, it.intent_id));
    }
  }

  document.getElementById("rulesTotalCount").textContent = allRules.length;
  document.getElementById("rulesEnabledCount").textContent = allRules.filter((r) => r.enabled).length;
  document.getElementById("rulesConflictCount").textContent = conflicts.length;

  renderRulesTable();
  renderConflicts(conflicts);
}

function renderRulesTable() {
  const tbody = document.getElementById("rulesTableBody");
  const search = (document.getElementById("ruleSearchInput")?.value || "").toLowerCase().trim();
  const intentFilter = document.getElementById("ruleIntentFilter")?.value || "";

  const filtered = allRules.filter((r) => {
    if (intentFilter && r.intent_id !== intentFilter) return false;
    if (!search) return true;
    const blob = `${r.rule_id} ${r.name} ${r.intent_id} ${r.keywords.join(" ")} ${r.phrases.join(" ")}`.toLowerCase();
    return blob.includes(search);
  });

  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="text-center text-secondary py-4">No matching rules found.</td></tr>`;
    return;
  }

  const esc = window.RuleWise.escapeHtml;
  tbody.innerHTML = filtered
    .map((r) => {
      const kwPreview = [...r.keywords.slice(0, 3), ...r.phrases.slice(0, 1)].map(esc).join(", ") || "Regex only";
      const disabledAttr = isAdminAuthenticated ? "" : "disabled";
      return `
      <tr>
        <td><code>${esc(r.rule_id)}</code></td>
        <td><span class="intent-pill">${esc(r.intent_id)}</span></td>
        <td class="fw-semibold">${esc(r.name)}</td>
        <td class="text-secondary">${kwPreview}</td>
        <td><span class="badge bg-light text-dark border">${r.priority}</span></td>
        <td>${r.usage_count}</td>
        <td>
          <div class="form-check form-switch m-0">
            <input class="form-check-input toggle-rule-cb" type="checkbox" data-id="${esc(r.rule_id)}" ${r.enabled ? "checked" : ""} ${disabledAttr} />
          </div>
        </td>
        <td class="text-end text-nowrap">
          <button class="btn-soft py-1 px-2 edit-rule-btn" data-id="${esc(r.rule_id)}" ${disabledAttr}>Edit</button>
          <button class="btn-soft py-1 px-2 text-danger delete-rule-btn" data-id="${esc(r.rule_id)}" ${disabledAttr}>Delete</button>
        </td>
      </tr>`;
    })
    .join("");

  tbody.querySelectorAll(".toggle-rule-cb").forEach((cb) => {
    cb.addEventListener("change", async () => {
      try {
        await window.RuleWise.apiFetch(`/api/admin/rules/${encodeURIComponent(cb.dataset.id)}/toggle`, {
          method: "PATCH",
          body: JSON.stringify({ enabled: cb.checked }),
        });
        window.RuleWise.showToast(`Rule ${cb.checked ? "enabled" : "disabled"}.`);
        await loadIntentsAndRules();
      } catch (err) {
        cb.checked = !cb.checked;
        window.RuleWise.showToast(err.message, true);
      }
    });
  });

  tbody.querySelectorAll(".edit-rule-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rule = allRules.find((item) => item.rule_id === btn.dataset.id);
      if (rule) openRuleModal(rule);
    });
  });

  tbody.querySelectorAll(".delete-rule-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm(`Delete rule ${btn.dataset.id}?`)) return;
      try {
        await window.RuleWise.apiFetch(`/api/admin/rules/${encodeURIComponent(btn.dataset.id)}`, {
          method: "DELETE",
        });
        window.RuleWise.showToast("Rule deleted.");
        await loadIntentsAndRules();
      } catch (err) {
        window.RuleWise.showToast(err.message, true);
      }
    });
  });
}

function renderConflicts(conflicts) {
  const container = document.getElementById("conflictsList");
  if (!conflicts.length) {
    container.innerHTML = `<div class="p-3 rounded-4 bg-mint text-dark">No keyword, phrase, or regex conflicts detected across enabled rules.</div>`;
    return;
  }

  const esc = window.RuleWise.escapeHtml;
  container.innerHTML = conflicts
    .map((c) => {
      const overlaps = [
        ...c.shared_keywords.map((k) => `kw:${k}`),
        ...c.shared_phrases.map((p) => `phrase:${p}`),
        ...c.shared_patterns.map((pt) => `regex:${pt}`),
      ]
        .map(esc)
        .join(", ");
      return `
      <div class="p-3 rounded-4 ${c.severity === "high" ? "bg-pink" : "bg-yellow"}">
        <div class="fw-bold text-dark"><code>${esc(c.rule_a)}</code> (P${c.rule_a_priority}) &harr; <code>${esc(c.rule_b)}</code> (P${c.rule_b_priority})</div>
        <div class="text-dark mt-1">Overlap: ${overlaps}</div>
        <div class="text-dark opacity-75 mt-1">${esc(c.resolution)}</div>
      </div>`;
    })
    .join("");
}

async function loadUnknownQueries() {
  const data = await window.RuleWise.apiFetch("/api/admin/unknown-queries");
  const queries = data.unknown_queries || [];
  document.getElementById("rulesUnknownCount").textContent = queries.length;

  const container = document.getElementById("unknownQueriesList");
  if (!queries.length) {
    container.innerHTML = `<div class="p-3 rounded-4" style="background: var(--bg-subtle);">No unanswered queries waiting for rules.</div>`;
    return;
  }

  const esc = window.RuleWise.escapeHtml;
  container.innerHTML = queries
    .map(
      (q) => `
      <div class="p-3 rounded-4 d-flex justify-content-between align-items-center gap-2" style="background: var(--bg-subtle);">
        <div>
          <div class="fw-semibold text-dark">"${esc(q.query_text)}"</div>
          <div class="text-secondary">Asked ${q.hit_count} time(s)</div>
        </div>
        <div class="d-flex gap-2 flex-shrink-0">
          <button class="btn-teal py-1 px-3 create-from-unknown-btn" data-qid="${q.id}" data-query="${esc(q.query_text)}" ${isAdminAuthenticated ? "" : "disabled"}>
            Create Rule
          </button>
        </div>
      </div>`
    )
    .join("");

  container.querySelectorAll(".create-from-unknown-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const text = btn.dataset.query || "";
      openRuleModal(null, {
        unknownId: btn.dataset.qid,
        sampleQuery: text,
      });
    });
  });
}

function openRuleModal(rule = null, prefill = null) {
  document.getElementById("ruleFormErrors")?.classList.add("d-none");
  document.getElementById("previewResultBox").textContent = "";
  document.getElementById("previewSampleInput").value = prefill?.sampleQuery || "";
  document.getElementById("linkedUnknownId").value = prefill?.unknownId || "";

  const idInput = document.getElementById("fieldRuleId");
  if (rule) {
    document.getElementById("ruleModalTitle").textContent = `Edit Rule: ${rule.rule_id}`;
    document.getElementById("ruleEditMode").value = "edit";
    idInput.value = rule.rule_id;
    idInput.readOnly = true;
    document.getElementById("fieldIntentId").value = rule.intent_id;
    document.getElementById("fieldPriority").value = rule.priority;
    document.getElementById("fieldRuleName").value = rule.name;
    document.getElementById("fieldEnabled").checked = rule.enabled;
    document.getElementById("fieldKeywords").value = rule.keywords.join(", ");
    document.getElementById("fieldPhrases").value = rule.phrases.join(", ");
    document.getElementById("fieldPatterns").value = rule.patterns.join("\n");
    document.getElementById("fieldResponses").value = rule.responses.join("\n");
  } else {
    document.getElementById("ruleModalTitle").textContent = "Add New Rule";
    document.getElementById("ruleEditMode").value = "create";
    idInput.readOnly = false;
    idInput.value = `RULE_CUSTOM_${Date.now().toString().slice(-4)}`;
    document.getElementById("fieldPriority").value = 82;
    document.getElementById("fieldRuleName").value = prefill ? `Answer: ${prefill.sampleQuery.slice(0, 32)}` : "";
    document.getElementById("fieldEnabled").checked = true;
    document.getElementById("fieldKeywords").value = prefill
      ? prefill.sampleQuery.toLowerCase().replace(/[^\w\s]/g, "").split(/\s+/).filter((w) => w.length > 3).join(", ")
      : "";
    document.getElementById("fieldPhrases").value = prefill ? prefill.sampleQuery.toLowerCase() : "";
    document.getElementById("fieldPatterns").value = "";
    document.getElementById("fieldResponses").value = "";
  }
  ruleModalObj?.show();
}

function collectRulePayload() {
  return {
    rule_id: document.getElementById("fieldRuleId").value.trim(),
    intent_id: document.getElementById("fieldIntentId").value,
    name: document.getElementById("fieldRuleName").value.trim(),
    priority: Number(document.getElementById("fieldPriority").value),
    enabled: document.getElementById("fieldEnabled").checked,
    keywords: document.getElementById("fieldKeywords").value,
    phrases: document.getElementById("fieldPhrases").value,
    patterns: document.getElementById("fieldPatterns").value,
    responses: document.getElementById("fieldResponses").value,
    unknown_query_id: document.getElementById("linkedUnknownId").value || null,
  };
}

async function previewDraftRule() {
  const box = document.getElementById("previewResultBox");
  const sample = document.getElementById("previewSampleInput").value;
  try {
    const res = await window.RuleWise.apiFetch("/api/admin/rules/preview", {
      method: "POST",
      body: JSON.stringify({ rule: collectRulePayload(), sample_text: sample }),
    });
    if (res.matched) {
      box.innerHTML = `<span class="text-success fw-bold">Matched (${res.match_details.method}):</span> ${window.RuleWise.escapeHtml(res.match_details.condition)} · Confidence ${Math.round(res.match_details.confidence * 100)}%`;
    } else {
      box.innerHTML = `<span class="text-warning fw-bold">Did not match</span> sample text. Try adjusting keywords, phrases, or regex.`;
    }
    if (res.draft_conflicts?.length) {
      box.innerHTML += `<div class="text-danger mt-1">Conflict warning with: ${res.draft_conflicts.map((c) => `${c.rule_a}/${c.rule_b}`).join(", ")}</div>`;
    }
  } catch (err) {
    box.innerHTML = `<span class="text-danger">${window.RuleWise.escapeHtml(err.message)}</span>`;
  }
}

async function saveRule() {
  const errEl = document.getElementById("ruleFormErrors");
  errEl.classList.add("d-none");
  const mode = document.getElementById("ruleEditMode").value;
  const payload = collectRulePayload();

  try {
    if (mode === "edit") {
      await window.RuleWise.apiFetch(`/api/admin/rules/${encodeURIComponent(payload.rule_id)}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      window.RuleWise.showToast("Rule updated successfully.");
    } else {
      await window.RuleWise.apiFetch("/api/admin/rules", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      window.RuleWise.showToast("New rule published!");
    }
    ruleModalObj?.hide();
    await loadIntentsAndRules();
    await loadUnknownQueries();
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("d-none");
  }
}
