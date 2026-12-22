(function () {
  "use strict";

  const checks = Array.from(document.querySelectorAll("[data-progress]"));
  const progressKey = "dukaaniq_powerbi_guide_v1";
  const progressBar = document.getElementById("guideProgressBar");
  const progressText = document.getElementById("guideProgressText");
  const toast = document.getElementById("guideToast");

  function announce(message, isError) {
    toast.textContent = message;
    toast.classList.toggle("error", Boolean(isError));
    toast.classList.add("visible");
    window.clearTimeout(announce.timer);
    announce.timer = window.setTimeout(() => toast.classList.remove("visible"), 2600);
  }

  function updateProgress() {
    const done = checks.filter((check) => check.checked).length;
    const total = checks.length;
    progressBar.style.width = `${total ? (done / total) * 100 : 0}%`;
    progressText.textContent = `${done} of ${total} steps`;
    try {
      localStorage.setItem(progressKey, JSON.stringify(
        checks.filter((check) => check.checked).map((check) => check.dataset.progress)));
    } catch (error) {
      announce("Progress could not be saved in this browser.", true);
    }
  }

  try {
    const saved = JSON.parse(localStorage.getItem(progressKey) || "[]");
    checks.forEach((check) => { check.checked = saved.includes(check.dataset.progress); });
  } catch (error) {
    announce("Saved progress could not be read; you can still use the guide.", true);
  }
  checks.forEach((check) => check.addEventListener("change", updateProgress));
  updateProgress();

  document.querySelectorAll(".copy-dax").forEach((button) => {
    button.addEventListener("click", async () => {
      const formula = button.closest(".dax-card").querySelector("pre code").textContent;
      try {
        await navigator.clipboard.writeText(formula);
        announce("DAX measure copied.");
      } catch (error) {
        const input = document.createElement("textarea");
        input.value = formula;
        input.setAttribute("readonly", "");
        input.style.position = "fixed";
        input.style.opacity = "0";
        document.body.appendChild(input);
        input.select();
        const copied = document.execCommand("copy");
        input.remove();
        if (copied) announce("DAX measure copied.");
        else announce("Clipboard access was denied. Select and copy the formula manually.", true);
      }
    });
  });

  const search = document.getElementById("guideSearch");
  const status = document.getElementById("guideSearchStatus");
  const sections = Array.from(document.querySelectorAll(".guide-section"));
  search.addEventListener("input", () => {
    const query = search.value.trim().toLocaleLowerCase();
    let visible = 0;
    sections.forEach((section) => {
      const matches = !query || section.textContent.toLocaleLowerCase().includes(query);
      section.hidden = !matches;
      if (matches) {
        visible += 1;
        if (query) section.open = true;
      }
    });
    status.textContent = query
      ? `${visible} guide section${visible === 1 ? "" : "s"} matched.`
      : "";
    if (query && visible === 0) status.textContent = "No guide sections matched. Try another term.";
  });
})();
