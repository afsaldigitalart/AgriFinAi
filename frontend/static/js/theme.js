/**
 * Accessible Light / Dark Mode, Large Text Mode, and Buyer Emoji Cursor controller.
 */
window.AgriFinAI = window.AgriFinAI || {};

(function (ns) {
  const STORAGE_KEY = "agrifinai_theme";
  const TEXT_SIZE_KEY = "agrifinai_large_text";

  ns.getTheme = function () {
    return document.documentElement.getAttribute("data-theme") || "light";
  };

  ns.applyTheme = function (theme) {
    const t = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", t);
    try {
      localStorage.setItem(STORAGE_KEY, t);
    } catch (_) {}

    const btn = document.getElementById("themeToggleBtn");
    if (btn) {
      const isDark = t === "dark";
      btn.setAttribute("aria-pressed", String(isDark));
      btn.innerHTML = isDark
        ? '<i class="bi bi-sun-fill text-warning"></i><span>Light</span>'
        : '<i class="bi bi-moon-stars-fill"></i><span>Dark</span>';
    }
    window.dispatchEvent(new CustomEvent("agrifinai:themechange", { detail: { theme: t } }));
  };

  ns.toggleTheme = function () {
    ns.applyTheme(ns.getTheme() === "dark" ? "light" : "dark");
  };

  ns.isLargeText = function () {
    return document.documentElement.getAttribute("data-text-size") === "large";
  };

  ns.applyTextSize = function (mode) {
    const isLarge = mode === "large";
    if (isLarge) {
      document.documentElement.setAttribute("data-text-size", "large");
    } else {
      document.documentElement.removeAttribute("data-text-size");
    }
    try {
      localStorage.setItem(TEXT_SIZE_KEY, isLarge ? "large" : "normal");
    } catch (_) {}

    document.querySelectorAll("#textSizeToggleBtn, .af-text-size-toggle").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(isLarge));
      btn.classList.toggle("active", isLarge);
      const label = (window.AGRIFINAI_I18N && window.AGRIFINAI_I18N.btn_large_text) || "Large Text";
      btn.innerHTML = isLarge
        ? `<i class="bi bi-type text-success"></i><span>${label}: ON</span>`
        : `<i class="bi bi-type"></i><span>${label}</span>`;
    });
  };

  ns.toggleTextSize = function () {
    ns.applyTextSize(ns.isLargeText() ? "normal" : "large");
  };

  ns.applyBuyerEmojiCursor = function (emoji) {
    if (!emoji || !document.body) return;
    if (document.body.classList.contains("af-practical-mode")) return;
    if (!document.body.classList.contains("af-buyer-cursor")) return;

    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 36 36"><text x="3" y="27" font-size="25">${emoji}</text></svg>`;
    const cursorUrl = `url("data:image/svg+xml;utf8,${encodeURIComponent(svg)}") 12 12, auto`;

    let styleEl = document.getElementById("afBuyerCursorStyle");
    if (!styleEl) {
      styleEl = document.createElement("style");
      styleEl.id = "afBuyerCursorStyle";
      document.head.appendChild(styleEl);
    }
    styleEl.textContent = `
      @media (hover: hover) and (pointer: fine) {
        body.af-buyer-cursor,
        body.af-buyer-cursor a,
        body.af-buyer-cursor button,
        body.af-buyer-cursor .btn,
        body.af-buyer-cursor .nav-link,
        body.af-buyer-cursor .af-product-card,
        body.af-buyer-cursor .af-cat-tile,
        body.af-buyer-cursor label {
          cursor: ${cursorUrl} !important;
        }
        body.af-buyer-cursor input,
        body.af-buyer-cursor textarea,
        body.af-buyer-cursor select {
          cursor: text !important;
        }
        body.af-buyer-cursor select {
          cursor: pointer !important;
        }
      }
    `;
  };

  document.addEventListener("DOMContentLoaded", () => {
    ns.applyTheme(ns.getTheme());
    ns.applyTextSize(ns.isLargeText() ? "large" : "normal");

    const btn = document.getElementById("themeToggleBtn");
    if (btn) {
      btn.addEventListener("click", ns.toggleTheme);
    }
    document.querySelectorAll("#textSizeToggleBtn, .af-text-size-toggle").forEach((tBtn) => {
      tBtn.addEventListener("click", ns.toggleTextSize);
    });

    const emoji = window.AGRIFINAI_CURSOR_EMOJI || (document.body && document.body.getAttribute("data-cursor-emoji"));
    if (emoji) {
      ns.applyBuyerEmojiCursor(emoji);
    }
  });
})(window.AgriFinAI);
