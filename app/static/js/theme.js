(() => {
  const storageKey = "stuntfree-theme";
  try {
    document.documentElement.dataset.theme = localStorage.getItem(storageKey) === "dark" ? "dark" : "light";
  } catch {
    document.documentElement.dataset.theme = "light";
  }

  function syncToggle(button) {
    const dark = document.documentElement.dataset.theme === "dark";
    button.setAttribute("aria-pressed", String(dark));
    button.setAttribute("aria-label", dark ? "Aktifkan mode terang" : "Aktifkan mode gelap");
    button.querySelector("[data-theme-label]").textContent = dark ? "Mode terang" : "Mode gelap";
    button.querySelector("[data-theme-icon]").textContent = dark ? "☼" : "◐";
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-theme-toggle]").forEach(button => {
      syncToggle(button);
      button.addEventListener("click", () => {
        const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
        document.documentElement.dataset.theme = next;
        try { localStorage.setItem(storageKey, next); } catch { /* Keep the selection for this page. */ }
        document.querySelectorAll("[data-theme-toggle]").forEach(syncToggle);
      });
    });
  }, {once: true});
})();
