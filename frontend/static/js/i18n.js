/**
 * Client-side English / Malayalam language switcher backed by /api/auth/language.
 */
(function (ns) {
  ns.t = function (key) {
    const dict = window.AGRIFINAI_I18N || {};
    return dict[key] || key;
  };

  ns.applyTranslations = function (dict) {
    window.AGRIFINAI_I18N = dict;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key]) el.textContent = dict[key];
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (dict[key]) el.setAttribute("placeholder", dict[key]);
    });
  };

  ns.switchLanguage = async function (lang) {
    try {
      const res = await ns.apiFetch("/api/auth/language", {
        method: "PUT",
        body: { language: lang },
      });
      ns.applyTranslations(res.translations);
      document.documentElement.lang = res.language;
      document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
        btn.classList.toggle("active", btn.getAttribute("data-lang-btn") === res.language);
      });
      ns.showToast(res.language === "ml" ? "ഭാഷ മലയാളത്തിലേക്ക് മാറ്റി" : "Language switched to English");
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  };

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
      btn.addEventListener("click", () => {
        ns.switchLanguage(btn.getAttribute("data-lang-btn"));
      });
    });
  });
})(window.AgriFinAI);
