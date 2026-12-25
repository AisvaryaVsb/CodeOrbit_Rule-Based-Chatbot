/* Admin Portal authentication, password rotation, and unknown query triage */

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("adminPageLoginForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("adminPageLoginError");
    errEl?.classList.add("d-none");
    try {
      const res = await window.RuleWise.apiFetch("/api/admin/login", {
        method: "POST",
        body: JSON.stringify({
          username: document.getElementById("adminUserInput").value,
          password: document.getElementById("adminPassInput").value,
        }),
      });
      document.getElementById("adminUsernameBadge").textContent = res.username;
      document.getElementById("adminUnauthView").classList.add("d-none");
      document.getElementById("adminAuthView").classList.remove("d-none");
      loadAdminUnknownQueries();
      window.RuleWise.showToast("Welcome, administrator.");
    } catch (err) {
      if (errEl) {
        errEl.textContent = err.message;
        errEl.classList.remove("d-none");
      }
    }
  });

  document.getElementById("adminLogoutBtn")?.addEventListener("click", async () => {
    await window.RuleWise.apiFetch("/api/admin/logout", { method: "POST" });
    document.getElementById("adminAuthView").classList.add("d-none");
    document.getElementById("adminUnauthView").classList.remove("d-none");
    window.RuleWise.showToast("Signed out.");
  });

  document.getElementById("changePasswordForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const statusEl = document.getElementById("pwChangeStatus");
    statusEl.classList.add("d-none");
    try {
      const res = await window.RuleWise.apiFetch("/api/admin/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: document.getElementById("curPwInput").value,
          new_password: document.getElementById("newPwInput").value,
        }),
      });
      statusEl.textContent = res.message;
      statusEl.className = "small text-success";
      document.getElementById("changePasswordForm").reset();
    } catch (err) {
      statusEl.textContent = err.message;
      statusEl.className = "small text-danger";
    }
  });

  if (!document.getElementById("adminAuthView")?.classList.contains("d-none")) {
    loadAdminUnknownQueries();
  }
});

async function loadAdminUnknownQueries() {
  const listEl = document.getElementById("adminUnknownList");
  if (!listEl) return;
  try {
    const data = await window.RuleWise.apiFetch("/api/admin/unknown-queries");
    const rows = data.unknown_queries || [];
    if (!rows.length) {
      listEl.innerHTML = '<div class="p-3 rounded-4 bg-mint text-dark">All unknown queries have been resolved!</div>';
      return;
    }
    const esc = window.RuleWise.escapeHtml;
    listEl.innerHTML = rows
      .map(
        (q) => `
        <div class="p-3 rounded-4 d-flex justify-content-between align-items-center" style="background:var(--bg-subtle);">
          <div>
            <div class="fw-semibold text-dark">"${esc(q.query_text)}"</div>
            <div class="text-secondary">Hits: ${q.hit_count}</div>
          </div>
          <button class="btn-soft py-1 px-2 dismiss-unk-btn" data-id="${q.id}">Dismiss</button>
        </div>`
      )
      .join("");

    listEl.querySelectorAll(".dismiss-unk-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await window.RuleWise.apiFetch(`/api/admin/unknown-queries/${btn.dataset.id}/resolve`, {
          method: "POST",
          body: JSON.stringify({ rule_id: "DISMISSED" }),
        });
        loadAdminUnknownQueries();
      });
    });
  } catch (err) {
    listEl.textContent = err.message;
  }
}
