"""Quellen-Verzeichnis (site/data/quellen.json): jede abgerufene Quelle braucht einen Eintrag."""
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
Q = json.loads((ROOT / "site" / "data" / "quellen.json").read_text(encoding="utf-8"))
FIELDS = ["id", "anbieter", "datenquelle", "status", "lizenz", "erlaubte_nutzung", "quellenangabe",
          "intervall_erlaubt", "intervall_genutzt", "geprueft", "pruefung_faellig", "kontakt"]
STATUS = {"lizenz", "ungeregelt", "konflikt", "link", "eigen", "dienst", "entfernt"}
# Adressen im Code, die keine Datenquellen sind (XML-Namensräume, Beispiele, Quellen-Links)
IGNORE = {"w3.org", "purl.org", "search.yahoo.com", "beispiel.at", "lokal.at", "yr.no", "youtube.com/xml"}


def _hosts(text):
    out = set()
    for u in re.findall(r"https?://[A-Za-z0-9.-]+(?:/xml)?", text):
        h = urlparse(u).netloc.replace("www.", "") + ("/xml" if u.endswith("/xml") else "")
        if h and h not in IGNORE and not h.endswith("example.com"):
            out.add(h.removesuffix("/xml"))
    return out


def covered():
    return {h for q in Q["quellen"] for h in q["hosts"]}


def test_fields_and_status():
    ids = [q["id"] for q in Q["quellen"]]
    assert len(ids) == len(set(ids)), "doppelte id"
    for q in Q["quellen"]:
        assert all(f in q for f in FIELDS), q["id"]
        assert q["status"] in STATUS, q["id"]
        for f in ("geprueft", "pruefung_faellig"):
            if q[f]:
                date.fromisoformat(q[f])


def test_every_scraper_source_is_listed():
    used = _hosts((ROOT / "scraper" / "config.json").read_text(encoding="utf-8"))
    for py in (ROOT / "scraper").rglob("*.py"):
        used |= _hosts(py.read_text(encoding="utf-8"))
    used -= {"github.com"} - covered()
    missing = sorted(h for h in used if h not in covered())
    assert not missing, f"Quelle ohne Eintrag in quellen.json: {missing}"


def test_frontend_fetches_are_listed():
    app = (ROOT / "site" / "app.js").read_text(encoding="utf-8") + (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    for h in ("tile.openstreetmap.org", "mapsneu.wien.gv.at"):
        assert h in app and h in covered()


def test_review_reminder():
    import sys
    sys.path.insert(0, str(ROOT / "scraper"))
    import check_sources
    q = {"quellen": [{"id": "a", "anbieter": "A", "status": "lizenz", "pruefung_faellig": "2027-06-21"},
                     {"id": "b", "anbieter": "B", "status": "konflikt", "geprueft": "2026-12-21", "hinweis": "x"}]}
    assert [p["key"] for p in check_sources.review_due(q, date(2026, 12, 21))] == ["quelle:b"]
    assert [p["key"] for p in check_sources.review_due(q, date(2027, 6, 21))] == ["quelle:a", "quelle:b"]


def test_removed_sources_are_not_used():
    used = _hosts((ROOT / "scraper" / "config.json").read_text(encoding="utf-8"))
    for py in (ROOT / "scraper").rglob("*.py"):
        used |= _hosts(py.read_text(encoding="utf-8"))
    used |= _hosts((ROOT / "site" / "index.html").read_text(encoding="utf-8"))
    assert "mittag.at" not in used, "mittag.at wurde entfernt und darf nicht mehr vorkommen"


def test_manual_files_stay_in_main():
    """Von Hand gepflegte Dateien müssen in .gitignore UND im Workflow stehen, sonst räumt der Bot sie aus main weg."""
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    flow = (ROOT / ".github" / "workflows" / "update.yml").read_text(encoding="utf-8")
    manual = re.search(r'MANUELL="([^"]*)"', flow).group(1).split()
    for name in ("orte.json", "geschichten.json", "quellen.json"):
        assert f"!site/data/{name}" in ignore and name in manual, name
