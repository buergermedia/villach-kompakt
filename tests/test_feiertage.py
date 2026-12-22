"""Feiertage, Feiertags-Prüfung der Menüs und Abgrenzung der Sportmeldungen."""
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))

import run  # noqa: E402
from check_sources import workdays_between  # noqa: E402
from feiertage import check_menus, easter, holiday, special_day  # noqa: E402
from sources.sport import is_sport  # noqa: E402


def r(name, *dishes):
    return {"name": name, "status": "menu", "menu_price": "12,90 €", "dishes": [{"lines": list(d), "price": None, "label": None} for d in dishes]}


def test_holidays():
    assert [easter(y) for y in (2026, 2027, 2028)] == [date(2026, 4, 5), date(2027, 3, 28), date(2028, 4, 16)]
    assert holiday(date(2027, 3, 29)) == "Ostermontag" and holiday(date(2027, 5, 27)) == "Fronleichnam"
    assert holiday(date(2026, 12, 25)) == "Christtag" and holiday(date(2026, 12, 24)) is None
    assert special_day(date(2026, 12, 24)) == "Heiligabend" and special_day(date(2026, 12, 23)) is None
    assert workdays_between(date(2026, 12, 23), date(2026, 12, 28)) == 1       # nur der 28.12. zählt


def test_greetings_are_not_dishes():
    day = date(2026, 12, 24)
    for lines in (["Frohe Weihnachten !", "Heute haben wir geschlossen!"], ["Fröhliche Weihnachten!"], ["Christtag"], ["geöffnet"],
                  ["Geöffnet bis 13 Uhr", "Wir wünschen Frohe Weihnachten!"], ["(25.12.-26.12.) GESCHLOSSEN"],
                  ["Schöne Weihnachtsfeiertage !", "Wir kochen a la carte für Euch!"], ["geöffnet ab 17 Uhr mit Abendküche ab 17 Uhr"],
                  ["Heiliger Abend Unsere À-la-carte-Karte gilt den ganzen Tag!"], ["Wir wünschen Ihnen einen schönen Feiertag!"],
                  ["Heiliger Abend(Tag)verbringen wir mit unseren Stammgästen"]):
        x = check_menus([r("A", lines)], day)[0]
        assert x["status"] == "ruhetag" and x["dishes"][0]["lines"][0].startswith(lines[0]), lines
    x = check_menus([r("Josef", ["Wir wünschen Euch", "FROHE WEIHNACHTEN"], ["Reserviere jetzt", "deinen FEIERTAGSTISCH im", "JOSEF"])], day)[0]
    assert x["status"] == "ruhetag"


def test_real_dishes_stay():
    for l in ("Weihnachtsselcher mit Sauerkraut", "Weihnachtsbrunch ab 9 Uhr", "Feiertagsbraten vom Schwein", "Silvesterkarpfen gebacken",
              "Schönbrunner Schnitzel", "Offene Lasagne", "Suppe oder Salat"):
        x = check_menus([r("A", [l])], date(2026, 12, 23))[0]
        assert x["status"] == "menu" and "holiday" not in x, l


def test_menu_on_holiday_is_marked():
    rests = [r("BILLA PLUS Marktküche", ["Kasnudeln"]), r("INTERSPAR-Restaurant Villach", ["Huhn"]), r("Wirt", ["Gans"])]
    by = {x["name"]: x for x in check_menus(rests, date(2026, 12, 25), run.CFG["holiday_closed"])}
    assert by["BILLA PLUS Marktküche"]["status"] == by["INTERSPAR-Restaurant Villach"]["status"] == "ruhetag"
    assert by["Wirt"]["status"] == "menu" and by["Wirt"]["holiday"] == "Christtag"
    assert all(x["status"] == "menu" for x in check_menus(rests, date(2026, 12, 8), run.CFG["holiday_closed"]))


def test_sport_vs_news():
    cfg = run.CFG["sport"]
    rx, ux = re.compile(cfg["news_regex"], re.I), re.compile(cfg["news_url_regex"], re.I)
    s = lambda title, teaser="", url="https://x/a": is_sport({"title": title, "teaser": teaser, "url": url}, rx, ux, cfg)  # noqa: E731
    assert not s("Drei Medaillen für Veldener Tourismuslehrlinge", "", "https://www.meinbezirk.at/villach-land/c-wirtschaft/drei-medaillen_a1")
    assert not s("Drei Medaillen für Veldener Tourismuslehrlinge")
    assert not s("Spendenaktion brachte fast 77.000 Euro", "Auf den VSV wartet das letzte Heimspiel. Doch es geht um seine Existenz.")
    assert not s("VSV: Gemeinderat berät über Finanzspritze")
    assert s("Existenzkampf im Derby: VSV siegt 4:2") and s("Medaille für Villacher Judo-Talent")
    assert s("KAC und die Baustellen - VSV: So steht‘s um Teilnahme am Mountain Classic")
