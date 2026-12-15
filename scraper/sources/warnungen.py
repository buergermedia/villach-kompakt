"""Amtliche Wetterwarnungen für Villach.

Quelle: GeoSphere Austria (früher ZAMG), Warnsystem warnungen.zamg.at, Lizenz CC BY 4.0.
Die Schnittstelle liefert die Warnungen der Gemeinde, in der der Punkt liegt.
Warnstufen: 1 gelb, 2 orange, 3 rot. Warntypen: 1 Sturm, 2 Regen, 3 Schnee, 4 Glatteis, 5 Gewitter, 6 Hitze, 7 Kälte.
"""
from __future__ import annotations

import json
from datetime import date, datetime

from core import TZ

API = "https://warnungen.zamg.at/wsapp/api/getWarningsForCoords?lon={lon}&lat={lat}&lang=de"
TYPES = {1: ("💨", "Sturm"), 2: ("🌧️", "Regen"), 3: ("❄️", "Schnee"), 4: ("🧊", "Glatteis"),
         5: ("⛈️", "Gewitter"), 6: ("🌡️", "Hitze"), 7: ("🥶", "Kälte")}
LEVELS = {1: "gelb", 2: "orange", 3: "rot"}


def _int(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _time(v) -> str | None:
    """Unix-Sekunden (als Text) -> ISO-Zeit in Wiener Zeit."""
    t = _int(v)
    return datetime.fromtimestamp(t, TZ).isoformat(timespec="minutes") if t else None


def parse_warnings(data: dict, now: datetime | None = None) -> dict:
    props = data.get("properties") or {}
    out = []
    for w in props.get("warnings") or []:
        p = w.get("properties") or {}
        raw = p.get("rawinfo") or {}
        typ = _int(raw.get("wtype")) or _int(p.get("warntypid"))
        lvl = _int(raw.get("wlevel")) or _int(p.get("warnstufeid"))
        start, end = _time(raw.get("start") or p.get("begin")), _time(raw.get("end") or p.get("end"))
        if now and end and datetime.fromisoformat(end) < now:
            continue  # schon abgelaufen
        icon, name = TYPES.get(typ, ("⚠️", "Wetter"))
        out.append({
            "id": p.get("warnid"), "type": name, "icon": icon, "level": lvl, "color": LEVELS.get(lvl, "gelb"),
            "start": start, "end": end,
            "text": (p.get("text") or "").strip(),
            "impacts": (p.get("auswirkungen") or "").strip(),
            "advice": (p.get("empfehlungen") or "").strip(),
        })
    # gleiche Warnung kann mehrfach (je Zeitabschnitt) kommen – nach Beginn sortieren, höchste Stufe zuerst je Zeit
    out.sort(key=lambda w: (w["start"] or "", -(w["level"] or 0)))
    place = ((props.get("location") or {}).get("properties") or {}).get("name")
    return {"place": place, "warnings": out}


def fetch_warnings(fetch, cfg: dict, today: date) -> dict:
    lat, lon = cfg.get("point", [46.6143, 13.8463])
    data = json.loads(fetch.text(cfg.get("url", API).format(lat=lat, lon=lon)))
    if "properties" not in data:
        raise ValueError("unerwartete Antwort der Warn-Schnittstelle")
    return parse_warnings(data, datetime.now(TZ))
