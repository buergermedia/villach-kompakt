"""Browser-Test der Startseite (nicht Teil von pytest).
Aufruf: im Ordner site „python -m http.server 8766“ starten, dann „python tests/browser_startseite.py“.
Prüft die Kachel-Reihenfolge zu mehreren Tageszeiten, JavaScript-Fehler und den Sprung zu „Platz buchen“."""
import asyncio, sys
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright
import os
BASE = os.environ.get("BASE", "http://localhost:8766/")
SCEN = [("2026-12-21T08:00", 390), ("2026-12-21T12:00", 390), ("2026-12-21T19:30", 1280),
        ("2026-12-24T16:00", 1280), ("2026-12-25T11:00", 390), ("2026-12-26T10:00", 390)]
async def run():
    fails = 0
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for t, w in SCEN:
            ctx = await b.new_context(viewport={"width": w, "height": 900}, timezone_id="Europe/Vienna", locale="de-AT", service_workers="block")
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
            await ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(BASE) else r.continue_())
            await ctx.route("**/manifest.webmanifest?uhr=*", lambda r: r.fulfill(status=200, body="", headers={}))   # keine Server-Uhr → Testzeit gilt
            await pg.clock.install(time=datetime.fromisoformat(t).replace(tzinfo=ZoneInfo("Europe/Vienna")))
            await pg.goto(BASE + "#start")
            await pg.wait_for_selector("#dash .tile", timeout=10000)
            hello = await pg.inner_text("#hello h1")
            ids = await pg.eval_on_selector_all("#dash section.tile", "els => els.map(e => e.id.replace('t-',''))")
            errs = [e for e in errs if "net::ERR_FAILED" not in e and "Failed to load resource" not in e]
            ok = ids[-1] == "quick" and not errs
            fails += not ok
            print(("OK  " if ok else "FAIL"), t, w, hello, "|", " > ".join(ids), errs[:3])
            await pg.screenshot(path=f"/tmp/start_{t[-5:].replace(':','')}_{t[8:10]}_{w}.png", full_page=True)
            await ctx.close()
        # Sprung zu den Plätzen mit Filter
        ctx = await b.new_context(viewport={"width": 390, "height": 900}, service_workers="block")
        pg = await ctx.new_page()
        await pg.goto(BASE + "#start"); await pg.wait_for_selector("#t-freizeit")
        await pg.click('#t-freizeit [data-sport="padel"]'); await pg.wait_for_timeout(800)
        names = await pg.locator("#courts .court h3").all_inner_texts()
        top = await pg.evaluate("document.querySelector('#courts-h').getBoundingClientRect().top")
        ok = names == ["Padel Ten Villach", "Tennis Center & Padelbase Annenheim"] and abs(top) < 140
        fails += not ok
        print("OK  " if ok else "FAIL", "Freizeit→Padel", names, round(top))
        await b.close()
    sys.exit(1 if fails else 0)
asyncio.run(run())
