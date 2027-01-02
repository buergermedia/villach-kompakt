/* Villach kompakt. Reines JavaScript, keine Abhängigkeiten. */
(() => {
  "use strict";
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const DAYS = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];
  const store = {
    get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* privat-Modus */ } },
  };

  // ------------------------------------------------------------------ Baukasten: gleiche Bausteine in allen Bereichen
  const ic = (n) => `<svg class="ic" aria-hidden="true"><use href="icons.svg#${n}"/></svg>`;            // Symbol aus icons.svg
  const sq = (area, icon = area) => `<span class="sq a-${area}">${ic(icon)}</span>`;                      // Farbsymbol eines Bereichs
  const neuTab = (u) => /^https?:/.test(u || "") ? ' target="_blank" rel="noopener"' : "";
  // Knopf: act("anruf", "Anrufen", "tel:…")
  const act = (icon, label, href, { haupt = false, attr = "" } = {}) => `<a class="act${haupt ? " haupt" : ""}" href="${esc(href)}"${neuTab(href)}${attr}>${ic(icon)}${esc(label)}</a>`;
  // Titel, verlinkt falls es eine Adresse gibt (title wird hier maskiert)
  const linkT = (title, url) => /^https?:/.test(url || "") ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(title)}</a>` : esc(title);
  // Zeile: links Zeit/Preis/Datum, rechts Titel, Zusatz, Marken, Knöpfe (alles fertig maskiertes HTML)
  const zeile = (lead, title, sub = "", { acts = "", tags = [], extra = "", cls = "", kurz = false, nach = "" } = {}) =>
    `<li class="z${lead === null ? " ohne" : ""}${cls ? " " + cls : ""}">${lead === null ? "" : `<div class="z-l">${lead}</div>`}<div class="z-b"><h3 class="z-t">${title}</h3>${sub ? `<div class="z-s${kurz ? " kurz" : ""}">${sub}</div>` : ""}${
      tags.filter(Boolean).map((x) => `<span class="tag">${x}</span>`).join("")}${extra}${acts ? `<div class="acts">${acts}</div>` : ""}</div>${nach}</li>`;
  const liste = (rows, cls = "") => `<ul class="zl${cls ? " " + cls : ""}">${rows.join("")}</ul>`;
  const karte = (title, inner, cls = "") => `<section class="karte${cls ? " " + cls : ""}">${title ? `<h2>${title}</h2>` : ""}${inner}</section>`;
  const telNr = (p) => "tel:" + String(p).replace(/[^+\d]/g, "");
  const euroPreis = (p) => esc(String(p || "").replace(/\s+€/, "\u00a0€"));

  // „Mein Gericht“: eigene Stichwörter (nur auf diesem Gerät gespeichert); passende Gerichte werden markiert
  let alertWords = store.get("dishAlerts", []);
  const fold = (s) => (s || "").toLowerCase().replace(/ä/g, "a").replace(/ö/g, "o").replace(/ü/g, "u").replace(/ß/g, "ss");
  // Kurzname für Listen: besteht der Name nur aus einem Wort, gehört die erste Beilage dazu („Spaghetti in Pilzrahmsauce“)
  const kurzName = (d) => { const [a = "", b = ""] = (d && d.lines) || []; return b && !/\s/.test(a) && /^(mit|in|im|auf) /.test(b) ? `${a} ${b.split(/,| (?=mit | dazu )| und /)[0]}` : a; };
  const dishHit = (d) => alertWords.length > 0 && alertWords.some((w) => fold((d.lines || []).join(" ")).includes(fold(w)));
  const extrasOf = (r) => (r.extras && r.extras.dishes) || [];    // Zusatzgerichte (z. B. Augustin „Tagesempfehlungen“)
  const alertHits = (r) => [...(r.dishes || []), ...extrasOf(r)].filter(dishHit);

  // Uhr: aktuelle Zeit vom Server (Kopfzeile „Date“ von GitHub Pages) statt der Geräteuhr,
  // immer umgerechnet auf Wiener Zeit (= Villach). Ohne Verbindung gilt die Geräteuhr.
  let clockOffset = 0;
  const nowMs = () => Date.now() + clockOffset;
  const now = () => new Date(nowMs());
  async function syncClock() {
    try {
      const ctrl = new AbortController(); const timer = setTimeout(() => ctrl.abort(), 2500);
      const t0 = Date.now();
      const r = await fetch(`manifest.webmanifest?uhr=${t0}`, { method: "HEAD", cache: "no-store", signal: ctrl.signal });
      const t1 = Date.now(); clearTimeout(timer);
      const srv = Date.parse(r.headers.get("date") || "");
      if (!Number.isNaN(srv)) clockOffset = srv + 500 - (t0 + t1) / 2;   // Date ist auf Sekunden gerundet
    } catch (e) { /* offline: Geräteuhr */ }
  }

  // Heutiges Datum in Wien
  const viennaISO = (d = now()) => d.toLocaleDateString("sv-SE", { timeZone: "Europe/Vienna" });
  let TODAY = viennaISO();
  const fmtDate = (iso, opts) => new Date(iso + "T12:00:00").toLocaleDateString("de-AT", opts);
  const fmtTime = (iso) => iso ? new Date(iso).toLocaleTimeString("de-AT", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Vienna" }) : "";

  // Seitenkopf: jeder Bereich hat Symbol, Titel und Unterzeile an derselben Stelle
  const BEREICH = {
    start: ["Heute", "Villach kompakt"], mittag: ["Menü", "Menüs der Woche"], karte: ["Karte", "Lokale, Apotheke, Märkte und Parken"],
    events: ["Termine", "Veranstaltungen in Villach und Umgebung"], kino: ["Kino", "Cineplexx, Stadtkino und Filmstudio"],
    sport: ["Sport", "VSV, Floorball, Plätze und Freizeit"], verkehr: ["Verkehr", "Villach und Umgebung"], news: ["News", "Schlagzeilen aus Villach"],
    gschichten: ["Drau G'schichten", "Villach in kurzen Videos"], produkte: ["Produkte von hier", "Betriebe aus Villach und Umgebung"], mehr: ["Alle Bereiche", "Villach kompakt"],
  };
  const unterzeile = {};
  let bereich = "start";
  function zeigeKopf() {
    const [name, sub] = BEREICH[bereich];
    $("#ph-ic").className = `sq gross a-${bereich}`; $("#ph-ic").innerHTML = ic(bereich);
    const d = (wd) => esc(fmtDate(TODAY, { weekday: wd, day: "numeric", month: "long" }).replace(/^(..)\.,?/, "$1,"));
    $("#ph-title").innerHTML = bereich === "start" ? `<span class="kurz">${d("short")}</span><span class="lang">${d("long")}</span>` : esc(name);
    $("#ph-sub").textContent = unterzeile[bereich] || sub;
    document.title = bereich === "start" ? "Villach kompakt" : `${name} – Villach kompakt`;
  }
  const setSub = (b, text) => { unterzeile[b] = text; if (b === bereich) zeigeKopf(); };

  const load = (name) => fetch(`data/${name}.json?t=${Date.now() / 60000 | 0}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);

  // ------------------------------------------------------------------ Tabs
  const TABS = ["start", "mittag", "karte", "events", "kino", "sport", "verkehr", "news", "gschichten", "produkte", "mehr"];
  const loaded = {};
  function show(tab) {
    if (!TABS.includes(tab)) tab = "start";
    $$(".view").forEach((v) => (v.hidden = v.id !== `view-${tab}`));
    bereich = tab;
    zeigeKopf();
    const unten = $$(".leiste a").some((a) => a.dataset.tab === tab) ? tab : "mehr";       // am Handy: übrige Bereiche unter „Mehr“
    [[".tabs a", tab], [".leiste a", unten]].forEach(([s, wert]) => $$(s).forEach((a) => {
      a.classList.toggle("active", a.dataset.tab === wert);
      a.dataset.tab === wert ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
    }));
    if (!loaded[tab]) { loaded[tab] = true; RENDER[tab](); }
    else if (tab === "karte") mapShown();
    window.scrollTo({ top: 0 });
    countView(tab);
  }
  // Besucherzählung (GoatCounter, ohne Cookies): jeder Reiter zählt als eigene Seite, z. B. „/mittag“.
  // Das Skript lädt asynchron – bis es da ist, ein paar Mal kurz warten.
  function countView(tab, tries = 0) {
    const gc = window.goatcounter;
    if (gc && typeof gc.count === "function") {
      try { gc.count({ path: "/" + tab, title: "Villach kompakt – " + tab }); } catch (e) { /* Zählung darf nie stören */ }
    } else if (tries < 20) setTimeout(() => countView(tab, tries + 1), 500);
  }
  window.addEventListener("hashchange", () => show(location.hash.slice(1)));

  // Klicks zählen (GoatCounter-Ereignisse), nur zusammengefasst, z. B. „Anruf: Pizzeria Aroma“ oder „Küche: Pizza“.
  // Nie gezählt: Notruf, Arzt und Apotheke, Suchbegriffe, „Mein Gericht“, Favoriten, Standort.
  const KLICK = { anruf: "Anruf", web: "Website", chat: "WhatsApp", karte: "Karte", route: "Route", kalender: "Buchung", ok: "Website", kamera: "Webcam" };      // nach dem Symbol des Knopfs
  const ORTE_IN = ["mittag", "karte", "sport", "produkte", "kino"];                          // nur hier wird der Name des Betriebs mitgezählt
  function klickName(el) {
    if (el.closest("#t-apotheke, #t-arzt, .notruf, .leaflet-control")) return "";
    const pin = el.closest(".leaflet-marker-icon"), ob = el.closest("[data-ort]");
    if (pin || ob) { const x = ob ? orteAlle[+ob.dataset.ort] : orteAlle.find((o) => o.name === pin.title); return x && x.art !== "apotheke" ? `Auf Karte geöffnet: ${x.name}` : ""; }
    if (el.closest("#map-card") && gewaehlt && gewaehlt.art === "apotheke") return "";
    const chip = el.closest("button.chip, button[data-menue]");
    if (chip) {
      if (chip.dataset.menue) return `Menü geöffnet: ${chip.dataset.menue}`;
      if (chip.classList.contains("on")) return "";                                         // Abwählen zählt nicht
      if (chip.dataset.kueche) return `Küche: ${chip.dataset.kueche}`;
      if ("offen" in chip.dataset) return "Filter: Jetzt geöffnet";
      if (chip.dataset.filter || chip.id === "price" || chip.id === "near") return `Filter: ${{ fav: "Favoriten", veg: "Vegetarisch", alert: "Mein Gericht", price: "Preis", near: "In der Nähe" }[chip.dataset.filter || chip.id]}`;
      const gruppe = { "gastro-art": "Lokale", "map-layers": "Karte zeigt", "court-filter": "Plätze", "fz-kat": "Freizeit", "fz-opt": "Freizeit", "prod-kat": "Produkte" }[chip.parentElement.id];
      return gruppe ? `Filter ${gruppe}: ${chip.textContent.trim()}` : "";
    }
    const ort = () => { const k = el.closest("article, li.z, #map-card, .karte"), h = k && k.querySelector("h3, h2"); return h ? h.textContent.trim() : ""; };
    const auf = el.closest("details.lokal > summary");
    if (auf) return auf.parentElement.open ? "" : `Lokal geöffnet: ${ort()}`;
    const a = el.closest("a[href]"); if (!a) return "";
    const extern = /^https?:$/.test(a.protocol) && a.host !== location.host, name = ORTE_IN.includes(bereich) && ort();
    const symbol = (a.querySelector("use")?.getAttribute("href") || "").split("#")[1], art = a.closest(".cal-menu") ? "" : KLICK[symbol];
    if (name && art && (extern || a.protocol === "tel:" || a.dataset.map)) return `${art}: ${name}`;
    if (name && extern && a.closest(".where")) return `Route: ${name}`;
    return extern ? `Link ${bereich}: ${a.host.replace(/^www\./, "")}` : "";
  }
  // vor allen anderen Klick-Funktionen (true): diese zeichnen Listen neu, danach wäre das Element weg
  document.addEventListener("click", (e) => {
    try {
      const n = e.isTrusted && klickName(e.target);
      if (n) window.goatcounter?.count?.({ path: n.slice(0, 120), title: n.slice(0, 120), event: true });
    } catch { /* Zählung darf nie stören */ }
  }, true);

  // Links mit data-goto (z. B. „Platz buchen“): nach dem Reiterwechsel zum Abschnitt scrollen
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-goto]");
    if (!a) return;
    const sport = a.dataset.sport || "";
    setTimeout(() => {
      if (a.dataset.goto === "offen") { offenGewuenscht = true; if (menus) { setOffen(true); offenGewuenscht = false; } }
      if (a.dataset.goto === "freizeit") $("#freizeit-h")?.scrollIntoView({ block: "start" });
      if (a.dataset.goto === "courts") {
        const b = $(`#court-filter [data-sport="${sport}"]`);
        if (b && !b.classList.contains("on")) b.click();
        $("#courts-h")?.scrollIntoView({ block: "start" });
      }
    }, 150);
  });

  // ------------------------------------------------------------------ Start (Übersicht)
  const nowHM = () => now().toLocaleTimeString("de-AT", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Vienna" });
  // Termine verschwinden 60 Minuten nach Beginn – mit Endzeit erst nach dem Ende
  // (endet ein Termin vor Ablauf der Stunde, bleibt er trotzdem 60 Minuten stehen).
  // Ganztägige Termine bleiben bis Mitternacht.
  const HIDE_AFTER_MIN = 60;
  function expired(date, hm, endHm) {
    if (!hm) return date < viennaISO();
    const start = viennaUTC(date, hm).getTime();
    let end = start + HIDE_AFTER_MIN * 6e4;
    if (endHm) {
      let e = viennaUTC(date, endHm).getTime();
      if (e <= start) e += 864e5;                    // endet nach Mitternacht
      end = Math.max(end, e);
    }
    return end < nowMs();
  }
  const tile = (id, area, title, link, body, more) => `
    <section class="tile" id="t-${id}">
      <div class="tile-head">${sq(...[].concat(area))}<h2>${link ? `<a href="#${link}">${esc(title)}</a>` : esc(title)}</h2></div>
      <div class="tile-body">${body}</div>
      ${more ? `<a class="tile-more" href="#${link}">${esc(more)}</a>` : ""}
    </section>`;

  // ------------------------------------------------------------------ Wetter (MET Norway)
  const WETTER = [[/thunder/, "w-gewitter"], [/snow|sleet/, "w-schnee"], [/rain/, "w-regen"], [/fog/, "w-nebel"], [/clearsky/, "w-sonne"], [/fair|partly/, "w-heiter"]];
  const wIcon = (d) => ic((WETTER.find(([rx]) => rx.test(d.symbol || "")) || [0, "w-wolke"])[1]);
  const grad = (n) => String(n).replace("-", "−") + "°";
  function drawWeather(j) {
    const w = j && j.data, el = $("#hello");
    if (!w || !w.days || !w.days.length || !el) return;
    const today = w.days.find((d) => d.date === TODAY) || w.days[0];
    const next = w.days.filter((d) => d.date > today.date).slice(0, 3);
    setSub("start", `Jetzt ${grad(w.now.temp)}, ${w.now.text}. Heute ${grad(today.min)} bis ${grad(today.max)}, ${today.text}.`);
    el.innerHTML = `<div class="wx">${next.map((d) => `<div class="wx-tag" title="${esc(d.text)}${d.rain_mm >= 0.5 ? `, ${String(d.rain_mm).replace(".", ",")} mm` : ""}">${wIcon(d)}<span><b>${fmtDate(d.date, { weekday: "short" }).replace(".", "")}</b><br>${grad(d.max)} / ${grad(d.min)}</span></div>`).join("")}
      <span class="wx-src">Wetter: <a href="${esc(w.credit.url)}" target="_blank" rel="noopener">MET Norway</a>, <a href="https://creativecommons.org/licenses/by/4.0/deed.de" target="_blank" rel="noopener">CC BY 4.0</a></span></div>${staleNote(j, 10)}`;
  }

  // Gesetzliche Feiertage in Österreich (fixe Tage + von Ostern abhängige)
  function holidays(y) {
    const a = y % 19, b = (y / 100) | 0, c = y % 100, d = (b / 4) | 0, e = b % 4, f = ((b + 8) / 25) | 0, g = ((b - f + 1) / 3) | 0;
    const hh = (19 * a + b - d - g + 15) % 30, i = (c / 4) | 0, k = c % 4, l = (32 + 2 * e + 2 * i - hh - k) % 7, m = ((a + 11 * hh + 22 * l) / 451) | 0;
    const mon = ((hh + l - 7 * m + 114) / 31) | 0, day = ((hh + l - 7 * m + 114) % 31) + 1;
    const easter = `${y}-${String(mon).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    return new Set(["01-01", "01-06", "05-01", "08-15", "10-26", "11-01", "12-08", "12-25", "12-26"].map((x) => `${y}-${x}`)
      .concat([1, 39, 50, 60].map((n) => addDays(easter, n))));          // Ostermontag, Christi Himmelfahrt, Pfingstmontag, Fronleichnam
  }
  const isHoliday = (iso) => holidays(+iso.slice(0, 4)).has(iso);
  // Hinweis, wenn Daten älter sind als erwartet (z. B. wenn eine Quelle ausfällt)
  function staleNote(j, hours) {
    if (!j || !j.updated) return "";
    const age = (nowMs() - Date.parse(j.updated)) / 36e5;
    if (!(age > hours)) return "";
    const d = j.updated.slice(0, 10);
    return `<p class="stale" role="note">Stand ${d === TODAY ? "heute" : fmtDate(d, { day: "numeric", month: "numeric" })}, ${fmtTime(j.updated)} Uhr – evtl. nicht aktuell</p>`;
  }

  // Schnellzugriffe: nur offizielle Seiten bzw. direkte Buchungsseiten
  const QUICK = [
    ["Buchen & Termine", [
      ["Jetzt geöffnete Lokale", "#mittag", "offen"],
      ["Tennis & Padel buchen", "#sport", "courts"],
      ["Termin im Rathaus", "https://villach.at/Stadt-Service/Online-Termine"],
      ["VSV-Tickets", "VSV_TICKETS"],
    ]],
    ["Stadt-Service", [
      ["Müllkalender", "https://villach.at/stadt-service/abfall/muellkalender"],
      ["Dienstleistungen A–Z", "https://villach.at/Stadt-Service/Dienstleistungen-A-Z"],
      ["Formulare", "https://villach.at/Stadt-Service/Formulare-A-Z"],
      ["Amtstafel", "https://villach.at/Stadt-Service/Amtstafel"],
      ["Augen auf! Mangel melden", "https://www.augenaufvillach.at"],
    ]],
    ["Unterwegs", [
      ["Stadtbus BUS:SI", "https://villach.at/bussi"],
      ["Fahrpläne Kärntner Linien", "https://www.kaerntner-linien.at/fahrplaene-linien/fahrplanportal/"],
      ["ÖBB-Fahrplan", "https://fahrplan.oebb.at/"],
      ["Parken & Verkehr", "https://villach.at/Stadt-Service/Parken-und-Verkehr"],
    ]],
  ];
  const NOTRUF = [["112", "Euro-Notruf"], ["144", "Rettung"], ["122", "Feuerwehr"], ["133", "Polizei"], ["140", "Bergrettung"], ["141", "Ärztenotdienst"], ["1450", "Gesundheitsberatung"], ["1455", "Apothekenruf"]];
  function quickTile(tickets) {
    const link = ([label, href, goto]) => {
      if (href === "VSV_TICKETS") { if (!tickets) return ""; href = tickets; }
      return `<a class="act ql" href="${esc(href)}"${neuTab(href)}${goto ? ` data-goto="${goto}"` : ""}>${esc(label)}</a>`;
    };
    return `<section class="tile wide quick" id="t-quick" aria-label="Schnellzugriffe">
      <div class="tile-head">${sq("start", "blitz")}<h2>Schnellzugriffe</h2></div>
      <div class="tile-body quick-grid">${QUICK.map(([title, items]) => `<div><h3>${esc(title)}</h3><div class="ql-list">${items.map(link).join("")}</div></div>`).join("")}</div>
      <div class="notruf" aria-label="Notrufnummern"><b>Notruf</b>${NOTRUF.map(([n, l]) => `<a class="act" href="tel:${n}"><b>${n}</b> ${esc(l)}</a>`).join("")}</div>
    </section>`;
  }

  // Termin als kurze Zeile (Startseite)
  const terminZeile = (e) => zeile(`${e.date !== TODAY ? fmtDate(e.date, { weekday: "short" }).replace(".", "") + " " : ""}${e.time ? esc(e.time) : e.date === TODAY ? "ganzer Tag" : ""}`, linkT(e.title, e.url), esc(e.location || ""));

  // Wochenende: ab Donnerstagnachmittag bis Sonntag – Termine der kommenden Wochenendtage
  function weekendTile(ev) {
    const dow = new Date(TODAY + "T12:00:00").getDay();             // 0 = So … 6 = Sa
    const hm = nowHM();
    const fri = dow === 5 && hm >= "12:00", thu = dow === 4 && hm >= "15:00";
    if (!(fri || thu || dow === 6)) return "";
    const sat = dow === 6 ? TODAY : addDays(TODAY, dow === 5 ? 1 : 2);
    const want = new Set([sat, addDays(sat, 1)]);
    const list = ((ev && ev.data.upcoming) || []).filter((e) => want.has(e.date) && e.date > TODAY);
    if (!list.length) return "";
    const pick = list.slice().sort((a, b) => (a.date + (a.time || "00:00")).localeCompare(b.date + (b.time || "00:00"))).slice(0, 5);
    return tile("wochenende", "events", dow === 6 ? "Morgen, Sonntag" : "Am Wochenende", "events",
      liste(pick.map((e) => terminZeile(e))),
      `${list.length} Termine`);
  }

  // Sport & Freizeit: Plätze zum Buchen
  function leisureTile(orte) {
    const c = (orte && orte.sportplaetze) || [];
    if (!c.length) return "";
    const n = (k) => c.filter((x) => x.sport.includes(k)).length;
    return `<section class="tile" id="t-freizeit">
      <div class="tile-head">${sq("sport")}<h2><a href="#sport" data-goto="courts">Sport & Freizeit</a></h2></div>
      <div class="tile-body">
        <p class="tile-lead">${c.length} Anlagen online buchbar</p>
        <p class="tile-sub">Tennis ${n("tennis")}, Padel ${n("padel")}: Villach, Annenheim, Faaker See</p>
        <div class="ql-list"><a class="act" href="#sport" data-goto="courts" data-sport="tennis">Tennis</a><a class="act" href="#sport" data-goto="courts" data-sport="padel">Padel</a><a class="act" href="#sport" data-goto="freizeit">Eis, Baden, Berg</a></div>
      </div>
    </section>`;
  }

  // Produkte von hier: Hersteller aus Villach und Umgebung (orte.json → produkte)
  const PKAT = { kaffee: "Kaffee", getraenke: "Bier, Wein & Säfte", fleisch: "Fleisch & Wurst", suess: "Süßes", handwerk: "Handwerk", abhof: "Ab Hof" };
  const webUrl = (u) => /^https?:\/\//.test(u || "") ? u : "";
  function productsTile(orte) {
    const c = (orte && orte.produkte) || [];
    if (!c.length) return "";
    return `<section class="tile" id="t-produkte">
      <div class="tile-head">${sq("produkte")}<h2><a href="#produkte">Produkte von hier</a></h2></div>
      <div class="tile-body">
        <p class="tile-lead">${c.length} Hersteller aus Villach und Umgebung</p>
        <div class="ql-list">${Object.entries(PKAT).map(([k, l]) => `<a class="act" href="#produkte" data-pkat="${k}">${esc(l)}</a>`).join("")}</div>
      </div>
    </section>`;
  }
  let prodKat = "";
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-pkat]"); if (!b) return;
    prodKat = b.dataset.pkat; if (loaded.produkte) renderProdukte();
  });
  async function renderProdukte() {
    const orte = await load("orte"), all = (orte && orte.produkte) || [];
    setSub("produkte", `${all.length} Betriebe aus Villach und Umgebung`);
    $("#prod-kat").innerHTML = [["", "Alle"], ...Object.entries(PKAT)].map(([k, l]) =>
      `<button class="chip${k === prodKat ? " on" : ""}" data-pkat="${k}" aria-pressed="${k === prodKat}">${esc(l)}</button>`).join("");
    const row = (x) => zeile(null, esc(x.name), `${esc(x.info)}<br>${esc(x.address)}`, { acts: (x.phone ? act("anruf", "Anrufen", telNr(x.phone)) : "") +
      (webUrl(x.url) ? act("web", /villach\.at\/abhof/.test(x.url) ? "Ab-Hof-Seite der Stadt" : "Website", x.url) : "") + act("karte", "Karte", "#karte", { attr: ` data-map="${esc(x.name)}"` }) });
    $("#prod").innerHTML = Object.entries(PKAT).filter(([k]) => !prodKat || k === prodKat).map(([k, l]) => {
      const list = all.filter((x) => x.kat === k).sort((a, b) => a.name.localeCompare(b.name, "de"));
      return list.length ? karte(esc(l), liste(list.map(row))) : "";
    }).join("") || `<p class="empty">Derzeit keine Einträge.</p>`;
  }
  $("#prod").addEventListener("click", (e) => { const m = e.target.closest("[data-map]"); if (m) mapFocus = m.dataset.map; });

  // Floorball (VSV Unihockey): nächste Spiele von Herren und Damen, nach Termin
  const floorballNext = (f) => ((f && f.teams) || []).flatMap((t) => (t.upcoming || []).map((g) => ({ ...g, team: t.name })))
    .filter((g) => new Date(g.start).getTime() > nowMs() - 9e6).sort((a, b) => a.start.localeCompare(b.start));

  // Computer: links die Inhalte in fester Reihenfolge, rechts die Service-Kacheln nach Relevanz. Am Handy bleibt eine Spalte.
  const WIDE = window.matchMedia("(min-width: 760px)");
  const SIDE = ["apotheke", "arzt", "verkehr", "sprit"];
  const LEFT = [["alert"], ["floorball"], ["sport", "events"], ["mittag"], ["wochenende"], ["news"], ["kino"], ["produkte", "freizeit"], ["gschichten"]];
  WIDE.addEventListener("change", () => { if (loaded.start) renderStart(); });
  function layoutTiles(tiles, lunchTime) {
    const sorted = tiles.slice().sort((a, b) => b.p - a.p || a.i - b.i).map((t) => ({ html: t.html, id: (t.html.match(/id="t-([a-z]+)"/) || [])[1] }));
    if (!WIDE.matches) return sorted.map((t) => t.html).join("");
    const by = new Map(sorted.map((t) => [t.id, t.html]));
    const rows = lunchTime ? [["alert"], ["mittag"], ...LEFT.filter((r) => r[0] !== "alert" && r[0] !== "mittag")] : LEFT;
    const known = new Set([...rows.flat(), ...SIDE, "warnung"]);
    const all = [...rows, ...sorted.filter((t) => !known.has(t.id)).map((t) => [t.id])];
    const left = all.map((r) => r.filter((id) => by.has(id))).filter((r) => r.length)
      .map((r) => `<div class="dash-row${r.length > 1 ? " two" : ""}">${r.map((id) => by.get(id)).join("")}</div>`).join("");
    return (by.get("warnung") || "") + `<div class="dash-main">${left}</div><div class="dash-side">${sorted.filter((t) => SIDE.includes(t.id)).map((t) => t.html).join("")}</div>`;
  }

  // Rechte Spalte deutlich kürzer? Dann wandern „Sport & Freizeit“ und „Produkte von hier“ dorthin
  function balanceColumns() {
    const main = $("#dash .dash-main"), side = $("#dash .dash-side");
    if (!main || !side) return;
    ["freizeit", "produkte"].forEach((id) => {
      const t = $("#t-" + id), row = t && t.closest(".dash-row");
      if (!row) return;
      const low = side.lastElementChild, gap = main.offsetHeight - (low ? low.offsetTop + low.offsetHeight - side.offsetTop : 0);
      if (gap < 190) return;
      side.append(t);
      row.classList.remove("two");
      if (!row.children.length) row.remove();
    });
  }

  async function renderStart() {
    const [mn, ev, ki, sp, tr, nw, gs, wx, ap, fu, wn, nd, orte, yt] = await Promise.all(["menus", "events", "kino", "sport", "traffic", "news", "geschichten", "weather", "apotheke", "sprit", "warnungen", "notdienst", "orte", "youtube"].map(load));
    drawWeather(wx);
    // Reihenfolge nach Tageszeit und Relevanz: höhere Zahl = weiter oben
    const hm = nowHM(), dow = new Date(TODAY + "T12:00:00").getDay();
    const offDay = dow === 0 || isHoliday(TODAY);
    const lunchTime = !offDay && dow !== 6 && hm >= "10:00" && hm < "14:00";
    const evening = hm >= "17:00", night = hm >= "20:00" || hm < "07:00";
    const tiles = [];
    const add = (p, html) => { if (html) tiles.push({ p, html, i: tiles.length }); };

    // Amtliche Wetterwarnungen – nur sichtbar, wenn es welche gibt
    const warn = warningTile(wn);
    add(100, warn);

    // Mittag: heute, sonst nächster Werktag aus der Vorschau
    if (mn) {
      const days = [{ date: mn.date, restaurants: mn.restaurants }, ...(mn.next_days || [])].filter((d) => d.date >= TODAY);
      const day = days.find((d) => d.date === TODAY && d.restaurants.some((r) => r.status === "menu")) || days.find((d) => d.restaurants.some((r) => r.status === "menu"));
      if (day) {
        const favs = store.get("favs", []);
        const open = day.restaurants.filter((r) => r.status === "menu")
          .sort((a, b) => (favs.includes(b.name.toLowerCase()) - favs.includes(a.name.toLowerCase())));
        const label = day.date === TODAY ? "heute" : dayName(day.date);
        const hits = open.flatMap((r) => alertHits(r).map((d) => ({ r, d })));
        if (hits.length) {
          add(lunchTime ? 91 : 62, tile("alert", ["mittag", "glocke"], `Dein Gericht ${label}`, "mittag",
            liste(hits.slice(0, 6).map(({ r, d }) => zeile(d.price ? euroPreis(d.price) : "", esc(kurzName(d)), esc(r.name)))),
            hits.length > 6 ? `Alle ${hits.length} Treffer` : "Zu den Menüs"));
        }
        add(lunchTime ? 90 : hm < "10:00" && !offDay ? 70 : 15, tile("mittag", "mittag", `Menü ${label}`, "mittag",
          liste(open.slice(0, 8).map((r) => {
             const ds = r.dishes || [];
             const starter = (x) => /vorspeise|suppe|salat|dessert|nachspeise|nachtisch/i.test(x.label || "") ||
               /^(tages)?suppe|^(menü)?salat|^suppe oder/i.test(((x.lines || [])[0] || "").trim());
             const d = ds.find((x) => !starter(x)) || ds[0], preis = (d && d.price) || r.menu_price;
             const line = kurzName(d);
             return zeile(preis ? euroPreis(preis) : "", esc(line || ""), `${favs.includes(r.name.toLowerCase()) ? ic("stern-voll").replace('class="ic"', 'class="ic" style="display:inline;width:15px;height:15px;vertical-align:-2px"') + " " : ""}${esc(r.name)}`);
           }), "menu-mini") + staleNote(mn, 30), open.length === 1 ? "Zum Menü" : `Alle ${open.length} Menüs`));
      } else {
        add(lunchTime ? 60 : 12, tile("mittag", "mittag", "Menü", "mittag", `<p class="tile-sub">${offDay ? "Sonn- oder Feiertag – die meisten Lokale haben kein Mittagsmenü." : "Heute noch keine Menüs – sie werden ab ca. 9 Uhr geladen."}</p>`, "Zu den Menüs"));
      }
    }

    // Apotheken-Bereitschaft: Dienst eines Tages läuft bis 8 Uhr am Folgetag
    const apo = pharmacyTile(ap);
    add(night || offDay ? 85 : evening || dow === 6 ? 66 : 35, apo);

    // Ärztlicher Wochenend- und Feiertagsdienst – nur rund um Wochenende/Feiertag
    const doc = doctorTile(nd);
    add(offDay || dow === 6 ? 80 : 50, doc);

    // Spritpreise (E-Control): günstigste Tankstellen für Diesel und Super
    const fuel = fuelTile(fu);
    add(hm < "09:00" || (hm >= "15:00" && hm < "19:00") ? 45 : 25, fuel);

    // Events heute
    if (ev) {
      const today = (ev.data.upcoming || []).filter((e) => e.date === TODAY && !expired(e.date, e.time, e.end_time));
      const later = (ev.data.upcoming || []).filter((e) => e.date > TODAY);
      // heute nur noch wenig: mit den Terminen von morgen auffüllen
      const next = !today.length ? later.slice(0, 4) : today.length < 3 ? today.concat(later.filter((e) => e.date === addDays(TODAY, 1)).slice(0, 4 - today.length)) : today;
      add(today.length ? (evening ? 75 : hm >= "14:00" ? 68 : 52) : 30, tile("events", "events", !today.length ? "Demnächst" : next.length > today.length ? "Heute und morgen" : "Heute in Villach", "events",
        (next.length ? liste(next.slice(0, 5).map(terminZeile)) : `<p class="tile-sub">Keine Veranstaltungen gefunden.</p>`) + staleNote(ev, 36), `Alle ${(ev.data.upcoming || []).length} Termine`));
    }
    if (dow !== 6 || ((ev && ev.data.upcoming) || []).filter((e) => e.date === TODAY && !expired(e.date, e.time, e.end_time)).length >= 3) add(58, weekendTile(ev));   // sonst steht morgen schon bei „Heute und morgen“


    // Verkehr
    if (tr) {
      const items = trafficItems(tr.data);
      const cur = items.filter((t) => t.section === "Aktuelle Störungen");
      const rush = !offDay && ((hm >= "06:00" && hm < "09:00") || (hm >= "15:00" && hm < "18:30"));
      const trafficPrio = cur.length ? (rush ? 88 : 64) : rush ? 55 : 32;
      add(trafficPrio, tile("verkehr", "verkehr", "Verkehr", "verkehr",
        (cur.length
          ? `<p class="tile-lead loss">${cur.length} aktuelle Störung${cur.length > 1 ? "en" : ""}</p>${liste(cur.slice(0, 2).map((x) => zeile(null, esc(x.title || x.section), esc(x.text), { kurz: true })))}`
          : `<p class="tile-lead win">Keine aktuellen Störungen</p>`) +
        `<p class="tile-sub">${items.length - cur.length} Baustellen und Hinweise im Raum Villach</p>` + staleNote(tr, 9), "Alle Meldungen"));
    }

    // VSV
    if (sp && sp.data.vsv) {
      const v = sp.data.vsv, g = (v.upcoming || [])[0] || v.next_home, last = v.last_game;
      const row = (sp.data.table || []).find((r) => r.short === (sp.data.team || "VSV"));
      const gameToday = !!(g && g.start && g.start.slice(0, 10) === TODAY);
      const fb = floorballNext(sp.data.floorball);
      const fbToday = fb.filter((x) => x.start.slice(0, 10) === TODAY);
      add(fbToday.length ? 86 : 0, fbToday.length ? tile("floorball", ["sport", "sport"], "Floorball heute", "sport",
        liste(fbToday.map((x) => spielZeile(x, "VSV " + x.team, { knapp: true }))), "Spiele und Tabellen") : "");
      add(gameToday ? (hm < "22:30" ? 87 : 40) : g && g.start && g.start.slice(0, 10) === addDays(TODAY, 1) ? 48 : 34, tile("sport", "sport", gameToday ? "VSV spielt heute" : "VSV", "sport",
        liste((v.upcoming && v.upcoming.length ? v.upcoming.slice(0, 2) : g ? [g] : []).map((x) => spielZeile(x, "VSV", { knapp: x.start.slice(0, 10) !== TODAY }))
          .concat(fb.length && !fbToday.length ? [spielZeile(fb[0], "VSV " + fb[0].team, { knapp: true, zusatz: "Floorball" })] : [])) +
        `<p class="tile-sub">${row ? `Tabelle: Platz ${row.pos}, ${row.pts} Punkte` : ""}${last ? `${row ? ". " : ""}Zuletzt ${esc(last.score)} ${vs(last)}` : ""}</p>` + staleNote(sp, 30), "Sport und Tabelle"));
    }

    // Kino: nächste Vorstellungen ab jetzt
    if (ki) {
      const rest = [];
      (ki.data.shows || []).filter((x) => x.date === TODAY).forEach((x) => x.times.forEach((t) => { if (!expired(x.date, t.t)) rest.push({ t: t.t, title: x.title, cinema: x.cinema }); }));
      rest.sort((a, b) => a.t.localeCompare(b.t));
      const tomorrow = [];     // heute alles vorbei: Programm von morgen
      if (!rest.length) (ki.data.shows || []).filter((x) => x.date === addDays(TODAY, 1)).forEach((x) => { if (x.times.length) tomorrow.push({ t: x.times[0].t, title: x.title, cinema: x.cinema }); });
      tomorrow.sort((a, b) => a.t.localeCompare(b.t));
      const shows = rest.length ? rest : tomorrow;
      add(rest.length ? (hm >= "16:00" ? 60 : 22) : 8, tile("kino", "kino", rest.length || !tomorrow.length ? "Heute im Kino" : "Morgen im Kino", "kino",
        shows.length ? liste(shows.slice(0, 5).map((x) => zeile(esc(x.t), esc(x.title), esc(x.cinema.replace(/ Villach$/, "")))))
          : `<p class="tile-sub">Heute keine Vorstellungen mehr.</p>`, "Ganzes Programm"));
    }

    // News
    if (nw) {
      const items = await nonSport((Array.isArray(nw.data) ? nw.data : nw.data.items) || []);
      add(hm < "10:00" ? 72 : 46, tile("news", "news", "News", "news", liste(items.slice(0, 5).map(newsZeile)) + staleNote(nw, 12), "Alle News"));
    }

    // Drau G'schichten
    const film = [...((gs && gs.stories) || []), ...((yt && yt.data) || [])].sort((a, b) => (b.date || "").localeCompare(a.date || ""))[0];
    if (film) {
      add(10, tile("gschichten", "gschichten", "Drau G'schichten", "gschichten", liste([filmZeile(film)]), "Alle Geschichten"));
    }
    add(20, leisureTile(orte));
    add(19, productsTile(orte));
    const vsvTickets = sp && sp.data.vsv && sp.data.vsv.next_home && sp.data.vsv.next_home.tickets;
    $("#dash").innerHTML = layoutTiles(tiles, lunchTime) + quickTile(vsvTickets);
    balanceColumns();
  }

  const dutiesOf = (ap) => (ap && (Array.isArray(ap.data) ? ap.data : (ap.data || {}).duties)) || [];   // altes und neues Format
  function pharmacyTile(ap) {
    const list = dutiesOf(ap);
    if (!list.length) return "";
    const early = nowHM() < "08:00";
    const dutyDay = early ? addDays(TODAY, -1) : TODAY;
    const cur = list.find((x) => x.date === dutyDay);
    if (!cur) return "";
    const dow = new Date(dutyDay + "T12:00:00").getDay();
    const from = dow === 0 || isHoliday(dutyDay) ? "8" : dow === 6 ? "12" : "18";
    const when = early ? "noch bis 8 Uhr früh"
      : `Bereitschaft ab ${from} Uhr bis morgen 8 Uhr`;
    const next = list.filter((x) => x.date > dutyDay).slice(0, 3)
      .map((x) => zeile(fmtDate(x.date, { weekday: "short", day: "numeric", month: "numeric" }).replace(".,", ""), esc(x.name), esc((x.address || "").replace(/, 95\d\d Villach$/, ""))));
    const row = (x) => zeile(null, esc(x.name), `${esc(x.address || "")}<br>${when}`, { acts: (x.phone ? act("anruf", "Anrufen", telNr(x.phone), { attr: ` title="${esc(x.phone)}"` }) : "") +
      act("karte", "Karte", `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(x.name + ", " + (x.address || "Villach"))}`) });
    return tile("apotheke", ["dienst", "dienst"], "Apotheke im Dienst", "", liste([row(cur)].concat(cur.also ? [row(cur.also)] : [])) +
      (cur.differs && cur.source !== "reihenfolge" ? `<p class="stale" role="note">Die Quellen sind heute uneinig. Bitte unter 1455 nachfragen.</p>` : "") +
      (next.length ? `<details class="extras"><summary>Apotheken der nächsten Tage</summary>${liste(next)}</details>` : "") +
      `<p class="tile-sub small">${cur.source === "reihenfolge" ? "Laut Nachtdienstkalender berechnet, Tagesquelle nicht erreichbar. " : ""}Angaben ohne Gewähr. Apothekenruf <a href="tel:1455">1455</a>,
          <a href="https://www.apothekerkammer.at" target="_blank" rel="noopener">Apothekerkammer</a>.
          Quelle: <a href="https://www.perauapotheke.at/apothekenbereitschaft" target="_blank" rel="noopener">Bereitschaftskalender</a></p>`);
  }

  // Wetterwarnungen (GeoSphere Austria): laufende und angekündigte, höchste Stufe bestimmt die Farbe
  function warningTile(wn) {
    const nowIso = new Date().toISOString();
    const list = ((wn && wn.data && wn.data.warnings) || []).filter((w) => !w.end || new Date(w.end).toISOString() > nowIso);
    if (!list.length) return "";
    const t = (iso) => {
      const d = new Date(iso), day = iso.slice(0, 10);
      const dd = day === TODAY ? "heute" : day === addDays(TODAY, 1) ? "morgen" : fmtDate(day, { weekday: "short", day: "numeric", month: "numeric" });
      return `${dd} ${d.toLocaleTimeString("de-AT", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Vienna" })}`;
    };
    const top = Math.max(...list.map((w) => w.level || 1));
    const color = ["gelb", "gelb", "orange", "rot"][top] || "gelb";
    const rows = list.map((w) => {
      const active = !w.start || new Date(w.start).toISOString() <= nowIso;
      const more = [w.impacts && `<p><b>Mögliche Auswirkungen:</b> ${esc(w.impacts)}</p>`, w.advice && `<p><b>Empfehlungen:</b> ${esc(w.advice)}</p>`].filter(Boolean).join("");
      return zeile(null, `${esc(w.type)}, Stufe ${esc(w.color || "gelb")}`, `${active ? "jetzt" : "ab " + t(w.start)}${w.end ? " bis " + t(w.end) : ""}`,
        { extra: w.text || more ? `<details><summary>Details</summary>${w.text ? `<p>${esc(w.text)}</p>` : ""}${more}</details>` : "" });
    });
    return `<section class="tile wide warn-tile w-${color}" id="t-warnung">
      <div class="tile-head">${ic("warnung")}<h2>Wetterwarnung für Villach</h2></div>
      <div class="tile-body">${liste(rows, "zwei")}
        <p class="tile-sub small">Datenquelle: <a href="https://data.hub.geosphere.at" target="_blank" rel="noopener">GeoSphere Austria - https://data.hub.geosphere.at</a>, <a href="https://creativecommons.org/licenses/by/4.0/deed.de" target="_blank" rel="noopener">CC BY 4.0</a></p>
      </div>
    </section>`;
  }

  // Ärztlicher Bereitschaftsdienst (Ärztekammer Kärnten): heute oder in den nächsten 2 Tagen
  function doctorTile(nd) {
    const days = ((nd && nd.data && nd.data.days) || []).filter((d) => d.date >= TODAY);
    const now = nowHM();
    const shown = days.filter((d) => d.date <= addDays(TODAY, 2))
      .filter((d) => d.date > TODAY || d.doctors.some((x) => now < String(x.to).padStart(2, "0") + ":00"))
      .slice(0, 2);
    if (!shown.length) return "";
    const label = (date) => date === TODAY ? "Heute" : date === addDays(TODAY, 1) ? "Morgen" : fmtDate(date, { weekday: "long" });
    const block = (d) => `<p class="tile-lead">${label(d.date)}, ${fmtDate(d.date, { day: "numeric", month: "numeric" })}</p>` + liste(d.doctors.map((x) => x.name
      ? zeile(`${x.from}–${x.to} Uhr`, esc(x.name), esc(x.area), { acts: x.phone ? act("anruf", "Anrufen", telNr(x.phone), { attr: ` title="${esc(x.phone)}"` }) : "" })
      : zeile("141", esc(x.area), `Nicht besetzt, bitte <a href="tel:141">141</a> anrufen`)));
    return tile("arzt", ["dienst", "arzt"], "Ärztlicher Wochenenddienst", "", shown.map(block).join("") +
      `<p class="tile-sub small">Ärztenotdienst <a href="tel:141">141</a>, Gesundheitsberatung <a href="tel:1450">1450</a>, Notruf <a href="tel:144">144</a>.
          Angaben ohne Gewähr. Quelle: <a href="https://www.aekktn.at/taetigkeit/bereitschaftsdienst/diensteinteilung" target="_blank" rel="noopener">Ärztekammer für Kärnten</a></p>`);
  }

  // Spritpreise: je Sorte die günstigsten Tankstellen, mit „jetzt offen“ nach den Öffnungszeiten
  function stationOpen(s) {
    const day = ["SO", "MO", "DI", "MI", "DO", "FR", "SA"][new Date(TODAY + "T12:00:00").getDay()];
    const h = (s.hours || {})[day];
    if (!h || !h[0] || !h[1]) return null;               // unbekannt
    const [from, to] = h, now = nowHM();
    if (from === to) return from === "00:00" && to === "00:00" ? false : true;
    return to > from ? now >= from && now < to : now >= from || now < to;
  }
  function fuelTile(fu, n = 3, id = "sprit") {
    const d = fu && fu.data;
    if (!d || !(d.DIE || []).length && !(d.SUP || []).length) return "";
    const euro = (p) => p.toFixed(3).replace(".", ",") + " €";
    const col = (key, label) => {
      const list = d[key] || [];
      if (!list.length) return "";
      const rows = list.slice(0, n).map((s) => {
        const op = stationOpen(s);
        const maps = `https://www.google.com/maps/search/?api=1&query=${s.lat},${s.lon}`;
        const name = /stadt villach$/i.test(s.name) ? s.name : s.name.replace(/ villach$/i, "");
        return `<li class="z${op === false ? " closed" : ""}"><div class="z-l">${euro(s.price)}${op === false ? " <small>jetzt zu</small>" : ""}</div>
          <h4 class="z-t"><a href="${maps}" target="_blank" rel="noopener" title="${esc(s.name)}">${esc(name)}</a></h4>
          <div class="z-s">${esc(s.address.replace(/, 95\d\d Villach$/i, "").replace(/([ -])Straße(?= )/, "$1Str."))}</div></li>`;
      }).join("");
      return `<div class="fuel-col"><p class="tile-lead">${label}</p><ul class="zl">${rows}</ul></div>`;
    };
    const at = fu.updated ? new Date(fu.updated).toLocaleTimeString("de-AT", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Vienna" }) : "";
    return tile(id, ["verkehr", "sprit"], "Günstig tanken", "", `<div class="fuel-cols">${col("DIE", "Diesel")}${col("SUP", "Super 95")}</div>
        <p class="tile-sub small">${at ? `Stand ${at} Uhr, ` : ""}ohne Gewähr. Quelle:
          <a href="https://www.spritpreisrechner.at" target="_blank" rel="noopener">E-Control Spritpreisrechner</a></p>`);
  }

  // ------------------------------------------------------------------ Mittag
  const hostOf = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return u; } };
  let menus = null;        // Rohdaten aus menus.json
  let menuDays = [];        // [{date, restaurants}] ab heute
  let menuDay = null;       // gewählter Tag
  const dayRestaurants = () => (menuDays.find((d) => d.date === menuDay) || { restaurants: [] }).restaurants;
  const favs = new Set(store.get("favs", []));
  const filters = new Set();
  let here = null;
  let offen = false;        // Ansicht „Jetzt geöffnet“ (alle Lokale) statt Mittagsmenüs

  const priceNum = (p) => (p ? parseFloat(p.replace(",", ".")) : null);
  const minPrice = (r) => {
    const ps = [priceNum(r.menu_price), ...r.dishes.map((d) => priceNum(d.price))].filter((x) => x && x > 4);
    return ps.length ? Math.min(...ps) : null;
  };
  const km = (a, b) => {
    const R = 6371, rad = Math.PI / 180;
    const dLa = (b[0] - a[0]) * rad, dLo = (b[1] - a[1]) * rad;
    const h = Math.sin(dLa / 2) ** 2 + Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin(dLo / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  };
  const keyOf = (r) => r.name.toLowerCase();
  // Vegetarisch automatisch erkennen: ausdrücklich markiert ODER kein Fleisch-/Fischwort im Gericht.
  // Suppen & Vorspeisen zählen nicht – ein Lokal gilt als „vegetarisch möglich“, wenn ein Hauptgericht passt.
  const NO_DISH = /brunch|\bbuffet\b|frühstück|überraschung/i;      // kein einzelnes Gericht: keine Aussage möglich
  const VEG_YES = /vegetar|vegan|veggie|fleischlos/i;
  const MEAT = /fleisch|schnitzel|h[uü]hn|hendl|chicken|pute|truthahn|rind|beef|schwein|pork|kalb|\blamm|speck|schinken|prosciutto|wurst|würst|salami|braten|gulasch|gulyas|leber|faschiert|[cć]evap|burger|bolognese|carbonara|rag[uù]|ragout|fisch|lachs|forelle|dorsch|zander|thunfisch|tuna|garnel|shrimp|scampi|calamar|tintenfisch|muschel|scholle|rotbarsch|saibling|sardell|sardin|\bente\b|enten|\bgans|gänse|wildschwein|wildbret|hirsch|\breh|kotelett|cordon|geschnetzel|stelze|ripperl|spare ?rib|polpett|matrosen|frankfurter|krainer|leberkäse|kebab|döner|gyros|steak|medaillon|grammel|selch|kassler|lungenbraten|tafelspitz|backhendl|nuggets|bacon|pancetta|chorizo|krabben|hummer|oktopus|meeresfr|gröstl|köttbullar|gefüllte paprika|paprika gefüllt|lasagne(?!.*(gemüse|spinat|kürbis|vegetar|veggie))|moussaka|chili con|tacos|kebap|cevapcici|hascheé|haschee|fleckerl(?!.*(kraut|vegetar))/i;
  const isStarter = (d) => /vorspeise|suppe|salat|dessert|nachspeise|nachtisch/i.test(d.label || "") ||
    /^(tages)?suppe|suppe$|^(menü)?salat|^suppe oder|^dessert/i.test(((d.lines || [])[0] || "").trim()) ||
    /suppe|salat/i.test(((d.lines || [])[0] || "").split(/\s+mit\s+/i)[0]);   // „Lauch-Cremesuppe oder Salat“, aber nicht „Knödel mit Salat“
  const isVeg = (d) => {
    const t = `${d.label || ""} ${(d.lines || []).join(" ")}`;
    return VEG_YES.test(t) || (!MEAT.test(t) && !NO_DISH.test(t));
  };
  const vegMains = (r) => r.dishes.filter((d) => !isStarter(d) && isVeg(d));
  const PRICE_STEPS = [null, 10, 12, 15];
  let priceMax = null;
  const hl = (text, q) => {
    const t = esc(text);
    if (!q) return t;
    return t.replace(new RegExp(`(${q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "ig"), "<mark>$1</mark>");
  };

  const footLink = (r) => {
    const u = r.website || r.source_url;
    return u ? act("web", r.website ? "Website" : "Menü online", u, { attr: ` title="${esc(hostOf(u))}"` }) : "";
  };

  const favBtn = (r) => { const on = favs.has(keyOf(r)); return `<button class="fav${on ? " on" : ""}" data-fav="${esc(keyOf(r))}" aria-label="Favorit" aria-pressed="${on}">${ic(on ? "stern-voll" : "stern")}</button>`; };
  function menuCard(r, q) {
    const maps = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(r.name + ", " + (r.address || r.town + " Villach"))}`;
    const dist = here && r.lat ? `, ${km(here, [r.lat, r.lon]).toFixed(1).replace(".", ",")} km` : "";
    const mitPreis = [...r.dishes, ...extrasOf(r)].some((d) => d.price);      // ohne Preise: keine leere linke Spalte
    const dishLi = (d, label = d.label) => {
      const [first, ...rest] = d.lines;
      const veg = !isStarter(d) && isVeg(d) ? `<span class="veg" title="vermutlich vegetarisch (automatisch erkannt)">${ic("blatt")}</span>` : "";
      const hit = dishHit(d);
      return zeile(mitPreis ? (d.price ? euroPreis(d.price) : "") : null, `${label ? `<span class="lbl">${esc(label)}</span>` : ""}${hit ? `<span title="Mein Gericht">${ic("glocke")}</span>` : ""}${veg}${hl(first, q)}`,
        rest.length ? hl(rest.join(", "), q) : "", { cls: hit ? "hit" : "" });
    };
    const dishes = r.dishes.map((d) => dishLi(d)).join("");
    // Zusatzgerichte eingeklappt anhängen; offen, wenn „Mein Gericht“ oder die Suche darin etwas findet
    const ex = extrasOf(r);
    const exOpen = ex.some(dishHit) || (q && ex.some((d) => d.lines.join(" ").toLowerCase().includes(q.toLowerCase())));
    const extras = ex.length ? `<details class="extras"${exOpen ? " open" : ""}>
        <summary>${ex.length} ${esc(r.extras.title || "weitere Tagesgerichte")}</summary>
        <ul class="zl">${ex.map((d, i) => dishLi(d, d.label !== (ex[i - 1] || {}).label ? d.label : null)).join("")}</ul>
      </details>` : "";
    // Herkunft: aus einem Bild gelesen bzw. zuletzt gelesener Stand – führt zum Original
    const src = [r.ocr ? "Aus Bild" : "", r.kept ? `Stand ${fmtTime(r.kept)} Uhr` : ""].filter(Boolean).join(" · ");
    const why = [r.ocr ? "Aus einem Bild der Karte automatisch gelesen – Tippfehler möglich." : "", r.kept ? "Die Website war beim letzten Abruf nicht erreichbar – gezeigt wird der zuletzt gelesene Stand." : "", "Tippen öffnet das Original."].filter(Boolean).join(" ");
    const source = src ? `<a class="src" href="${esc(r.source_url)}" target="_blank" rel="noopener" title="${esc(why)}">${esc(src)}</a>` : "";
    return `<article class="karte">
      <div class="head"><div><h3>${hl(r.name, q)}</h3>
        <div class="where"><a href="${maps}" target="_blank" rel="noopener">${esc((r.address || r.town).replace(/,? 9500 Villach$/, ""))}</a>${dist}</div>${kuecheVon(r).length ? `<div class="where">${hl(kuecheVon(r).join(", "), q)}</div>` : ""}</div>
        ${r.menu_price ? `<span class="menu-price" title="Menüpreis">${euroPreis(r.menu_price)}</span>` : ""}${favBtn(r)}</div>
      <ul class="zl dishes">${dishes}</ul>${extras}
      <div class="acts foot">${footLink(r)}${r.lat ? act("karte", "Karte", "#karte", { attr: ` data-map="${esc(r.name)}"` }) : ""}${(r.links || []).filter((l) => /^https:\/\//.test(l.url)).map((l) => act("chat", /whatsapp/i.test(l.url) ? "WhatsApp" : l.label, l.url, { attr: ` title="${esc(l.label)}"` })).join("")}${source}</div>
    </article>`;
  }

  let offOpen = false;      // Lokale ohne Menü: standardmäßig eingeklappt
  const toggleOff = (jump) => {
    offOpen = !$("#closed-wrap").open;
    $("#closed-wrap").open = offOpen;
    const b = $("#off-toggle");
    if (b) { b.textContent = offOpen ? "ausblenden" : "anzeigen"; b.setAttribute("aria-expanded", offOpen); }
    if (jump && offOpen) $("#closed-wrap").scrollIntoView({ behavior: "smooth", block: "start" });
  };
  $("#closed-label").addEventListener("click", (e) => { e.preventDefault(); toggleOff(false); });
  $("#menu-count").addEventListener("click", (e) => { if (e.target.closest("#off-toggle")) toggleOff(true); });

  // ---- Jetzt geöffnet: alle Lokale aus gastro.json (OpenStreetMap + geprüfte Ergänzungen)
  const LOKAL = { restaurant: "Restaurant", cafe: "Café", imbiss: "Imbiss", bar: "Bar", eis: "Eis" };
  const LOKAL_FILTER = [["", "Alle"], ["restaurant", "Restaurants"], ["cafe", "Cafés"], ["imbiss", "Imbiss"], ["bar", "Bars"], ["eis", "Eis"]];
  // Küche: Kategorien aus gastro.json, auch für die Lokale mit Menü; mehrere wählbar (eine davon muss passen)
  let kuecheNach = {};
  const kuechen = new Set();
  const kuecheVon = (r) => r.kueche || kuecheNach[r.name] || [];
  const kuecheOk = (r) => !kuechen.size || kuecheVon(r).some((k) => kuechen.has(k));
  function drawKueche(lokale) {
    const n = {};
    lokale.forEach((r) => kuecheVon(r).forEach((k) => { n[k] = (n[k] || 0) + 1; }));
    kuechen.forEach((k) => { n[k] = n[k] || 0; });                                          // Gewähltes bleibt sichtbar
    const l = Object.keys(n).sort((a, b) => n[b] - n[a] || a.localeCompare(b, "de")), x = $("#kueche").scrollLeft;
    $("#kueche").hidden = l.length < 2;
    $("#kueche").innerHTML = l.map((k, i) => `<button type="button" class="chip${kuechen.has(k) ? " on" : i > 6 ? " mehr" : ""}" data-kueche="${esc(k)}" aria-pressed="${kuechen.has(k)}">${esc(k)} <small>${n[k]}</small></button>`).join("") + (l.length > 8 ? `<button type="button" class="chip weitere" aria-expanded="${$("#kueche").classList.contains("alle")}">${$("#kueche").classList.contains("alle") ? "Weniger" : "Mehr Küchen"}</button>` : "");      // am Computer zuerst nur die häufigsten, am Handy wischen
    $("#kueche").scrollLeft = x;
  }
  $("#kueche").addEventListener("click", (e) => {
    if (e.target.closest(".weitere")) { $("#kueche").classList.toggle("alle"); drawMenus(); $("#kueche .weitere").focus({ preventScroll: true }); return; }
    const b = e.target.closest("[data-kueche]"); if (!b) return;
    const k = b.dataset.kueche;
    kuechen.has(k) ? kuechen.delete(k) : kuechen.add(k);
    drawMenus();
    $(`#kueche [data-kueche="${CSS.escape(k)}"]`)?.focus({ preventScroll: true });
  });
  let gastro = null, lokalArt = "", offenGewuenscht = false;
  const uhr = (m) => m === 1440 ? "24:00" : `${pad(Math.floor(m / 60) % 24)}:${pad(m % 60)}`;
  // Zeiten eines Lokals am Tag iso: [[von, bis], …] in Minuten ab Mitternacht; undefined = nicht bekannt
  const zeitenAm = (x, iso) => x.zeiten && x.zeiten[Math.round((Date.parse(iso) - Date.parse(gastro.ab)) / 864e5)];
  function lokalStatus(x) {
    const heute = zeitenAm(x, TODAY), vortag = zeitenAm(x, addDays(TODAY, -1)) || [], m = +nowHM().slice(0, 2) * 60 + +nowHM().slice(3, 5);
    if (!heute) return { art: "unbekannt" };
    const jetzt = heute.find(([a, b]) => a <= m && m < b) || vortag.map(([a, b]) => [a - 1440, b - 1440]).find(([, b]) => m < b);
    if (jetzt) return jetzt[0] === 0 && jetzt[1] === 1440 ? { art: "offen", text: "24 Std.", rest: 999 } : { art: "offen", text: `bis ${uhr(jetzt[1])}`, rest: jetzt[1] - m };
    const spaeter = heute.find(([a]) => a > m);
    if (spaeter) return { art: "spaeter", text: `ab ${uhr(spaeter[0])}`, ab: spaeter[0] };
    for (let i = 1; i < 8; i++) {
      const t = zeitenAm(x, addDays(TODAY, i));
      if (t && t.length) return { art: "zu", text: `${fmtDate(addDays(TODAY, i), { weekday: "short" }).replace(".", "")} ${uhr(t[0][0])}` };
    }
    return { art: "zu", text: "" };
  }
  const lokaleSuche = (x, ql) => !ql || [x.name, x.address, LOKAL[x.art], ...kuecheVon(x)].join(" ").toLowerCase().includes(ql);
  function lokalZeile(x, st, q) {
    const dist = here && x.lat ? km(here, [x.lat, x.lon]) : null;
    const sub = [LOKAL[x.art], x.address, dist !== null ? (dist < 1 ? `${Math.round(dist * 100) * 10} m` : `${dist.toFixed(1).replace(".", ",")} km`) : ""].filter(Boolean);
    const hatMenu = x.menu && menuDays.some((d) => d.date === TODAY && d.restaurants.some((r) => r.name === x.menu && r.status === "menu"));
    const tags = [hatMenu && "Mittagsmenü", st.art === "offen" && st.rest <= 30 && `schließt in ${st.rest} Min.`, st.art === "offen" && x.feiertag_offen && isHoliday(TODAY) && "Feiertag: bitte nachfragen"].filter(Boolean);
    const woche = x.zeiten ? [0, 1, 2, 3, 4, 5, 6].map((i) => addDays(TODAY, i)).map((iso) => [iso, zeitenAm(x, iso)]).filter(([, t]) => t) : [];
    return `<li class="z${st.art === "unbekannt" ? " ohne" : ""}">${st.art === "unbekannt" ? "" : `<div class="z-l${st.art === "offen" ? " win" : ""}">${esc(st.text)}</div>`}<details class="z-b lokal" data-lokal="${esc(keyOf(x))}">
      <summary><h3 class="z-t">${favs.has(keyOf(x)) ? ic("stern-voll") : ""}${hl(x.name, q)}</h3><div class="z-s">${hl(sub.join(", "), q)}</div>${kuecheVon(x).length && !(x.art === "cafe" || x.art === "eis") || kuecheVon(x).length > 1 ? `<div class="z-s">${hl(kuecheVon(x).join(", "), q)}</div>` : ""}${tags.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}${x.hinweis ? `<div class="z-s">${esc(x.hinweis)}</div>` : ""}</summary>
      ${woche.length ? `<table class="zeiten"><tbody>${woche.map(([iso, t]) => `<tr${iso === TODAY ? ' class="heute"' : ""}><th scope="row">${iso === TODAY ? "Heute" : fmtDate(iso, { weekday: "long" })}</th><td>${t.length ? t.map(([a, b]) => b - a >= 1440 ? "rund um die Uhr" : `${uhr(a)}–${uhr(b)}`).join(", ") : "geschlossen"}${isHoliday(iso) ? " (Feiertag)" : ""}</td></tr>`).join("")}</tbody></table>` : ""}
      <div class="acts">${hatMenu ? `<button type="button" class="act haupt" data-menue="${esc(x.menu)}">${ic("mittag")}Mittagsmenü</button>` : ""}${x.phone ? act("anruf", "Anrufen", telNr(x.phone), { attr: ` title="${esc(x.phone)}"` }) : ""}${x.website ? act("web", "Website", x.website, { attr: ` title="${esc(hostOf(x.website))}"` }) : ""}${x.lat ? act("karte", "Karte", "#karte", { attr: ` data-map="${esc(x.name)}"` }) : ""}<button type="button" class="act" data-fav="${esc(keyOf(x))}" aria-pressed="${favs.has(keyOf(x))}">${ic(favs.has(keyOf(x)) ? "stern-voll" : "stern")}Favorit</button></div>
      ${x.geprueft ? `<p class="tile-sub small">Zeiten zuletzt geprüft: ${fmtDate(x.geprueft, { day: "numeric", month: "numeric", year: "numeric" })}</p>` : ""}</details></li>`;
  }
  const offenAnzahl = () => gastro ? gastro.lokale.filter((x) => lokalStatus(x).art === "offen").length : 0;
  function drawGastro() {
    const q = $("#q").value.trim(), ql = q.toLowerCase(), auf = new Set($$("#gastro details.lokal[open]").map((d) => d.dataset.lokal));
    const zu = new Set($$("#gastro details.gruppe").filter((d) => d.open).map((d) => d.dataset.gruppe));
    const all = gastro.lokale.map((x) => ({ x, st: lokalStatus(x) }));
    drawKueche(gastro.lokale.filter((x) => !lokalArt || x.art === lokalArt));
    const list = all.filter(({ x }) => kuecheOk(x) && (!lokalArt || x.art === lokalArt) && lokaleSuche(x, ql) && (!filters.has("fav") || favs.has(keyOf(x))));
    const weit = ({ x }) => x.lat ? km(here, [x.lat, x.lon]) : 99;
    list.sort((a, b) => (favs.has(keyOf(b.x)) - favs.has(keyOf(a.x))) || (here ? weit(a) - weit(b) : 0));      // sonst alphabetisch wie in der Datei
    const g = (art) => list.filter((e) => e.st.art === art), n = all.filter((e) => e.st.art === "offen").length, jetzt = g("offen");
    const zeilen = (l) => liste(l.map(({ x, st }) => lokalZeile(x, st, q)), "zwei");
    const gruppe = (art, titel, l = g(art)) => l.length ? `<details class="karte gruppe" data-gruppe="${art}"${zu.has(art) || (ql && !jetzt.length) ? " open" : ""}><summary>${titel} <span>${l.length}</span></summary>${zeilen(l)}</details>` : "";
    setSub("mittag", `${n} Lokale haben jetzt geöffnet`);
    $("#offen-zahl").textContent = n;
    $("#gastro-art").innerHTML = LOKAL_FILTER.map(([k, l]) => `<button class="chip${k === lokalArt ? " on" : ""}" data-art="${k}" aria-pressed="${k === lokalArt}">${l}</button>`).join("");
    $("#gastro").innerHTML = (jetzt.length ? karte(`Jetzt geöffnet <span>${jetzt.length}</span>`, zeilen(jetzt))
      : `<section class="karte"><p>${list.length ? "Von diesen Lokalen hat gerade keines geöffnet." : "Nichts gefunden – Filter lockern?"}</p></section>`) +
      gruppe("spaeter", "Öffnet heute noch", g("spaeter").sort((a, b) => a.st.ab - b.st.ab)) + gruppe("zu", "Geschlossen, nächste Öffnung") + gruppe("unbekannt", "Öffnungszeiten nicht bekannt");
    $$("#gastro details.lokal").forEach((d) => { if (auf.has(d.dataset.lokal)) d.open = true; });
  }
  function setOffen(an) {
    offen = an && !!gastro;
    $("#view-mittag").classList.toggle("modus-offen", offen);
    $$("#menu-days .chip").forEach((c) => { const on = offen ? "offen" in c.dataset : c.dataset.day === menuDay; c.classList.toggle("on", on); c.setAttribute("aria-selected", on); });
    drawMenus();
  }
  // Uhrzeit weiterlaufen lassen, solange die Ansicht offen ist und niemand ein Lokal aufgeklappt hat
  setInterval(() => { if (offen && bereich === "mittag" && !document.hidden && !$("#gastro details.lokal[open]")) drawGastro(); }, 60000);
  $("#gastro-art").addEventListener("click", (e) => { const b = e.target.closest("[data-art]"); if (b) { lokalArt = b.dataset.art; drawGastro(); } });
  $("#gastro").addEventListener("click", (e) => {
    const m = e.target.closest("[data-map]"); if (m) { mapFocus = m.dataset.map; return; }
    const f = e.target.closest("[data-fav]"), me = e.target.closest("[data-menue]");
    if (f) { const k = f.dataset.fav; favs.has(k) ? favs.delete(k) : favs.add(k); store.set("favs", [...favs]); drawGastro(); }
    if (me) { menuDay = TODAY; $("#q").value = me.dataset.menue; setOffen(false); drawMenuNote(); scrollTo(0, 0); }
  });

  function drawMenus() {
    if (offen) return drawGastro();
    const q = $("#q").value.trim();
    const ql = q.toLowerCase();
    const list = dayRestaurants();
    let open = list.filter((r) => r.status === "menu");
    const closed = list.filter((r) => r.status !== "menu");
    drawKueche(list);
    if (kuechen.size) open = open.filter(kuecheOk);
    if (ql) open = open.filter((r) => (r.name + " " + kuecheVon(r).join(" ") + " " + [...r.dishes, ...extrasOf(r)].map((d) => d.lines.join(" ")).join(" ")).toLowerCase().includes(ql));
    if (filters.has("fav")) open = open.filter((r) => favs.has(keyOf(r)));
    if (filters.has("veg")) open = open.filter((r) => vegMains(r).length);
    if (filters.has("alert")) open = open.filter((r) => alertHits(r).length);
    if (priceMax) open = open.filter((r) => { const p = minPrice(r); return p !== null && p <= priceMax; });
    open.sort((a, b) => {
      const fa = favs.has(keyOf(a)) ? 0 : 1, fb = favs.has(keyOf(b)) ? 0 : 1;
      if (fa !== fb) return fa - fb;
      const ha = alertHits(a).length ? 0 : 1, hb = alertHits(b).length ? 0 : 1;
      if (ha !== hb) return ha - hb;
      if (here) return (a.lat ? km(here, [a.lat, a.lon]) : 99) - (b.lat ? km(here, [b.lat, b.lon]) : 99);
      return a.name.localeCompare(b.name, "de");
    });
    $("#menus").innerHTML = open.length ? open.map((r) => menuCard(r, q)).join("")
      : `<p class="empty">${filters.size || kuechen.size || priceMax || q ? "Nichts gefunden – Filter lockern?" : menuDay === TODAY ? "Für heute sind noch keine Menüs da." : `Für ${dayName(menuDay)} sind noch keine Menüs veröffentlicht.`}</p>`;
    // Alle übrigen Lokale: geschlossen, ohne Menü, noch nicht veröffentlicht oder Website nicht erreichbar
    const total = list.length - closed.length;
    const menuOnly = filters.has("veg") || filters.has("alert") || priceMax;      // diese Filter betreffen nur Gerichte
    const off = menuOnly ? [] : closed.filter((r) => kuecheOk(r) && (!ql || r.name.toLowerCase().includes(ql)) && (!filters.has("fav") || favs.has(keyOf(r))))
      .sort((a, b) => a.name.localeCompare(b.name, "de"));
    const offText = (n) => `${n} ${n === 1 ? "Lokal" : "Lokale"} ohne Mittagsmenü`;
    const show = offOpen || !!ql || kuechen.size > 0 || filters.has("fav");      // wer sucht, soll auch geschlossene Lokale finden
    setSub("mittag", `${total} ${total === 1 ? "Menü" : "Menüs"} für ${dayName(menuDay)}`);
    $("#menu-count").innerHTML = `${closed.length ? `<b>${offText(closed.length)}</b>` : ""}${off.length ? ` <button type="button" class="linkbtn" id="off-toggle" aria-controls="closed-wrap" aria-expanded="${show}">${show ? "ausblenden" : "anzeigen"}</button>` : ""}`;
    $("#closed-wrap").hidden = !off.length;
    $("#closed-wrap").open = show;
    $("#closed-label").textContent = offText(off.length);
    $("#closed").innerHTML = off.map((r) => offCard(r, q)).join("");
  }

  function offCard(r, q) {
    const text = menuDay === TODAY && /am selben Tag/.test(r.label || "") ? "Noch kein Menü veröffentlicht" : r.label || "Kein Mittagsmenü", info = r.label ? r.info : ((r.dishes || [])[0] || { lines: [] }).lines.join(" · ");
    const zu = /geschlossen|ruhetag|urlaub/i.test(text), web = r.website || r.source_url;
    return `<article class="karte off">
      <div class="head"><div><h3>${hl(r.name, q)}</h3>${kuecheVon(r).length ? `<div class="where">${hl(kuecheVon(r).join(", "), q)}</div>` : ""}</div>${favBtn(r)}</div>
      <span class="tag offtag${zu ? " zu" : ""}">${menuDay === TODAY && !/nicht erreichbar/.test(text) ? "Heute: " : ""}${esc(text)}</span>
      ${info ? `<p class="off-info">${esc(info)}</p>` : ""}
      ${web ? `<div class="acts">${footLink(r)}</div>` : ""}
    </article>`;
  }

  const dayName = (iso, cap = false) => {
    const tomorrow = viennaISO(new Date(nowMs() + 864e5));
    if (iso === TODAY) return cap ? "Heute" : "heute";
    if (iso === tomorrow) return cap ? "Morgen" : "morgen";
    return fmtDate(iso, { weekday: "long", day: "numeric", month: "numeric" });
  };
  const chipLabel = (iso) => {
    const tomorrow = viennaISO(new Date(nowMs() + 864e5));
    if (iso === TODAY) return "Heute";
    if (iso === tomorrow) return "Morgen";
    return fmtDate(iso, { weekday: "short", day: "numeric", month: "numeric" });
  };

  function drawMenuNote() {
    const note = $("#menu-note");
    const hinweis = (html) => { note.hidden = false; note.innerHTML = `${ic("impressum")}<span>${html}</span>`; };
    const dow = new Date(TODAY + "T12:00:00").getDay();
    const n = dayRestaurants().filter((r) => r.status === "menu").length;
    note.classList.toggle("preview", menuDay !== TODAY);
    // Heiligabend, Silvester: einmal über der Liste statt auf jeder Karte
    const fest = isHoliday(menuDay) ? "" : (dayRestaurants().find((r) => r.holiday) || {}).holiday || "";
    const ask = fest ? `<b>${esc(fest)}:</b> Bitte beim Lokal nachfragen, ob geöffnet ist.` : "";
    if (menuDay !== TODAY) {
      hinweis(`<b>Vorschau für ${esc(dayName(menuDay))}:</b> Viele Lokale veröffentlichen ihr Menü erst am selben Tag.${isHoliday(menuDay) ? " <b>Feiertag:</b> Viele Lokale haben geschlossen oder kein Mittagsmenü. Bitte vorher nachfragen." : ""}${ask ? `<br>${ask}` : ""}`);
    } else if (isHoliday(TODAY)) {
      hinweis("Feiertag – viele Lokale haben geschlossen oder kein Mittagsmenü. Bitte vorher nachfragen.");
    } else if ((dow === 0 || dow === 6) && menus.date === TODAY) {
      hinweis("Wochenende: Die meisten Lokale haben kein eigenes Mittagsmenü.");
    } else if (ask) {
      hinweis(ask);
    } else if (menus.date !== TODAY) {
      hinweis(dow === 0 || dow === 6
        ? `Wochenende – die meisten Lokale haben kein Mittagsmenü. Zuletzt aktualisiert: ${fmtDate(menus.date, { weekday: "long", day: "numeric", month: "numeric" })}.`
        : `Die heutigen Menüs werden ab ca. 9 Uhr geladen und laufend ergänzt.${n ? " Angezeigt werden die bereits bekannten Wochenkarten." : ""}`);
    } else {
      note.hidden = true;
    }
  }

  async function renderMittag() {
    [menus, gastro] = await Promise.all([load("menus"), load("gastro")]);
    kuecheNach = Object.fromEntries(((gastro && gastro.lokale) || []).filter((x) => x.menu && x.kueche).map((x) => [x.menu, x.kueche]));
    if (gastro && !(gastro.lokale || []).some((x) => zeitenAm(x, TODAY))) gastro = null;      // veraltet: lieber nicht anzeigen
    if (!menus) { $("#menus").innerHTML = `<p class="empty">Menüs konnten nicht geladen werden.</p>`; return; }
    // Alle bekannten Tage sammeln (heute + Vorschau), nur ab heute
    const all = [{ date: menus.date, restaurants: menus.restaurants }, ...(menus.next_days || [])];
    menuDays = all.filter((d) => d.date >= TODAY);
    const isWeekend = [0, 6].includes(new Date(TODAY + "T12:00:00").getDay());
    if (!menuDays.some((d) => d.date === TODAY) && !isWeekend) menuDays.unshift({ date: TODAY, restaurants: [] });
    if (!menuDays.length) menuDays = [{ date: menus.date, restaurants: menus.restaurants }];  // nur alter Stand vorhanden
    if (!menuDay || !menuDays.some((d) => d.date === menuDay)) {      // am Wochenende und an Feiertagen ohne Menü gleich den nächsten Tag mit Menüs zeigen
      const frei = isWeekend || isHoliday(TODAY), hat = (d) => d.restaurants.some((r) => r.status === "menu");
      menuDay = ((frei && menuDays.find(hat)) || menuDays[0]).date;
    }
    $("#menu-days").innerHTML = (gastro ? `<button class="chip" data-offen role="tab" aria-selected="false">Jetzt geöffnet <small id="offen-zahl">${offenAnzahl()}</small></button>` : "") + menuDays.map((d) => {
      const n = d.restaurants.filter((r) => r.status === "menu").length;
      return `<button class="chip ${d.date === menuDay ? "on" : ""}" data-day="${d.date}" role="tab" aria-selected="${d.date === menuDay}">
        ${chipLabel(d.date)} <small>${n}</small></button>`;
    }).join("");
    $("#menu-days").onclick = (e) => {
      if (e.target.closest("[data-offen]")) return setOffen(true);
      const b = e.target.closest("[data-day]"); if (!b) return;
      menuDay = b.dataset.day;
      drawMenuNote();
      setOffen(false);
    };
    if (gastro) $("#gastro-meta").innerHTML = `Lokale und Öffnungszeiten: © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap-Mitwirkende</a> (ODbL), ergänzt um Angaben der Betriebe. Ohne Gewähr – bei Urlaub und an Feiertagen bitte vorher anrufen. Falsche Zeiten? <a href="impressum.html">Bitte melden</a>.`;
    $("#menu-meta").textContent = `Stand: ${fmtTime(menus.updated)} Uhr, andere Tage sind eine Vorschau aus den Wochenkarten`;
    drawMenuNote();
    setOffen(offenGewuenscht || offen);
    offenGewuenscht = false;
  }

  $("#q").addEventListener("input", () => menus && drawMenus());
  $$(".chip[data-filter]").forEach((c) => c.addEventListener("click", () => {
    const f = c.dataset.filter;
    if (f === "alert" && !alertWords.length) { openAlertEdit(); return; }
    filters.has(f) ? filters.delete(f) : filters.add(f);
    c.classList.toggle("on", filters.has(f));
    menus && drawMenus();
  }));
  function drawAlertBar() {
    $("#alert-bar").hidden = !alertWords.length;
    $("#alert-words").textContent = alertWords.join(", ");
    $('.chip[data-filter="alert"]').title = alertWords.length ? "Nur Lokale mit deinem Gericht zeigen" : "Stichwörter festlegen";
  }
  function openAlertEdit() {
    $("#alert-form").hidden = false;
    $("#alert-input").value = alertWords.join(", ");
    $("#alert-input").focus();
  }
  $("#alert-edit").addEventListener("click", openAlertEdit);
  $("#alert-form").addEventListener("submit", (e) => {
    e.preventDefault();
    alertWords = [...new Set($("#alert-input").value.split(/[,;\n]/).map((w) => w.trim()).filter((w) => w.length >= 3))].slice(0, 12);
    store.set("dishAlerts", alertWords);
    $("#alert-form").hidden = true;
    if (!alertWords.length) { filters.delete("alert"); $('.chip[data-filter="alert"]').classList.remove("on"); }
    drawAlertBar();
    loaded.start = false;            // Startseite beim nächsten Öffnen mit den neuen Stichwörtern
    menus && drawMenus();
  });
  drawAlertBar();
  $("#price").addEventListener("click", (e) => {
    priceMax = PRICE_STEPS[(PRICE_STEPS.indexOf(priceMax) + 1) % PRICE_STEPS.length];
    e.currentTarget.textContent = priceMax ? `bis ${priceMax} €` : "Preis";
    e.currentTarget.classList.toggle("on", !!priceMax);
    menus && drawMenus();
  });
  $("#near").addEventListener("click", (e) => {
    const btn = e.currentTarget;
    if (here) { here = null; btn.classList.remove("on"); drawMenus(); return; }
    if (!navigator.geolocation) return;
    btn.textContent = "Suche …";
    navigator.geolocation.getCurrentPosition(
      (p) => { here = [p.coords.latitude, p.coords.longitude]; btn.textContent = "In der Nähe"; btn.classList.add("on"); drawMenus(); },
      () => { btn.textContent = "In der Nähe"; alert("Standort nicht verfügbar."); },
      { timeout: 8000, maximumAge: 300000 },
    );
  });
  // Karten lückenlos stapeln: jede Karte kommt in die gerade kürzeste Spalte, die Reihenfolge im Dokument bleibt gleich.
  // Beim Auf- und Zuklappen behalten alle Karten ihre Spalte, nur die darunter rücken nach.
  function stapeln(box) {
    const LUECKE = 12, MIN = 320;                                   // wie .karten in style.css
    let anzahl = 0, platz = new Map();
    const legen = (neu) => {
      const w = box.clientWidth, karten = [...box.children];
      if (!w) return;                                               // Bereich gerade nicht sichtbar
      const n = window.innerWidth < 700 ? 1 : Math.max(1, Math.floor((w + LUECKE) / (MIN + LUECKE)));
      if (neu || n !== anzahl) { platz = new Map(); anzahl = n; }
      box.classList.toggle("stapelt", n > 1);
      const hoehe = Array(n).fill(0), masse = karten.map((k) => Math.ceil(k.getBoundingClientRect().height) + LUECKE);
      karten.forEach((k, i) => {
        if (n === 1) { k.style.gridArea = ""; return; }
        if (!platz.has(k)) platz.set(k, hoehe.indexOf(Math.min(...hoehe)));
        const s = platz.get(k);
        k.style.gridArea = `${hoehe[s] + 1} / ${s + 1} / span ${masse[i]} / auto`;
        hoehe[s] += masse[i];
      });
    };
    const groesse = new ResizeObserver(() => legen(false));
    const neu = () => { groesse.disconnect(); groesse.observe(box); [...box.children].forEach((k) => groesse.observe(k)); legen(true); };
    new MutationObserver(neu).observe(box, { childList: true });
    document.fonts?.ready.then(() => legen(true));
    neu();
  }
  ["#menus", "#closed"].forEach((x) => stapeln($(x)));
  $("#menus").addEventListener("click", (e) => {
    const m = e.target.closest("[data-map]");
    if (m) { mapFocus = m.dataset.map; return; }   // Link führt zu #karte, dort wird das Lokal geöffnet
    const b = e.target.closest("[data-fav]");
    if (!b) return;
    const k = b.dataset.fav;
    favs.has(k) ? favs.delete(k) : favs.add(k);
    store.set("favs", [...favs]);
    drawMenus();
  });

  // ------------------------------------------------------------------ Events

  // ------------------------------------------------------------------ Kalender-Export
  const pad = (n) => String(n).padStart(2, "0");
  // Wien-Ortszeit -> UTC (berücksichtigt Sommer-/Winterzeit)
  function viennaUTC(d, hm) {
    const [y, m, day] = d.split("-").map(Number), [h, mi] = hm.split(":").map(Number);
    const guess = new Date(Date.UTC(y, m - 1, day, h, mi));
    const off = new Intl.DateTimeFormat("en-US", { timeZone: "Europe/Vienna", timeZoneName: "shortOffset" })
      .formatToParts(guess).find((p) => p.type === "timeZoneName").value.match(/GMT([+-]\d+)?/);
    return new Date(guess.getTime() - (off && off[1] ? Number(off[1]) : 0) * 36e5);
  }
  const utcStamp = (dt) => `${dt.getUTCFullYear()}${pad(dt.getUTCMonth() + 1)}${pad(dt.getUTCDate())}T${pad(dt.getUTCHours())}${pad(dt.getUTCMinutes())}00Z`;
  const dayStamp = (d) => d.replace(/-/g, "");
  const addDays = (d, n) => viennaISO(new Date(Date.parse(d + "T12:00:00Z") + n * 864e5));
  function calEvent(e) {
    const where = [e.location, e.address || e.town].filter(Boolean).join(", ");
    const desc = [e.recurring ? "Regelmäßiger Termin – bitte Details prüfen." : null, `Infos: ${e.url}`, `Quelle: ${e.source || "Villach"}`].filter(Boolean).join("\n");
    let start, end, allDay = !e.time;
    if (!allDay) {
      start = viennaUTC(e.date, e.time);
      end = e.end_time ? viennaUTC(e.date, e.end_time) : new Date(start.getTime() + 2 * 36e5);
      if (end <= start) end = new Date(end.getTime() + 864e5); // endet nach Mitternacht
    }
    return { title: e.title, where, desc, url: e.url, allDay, start, end, date: e.date };
  }
  function googleUrl(c) {
    const dates = c.allDay ? `${dayStamp(c.date)}/${dayStamp(addDays(c.date, 1))}` : `${utcStamp(c.start)}/${utcStamp(c.end)}`;
    return "https://calendar.google.com/calendar/render?" + new URLSearchParams({ action: "TEMPLATE", text: c.title, dates, details: c.desc, location: c.where, ctz: "Europe/Vienna" });
  }
  function outlookUrl(c, host = "outlook.live.com") {
    const p = c.allDay
      ? { startdt: c.date, enddt: addDays(c.date, 1), allday: "true" }
      : { startdt: c.start.toISOString(), enddt: c.end.toISOString() };
    return `https://${host}/calendar/0/action/compose?` + new URLSearchParams({ rru: "addevent", path: "/calendar/action/compose", subject: c.title, body: c.desc, location: c.where, ...p });
  }
  function icsText(c) {
    const x = (t) => String(t).replace(/\\/g, "\\\\").replace(/;/g, "\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");
    const fold = (l) => l.length <= 74 ? l : l.match(/.{1,73}/gu).join("\r\n ");
    const uid = `${c.allDay ? dayStamp(c.date) : utcStamp(c.start)}-${Math.abs([...c.title].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) | 0, 7))}@villach-kompakt`;
    return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Villach kompakt//DE", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "BEGIN:VEVENT",
      `UID:${uid}`, `DTSTAMP:${utcStamp(now())}`,
      ...(c.allDay ? [`DTSTART;VALUE=DATE:${dayStamp(c.date)}`, `DTEND;VALUE=DATE:${dayStamp(addDays(c.date, 1))}`]
                   : [`DTSTART:${utcStamp(c.start)}`, `DTEND:${utcStamp(c.end)}`]),
      `SUMMARY:${x(c.title)}`, c.where ? `LOCATION:${x(c.where)}` : null, `DESCRIPTION:${x(c.desc)}`, `URL:${c.url}`,
      "END:VEVENT", "END:VCALENDAR"].filter(Boolean).map(fold).join("\r\n") + "\r\n";
  }
  function downloadIcs(c) {
    const blob = new Blob([icsText(c)], { type: "text/calendar;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = (c.title.replace(/[^\p{L}\p{N} _-]+/gu, "").trim().slice(0, 50) || "termin") + ".ics";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }
  let calList = [];
  function calMenu(c, summary = ic("kalender") + "Kalender", cls = "cal") {
    const i = calList.push(c) - 1;
    return `<details class="${cls}"><summary>${summary}</summary><div class="cal-menu">
      <button type="button" data-ics="${i}">Apple / Outlook (.ics)</button>
      <a href="${esc(googleUrl(c))}" target="_blank" rel="noopener">Google Kalender</a>
      <a href="${esc(outlookUrl(c))}" target="_blank" rel="noopener">Outlook.com</a>
      <a href="${esc(outlookUrl(c, "outlook.office.com"))}" target="_blank" rel="noopener">Microsoft 365</a></div></details>`;
  }
  const calButton = (e) => calMenu(calEvent(e));
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-ics]");
    if (b) { downloadIcs(calList[+b.dataset.ics]); b.closest("details").open = false; }
  });
  // nur ein Kalender-Menü gleichzeitig offen
  document.addEventListener("toggle", (ev) => {
    const d = ev.target;
    if (d.matches && d.matches("details.cal, details.kt") && d.open)
      $$("details.cal[open], details.kt[open]").forEach((o) => { if (o !== d) o.open = false; });
  }, true);

  let evWhen = "alle";
  $("#ev-when").addEventListener("click", (e) => {
    const b = e.target.closest("[data-when]"); if (!b) return;
    evWhen = b.dataset.when; $$("#ev-when .chip").forEach((c) => c.classList.toggle("on", c === b)); renderEvents();
  });
  async function renderEvents() {
    const j = await load("events");
    if (!j) { $("#ev-liste").innerHTML = `<p class="empty">Veranstaltungen konnten nicht geladen werden.</p>`; return; }
    const { upcoming } = j.data;
    const ongoing = (j.data.ongoing || []).filter((e) => !e.until || e.until >= viennaISO());   // Abgelaufenes weg
    const tomorrow = viennaISO(new Date(nowMs() + 864e5));
    const nur = { heute: TODAY, morgen: tomorrow }[evWhen];
    $("#ongoing").innerHTML = ongoing.length && !nur ? karte("Laufend", liste(ongoing.map((e) =>
      zeile(e.until ? `bis ${fmtDate(e.until, { day: "numeric", month: "numeric" })}` : "", linkT(e.title, e.url), esc([e.location, e.town].filter(Boolean).join(", ")))))) : "";
    const byDay = {};
    upcoming.filter((e) => !expired(e.date, e.time, e.end_time) && (!nur || e.date === nur)).forEach((e) => (byDay[e.date] ||= []).push(e));
    const days = evWhen === "laufend" ? [] : Object.keys(byDay).sort();
    $("#ev-liste").innerHTML = days.map((d) => karte(d === TODAY ? "Heute" : d === tomorrow ? "Morgen" : fmtDate(d, { weekday: "long", day: "numeric", month: "long" }),
      liste(byDay[d].map((e) => zeile(e.time ? esc(e.time) : "ganzer Tag", linkT(e.title, e.url),
        `${esc([e.location, e.town].filter(Boolean).join(", "))}${e.end_time && e.time && e.end_time !== e.time ? `${e.location || e.town ? ", " : ""}bis ${esc(e.end_time)}` : ""}`,
        { tags: [e.tag && esc(e.tag), e.recurring && "regelmäßig"], acts: calButton(e) }))))).join("")
      || (evWhen === "laufend" && ongoing.length ? "" : `<p class="empty">Keine Termine gefunden.</p>`);
    $("#events-meta").textContent = `Stand: ${fmtDate(j.updated.slice(0, 10), { day: "numeric", month: "numeric" })}, ${fmtTime(j.updated)} Uhr`;
  }

  // ------------------------------------------------------------------ Kino
  let kinoData = null, kinoDay = null;
  // Anschriften der Kinos (für den Kalendereintrag)
  const KINO_ADR = {
    "Cineplexx Villach": "Maria-Gailer-Straße 39, 9500 Villach",
    "Stadtkino Villach": "10.-Oktober-Straße 1, 9500 Villach",
    "Filmstudio im Stadtkino": "Stadtkino, 10.-Oktober-Straße 1, 9500 Villach",
  };
  function kinoTime(f, t, cinema, past) {
    const start = viennaUTC(f.date, t.t);
    const end = new Date(start.getTime() + ((f.runtime || 130) + 20) * 6e4);   // + ca. 20 Min. Werbung/Trailer
    const desc = [
      [f.genre, f.runtime ? `${f.runtime} Min. Film (Ende inkl. ca. 20 Min. Werbung geschätzt)` : null, f.rating].filter(Boolean).join(" · "),
      cinema.phone ? `Karten: ${cinema.phone}` : null,
      `Infos: ${f.url || cinema.url}`,
    ].filter(Boolean).join("\n");
    const c = { title: `Kino: ${f.title}${t.tag ? ` (${t.tag})` : ""}`, where: [cinema.name, KINO_ADR[cinema.name]].filter(Boolean).join(", "),
      desc, url: f.url || cinema.url, allDay: false, start, end, date: f.date };
    return calMenu(c, `${esc(t.t)}${t.tag ? `<small>${esc(t.tag)}</small>` : ""}`, `kt${past ? " past" : ""}`);
  }
  function drawKino() {
    const shows = kinoData.shows.filter((x) => x.date === kinoDay);
    const nowHMv = nowHM();
    $("#kino-liste").innerHTML = kinoData.cinemas.map((c) => {
      const films = shows.filter((x) => x.cinema === c.name)
        .map((f) => ({ ...f, times: f.times.filter((t) => !expired(f.date, t.t)) })).filter((f) => f.times.length);
      if (!films.length) return "";
      const zeit = (f, t) => kinoTime(f, t, c, kinoDay === TODAY && t.t < nowHMv);
      return karte(esc(c.name), liste(films.map((f) => zeile(zeit(f, f.times[0]), linkT(f.title, f.url),
        esc([f.genre, f.runtime ? f.runtime + " Min." : null, f.rating].filter(Boolean).join(", ")), { extra: f.times.length > 1 ? `<div class="times">${f.times.slice(1).map((t) => zeit(f, t)).join("")}</div>` : "" }))) +
        `<div class="acts foot">${c.phone ? act("anruf", "Karten bestellen", telNr(c.phone), { attr: ` title="${esc(c.phone)}"` }) : ""}${act("web", "Website", c.url)}</div>`);
    }).join("") || `<p class="empty">${kinoDay === viennaISO() ? "Heute keine Vorstellungen mehr." : "Für diesen Tag ist noch kein Programm da."}</p>`;
  }
  async function renderKino() {
    kinoData = await load("kino");
    if (!kinoData) { $("#kino-liste").innerHTML = `<p class="empty">Kinoprogramm konnte nicht geladen werden.</p>`; return; }
    kinoData = { ...kinoData.data, updated: kinoData.updated };
    // Tage mit noch sichtbaren Vorstellungen (heute fällt weg, wenn alles vorbei ist)
    const days = [...new Set(kinoData.shows.filter((x) => x.times.some((t) => !expired(x.date, t.t))).map((x) => x.date))].sort();
    kinoDay = days.includes(TODAY) ? TODAY : days[0];
    const tomorrow = viennaISO(new Date(nowMs() + 864e5));
    $("#kino-days").innerHTML = days.map((d) => `<button class="chip ${d === kinoDay ? "on" : ""}" data-day="${d}">${d === TODAY ? "Heute" : d === tomorrow ? "Morgen" : fmtDate(d, { weekday: "short", day: "numeric", month: "numeric" })}</button>`).join("");
    $("#kino-days").onclick = (e) => {
      const b = e.target.closest("[data-day]"); if (!b) return;
      kinoDay = b.dataset.day;
      $$("#kino-days .chip").forEach((c) => c.classList.toggle("on", c === b));
      drawKino();
    };
    $("#kino-meta").textContent = `Stand: ${fmtTime(kinoData.updated)} Uhr. Uhrzeit antippen: Vorstellung in den Kalender eintragen.`;
    if (kinoDay) drawKino(); else $("#kino-liste").innerHTML = `<p class="empty">Kein Programm gefunden.</p>`;
  }

  // ------------------------------------------------------------------ Sport
  const gameWhen = (iso) => {
    const d = iso.slice(0, 10), t = iso.slice(11, 16);
    const tomorrow = viennaISO(new Date(nowMs() + 864e5));
    const day = d === TODAY ? "Heute" : d === tomorrow ? "Morgen" : fmtDate(d, { weekday: "short", day: "numeric", month: "numeric" });
    return `${day} · ${t} Uhr`;
  };
  const daysUntil = (iso) => Math.round((new Date(iso.slice(0, 10) + "T12:00:00") - new Date(TODAY + "T12:00:00")) / 864e5);
  const vs = (g) => g.home ? `gegen ${esc(g.opponent)}` : `bei ${esc(g.opponent)}`;
  const countdown = (iso) => {
    const n = daysUntil(iso);
    return n <= 0 ? "Heute" : n === 1 ? "Morgen" : `in ${n} Tagen`;
  };
  // Spiel als Zeile (VSV, Floorball); knapp = ohne Knöpfe
  function spielZeile(g, team, { knapp = false, zusatz = "" } = {}) {
    const n = daysUntil(g.start), d = g.start.slice(0, 10), zeit = g.start.slice(11, 16);
    const wann = n <= 0 ? `Heute ${zeit}` : n < 7 ? `${fmtDate(d, { weekday: "short" }).replace(".", "")} ${zeit}` : `${fmtDate(d, { day: "numeric", month: "numeric" })}<small>${zeit}</small>`;
    const titel = g.home ? `${team} gegen ${g.opponent}` : `${g.opponent} gegen ${team}`;
    const start = new Date(g.start);
    const kal = calMenu({ title: titel, where: g.arena || "", desc: `Infos: ${g.url || "https://www.vsv-unihockey.at/spielplan"}`, url: g.url || "https://www.vsv-unihockey.at/spielplan", allDay: false, start, end: new Date(start.getTime() + 2.5 * 36e5), date: d });
    return zeile(wann, esc(titel), esc([zusatz, g.arena, !knapp && g.tv ? "auf " + g.tv : ""].filter(Boolean).join(", ")),
      knapp ? {} : { tags: [g.home ? "Heimspiel" : "Auswärts", countdown(g.start)], acts: (g.home && g.tickets ? act("kino", "Tickets", g.tickets, { haupt: true }) : "") + kal });
  }
  const tabelle = (rows, me) => `<table class="tbl"><thead><tr><th class="l">#</th><th class="l">Team</th><th title="Spiele">Sp.</th><th title="Tordifferenz">+/−</th><th title="Punkte">Pkt.</th></tr></thead>
      <tbody>${rows.map((r) => `<tr class="${me(r) ? "me" : ""}"${r.full ? ` title="${esc(r.full)}: ${r.w + r.wot} S, ${r.l + r.lot} N, Tore ${r.gf}:${r.ga}"` : ""}><td class="l">${r.pos}</td><td class="l">${esc(r.team)}${r.live ? ' <span class="live">live</span>' : ""}</td><td>${r.gp}</td>
        <td>${r.diff > 0 ? "+" : ""}${r.diff}</td><td class="pts">${r.pts}</td></tr>`).join("")}</tbody></table>`;
  // Plätze buchen (von Hand gepflegt in orte.json → sportplaetze)
  const SPORT_LABEL = { tennis: "Tennis", padel: "Padel" };
  const inSeason = (s) => { if (!s) return true; const md = TODAY.slice(5); return s.from <= s.to ? md >= s.from && md <= s.to : md >= s.from || md <= s.to; };
  let courtSport = "";
  async function drawCourts() {
    const orte = await load("orte");
    const list = ((orte && orte.sportplaetze) || []).filter((c) => !courtSport || c.sport.includes(courtSport));
    $("#courts").innerHTML = list.map((c) => {
      const off = !inSeason(c.saison);
      const btns = (c.buchen || []).filter((b) => !courtSport || b.label.toLowerCase().includes(courtSport) || c.sport.length === 1)
        .map((b) => act("kalender", b.label, b.url, { haupt: true, attr: ` title="Buchung über ${esc(b.via || "Betreiber")}"` })).join("");
      return zeile(c.sport.map((x) => SPORT_LABEL[x] || esc(x)).join("<br>"), esc(c.name), `${esc(c.address)}${c.info ? `<br>${esc(c.info)}` : ""}`, { cls: off ? "aus" : "", tags: [off && "Winterpause"],
        acts: btns + (c.phone ? act("anruf", "Anrufen", telNr(c.phone), { attr: ` title="${esc(c.phone)}"` }) : "") + act("karte", "Karte", "#karte", { attr: ` data-map="${esc(c.name)}"` }) + (c.website ? act("web", "Website", c.website) : "") });
    }).join("") || `<li class="empty">Keine Plätze eingetragen.</li>`;
  }
  $("#court-filter").addEventListener("click", (e) => {
    const b = e.target.closest("[data-sport]");
    if (!b) return;
    courtSport = b.dataset.sport;
    $$("#court-filter .chip").forEach((c) => c.classList.toggle("on", c === b));
    drawCourts();
  });
  $("#courts").addEventListener("click", (e) => {
    const m = e.target.closest("[data-map]");
    if (m) mapFocus = m.dataset.map;
  });

  // Sport & Freizeit (orte.json → freizeit) und Sporttermine aus den Veranstaltungen
  const KAT = { eis: "Eis", baden: "Baden", klettern: "Klettern", berg: "Berg", rad: "Rad", verein: "Verein", fitness: "Fitness", sport: "Sport" };
  const ART = { buchen: "kalender", status: "ok", webcam: "kamera" };
  const SPORT_RX = [
    ["eis", /eishockey|eislauf|eisdisco|curling|eisstock/i], ["baden", /schwimm|baden/i], ["berg", /\bski|rodel|langlauf|skitour|schneeschuh|wanderung|winterwander/i],
    ["rad", /radtour|radfahr|mountainbike|\bbike/i], ["klettern", /kletter|boulder/i],
    ["sport", /\byoga|\blauf\b|lauf\s|silvesterlauf|marathon|turnier|fußball|volleyball|tennis|padel|sportfest|fitness|pilates|zumba/i]];
  const sportKat = (e) => { const t = `${e.title} ${e.location || ""}`; const hit = SPORT_RX.find(([, rx]) => rx.test(t)); return hit ? hit[0] : null; };
  const fz = { kat: "", gratis: false, familie: false, when: 7 };
  const safeUrl = (u) => /^https:\/\//.test(u || "") ? u : "";
  async function drawFreizeit() {
    const [orte, ev] = await Promise.all([load("orte"), load("events")]);
    const list = ((orte && orte.freizeit) || []).filter((x) => (!fz.kat || x.kat === fz.kat) && (!fz.gratis || x.gratis) && (!fz.familie || (x.fuer || []).includes("familie")));
    $("#freizeit").innerHTML = list.map((x) => {
      const links = (x.links || []).filter((l) => safeUrl(l.url)).map((l) => act(ART[l.art] || "web", l.label, l.url, { haupt: l.art === "buchen" })).join("");
      return zeile(KAT[x.kat] || "Sport", esc(x.name), [x.address, x.info].filter(Boolean).map(esc).join("<br>"), { tags: [x.gratis && "gratis"], acts: links + (x.lat ? act("karte", "Karte", "#karte", { attr: ` data-map="${esc(x.name)}"` }) : "") });
    }).join("") || `<li class="empty">Nichts gefunden – Filter lockern?</li>`;
    // Termine
    const until = addDays(TODAY, fz.when === 7 ? 6 : fz.when);
    const from = fz.when === 1 ? addDays(TODAY, 1) : TODAY;
    const items = ((ev && ev.data.upcoming) || []).map((e) => ({ ...e, kat: sportKat(e) }))
      .filter((e) => e.kat && e.date >= from && e.date <= until && !expired(e.date, e.time, e.end_time) && (!fz.kat || e.kat === fz.kat || (fz.kat === "verein" && e.kat === "sport")));
    $("#fz-termine").innerHTML = items.slice(0, 12).map((e) => terminZeile({ ...e, url: safeUrl(e.url) })).join("")
      || `<li class="empty">Keine Sporttermine in diesem Zeitraum.</li>`;
  }
  $("#fz-kat").addEventListener("click", (e) => {
    const b = e.target.closest("[data-kat]"); if (!b) return;
    fz.kat = b.dataset.kat; $$("#fz-kat .chip").forEach((c) => c.classList.toggle("on", c === b)); drawFreizeit();
  });
  $("#fz-opt").addEventListener("click", (e) => {
    const b = e.target.closest("[data-opt]"); if (!b) return;
    fz[b.dataset.opt] = !fz[b.dataset.opt]; b.classList.toggle("on", fz[b.dataset.opt]); b.setAttribute("aria-pressed", fz[b.dataset.opt]); drawFreizeit();
  });
  $("#fz-when").addEventListener("click", (e) => {
    const b = e.target.closest("[data-when]"); if (!b) return;
    fz.when = +b.dataset.when; $$("#fz-when .chip").forEach((c) => c.classList.toggle("on", c === b)); drawFreizeit();
  });
  $("#freizeit").addEventListener("click", (e) => { const m = e.target.closest("[data-map]"); if (m) mapFocus = m.dataset.map; });
  document.querySelector(".jumpnav")?.addEventListener("click", (e) => {
    const a = e.target.closest("[data-jump]"); if (!a) return;
    e.preventDefault(); $("#" + a.dataset.jump)?.scrollIntoView({ block: "start", behavior: "smooth" });
  });

  function drawFloorball(f) {
    const teams = (f && f.teams) || [];
    $("#floorball-wrap").hidden = !teams.length;
    $("#floorball-jump").hidden = !teams.length;
    if (!teams.length) return;
    $("#floorball-season").textContent = f.season || "";
    const next = floorballNext(f);
    $("#floorball-games").innerHTML = `<h2>Nächste Spiele</h2>` + liste(teams.map((t) => {
      const g = next.find((x) => x.team === t.name);
      return g ? spielZeile(g, "VSV " + t.name) : zeile("", "VSV " + esc(t.name), "derzeit kein Spiel angesetzt");
    })) + `<p class="gt-last">${teams.filter((t) => t.last).map((t) => `${esc(t.name)} zuletzt ${t.last.home ? "daheim" : "auswärts"} ${vs(t.last)}: <b class="${t.last.won ? "win" : "loss"}">${esc(t.last.score)}${t.last.extra ? " " + esc(t.last.extra) : ""}</b> (${fmtDate(t.last.start.slice(0, 10), { day: "numeric", month: "numeric" })})`).join("<br>")}</p>`;
    $("#floorball-tables").innerHTML = teams.filter((t) => t.table && t.table.rows.length).map((t) => karte(`${esc(t.name)} <span>${esc(t.table.league || "")}</span>`, tabelle(t.table.rows, (r) => r.me))).join("");
  }

  async function renderSport() {
    drawCourts();
    drawFreizeit();
    const j = await load("sport");
    if (!j) { $("#sport-pin").innerHTML = `<p class="empty">Sportdaten konnten nicht geladen werden.</p>`; return; }
    const d = j.data, team = d.team || "VSV", v = d.vsv || {};
    const up = v.upcoming || [];
    const next = up[0] || v.next_game || v.next_home, home = v.next_home;
    const spiele = up.length ? up.slice(0, 3) : [next].filter(Boolean);
    if (home && !spiele.some((g) => g.id === home.id)) spiele.push(home);
    const last = v.last_game;
    $("#sport-pin").innerHTML = `<h2>Nächste Spiele</h2>${spiele.length ? liste(spiele.map((g) => spielZeile(g, team))) : `<p class="empty">Derzeit kein Spiel angesetzt.</p>`}
      ${last ? `<p class="gt-last">Zuletzt ${last.home ? "daheim" : "auswärts"} ${vs(last)}: <b class="${last.won ? "win" : "loss"}">${esc(last.score)}${last.extra ? " " + esc(last.extra) : ""}</b>. <a href="${esc(last.url)}" target="_blank" rel="noopener">Spielplan</a></p>` : ""}`;
    $("#sport-season").textContent = d.season ? d.season : "";
    $("#sport-table").innerHTML = d.table && d.table.length ? tabelle(d.table, (r) => r.short === team) : `<p class="empty">Tabelle derzeit nicht verfügbar.</p>`;
    $("#sport-news").innerHTML = (d.news || []).map((n) => newsZeile(n, { teaser: true })).join("") || `<li class="empty">Keine aktuellen Sportmeldungen.</li>`;
    drawFloorball(d.floorball);
    $("#sport-meta").textContent = `Stand: ${fmtTime(j.updated)} Uhr`;
  }

  // ------------------------------------------------------------------ Verkehr
  const MONAT = { "Jänner": 1, Januar: 1, Februar: 2, "März": 3, April: 4, Mai: 5, Juni: 6, Juli: 7, August: 8, September: 9, Oktober: 10, November: 11, Dezember: 12 };
  // Alle Datumsangaben im Meldungstext als ISO-Datum; ohne Jahr gilt das Jahr der Stadt-Meldung
  function datenIn(text, stand) {
    const jahr = (/(\d{4})/.exec(stand || "") || [0, TODAY.slice(0, 4)])[1], out = [];
    for (const m of text.matchAll(/(\d{1,2})\.\s?(?:(\d{1,2})\.(\d{4})|([A-ZÄÖÜ][a-zäöü]+)(?:\s(\d{4}))?)/g)) {
      const mon = m[2] ? +m[2] : MONAT[m[4]];
      if (mon) out.push(`${m[3] || m[5] || jahr}-${pad(mon)}-${pad(+m[1])}`);
    }
    return out;
  }
  // Meldungen aufbereiten: abgelaufene weg, Beginn/Ende und Gebiet bestimmen
  function trafficItems(d) {
    return (d.items || []).filter((x) => !/^derzeit keine/i.test(x.text || "")).map((x) => {
      const tage = datenIn(x.text || "", d.stand), bis = tage.length ? tage.reduce((a, b) => (a > b ? a : b)) : "", ab = tage.length > 1 || !/\bbis\b[^.]*\d/.test((x.text || "").slice(0, (x.text || "").search(/\d{1,2}\./) + 1)) ? tage[0] || "" : "";
      const art = /^A\d+\b/.test(x.title || x.text || "") ? "autobahn" : /Stadt Villach/.test(x.origin || "") ? "stadt" : "umland";
      return { ...x, ab, bis, art };
    }).filter((x) => x.section === "Aktuelle Störungen" || !x.bis || x.bis >= TODAY);
  }
  let trArt = "";
  $("#tr-art").addEventListener("click", (e) => {
    const b = e.target.closest("[data-art]"); if (!b) return;
    trArt = b.dataset.art; $$("#tr-art .chip").forEach((c) => c.classList.toggle("on", c === b)); renderVerkehr();
  });
  async function renderVerkehr() {
    const [j, fu] = await Promise.all([load("traffic"), load("sprit")]);
    const tanken = fuelTile(fu, 5, "tanken");
    if (!j) { $("#traffic").innerHTML = `<p class="empty">Verkehrsmeldungen konnten nicht geladen werden.</p>` + tanken; return; }
    const d = j.data, all = trafficItems(d), items = all.filter((x) => !trArt || x.art === trArt);
    const cur = all.filter((x) => x.section === "Aktuelle Störungen").length;
    setSub("verkehr", cur ? `${cur} aktuelle Störung${cur > 1 ? "en" : ""} im Raum Villach` : "Derzeit keine Störungen im Raum Villach gemeldet");
    const tag = (iso) => `${+iso.slice(8)}.${+iso.slice(5, 7)}.`;
    const row = (x) => {
      const lead = x.ab > TODAY ? `ab ${tag(x.ab)}` : x.bis ? (x.bis === TODAY ? "heute" : `bis ${tag(x.bis)}${x.bis.slice(0, 4) !== TODAY.slice(0, 4) ? `<small>${x.bis.slice(0, 4)}</small>` : ""}`) : "";
      const eintag = x.ab && x.ab === x.bis && x.ab > TODAY ? tag(x.ab) : lead;
      const text = (x.text || "").replace(/^[^:.]{3,60}?\s?:\s/, "").replace(/Im Gemeindegebiet von Villach\s/, "").replace(/\sfür den motorisierten Verkehr/, "").replace(/^(.)/, (m) => m.toUpperCase());
      return zeile(eintag, esc(x.title || x.section), esc(text), { tags: [esc(x.origin || "")] });
    };
    const gruppen = [["Aktuelle Störungen", (x) => x.section === "Aktuelle Störungen"], ["Angekündigt", (x) => x.ab > TODAY], ["Sperren und Baustellen", () => true]];
    let rest = items;
    $("#traffic").innerHTML = (trArt === "tanken" ? "" : gruppen.map(([name, pass]) => {
      const g = rest.filter(pass); rest = rest.filter((x) => !pass(x));
      if (!g.length) return "";
      g.sort((a, b) => name === "Angekündigt" ? a.ab.localeCompare(b.ab) : (a.art === "stadt" ? 0 : 1) - (b.art === "stadt" ? 0 : 1));
      return karte(`${name} <span>${g.length}</span>`, liste(g.slice(0, 6).map(row)) + (g.length > 6 ? `<details class="mehr-auf"><summary>${g.length - 6} weitere anzeigen</summary>${liste(g.slice(6).map(row))}</details>` : ""));
    }).join("") || `<section class="karte"><p>Derzeit keine Meldungen${trArt ? " in dieser Auswahl" : " für Villach und Umgebung"}.</p></section>`) + (!trArt || trArt === "tanken" ? tanken : "");
    const src = (d.sources || []).map((x) => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.name)}</a>`).join(", ");
    $("#traffic-meta").innerHTML = `Stand: ${fmtTime(j.updated)} Uhr${d.stand ? `, Stadt-Meldungen vom ${esc(d.stand)}` : ""}${src ? ". Quellen: " + src : ""}`;
  }

  // ------------------------------------------------------------------ News
  const ago = (iso) => {
    if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) {               // nur Datum, keine Uhrzeit
      if (iso === TODAY) return "heute";
      if (iso === viennaISO(new Date(nowMs() - 864e5))) return "gestern";
      return fmtDate(iso, { day: "numeric", month: "numeric" });
    }
    const m = (nowMs() - new Date(iso)) / 60000;
    if (m < 60) return `vor ${Math.max(1, m | 0)} Min.`;
    if (m < 60 * 24) return `vor ${(m / 60) | 0} Std.`;
    return new Date(iso).toLocaleDateString("de-AT", { day: "numeric", month: "numeric" });
  };
  // Meldung als Zeile: links Uhrzeit (heute bzw. in Tagesgruppen) oder Datum
  function newsZeile(n, { teaser = false, gruppe = false } = {}) {
    const nurTag = /^\d{4}-\d\d-\d\d$/.test(n.date || ""), d = !n.date ? "" : nurTag ? n.date : viennaISO(new Date(n.date));
    const alt = d && d < addDays(TODAY, -1);
    const lead = !d ? "" : alt ? fmtDate(d, { day: "numeric", month: "numeric" }) : nurTag ? (d === TODAY ? "heute" : "gestern") : d === TODAY || gruppe ? fmtTime(n.date) : "gestern";
    return zeile(lead, linkT(n.title, n.url), `${esc(n.source)}${teaser && n.teaser ? `: ${esc(n.teaser)}` : ""}`, { kurz: true });
  }
  let newsData = null, newsSrc = "alle";
  function drawNews() {
    const items = newsData.items.filter((n) => newsSrc === "alle" || n.source === newsSrc);
    const gestern = addDays(TODAY, -1), tagVon = (n) => !n.date ? "" : /^\d{4}-\d\d-\d\d$/.test(n.date) ? n.date : viennaISO(new Date(n.date));
    const gruppen = [["Heute", (d) => d >= TODAY], ["Gestern", (d) => d === gestern], ["Ältere Meldungen", (d) => d < gestern]];
    $("#news-liste").innerHTML = gruppen.map(([name, pass]) => {
      const g = items.filter((n) => pass(tagVon(n)));
      return g.length ? karte(name, liste(g.map((n) => newsZeile(n, { teaser: true, gruppe: true })))) : "";
    }).join("") || `<p class="empty">Keine aktuellen Meldungen von dieser Quelle.</p>`;
  }
  // Sportmeldungen gehören in den Reiter Sport: markiert vom Scraper ("sport") oder dort schon gelistet
  async function nonSport(items) {
    const sp = await load("sport");
    const urls = new Set(((sp && sp.data && sp.data.news) || []).map((n) => n.url));
    return items.filter((n) => !n.sport && !urls.has(n.url));
  }
  async function renderNews() {
    const j = await load("news");
    if (!j) { $("#news-liste").innerHTML = `<p class="empty">Nachrichten konnten nicht geladen werden.</p>`; return; }
    newsData = Array.isArray(j.data) ? { items: j.data, sources: [] } : { ...j.data };   // altes Format abfangen
    newsData.items = await nonSport(newsData.items);
    const counts = {};
    newsData.items.forEach((n) => (counts[n.source] = (counts[n.source] || 0) + 1));
    const names = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
    $("#news-src").innerHTML = ["alle", ...names].map((n) =>
      `<button class="chip ${n === newsSrc ? "on" : ""}" data-src="${esc(n)}">${n === "alle" ? "Alle" : esc(n)}${n === "alle" ? "" : ` <small>${counts[n]}</small>`}</button>`).join("");
    $("#news-src").onclick = (e) => {
      const b = e.target.closest("[data-src]"); if (!b) return;
      newsSrc = b.dataset.src;
      $$("#news-src .chip").forEach((c) => c.classList.toggle("on", c === b));
      drawNews();
    };
    const srcLinks = (newsData.sources || []).map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a>`).join(", ");
    $("#news-meta").innerHTML = `Sportmeldungen stehen im Bereich <a href="#sport">Sport</a>. Stand: ${fmtTime(j.updated)} Uhr${srcLinks ? ". Quellen: " + srcLinks : ""}`;
    drawNews();
  }

  // ------------------------------------------------------------------ G'schichten
  async function renderGschichten() {
    const [own, yt] = await Promise.all([load("geschichten"), load("youtube")]);
    if (own?.instagram) $("#gs-ig").href = own.instagram;
    if (own?.youtube) $("#gs-yt").href = own.youtube;
    if (own?.intro) setSub("gschichten", own.intro);
    const list = [...(own?.stories || []), ...((yt?.data) || [])]
      .filter((s, i, a) => a.findIndex((x) => x.url === s.url && s.url) === i)
      .sort((a, b) => (b.date || "").localeCompare(a.date || ""));
    const [neu, ...rest] = list;
    const tag = (s) => s.date ? fmtDate(s.date.slice(0, 10), { day: "numeric", month: "long", year: "numeric" }) : "";
    $("#stories").innerHTML = neu ? `<a class="film" href="${esc(neu.url)}" target="_blank" rel="noopener">${neu.thumbnail ? `<img src="${esc(neu.thumbnail)}" alt="">` : ""}
        <div><h2>${esc(ohneEmoji(neu.title))}</h2><p>${esc([ohneEmoji(neu.teaser || ""), [tag(neu), neu.platform].filter(Boolean).join(", ")].filter(Boolean).join(" "))}</p></div></a>` +
      (rest.length ? karte("Weitere Geschichten", liste(rest.map((s) => filmZeile(s, true)))) : "") : `<p class="empty">Bald gibt's hier Geschichten.</p>`;
  }
  const ohneEmoji = (s) => String(s || "").replace(/[\p{Extended_Pictographic}\uFE0F\u200D]/gu, "").replace(/\s{2,}/g, " ").trim();
  const filmZeile = (s, bild = false) => zeile(s.date ? fmtDate(s.date.slice(0, 10), { day: "numeric", month: "numeric" }) : "", linkT(ohneEmoji(s.title), s.url), esc(ohneEmoji(s.teaser || s.platform || "")),
    { kurz: true, cls: bild && s.thumbnail ? "bild" : "", nach: bild && s.thumbnail ? `<img src="${esc(s.thumbnail)}" alt="" loading="lazy">` : "" });

  // ------------------------------------------------------------------ Offline: letzter Stand bleibt verfügbar
  if ("serviceWorker" in navigator && location.protocol === "https:" && !/claude|claudeusercontent/.test(location.hostname)) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }

  // Ansicht alle 5 Minuten (und beim Zurückkehren in die App) auffrischen,
  // damit Vergangenes auch bei offener Seite verschwindet
  async function refreshTime() {
    if (document.hidden) return;
    await syncClock();
    if (viennaISO() !== TODAY) { location.reload(); return; }   // neuer Tag
    const tab = location.hash.slice(1) || "start";
    if (tab === "kino" && kinoData) drawKino();
    else if (tab === "events" || tab === "start") RENDER[tab]();
  }
  setInterval(refreshTime, 5 * 60 * 1000);
  document.addEventListener("visibilitychange", refreshTime);

  // ------------------------------------------------------------------ Karte (Leaflet; basemap.at grau, OpenStreetMap, Luftbild)
  // Leaflet liegt im eigenen Repository (vendor/leaflet) und wird erst beim Öffnen des Bereichs geladen.
  // Die Kartenbilder werden per CSS-Filter an das Farbschema angepasst (style.css: --karte-grau, --karte-osm).
  let map = null, mapFocus = null, meMarker = null, standort = null, pins = null, orteAlle = [], gewaehlt = null;
  const mapAn = new Set(["mittag", "apotheke", "markt", "parken"]);
  // Art → [Farbbereich, Symbol]
  const ORT = { mittag: ["mittag", "mittag"], apotheke: ["dienst", "dienst"], markt: ["produkte", "markt"], parken: ["verkehr", "parken"], sport: ["sport", "sport"], produkte: ["produkte", "produkte"], lokale: ["mittag", "mittag"] };
  const loadAsset = (tag, attrs) => new Promise((ok, err) => {
    const el = document.createElement(tag); Object.assign(el, attrs); el.onload = ok; el.onerror = err; document.head.appendChild(el);
  });
  async function leaflet() {
    if (window.L) return;
    await Promise.all([loadAsset("link", { rel: "stylesheet", href: "vendor/leaflet/leaflet.css" }),
      loadAsset("script", { src: "vendor/leaflet/leaflet.js" })]);
  }
  const route = (lat, lon) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
  const isoDow = () => { const d = new Date(TODAY + "T12:00:00").getDay(); return d === 0 ? 7 : d; };
  function marketOpen(m) {
    if (!m.days.includes(isoDow())) return null;
    const hm = nowHM();
    return hm < m.from ? "heute ab " + m.from : hm < m.to ? "jetzt geöffnet" : "heute vorbei";
  }
  const telAct = (p) => p ? act("anruf", "Anrufen", telNr(p), { attr: ` title="${esc(p)}"` }) : "";

  // Alle Orte für Karte und Liste einsammeln: { art, name, lat, lon, sub, html, acts }
  function sammleOrte(mn, ap, orte, ga) {
    const out = [], o = orte || {};
    let lunchDay = "", apoName = "";
    if (mn) {
      const days = [{ date: mn.date, restaurants: mn.restaurants }, ...(mn.next_days || [])].filter((d) => d.date >= TODAY);
      const day = days.find((d) => d.date === TODAY && d.restaurants.some((r) => r.status === "menu")) || days.find((d) => d.restaurants.some((r) => r.status === "menu"));
      if (day) {
        lunchDay = dayName(day.date);
        const fv = store.get("favs", []);
        day.restaurants.filter((r) => r.status === "menu" && r.lat).forEach((r) => {
          const preis = r.dishes.some((d) => d.price);
          out.push({ art: "mittag", name: r.name, lat: r.lat, lon: r.lon, fav: fv.includes(r.name.toLowerCase()), sub: `Menü ${esc(lunchDay)}${r.menu_price ? `, ${euroPreis(r.menu_price)}` : ""}`,
            html: liste(r.dishes.slice(0, 3).map((d) => zeile(preis ? (d.price ? euroPreis(d.price) : "") : null, esc(kurzName(d))))),
            acts: act("mittag", "Alle Gerichte", "#mittag", { attr: ` data-q="${esc(r.name)}"` }) + (r.website ? act("web", "Website", r.website) : "") });
        });
      }
    }
    if (ap) {                                                                            // Dienst läuft bis 8 Uhr früh
      const dutyDay = nowHM() < "08:00" ? addDays(TODAY, -1) : TODAY;
      const cur = dutiesOf(ap).find((x) => x.date === dutyDay), pos = cur && (o.apotheken || {})[cur.name];
      if (pos) { apoName = cur.name; out.push({ art: "apotheke", name: cur.name, lat: pos[0], lon: pos[1], sub: "Apotheke im Dienst, bis 8 Uhr früh", html: cur.address ? `<p class="z-s">${esc(cur.address)}</p>` : "", acts: telAct(cur.phone) }); }
    }
    (o.maerkte || []).forEach((m) => {
      const st = marketOpen(m), days = m.days.map((d) => ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][d - 1]).join(" und ");
      out.push({ art: "markt", name: m.name, lat: m.lat, lon: m.lon, sub: `${days}, ${m.from} bis ${m.to} Uhr${st ? `, ${st}` : ""}`, html: `<p class="z-s">${esc(m.where)}${m.note ? `, ${esc(m.note)}` : ""}</p>`, acts: act("web", "Infos der Stadt", m.url) });
    });
    (o.parken || []).forEach((p) => out.push({ art: "parken", name: p.name, lat: p.lat, lon: p.lon, sub: esc(p.address), acts: act("web", "Tarife", p.url) }));      // ohne Live-Belegung: keine offenen Daten
    (o.sportplaetze || []).forEach((c) => out.push({ art: "sport", name: c.name, lat: c.lat, lon: c.lon, sub: esc(c.address), html: `<p class="z-s">${esc(c.info || "")}${inSeason(c.saison) ? "" : " (Winterpause)"}</p>`,
      acts: (c.buchen || []).map((b) => act("kalender", b.label, b.url)).join("") + telAct(c.phone) }));
    (o.freizeit || []).filter((x) => x.lat).forEach((x) => out.push({ art: "sport", name: x.name, lat: x.lat, lon: x.lon, sub: esc(x.address || KAT[x.kat] || ""), html: `<p class="z-s">${esc(x.info || "")}</p>`,
      acts: (x.links || []).filter((l) => safeUrl(l.url)).slice(0, 2).map((l) => act(ART[l.art] || "web", l.label, l.url)).join("") }));
    (o.produkte || []).forEach((x) => out.push({ art: "produkte", name: x.name, lat: x.lat, lon: x.lon, sub: esc(x.address), html: `<p class="z-s">${esc(x.info)}</p>`, acts: telAct(x.phone) + (webUrl(x.url) ? act("web", "Website", x.url) : "") }));
    if (ga) {
      gastro = ga;
      const schon = new Set(out.filter((x) => x.art === "mittag").map((x) => x.name));      // mit Mittagsmenü schon auf der Karte
      ga.lokale.filter((x) => x.lat && !schon.has(x.name) && !schon.has(x.menu)).forEach((x) => {
        const st = lokalStatus(x), wann = { offen: `geöffnet${st.rest === 999 ? "" : " " + st.text}`, spaeter: `öffnet um ${(st.text || "").slice(3)}`, zu: "jetzt geschlossen" }[st.art];
        out.push({ art: "lokale", name: x.name, lat: x.lat, lon: x.lon, sub: [LOKAL[x.art], wann].filter(Boolean).join(", "), html: `<p class="z-s">${esc([x.address, x.hinweis].filter(Boolean).join(". "))}</p>`,
          acts: telAct(x.phone) + (x.website ? act("web", "Website", x.website) : "") });
      });
    }
    return { out, lunchDay, apoName };
  }

  // Punkte zeichnen; nahe beieinander liegende werden zu einem Punkt mit Zahl zusammengefasst
  function zeichnePins() {
    if (!map) return;
    pins.clearLayers();
    const z = map.getZoom(), frei = orteAlle.filter((x) => x === gewaehlt || mapAn.has(x.art)), gruppen = [];
    frei.sort((a, b) => (b === gewaehlt) - (a === gewaehlt)).forEach((x) => {
      const p = map.project([x.lat, x.lon], z);
      const g = x === gewaehlt ? null : gruppen.find((k) => k.orte[0] !== gewaehlt && Math.hypot(k.p.x - p.x, k.p.y - p.y) < (z >= 17 ? 12 : 30));
      g ? g.orte.push(x) : gruppen.push({ p, orte: [x] });
    });
    gruppen.forEach((g) => {
      const x = g.orte[0], viele = g.orte.length > 1, sel = x === gewaehlt, size = sel ? 50 : viele ? 40 : 36, [farbe, symbol] = ORT[x.art];
      const lat = g.orte.reduce((s, o) => s + o.lat, 0) / g.orte.length, lon = g.orte.reduce((s, o) => s + o.lon, 0) / g.orte.length;
      const name = viele ? `${g.orte.length} Orte: ${g.orte.map((o) => o.name).join(", ")}` : x.name;
      L.marker([lat, lon], { title: name, alt: name, zIndexOffset: sel ? 900 : x.art === "apotheke" ? 500 : 0,
        icon: L.divIcon({ className: "", iconSize: [size, size], html: viele ? `<span class="pin viele">${g.orte.length}</span>` : `<span class="pin a-${farbe}${sel ? " gewaehlt" : ""}${x.fav ? " fav" : ""}">${ic(symbol)}</span>` }) })
        .on("click", () => {
          if (!viele) return waehleOrt(x);
          const b = L.latLngBounds(g.orte.map((o) => [o.lat, o.lon]));
          if (map.getZoom() >= 17 || b.getNorthEast().distanceTo(b.getSouthWest()) < 25) zeigeAuswahl(g.orte); else map.fitBounds(b.pad(0.4), { maxZoom: 17 });
        }).addTo(pins);
    });
  }
  const zuBtn = `<button type="button" class="zu" aria-label="Schließen">${ic("zu")}</button>`;
  const ortBtn = (x, titel = esc(x.name)) => `<button type="button" class="ortbtn" data-ort="${orteAlle.indexOf(x)}">${titel}</button>`;
  function zeigeAuswahl(list) {
    $("#map-card").innerHTML = zuBtn + `<h3>${list.length} Orte an dieser Stelle</h3>` + liste(list.map((x) => zeile(null, ortBtn(x), x.sub)));
    $("#map-card").hidden = false;
  }
  function waehleOrt(x, zoom) {
    gewaehlt = x;
    $("#map-card").hidden = !x;
    if (x) {
      $("#map-card").innerHTML = `${zuBtn}<h3>${esc(x.name)}</h3><div class="z-s">${x.sub}</div>${x.html || ""}<div class="acts">${act("route", "Route", route(x.lat, x.lon), { haupt: true })}${x.acts || ""}</div>`;
      // Punkt oberhalb der Karte mit den Angaben zeigen
      const z = zoom || Math.max(map.getZoom(), 15), p = map.project([x.lat, x.lon], z).add([0, Math.min(($("#map-card").offsetHeight + 28) / 2, map.getSize().y / 2 - 40)]);      // Mitte der freien Fläche
      map.setView(map.unproject(p, z), z, { animate: !zoom });
    }
    zeichnePins();
  }
  function zeichneListe() {
    const von = standort || [46.6143, 13.8463];
    const list = orteAlle.filter((x) => mapAn.has(x.art)).map((x) => ({ x, d: km(von, [x.lat, x.lon]) })).sort((a, b) => a.d - b.d).slice(0, 40);
    $(".map-liste h2").textContent = standort ? "In deiner Nähe" : "In der Innenstadt und rundherum";
    $("#map-list").innerHTML = list.map(({ x, d }) => zeile(sq(ORT[x.art][0], ORT[x.art][1]), ortBtn(x), `${standort ? `${d < 1 ? Math.round(d * 100) * 10 + " m" : d.toFixed(1).replace(".", ",") + " km"}, ` : ""}${x.sub}`)).join("") || `<li class="empty">Oben auswählen, was die Karte zeigen soll.</li>`;
  }

  async function renderKarte() {
    $("#map-meta").textContent = "Karte wird geladen …";
    try { await leaflet(); } catch (e) { $("#map-meta").textContent = "Karte konnte nicht geladen werden."; return; }
    const [mn, ap, orte, ga] = await Promise.all(["menus", "apotheke", "orte", "gastro"].map(load));
    map = L.map("map", { zoomControl: false, attributionControl: true, minZoom: 10, maxZoom: 19 }).setView([46.6143, 13.8463], 15);
    map.attributionControl.setPrefix(false);
    const OSM = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>-Mitwirkende';
    const BMAP = 'Datenquelle: <a href="https://basemap.at" target="_blank" rel="noopener">basemap.at</a>';
    const bases = {
      "Stadtplan": L.tileLayer("https://mapsneu.wien.gv.at/basemap/bmapgrau/normal/google3857/{z}/{y}/{x}.png", { maxZoom: 19, attribution: BMAP, className: "tiles-grau" }),
      "OpenStreetMap": L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: OSM, className: "tiles-osm" }),
      "Luftbild": L.tileLayer("https://mapsneu.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{z}/{y}/{x}.jpeg", { maxZoom: 19, attribution: BMAP }),
    };
    (bases[store.get("mapBase", "Stadtplan")] || bases.Stadtplan).addTo(map);
    map.on("baselayerchange", (e) => store.set("mapBase", e.name));
    const Standort = L.Control.extend({ options: { position: "topright" }, onAdd() {
      const b = L.DomUtil.create("button", "map-knopf"); b.type = "button"; b.id = "map-me"; b.title = "Meinen Standort zeigen"; b.setAttribute("aria-label", b.title); b.innerHTML = ic("ort");
      L.DomEvent.disableClickPropagation(b); b.addEventListener("click", zeigeStandort); return b; } });
    new Standort().addTo(map);
    L.control.layers(bases, null, { position: "topright" }).addTo(map);
    const lt = $("#map .leaflet-control-layers-toggle"); lt.innerHTML = ic("ebene"); lt.title = "Kartenart wählen"; lt.setAttribute("aria-label", lt.title);
    L.control.zoom({ position: "topright", zoomInTitle: "Vergrößern", zoomOutTitle: "Verkleinern" }).addTo(map);
    pins = L.layerGroup().addTo(map);
    const { out, lunchDay, apoName } = sammleOrte(mn, ap, orte, ga);
    orteAlle = out;
    const lokale = out.filter((x) => x.art === "mittag");
    $("#map-meta").textContent = `${lokale.length} ${lokale.length === 1 ? "Lokal" : "Lokale"} mit Mittagsmenü${lunchDay ? " " + lunchDay.replace(/\.$/, "") : ""}${apoName ? `. Apotheke im Dienst: ${apoName}` : ""}. Parkhäuser ohne Live-Belegung.`;
    setSub("karte", lokale.length ? `${lokale.length} ${lokale.length === 1 ? "Lokal" : "Lokale"} mit Mittagsmenü ${lunchDay}` : BEREICH.karte[1]);
