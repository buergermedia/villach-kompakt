"""Browser-Test der Klickzählung (nicht Teil von pytest). Aufruf wie browser_startseite.py.
GoatCounter wird durch eine Attrappe ersetzt, es gehen keine Zählungen hinaus."""
import asyncio, os, sys
from playwright.async_api import async_playwright
BASE = os.environ.get("BASE", "http://localhost:8766/")
ATTRAPPE = "window.gez = []; window.goatcounter = { count: (x) => gez.push(x) }; addEventListener('click', (e) => { if (e.target.closest('a[href^=http], a[href^=tel]')) e.preventDefault(); });"
async def main():
    fehler = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(); g = await b.new_page(viewport={"width": 1300, "height": 900}); errs = []
        g.on("pageerror", lambda e: errs.append(str(e)))
        await g.route("**/gc.zgo.at/**", lambda r: r.abort()); await g.add_init_script(ATTRAPPE)
        async def auf(tab, warte):
            await g.goto("about:blank"); await g.goto(BASE + "?campaign=test#" + tab); await g.wait_for_selector(warte, state="attached"); await g.wait_for_timeout(600)
        async def klick(sel, soll):
            nonlocal fehler
            el = g.locator(sel).first
            if not await el.count(): print("--  ", sel, "nicht vorhanden"); return
            await g.evaluate("gez.length = 0"); await el.click(); await g.wait_for_timeout(150)
            ist = await g.evaluate("gez.filter((x) => x.event).map((x) => x.path)")
            ok = (len(ist) == 1 and ist[0].startswith(soll) and len(ist[0]) > len(soll) - 1 and not ist[0].endswith(": ")) if soll else ist == []
            fehler += not ok; print("OK  " if ok else "FAIL", sel, ist)
        await auf("start", "#t-apotheke")
        await klick(".notruf a", ""); await klick("#t-apotheke .acts a", ""); await klick("#t-apotheke p a", ""); await klick("#t-arzt a", "")
        await klick("#t-news .tile-body a[href^=http]", "Link start: ")
        await auf("mittag", "#kueche .chip")
        await klick('.chip[data-filter="veg"]', "Filter: Vegetarisch"); await klick('.chip[data-filter="veg"]', "")
        await klick("#kueche .chip[data-kueche]", "Küche: "); await klick("#kueche .chip.on", "")
        await klick("#menus .where a", "Route: "); await klick("#menus .foot a[href^=http]", "Website: "); await klick("#menus [data-fav]", "")
        await g.fill("#q", "geheim"); await g.fill("#q", "")
        await klick("#menu-days [data-offen]", "Filter: Jetzt geöffnet"); await klick('#gastro-art [data-art="cafe"]', "Filter Lokale: Cafés")
        await g.evaluate("document.querySelectorAll('#gastro details.gruppe').forEach((d) => d.open = true)")
        await klick("#gastro details.lokal:has(a[href^=tel]) > summary", "Lokal geöffnet: "); await klick("#gastro details.lokal[open] a[href^=tel]", "Anruf: ")
        await klick("#gastro details.lokal[open] [data-fav]", "")
        await auf("sport", "#courts a")
        await klick("#courts a.haupt", "Buchung: "); await klick("#courts a[href^=tel]", "Anruf: ")
        await auf("produkte", "#prod a"); await klick('#prod-kat .chip:not(.on)', "Filter Produkte: "); await klick("#prod a[href^=tel]", "Anruf: "); await klick("#prod a[data-map]", "Karte: ")
        await auf("karte", "#map-list [data-ort]"); await klick("#map-list li:not(:has(.a-dienst)) [data-ort]", "Auf Karte geöffnet: "); await klick("#map-card .acts a.haupt", "Route: ")
        await klick("#map-list li:has(.a-dienst) [data-ort]", ""); await klick("#map-card a[href^=tel]", "")
        await auf("news", "#view-news a[href^=http]"); await klick("#view-news a[href^=http]", "Link news: ")
        await auf("events", "#view-events a[href^=http]"); await klick("#view-events a[href^=http]", "Link events: ")
        n = await g.evaluate("gez.filter((x) => JSON.stringify(x).includes('geheim')).length"); fehler += n
        if errs: fehler += 1; print("FAIL", errs[:2])
        await b.close()
    sys.exit(1 if fehler else 0)
asyncio.run(main())
