"""Spritpreise in Villach.

Quelle: Spritpreisrechner der E-Control (offene Schnittstelle, gleiche Daten wie ÖAMTC/ARBÖ).
Pro Abfragepunkt liefert die Schnittstelle die 10 nächsten Tankstellen, Preise aber nur für
die 5 günstigsten (gesetzliche Vorgabe). Darum fragen wir mehrere Punkte im Stadtgebiet ab
und behalten die insgesamt günstigsten Tankstellen.
"""
from __future__ import annotations

import json
import math
from datetime import date

API = "https://api.e-control.at/sprit/1.0/search/gas-stations/by-address"
FUELS = {"DIE": "Diesel", "SUP": "Super 95"}
DAYS = ["MO", "DI", "MI", "DO", "FR", "SA", "SO", "FE"]
CENTER = (46.6143, 13.8463)


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    r = math.pi / 180
    dla, dlo = (b[0] - a[0]) * r, (b[1] - a[1]) * r
    h = math.sin(dla / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin(dlo / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _nice(s: str) -> str:
    """„KARAWANKENWEG 18“ -> „Karawankenweg 18“; normale Schreibweise bleibt."""
    s = " ".join((s or "").split())
    return s.title() if s.isupper() else s


def parse_stations(items: list[dict], fuel: str) -> list[dict]:
    """Nur Tankstellen mit Preis für diese Sorte, in einem einheitlichen, kleinen Format."""
    out = []
    for it in items or []:
        price = next((p.get("amount") for p in it.get("prices") or [] if p.get("fuelType") == fuel), None)
        loc = it.get("location") or {}
        if price is None or loc.get("latitude") is None:
            continue
        hours = {h["day"]: [h.get("from"), h.get("to")] for h in it.get("openingHours") or [] if h.get("day") in DAYS}
        city = _nice(loc.get("city", ""))
        out.append({
            "id": it.get("id"),
            "name": _nice(it.get("name", "")).strip(),
            "address": f"{_nice(loc.get('address', ''))}, {loc.get('postalCode', '')} {city}".strip(" ,"),
            "lat": round(float(loc["latitude"]), 6),
            "lon": round(float(loc["longitude"]), 6),
            "price": round(float(price), 3),
            "hours": hours,
        })
    return out


def fetch_fuel(fetch, cfg: dict, today: date) -> dict:
    """{"DIE": [...], "SUP": [...]} – je Sorte die günstigsten Tankstellen im Raum Villach."""
    points = cfg.get("points") or [list(CENTER)]
    top = cfg.get("top", 5)
    radius = cfg.get("radius_km", 8)
    url = cfg.get("url", API)
    out: dict = {}
    for fuel in cfg.get("fuels", list(FUELS)):
        seen: dict = {}
        for lat, lon in points:
            raw = fetch.text(f"{url}?latitude={lat}&longitude={lon}&fuelType={fuel}&includeClosed=true")
            for s in parse_stations(json.loads(raw), fuel):
                if km(CENTER, (s["lat"], s["lon"])) <= radius:
                    seen[s["id"]] = s
        out[fuel] = sorted(seen.values(), key=lambda s: (s["price"], km(CENTER, (s["lat"], s["lon"]))))[:top]
    if not any(out.values()):
        raise ValueError("keine Spritpreise erhalten – Schnittstelle geändert?")
    return out