// Ausschnitt: Lokale in der Stadt; weiter entfernte (Wernberg, Faaker See) beim Herauszoomen
    const mitte = [46.6143, 13.8463], nah = lokale.filter((x) => km(mitte, [x.lat, x.lon]) < 2.2);
    if (lokale.length) map.fitBounds(L.latLngBounds((nah.length ? nah : lokale).map((x) => [x.lat, x.lon]).concat([mitte])).pad(0.04), { maxZoom: 15, animate: false });      // ohne Animation: sonst ginge ein schneller Tipp verloren
    map.on("zoomend", zeichnePins);
    map.on("click", () => waehleOrt(null));
    zeichnePins(); zeichneListe();
    mapShown();
  }

  function mapShown() {
    if (!map) return;
    setTimeout(() => {
      map.invalidateSize();
      const x = mapFocus && orteAlle.find((o) => o.name === mapFocus);
      if (x) waehleOrt(x, x.art === "mittag" ? 17 : 15);
      mapFocus = null;
    }, 60);
  }

  $("#map-layers").addEventListener("click", (e) => {
    const b = e.target.closest("[data-layer]");
    if (!b) return;
    const k = b.dataset.layer, on = !mapAn.has(k);
    on ? mapAn.add(k) : mapAn.delete(k);
    b.classList.toggle("on", on); b.setAttribute("aria-pressed", on);
    if (!map) return;                                   // Karte lädt noch: die Auswahl gilt, sobald sie da ist
    if (!on && gewaehlt && gewaehlt.art === k) waehleOrt(null); else zeichnePins();
    zeichneListe();
  });
  function zeigeStandort(e) {
    if (!map || !navigator.geolocation) return;
    const btn = e.currentTarget;
    navigator.geolocation.getCurrentPosition((p) => {
      standort = [p.coords.latitude, p.coords.longitude];
      if (meMarker) meMarker.setLatLng(standort); else meMarker = L.circleMarker(standort, { radius: 9, color: "#fff", weight: 3, fillColor: "#1f5c7a", fillOpacity: 1 }).addTo(map);
      map.setView(standort, 16); btn.classList.add("on"); zeichneListe();
    }, () => alert("Standort nicht verfügbar."), { timeout: 8000, maximumAge: 300000 });
  }
  $(".kartenplatz").addEventListener("click", (e) => {
    if (e.target.closest(".zu")) return waehleOrt(null);
    const o = e.target.closest("[data-ort]");
    if (o) { waehleOrt(orteAlle[+o.dataset.ort]); if (!o.closest("#map-card")) $("#map-wrap").scrollIntoView({ block: "nearest" }); return; }
    const a = e.target.closest("[data-q]");             // „Alle Gerichte“: zum Bereich Menü, nach dem Lokal gesucht
    if (a) { $("#q").value = a.dataset.q; menus && setOffen(false); }
  });

  const RENDER = { start: renderStart, mittag: renderMittag, karte: renderKarte, events: renderEvents, kino: renderKino, sport: renderSport, verkehr: renderVerkehr, news: renderNews, gschichten: renderGschichten, produkte: renderProdukte, mehr: () => {} };
  // erst die Uhr abgleichen, dann anzeigen
  syncClock().finally(() => { TODAY = viennaISO(); show(location.hash.slice(1) || "start"); });
})();
