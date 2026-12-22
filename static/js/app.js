/* ============================================================================
   DukaanIQ — Shared frontend helpers
   Theme switching, INR formatting, Chart.js defaults, API wrapper
   ============================================================================ */

(function () {
  "use strict";

  // --- Theme persistence ---
  const THEME_KEY = "dukaaniq_theme";
  const html = document.documentElement;

  function getSavedTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    if (saved) return saved;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "dark";
  }

  function setTheme(theme) {
    html.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    const btn = document.getElementById("themeCheckbox");
    if (btn) btn.checked = theme === "dark";
  }

  function toggleTheme() {
    const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
    setTheme(next);
  }

  // Initialize theme on load
  document.addEventListener("DOMContentLoaded", () => {
    setTheme(getSavedTheme());
    const cb = document.getElementById("themeCheckbox");
    if (cb) cb.addEventListener("change", toggleTheme);
  });

  // --- Currency formatting (Indian Rupees) ---
  const INR = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
  const INR2 = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 2, maximumFractionDigits: 2,
  });

  window.inr = function (value) {
    return "\u20B9" + INR.format(Number(value || 0));
  };
  window.inr2 = function (value) {
    return "\u20B9" + INR2.format(Number(value || 0));
  };

  // --- API wrapper ---
  window.api = async function (url, options) {
    const res = await fetch(url, {
      credentials: "include",
      ...options,
    });
    if (res.status === 401) {
      window.location.href = "/login";
      throw new Error("Session expired");
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || "Request failed");
    return data;
  };

  window.qs = function (params) {
    const clean = {};
    Object.entries(params || {}).forEach(([k, v]) => {
      if (v !== "" && v != null) clean[k] = v;
    });
    const s = new URLSearchParams(clean).toString();
    return s ? "?" + s : "";
  };

  // --- Chart defaults ---
  window.CHART_COLORS = [
    "#3b82f6", "#34d399", "#fbbf24", "#a855f7", "#ef4444",
    "#06b6d4", "#ec4899", "#64748b",
  ];

  window.charts = window.charts || {};
  window.makeChart = function (id, config) {
    const el = document.getElementById(id);
    if (!el) return null;
    if (window.charts[id]) window.charts[id].destroy();
    window.charts[id] = new Chart(el, config);
    return window.charts[id];
  };

  if (typeof Chart !== "undefined") {
    Chart.defaults.font.family =
      "'Segoe UI', system-ui, -apple-system, 'Segoe UI Variable', Roboto, sans-serif";
    Chart.defaults.color = "#64748b";
    Chart.defaults.borderColor = "#1e2a4a";
  }
})();
