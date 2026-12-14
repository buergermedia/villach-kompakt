"""Holt alle Daten und schreibt sie als JSON nach site/data/.

Aufruf:
    python scraper/run.py            # alles
    python scraper/run.py menus      # nur Mittagsmenüs
    python scraper/run.py events kino news sport traffic youtube

Fällt eine Quelle aus, bleiben ihre letzten guten Daten erhalten; der Fehler steht in status.json.
"""
from __future__ import annotations

import re
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core import Fetcher, now, norm_name, read_json, write_json  # noqa: E402
from sources import info, kino, menus, sport, weather  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
CFG = read_json(Path(__file__).parent / "config.json")


def _fill(dst: dict, src: dict) -> None:
    """Fehlende Angaben (Koordinaten, Adresse, Menüpreis) aus der zweiten Quelle ergänzen."""
    for f in ("lat", "lon", "address", "menu_price", "website"):
        if not dst.get(f) and src.get(f):
            dst[f] = src[f]


def _dish_key(d: dict) -> str:
    t = " ".join(d.get("lines") or []).lower()
    t = re.sub(r"€?\s*\d+[,.]\d{2}\s*€?", " ", t)              # Preise ignorieren
    t = re.sub(r"\(\s*[a-z](\s*,\s*[a-z])*\s*\)", " ", t)         # Allergen-Kürzel "(A, C, G)"
    return re.sub(r"[^a-zäöüß0-9]+", " ", t).strip()


def dedupe_dishes(r: dict) -> dict:
    """Gleiche Gerichte eines Lokals nur einmal zeigen (z. B. doppelt in Wochen- und Tageskarte).
    Bei Dubletten bleibt der Eintrag mit Preis bzw. der ausführlichere."""
    out: list[dict] = []
    pos: dict[str, int] = {}
    for d in r.get("dishes") or []:
        k = _dish_key(d)
        if not k:
            out.append(d)
            continue
        if k in pos:
            old = out[pos[k]]
            if (not old.get("price") and d.get("price")) or (
                    bool(old.get("price")) == bool(d.get("price")) and len(" ".join(d["lines"])) > len(" ".join(old["lines"]))):
                out[pos[k]] = {**d, "label": d.get("label") or old.get("label")}
            continue
        pos[k] = len(out)
        out.append(d)
    r["dishes"] = out
    return r


def merge_restaurants(lists: list[list[dict]]) -> list[dict]:
    """Gleiche Lokale aus mehreren Quellen zusammenführen (erste Quelle mit Menü gewinnt)."""
    by_key: dict[str, dict] = {}
    for lst in lists:
        for r in lst:
            k = norm_name(r["name"])
            old = by_key.get(k)
            if old is None or (old["status"] != "menu" and r["status"] == "menu"):
                if old:
                    _fill(r, old)
                by_key[k] = r
            else:
                _fill(old, r)
    return sorted((dedupe_dishes(r) for r in by_key.values()), key=lambda r: (r["status"] != "menu", r["name"].lower()))


def apply_overrides(restaurants: list[dict], overrides: dict) -> list[dict]:
    """Handeingaben aus lokale.json anwenden (Name, Adresse, Koordinaten, ausblenden)."""
    ov = {norm_name(k): v for k, v in (overrides or {}).items() if not k.startswith("_")}
    out = []
    for r in restaurants:
        o = ov.get(norm_name(r["name"]))
        if o:
            if o.get("hide"):
                continue
            for f in ("name", "address", "lat", "lon", "website"):
                if o.get(f) is not None:
                    r[f] = o[f]
        out.append(r)
    return out


class CachingFetcher:
    """Lädt jede Adresse pro Lauf nur einmal (Wochenkarten werden für mehrere Tage gelesen)."""

    def __init__(self, inner):
        self.inner, self._cache = inner, {}

    def _get(self, kind, url):
        key = (kind, url)
        if key not in self._cache:
            try:
                self._cache[key] = ("ok", getattr(self.inner, kind)(url))
            except Exception as e:  # Fehler auch merken, damit eine tote Seite nicht 5× versucht wird
                self._cache[key] = ("err", e)
        st, val = self._cache[key]
        if st == "err":
            raise val
        return val

    def text(self, url):
        return self._get("text", url)

    def bytes(self, url):
        return self._get("bytes", url)

    def __getattr__(self, name):
        return getattr(self.inner, name)


def next_workdays(today, n: int = 4) -> list:
    """Die nächsten n Werktage (Mo–Fr) nach heute."""
    from datetime import timedelta
    out, d = [], today
    while len(out) < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            out.append(d)
    return out


