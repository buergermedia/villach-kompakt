"""Alle Lokale mit Öffnungszeiten (OpenStreetMap + Handeinträge)."""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))
from sources import gastro  # noqa: E402

SAT = date(2027, 1, 2)
MANUAL = json.loads((ROOT / "scraper" / "gastro.json").read_text(encoding="utf-8"))["lokale"]


def osm(i, name, hours=None, amenity="restaurant", lat=46.61, lon=13.84, **tags):
    return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": {"name": name, "amenity": amenity, **({"opening_hours": hours} if hours else {}), **tags}}


def one(row, manual=(), today=SAT, menus=()):
    return gastro.build(gastro.parse_osm({"elements": [row]}), list(manual), list(menus), today)[0]


def test_zeiten():
    t = lambda h, d=SAT, n=1: gastro.times(h, d, n)  # noqa: E731
    assert t("Mo-Sa 11:00-23:00") == [[[660, 1380]]]
    assert t("Mo-Su 11:30 - 14:30, 17:30 - 22:00") == [[[690, 870], [1050, 1320]]]
    assert t("Mo-Sa 18:00-02:00", n=2) == [[[1080, 1560]], []]                       # Samstag bis 2 Uhr früh, Sonntag zu
    assert t("24/7", n=2) == [[[0, 1440]], [[0, 1440]]]
    assert t("Mo-Fr 08:00-18:00") == [[]]
    assert t("Sa 10:10+")[0][0][0] == 610
    assert t('Sa 18:30-21:30 "auf Anfrage"') == [[]]
    assert t("Mo-Sa 10:00-12:00; PH off", date(2027, 1, 6)) == [[]]                 # Heilige Drei Könige
    assert t("kaputt (") is None and t(None) is None


def test_osm_felder():
    r = gastro.parse_osm({"elements": [osm(1, " Zum  Test ", "Mo 10:00-12:00", "pub", website="www.test.at", phone="+43 1; +43 2", **{"addr:street": "Weg", "addr:housenumber": "3", "check_date": "2026-09-18"}),
                                       osm(2, "Bank", amenity="bank"), {"type": "way", "id": 3, "center": {"lat": 1, "lon": 2}, "tags": {"name": "W", "amenity": "cafe", "contact:facebook": "share/1"}}]})
    assert [(x["id"], x["name"], x["art"]) for x in r] == [("n1", "Zum Test", "bar"), ("w3", "W", "cafe")]
    assert r[0]["website"] == "https://www.test.at" and r[0]["phone"] == "+43 1" and r[0]["address"] == "Weg 3" and r[0]["geprueft"] == "2026-09-18"
    assert r[1]["website"] is None


def test_handeintrag_und_neuere_osm_pruefung():
    m = [{"id": "n1", "hours": "Sa 08:00-09:00", "geprueft": "2027-01-02"}]
    assert one(osm(1, "A", "Sa 10:00-11:00"), m)["zeiten"][1] == [[480, 540]]
    assert one(osm(1, "A", "Sa 10:00-11:00", check_date="2027-03-01"), m)["zeiten"][1] == [[600, 660]]       # OSM später geprüft
    assert gastro.build(gastro.parse_osm({"elements": [osm(1, "A")]}), [{"id": "n1", "hide": True}, {"name": "Neu", "art": "bar"}], [], SAT)[0]["name"] == "Neu"


def test_urlaub_saison_eissalon():
    r = one(osm(1, "A", "Mo-Su 10:00-20:00"), [{"id": "n1", "urlaub": ["2027-01-01", "2027-01-03"]}])
    assert r["zeiten"][:4] == [[], [], [], [[600, 1200]]] and r["hinweis"] == "Betriebsurlaub bis 3.1."
    r = one(osm(1, "Strandbar", "Mo-Su 10:00-20:00"), [{"id": "n1", "saison": [5, 9]}])
    assert not any(r["zeiten"]) and "Saison" in r["hinweis"]
    r = one(osm(1, "Eis", "Mo-Su 10:00-20:00", "ice_cream", check_date="2026-09-18"))
    assert "zeiten" not in r and "Winter" in r["hinweis"]
    assert one(osm(1, "Eis", "Mo-Su 10:00-20:00", "ice_cream", check_date="2026-12-18"))["zeiten"][1]
    assert one(osm(1, "Eis", "Mo-Su 10:00-20:00", "ice_cream"), today=date(2027, 7, 1))["zeiten"][1]


def test_menue_verknuepft():
    m = [{"name": "Stadtschenke", "lat": 46.61496, "lon": 13.85145}]
    assert one(osm(1, "Stauber's Stadtschenke", lat=46.6150, lon=13.8514), menus=m)["menu"] == "Stadtschenke"
    assert one(osm(1, "Cafe-Restaurant M & W", lat=46.615, lon=13.8514), menus=[{**m[0], "name": "Cafe-Restaurant M&W"}])["menu"] == "Cafe-Restaurant M&W"
    assert "menu" not in one(osm(1, "Running Sushi ATRIO", lat=46.615, lon=13.8514), menus=[{**m[0], "name": "Augustin Atrio"}])      # gleicher Ort reicht nicht
    assert "menu" not in one(osm(1, "Zum Franze", lat=46.6150, lon=13.8514), menus=m)
    assert "menu" not in one(osm(1, "Stadtschenke", lat=46.63, lon=13.85), menus=m)


def test_feiertag_unsicher():
    assert one(osm(1, "A", "Mo-Su 10:00-20:00"))["feiertag_offen"] and "feiertag_offen" not in one(osm(1, "A", "Mo-Su,PH 10:00-20:00"))


def test_handliste_ist_lesbar():
    for m in MANUAL:
        assert "id" in m or {"name", "art", "address"} <= set(m), m
        assert m.get("art", "bar") in gastro.ARTEN.values()
        if m.get("hours"):
            assert gastro.times(m["hours"], SAT, 7) is not None and any(gastro.times(m["hours"], SAT, 7)), m
            assert m.get("quelle") and date.fromisoformat(m["geprueft"]), m
    ids = [m["id"] for m in MANUAL if "id" in m]
    assert len(ids) == len(set(ids))


def test_osm_nur_woechentlich():
    class F:
        n = 0

        def request(self, *a, **k):
            F.n += 1
            raise OSError("weg")
    old = {"abgerufen": "2026-12-30", "lokale": [{"id": "n1"}]}
    assert gastro.load_osm(F(), old, SAT) is old and F.n == 0
    assert gastro.load_osm(F(), old, date(2027, 1, 9)) is old and F.n == 1         # Ausfall: letzter Stand bleibt
