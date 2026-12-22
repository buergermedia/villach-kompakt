"""Floorball (VSV Unihockey): Auszug aus den Seiten /spielplan und /tabellen vom 22.12.2026, Aufbau wie im Original."""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scraper"))
from core import TZ  # noqa: E402
from sources import floorball as fb  # noqa: E402
from sources import sport  # noqa: E402

# id|Team|Beginn|Status|Ende|Heim|Tore|Gast|Tore (V = VSV)
GAMES = """16476|kampfmannschaft|2026-11-08T13:00:00|Finished|OVERTIME|SU Wiener FV|4|V|3
16461|kampfmannschaft|2026-11-29T14:10:00|Finished|REGULAR|IBK Cartoon Heroes|2|V|8
16503|kampfmannschaft|2027-01-09T18:00:00|BeforeGame||V||SU Wiener FV|
16453|kampfmannschaft|2027-01-17T15:00:00|BeforeGame||FBC Borovnica||V|
16512|damen|2026-12-06T13:00:00|Finished|REGULAR|Wiener Floorball Vereien|14|V|0
16533|damen|2027-01-09T12:00:00|BeforeGame||V||ASKÖ UHC Linz|
16535|damen|2027-01-23T15:00:00|BeforeGame||V||Wiener Floorball Vereien|
16521|damen||BeforeGame||ASKÖ UHC Linz||V|
17364|u14w||Disciplinary||UHC Alligator Rum||V|"""


def side(name, goals):
    return {"name": "C.Hamp VSV Unihockey" if name == "V" else name, "goals": int(goals) if goals else None, "istVsv": name == "V"}


def page(url):
    if url.endswith("/spielplan"):
        rows = [g.split("|") for g in GAMES.split("\n")]
        props = {"saison": 2026, "spiele": [
            {"id": int(i), "teamSlug": t, "beginn": b or None, "state": s, "ende": e or None, "heim": side(h, hg), "gast": side(a, ag),
             "halle": {"name": "Sankt Martin", "ort": "Villach"}} for i, t, b, s, e, h, hg, a, ag in rows]}
    else:
        row = lambda r, n, sp, t, g, p, me=False: {"rank": r, "name": n, "spiele": sp, "tore": t, "gegentore": g, "punkte": p, "istVsv": me}  # noqa: E731
        me = "C.Hamp VSV Unihockey"
        props = {"eintraege": [
            {"slug": "kampfmannschaft", "bewerb": "3 Nations – IFL", "tabellen": [
                {"name": "Main Group IFL", "rows": [row(1, "FBK Loka", 12, 105, 51, 32), row(4, me, 9, 72, 41, 19, True), row(5, "SU Wiener FV", 10, 56, 49, 14)]},
                {"name": "Main Group Austria", "rows": [row(3, me, 3, 17, 11, 4, True)]}]},
            {"slug": "herren-2", "bewerb": "ÖFBV Bundesliga", "tabellen": []},
            {"slug": "damen", "bewerb": "3 Nations W-IFL", "tabellen": [{"name": "Main Group", "rows": [row(6, me, 3, 7, 31, 0, True)]}]}]}
    data = json.dumps({"props": {"pageProps": props}}, ensure_ascii=False)
    return f'<html><script id="__NEXT_DATA__" type="application/json">{data}</script></html>'


class Fetch:
    def __init__(self, fail=False):
        self.fail = fail

    def text(self, url):
        if self.fail or "vsv-unihockey" not in url:
            raise OSError("nicht erreichbar")
        return page(url)


NOW = datetime(2026, 12, 22, 22, 0, tzinfo=TZ)


def test_spiele_und_tabellen():
    d = fb.fetch_floorball(Fetch(), NOW)
    h, w = d["teams"]
    assert d["season"] == "2026/27" and [h["name"], w["name"]] == ["Herren", "Damen"]
    assert h["upcoming"][0] == {"id": 16503, "home": True, "opponent": "Wiener FV", "url": "https://www.vsv-unihockey.at/spiele/16503",
                                "start": "2027-01-09T18:00+01:00", "arena": "Sankt Martin, Villach"}
    assert h["last"]["score"] == "2:8" and h["last"]["won"] and h["last"]["extra"] is None
    assert [r["team"] for r in h["table"]["rows"]] == ["FBK Loka", "VSV Unihockey", "Wiener FV"]      # Liga, nicht „Austria“
    assert h["table"]["rows"][1] == {"pos": 4, "team": "VSV Unihockey", "gp": 9, "pts": 19, "diff": 31, "me": True}
    assert w["last"]["score"] == "14:0" and not w["last"]["won"] and len(w["upcoming"]) == 2           # ohne Termin bleibt weg


def test_laufendes_spiel_und_verlaengerung():
    g = fb.parse_games(fb.page_props(page("/spielplan")), datetime(2027, 1, 9, 19, 30, tzinfo=TZ))
    assert g["kampfmannschaft"]["upcoming"][0]["id"] == 16503 and g["damen"]["upcoming"][0]["id"] == 16535
    assert fb._game({"id": 1, "beginn": "2026-11-08T13:00:00", "state": "Finished", "ende": "OVERTIME", "heim": side("A", 4), "gast": side("V", 3)})["extra"] == "n.V."


def test_ausfall_behaelt_letzten_stand():
    cfg = {"floorball": True, "news_regex": "VSV"}
    out = sport.fetch_sport(Fetch(fail=True), cfg, NOW.date(), [], NOW, prev={"floorball": {"season": "alt"}})
    assert out["floorball"] == {"season": "alt"} and any(e.startswith("Floorball") for e in out["errors"])
    try:
        fb.page_props("<html></html>")
        raise AssertionError("Umbau der Seite muss auffallen")
    except ValueError:
        pass
