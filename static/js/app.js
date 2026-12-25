/* Shared frontend utilities for RuleWise AI */

window.RuleWise = {
  escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  },

  async apiFetch(url, options = {}) {
    const config = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const resp = await fetch(url, config);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const msg = data.details ? data.details.join(" ") : (data.error || `Request failed (${resp.status})`);
      throw new Error(msg);
    }
    return data;
  },

  showToast(message, isError = false) {
    const toastEl = document.getElementById("appToast");
    const bodyEl = document.getElementById("appToastBody");
    if (!toastEl || !bodyEl) return;
    bodyEl.textContent = message;
    toastEl.classList.remove("bg-danger", "text-white");
    if (isError) {
      toastEl.classList.add("bg-danger", "text-white");
    }
    const toast = bootstrap.Toast.getOrCreateInstance(toastEl, { delay: 2800 });
    toast.show();
  },

  formatTimestamp(ts) {
    if (!ts) return "";
    const parsed = new Date(ts.replace(" ", "T"));
    if (Number.isNaN(parsed.getTime())) return ts;
    return parsed.toLocaleString([], {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  },
};

document.addEventListener("DOMContentLoaded", () => {
  // Mobile sidebar toggle
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const menuBtn = document.getElementById("mobileMenuBtn");

  function closeSidebar() {
    sidebar?.classList.remove("open");
    backdrop?.classList.remove("show");
  }

  menuBtn?.addEventListener("click", () => {
    sidebar?.classList.toggle("open");
    backdrop?.classList.toggle("show");
  });
  backdrop?.addEventListener("click", closeSidebar);

  // Global search redirects to Conversation History with query
  const searchForm = document.getElementById("globalSearchForm");
  const searchInput = document.getElementById("globalSearchInput");
  searchForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = searchInput?.value.trim() || "";
    window.location.href = `/history${q ? `?search=${encodeURIComponent(q)}` : ""}`;
  });

  // Load real alerts for Notification Bell
  loadHeaderNotifications();
});

async function loadHeaderNotifications() {
  const badge = document.getElementById("notifBadge");
  const list = document.getElementById("notifList");
  if (!badge || !list) return;

  try {
    const [summary, unkData] = await Promise.all([
      window.RuleWise.apiFetch("/api/analytics/summary"),
      window.RuleWise.apiFetch("/api/admin/unknown-queries"),
    ]);
    const unresolved = unkData.unknown_queries || [];
    if (unresolved.length > 0) {
      badge.textContent = String(unresolved.length);
      badge.classList.remove("d-none");
      list.innerHTML = unresolved
        .slice(0, 4)
        .map(
          (q) =>
            `<div class="py-2 border-bottom">
              <div class="fw-semibold text-dark">${window.RuleWise.escapeHtml(q.query_text)}</div>
              <div class="text-secondary" style="font-size:0.75rem;">Asked ${q.hit_count} time(s) · <a href="/rules" class="text-decoration-underline">Add Rule</a></div>
            </div>`
        )
        .join("");
    } else {
      badge.classList.add("d-none");
      list.innerHTML = `<div>All caught up! ${summary.active_rules_count} active rules running with 0 pending unknown queries.</div>`;
    }
  } catch (_err) {
    list.textContent = "Notifications unavailable.";
  }
}
