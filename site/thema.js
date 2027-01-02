/* Farbschema: Auto → Hell → Dunkel. Gemeinsam für index.html und impressum.html. */
(() => {
  "use strict";
  const btn = document.getElementById("theme-btn"), NAME = { auto: "Automatisch", light: "Hell", dark: "Dunkel" }, IKON = { auto: "auto", light: "hell", dark: "dunkel" };
  let t = "auto";
  try { t = localStorage.getItem("theme") || "auto"; } catch (e) {}
  if (!NAME[t]) t = "auto";
  function zeigen() {
    document.documentElement.dataset.theme = t;
    if (!btn) return;
    btn.innerHTML = `<svg class="ic" aria-hidden="true"><use href="icons.svg#${IKON[t]}"/></svg>`;
    btn.title = `Farbschema: ${NAME[t]} – tippen zum Wechseln`;
    btn.setAttribute("aria-label", `Farbschema ${NAME[t]}, tippen zum Wechseln`);
  }
  zeigen();
  btn && btn.addEventListener("click", () => {
    t = { auto: "light", light: "dark", dark: "auto" }[t];
    try { t === "auto" ? localStorage.removeItem("theme") : localStorage.setItem("theme", t); } catch (e) {}
    zeigen();
  });
})();
