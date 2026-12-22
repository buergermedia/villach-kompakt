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

  // „Mein Gericht“: eigene Stichwörter (nur auf diesem Gerät gespeichert); passende Gerichte werden markiert
  let alertWords = store.get("dishAlerts", []);
  const fold = (s) => (s || "").toLowerCase().replace(/ä/g, "a").replace(/ö/g, "o").replace(/ü/g, "u").replace(/ß/g, "ss");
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
  const showToday = () => ($("#today").textContent = `Villach · ${fmtDate(TODAY, { weekday: "long", day: "numeric", month: "long" })}`);
  showToday();

  const load = (name) => fetch(`data/${name}.json?t=${Date.now() / 60000 | 0}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);

  // ------------------------------------------------------------------ Tabs
  const TABS = ["start", "mittag", "karte", "events", "kino", "sport", "verkehr", "news", "gschichten", "produkte"];   // „produkte“ ohne eigenen Reiter (Kachel auf der Startseite)
  const loaded = {};
  function show(tab) {
    if (!TABS.includes(tab)) tab = "start";
    $$(".view").forEach((v) => (v.hidden = v.id !== `view-${tab}`));
    $$(".tabs a").forEach((a) => a.classList.toggle("active", a.dataset.tab === tab));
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
      try { gc.count({ path: "/" + tab, title: document.title + " – " + tab }); } catch (e) { /* Zählung darf nie stören */ }
    } else if (tries < 20) setTimeout(() => countView(tab, tries + 1), 500);
  }
  window.addEventListener("hashchange", () => show(location.hash.slice(1)));
  // Links mit data-goto (z. B. „Platz buchen“): nach dem Reiterwechsel zum Abschnitt scrollen
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-goto]");
    if (!a) return;
    const sport = a.dataset.sport || "";
    setTimeout(() => {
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
  const tile = (id, icon, title, link, body, more) => `
    <section class="tile" id="t-${id}">
      <a class="tile-head" href="#${link}"><span>${icon} ${esc(title)}</span><span class="go">›</span></a>
      <div class="tile-body">${body}</div>
      ${more ? `<a class="tile-more" href="#${link}">${esc(more)} →</a>` : ""}
    </section>`;

  // ------------------------------------------------------------------ Wetter (MET Norway)
  function drawWeather(j) {
    const w = j && j.data, el = $("#wx");
    if (!w || !w.days || !w.days.length || !el) return;
    const today = w.days.find((d) => d.date === TODAY) || w.days[0];
    const next = w.days.filter((d) => d.date > today.date).slice(0, 3);
    const rain = (d) => d.rain_mm >= 0.5 ? `<span class="wx-r">${String(d.rain_mm).replace(".", ",")} mm</span>` : "";
    el.className = "wx";
    el.innerHTML = `<div class="wx-now" title="${esc(w.now.text)}"><span class="wx-i">${w.now.icon}</span><b>${w.now.temp}°</b>
        <small>${today.max}° / ${today.min}°<br>${esc(w.now.text)}</small></div>
      <div class="wx-days">${next.map((d) => `<div title="${esc(d.text)}"><small>${fmtDate(d.date, { weekday: "short" }).replace(".", "")}</small>
        <span class="wx-i">${d.icon}</span><span>${d.max}°<em>${d.min}°</em></span>${rain(d)}</div>`).join("")}</div>
      <span class="wx-src">Wetter: <a href="${esc(w.credit.url)}" target="_blank" rel="noopener">MET Norway</a> · <a href="https://creativecommons.org/licenses/by/4.0/deed.de" target="_blank" rel="noopener">CC BY 4.0</a></span>`;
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
    return `<p class="stale" role="note">⏳ Stand ${d === TODAY ? "heute" : fmtDate(d, { day: "numeric", month: "numeric" })}, ${fmtTime(j.updated)} Uhr – evtl. nicht aktuell</p>`;
  }

  // Schnellzugriffe: nur offizielle Seiten bzw. direkte Buchungsseiten
  const QUICK = [
    ["Buchen & Termine", [
      ["🎾", "Tennis & Padel buchen", "#sport", "courts"],
      ["🗓", "Termin im Rathaus", "https://villach.at/Stadt-Service/Online-Termine"],
      ["🎟", "VSV-Tickets", "VSV_TICKETS"],
    ]],
    ["Stadt-Service", [
      ["🗑", "Müllkalender", "https://villach.at/stadt-service/abfall/muellkalender"],
      ["📋", "Dienstleistungen A–Z", "https://villach.at/Stadt-Service/Dienstleistungen-A-Z"],
      ["📝", "Formulare", "https://villach.at/Stadt-Service/Formulare-A-Z"],
      ["📌", "Amtstafel", "https://villach.at/Stadt-Service/Amtstafel"],
      ["👁", "Augen auf! Mangel melden", "https://www.augenaufvillach.at"],
    ]],
    ["Unterwegs", [
      ["🚌", "Stadtbus BUS:SI", "https://villach.at/bussi"],
      ["🕒", "Fahrpläne Kärntner Linien", "https://www.kaerntner-linien.at/fahrplaene-linien/fahrplanportal/"],
      ["🚆", "ÖBB-Fahrplan", "https://fahrplan.oebb.at/"],
      ["🅿️", "Parken & Verkehr", "https://villach.at/Stadt-Service/Parken-und-Verkehr"],
    ]],
  ];
  const NOTRUF = [["112", "Euro-Notruf"], ["144", "Rettung"], ["122", "Feuerwehr"], ["133", "Polizei"], ["140", "Bergrettung"], ["141", "Ärztenotdienst"], ["1450", "Gesundheitsberatung"], ["1455", "Apothekenruf"]];
  function quickTile(tickets) {
    const link = ([icon, label, href, goto]) => {
      if (href === "VSV_TICKETS") { if (!tickets) return ""; href = tickets; }
      const ext = /^https?:/.test(href);
      return `<a class="ql" href="${esc(href)}"${ext ? ' target="_blank" rel="noopener"' : ""}${goto ? ` data-goto="${goto}"` : ""}><span aria-hidden="true">${icon}</span>${esc(label)}</a>`;
    };
    return `<section class="tile wide quick" id="t-quick" aria-label="Schnellzugriffe">
      <div class="tile-head"><span>⚡ Schnellzugriffe</span></div>
      <div class="tile-body quick-grid">${QUICK.map(([title, items]) => `<div><h3>${esc(title)}</h3><div class="ql-list">${items.map(link).join("")}</div></div>`).join("")}</div>
      <div class="notruf" aria-label="Notrufnummern"><b>Notruf</b>${NOTRUF.map(([n, l]) => `<a href="tel:${n}"><b>${n}</b> ${esc(l)}</a>`).join("")}</div>
    </section>`;
  }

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
    return tile("wochenende", "🎉", dow === 6 ? "Morgen, Sonntag" : "Am Wochenende", "events",
      `<ul class="mini">${pick.map((e) => `<li><b>${fmtDate(e.date, { weekday: "short" })} ${e.time ? esc(e.time) : "ganztags"}</b><span>${esc(e.title)}${e.location ? ` · ${esc(e.location)}` : ""}</span></li>`).join("")}</ul>`,
      `${list.length} Termine`);
  }

  // Sport & Freizeit: Plätze zum Buchen
  function leisureTile(orte) {
    const c = (orte && orte.sportplaetze) || [];
    if (!c.length) return "";
    const n = (k) => c.filter((x) => x.sport.includes(k)).length;
    return `<section class="tile" id="t-freizeit">
      <a class="tile-head" href="#sport" data-goto="courts"><span>🎾 Sport & Freizeit</span><span class="go">›</span></a>
      <div class="tile-body">
        <p class="tile-lead"><b>${c.length}</b> Anlagen online buchbar</p>
        <p class="tile-sub">Tennis: ${n("tennis")} · Padel: ${n("padel")} – Villach, Annenheim, Faaker See</p>
        <div class="ql-list"><a class="ql" href="#sport" data-goto="courts" data-sport="tennis">🎾 Tennis</a><a class="ql" href="#sport" data-goto="courts" data-sport="padel">🏓 Padel</a><a class="ql" href="#sport" data-goto="freizeit">⛸ Eis, Baden, Berg …</a></div>
      </div>
    </section>`;
  }

  // Produkte von hier: Hersteller aus Villach und Umgebung (orte.json → produkte)
  const PKAT = { kaffee: ["☕", "Kaffee"], getraenke: ["🍺", "Bier, Wein & Säfte"], fleisch: ["🥩", "Fleisch & Wurst"], suess: ["🍰", "Süßes"], handwerk: ["💍", "Handwerk"], abhof: ["🥚", "Ab Hof"] };
  const webUrl = (u) => /^https?:\/\//.test(u || "") ? u : "";
  const telLink = (p) => `<a class="maplink" href="tel:${esc(p.replace(/[^+\d]/g, ""))}">📞 ${esc(p)}</a>`;
  function productsTile(orte) {
    const c = (orte && orte.produkte) || [];
    if (!c.length) return "";
    return `<section class="tile" id="t-produkte">
      <a class="tile-head" href="#produkte"><span>🧺 Produkte von hier</span><span class="go">›</span></a>
      <div class="tile-body">
        <p class="tile-lead"><b>${c.length}</b> Hersteller aus Villach und Umgebung</p>
        <div class="ql-list">${Object.entries(PKAT).map(([k, [ic, l]]) => `<a class="ql" href="#produkte" data-pkat="${k}">${ic} ${esc(l)}</a>`).join("")}</div>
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
    $("#prod-kat").innerHTML = [["", ["", "Alle"]], ...Object.entries(PKAT)].map(([k, [ic, l]]) =>
      `<button class="chip${k === prodKat ? " on" : ""}" data-pkat="${k}" aria-pressed="${k === prodKat}">${ic} ${esc(l)}</button>`).join("");
    const list = all.filter((x) => !prodKat || x.kat === prodKat).sort((a, b) => a.name.localeCompare(b.name, "de"));
    $("#prod").innerHTML = list.map((x) => {
      const [ic, l] = PKAT[x.kat] || ["🧺", ""], city = /villach\.at\/abhof/.test(x.url || "");
      return `<div class="court">
        <div class="court-top"><span class="ctag fz">${ic} ${esc(l)}</span></div>
        <h3>${esc(x.name)}</h3><p class="court-sub">${esc(x.address)}</p><p class="court-info">${esc(x.info)}</p>
        <div class="court-actions">${webUrl(x.url) ? `<a class="btn" href="${esc(x.url)}" target="_blank" rel="noopener">${city ? "Ab-Hof-Seite der Stadt" : "Website"}</a>` : ""}${x.phone ? telLink(x.phone) : ""}
          <a class="maplink" href="#karte" data-map="${esc(x.name)}">🗺 Karte</a><a class="maplink" href="https://www.google.com/maps/dir/?api=1&destination=${x.lat},${x.lon}" target="_blank" rel="noopener">Route</a></div>
      </div>`;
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
    const h = +nowHM().slice(0, 2);
    const greet = h < 11 ? "Guten Morgen" : h < 14 ? "Mahlzeit" : h < 18 ? "Schönen Nachmittag" : "Guten Abend";
    $("#hello").innerHTML = `<div><h1>${greet}, Villach!</h1><p>${fmtDate(TODAY, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}</p></div><div id="wx"></div>`;
    const [mn, ev, ki, sp, tr, nw, gs, wx, ap, fu, wn, nd, orte] = await Promise.all(["menus", "events", "kino", "sport", "traffic", "news", "geschichten", "weather", "apotheke", "sprit", "warnungen", "notdienst", "orte"].map(load));
    drawWeather(wx);
    if (wx) $("#wx")?.insertAdjacentHTML("beforeend", staleNote(wx, 10));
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
          add(lunchTime ? 91 : 62, tile("alert", "🔔", `Dein Gericht ${label}`, "mittag",
            `<ul class="mini">${hits.slice(0, 6).map(({ r, d }) => `<li><b>${esc(r.name)}</b><span>${esc((d.lines || [])[0] || "")}${d.price ? ` · ${esc(d.price)}` : ""}</span></li>`).join("")}</ul>`,
            hits.length > 6 ? `Alle ${hits.length} Treffer` : "Zu den Menüs"));
        }
        add(lunchTime ? 90 : hm < "10:00" && !offDay ? 70 : 15, tile("mittag", "🍽", `Mittag ${label}`, "mittag",
          `<p class="tile-lead"><b>${open.length}</b> Lokale mit Mittagsmenü${day.date !== TODAY ? " <span class=\"pre\">Vorschau</span>" : ""}</p>
           <ul class="mini menu-mini">${open.slice(0, 8).map((r) => {
             const ds = r.dishes || [];
             const starter = (x) => /vorspeise|suppe|salat|dessert|nachspeise|nachtisch/i.test(x.label || "") ||
               /^(tages)?suppe|^(menü)?salat|^suppe oder/i.test(((x.lines || [])[0] || "").trim());
             const d = ds.find((x) => !starter(x)) || ds[0];
             const line = d ? (d.lines || [])[0] : "";
             return `<li><b>${favs.includes(r.name.toLowerCase()) ? "★ " : ""}${esc(r.name)}</b><span>${esc(line || "")}${d && d.price ? ` · ${esc(d.price)}` : ""}</span></li>`;
           }).join("")}</ul>${staleNote(mn, 30)}`, "Alle Menüs"));
      } else {
        add(lunchTime ? 60 : 12, tile("mittag", "🍽", "Mittag", "mittag", `<p class="tile-lead">${offDay ? "Sonn- oder Feiertag – die meisten Lokale haben kein Mittagsmenü." : "Heute noch keine Menüs – sie werden ab ca. 9 Uhr geladen."}</p>`, "Zu den Menüs"));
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
      add(today.length ? (evening ? 75 : hm >= "14:00" ? 68 : 52) : 30, tile("events", "🎭", !today.length ? "Demnächst" : next.length > today.length ? "Heute & morgen in Villach" : "Heute in Villach", "events",
        (next.length ? `<ul class="mini">${next.slice(0, 5).map((e) => `<li><b>${e.time ? esc(e.time) : "ganztags"}${e.date !== TODAY ? " · " + fmtDate(e.date, { weekday: "short", day: "numeric", month: "numeric" }) : ""}</b><span>${esc(e.title)}${e.location ? ` · ${esc(e.location)}` : ""}</span></li>`).join("")}</ul>`
          : `<p class="tile-lead">Keine Veranstaltungen gefunden.</p>`) + staleNote(ev, 36), `${(ev.data.upcoming || []).length} Termine ansehen`));
    }
    add(58, weekendTile(ev));

    // Verkehr
    if (tr) {
      const items = tr.data.items || [];
      const cur = items.filter((t) => t.section === "Aktuelle Störungen");
      const rush = !offDay && ((hm >= "06:00" && hm < "09:00") || (hm >= "15:00" && hm < "18:30"));
      const trafficPrio = cur.length ? (rush ? 88 : 64) : rush ? 55 : 32;
      add(trafficPrio, tile("verkehr", "🚗", "Verkehr", "verkehr",
        (cur.length
          ? `<p class="tile-lead warn">⚠️ <b>${cur.length}</b> aktuelle Störung${cur.length > 1 ? "en" : ""}</p><ul class="mini">${cur.slice(0, 2).map((t) => `<li><span>${esc(t.text.slice(0, 120))}${t.text.length > 120 ? " …" : ""}</span></li>`).join("")}</ul>`
          : `<p class="tile-lead ok">✅ Keine aktuellen Störungen</p>`) +
        `<p class="tile-sub">${items.length - cur.length} Baustellen & Hinweise im Raum Villach</p>` + staleNote(tr, 9), "Alle Meldungen"));
    }

    // VSV
    if (sp && sp.data.vsv) {
      const v = sp.data.vsv, g = (v.upcoming || [])[0] || v.next_home, last = v.last_game;
      const row = (sp.data.table || []).find((r) => r.short === (sp.data.team || "VSV"));
      const gameToday = !!(g && g.start && g.start.slice(0, 10) === TODAY);
      const fb = floorballNext(sp.data.floorball);
      const fbToday = fb.filter((x) => x.start.slice(0, 10) === TODAY);
      add(fbToday.length ? 86 : 0, fbToday.length ? tile("floorball", "🏑", "Floorball heute", "sport",
        `<ul class="mini">${fbToday.map((x) => `<li><b>${esc(x.start.slice(11, 16))} · ${esc(x.team)} ${vs(x)}</b><span>${x.home ? "Heimspiel" : "Auswärts"}${x.arena ? " · " + esc(x.arena) : ""}</span></li>`).join("")}</ul>`, "Spiele & Tabellen") : "");
      add(gameToday ? (hm < "22:30" ? 87 : 40) : g && g.start && g.start.slice(0, 10) === addDays(TODAY, 1) ? 48 : 34, tile("sport", "🏒", gameToday ? "VSV spielt heute" : "VSV", "sport",
        (g ? `<p class="tile-lead"><b>${g.home ? "Heim" : "Auswärts"} ${g.home ? "gegen" : "bei"} ${esc(g.opponent)}</b></p><p class="tile-sub">${gameWhen(g.start)}${g.arena ? " · " + esc(g.arena) : ""}</p>` : "") +
        `<p class="tile-sub">${row ? `Tabelle: Platz ${row.pos} · ${row.pts} Punkte` : ""}${last ? `${row ? " · " : ""}Zuletzt ${esc(last.score)} ${last.won ? "✓" : "✗"}` : ""}</p>${gameToday && g.home && g.tickets ? `<a class="btn small" href="${esc(g.tickets)}" target="_blank" rel="noopener">🎟 Tickets</a>` : ""}` +
        (fb.length && !fbToday.length ? `<p class="tile-sub fb-line">🏑 Floorball ${fmtDate(fb[0].start.slice(0, 10), { weekday: "short", day: "numeric", month: "numeric" })}: ${fb.filter((x) => x.start.slice(0, 10) === fb[0].start.slice(0, 10)).map((x) => `${esc(x.team)} ${vs(x)}, ${esc(x.start.slice(11, 16))}`).join(" · ")}</p>` : "") + staleNote(sp, 30), "Sport & Tabelle"));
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
      add(rest.length ? (hm >= "16:00" ? 60 : 22) : 8, tile("kino", "🎬", rest.length || !tomorrow.length ? "Heute im Kino" : "Morgen im Kino", "kino",
        shows.length ? `<ul class="mini">${shows.slice(0, 6).map((x) => `<li><b>${esc(x.t)}</b><span>${esc(x.title)} · ${esc(x.cinema.replace(/ Villach$/, ""))}</span></li>`).join("")}</ul>`
          : `<p class="tile-lead">Heute keine Vorstellungen mehr.</p>`, "Ganzes Programm"));
    }

    // News
    if (nw) {
      const items = await nonSport((Array.isArray(nw.data) ? nw.data : nw.data.items) || []);
      add(hm < "10:00" ? 72 : 46, tile("news", "📰", "Aus Villach", "news",
        `<ul class="mini news-mini">${items.slice(0, 5).map((n) => `<li><a href="${esc(n.url)}" target="_blank" rel="noopener">${esc(n.title)}</a><span>${esc(n.source)}${n.date ? " · " + ago(n.date) : ""}</span></li>`).join("")}</ul>${staleNote(nw, 12)}`, "Alle Nachrichten"));
    }

    // Drau G'schichten
    if (gs && (gs.stories || []).length) {
      const st = gs.stories[0];
      add(10, tile("gschichten", "🌊", "Drau G'schichten", "gschichten",
        `<p class="tile-lead"><b>${esc(st.title)}</b></p><p class="tile-sub">${esc(st.teaser || "")}</p>
         ${st.url ? `<a class="btn small" href="${esc(st.url)}" target="_blank" rel="noopener">▶ Reel ansehen</a>` : ""}`, "Alle G'schichten"));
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
    const maps = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(cur.name + ", " + (cur.address || "Villach"))}`;
    const next = list.filter((x) => x.date > dutyDay).slice(0, 3)
      .map((x) => `<li><b>${fmtDate(x.date, { weekday: "short", day: "numeric", month: "numeric" })}</b><span>${esc(x.name)}</span></li>`).join("");
    return `<section class="tile" id="t-apotheke">
      <div class="tile-head"><span>💊 Apotheke im Dienst</span></div>
      <div class="tile-body">
        <p class="tile-lead"><b>${esc(cur.name)}</b></p>
        <p class="tile-sub">${cur.address ? `<a href="${maps}" target="_blank" rel="noopener">${esc(cur.address)}</a>` : ""}${cur.phone ? ` · <a href="tel:${esc(cur.phone.replace(/[^+\d]/g, ""))}">${esc(cur.phone)}</a>` : ""}</p>
        <p class="tile-sub">${when}</p>
        ${cur.also ? `<p class="tile-sub">Ebenfalls im Dienst: <b>${esc(cur.also.name)}</b>, ${esc(cur.also.address)} · <a href="tel:${esc(cur.also.phone.replace(/[^+\d]/g, ""))}">${esc(cur.also.phone)}</a></p>` : ""}
        ${cur.differs && cur.source !== "reihenfolge" ? `<p class="stale" role="note">Die Quellen sind heute uneinig – bitte unter 1455 nachfragen.</p>` : ""}
        ${next ? `<details class="extras"><summary>＋ Apotheken der nächsten Tage</summary><ul class="mini">${next}</ul></details>` : ""}
        <p class="tile-sub small">${cur.source === "reihenfolge" ? "Laut Nachtdienstkalender berechnet, Tagesquelle nicht erreichbar · " : ""}Angaben ohne Gewähr · Apothekenruf <a href="tel:1455">1455</a> ·
          <a href="https://www.apothekerkammer.at" target="_blank" rel="noopener">Apothekerkammer</a> ·
          Quelle: <a href="https://www.perauapotheke.at/apothekenbereitschaft" target="_blank" rel="noopener">Bereitschaftskalender</a></p>
      </div>
    </section>`;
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
      return `<li class="w-${esc(w.color || "gelb")}"><b>${w.icon || "⚠️"} ${esc(w.type)} · Stufe ${esc(w.color || "gelb")}</b>
        <span>${active ? "jetzt" : "ab " + t(w.start)}${w.end ? " bis " + t(w.end) : ""}</span>
        ${w.text || more ? `<details><summary>Details</summary>${w.text ? `<p>${esc(w.text)}</p>` : ""}${more}</details>` : ""}</li>`;
    }).join("");
    return `<section class="tile wide warn-tile w-${color}" id="t-warnung">
      <div class="tile-head"><span>⚠️ Wetterwarnung für Villach</span></div>
      <div class="tile-body">
        <ul class="mini warn-list">${rows}</ul>
        <p class="tile-sub small">Datenquelle: <a href="https://data.hub.geosphere.at" target="_blank" rel="noopener">GeoSphere Austria - https://data.hub.geosphere.at</a> · <a href="https://creativecommons.org/licenses/by/4.0/deed.de" target="_blank" rel="noopener">CC BY 4.0</a></p>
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
    const block = (d) => `<p class="tile-lead">${label(d.date)}, ${fmtDate(d.date, { day: "numeric", month: "numeric" })}</p>
      <ul class="mini">${d.doctors.map((x) => `<li><b>${esc(x.area.replace(/ \/ Wernberg$/, ""))}</b><span>${x.name
        ? `${esc(x.name)} · ${x.from}–${x.to} Uhr${x.phone ? ` · <a href="tel:${esc(x.phone)}">${esc(x.phone.replace(/^(0\d{3})(\d+)$/, "$1 $2"))}</a>` : ""}`
        : `nicht besetzt – bitte <a href="tel:141">141</a>`}</span></li>`).join("")}</ul>`;
    return `<section class="tile" id="t-arzt">
      <div class="tile-head"><span>🩺 Ärztlicher Wochenenddienst</span></div>
      <div class="tile-body">
        ${shown.map(block).join("")}
        <p class="tile-sub small">Ärztenotdienst <a href="tel:141">141</a> · Gesundheitsberatung <a href="tel:1450">1450</a> · Notruf <a href="tel:144">144</a><br>
          Angaben ohne Gewähr · Quelle: <a href="https://www.aekktn.at/taetigkeit/bereitschaftsdienst/diensteinteilung" target="_blank" rel="noopener">Ärztekammer für Kärnten</a></p>
      </div>
    </section>`;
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
  function fuelTile(fu) {
    const d = fu && fu.data;
    if (!d || !(d.DIE || []).length && !(d.SUP || []).length) return "";
    const euro = (p) => p.toFixed(3).replace(".", ",") + " €";
    const col = (key, label) => {
      const list = d[key] || [];
      if (!list.length) return "";
      const rows = list.slice(0, 3).map((s) => {
        const op = stationOpen(s);
        const maps = `https://www.google.com/maps/search/?api=1&query=${s.lat},${s.lon}`;
        const name = /stadt villach$/i.test(s.name) ? s.name : s.name.replace(/ villach$/i, "");
        return `<li class="${op === false ? "closed" : ""}"><b>${euro(s.price)}${op === false ? " <small>jetzt zu</small>" : ""}</b>
          <a href="${maps}" target="_blank" rel="noopener" title="${esc(s.name)}">${esc(name)}</a>
          <span>${esc(s.address.replace(/, 95\d\d Villach$/i, "").replace(/([ -])Straße(?= )/, "$1Str."))}</span></li>`;
      }).join("");
      return `<div class="fuel-col"><p class="tile-lead"><b>${label}</b></p><ul class="mini">${rows}</ul></div>`;
    };
    const at = fu.updated ? new Date(fu.updated).toLocaleTimeString("de-AT", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Vienna" }) : "";
    return `<section class="tile" id="t-sprit">
      <div class="tile-head"><span>⛽ Sprit in Villach</span></div>
      <div class="tile-body">
        <div class="fuel-cols">${col("DIE", "Diesel")}${col("SUP", "Super 95")}</div>
        <p class="tile-sub small">${at ? `Stand ${at} Uhr · ` : ""}ohne Gewähr · Quelle:
          <a href="https://www.spritpreisrechner.at" target="_blank" rel="noopener">E-Control Spritpreisrechner</a></p>
      </div>
    </section>`;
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

  const svg = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
  const ICON = {
    web: svg('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>'),
    map: svg('<path d="M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.800 12 21 12 21z"/><circle cx="12" cy="9.500" r="2.500"/>'),
    chat: svg('<path d="M4 20l1.400-4A8 8 0 1 1 8.300 18.900z"/>'),
  };
  const footLink = (r) => {
    const u = r.website || r.source_url;
    return u ? `<a href="${esc(u)}" target="_blank" rel="noopener" title="${esc(hostOf(u))}">${ICON.web}${r.website ? "Website" : "Menü online"}</a>` : "";
  };

  function menuCard(r, q) {
    const fav = favs.has(keyOf(r));
    const maps = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(r.name + ", " + (r.address || r.town + " Villach"))}`;
    const dist = here && r.lat ? `<span class="dist">${km(here, [r.lat, r.lon]).toFixed(1).replace(".", ",")} km</span>` : "";
    const dishLi = (d, label = d.label) => {
      const [first, ...rest] = d.lines;
      const veg = !isStarter(d) && isVeg(d) ? `<span class="veg" title="vermutlich vegetarisch (automatisch erkannt)">🌱</span>` : "";
      const hit = dishHit(d);
      return `<li${hit ? ' class="hit"' : ""}><div>${label ? `<span class="lbl">${esc(label)}</span>` : ""}<span class="t1">${hit ? `<span class="bell" title="Mein Gericht">🔔</span>` : ""}${veg}${hl(first, q)}</span>${rest.length ? `<div class="t2">${hl(rest.join(" · "), q)}</div>` : ""}</div>${d.price ? `<span class="price">${esc(d.price)}</span>` : ""}</li>`;
    };
    const dishes = r.dishes.map((d) => dishLi(d)).join("");
    // Zusatzgerichte eingeklappt anhängen; offen, wenn „Mein Gericht“ oder die Suche darin etwas findet
    const ex = extrasOf(r);
    const exOpen = ex.some(dishHit) || (q && ex.some((d) => d.lines.join(" ").toLowerCase().includes(q.toLowerCase())));
    const extras = ex.length ? `<details class="extras"${exOpen ? " open" : ""}>
        <summary>＋ ${ex.length} ${esc(r.extras.title || "weitere Tagesgerichte")}${ex.some(dishHit) ? " · 🔔" : ""}</summary>
        <ul class="dishes">${ex.map((d, i) => dishLi(d, d.label !== (ex[i - 1] || {}).label ? d.label : null)).join("")}</ul>
      </details>` : "";
    // Herkunft: aus einem Bild gelesen bzw. zuletzt gelesener Stand – führt zum Original
    const src = [r.ocr ? "Aus Bild" : "", r.kept ? `Stand ${fmtTime(r.kept)} Uhr` : ""].filter(Boolean).join(" · ");
    const why = [r.ocr ? "Aus einem Bild der Karte automatisch gelesen – Tippfehler möglich." : "", r.kept ? "Die Website war beim letzten Abruf nicht erreichbar – gezeigt wird der zuletzt gelesene Stand." : "", "Tippen öffnet das Original."].filter(Boolean).join(" ");
    const source = src ? `<a class="src" href="${esc(r.source_url)}" target="_blank" rel="noopener" title="${esc(why)}">${esc(src)}</a>` : "";
    return `<article class="card">
      <div class="head"><div><h3>${hl(r.name, q)}</h3>
        <div class="where"><a href="${maps}" target="_blank" rel="noopener">${esc(r.address || r.town)}</a> ${dist}</div></div>
        ${r.menu_price ? `<span class="menu-price" title="Menüpreis">${esc(r.menu_price)}</span>` : ""}<button class="fav ${fav ? "on" : ""}" data-fav="${esc(keyOf(r))}" aria-label="Favorit">${fav ? "★" : "☆"}</button></div>
      <ul class="dishes">${dishes}</ul>${extras}
      <div class="foot">${footLink(r)}${r.lat ? `<a href="#karte" data-map="${esc(r.name)}">${ICON.map}Karte</a>` : ""}${(r.links || []).filter((l) => /^https:\/\//.test(l.url)).map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener" title="${esc(l.label)}">${ICON.chat}${/whatsapp/i.test(l.url) ? "WhatsApp" : esc(l.label)}</a>`).join("")}${source}</div>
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

  function drawMenus() {
    const q = $("#q").value.trim();
    const ql = q.toLowerCase();
    const list = dayRestaurants();
    let open = list.filter((r) => r.status === "menu");
    const closed = list.filter((r) => r.status !== "menu");
    if (ql) open = open.filter((r) => (r.name + " " + [...r.dishes, ...extrasOf(r)].map((d) => d.lines.join(" ")).join(" ")).toLowerCase().includes(ql));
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
      : `<p class="empty">${filters.size || priceMax || q ? "Nichts gefunden – Filter lockern?" : menuDay === TODAY ? "Für heute sind noch keine Menüs da." : `Für ${dayName(menuDay)} sind noch keine Menüs veröffentlicht.`}</p>`;
    // Alle übrigen Lokale: geschlossen, ohne Menü, noch nicht veröffentlicht oder Website nicht erreichbar
    const total = list.length - closed.length;
    const menuOnly = filters.has("veg") || filters.has("alert") || priceMax;      // diese Filter betreffen nur Gerichte
    const off = menuOnly ? [] : closed.filter((r) => (!ql || r.name.toLowerCase().includes(ql)) && (!filters.has("fav") || favs.has(keyOf(r))))
      .sort((a, b) => a.name.localeCompare(b.name, "de"));
    const offText = (n) => `${n} ${n === 1 ? "Lokal" : "Lokale"} ohne Mittagsmenü`;
    const show = offOpen || !!ql || filters.has("fav");      // wer sucht, soll auch geschlossene Lokale finden
    $("#menu-count").innerHTML = `<b>${dayName(menuDay, true)} ${total} ${total === 1 ? "Menü" : "Menüs"} gefunden</b>${closed.length ? ` · ${offText(closed.length)}` : ""}${off.length ? ` <button type="button" class="linkbtn" id="off-toggle" aria-controls="closed-wrap" aria-expanded="${show}">${show ? "ausblenden" : "anzeigen"}</button>` : ""}`;
    $("#closed-wrap").hidden = !off.length;
    $("#closed-wrap").open = show;
    $("#closed-label").textContent = offText(off.length);
    $("#closed").innerHTML = off.map((r) => offCard(r, q)).join("");
  }

  function offCard(r, q) {
    const text = menuDay === TODAY && /am selben Tag/.test(r.label || "") ? "Noch kein Menü veröffentlicht" : r.label || "Kein Mittagsmenü", info = r.label ? r.info : ((r.dishes || [])[0] || { lines: [] }).lines.join(" · ");
    const zu = /geschlossen|ruhetag|urlaub/i.test(text), web = r.website || r.source_url;
    const fav = favs.has(keyOf(r));
    return `<article class="card off">
      <div class="head"><h3>${hl(r.name, q)}</h3>
        <button class="fav ${fav ? "on" : ""}" data-fav="${esc(keyOf(r))}" aria-label="Favorit">${fav ? "★" : "☆"}</button></div>
      <p class="off-text"><span class="offtag${zu ? " zu" : ""}">${menuDay === TODAY && !/nicht erreichbar/.test(text) ? "Heute: " : ""}${esc(text)}</span></p>
      ${info ? `<p class="off-info">${esc(info)}</p>` : ""}
      ${web ? `<div class="foot">${footLink(r)}</div>` : ""}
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
    const dow = new Date(TODAY + "T12:00:00").getDay();
    const n = dayRestaurants().filter((r) => r.status === "menu").length;
    note.classList.toggle("preview", menuDay !== TODAY);
    // Heiligabend, Silvester: einmal über der Liste statt auf jeder Karte
    const fest = isHoliday(menuDay) ? "" : (dayRestaurants().find((r) => r.holiday) || {}).holiday || "";
    const ask = fest ? `<b>${esc(fest)}:</b> Bitte beim Lokal nachfragen, ob geöffnet ist.` : "";
    if (menuDay !== TODAY) {
      note.hidden = false;
      note.innerHTML = `<b>Vorschau für ${esc(dayName(menuDay))}:</b> Möglicherweise sind (noch) nicht alle Menüs sichtbar.
        Viele Lokale veröffentlichen ihr Menü erst am selben Tag (z. B. über das Stadtmarketing) –
        die Übersicht wird laufend aktualisiert. Derzeit ${n === 1 ? "1 Lokal" : n + " Lokale"} mit Wochenkarte.${isHoliday(menuDay) ? " <b>Feiertag:</b> Viele Lokale haben geschlossen oder kein Mittagsmenü. Bitte vorher nachfragen." : ""}${ask ? `<br>📅 ${ask}` : ""}`;
    } else if (isHoliday(TODAY)) {
      note.hidden = false;
      note.textContent = "Feiertag – viele Lokale haben geschlossen oder kein Mittagsmenü. Bitte vorher nachfragen.";
    } else if (ask) {
      note.hidden = false;
      note.innerHTML = `📅 ${ask}`;
    } else if (menus.date !== TODAY) {
      note.hidden = false;
      note.textContent = dow === 0 || dow === 6
        ? `Wochenende – die meisten Lokale haben kein Mittagsmenü. Zuletzt aktualisiert: ${fmtDate(menus.date, { weekday: "long", day: "numeric", month: "numeric" })}.`
        : `Die heutigen Menüs werden ab ca. 9 Uhr geladen und laufend ergänzt.${n ? " Angezeigt werden die bereits bekannten Wochenkarten." : ""}`;
    } else {
      note.hidden = true;
    }
  }

  async function renderMittag() {
    menus = await load("menus");
    if (!menus) { $("#menus").innerHTML = `<p class="empty">Menüs konnten nicht geladen werden.</p>`; return; }
    // Alle bekannten Tage sammeln (heute + Vorschau), nur ab heute
    const all = [{ date: menus.date, restaurants: menus.restaurants }, ...(menus.next_days || [])];
    menuDays = all.filter((d) => d.date >= TODAY);
    const isWeekend = [0, 6].includes(new Date(TODAY + "T12:00:00").getDay());
    if (!menuDays.some((d) => d.date === TODAY) && !isWeekend) menuDays.unshift({ date: TODAY, restaurants: [] });
    if (!menuDays.length) menuDays = [{ date: menus.date, restaurants: menus.restaurants }];  // nur alter Stand vorhanden
    if (!menuDay || !menuDays.some((d) => d.date === menuDay)) menuDay = menuDays[0].date;
    $("#menu-days").innerHTML = menuDays.map((d) => {
      const n = d.restaurants.filter((r) => r.status === "menu").length;
      return `<button class="chip ${d.date === menuDay ? "on" : ""}" data-day="${d.date}" role="tab" aria-selected="${d.date === menuDay}">
        ${chipLabel(d.date)}${d.date !== TODAY ? "<sup>*</sup>" : ""} <small>${n}</small></button>`;
    }).join("");
    $("#menu-days").onclick = (e) => {
      const b = e.target.closest("[data-day]"); if (!b) return;
      menuDay = b.dataset.day;
      $$("#menu-days .chip").forEach((c) => { c.classList.toggle("on", c === b); c.setAttribute("aria-selected", c === b); });
      drawMenuNote();
      drawMenus();
    };
    $("#menu-meta").textContent = `Stand: ${fmtTime(menus.updated)} Uhr · Tage mit * sind eine Vorschau aus den Wochenkarten`;
    drawMenuNote();
    drawMenus();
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
    e.currentTarget.textContent = priceMax ? `💶 bis ${priceMax} €` : "💶 Preis";
    e.currentTarget.classList.toggle("on", !!priceMax);
    menus && drawMenus();
  });
  $("#near").addEventListener("click", (e) => {
    const btn = e.currentTarget;
    if (here) { here = null; btn.classList.remove("on"); drawMenus(); return; }
    if (!navigator.geolocation) return;
    btn.textContent = "📍 Suche …";
    navigator.geolocation.getCurrentPosition(
      (p) => { here = [p.coords.latitude, p.coords.longitude]; btn.textContent = "📍 In der Nähe"; btn.classList.add("on"); drawMenus(); },
      () => { btn.textContent = "📍 In der Nähe"; alert("Standort nicht verfügbar."); },
      { timeout: 8000, maximumAge: 300000 },
    );
  });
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
  function calMenu(c, summary = "📅 Zum Kalender", cls = "cal") {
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

  async function renderEvents() {
    const j = await load("events");
    if (!j) { $("#events").innerHTML = `<p class="empty">Veranstaltungen konnten nicht geladen werden.</p>`; return; }
    const { upcoming } = j.data;
    const ongoing = (j.data.ongoing || []).filter((e) => !e.until || e.until >= viennaISO());   // Abgelaufenes weg
    const tomorrow = viennaISO(new Date(nowMs() + 864e5));
    $("#ongoing").innerHTML = ongoing.length ? `<div class="ongoing"><h2>Laufend</h2><ul>${ongoing.map((e) =>
      `<li><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.title)}</a>${e.until ? ` <span class="tag">bis ${fmtDate(e.until, { day: "numeric", month: "numeric" })}</span>` : ""}</li>`).join("")}</ul></div>` : "";
    const byDay = {};
    upcoming.filter((e) => !expired(e.date, e.time, e.end_time)).forEach((e) => (byDay[e.date] ||= []).push(e));
    const days = Object.keys(byDay).sort();
    $("#events").innerHTML = days.length ? days.map((d) => {
      const label = d === TODAY ? "Heute" : d === tomorrow ? "Morgen" : fmtDate(d, { weekday: "long", day: "numeric", month: "numeric" });
      return `<div class="day"><h2>${label}</h2>${byDay[d].map((e) => `
        <div class="ev"><div class="time">${e.time || "ganztags"}</div>
          <div><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.title)}</a>${e.tag ? `<span class="tag">${esc(e.tag)}</span>` : ""}${e.recurring ? `<span class="tag">regelmäßig</span>` : ""}
          ${e.location || e.town ? `<div class="loc">${esc([e.location, e.town].filter(Boolean).join(" · "))}${e.end_time && e.time ? ` · bis ${esc(e.end_time)}` : ""}</div>` : ""}
          ${calButton(e)}</div></div>`).join("")}</div>`;
    }).join("") : `<p class="empty">Keine Termine gefunden.</p>`;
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
    const c = { title: `🎬 ${f.title}${t.tag ? ` (${t.tag})` : ""}`, where: [cinema.name, KINO_ADR[cinema.name]].filter(Boolean).join(", "),
      desc, url: f.url || cinema.url, allDay: false, start, end, date: f.date };
    return calMenu(c, `${esc(t.t)}${t.tag ? `<small>${esc(t.tag)}</small>` : ""}`, `kt${past ? " past" : ""}`);
  }
  function drawKino() {
    const shows = kinoData.shows.filter((x) => x.date === kinoDay);
    const nowHMv = nowHM();
    $("#kino").innerHTML = kinoData.cinemas.map((c) => {
      const films = shows.filter((x) => x.cinema === c.name)
        .map((f) => ({ ...f, times: f.times.filter((t) => !expired(f.date, t.t)) })).filter((f) => f.times.length);
      if (!films.length) return "";
      return `<div class="cinema"><h2>${esc(c.name)}</h2>${c.phone ? `<div class="ph">Karten: ${esc(c.phone)} · <a href="${esc(c.url)}" target="_blank" rel="noopener">Website</a></div>` : ""}
        ${films.map((f) => `<div class="film"><a class="t" href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.title)}</a>
          <div class="info">${esc([f.genre, f.runtime ? f.runtime + " Min." : null, f.rating].filter(Boolean).join(" · "))}</div>
          <div class="times">${f.times.map((t) => kinoTime(f, t, c, kinoDay === TODAY && t.t < nowHMv)).join("")}</div></div>`).join("")}</div>`;
    }).join("") || `<p class="empty">${kinoDay === viennaISO() ? "Heute keine Vorstellungen mehr." : "Für diesen Tag ist noch kein Programm da."}</p>`;
  }
  async function renderKino() {
    kinoData = await load("kino");
    if (!kinoData) { $("#kino").innerHTML = `<p class="empty">Kinoprogramm konnte nicht geladen werden.</p>`; return; }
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
    $("#kino-meta").textContent = `Stand: ${fmtTime(kinoData.updated)} Uhr`;
    if (kinoDay) drawKino(); else $("#kino").innerHTML = `<p class="empty">Kein Programm gefunden.</p>`;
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
  const gameTile = (g, label, { wide = false, homeHint = false } = {}) => `
    <div class="gtile ${g.home ? "home" : "away"} ${wide ? "wide" : ""}">
      <div class="gt-top"><span class="gt-label">${label}</span><span class="gt-badge">${countdown(g.start)}</span></div>
      <div class="gt-tag">${g.home ? "Heimspiel" : "Auswärts"}${homeHint ? " · zugleich nächstes Heimspiel" : ""}</div>
      <div class="gt-match">${vs(g)}</div>
      <div class="gt-when">${gameWhen(g.start)}</div>
      ${g.arena ? `<div class="gt-arena">${esc(g.arena)}</div>` : ""}
      <div class="gt-actions">
        ${g.home && g.tickets ? `<a class="btn" href="${esc(g.tickets)}" target="_blank" rel="noopener">Tickets</a>` : ""}
        ${g.tv ? `<span class="tv">📺 ${esc(g.tv)}</span>` : ""}
      </div>
    </div>`;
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
        .map((b) => `<a class="btn" href="${esc(b.url)}" target="_blank" rel="noopener" title="Buchung über ${esc(b.via || "Betreiber")}">${esc(b.label)}</a>`).join("");
      const tel = c.phone ? `<a class="btn ghost" href="tel:${esc(c.phone.replace(/[^+\d]/g, ""))}">📞 ${esc(c.phone)}</a>` : "";
      return `<div class="court${off ? " off" : ""}">
        <div class="court-top"><span class="court-tags">${c.sport.map((x) => `<span class="ctag ${x}">${SPORT_LABEL[x] || esc(x)}</span>`).join("")}</span>
          ${off ? `<span class="gt-badge">Winterpause</span>` : ""}</div>
        <h3>${esc(c.name)}</h3>
        <p class="court-sub">${esc(c.ort)} · ${esc(c.address)}</p>
        <p class="court-info">${esc(c.info || "")}</p>
        <div class="court-actions">${btns}${tel}
          <a class="maplink" href="#karte" data-map="${esc(c.name)}">🗺 Karte</a>
          ${c.website ? `<a class="maplink" href="${esc(c.website)}" target="_blank" rel="noopener">🌐 Website</a>` : ""}</div>
      </div>`;
    }).join("") || `<p class="empty">Keine Plätze eingetragen.</p>`;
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
  const KAT = { eis: ["⛸", "Eis"], baden: ["🏊", "Baden"], klettern: ["🧗", "Klettern"], berg: ["⛰", "Berg & Ski"], rad: ["🚲", "Rad"], verein: ["👥", "Vereine & Hallen"], fitness: ["💪", "Fitness"], sport: ["🏅", "Sport"] };
  const ART = { buchen: "btn", status: "btn ghost" };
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
      const [ic, lab] = KAT[x.kat] || KAT.sport;
      const links = (x.links || []).filter((l) => safeUrl(l.url)).map((l) => `<a class="${ART[l.art] || "maplink"}" href="${esc(l.url)}" target="_blank" rel="noopener">${l.art === "webcam" ? "📷 " : l.art === "status" ? "🟢 " : ""}${esc(l.label)}</a>`).join("");
      return `<div class="court">
        <div class="court-top"><span class="court-tags"><span class="ctag fz">${ic} ${esc(lab)}</span>${x.gratis ? `<span class="ctag free">gratis</span>` : ""}</span></div>
        <h3>${esc(x.name)}</h3>
        ${x.address ? `<p class="court-sub">${esc(x.address)}</p>` : ""}
        <p class="court-info">${esc(x.info || "")}</p>
        <div class="court-actions">${links}${x.lat ? `<a class="maplink" href="#karte" data-map="${esc(x.name)}">🗺 Karte</a>` : ""}</div>
      </div>`;
    }).join("") || `<p class="empty">Nichts gefunden – Filter lockern?</p>`;
    // Termine
    const until = addDays(TODAY, fz.when === 7 ? 6 : fz.when);
    const from = fz.when === 1 ? addDays(TODAY, 1) : TODAY;
    const items = ((ev && ev.data.upcoming) || []).map((e) => ({ ...e, kat: sportKat(e) }))
      .filter((e) => e.kat && e.date >= from && e.date <= until && !expired(e.date, e.time, e.end_time) && (!fz.kat || e.kat === fz.kat || (fz.kat === "verein" && e.kat === "sport")));
    $("#fz-termine").innerHTML = items.slice(0, 12).map((e) => `<li><b>${e.date === TODAY ? "Heute" : fmtDate(e.date, { weekday: "short", day: "numeric", month: "numeric" })}${e.time ? " · " + esc(e.time) : ""}</b>
      <span>${(KAT[e.kat] || KAT.sport)[0]} ${safeUrl(e.url) ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.title)}</a>` : esc(e.title)}${e.location ? ` · ${esc(e.location)}` : ""}</span></li>`).join("")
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
    $("#floorball-games").innerHTML = teams.map((t) => {
      const g = next.find((x) => x.team === t.name);
      return g ? gameTile(g, `${esc(t.name)} · nächstes Spiel`) : `<div class="gtile"><span class="gt-label">${esc(t.name)}</span><div class="gt-when">derzeit kein Spiel angesetzt</div></div>`;
    }).join("") + `<div class="gt-last">${teams.filter((t) => t.last).map((t) => `${esc(t.name)} zuletzt ${t.last.home ? "daheim" : "auswärts"} ${vs(t.last)}: <b class="${t.last.won ? "win" : "loss"}">${esc(t.last.score)}${t.last.extra ? " " + esc(t.last.extra) : ""}</b> (${fmtDate(t.last.start.slice(0, 10), { day: "numeric", month: "numeric" })})`).join("<br>")}</div>`;
    $("#floorball-tables").innerHTML = teams.filter((t) => t.table && t.table.rows.length).map((t) => `<div><h3 class="sub">${esc(t.name)} · ${esc(t.table.league || "")}</h3>
      <table class="tbl"><thead><tr><th>#</th><th class="l">Team</th><th title="Spiele">Sp</th><th title="Tordifferenz">+/−</th><th title="Punkte">Pkt</th></tr></thead>
      <tbody>${t.table.rows.map((r) => `<tr class="${r.me ? "me" : ""}"><td>${r.pos}</td><td class="l">${esc(r.team)}</td><td>${r.gp}</td><td class="diff">${r.diff > 0 ? "+" : ""}${r.diff}</td><td class="pts">${r.pts}</td></tr>`).join("")}</tbody></table></div>`).join("");
  }

  async function renderSport() {
    drawCourts();
    drawFreizeit();
    const j = await load("sport");
    if (!j) { $("#sport-pin").innerHTML = `<p class="empty">Sportdaten konnten nicht geladen werden.</p>`; return; }
    const d = j.data, team = d.team || "VSV", v = d.vsv || {};
    const up = v.upcoming || [];
    const next = up[0] || v.next_game || v.next_home, home = v.next_home;
    let tiles = "";
    if (next && home && next.id === home.id) {
      const after = up[1];
      tiles = gameTile(next, "Nächstes Spiel", { wide: true, homeHint: true }) +
        (after ? `<div class="gt-after">Danach: ${gameWhen(after.start)} · ${after.home ? "Heim" : "auswärts"} ${vs(after)}</div>` : "");
    } else {
      tiles = (next ? gameTile(next, "Nächstes Spiel") : "") +
        (home ? gameTile(home, "Nächstes Heimspiel") : `<div class="gtile"><span class="gt-label">Nächstes Heimspiel</span><div class="gt-when">derzeit keines angesetzt</div></div>`);
    }
    const last = v.last_game;
    $("#sport-pin").innerHTML = `<div class="gtiles">${tiles}</div>
      ${last ? `<div class="gt-last">Zuletzt ${last.home ? "daheim" : "auswärts"} ${vs(last)}: <b class="${last.won ? "win" : "loss"}">${esc(last.score)}${last.extra ? " " + esc(last.extra) : ""}</b> <a href="${esc(last.url)}" target="_blank" rel="noopener">Spielplan →</a></div>` : ""}`;
    $("#sport-season").textContent = d.season ? d.season : "";
    $("#sport-table").innerHTML = d.table && d.table.length ? `<table class="tbl">
      <thead><tr><th>#</th><th class="l">Team</th><th title="Spiele">Sp</th><th title="Tordifferenz">+/−</th><th title="Punkte">Pkt</th></tr></thead>
      <tbody>${d.table.map((r) => `<tr class="${r.short === team ? "me" : ""}" title="${esc(r.full || r.team)}: ${r.w + r.wot} S, ${r.l + r.lot} N, Tore ${r.gf}:${r.ga}">
        <td>${r.pos}</td><td class="l">${esc(r.team)}${r.live ? ' <span class="live">live</span>' : ""}</td><td>${r.gp}</td>
        <td class="diff">${r.diff > 0 ? "+" : ""}${r.diff}</td><td class="pts">${r.pts}</td></tr>`).join("")}</tbody>
    </table>` : `<p class="empty">Tabelle derzeit nicht verfügbar.</p>`;
    $("#sport-news").innerHTML = (d.news || []).map((n) => `<li><a href="${esc(n.url)}" target="_blank" rel="noopener">${esc(n.title)}</a>
      ${n.teaser ? `<p class="teaser">${esc(n.teaser)}</p>` : ""}
      <div class="src">${esc(n.source)}${n.date ? " · " + ago(n.date) : ""}</div></li>`).join("") || `<li class="empty">Keine aktuellen Sportmeldungen.</li>`;
    drawFloorball(d.floorball);
    $("#sport-meta").textContent = `Stand: ${fmtTime(j.updated)} Uhr`;
  }

  // ------------------------------------------------------------------ Verkehr
  const TRAFFIC_ICON = { "Aktuelle Störungen": "⚠️", "Sperren & Umleitungen": "⛔", "Verkehrsbehinderungen": "🚧", "Baustellen & Sperren": "🚧" };
  async function renderVerkehr() {
    const j = await load("traffic");
    if (!j) { $("#traffic").innerHTML = `<p class="empty">Verkehrsmeldungen konnten nicht geladen werden.</p>`; return; }
    const d = j.data, items = d.items || [];
    const groups = [];
    items.forEach((t) => {
      let g = groups.find((x) => x.name === t.section);
      if (!g) groups.push((g = { name: t.section, items: [] }));
      g.items.push(t);
    });
    const hasCurrent = groups.some((g) => g.name === "Aktuelle Störungen");
    const card = (t) => `<div class="tr ${/sperr|gesperrt|unfall/i.test((t.title || "") + t.section) ? "sperre" : ""}">
        ${t.title ? `<div class="tr-title">${esc(t.title)}</div>` : ""}
        <div class="tr-text">${esc(t.text)}</div>
        <div class="tr-src">${esc(t.origin || "")}</div></div>`;
    $("#traffic").innerHTML = (hasCurrent ? "" : `<div class="tr ok"><div class="tr-title">✅ Keine aktuellen Störungen</div><div class="tr-text">Derzeit sind keine Unfälle, Staus oder kurzfristigen Sperren im Raum Villach gemeldet.</div></div>`) +
      groups.map((g) => {
        const many = g.items.length > 6;
        return `<h2 class="sec">${TRAFFIC_ICON[g.name] || "ℹ️"} ${esc(g.name)} <span>${g.items.length}</span></h2>
          ${g.items.slice(0, many ? 5 : 6).map(card).join("")}
          ${many ? `<details class="more-tr"><summary>${g.items.length - 5} weitere anzeigen</summary>${g.items.slice(5).map(card).join("")}</details>` : ""}`;
      }).join("") || `<p class="empty">Derzeit keine Meldungen für Villach und Umgebung.</p>`;
    const src = (d.sources || []).map((x) => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.name)}</a>`).join(", ");
    $("#traffic-meta").innerHTML = `Stand: ${fmtTime(j.updated)} Uhr${d.stand ? ` · Stadt-Meldungen vom ${esc(d.stand)}` : ""}${src ? " · Quellen: " + src : ""}`;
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
  let newsData = null, newsSrc = "alle";
  function drawNews() {
    const items = newsData.items.filter((n) => newsSrc === "alle" || n.source === newsSrc);
    $("#news").innerHTML = items.map((n) => `<li><a href="${esc(n.url)}" target="_blank" rel="noopener">${esc(n.title)}</a>
      ${n.teaser ? `<p class="teaser">${esc(n.teaser)}</p>` : ""}
      <div class="src">${esc(n.source)}${n.date ? " · " + ago(n.date) : ""}</div></li>`).join("")
      || `<li class="empty">Keine aktuellen Meldungen von dieser Quelle.</li>`;
  }
  // Sportmeldungen gehören in den Reiter Sport: markiert vom Scraper ("sport") oder dort schon gelistet
  async function nonSport(items) {
    const sp = await load("sport");
    const urls = new Set(((sp && sp.data && sp.data.news) || []).map((n) => n.url));
    return items.filter((n) => !n.sport && !urls.has(n.url));
  }
  async function renderNews() {
    const j = await load("news");
    if (!j) { $("#news").innerHTML = `<li class="empty">Nachrichten konnten nicht geladen werden.</li>`; return; }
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
    $("#news-meta").innerHTML = `Sportmeldungen stehen im Reiter <a href="#sport">Sport</a>. · Stand: ${fmtTime(j.updated)} Uhr${srcLinks ? " · Quellen: " + srcLinks : ""}`;
    drawNews();
  }

  // ------------------------------------------------------------------ G'schichten
  async function renderGschichten() {
    const [own, yt] = await Promise.all([load("geschichten"), load("youtube")]);
    if (own?.instagram) $("#gs-ig").href = own.instagram;
    if (own?.youtube) $("#gs-yt").href = own.youtube;
    if (own?.intro) $("#gs-intro").textContent = own.intro;
    const list = [...(own?.stories || []), ...((yt?.data) || [])]
      .filter((s, i, a) => a.findIndex((x) => x.url === s.url && s.url) === i)
      .sort((a, b) => (b.date || "").localeCompare(a.date || ""));
    $("#stories").innerHTML = list.length ? list.map((s) => `
      <a class="card story" href="${esc(s.url)}" target="_blank" rel="noopener">
        ${s.thumbnail ? `<img src="${esc(s.thumbnail)}" alt="" loading="lazy">` : `<div class="ph">DG</div>`}
        <div class="in"><h3>${esc(s.title)}</h3><p>${esc(s.teaser || s.platform || "")}${s.date ? " · " + fmtDate(s.date.slice(0, 10), { day: "numeric", month: "long", year: "numeric" }) : ""}</p></div>
      </a>`).join("") : `<p class="empty">Bald gibt's hier G'schichten.</p>`;
  }

  // ------------------------------------------------------------------ Farbschema: Auto → Hell → Dunkel
  const ico = (d) => `<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">${d}</svg>`;
  const THEMES = {
    auto: [ico('<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/>'), "Auto"],
    light: [ico('<circle cx="12" cy="12" r="4"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/>'), "Hell"],
    dark: [ico('<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a6.8 6.8 0 0 0 10.5 10.5z"/>'), "Dunkel"],
  };
  function applyTheme(t) {
    const root = document.documentElement;
    root.dataset.theme = t;
    const btn = $("#theme-btn");
    if (btn) {
      btn.innerHTML = `<span class="ti">${THEMES[t][0]}</span><span class="tl">${THEMES[t][1]}</span>`;
      btn.title = `Farbschema: ${THEMES[t][1]} – tippen zum Wechseln`;
    }
    // Statusleiste/Browserleiste mitfärben
    const metas = document.querySelectorAll('meta[name="theme-color"]');
    metas.forEach((m) => {
      if (!m.dataset.orig) m.dataset.orig = m.getAttribute("media") || "";
      if (t === "auto") m.setAttribute("media", m.dataset.orig);
      else m.setAttribute("media", m.content === (t === "dark" ? "#111111" : "#f6f2ea") ? "all" : "not all");
    });
  }
  let theme = "auto";
  try { theme = localStorage.getItem("theme") || "auto"; } catch (e) {}
  if (!THEMES[theme]) theme = "auto";
  applyTheme(theme);
  $("#theme-btn")?.addEventListener("click", () => {
    theme = { auto: "light", light: "dark", dark: "auto" }[theme];
    try { theme === "auto" ? localStorage.removeItem("theme") : localStorage.setItem("theme", theme); } catch (e) {}
    applyTheme(theme);
  });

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

  // ------------------------------------------------------------------ Karte (Leaflet + OpenStreetMap, basemap.at, Luftbild)
  // Leaflet liegt im eigenen Repository (vendor/leaflet) und wird erst beim Öffnen des Reiters geladen.
  // Grundkarten mit Umschalter rechts oben; die Wahl wird im Browser gemerkt. Quellenangabe ist jeweils Pflicht.
  let map = null, mapFocus = null, meMarker = null;
  const sportMarkers = {};
  const mapLayers = {};
  const mapMarkers = {};          // Lokalname -> Marker (für „🗺 Karte“ auf den Menükarten)
  const loadAsset = (tag, attrs) => new Promise((ok, err) => {
    const el = document.createElement(tag); Object.assign(el, attrs); el.onload = ok; el.onerror = err; document.head.appendChild(el);
  });
  async function leaflet() {
    if (window.L) return;
    await Promise.all([loadAsset("link", { rel: "stylesheet", href: "vendor/leaflet/leaflet.css" }),
      loadAsset("script", { src: "vendor/leaflet/leaflet.js" })]);
  }
  const pin = (emoji, cls = "") => L.divIcon({ className: `pin ${cls}`, html: `<span>${emoji}</span>`,
    iconSize: [32, 32], iconAnchor: [16, 16], popupAnchor: [0, -14] });
  const route = (lat, lon) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
  const isoDow = () => { const d = new Date(TODAY + "T12:00:00").getDay(); return d === 0 ? 7 : d; };

  function marketOpen(m) {
    if (!m.days.includes(isoDow())) return null;
    const hm = nowHM();
    return hm < m.from ? "heute ab " + m.from : hm < m.to ? "jetzt geöffnet" : "heute vorbei";
  }

  async function renderKarte() {
    $("#map-meta").textContent = "Karte wird geladen …";
    try { await leaflet(); } catch (e) { $("#map-meta").textContent = "Karte konnte nicht geladen werden."; return; }
    const [mn, ap, orte] = await Promise.all(["menus", "apotheke", "orte"].map(load));
    map = L.map("map", { zoomControl: true, attributionControl: true }).setView([46.6143, 13.8463], 15);
    // Grundkarten: OpenStreetMap (Standard; im Dunkelmodus per Filter abgedunkelt), basemap.at, Luftbild (basemap.at)
    const OSM = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>-Mitwirkende';
    const BMAP = 'Datenquelle: <a href="https://basemap.at" target="_blank" rel="noopener">basemap.at</a>';
    const bases = {
      "OpenStreetMap": L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19, minZoom: 9, attribution: OSM, className: "tiles-dimmable",
      }),
      "basemap.at": L.tileLayer("https://mapsneu.wien.gv.at/basemap/geolandbasemap/normal/google3857/{z}/{y}/{x}.png", {
        maxZoom: 19, minZoom: 9, attribution: BMAP, className: "tiles-dimmable",
      }),
      "Luftbild": L.tileLayer("https://mapsneu.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{z}/{y}/{x}.jpeg", {
        maxZoom: 19, minZoom: 9, attribution: BMAP,
      }),
    };
    (bases[store.get("mapBase", "OpenStreetMap")] || bases.OpenStreetMap).addTo(map);
    L.control.layers(bases, null, { position: "topright" }).addTo(map);
    map.on("baselayerchange", (e) => store.set("mapBase", e.name));
    ["mittag", "apotheke", "markt", "parken"].forEach((k) => (mapLayers[k] = L.layerGroup().addTo(map)));
    mapLayers.produkte = L.layerGroup();
    mapLayers.sport = L.layerGroup();   // erst auf Wunsch (Chip oder „Karte“ bei einem Platz)

    // Mittag: heute (sonst nächster Tag mit Menüs)
    let lunchDay = "";
    if (mn) {
      const days = [{ date: mn.date, restaurants: mn.restaurants }, ...(mn.next_days || [])].filter((d) => d.date >= TODAY);
      const day = days.find((d) => d.date === TODAY && d.restaurants.some((r) => r.status === "menu")) || days.find((d) => d.restaurants.some((r) => r.status === "menu"));
      if (day) {
        lunchDay = day.date === TODAY ? "heute" : dayName(day.date);
        const fv = store.get("favs", []);
        day.restaurants.filter((r) => r.status === "menu" && r.lat).forEach((r) => {
          const isFav = fv.includes(r.name.toLowerCase());
          const dishes = r.dishes.slice(0, 4).map((d) => `<li>${esc((d.lines || [])[0] || "")}${d.price ? ` <b>${esc(d.price)}</b>` : ""}</li>`).join("");
          const m = L.marker([r.lat, r.lon], { icon: pin(isFav ? "★" : "🍽", isFav ? "fav" : "food"), title: r.name })
            .bindPopup(`<div class="mp"><h4>${esc(r.name)}</h4><p class="mp-sub">${esc(r.address || "")}</p>
              <ul>${dishes}</ul>${r.menu_price ? `<p class="mp-sub">Menü ${esc(r.menu_price)}</p>` : ""}
              <p class="mp-links"><a href="#mittag" data-q="${esc(r.name)}">Alle Gerichte</a> ·
              <a href="${route(r.lat, r.lon)}" target="_blank" rel="noopener">Route</a>
              ${r.website ? ` · <a href="${esc(r.website)}" target="_blank" rel="noopener">Website</a>` : ""}</p></div>`);
          m.addTo(mapLayers.mittag);
          mapMarkers[r.name] = m;
        });
      }
    }

    // Apotheke im Dienst (Dienst läuft bis 8 Uhr früh)
    let apoName = "";
    if (ap && orte) {
      const dutyDay = nowHM() < "08:00" ? addDays(TODAY, -1) : TODAY;
      const cur = dutiesOf(ap).find((x) => x.date === dutyDay);
      const pos = cur && (orte.apotheken || {})[cur.name];
      if (pos) {
        apoName = cur.name;
        L.marker(pos, { icon: pin("💊", "apo"), title: cur.name, zIndexOffset: 500 }).bindPopup(
          `<div class="mp"><h4>${esc(cur.name)}</h4><p class="mp-sub">Apotheke im Dienst · bis 8 Uhr früh</p>
           <p>${esc(cur.address || "")}${cur.phone ? `<br><a href="tel:${esc(cur.phone.replace(/[^+\d]/g, ""))}">${esc(cur.phone)}</a>` : ""}</p>
           <p class="mp-links"><a href="${route(pos[0], pos[1])}" target="_blank" rel="noopener">Route</a></p></div>`).addTo(mapLayers.apotheke);
      }
    }

    // Wochenmärkte
    ((orte && orte.maerkte) || []).forEach((m) => {
      const st = marketOpen(m);
      const days = m.days.map((d) => ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][d - 1]).join(" & ");
      L.marker([m.lat, m.lon], { icon: pin("🥕", st === "jetzt geöffnet" ? "markt on" : "markt"), title: m.name }).bindPopup(
        `<div class="mp"><h4>${esc(m.name)}</h4><p class="mp-sub">${esc(m.where)}</p>
         <p>${days}, ${m.from}–${m.to} Uhr${st ? ` · <b>${st}</b>` : ""}</p><p class="mp-sub">${esc(m.note || "")}</p>
         <p class="mp-links"><a href="${esc(m.url)}" target="_blank" rel="noopener">Infos der Stadt</a> ·
         <a href="${route(m.lat, m.lon)}" target="_blank" rel="noopener">Route</a></p></div>`).addTo(mapLayers.markt);
    });

    // Parkhäuser (ohne Live-Belegung – dafür gibt es keine offenen Daten)
    ((orte && orte.parken) || []).forEach((p) => {
      L.marker([p.lat, p.lon], { icon: pin("P", "park"), title: p.name }).bindPopup(
        `<div class="mp"><h4>${esc(p.name)}</h4><p class="mp-sub">${esc(p.address)}</p>
         <p class="mp-links"><a href="${esc(p.url)}" target="_blank" rel="noopener">Tarife & Infos</a> ·
         <a href="${route(p.lat, p.lon)}" target="_blank" rel="noopener">Route</a></p></div>`).addTo(mapLayers.parken);
    });

    // Sportplätze zum Buchen
    ((orte && orte.sportplaetze) || []).forEach((c) => {
      const btns = (c.buchen || []).map((b) => `<a href="${esc(b.url)}" target="_blank" rel="noopener">${esc(b.label)}</a>`).join(" · ");
      const m = L.marker([c.lat, c.lon], { icon: pin("🎾", "sport"), title: c.name }).bindPopup(
        `<div class="mp"><h4>${esc(c.name)}</h4><p class="mp-sub">${esc(c.address)}</p><p>${esc(c.info || "")}${inSeason(c.saison) ? "" : " · <b>Winterpause</b>"}</p>
         <p class="mp-links">${btns}${c.phone ? `${btns ? " · " : ""}<a href="tel:${esc(c.phone.replace(/[^+\d]/g, ""))}">${esc(c.phone)}</a>` : ""} ·
         <a href="${route(c.lat, c.lon)}" target="_blank" rel="noopener">Route</a></p></div>`).addTo(mapLayers.sport);
      m.layerKey = "sport";
      sportMarkers[c.name] = m;
    });
    ((orte && orte.freizeit) || []).filter((x) => x.lat).forEach((x) => {
      const links = (x.links || []).filter((l) => /^https:\/\//.test(l.url)).map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label)}</a>`).join(" · ");
      sportMarkers[x.name] = L.marker([x.lat, x.lon], { icon: pin((KAT[x.kat] || KAT.sport)[0], "sport"), title: x.name }).bindPopup(
        `<div class="mp"><h4>${esc(x.name)}</h4>${x.address ? `<p class="mp-sub">${esc(x.address)}</p>` : ""}<p>${esc(x.info || "")}</p>
         <p class="mp-links">${links}${links ? " · " : ""}<a href="${route(x.lat, x.lon)}" target="_blank" rel="noopener">Route</a></p></div>`).addTo(mapLayers.sport);
    });

    ((orte && orte.produkte) || []).forEach((x) => {
      const m = L.marker([x.lat, x.lon], { icon: pin((PKAT[x.kat] || ["🧺"])[0], "prod"), title: x.name }).bindPopup(
        `<div class="mp"><h4>${esc(x.name)}</h4><p class="mp-sub">${esc(x.address)}</p><p>${esc(x.info)}</p>
         <p class="mp-links">${webUrl(x.url) ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">Website</a> · ` : ""}${x.phone ? `<a href="tel:${esc(x.phone.replace(/[^+\d]/g, ""))}">${esc(x.phone)}</a> · ` : ""}<a href="${route(x.lat, x.lon)}" target="_blank" rel="noopener">Route</a></p></div>`).addTo(mapLayers.produkte);
      m.layerKey = "produkte";
      sportMarkers[x.name] = m;
    });

    const nLunch = Object.keys(mapMarkers).length;
    $("#map-meta").innerHTML = `${nLunch} Lokale mit Mittagsmenü${lunchDay ? " " + esc(lunchDay) : ""}${apoName ? ` · Apotheke im Dienst: ${esc(apoName)}` : ""} · Parkhäuser ohne Live-Belegung`;
    const pts = Object.values(mapMarkers).map((m) => m.getLatLng());
    if (pts.length > 1) map.fitBounds(L.latLngBounds(pts).pad(0.08), { maxZoom: 16 });
    mapShown();
  }

  function mapShown() {
    if (!map) return;
    setTimeout(() => {
      map.invalidateSize();
      const sm = mapFocus && sportMarkers[mapFocus];
      if (sm) {
        const key = sm.layerKey || "sport";
        if (!map.hasLayer(mapLayers[key])) { mapLayers[key].addTo(map); $(`#map-layers [data-layer=${key}]`).classList.add("on"); }
        map.setView(sm.getLatLng(), 15);
        sm.openPopup();
      } else if (mapFocus && mapMarkers[mapFocus]) {
        map.setView(mapMarkers[mapFocus].getLatLng(), 17);
        mapMarkers[mapFocus].openPopup();
      }
      mapFocus = null;
    }, 60);
  }

  $("#map-layers").addEventListener("click", (e) => {
    const b = e.target.closest("[data-layer]");
    if (!b || !map) return;
    const lay = mapLayers[b.dataset.layer];
    const on = !b.classList.contains("on");
    b.classList.toggle("on", on);
    on ? lay.addTo(map) : map.removeLayer(lay);
  });
  $("#map-me").addEventListener("click", (e) => {
    if (!map || !navigator.geolocation) return;
    const btn = e.currentTarget;
    btn.textContent = "📍 Suche …";
    navigator.geolocation.getCurrentPosition((p) => {
      const ll = [p.coords.latitude, p.coords.longitude];
      if (meMarker) meMarker.setLatLng(ll); else meMarker = L.circleMarker(ll, { radius: 8, color: "#fff", weight: 3, fillColor: "#2f7cf6", fillOpacity: 1 }).addTo(map);
      map.setView(ll, 16); btn.textContent = "📍 Mein Standort"; btn.classList.add("on");
    }, () => { btn.textContent = "📍 Mein Standort"; alert("Standort nicht verfügbar."); }, { timeout: 8000, maximumAge: 300000 });
  });
  // „Alle Gerichte“ im Kartenfenster: zum Mittag-Reiter, nach dem Lokal gesucht
  $("#map").addEventListener("click", (e) => {
    const a = e.target.closest("[data-q]");
    if (a) { $("#q").value = a.dataset.q; menus && drawMenus(); }
  });

  const RENDER = { start: renderStart, mittag: renderMittag, karte: renderKarte, events: renderEvents, kino: renderKino, sport: renderSport, verkehr: renderVerkehr, news: renderNews, gschichten: renderGschichten, produkte: renderProdukte };
  // erst die Uhr abgleichen, dann anzeigen
  syncClock().finally(() => { TODAY = viennaISO(); showToday(); show(location.hash.slice(1) || "start"); });
})();
