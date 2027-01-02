"""Browser-Test der Mittag-Karten (nicht Teil von pytest). Aufruf wie browser_startseite.py.
Prüft bei mehreren Breiten: keine Lücken und keine Überlappung zwischen den Karten, auch nach Aufklappen, Filtern und Größenänderung."""
import asyncio, os, sys
from playwright.async_api import async_playwright
BASE = os.environ.get("BASE", "http://localhost:8766/")
MESSEN = """(id) => { const sp = {}; for (const k of document.querySelector(id).children) { const r = k.getBoundingClientRect(); (sp[Math.round(r.left)] ||= []).push([r.top, r.bottom]); }
  const ab = []; for (const s of Object.values(sp)) { s.sort((a, b) => a[0] - b[0]); s.slice(1).forEach((x, i) => ab.push(Math.round(x[0] - s[i][1]))); }
  return { spalten: Object.keys(sp).length, karten: document.querySelector(id).children.length, min: Math.min(12, ...ab), max: Math.max(12, ...ab) }; }"""
async def main():
    fehler = 0
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, soll in ((390, 1), (820, 2), (1100, 2), (1510, 3), (1900, 3)):
            g = await b.new_page(viewport={"width": w, "height": 900}); errs = []
            g.on("pageerror", lambda e: errs.append(str(e)))
            await g.goto(BASE + "#mittag"); await g.wait_for_selector("#menus > *"); await g.wait_for_timeout(500)
            async def pruefe(was, id="#menus"):
                nonlocal fehler
                await g.wait_for_timeout(250); m = await g.evaluate(MESSEN, id)
                ok = not errs and (was != "Start" or m["spalten"] == soll) and m["min"] >= 11 and m["max"] <= 13
                fehler += not ok; print("OK  " if ok else "FAIL", w, was, m, errs[:1])
                return m
            m = await pruefe("Start")
            if os.environ.get("BILD"): await g.screenshot(path=f"{os.environ['BILD']}_{w}.png", full_page=True)
            if await g.locator("#menus details").count():
                lage = "[...document.querySelectorAll('#menus > *')].map((x) => Math.round(x.getBoundingClientRect().left)).join()"
                vor = await g.evaluate(lage); await g.locator("#menus details > summary").first.click(); await pruefe("aufgeklappt")
                if await g.evaluate(lage) != vor: fehler += 1; print("FAIL", w, "Karten springen in andere Spalten")
            await pruefe("ohne Menü", "#closed")
            await g.fill("#q", "a"); await pruefe("Suche"); await g.fill("#q", ""); await g.set_viewport_size({"width": 1510 if w != 1510 else 390, "height": 900}); await pruefe("Größe geändert")
            await g.close()
        await b.close()
    sys.exit(1 if fehler else 0)
asyncio.run(main())
