"""Vollständige Lokal-Übersicht, Apotheken-Reihenfolge und Nachrichtenquellen."""
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))

import run  # noqa: E402
from sources import apotheke  # noqa: E402
from uebersicht import complete, known_places, label_for  # noqa: E402

CFG = {"menus": [{"id": "a", "type": "weekly", "name": "Adlerwirt", "url": "https://a.example/"},
                 {"id": "b", "type": "weekly", "name": "Baerenwirt", "url": "https://b.example/"},
                 {"id": "s", "type": "stadtmarketing", "name": "Stadt", "url": "https://villach.at/"}]}
TUE, FRI = date(2026, 12, 22), date(2026, 12, 25)


def closed(text):
    return {"name": "X", "status": "ruhetag", "dishes": [{"lines": [text]}]}


def test_labels():
    lab = lambda t, d=TUE: (lambda r: (r["label"], r["info"]))(label_for(closed(t), d))  # noqa: E731
    assert lab("Geschlossen") == ("Geschlossen", "")
    assert lab("FEIERTAG - Geschlossen -", FRI) == ("Geschlossen (Christtag)", "")
    assert lab("Montag Ruhetag")[0] == "Ruhetag" and lab("Betriebsurlaub bis 4.1.")[0] == "Betriebsurlaub"
    assert lab("geöffnet") == ("Kein Mittagsmenü", "Lokal hat geöffnet")
    assert lab("kein Menü") == ("Kein Mittagsmenü", "")
    assert lab("Christtag", FRI) == ("Kein Mittagsmenü", "")
    assert lab("geöffnet ab 17 Uhr mit Abendküche") == ("Kein Mittagsmenü", "geöffnet ab 17 Uhr mit Abendküche")


def test_every_place_is_listed():
    rests = [{"name": "Adlerwirt", "status": "menu", "dishes": [{"lines": ["Schnitzel"]}]}]
    known = [{"name": "Stadtcafe", "source": "villach.at", "seen": "2026-12-21"}]
    f = lambda bad, d, today=TUE: {r["name"]: r for r in complete(rests, CFG, known, bad, d, today, run._same_place, lambda x: x)}  # noqa: E731
    now = f(set(), TUE)
    assert set(now) == {"Adlerwirt", "Baerenwirt", "Stadtcafe"} and sum(r["status"] == "menu" for r in now.values()) == 1
    assert now["Baerenwirt"]["label"] == "Kein Mittagsmenü" and f({"b"}, TUE)["Baerenwirt"]["label"] == "Website gerade nicht erreichbar"
    nxt = f(set(), TUE + timedelta(days=1))
    assert nxt["Baerenwirt"]["label"] == "Noch kein Menü veröffentlicht" and nxt["Stadtcafe"]["label"] == "Menü erscheint erst am selben Tag"
    assert f(set(), date(2026, 12, 26))["Stadtcafe"]["label"] == "Am Wochenende meist kein Mittagsmenü"      # Samstag: ebenfalls vollständig


def test_known_places_expire():
    prev = {"known": [{"name": "Alt", "seen": "2026-10-01"}, {"name": "Neu", "seen": "2026-12-20"}]}
    today = [{"name": "Frisch", "source": "villach.at", "status": "menu"}, {"name": "Adlerwirt", "source": "villach.at", "status": "menu"}]
    assert [k["name"] for k in known_places(CFG, prev, today, TUE)] == ["Frisch", "Neu"]


def test_preview_keeps_last_menu(monkeypatch):
    prev = {"date": "2026-12-22", "updated": "x", "next_days": [{"date": "2026-12-23", "restaurants": [
        {"name": "Adlerwirt", "status": "menu", "dishes": [{"lines": ["Gulasch"], "price": None, "label": None}]}]}]}

    def fail(*a):
        raise ValueError("offline")
    monkeypatch.setattr(run, "CFG", {**run.CFG, "menus": CFG["menus"][:2]})
    monkeypatch.setitem(run.menus.ADAPTERS, "weekly", fail)
    r, bad = run.menus_for_day(None, date(2026, 12, 23), TUE, prev)
    assert [x["name"] for x in r] == ["Adlerwirt"] and r[0]["kept"] == "x" and bad == {"b"}


# Gedruckter Nachtdienstkalender Villach 2026 (Nummern 1–14 = Reihenfolge in apotheke.ORDER)
PRINTED = {(2026, 11): [10, 11, 12, 13, 14, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
           (2026, 12): [14, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 1, 2, 3, 4]}


def test_pharmacy_rotation_matches_printed_calendar():
    for (y, m), nums in PRINTED.items():
        assert [apotheke.planned(date(y, m, i + 1)) for i in range(len(nums))] == [apotheke.ORDER[n - 1][0] for n in nums]
    assert apotheke.planned(date(2026, 1, 1)) == "Völkendorf-Apotheke" and apotheke.planned(date(2027, 2, 28)) == "Kreis-Apotheke"


def test_pharmacy_fallback_and_cross_check():
    class Off:
        def text(self, url):
            raise OSError("timeout")
    d = apotheke.fetch_pharmacy(Off(), {}, date(2026, 12, 22))
    assert d["duties"][1]["name"] == "St. Martin Apotheke" and d["duties"][1]["source"] == "reihenfolge" and d["errors"]
    assert d["duties"][2]["also"]["name"] == "Gerlitzen Apotheke"

    class On:
        def text(self, url):
            return (ROOT / "tests" / "fixtures" / "apotheke_kalender.html").read_text(encoding="utf-8")
    d = apotheke.fetch_pharmacy(On(), {}, date(2026, 12, 22))
    assert not d["errors"] and len(d["duties"]) == 8 and all(x["source"] == "kalender" for x in d["duties"])


def test_news_sources():
    feeds = {f["name"]: f for f in run.CFG["news"]["feeds"]}
    assert "5 Minuten" not in feeds and all(f["teaser"] is False for n, f in feeds.items() if n.startswith("MeinBezirk"))
