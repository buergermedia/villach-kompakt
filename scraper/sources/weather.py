"""Wetter für Villach: MET Norway Locationforecast 2.0 (frei, CC BY 4.0, auch kommerziell).

Nutzungsbedingungen: https://api.met.no/doc/TermsOfService – müssen vor dem Einsatz von einer
verantwortlichen Person gelesen und akzeptiert werden. Pflicht: eindeutiger User-Agent mit Kontakt
(config.json -> weather -> user_agent), höchstens ein Abruf pro Lauf, Quellenangabe auf der Seite.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from core import TZ

# Symbolcodes von MET -> (Emoji, deutscher Kurztext). Endungen _day/_night/_polartwilight werden ignoriert.
SYMBOLS = {
    "clearsky": ("☀️", "sonnig"), "fair": ("🌤️", "heiter"), "partlycloudy": ("⛅", "teils bewölkt"),
    "cloudy": ("☁️", "bewölkt"), "fog": ("🌫️", "Nebel"),
    "lightrainshowers": ("🌦️", "leichte Regenschauer"), "rainshowers": ("🌦️", "Regenschauer"),
    "heavyrainshowers": ("🌧️", "kräftige Regenschauer"),
    "lightrain": ("🌧️", "leichter Regen"), "rain": ("🌧️", "Regen"), "heavyrain": ("🌧️", "starker Regen"),
    "lightsleet": ("🌨️", "leichter Schneeregen"), "sleet": ("🌨️", "Schneeregen"), "heavysleet": ("🌨️", "starker Schneeregen"),
    "lightsleetshowers": ("🌨️", "Schneeregenschauer"), "sleetshowers": ("🌨️", "Schneeregenschauer"),
    "heavysleetshowers": ("🌨️", "Schneeregenschauer"),
    "lightsnow": ("🌨️", "leichter Schneefall"), "snow": ("❄️", "Schneefall"), "heavysnow": ("❄️", "starker Schneefall"),
    "lightsnowshowers": ("🌨️", "Schneeschauer"), "snowshowers": ("🌨️", "Schneeschauer"),
    "heavysnowshowers": ("❄️", "kräftige Schneeschauer"),
}


def describe(symbol: str | None) -> tuple[str, str]:
    if not symbol:
        return ("·", "")
    base = symbol.split("_")[0]
    if "thunder" in base:
        return ("⛈️", "Gewitter")
    return SYMBOLS.get(base, ("☁️", base))


def _local(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(TZ)


def parse_metno(data: dict, today: date, days: int = 4) -> dict:
    ts = data["properties"]["timeseries"]
    first = ts[0]
    cur_sym = ((first["data"].get("next_1_hours") or first["data"].get("next_6_hours") or {})
               .get("summary", {}).get("symbol_code"))
    out = {"updated": data["properties"]["meta"].get("updated_at"),
           "now": {"temp": round(first["data"]["instant"]["details"]["air_temperature"]),
                   "symbol": cur_sym, "icon": describe(cur_sym)[0], "text": describe(cur_sym)[1],
                   "wind_kmh": round(first["data"]["instant"]["details"].get("wind_speed", 0) * 3.6)},
           "days": []}
    for i in range(days):
        d = today + timedelta(days=i)
        entries = [(t, _local(t["time"])) for t in ts if _local(t["time"]).date() == d]
        if not entries:
            continue
        temps = [t["data"]["instant"]["details"]["air_temperature"] for t, _ in entries]
        # Symbol: um 12 Uhr Ortszeit (6-h-Zusammenfassung), sonst das erste verfügbare
        noon = min(entries, key=lambda e: abs(e[1].hour - 12))
        nd = noon[0]["data"]
        sym = ((nd.get("next_6_hours") or nd.get("next_1_hours") or nd.get("next_12_hours") or {})
               .get("summary", {}).get("symbol_code"))
        # Niederschlag: stündlich, solange vorhanden, danach 6-Stunden-Blöcke – ohne Überlappung
        rain, covered = 0.0, None
        for t, lt in entries:
            if covered and lt < covered:
                continue
            for key, hours in (("next_1_hours", 1), ("next_6_hours", 6)):
                block = t["data"].get(key)
                if block and "precipitation_amount" in block.get("details", {}):
                    rain += block["details"]["precipitation_amount"]
                    covered = lt + timedelta(hours=hours)
                    break
        icon, text = describe(sym)
        out["days"].append({"date": d.isoformat(), "min": round(min(temps)), "max": round(max(temps)),
                            "symbol": sym, "icon": icon, "text": text, "rain_mm": round(rain, 1)})
    return out


def fetch_weather(fetch, cfg: dict, today: date) -> dict:
    ua = cfg.get("user_agent") or ""
    if not ua or "BITTE" in ua:
        raise ValueError("weather.user_agent in config.json fehlt (MET verlangt Kontaktangabe)")
    url = f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={cfg['lat']}&lon={cfg['lon']}&altitude={cfg.get('altitude', 501)}"
    data = json.loads(fetch.text(url, headers={"User-Agent": ua}))
    res = parse_metno(data, today, cfg.get("days", 4))
    res["place"] = cfg.get("place", "Villach")
    res["credit"] = {"name": "MET Norway (yr.no)", "url": "https://www.yr.no/de", "license": "CC BY 4.0"}
    return res
