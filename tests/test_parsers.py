"""Tests mit gespeicherten Original-Seiten (Stand 14.12.2026). Aufruf: python -m pytest -q"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))

from core import find_price  # noqa: E402
from sources import info, menus  # noqa: E402

FX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 14)


def fx(name):
    return (FX / name).read_text(encoding="utf-8")


def test_price():
    assert find_price("mit Gran Moravia 9,40€") == "9,40 €"
    assert find_price("€ 10,90") == "10,90 €"
    assert find_price("|15,90|") == "15,90 €"
    assert find_price("ohne Preis") is None


def test_villach():
    items = menus.parse_villach(fx("villach_mittag.html"), TODAY)
    assert [i["name"] for i in items] == ["Café Konditorei Restaurant Rainer", "SEVEN FOUR EIGHT"]
    rainer = items[0]
    assert rainer["menu_price"] == "10,90 €"
    assert rainer["dishes"][0]["label"] == "Vorspeise"
    assert rainer["dishes"][1]["lines"][0].startswith("HÜHNERKEULE")
    assert rainer["address"].startswith("Oberer Kirchenplatz 5")
    assert items[1]["menu_price"] == "22,00 €"
    assert menus.parse_villach(fx("villach_mittag.html"), date(2026, 12, 15)) == []


def test_traffic():
    t = info.parse_traffic(fx("villach_verkehr.html"))
    assert t["stand"] == "13.12.2026"
    assert len(t["items"]) == 2
    assert t["items"][0]["section"] == "Sperren & Umleitungen"
    assert "A10" in t["items"][0]["text"]
    assert t["items"][1]["section"] == "Verkehrsbehinderungen"


def test_rss():
    items = info.parse_rss(fx("kleinezeitung_villach.xml"), "Kleine Zeitung")
    assert len(items) > 10 and items[0]["title"] and items[0]["url"].startswith("https://")
    some = info.parse_rss(fx("kleinezeitung_villach.xml"), "KZ", "Schutzengel")
    assert 1 <= len(some) < len(items)


def test_event_occurrences():
    weekly = {"eventSchedule": [{"startDate": "2026-04-17", "repeatFrequency": "P1W",
                                 "byDay": ["https://schema.org/Friday"],
                                 "exceptDate": ["2026-12-25T08:00:00+01:00"]}]}
    occ = info.occurrences(weekly, TODAY, date(2026, 12, 31))
    assert occ == [date(2026, 12, 18)]  # 25.12. ausgenommen
    single = {"eventSchedule": [{"startDate": "2026-12-17", "endDate": "2026-12-17", "startTime": "20:00"}]}
    assert info.occurrences(single, TODAY, date(2026, 12, 24)) == [date(2026, 12, 17)]
    past = {"eventSchedule": [{"startDate": "2026-09-08", "endDate": "2026-09-08"}]}
    assert info.occurrences(past, TODAY, date(2026, 12, 24)) == []


def test_build_events_groups_ongoing():
    raw = [
        {"name": "Villacher Advent 2026", "eventSchedule": [{"startDate": "2026-11-13", "endDate": "2026-12-31",
                                                             "repeatFrequency": "P1D", "startTime": "18:00"}]},
        {"name": "Die Paldauer - Weihnachtskonzert", "location": [{"name": "Congress Center Villach"}],
         "eventSchedule": [{"startDate": "2026-12-14", "endDate": "2026-12-14", "startTime": "20:00"}]},
        {"name": "SHG Test", "eventSchedule": [{"startDate": "2026-12-15"}]},
    ]
    ev = info.build_events(raw, TODAY, 10, ["^SHG "])
    assert [e["title"] for e in ev["ongoing"]] == ["Villacher Advent 2026"]
    assert ev["upcoming"][0]["title"].startswith("Die Paldauer")
    assert ev["upcoming"][0]["time"] == "20:00"
    assert all(not e["title"].startswith("SHG") for e in ev["upcoming"])


def test_biweekly_and_multiple_schedules():
    ev = {"eventSchedule": [{"startDate": "2026-11-24", "endDate": "2026-12-22", "repeatFrequency": "P2W",
                             "byDay": ["https://schema.org/Tuesday"], "exceptDate": ["2026-12-08"]}]}
    assert info.occurrences(ev, TODAY, date(2026, 12, 31)) == [date(2026, 12, 22)]
    multi = {"eventSchedule": [{"startDate": "2026-09-08", "endDate": "2026-09-08"},
                               {"startDate": "2026-12-15", "endDate": "2026-12-15"}]}
    assert info.occurrences(multi, TODAY, date(2026, 12, 24)) == [date(2026, 12, 15)]


# ---------------------------------------------------------------- Wochenkarten einzelner Lokale
import json  # noqa: E402

CFG = {c["id"]: c for c in json.loads((ROOT / "scraper" / "config.json").read_text())["menus"]}
LX = FX / "lokale"


class _F:
    def __init__(self, name):
        self.name = name

    def text(self, url):
        return (LX / f"{self.name}.html").read_text(encoding="utf-8")

    def bytes(self, url):
        return (LX / f"{self.name}.pdf").read_bytes()


def weekly(cid, fname, day):
    res = menus.fetch_weekly(_F(fname), CFG[cid], day)
    return res[0] if res else None


def test_weekly_html_with_dates():
    a = weekly("augustin_atrio", "augustin", date(2026, 12, 15))
    assert a["dishes"][0]["lines"][0] == "Faschiertes Laibchen" and a["dishes"][0]["price"] == "13,90 €"
    assert weekly("augustin_atrio", "augustin", date(2026, 12, 21)) is None  # nächste Woche -> veraltet
    alt = {"id": "zauchnerwirt", "type": "weekly", "name": "Zauchnerwirt (nicht mehr in der Liste)", "url": "https://example.org",
           "selector": ".wochenmenue", "stop": "^Menüs$", "menu_price": r"Menüpreis:\s*€?\s*(\d+,\d{2})"}     # Ruhetag und ein Preis für alle Gerichte
    z = menus.fetch_weekly(_F("zauchner"), alt, TODAY)[0]
    assert z["status"] == "ruhetag"
    z = menus.fetch_weekly(_F("zauchner"), alt, date(2026, 12, 18))[0]
    assert "Speck-Käsespätzle" in " ".join(z["dishes"][0]["lines"]) and z["menu_price"] == "10,90 €"
    i = weekly("inside", "inside", date(2026, 12, 17))
    assert "Wienerschnitzel" in i["dishes"][0]["lines"][0]
    s = weekly("748", "748", TODAY)
    assert [d["label"] for d in s["dishes"]] == ["Vorspeise", "Hauptgang", "Dessert"]


def test_weekly_week_checks():
    f = weekly("frierss", "frierss", date(2026, 12, 16))
    assert f["dishes"][0]["lines"][0] == "Pulled Pork Burger" and f["dishes"][0]["price"] == "19,90 €"
    assert weekly("stadtschenke", "stadtschenke", TODAY) is None          # Karte ist KW 50, heute KW 51
    assert weekly("stadtschenke", "stadtschenke", date(2026, 12, 10))["menu_price"] == "10,90 €"
    # Feiertagswoche ohne „Freitag“ auf der Karte
    x = weekly("stadtschenke", "stadtschenke_xmas", date(2026, 12, 23))
    assert "Fleischnudeln" in str(x["dishes"]) and x["menu_price"] == "10,90 €"
    assert weekly("stadtschenke", "stadtschenke_xmas", date(2026, 12, 25)) is None


def test_weekly_pdfs():
    b = weekly("bacherwirt", "bacherwirt", date(2026, 12, 18))
    assert b["dishes"][-1]["lines"][0].startswith("Tortelloni") and b["dishes"][-1]["price"] == "14,40 €"
    assert all("A, C" not in l for d in b["dishes"] for l in d["lines"])  # Allergene entfernt
    assert weekly("stadtwirt", "stadtwirt", TODAY) is None                # PDF vom 13.12.
    sw = weekly("stadtwirt", "stadtwirt", date(2026, 12, 13))
    assert len(sw["dishes"]) == 6 and sw["dishes"][0]["price"] == "17,90 €"


def test_overrides():
    import run
    rs = [{"name": "INTERSPAR-Restaurant Villach", "address": None, "lat": None, "lon": None},
          {"name": "INTERSPAR-Restaurant Villach, ATRIO", "address": None, "lat": None, "lon": None},
          {"name": "Restaurant Milo", "address": None, "lat": None, "lon": None}]
    out = run.apply_overrides(rs, json.loads((ROOT / "scraper" / "lokale.json").read_text()))
    assert [r["name"] for r in out] == ["INTERSPAR-Restaurant (Innenstadt & ATRIO)", "Restaurant Milo"]
    assert out[0]["address"].startswith("Ringmauergasse 9")


def test_more_restaurants():
    h = weekly("hanschur", "hanschur", TODAY)
    assert h["dishes"][1]["price"] == "9,40 / 11,60 €" and h["dishes"][1]["lines"] == ["Fleisch-Nudel mit Sauerkraut"]
    assert weekly("hanschur", "hanschur", date(2026, 12, 17))["dishes"][0]["lines"][0] == \
        "Schweinsbraten mit Sauerkraut und Semmelknödel"  # Silbentrennung im PDF
    # Weihnachtswoche: anderer Dateiname, "Montag: 1. …" (Nummer statt Datum), Zeitraum "21.12.2026 und 23.12.2025"
    x = weekly("hanschur", "hanschur_xmas", date(2026, 12, 21))
    assert x["dishes"][1] == {"lines": ["Kärntner Käsnudel mit kleinem Salat"], "price": "9,40 / 11,60 €", "label": None}
    assert weekly("hanschur", "hanschur_xmas", date(2026, 12, 23))["dishes"][0]["lines"] == ["Putenpariser mit Erbsen-Reis und Salat"]
    assert weekly("hanschur", "hanschur_xmas", date(2026, 12, 28)) is None
    s = weekly("stern", "stern", date(2026, 12, 16))
    assert [d["label"] for d in s["dishes"]] == ["Tagesteller", "Vegan"] and s["menu_price"] == "12,90 €"
    assert weekly("hopf", "hopf", TODAY) is None  # Montag geschlossen
    assert weekly("hopf", "hopf", date(2026, 12, 15))["menu_price"] == "10,00 €"
    p = weekly("primavera", "primavera", date(2026, 12, 10))
    assert len(p["dishes"]) == 4 and p["dishes"][0]["lines"] == ["Penne mit Pesto Genovese"]
    assert weekly("primavera", "primavera", date(2026, 12, 8))["status"] == "ruhetag"  # Feiertag
    assert weekly("primavera", "primavera", TODAY) is None  # Karte der Vorwoche
    assert weekly("bellini", "bellini", TODAY)["dishes"][0]["price"] == "10,50 €"
    b = weekly("bacchus", "bacchus", date(2026, 12, 9))
    assert len(b["dishes"]) == 2 and b["menu_price"] == "14,90 €"   # "oder" trennt die Gerichte
    assert weekly("bacchus", "bacchus", TODAY) is None


# ---------------------------------------------------------------- weitere Event-Quellen

def test_vsv_home_games():
    g = info.parse_vsv(fx("vsv_spielplan.html"), TODAY, 10)
    assert [(e["date"], e["time"], e["title"]) for e in g] == [
        ("2026-12-16", "19:15", "Eishockey: VSV – HC Innsbruck"),
        ("2026-12-18", "19:15", "Eishockey: VSV – HC Bozen"),
        ("2026-12-22", "19:15", "Eishockey: VSV – Fehérvár AV19"),
    ]  # Auswärtsspiel am 20.12. fehlt zu Recht
    assert info.parse_vsv(fx("vsv_spielplan.html"), date(2026, 12, 30), 3)[0]["date"] == "2027-01-01"  # Jahreswechsel


def test_eislauf():
    e = info.parse_eislauf(fx("stadthalle_eis.html"), TODAY, 10)
    assert e and e[0]["date"] == "2026-12-16" and e[0]["time"] == "14:00" and e[0]["end_time"] == "16:00"


def test_region_filter_and_dedupe():
    class F:
        def __init__(self):
            self.calls = 0

        def post_json(self, url, payload):
            name = "events_sample.json" if "widgets.villach.at" in url else "region_events_sample.json"
            return {"@graph": json.loads(fx(name)), "meta": {"pages": 1}}

        def text(self, url):
            return fx("vsv_spielplan.html") if "ecvsv" in url else fx("stadthalle_eis.html")

    cfg = json.loads((ROOT / "scraper" / "config.json").read_text())["events"]
    ev = info.fetch_events(F(), cfg, TODAY)
    titles = [e["title"] for e in ev["upcoming"]]
    assert titles.count("Die Paldauer - Weihnachtskonzert") == 1             # Stadt + Region -> einmal
    assert titles.count("Gaia Banfi | Support: fridolin_schneck") == 1
    assert "Winter Opening 2026" in titles and "Mario Oberhofer lädt zum künstlerischen Abschied" in titles
    assert not any("Feldkirchen" in t for t in titles)                        # außerhalb des Gebiets
    wo = next(e for e in ev["upcoming"] if e["title"] == "Winter Opening 2026")
    assert wo["town"] == "Treffen am Ossiachersee"
    assert any(e["title"].startswith("Eishockey") for e in ev["upcoming"])
    assert any(e["title"] == "Publikumseislauf" for e in ev["upcoming"])


# ---------------------------------------------------------------- Kino
from sources import kino  # noqa: E402


def test_cineplexx():
    d = date(2026, 12, 15)
    cpx = kino.parse_cineplexx(json.loads(fx("cineplexx_1018_2026-12-15.json")), d, "Cineplexx Villach")
    kater = next(s for s in cpx if s["title"] == "Der Kater mit Hut")
    assert [t["t"] for t in kater["times"]] == ["16:45", "17:45"]
    assert kater["times"][0]["tag"] is None and kater["times"][1]["tag"] == "3D"
    assert all(s["date"] == "2026-12-15" for s in cpx)
    st = kino.parse_cineplexx(json.loads(fx("cineplexx_1029_2026-12-15.json")), d, "Stadtkino Villach")
    assert [s["title"] for s in st][0] == "Auf der Suche nach der Weihnachtswerkstatt"
    assert not any(s["title"].startswith("*") for s in cpx + st)


def test_uncut_filmstudio():
    fs = kino.parse_uncut(fx("uncut_filmstudio.html"), "Filmstudio", "https://www.uncut.at/villach/filmstudio/")
    tue = [s for s in fs if s["date"] == "2026-12-15"]
    assert {s["title"] for s in tue} == {"Leica - Ein Jahrhundert in Bildern", "Wildwood"}
    assert tue[0]["times"][0]["tag"] == "OmU"


# ---------------------------------------------------------------- News
def _news_cfg():
    import json
    return json.load(open(ROOT / "scraper" / "config.json", encoding="utf-8"))["news"]


def test_news_stadt_villach_feed():
    from sources.info import parse_rss
    items = parse_rss((FX / "news" / "stadt_villach.xml").read_text(encoding="utf-8"), "Stadt Villach")
    t = {i["title"]: i for i in items}
    it = t["Bildungsmesse: Der eigenen Zukunft auf der Spur"]
    assert it["date"] == "2026-12-11"            # <date>11.12.2026</date>, nur Tag
    assert it["url"].startswith("https://villach.at/Stadt-Erleben/News/")
    assert "Stärken" in it["teaser"] and "&#" not in it["teaser"]


def test_news_polizei_ortsfilter():
    from sources.info import parse_rss
    c = _news_cfg()
    pol = next(f for f in c["feeds"] if f["name"] == "Polizei Kärnten")
    items = parse_rss((FX / "news" / "polizei_ktn.xml").read_text(encoding="utf-8-sig"), "Polizei Kärnten",
                      c["region"], c["exclude"], pol["link"])
    titles = [i["title"] for i in items]
    assert "Schwere Körperverletzung in Villach" in titles
    assert "Verkehrsunfall im Bezirk Villach Land" in titles
    # nur „ins LKH Villach gebracht“ bzw. „FF Villach“ -> kein Villach-Ereignis
    assert "Schiunfall mit Fahrerflucht im Bezirk Hermagor" not in titles
    assert "Verkehrsunfall mit Personenschaden und Alkoholisierung" not in titles
    assert all(i["url"] == pol["link"] for i in items)           # Feed hat keine Artikel-Links
    assert not items[0]["teaser"].startswith(("Aktuelle", "Presseaussendung"))


def test_news_meinbezirk_und_krone():
    from sources.info import parse_rss
    c = _news_cfg()
    mb = parse_rss((FX / "news" / "meinbezirk_villach.xml").read_text(encoding="utf-8"), "MeinBezirk Villach")
    assert mb[0]["title"] == "Wärmelampe setzt Käfig von Schildkröte in Brand"
    assert mb[0]["date"].startswith("2026-12-14T08:06")
    kr = parse_rss((FX / "news" / "krone_kaernten.xml").read_text(encoding="utf-8"), "Krone", c["region"], c["exclude"])
    kt = [i["title"] for i in kr]
    assert any("Schildkröte" in t for t in kt)
    assert not any("Klagenfurter Budget" in t for t in kt)


def test_fetch_news_dedupe():
    from datetime import date
    from sources.info import fetch_news
    files = {"a": "meinbezirk_villach.xml", "b": "meinbezirk_villach.xml", "c": "stadt_villach.xml"}

    class F:
        def text(self, url):
            if url == "x":
                raise IOError("offline")
            return (FX / "news" / files[url]).read_text(encoding="utf-8")
    cfg = {"limit": 100, "max_age_days": 7, "feeds": [{"name": "A", "url": "a"}, {"name": "B", "url": "b"},
                                                    {"name": "C", "url": "c"}, {"name": "X", "url": "x"}]}
    out = fetch_news(F(), cfg, date(2026, 12, 14))
    urls = [i["url"] for i in out["items"]]
    assert len(urls) == len(set(urls))
    assert {i["source"] for i in out["items"]} == {"A", "C"}       # B nur Duplikate
    assert all(i["date"] >= "2026-12-07" for i in out["items"] if i["date"])
    assert out["errors"] and out["errors"][0].startswith("X:")


def test_fetch_news_ersatzlink_kein_duplikat():
    from datetime import date
    from sources.info import fetch_news
    c = _news_cfg()
    pol = next(f for f in c["feeds"] if f["name"] == "Polizei Kärnten")

    class F:
        def text(self, url):
            return (FX / "news" / "polizei_ktn.xml").read_text(encoding="utf-8")
    out = fetch_news(F(), {**c, "feeds": [pol]}, date(2026, 12, 14))
    assert len(out["items"]) >= 4



def test_news_verleger_kurztext_nur_aus_eigenem_feed():
    from sources.info import parse_rss
    xml = """<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
      <item><title>Mit Vorspann</title><link>https://x/1</link><description>Vom Verlag selbst.</description>
            <content:encoded><![CDATA[<p>Volltext des Artikels</p>]]></content:encoded></item>
      <item><title>Nur Volltext</title><link>https://x/2</link><description></description>
            <content:encoded><![CDATA[<p>Volltext des Artikels</p>]]></content:encoded></item>
    </channel></rss>"""
    pub = {i["title"]: i["teaser"] for i in parse_rss(xml, "Verlag", publisher=True)}
    assert pub == {"Mit Vorspann": "Vom Verlag selbst.", "Nur Volltext": None}
    other = {i["title"]: i["teaser"] for i in parse_rss(xml, "Stadt")}
    assert other["Nur Volltext"] == "Volltext des Artikels"
    assert all(i["teaser"] is None for i in parse_rss(xml, "Verlag", publisher=True, teaser=False))
    c = _news_cfg()
    assert {f["name"] for f in c["feeds"] if not f.get("publisher")} == {"Stadt Villach", "Polizei Kärnten"}


# ---------------------------------------------------------------- Sport
def test_sport_tabelle():
    import json
    from sources.sport import parse_table
    rows = parse_table(json.loads((FX / "sport" / "icehl_table_2026.json").read_text(encoding="utf-8")))
    assert len(rows) == 14 and rows[0]["pos"] == 1
    vsv = next(r for r in rows if r["short"] == "VSV")
    assert (vsv["pos"], vsv["gp"], vsv["pts"], vsv["diff"], vsv["team"]) == (10, 27, 34, -14, "VSV")
    # Punkte-Kontrolle 3-2-1: 8*3 + 3*2 + 4*1 = 34
    assert vsv["w"] * 3 + vsv["wot"] * 2 + vsv["lot"] == vsv["pts"]
    assert next(r for r in rows if r["short"] == "HCI")["team"] == "Innsbruck"


def test_sport_naechstes_heimspiel():
    import json
    from datetime import datetime
    from core import TZ
    from sources.sport import parse_matches
    data = json.loads((FX / "sport" / "icehl_matches_2026.json").read_text(encoding="utf-8"))
    v = parse_matches(data, 1, datetime(2026, 12, 14, 10, 0, tzinfo=TZ))
    nh = v["next_home"]
    assert nh["start"] == "2026-12-16T19:15+01:00" and nh["opponent"] == "Innsbruck" and nh["home"]
    assert nh["arena"] == "Villacher Stadthalle" and "ecvsv.at/tickets" in nh["tickets"]
    assert v["next_game"] is None                  # nächstes Spiel IST das Heimspiel
    last = v["last_game"]
    assert last["opponent_short"] == "PIV" and last["score"] == "6:3" and last["won"]
    # nach dem 18.12. ist das nächste Spiel auswärts (20.12. in Budapest), Heimspiel erst 22.12.
    v2 = parse_matches(data, 1, datetime(2026, 12, 19, 9, 0, tzinfo=TZ))
    assert v2["next_game"]["opponent_short"] == "FTC" and not v2["next_game"]["home"]
    assert v2["next_home"]["start"].startswith("2026-12-22")
    # während des Spiels (Status noch BEFORE_MATCH) bleibt es angezeigt
    v3 = parse_matches(data, 1, datetime(2026, 12, 16, 20, 30, tzinfo=TZ))
    assert v3["next_home"]["start"].startswith("2026-12-16")


def test_sport_season_und_newsfilter():
    import json, re
    from datetime import date
    from sources.sport import season_start, is_sport
    assert season_start(date(2026, 12, 14)) == 2026 and season_start(date(2027, 2, 1)) == 2026
    assert season_start(date(2027, 9, 1)) == 2027
    c = json.load(open(ROOT / "scraper" / "config.json", encoding="utf-8"))["sport"]
    rx, ux = re.compile(c["news_regex"], re.I), re.compile(c["news_url_regex"], re.I)
    assert is_sport({"title": "KAC gibt 2:0-Führung her, VSV siegt!"}, rx, ux)
    assert is_sport({"title": "Erster KEHV-Talk", "url": "https://www.meinbezirk.at/villach/c-sport/x_a1"}, rx, ux)
    assert not is_sport({"title": "Bildungsmesse: Der eigenen Zukunft auf der Spur"}, rx, ux)
    assert not is_sport({"title": "Wärmelampe setzt Käfig von Schildkröte in Brand"}, rx, ux)


# ---------------------------------------------------------------- Mittag: Vorschau nächste Tage
def test_preview_days():
    import run
    assert [d.isoformat() for d in run.preview_days(date(2026, 12, 17))] == \
        ["2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"]          # Do -> vier Werktage samt Wochenende
    assert run.preview_days(date(2026, 12, 13))[0] == date(2026, 12, 14)  # Sonntag -> Montag


def test_caching_fetcher_laedt_nur_einmal():
    import run

    class Count:
        n = 0

        def text(self, url):
            Count.n += 1
            if "tot" in url:
                raise IOError("offline")
            return "x"
    cf = run.CachingFetcher(Count())
    assert cf.text("a") == cf.text("a") == "x"
    for _ in range(3):
        try:
            cf.text("tot")
        except IOError:
            pass
    assert Count.n == 2


def test_menus_for_day_nur_wochenkarten(monkeypatch):
    import run

    class F:  # Augustin-Karte für die Wochenkarte; alles andere „offline“
        def text(self, url):
            if "augustin" in url:
                return (LX / "augustin.html").read_text(encoding="utf-8")
            raise IOError("offline")

        def bytes(self, url):
            raise IOError("offline")
    cfg = {**run.CFG, "menus": [CFG["augustin_atrio"], CFG["stadtwirt"], CFG["villach_stadtmarketing"]]}
    monkeypatch.setattr(run, "CFG", cfg)
    di = run.menus_for_day(run.CachingFetcher(F()), date(2026, 12, 15), TODAY)[0]
    assert [r["name"] for r in di] == [CFG["augustin_atrio"]["name"]]
    assert di[0]["dishes"][0]["lines"][0] == "Faschiertes Laibchen"
    assert run.menus_for_day(F(), date(2026, 12, 21), TODAY)[0] == []        # Karte der Vorwoche nicht übernehmen


def test_wochenkarte_ohne_datum_nicht_fuer_naechste_woche(monkeypatch):
    import run
    src = {"id": "test", "type": "weekly", "name": "Test", "url": "x", "selector": "x", "trust_weekday": True}
    seen = []

    def fake(fetch, cfg, day):
        seen.append((day, cfg.get("trust_weekday")))
        return []
    monkeypatch.setattr(run, "CFG", {**run.CFG, "menus": [src]})
    monkeypatch.setitem(run.menus.ADAPTERS, src["type"], fake)
    run.menus_for_day(None, date(2026, 12, 17), TODAY)                   # gleiche Woche
    run.menus_for_day(None, date(2026, 12, 21), TODAY)                   # nächste Woche
    assert seen == [(date(2026, 12, 17), True), (date(2026, 12, 21), False)]


def test_alle_lokale_mit_adresse_und_koordinaten():
    import re
    for c in CFG.values():
        if c["type"] != "weekly":
            continue
        assert re.search(r"\d{4} ", c.get("address") or ""), f"{c['id']}: Adresse mit PLZ fehlt"
        assert 46.4 < c["lat"] < 46.8 and 13.6 < c["lon"] < 14.1, f"{c['id']}: Koordinaten fehlen/außerhalb"


# ---------------------------------------------------------------- Verkehr: EVIS.AT
def _traffic_cfg():
    import json
    return json.load(open(ROOT / "scraper" / "config.json", encoding="utf-8"))["traffic"]


def test_evis_fahrtrichtung_zaehlt_nicht_als_ort():
    from sources.info import parse_evis
    c = _traffic_cfg()
    items = parse_evis((FX / "traffic" / "evis_asf_unplanned.xml").read_text(encoding="utf-8"),
                       "Aktuelle Störungen", c["region"], c["exclude"], TODAY)
    texts = [i["text"] for i in items]
    assert len(items) == 1 and "Knoten Villach (km 365.5)" in texts[0]   # Unfall bei Villach: ja
    assert not any("Zetzenberg" in t or "Tunnel Tauern" in t for t in texts)  # nur „Richtung Villach“: nein


def test_evis_baustellen_kaernten_ort_und_gueltigkeit():
    from sources.info import parse_evis
    c = _traffic_cfg()
    items = parse_evis((FX / "traffic" / "evis_ktn_planned.xml").read_text(encoding="utf-8"),
                       "Baustellen & Sperren", c["region"], c["exclude"], TODAY)
    titles = [i["title"] for i in items]
    assert "Adlerstraße Straßensperre, Bauarbeiten" in titles
    assert "Gerlitzen Gipfelstraße Straßensperre, Wintersperre" in titles
    assert not any(t.startswith(("Nockalmstraße", "L4 ")) for t in titles)    # andere Bezirke
    assert not any(t.startswith("Testgasse") for t in titles)                 # abgelaufen (Oktober)
    assert next(i for i in items if i["title"].startswith("Adler"))["author"] == "Stadt Villach"


def test_evis_autobahn_baustellen_nur_raum_villach_und_naechste_14_tage():
    from sources.info import parse_evis
    c = _traffic_cfg()
    items = parse_evis((FX / "traffic" / "evis_asf_planned.xml").read_text(encoding="utf-8"),
                       "Baustellen & Sperren", c["region"], c["exclude"], TODAY)
    texts = " | ".join(i["text"] for i in items)
    assert "Oswaldiberg" in texts and "Wernberg" in texts
    assert "Gleisdorf" not in texts and "Steinberg" not in texts and "Lammertal" not in texts
    assert "15.03.2027" not in texts                                         # beginnt erst in 3 Monaten


def test_fetch_traffic_kombiniert_und_ueberlebt_ausfall():
    from sources.info import fetch_traffic
    c = _traffic_cfg()
    files = {c["url"]: None, **{f["url"]: n for f, n in zip(c["evis"], [
        "evis_asf_unplanned.xml", "evis_ktn_unplanned.xml", "evis_police_ktn.xml",
        "evis_ktn_planned.xml", "evis_asf_planned.xml"])}}

    class F:
        def text(self, url):
            if files[url] is None:
                raise IOError("Stadtseite offline")
            return (FX / "traffic" / files[url]).read_text(encoding="utf-8")
    out = fetch_traffic(F(), c, TODAY)
    assert out["errors"] == ["Stadt Villach: Stadtseite offline"]
    secs = [i["section"] for i in out["items"]]
    assert secs[0] == "Aktuelle Störungen" and secs[-1] == "Baustellen & Sperren"
    assert len({i["text"] for i in out["items"]}) == len(out["items"])


def test_homepage_link():
    from sources.menus import homepage
    assert homepage("https://www.748.at/hungry-thirsty") == "https://www.748.at"
    assert homepage("http://www.lokal.at/?utm_campaign=x") == "http://www.lokal.at"
    assert all(c.get("website", "").startswith("https://") for c in CFG.values() if c["type"] == "weekly")


# ---------------------------------------------------------------- Wetter
def test_wetter_metno():
    import json
    from sources.weather import parse_metno, describe
    w = parse_metno(json.loads((FX / "weather" / "metno_villach.json").read_text(encoding="utf-8")), TODAY)
    assert [d["date"] for d in w["days"]] == ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"]
    assert all(d["min"] <= d["max"] for d in w["days"])
    assert w["now"]["temp"] == 8 and w["now"]["text"] == "teils bewölkt"
    assert w["days"][3]["rain_mm"] == 1.6
    assert describe("heavyrainandthunder")[1] == "Gewitter" and describe("clearsky_night")[1] == "sonnig"


def test_wetter_ohne_user_agent_bricht_ab():
    import pytest
    from sources.weather import fetch_weather
    with pytest.raises(ValueError):
        fetch_weather(None, {"lat": 1, "lon": 1, "user_agent": "BITTE-ANPASSEN x"}, TODAY)


def test_events_mit_adresse():
    import json
    from sources.info import build_events
    raw = json.loads((FX / "events_sample.json").read_text(encoding="utf-8"))
    res = build_events(raw, TODAY, 10, [])
    alle = res["upcoming"] + res["ongoing"]
    ccv = [e for e in alle if e["location"] == "Congress Center Villach"]
    assert ccv and ccv[0]["address"] == "Europaplatz 1, 9500 Villach"
    assert all("address" in e for e in alle)


# ---------------------------------------------------------------- Texterkennung & Dubletten
import shutil as _sh

_KARTE = ["Wochenmenü 14.12. - 18.12.2026", "", "Montag", "Gulaschsuppe", "Wiener Schnitzel mit Erdäpfelsalat € 10,90",
          "", "Dienstag", "Frittatensuppe", "Schweinsbraten mit Knödel € 9,90", "", "Mittwoch", "Spinatknödel € 8,90"]


def _karte_als_bild(fmt="PNG") -> bytes:
    import io
    from PIL import Image, ImageDraw, ImageFont
    font = None
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        try:
            font = ImageFont.truetype(f, 34); break
        except OSError:
            pass
    img = Image.new("RGB", (1400, 80 + 52 * len(_KARTE)), "white")
    d = ImageDraw.Draw(img)
    for i, line in enumerate(_KARTE):
        d.text((60, 40 + 52 * i), line, fill="black", font=font or ImageFont.load_default())
    buf = io.BytesIO(); img.save(buf, fmt, **({"resolution": 150} if fmt == "PDF" else {}))
    return buf.getvalue()


class _BytesFetch:
    def __init__(self, data): self.data = data
    def bytes(self, url): return self.data
    def text(self, url, headers=None): return '<img src="/media/wochenkarte-kw51.jpg">'


_OCR = _sh.which("tesseract") and _sh.which("pdftoppm")


def _pruefe(res):
    assert res and res[0]["ocr"] is True and res[0]["status"] == "menu"
    text = " ".join(" ".join(d["lines"]) for d in res[0]["dishes"])
    assert "Schnitzel" in text and "Schweinsbraten" not in text   # nur Montag
    assert any(d.get("price") for d in res[0]["dishes"])


def test_ocr_bild_wochenkarte():
    import pytest
    if not _OCR: pytest.skip("tesseract fehlt")
    from sources.menus import fetch_weekly
    cfg = {"name": "Testwirt", "url": "https://testwirt.at/mittag", "image_link": r"wochenkarte", "mode": "weekly"}
    _pruefe(fetch_weekly(_BytesFetch(_karte_als_bild()), cfg, TODAY))


def test_ocr_gescanntes_pdf():
    import pytest
    if not _OCR: pytest.skip("tesseract fehlt")
    from sources.menus import fetch_weekly
    cfg = {"name": "Testwirt", "url": "https://testwirt.at/karte.pdf", "pdf": True, "mode": "weekly"}
    _pruefe(fetch_weekly(_BytesFetch(_karte_als_bild("PDF")), cfg, TODAY))


def test_textpdf_ohne_ocr():
    from sources.menus import _pdf_lines
    lines, ocr = _pdf_lines((FX / "lokale" / "stadtwirt.pdf").read_bytes())
    assert ocr is False and len(lines) > 5


def test_doppelte_gerichte_werden_gefiltert():
    from run import merge_restaurants
    r = {"name": "Testwirt", "status": "menu", "dishes": [
        {"lines": ["Wiener Schnitzel mit Pommes (A, C, G)"], "price": None, "label": None},
        {"lines": ["Gulaschsuppe"], "price": None, "label": "Suppe"},
        {"lines": ["Wiener Schnitzel mit Pommes € 10,90"], "price": "10,90 €", "label": "Menü 1"},
        {"lines": ["Gulaschsuppe"], "price": None, "label": None},
        {"lines": ["Wiener Schnitzel vom Schwein"], "price": "11,50 €", "label": None}]}
    out = merge_restaurants([[r]])[0]["dishes"]
    assert len(out) == 3
    assert out[0]["price"] == "10,90 €" and out[0]["label"] == "Menü 1"   # Eintrag mit Preis gewinnt, Position bleibt
    assert out[1]["label"] == "Suppe"


def test_ocr_nachkorrektur():
    from sources.menus import _ocr_fix
    assert _ocr_fix("Wochenmenü 14.12. - 18.12.2026\nSchnitzel E 10.90\n| ~ |") [:2] == ["Wochenmenü 14.12. - 18.12.2026", "Schnitzel € 10,90"]


def test_youtube_feed():
    from sources.info import parse_youtube
    v = parse_youtube((FX / "youtube" / "drau_gschichten.xml").read_text(encoding="utf-8"))
    assert v[0]["url"] == "https://www.youtube.com/shorts/WtHubswvhko"
    assert v[0]["teaser"].startswith("Die Tabula Peutingeriana zeigt") and v[0]["teaser"].endswith("kein Name.")
    assert v[1]["title"] == "Heute vor 336 Jahren stürzte der Stadtpfarrturm ein." and v[1]["teaser"] == ""


def test_youtube_kurztext_datum_kein_satzende():
    from sources.info import parse_youtube
    xml = ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
           'xmlns:media="http://search.yahoo.com/mrss/"><entry><yt:videoId>x</yt:videoId><title>T</title>'
           '<media:group><media:description>Eröffnet wurde er am 30. Mai 1864 als Südbahnhof. Später mehr.</media:description>'
           '</media:group></entry></feed>')
    assert parse_youtube(xml)[0]["teaser"] == "Eröffnet wurde er am 30. Mai 1864 als Südbahnhof."


def test_uncut_links_absolut():
    from sources.kino import parse_uncut
    shows = parse_uncut(fx("uncut_filmstudio.html"), "Filmstudio im Stadtkino", "https://www.uncut.at/villach/filmstudio/")
    assert shows and all(s["url"].startswith("https://www.uncut.at/") for s in shows)


def test_lokale_gleiche_adresse_werden_zusammengefuehrt():
    from run import merge_restaurants, apply_overrides
    def r(name, addr, dishes, src):
        return {"name": name, "address": addr, "status": "menu", "source": src,
                "dishes": [{"lines": [d], "price": None, "label": None} for d in dishes]}
    out = merge_restaurants([
        [r("Gasthof Bacher", "Vassacher Straße 58, 9500 Villach", ["Pariser Schnitzel"], "villach.at"),
         r("Imbisse Hanschur", "Hauptplatz 31, 9500 Villach", ["Spinatknödel"], "villach.at"),
         r("INTERSPAR-Restaurant Villach", "Ringmauergasse 9, 9500 Villach", ["Huhn", "Quiche", "Suppe"], "villach.at"),
         r("Augustin Atrio", "Atrio, Kärntner Straße 34, 9500 Villach", ["Bolognese"], "Website")],
        [r("Bacherwirt", "Vassacher Straße 58, 9500 Villach", ["Pariser Schnitzel"], "Website"),
         r("Hanschur Imbisse", "Hauptplatz 31, 9500 Villach", ["Spinatknödel"], "Website"),
         r("INTERSPAR Restaurant", "Ringmauergasse 9 9500 Villach", ["Huhn", "Suppe"], "villach.at"),
         r("Stern", "Hans-Gasser-Platz 9, 9500 Villach", ["Köttbullar"], "Website"),
         r("STERN Restaurant - Frühstück", "Hans-Gasser-Platz 9, 9500 Villach", ["Köttbullar"], "villach.at"),
         # anderes Lokal an derselben Adresse (ATRIO) darf NICHT verschmelzen
         r("Wok Asia ATRIO", "Kärntner Straße 34, 9500 Villach", ["Nudeln"], "villach.at")],
    ])
    names = sorted(x["name"] for x in out)
    assert names == ["Augustin Atrio", "Bacherwirt", "INTERSPAR-Restaurant Villach", "Imbisse Hanschur", "Stern", "Wok Asia ATRIO"]
    inter = next(x for x in out if x["name"].startswith("INTERSPAR"))
    assert len(inter["dishes"]) == 3 and inter["aliases"] == ["INTERSPAR Restaurant"]
    # Handeingabe greift auch über den Zweitnamen
    out = apply_overrides(out, {"INTERSPAR-Restaurant Villach": {"name": "INTERSPAR-Restaurant (Innenstadt & ATRIO)"}})
    assert any(x["name"] == "INTERSPAR-Restaurant (Innenstadt & ATRIO)" for x in out)



def test_grossbuchstaben_werden_lesbar():
    assert menus._fix_caps("SZECHUAN-HUHN MIT GEBRATENEN NUDELN") == "Szechuan-Huhn mit gebratenen Nudeln"
    assert menus._fix_caps("Pasta mit Pesto") == "Pasta mit Pesto"  # normale Schreibung bleibt


def test_tageskarte_mit_ausgeschriebenem_datum():
    lines = ["Tagesempfehlungen", "Montag, 14. Dezember 2026", "***", "Kürbis-Lasagne", "dazu Salat 15,50",
             "Saisonales", "Blutwurst € 17,20"]
    cfg = {"name": "G", "mode": "daily", "drop_head": True, "stop": "^Saisonales"}
    r = menus.parse_weekly(lines, date(2026, 12, 14), cfg)
    assert r["status"] == "menu" and r["dishes"][0]["price"] == "15,50 €" and len(r["dishes"]) == 1
    assert menus.parse_weekly(lines, date(2026, 12, 15), cfg)["status"] is None


def test_pdf_link_ueber_beschriftung():
    page = ('<a href="/_files/ugd/abc.pdf" aria-label="SPEISEKARTE ÖFFNEN">x</a>'
            '<a data-testid="linkElement" href="https://x.at/_files/ugd/def.pdf"><span>AKTUELLES WOCHENMENÜ</span></a>')
    assert menus._find_link(page, "https://x.at/k", None, "WOCHENMEN", "PDF") == "https://x.at/_files/ugd/def.pdf"


def test_bilder_im_reiter_und_feiertag():
    page = ('<div data-tab-id="1"><img src="/a.jpg"></div>'
            '<div data-tab-id="2"><img src="/w1.jpg"><img src="https://x.at/w2.jpg"></div>')
    assert menus._images_in(page, "https://x.at/", '[data-tab-id="2"]') == ["https://x.at/w1.jpg", "https://x.at/w2.jpg"]
    lines = ["Mittagsmenü 07.12.2026-11.12.2026", "Dienstag", "Schönen Feiertag !", "Mittwoch", "Suppe"]
    assert menus.parse_weekly(lines, date(2026, 12, 8), {"name": "M"})["status"] == "ruhetag"


def test_kurze_tagesnamen_mehrere_kw_und_datumszeilen():
    assert menus._week_ok("A4_Plakat_Wochenplan_Mittagsmenue_KW_50_51_Intranet.pdf", date(2026, 12, 15)) is True
    assert menus._week_ok("Mittagsmenü KW 49", date(2026, 12, 15)) is False
    assert "14.12.2026 - 18.12.2026" in menus._ocr_fix("14.12.2026 – 18.12.2026")
    lines = ["Mo 14.12.", "Wienerschnitzel", "Di 15,12", "Zwiebelrahm-Geschnetzeltes", "Mi 16.12.", "Grillspieß"]
    r = menus.parse_weekly(lines, date(2026, 12, 15), {"name": "J", "short_days": True})
    assert r["status"] == "menu" and r["dishes"][0]["lines"] == ["Zwiebelrahm-Geschnetzeltes"]
    assert menus.parse_weekly(lines, date(2026, 12, 15), {"name": "J"})["status"] is None  # ohne Schalter nicht


def test_apotheken_bereitschaft():
    from sources import apotheke
    cal = apotheke.parse_calendar(fx("apotheke_kalender.html"))
    assert cal[date(2026, 12, 15)]["name"] == "Obere Apotheke"
    assert cal[date(2026, 12, 31)]["name"] == "Lind-Apotheke"
    assert cal[date(2026, 12, 15)]["url"] == "https://www.perauapotheke.at/events/obere-apotheke.345"  # relativ -> absolut
    det = apotheke.parse_detail(fx("apotheke_detail.html"))
    assert det == {"address": "10. Oktober-Straße 4, 9500 Villach", "phone": "+43 4242 241280"}


def test_story_auswahl_hauptgericht():
    import story
    r = {"name": "A", "status": "menu", "dishes": [
        {"lines": ["Frittatensuppe"], "label": None, "price": None},
        {"lines": ["Wiener Schnitzel"], "label": None, "price": "12,90 €"}]}
    assert story.main_dish(r)["lines"] == ["Wiener Schnitzel"]
    picks = story.pick([r, {**r, "name": "B"}, {"name": "C", "status": "ruhetag", "dishes": []}], date(2026, 12, 15))
    assert {p[0]["name"] for p in picks} == {"A", "B"}


def test_quellen_warnung_regeln():
    import check_sources as c
    from core import TZ
    from datetime import datetime
    st = {"menu:a": {"ok": True, "count": 0, "time": "2026-12-15T10:05+01:00", "first_seen": "2026-12-01",
                     "last_good": "2026-12-07"},
          "menu:b": {"ok": True, "count": 0, "time": "2026-12-15T10:05+01:00", "first_seen": "2026-12-15"},
          "news": {"ok": False, "time": "2026-12-15T10:05+01:00", "fail_since": "2026-12-14T09:00+01:00"},
          "kino": {"ok": False, "time": "2026-12-15T10:05+01:00", "fail_since": "2026-12-15T09:00+01:00"}}
    cfg = {"menus": [{"id": "a", "name": "Adlerwirt"}, {"id": "b", "name": "Baerenwirt"}]}
    got = {p["key"] for p in c.problems(st, cfg, date(2026, 12, 15), datetime(2026, 12, 15, 16, tzinfo=TZ))}
    assert got == {"menu:a", "news"}   # b ist neu, kino erst seit heute früh

    def keys(st, cfg, d):
        return {p["key"] for p in c.problems(st, cfg, d, datetime(d.year, d.month, d.day, 21, tzinfo=TZ))}
    # keine Wetterwarnung ist normal, eine gescheiterte Abfrage nicht
    w = {"ok": True, "count": 0, "time": "2026-12-22T20:59+01:00", "first_seen": "2026-12-15", "last_good": "2026-12-18"}
    assert keys({"warnungen": w}, {}, date(2026, 12, 22)) == set()
    assert keys({"warnungen": {**w, "ok": False, "fail_since": "2026-12-21T08:00+01:00"}}, {}, date(2026, 12, 22)) == {"warnungen"}
    # leer_ok: veraltete Karte ist kein Ausfall, Fehler schon
    ok = {"menus": [{"id": "a", "name": "Adlerwirt", "leer_ok": True}]}
    a = {**st["menu:a"], "time": "2026-12-22T19:27+01:00"}
    assert keys({"menu:a": a}, ok, date(2026, 12, 22)) == set()
    assert keys({"menu:a": {**a, "ok": False, "fail_since": "2026-12-21T08:00+01:00"}}, ok, date(2026, 12, 22)) == {"menu:a"}
    # Lokal gestern noch gelesen: kein Alarm, erst nach zwei Werktagen
    m = {"ok": False, "time": "2026-12-22T08:35+01:00", "fail_since": "2026-12-21T09:00+01:00", "last_good": "2026-12-21"}
    assert keys({"menu:b": m}, cfg, date(2026, 12, 22)) == set()
    assert keys({"menu:b": {**m, "last_good": "2026-12-18"}}, cfg, date(2026, 12, 22)) == {"menu:b"}


def test_quellen_warnung_benachrichtigung(monkeypatch):
    """Kommentar (= E-Mail) nur bei neu ausgefallenen Quellen und beim Schließen."""
    import check_sources as c
    import requests
    p = [{"key": k, "label": k.upper(), "what": "Fehler", "since": "2026-12-20", "detail": ""} for k in ("a", "b", "c")]
    log = []

    class R:
        def json(self):
            return [{"title": c.TITLE, "number": 2, "body": c.body(p[:2], "x")}]
    monkeypatch.setenv("GH_TOKEN", "x")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    monkeypatch.setattr(requests, "post", lambda url, json=None, **k: log.append(("post", json["body"])))
    monkeypatch.setattr(requests, "patch", lambda url, json=None, **k: log.append(("patch", json.get("state"))))
    c.sync_github(p[:2], "x"); c.sync_github(p[:1], "x")
    assert [e for e in log if e[0] == "post"] == []
    c.sync_github(p, "x")
    assert "ausgefallen (x): C." in log[-1][1]
    c.sync_github([], "x")
    assert log[-1] == ("patch", "closed")


def test_spritpreise():
    import json
    from sources import sprit
    items = json.loads(fx("sprit_villach.json"))
    st = sprit.parse_stations(items, "DIE")
    assert [s["id"] for s in st] == [7752, 1354685]          # BP ohne Preis fällt weg
    assert st[0]["price"] == 1.829 and st[0]["hours"]["SO"] == ["00:00", "00:00"]
    assert st[1]["name"] == "Jet Tankstelle" and st[1]["address"] == "Karawankenweg 18, 9500 Villach"
    assert sprit.parse_stations(items, "SUP") == []

    class F:
        calls = []
        def text(self, url):
            self.calls.append(url)
            return fx("sprit_villach.json")
    f = F()
    out = sprit.fetch_fuel(f, {"points": [[46.61, 13.84], [46.63, 13.88]], "fuels": ["DIE"], "top": 5}, date(2026, 12, 15))
    assert len(f.calls) == 2 and "fuelType=DIE" in f.calls[0]
    assert [s["price"] for s in out["DIE"]] == [1.829, 1.859]   # doppelte Tankstellen nur einmal


def test_augustin_tagesempfehlungen():
    from sources import menus
    html = fx("augustin_tagesempfehlungen.html")
    ex = menus.parse_menucard_extras(html, date(2026, 12, 15))
    assert len(ex) == 7
    assert ex[0] == {"label": "Aus dem Suppentopf", "lines": ["Pastinakencremesuppe"], "price": "7,20 €"}
    assert ex[1]["label"] == "Heute" and ex[1]["lines"][1].startswith("im Natursaft'l") and ex[1]["price"] == "16,90 €"
    assert [d["label"] for d in ex[2:4]] == ["Vegetarisch", "Vegetarisch"]
    assert ex[-1]["lines"][0] == "Hirschragout" and ex[-1]["price"] == "23,90 €"
    assert menus.parse_menucard_extras(html, date(2026, 12, 16)) is None     # alte Karte nicht zeigen
    assert menus.parse_menucard_extras("<html></html>", date(2026, 12, 15)) is None


def test_wetterwarnungen():
    """Aufbau wie warnungen.zamg.at/wsapp/api/getWarningsForCoords (Beispiel nachgebaut, Felder wie im Original)."""
    import json
    from datetime import datetime
    from core import TZ
    from sources import warnungen
    data = json.loads(fx("warnungen_villach.json"))
    out = warnungen.parse_warnings(data, datetime(2026, 12, 16, 9, 0, tzinfo=TZ))
    assert out["place"] == "Villach"
    ws = out["warnings"]
    assert [w["id"] for w in ws] == [4711, 4712]                 # abgelaufene Warnung fällt weg
    assert ws[0]["type"] == "Glatteis" and ws[0]["color"] == "gelb" and ws[0]["start"].startswith("2026-12-16T")
    assert ws[0]["advice"].startswith("Vorsichtig")
    assert ws[1]["type"] == "Schnee" and ws[1]["color"] == "orange"
    leer = warnungen.parse_warnings({"properties": {"location": {"properties": {"name": "Villach"}}, "warnings": []}})
    assert leer == {"place": "Villach", "warnings": []}


def test_aerztenotdienst():
    from sources import notdienst
    sued = notdienst.parse_roster(fx("aek_villach_sued.html"))
    nord = notdienst.parse_roster(fx("aek_villach_nord.html"))
    assert sued[date(2026, 12, 19)] == "Helga Truschner" and sued[date(2026, 12, 24)] is None
    assert nord[date(2026, 12, 20)] == "Violeta Lorenz"          # erste Spalte = Villach Nord / Wernberg
    assert nord[date(2026, 12, 13)] == "Martina Maria Putz"
    text = fx("aek_bereitschaftsdienst.txt")            # Text der PDF-Liste (pypdf), Stand 15.12.2026
    lst = notdienst.parse_list(text)
    assert lst["Villach Süd"][0] == {"date": "2026-12-12", "from": 8, "to": 18, "phone": "066488941600", "name": "Dr. Mörtl Toria"}
    assert lst["Bleiberg, Nötsch, Arnoldstein"][0]["name"] is None   # „nicht besetzt“
    days = notdienst.build({"Villach Süd": sued, "Villach Nord / Wernberg": nord}, lst, date(2026, 12, 12), 14)
    first = days[0]
    assert first["date"] == "2026-12-12"
    assert first["doctors"][0] == {"area": "Villach Süd", "name": "Toria Mörtl", "phone": "066488941600", "from": 8, "to": 18}
    assert first["doctors"][1]["phone"] == "06649264417"           # Gosch Grazyna, Name umgedreht
    assert [d["date"] for d in days][:5] == ["2026-12-12", "2026-12-13", "2026-12-19", "2026-12-20", "2026-12-24"]
    assert days[2]["doctors"][0]["phone"] is None                   # Telefonliste kennt nur das nächste Wochenende


def test_menu_fallback_last_good():
    import run
    prev = {"date": "2026-12-21", "updated": "2026-12-21T09:17+01:00",
            "restaurants": [{"name": "SEVEN FOUR EIGHT", "status": "menu", "dishes": [{"lines": ["Suppe"], "price": None, "label": None}]}],
            "next_days": [{"date": "2026-12-22", "restaurants": [{"name": "Hanschur Imbisse", "status": "menu", "dishes": []}]}]}
    assert run.last_good(prev, "Seven Four Eight", date(2026, 12, 21))["kept"] == "2026-12-21T09:17+01:00"
    assert run.last_good(prev, "Hanschur Imbisse", date(2026, 12, 22))["name"] == "Hanschur Imbisse"   # aus der Vorschau
    assert run.last_good(prev, "Hanschur Imbisse", date(2026, 12, 23)) is None
    assert run.last_good(None, "x", date(2026, 12, 21)) is None
    prev["restaurants"][0]["source"] = "mittag.at"                      # Altbestand der entfernten Quelle
    assert run.last_good(prev, "SEVEN FOUR EIGHT", date(2026, 12, 21)) is None


def test_run_menus_keeps_and_marks_unavailable(tmp_path, monkeypatch):
    import run
    monkeypatch.setattr(run, "DATA", tmp_path)
    monkeypatch.setattr(run, "CFG", {**run.CFG, "menu_preview_days": 0, "menus": [
        {"id": "a", "type": "weekly", "name": "Adlerwirt", "url": "https://a.example/menu", "links": [{"label": "WhatsApp", "url": "https://chat.whatsapp.com/x"}]},
        {"id": "b", "type": "weekly", "name": "Baerenwirt", "url": "https://b.example/karte", "website": "https://b.example"},
        {"id": "c", "type": "weekly", "name": "Cafe Central", "url": "https://c.example/"}]})
    (tmp_path / "menus.json").write_text(json.dumps({"date": "2026-12-21", "updated": "2026-12-21T09:17+01:00",
        "restaurants": [{"name": "Baerenwirt", "status": "menu", "dishes": [{"lines": ["Gulasch"], "price": "9,90 €", "label": None}]}]}))

    def fake(f, cfg, day):
        if cfg["id"] == "a":
            return [{"name": "Adlerwirt", "status": "menu", "dishes": [{"lines": ["Schnitzel"], "price": None, "label": None}]}]
        raise ValueError("offline")
    monkeypatch.setitem(menus.ADAPTERS, "weekly", fake)
    status = {}
    run.run_menus(None, date(2026, 12, 21), status)
    out = json.loads((tmp_path / "menus.json").read_text())
    by = {r["name"]: r for r in out["restaurants"]}
    assert by["Adlerwirt"]["links"][0]["label"] == "WhatsApp"
    assert by["Baerenwirt"]["kept"] == "2026-12-21T09:17+01:00" and by["Baerenwirt"]["dishes"][0]["lines"] == ["Gulasch"]
    assert by["Cafe Central"]["status"] == "kein" and by["Cafe Central"]["label"] == "Website gerade nicht erreichbar"
    assert status["menu:b"]["ok"] is False


def test_sport_news_tagging():
    import run
    data = {"items": [{"title": "Nach Sensationssieg! VSV-Trainer schützt Pechvogel", "url": "https://x/a"},
                      {"title": "Rot-weiß-rote Hoffnung - Rad-Talent am Weg zur Vuelta", "url": "https://x/b"},
                      {"title": "Neuer Radweg in Villach wurde fertiggestellt", "url": "https://x/c"},
                      {"title": "Bäckermeisterin eröffnet Filiale", "url": "https://x/d"},
                      {"title": "Ergebnis", "url": "https://www.kleinezeitung.at/sport/eishockey/123"}]}
    run.tag_sport_news(data)
    assert [bool(i.get("sport")) for i in data["items"]] == [True, True, False, False, True]
