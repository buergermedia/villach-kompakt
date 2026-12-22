"""Browser-Test Reiter Sport (Filter, Sporttermine, Kartensprung). Aufruf wie browser_startseite.py."""
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright
async def m():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w in (390,1280):
            ctx=await b.new_context(viewport={"width":w,"height":900},timezone_id="Europe/Vienna",service_workers="block"); pg=await ctx.new_page()
            errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
            await ctx.route("**/manifest.webmanifest?uhr=*", lambda r: r.fulfill(status=200, body=""))
            await pg.clock.install(time=datetime(2026,12,21,11,30,tzinfo=ZoneInfo("Europe/Vienna")))
            await pg.goto("http://localhost:8766/#sport"); await pg.wait_for_selector("#freizeit .court")
            n_all=await pg.locator("#freizeit .court").count()
            t7=await pg.locator("#fz-termine li").all_inner_texts()
            await pg.click('#fz-kat [data-kat="eis"]'); await pg.wait_for_timeout(200)
            eis=await pg.locator("#freizeit .court h3").all_inner_texts(); teis=len(await pg.locator("#fz-termine li").all_inner_texts())
            await pg.click('#fz-opt [data-opt="gratis"]'); await pg.wait_for_timeout(200)
            eisfree=await pg.locator("#freizeit .court h3").all_inner_texts()
            await pg.click('#fz-kat [data-kat=""]'); await pg.click('#fz-opt [data-opt="gratis"]'); await pg.click('#fz-opt [data-opt="familie"]'); await pg.wait_for_timeout(200)
            fam=len(await pg.locator("#freizeit .court").all())
            await pg.click('#fz-when [data-when="0"]'); await pg.wait_for_timeout(200)
            today=await pg.locator("#fz-termine li").all_inner_texts()
            print(w, "alle",n_all,"| eis",eis,"termine eis",teis,"| eis+gratis",eisfree,"| familie",fam)
            print("   7 Tage:", [x.replace("\n"," ") for x in t7])
            print("   heute:", today, "| errs", errs)
            await pg.locator("#freizeit-h").scroll_into_view_if_needed()
            await pg.screenshot(path=f"/tmp/sport_{w}.png")
            # Karte: Sprung zu Gerlitzen
            await pg.click('#fz-opt [data-opt="familie"]'); await pg.click('#fz-kat [data-kat="berg"]'); await pg.wait_for_timeout(200)
            await pg.click('#freizeit [data-map="Gerlitzen Alpe"]')
            await pg.wait_for_selector(".leaflet-popup-content", timeout=8000)
            print("   Karte:", (await pg.inner_text(".leaflet-popup-content")).replace("\n"," ")[:140])
            await ctx.close()
        await b.close()
asyncio.run(m())
