/* User Personalization, Theme Toggle, Privacy & Memory Reset */

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll('input[name="themeOption"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      document.documentElement.setAttribute("data-theme", radio.value);
    });
  });

  document.getElementById("saveSettingsBtn")?.addEventListener("click", saveUserSettings);

  document.getElementById("settingsClearMemoryBtn")?.addEventListener("click", async () => {
    await window.RuleWise.apiFetch("/api/chat/reset-memory", { method: "POST", body: JSON.stringify({}) });
    window.RuleWise.showToast("Conversation memory cleared.");
  });

  document.getElementById("settingsResetAllBtn")?.addEventListener("click", async () => {
    document.getElementById("settingNickname").value = "";
    document.querySelector('input[name="themeOption"][value="light"]').checked = true;
    document.getElementById("settingTransparency").checked = true;
    document.getElementById("settingSuggestions").checked = true;
    document.getElementById("settingSaveHistory").checked = true;
    document.documentElement.setAttribute("data-theme", "light");
    await saveUserSettings();
  });
});

async function saveUserSettings() {
  const theme = document.querySelector('input[name="themeOption"]:checked')?.value || "light";
  const payload = {
    nickname: document.getElementById("settingNickname").value.trim(),
    theme,
    show_transparency: document.getElementById("settingTransparency").checked,
    show_suggestions: document.getElementById("settingSuggestions").checked,
    save_history: document.getElementById("settingSaveHistory").checked,
  };

  try {
    await window.RuleWise.apiFetch("/api/settings", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    document.documentElement.setAttribute("data-theme", payload.theme);
    window.RuleWise.showToast("Settings saved!");
  } catch (err) {
    window.RuleWise.showToast(err.message, true);
  }
}
