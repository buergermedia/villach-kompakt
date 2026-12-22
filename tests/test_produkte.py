"""Produkte von hier (site/data/orte.json → produkte): vollständige, plausible Einträge."""
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_produkte():
    items = json.loads((ROOT / "site" / "data" / "orte.json").read_text(encoding="utf-8"))["produkte"]
    app = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    kats = set(re.findall(r"(\w+): \[", re.search(r"const PKAT = \{(.*?)\};", app).group(1)))
    assert len({x["name"] for x in items}) == len(items) >= 10
    for x in items:
        assert x["kat"] in kats and x["info"] and re.search(r"\b9\d{3} ", x["address"]), x["name"]
        assert 46.5 < x["lat"] < 46.75 and 13.65 < x["lon"] < 14.1, x["name"]
        assert x["url"].startswith("http") and re.fullmatch(r"\+43 [\d ]+", x.get("phone", "+43 1")), x["name"]
        date.fromisoformat(x["geprueft"])