def menus_for_day(f, day, today) -> list[dict]:
    """Vorschau für einen künftigen Tag: nur Wochenkarten (mittag.at & Stadtmarketing kennen nur „heute“)."""
    lists = []
    other_week = day.isocalendar()[:2] != today.isocalendar()[:2]
    for src in CFG["menus"]:
        if src["type"] != "weekly" or src.get("mode") == "daily":
            continue
        # Karte ohne Datum/KW nur für die laufende Woche glauben – sonst käme die alte Woche als „nächste“
        cfg = {**src, "trust_weekday": False} if other_week else src
        try:
            lists.append(menus.ADAPTERS[src["type"]](f, cfg, day))
        except Exception as e:
            print(f"  Vorschau {day} {src['id']}: {e}")
    return apply_overrides(merge_restaurants(lists), read_json(Path(__file__).parent / "lokale.json", {}))


def run_menus(f: Fetcher, today, status: dict):
    f = CachingFetcher(f)
    lists = []
    for src in CFG["menus"]:
        try:
            res = menus.ADAPTERS[src["type"]](f, src, today)
            lists.append(res)
            status[f"menu:{src['id']}"] = {"ok": True, "count": len(res)}
        except Exception as e:
            traceback.print_exc()
            status[f"menu:{src['id']}"] = {"ok": False, "error": str(e)[:300]}
    if not any(lists) and not today.weekday() >= 5:
        prev = read_json(DATA / "menus.json")
        if prev and prev.get("date") == today.isoformat():
            return  # heute schon gute Daten – nicht mit leerer Liste überschreiben
    next_days = [{"date": d.isoformat(), "restaurants": menus_for_day(f, d, today)}
                 for d in next_workdays(today, CFG.get("menu_preview_days", 4))]
    write_json(DATA / "menus.json", {
        "date": today.isoformat(),
        "updated": now().isoformat(timespec="minutes"),
        "restaurants": apply_overrides(merge_restaurants(lists),
                                       read_json(Path(__file__).parent / "lokale.json", {})),
        "next_days": next_days,
    })


def run_simple(name: str, fn, cfg, f, today, status, filename: str):
    try:
        data = fn(f, cfg, today)
        write_json(DATA / filename, {"updated": now().isoformat(timespec="minutes"), "data": data})
        n = len(data) if isinstance(data, list) else sum(len(v) for k, v in data.items() if isinstance(v, list) and k not in ("errors", "sources"))
        if isinstance(data, dict) and data.get("errors"):
            status[name + ":teilweise"] = {"ok": False, "error": "; ".join(data["errors"])[:300]}
        status[name] = {"ok": True, "count": n}
    except Exception as e:
        traceback.print_exc()
        status[name] = {"ok": False, "error": str(e)[:300]}


def main(argv: list[str]) -> int:
    parts = set(argv) or {"menus", "events", "kino", "traffic", "news", "sport", "weather", "youtube"}
    today = now().date()
    f = Fetcher()
    status_all = read_json(DATA / "status.json", {}) or {}
    status: dict = {}
    if "menus" in parts:
        run_menus(f, today, status)
    if "events" in parts:
        run_simple("events", info.fetch_events, CFG["events"], f, today, status, "events.json")
    if "kino" in parts:
        run_simple("kino", kino.fetch_kino, CFG["kino"], f, today, status, "kino.json")
    if "traffic" in parts:
        run_simple("traffic", info.fetch_traffic, CFG["traffic"], f, today, status, "traffic.json")
    if "news" in parts:
        run_simple("news", info.fetch_news, CFG["news"], f, today, status, "news.json")
    if "weather" in parts:
        run_simple("weather", weather.fetch_weather, CFG["weather"], f, today, status, "weather.json")
    if "sport" in parts:
        # nutzt die eben geholten (oder zuletzt gespeicherten) Villach-News für die Sportmeldungen
        news = (read_json(DATA / "news.json", {}) or {}).get("data") or {}
        items = news.get("items", []) if isinstance(news, dict) else news
        run_simple("sport", lambda fe, c, t: sport.fetch_sport(fe, c, t, items), CFG["sport"], f, today, status, "sport.json")
    if "youtube" in parts and CFG.get("youtube", {}).get("channel_id"):
        run_simple("youtube", info.fetch_youtube, CFG["youtube"], f, today, status, "youtube.json")
    stamp = now().isoformat(timespec="minutes")
    for k, v in status.items():
        v["time"] = stamp
        status_all[k] = v
    write_json(DATA / "status.json", status_all)
    for k, v in status.items():
        print(f"{'OK ' if v['ok'] else 'FEHLER'} {k}: {v.get('count', v.get('error'))}")
    # Exit-Code 0, damit ein einzelner Quellen-Ausfall die Seite nicht blockiert
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
