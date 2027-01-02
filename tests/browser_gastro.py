"""Browser-Test „Jetzt geöffnet“ (nicht Teil von pytest). Aufruf wie browser_startseite.py; die Uhr wird gestellt."""
import asyncio, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright
BASE = os.environ.get("BASE", "http://localhost:8766/")
ZEIT = datetime.fromisoformat(os.environ.get("ZEIT", "2027-01-02T14:35:00")).replace(tzinfo=ZoneInfo("Europe/Vienna"))
BILD = os.environ.get("BILD")
BREIT = "() => [...document.querySelectorAll('#view-mittag *')].filter((x) => x.checkVisibility() && x.getBoundingClientRect().right > document.documentElement.clientWidth + 1 && !x.closest('.scroll')).map((x) => x.className).slice(0, 3)"
ENG = "() => [...document.querySelectorAll('#gastro .z-l')].filter((x) => x.checkVisibility() && x.scrollWidth > x.clientWidth + 1).map((x) => x.innerText).slice(0, 5)"
async def main():
    fehler = 0
    def melde(ok, *text):
        nonlocal fehler
        fehler += not ok
        print("OK  " if ok else "FAIL", *text)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, schema in ((360, "light"), (390, "dark"), (820, "light"), (1280, "light")):
            c = await b.new_context(viewport={"width": w, "height": 860}, color_scheme=schema, service_workers="block", timezone_id="Europe/Vienna", locale="de-AT")
            g = await c.new_page(); errs = []
            g.on("pageerror", lambda e: errs.append(str(e)))
            await g.clock.install(time=ZEIT)
            await g.route("**/*", lambda r: r.fulfill(status=200, body="") if "uhr=" in r.request.url else r.continue_() if r.request.url.startswith(BASE) else r.abort())
            await g.goto(BASE + "#mittag"); await g.wait_for_selector("[data-offen]")
            zahl = int(await g.inner_text("#offen-zahl")); await g.click("[data-offen]")
            zeilen = await g.locator("#gastro > section .z").count()
            melde(zahl == zeilen and zahl > 0 and await g.locator("#menus").is_hidden(), w, "offen:", zahl, "Zeilen:", zeilen, await g.inner_text("#ph-sub"))
            await g.click("#gastro .lokal >> nth=0"); await g.click("#gastro .gruppe >> nth=0 >> summary >> nth=0")
            melde(not await g.evaluate(BREIT) and not await g.evaluate(ENG) and not errs, w, schema, "Überlauf", await g.evaluate(BREIT), await g.evaluate(ENG), errs[:2])
            if BILD: await g.screenshot(path=f"{BILD}_{w}_{schema}.png")
            await g.fill("#q", "stadtwirt"); treffer = await g.locator("#gastro .lokal").count()
            melde(treffer == 1, "Suche Stadtwirt", treffer); await g.fill("#q", "")
            await g.click('#gastro-art [data-art="cafe"]'); arten = set(x.split(",")[0].strip() for x in await g.locator("#gastro > section summary > .z-s:first-of-type").all_inner_texts())
            melde(arten == {"Café"}, "Filter Cafés", arten); await g.click('#gastro-art [data-art=""]')
            k = '#kueche [data-kueche="%s"]'; await g.click(k % "Pizza"); pizza = await g.locator("#gastro .lokal").count(); soll = int(await g.inner_text(k % "Pizza" + " small"))
            await g.click(k % "Österreichisch"); beide = await g.locator("#gastro .lokal").count(); texte = await g.locator("#gastro .lokal summary").all_text_contents()
            melde(pizza == soll > 3 and beide > pizza and all("Pizza" in t or "Österreichisch" in t for t in texte), "Küche: Pizza", pizza, "und Österreichisch", beide)
            await g.click(k % "Pizza"); await g.click(k % "Österreichisch")
            await g.click("#menu-days [data-day] >> nth=0")
            melde(await g.locator("#gastro").is_hidden() and await g.locator("#menus").is_visible(), "zurück zu den Menüs")
            await c.close()
        # Startseite → Schnellzugriff, Karte mit allen Lokalen
        c = await b.new_context(viewport={"width": 390, "height": 860}, service_workers="block", timezone_id="Europe/Vienna", locale="de-AT"); g = await c.new_page(); errs = []
        g.on("pageerror", lambda e: errs.append(str(e))); await g.clock.install(time=ZEIT)
        await g.route("**/*", lambda r: r.fulfill(status=200, body="") if "uhr=" in r.request.url else r.continue_() if r.request.url.startswith(BASE) else r.abort())
        await g.goto(BASE); await g.click("text=Jetzt geöffnete Lokale"); await g.clock.run_for(1000); await g.wait_for_selector("#gastro .lokal")
        melde(True, "Startseite → Jetzt geöffnet")
        await g.click("#gastro .lokal >> nth=3"); name = await g.inner_text("#gastro .lokal[open] h3"); await g.click('#gastro .lokal[open] a[href="#karte"]'); await g.wait_for_selector("#map-card h3")
        melde(await g.inner_text("#map-card h3") == name, "Lokal → Karte", name, "|", await g.inner_text("#map-card .z-s >> nth=0"))
        await g.click("#map-card .zu"); await g.click('[data-layer="lokale"]'); melde(await g.locator("#map-list .z").count() == 40 and not errs, "Karte: alle Lokale", errs[:2])
        await b.close()
    sys.exit(1 if fehler else 0)
asyncio.run(main())
