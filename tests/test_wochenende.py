"""Mittagsmenüs am Wochenende und an Feiertagen."""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))
import run  # noqa: E402
from feiertage import check_menus, is_hours, is_note  # noqa: E402
from sources import menus  # noqa: E402
from uebersicht import complete  # noqa: E402

SAT, SUN = date(2027, 1, 9), date(2027, 1, 10)


def test_vorschau_enthaelt_wochenende():
    days = run.preview_days(date(2027, 1, 7), 4)                                       # Donnerstag
    assert [d.day for d in days] == [8, 9, 10, 11, 12, 13]


def test_oeffnungszeiten_sind_kein_gericht():
    for t in ["KONDITOREI 10.00 - 20.00 GEÖFFNET RESTAURANT 10.00 - 16.00 GEÖFFNET", "11:30 bis 14 Uhr", "Sonn- und Feiertag 9 - 15 Uhr"]:
        assert is_hours(t), t
    assert is_note({"lines": ["Happy New Year!"]})
    for t in ["Wiener Schnitzel", "Brunch 10 - 14 Uhr mit Buffet", "2 Spiegeleier mit Speck", "Schweinsbraten 9,90"]:
        assert not is_hours(t), t


def test_samstag_aus_wochenkarte():
    lines = ["Wochenkarte 04.01.2027 bis 10.01.2027", "Freitag", "Forelle", "Samstag", "Backhendl mit Salat", "Sonntag", "10.00 - 16.00 geöffnet"]
    assert menus.parse_weekly(lines, SAT, {})["dishes"][0]["lines"] == ["Backhendl mit Salat"]
    r = {"name": "X", **menus.parse_weekly(lines, SUN, {})}
    assert check_menus([r], SUN)[0]["status"] == "ruhetag"


def test_nur_geoeffnet_ist_kein_menue():
    lines = ["Freitag", "Penne mit Räucherlachs", "Samstag, Sonntag", "geöffnet", "Aufpreis Suppe oder Salat zum Angebot", "€ 2,10"]      # Cafe Bistro Bellini
    for d in (SAT, SUN):
        assert check_menus([{"name": "Bellini", **menus.parse_weekly(lines, d, {})}], d)[0]["status"] != "menu"
    assert not is_note({"lines": ["Samstag", "Backhendl mit Salat"]})


def test_jahr_in_ueberschrift():
    res = menus.parse_weekly(["Dienstag, 22. Dezember 2026", "Rindsbouillon", "mit Nudel"], date(2026, 12, 22), {})
    assert "2026" not in " ".join(l for d in res["dishes"] for l in d["lines"])


def test_geschaefte_am_sonntag_zu_und_liste_vollstaendig():
    cfg = {"holiday_closed": ["BILLA"], "menus": [{"id": i, "type": "weekly", "name": n, "url": "x"} for i, n in (("b", "BILLA Marktküche"), ("s", "Stern"))]}
    out = {r["name"]: r["label"] for r in complete([], cfg, [], set(), SUN, SUN, lambda a, b: False, lambda x: x)}
    assert out == {"BILLA Marktküche": "Geschlossen (Sonntag)", "Stern": "Am Wochenende meist kein Mittagsmenü"}
    m = {"name": "BILLA Marktküche", "status": "menu", "dishes": [{"lines": ["Knödel"]}]}
    assert check_menus([m], SUN, ["BILLA"])[0]["status"] == "ruhetag"
    assert check_menus([dict(m)], SAT, ["BILLA"])[0]["status"] == "menu"
