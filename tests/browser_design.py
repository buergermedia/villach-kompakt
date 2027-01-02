"""Browser-Test des gemeinsamen Designs (nicht Teil von pytest). Aufruf wie browser_startseite.py.
Prüft alle Bereiche in Hell/Dunkel und drei Breiten: JavaScript-Fehler, Überlauf nach rechts, gleicher Seitenkopf,
keine Emojis in der Oberfläche, Tippflächen; dazu Farbschema-Knopf und Karte (Punkt wählen, Gruppen, Filter, Liste)."""
import asyncio, os, re, sys
from playwright.async_api import async_playwright
BASE = os.environ.get("BASE", "http://localhost:8766/")
TABS = ["start", "mittag", "karte", "events", "kino", "sport", "verkehr", "news", "gschichten", "produkte", "mehr", "impressum"]
MESSEN = """() => { const W = document.documentElement.clientWidth, sicht = (x) => { const r = x.getBoundingClientRect(); return r.width > 0 && r.height > 0 && x.checkVisibility(); };
  const alle = [...document.querySelectorAll('body *')].filter(sicht);
  return { breit: alle.filter((x) => x.getBoundingClientRect().right > W + 1 && !x.closest('.scroll,#map,svg,.fuel-col')).map((x) => x.className || x.tagName).slice(0, 3),
    h1: [...document.querySelectorAll('h1')].filter(sicht).map((x) => x.innerText), symbol: !!document.querySelector('#ph-ic use'),
    klein: [...document.querySelectorAll('.chip,.act,.fav,.theme-btn,.leiste a,.tabs a')].filter(sicht).filter((x) => x.getBoundingClientRect().height < 43.5).map((x) => x.innerText).slice(0, 3),
    schrift: Math.min(...alle.filter((x) => !x.closest('svg,#map') && [...x.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())).map((x) => parseFloat(getComputedStyle(x).fontSize))),
    emoji: [...new Set((document.querySelector('main').innerText.match(/\\p{Extended_Pictographic}/gu) || []))].filter((x) => !'©®™'.includes(x)), scroll: scrollY }; }"""
async def main():
    fehler = 0
    def melde(ok, *text):
        nonlocal fehler
        fehler += not ok
        print("OK  " if ok else "FAIL", *text)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w in (360, 820, 1280):
            for schema in ("light", "dark"):
                c = await b.new_context(viewport={"width": w, "height": 860}, color_scheme=schema, service_workers="block", timezone_id="Europe/Vienna", locale="de-AT")
                await c.route("**/*", lambda r: r.continue_() if r.request.url.startswith(BASE) else r.abort())
                for t in TABS:
                    g = await c.new_page(); errs = []
                    g.on("pageerror", lambda e: errs.append(str(e)))
                    await g.goto(BASE + ("impressum.html" if t == "impressum" else "#" + t)); await g.wait_for_timeout(600)
                    m = await g.evaluate(MESSEN)
                    ok = not errs and not m["breit"] and len(m["h1"]) == 1 and m["symbol"] and not m["klein"] and not m["emoji"] and m["scroll"] == 0 and m["schrift"] >= 14
                    if not ok or t == "start": melde(ok, w, schema, t, errs[:2], m)
                    await g.close()
                await c.close()
        g = await (await b.new_context(viewport={"width": 390, "height": 844}, service_workers="block")).new_page()
        await g.goto(BASE + "#mittag"); folge = []
        for _ in range(3):
            await g.click("#theme-btn"); folge.append(await g.evaluate("document.documentElement.dataset.theme"))
        melde(folge == ["light", "dark", "auto"], "Farbschema", folge)
        await g.click('.leiste [data-tab="karte"]'); await g.wait_for_selector("#map .pin")
        vorher = await g.locator("#map .pin").count(); await g.click('#map-layers [data-layer="produkte"]'); mehr = await g.evaluate("document.querySelectorAll('#map-list .z').length")
        melde(mehr > 9 and await g.locator("#map .pin").count() >= vorher, "Karte: Ebene Produkte", vorher, mehr)
        await g.click("#map-list .ortbtn >> nth=1"); name = await g.inner_text("#map-card h3")
        melde(await g.locator("#map .pin.gewaehlt").count() == 1 and bool(name), "Karte: aus Liste gewählt", name)
        await g.wait_for_timeout(700)                                          # Karte gleitet zum Punkt
        k, q = await g.locator("#map-card").bounding_box(), await g.locator("#map .pin.gewaehlt").bounding_box()
        melde(q["y"] + q["height"] <= k["y"], "Karte: Punkt nicht verdeckt")
        await g.click("#map-card .zu"); melde(await g.locator("#map-card").is_hidden(), "Karte: schließen")
        await g.goto(BASE + "#produkte"); await g.click('#prod [data-map="Tschudlhof"]'); await g.wait_for_selector("#map-card h3")
        melde(await g.inner_text("#map-card h3") == "Tschudlhof", "Produkte → Karte")
        await b.close()
    sys.exit(1 if fehler else 0)
asyncio.run(main())
