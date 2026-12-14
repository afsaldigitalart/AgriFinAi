/**
 * Reusable Chart.js wrapper synced with AgriFinAI Light/Dark themes.
 */
(function (ns) {
  const instances = {};

  function applyThemeToOptions(config) {
    const isDark = (document.documentElement.getAttribute("data-theme") || "light") === "dark";
    const textColor = isDark ? "#E5F0EA" : "#16241C";
    const gridColor = isDark ? "rgba(175, 195, 183, 0.14)" : "rgba(22, 36, 28, 0.08)";

    config.options = config.options || {};
    config.options.plugins = config.options.plugins || {};
    config.options.plugins.legend = config.options.plugins.legend || {};
    config.options.plugins.legend.labels = {
      ...(config.options.plugins.legend.labels || {}),
      color: textColor,
    };

    if (config.type !== "doughnut" && config.type !== "pie") {
      config.options.scales = config.options.scales || {};
      config.options.scales.x = {
        ...(config.options.scales.x || {}),
        ticks: { ...((config.options.scales.x || {}).ticks || {}), color: textColor },
        grid: { ...((config.options.scales.x || {}).grid || {}), color: gridColor },
      };
      config.options.scales.y = {
        ...(config.options.scales.y || {}),
        ticks: { ...((config.options.scales.y || {}).ticks || {}), color: textColor },
        grid: { ...((config.options.scales.y || {}).grid || {}), color: gridColor },
      };
    }
    return config;
  }

  ns.renderChart = function (canvasId, config) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === "undefined") return null;
    if (instances[canvasId]) {
      instances[canvasId].destroy();
    }
    instances[canvasId] = new Chart(canvas, applyThemeToOptions(config));
    return instances[canvasId];
  };

  window.addEventListener("agrifinai:themechange", () => {
    Object.values(instances).forEach((chart) => {
      if (!chart) return;
      applyThemeToOptions(chart.config);
      chart.update();
    });
  });

  ns.CHART_COLORS = [
    "#174D35",
    "#2EB872",
    "#F4C444",
    "#EE6C3B",
    "#E94B8B",
    "#4E9B62",
    "#82B88D",
  ];
})(window.AgriFinAI);
