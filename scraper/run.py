"""Holt alle Daten und schreibt sie als JSON nach site/data/.

Aufruf:
    python scraper/run.py            # alles
    python scraper/run.py menus      # nur Mittagsmenüs
    python scraper/run.py events kino news sport traffic youtube apotheke
    python scraper/run.py sprit warnungen notdienst gastro

Fällt eine Quelle aus, bleiben ihre letzten guten Daten erhalten; der Fehler steht in status.json.
"""
from __future__ import annotations

import re
import sys
import traceback
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from feiertage import check_menus  # noqa: E402
from formatierung import formatiere  # noqa: E402
from uebersicht import complete, known_places  # noqa: E402
from core import Fetcher, now, norm_name, read_json, write_json  # noqa: E402
from sources import apotheke, gastro, info, kino, menus, notdienst, sport, sprit, warnungen, weather  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
CFG = read_json(Path(__file__).parent / "config.json")


def _fill(dst: dict, src: dict) -> None:
    """Fehlende Angaben (Koordinaten, Adresse, Menüpreis) aus der zweiten Quelle ergänzen."""
    for f in ("lat", "lon", "address", "menu_price", "website", "extras", "links"):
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


_STOP = {"restaurant", "gasthof", "gasthaus", "wirtshaus", "imbiss", "imbisse", "cafe", "caffe", "bistro", "konditorei",
         "pizzeria", "zum", "zur", "der", "die", "das", "villach", "fruehstueck", "and", "und", "the"}


def _tokens(name: str) -> set[str]:
    s = name.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("é", "e")):
        s = s.replace(a, b)
    return {t for t in re.split(r"[^a-z0-9]+", s) if len(t) >= 3 and t not in _STOP}


def _addr_key(addr: str | None) -> str:
    """'Hauptplatz 31, 9500 Villach' -> 'hauptplatz31' (Straße + Hausnummer, ohne PLZ/Ort)."""
    if not addr:
        return ""
    a = addr.lower()
    for x, y in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("strasse", "str"), ("straße", "str")):
        a = a.replace(x, y)
    a = re.sub(r"\b\d{4}\b.*$", "", a)                         # ab der Postleitzahl abschneiden
    m = re.search(r"([a-z][a-z.\- ]*?)\s*(\d+\s*[a-z]?)\b", a)
    return (re.sub(r"[^a-z]", "", m.group(1)) + re.sub(r"\s", "", m.group(2))) if m else ""


def _same_place(a: dict, b: dict) -> bool:
    """Gleiche Adresse UND ähnlicher Name (z. B. 'Gasthof Bacher' / 'Bacherwirt').
    Nur die Adresse reicht nicht: im ATRIO teilen sich mehrere Lokale eine Anschrift."""
    ka, kb = _addr_key(a.get("address")), _addr_key(b.get("address"))
    if not ka or ka != kb:
        return False
    # Namensteile, die auch in der Adresse stehen (z. B. „Atrio“), zählen nicht als Ähnlichkeit
    place = _tokens(a.get("address") or "") | _tokens(b.get("address") or "")
    ta, tb = _tokens(a["name"]) - place, _tokens(b["name"]) - place
    return any(x.startswith(y) or y.startswith(x) for x in ta for y in tb if min(len(x), len(y)) >= 4)


def _better(a: dict, b: dict) -> bool:
    """Ist b der bessere Eintrag als a? Menü schlägt keins, sonst mehr Gerichte."""
    if (a["status"] == "menu") != (b["status"] == "menu"):
        return b["status"] == "menu"
    return len(b.get("dishes") or []) > len(a.get("dishes") or [])


def merge_restaurants(lists: list[list[dict]]) -> list[dict]:
    """Gleiche Lokale aus mehreren Quellen zusammenführen – erst nach Namen, dann nach Adresse
    (gleiche Anschrift + ähnlicher Name). Der Eintrag mit Menü bzw. mehr Gerichten gewinnt,
    fehlende Angaben werden aus dem anderen ergänzt; alle Namen landen in 'aliases'."""
    by_key: dict[str, dict] = {}
    for lst in lists:
        for r in lst:
            k = "".join(sorted(_tokens(r["name"]))) or norm_name(r["name"])
            old = by_key.get(k)
            if old is None or (old["status"] != "menu" and r["status"] == "menu"):
                if old:
                    _fill(r, old)
                    r["aliases"] = sorted(set(old.get("aliases", [])) | {old["name"]})
                by_key[k] = r
            else:
                _fill(old, r)
                old["aliases"] = sorted(set(old.get("aliases", [])) | {r["name"]})
    merged: list[dict] = []
    for r in by_key.values():
        twin = next((m for m in merged if _same_place(m, r)), None)
        if twin is None:
            merged.append(r)
            continue
        win, lose = (r, twin) if _better(twin, r) else (twin, r)
        _fill(win, lose)
        win["aliases"] = sorted((set(win.get("aliases", [])) | set(lose.get("aliases", [])) | {lose["name"]}) - {win["name"]})
        if len(lose["name"]) < len(win["name"]) and not _tokens(lose["name"]) >= {"fruehstueck"}:
            win["aliases"] = sorted(set(win["aliases"]) | {win["name"]} - {lose["name"]})
            win["name"] = lose["name"]                       # kürzeren, schlichteren Namen zeigen
        merged[merged.index(twin)] = win
    for r in merged:
        al = sorted(set(r.get("aliases", [])) - {r["name"]})
        if al:
            r["aliases"] = al
        else:
            r.pop("aliases", None)
    return sorted((dedupe_dishes(r) for r in merged), key=lambda r: (r["status"] != "menu", r["name"].lower()))


def apply_overrides(restaurants: list[dict], overrides: dict) -> list[dict]:
    """Handeingaben aus lokale.json anwenden (Name, Adresse, Koordinaten, ausblenden)."""
    ov = {norm_name(k): v for k, v in (overrides or {}).items() if not k.startswith("_")}
    out = []
    for r in restaurants:
        o = next((ov[k] for k in [norm_name(n) for n in [r["name"], *r.get("aliases", [])]] if k in ov), None)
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


def preview_days(today, n: int = 4) -> list:
    """Alle Tage nach heute bis einschließlich des n-ten Werktags (Mo–Fr), also mit Samstag und Sonntag dazwischen."""
    out, d, work = [], today, 0
    while work < n:
        d += timedelta(days=1)
        out.append(d)
        work += d.weekday() < 5
    return out


def with_overrides(rests: list[dict]) -> list[dict]:
    return apply_overrides(rests, read_json(Path(__file__).parent / "lokale.json", {}))


def menus_for_day(f, day, today, prev: dict | None = None) -> tuple[list[dict], set[str]]:
    """Vorschau für einen künftigen Tag: nur Wochenkarten (das Stadtmarketing kennt nur „heute“).
    Fällt eine Website aus, bleibt das zuletzt gelesene Menü dieses Tages. Rückgabe: Lokale, ids der ausgefallenen Quellen."""
    lists, failed = [], set()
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
            kept = last_good(prev, src["name"], day)
            if kept:
                lists.append([kept])
            else:
                failed.add(src["id"])
    return with_overrides(check_menus(merge_restaurants(lists), day, CFG.get("holiday_closed", []))), failed


def last_good(prev: dict | None, name: str, day_) -> dict | None:
    """Menü eines Lokals für einen Tag aus dem letzten Stand (früherer Lauf oder Vorschau)."""
    if not prev:
        return None
    day = day_.isoformat()
    pools = []
    if prev.get("date") == day:
        pools.append((prev.get("restaurants") or [], prev.get("updated")))
    for d in prev.get("next_days") or []:
        if d.get("date") == day:
            pools.append((d.get("restaurants") or [], prev.get("updated")))
    key = norm_name(name)
    for rs, upd in pools:
        for r in rs:
            if r.get("source", "").startswith("mittag"):      # Altbestand der entfernten Quelle nie weiterverwenden
                continue
            if r.get("status") in ("menu", "ruhetag") and key in [norm_name(n) for n in [r["name"], *r.get("aliases", [])]]:
                return {**r, "kept": r.get("kept") or upd}
    return None


def run_menus(f: Fetcher, today, status: dict):
    f = CachingFetcher(f)
    prev = read_json(DATA / "menus.json")
    lists, failed = [], set()
    for src in CFG["menus"]:
        try:
            res = menus.ADAPTERS[src["type"]](f, src, today)
            if src.get("links"):                       # Zusatzlinks (z. B. WhatsApp-Kanal des Lokals)
                res = [{**r, "links": src["links"]} for r in res]
            lists.append(res)
            status[f"menu:{src['id']}"] = {"ok": True, "count": len(res)}
        except Exception as e:
            traceback.print_exc()
            status[f"menu:{src['id']}"] = {"ok": False, "error": str(e)[:300]}
            if src["type"] != "weekly":
                continue
            # Abruf fehlgeschlagen: gültiges Menü vom letzten Stand behalten, sonst als „nicht abrufbar“ zeigen
            kept = last_good(prev, src["name"], today)
            if kept:
                print(f"  {src['name']}: letzter Stand behalten ({kept['kept']})")
                lists.append([kept])
            else:
                failed.add(src["id"])
    if not any(lists):
        if prev and prev.get("date") == today.isoformat():
            return  # heute schon gute Daten – nicht mit leerer Liste überschreiben
    rests = with_overrides(check_menus(merge_restaurants(lists), today, CFG.get("holiday_closed", [])))
    known = known_places(CFG, prev, rests, today)
    full = lambda r, bad, d: [formatiere(x) for x in complete(r, CFG, known, bad, d, today, _same_place, with_overrides, now().hour < 11)]  # noqa: E731
    next_days = []
    for d in preview_days(today, CFG.get("menu_preview_days", 4)):
        r, bad = menus_for_day(f, d, today, prev)
        if d.weekday() >= 5 and not any(x["status"] == "menu" for x in r):
            continue          # Samstag/Sonntag nur zeigen, wenn es dafür schon ein Menü gibt
        next_days.append({"date": d.isoformat(), "restaurants": full(r, bad, d)})
    write_json(DATA / "menus.json", {
        "date": today.isoformat(),
        "updated": now().isoformat(timespec="minutes"),
        "restaurants": full(rests, failed, today),
        "next_days": next_days,
        "known": known,
    })


def tag_sport_news(data):
    """Sportmeldungen markieren ("sport": true): sie erscheinen nur im Reiter Sport, nicht bei den Nachrichten."""
    cfg = CFG.get("sport", {})
    rx = re.compile(cfg.get("news_regex", r"$^"), re.I)
    url_rx = re.compile(cfg.get("news_url_regex", r"$^"), re.I)
    items = data.get("items", []) if isinstance(data, dict) else data
    for it in items:
        if sport.is_sport(it, rx, url_rx, cfg):
            it["sport"] = True
        else:
            it.pop("sport", None)
    return data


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


def run_gastro(f, today, status: dict) -> None:
    """Alle Lokale mit Öffnungszeiten; OpenStreetMap wird nur einmal pro Woche abgefragt."""
    try:
        raw = gastro.load_osm(f, read_json(DATA / "gastro_osm.json"), today)
        write_json(DATA / "gastro_osm.json", raw, kompakt=True)
        m = read_json(DATA / "menus.json", {}) or {}
        seen = {r["name"]: r for d in [m, *(m.get("next_days") or [])] for r in d.get("restaurants") or []}
        rows = gastro.build(raw["lokale"], read_json(Path(__file__).parent / "gastro.json")["lokale"], list(seen.values()), today)
        write_json(DATA / "gastro.json", {
            "lizenz": "Daten: © OpenStreetMap-Mitwirkende, Open Database License (ODbL) 1.0 – https://www.openstreetmap.org/copyright",
            "updated": now().isoformat(timespec="minutes"), "osm_stand": raw.get("stand"),
            "ab": (today - timedelta(days=1)).isoformat(), "lokale": rows}, kompakt=True)
        status["gastro"] = {"ok": True, "count": len(rows)}
    except Exception as e:
        traceback.print_exc()
        status["gastro"] = {"ok": False, "error": str(e)[:300]}


def main(argv: list[str]) -> int:
    parts = set(argv) or {"menus", "events", "kino", "traffic", "news", "sport", "weather", "youtube", "apotheke", "sprit", "warnungen", "notdienst", "gastro"}
    today = now().date()
    f = Fetcher()
    status_all = read_json(DATA / "status.json", {}) or {}
    status: dict = {}
    if "menus" in parts:
        run_menus(f, today, status)
        try:  # Story-Bild „Mittag in Villach“ für Instagram (nur mit Menüs von heute)
            import story
            if story.make_story(DATA, today):
                print("Story-Bild erstellt")
        except Exception:
            traceback.print_exc()
    if "gastro" in parts:                      # nach den Menüs: verknüpft Lokale mit ihrem Mittagsmenü
        run_gastro(f, today, status)
    if "apotheke" in parts:
        run_simple("apotheke", apotheke.fetch_pharmacy, CFG.get("apotheke", {}), f, today, status, "apotheke.json")
    if "sprit" in parts:
        run_simple("sprit", sprit.fetch_fuel, CFG.get("sprit", {}), f, today, status, "sprit.json")
    if "warnungen" in parts:
        run_simple("warnungen", warnungen.fetch_warnings, CFG.get("warnungen", {}), f, today, status, "warnungen.json")
    if "notdienst" in parts:
        run_simple("notdienst", notdienst.fetch_doctors, CFG.get("notdienst", {}), f, today, status, "notdienst.json")
    if "events" in parts:
        run_simple("events", info.fetch_events, CFG["events"], f, today, status, "events.json")
    if "kino" in parts:
        run_simple("kino", kino.fetch_kino, CFG["kino"], f, today, status, "kino.json")
    if "traffic" in parts:
        run_simple("traffic", info.fetch_traffic, CFG["traffic"], f, today, status, "traffic.json")
    if "news" in parts:
        run_simple("news", lambda fe, c, t: tag_sport_news(info.fetch_news(fe, c, t)), CFG["news"], f, today, status, "news.json")
    if "weather" in parts:
        run_simple("weather", weather.fetch_weather, CFG["weather"], f, today, status, "weather.json")
    if "sport" in parts:
        # nutzt die eben geholten (oder zuletzt gespeicherten) Villach-News für die Sportmeldungen
        news = (read_json(DATA / "news.json", {}) or {}).get("data") or {}
        items = news.get("items", []) if isinstance(news, dict) else news
        prev_sport = (read_json(DATA / "sport.json", {}) or {}).get("data")
        run_simple("sport", lambda fe, c, t: sport.fetch_sport(fe, c, t, items, prev=prev_sport), CFG["sport"], f, today, status, "sport.json")
    if "youtube" in parts and CFG.get("youtube", {}).get("channel_id"):
        run_simple("youtube", info.fetch_youtube, CFG["youtube"], f, today, status, "youtube.json")
    stamp = now().isoformat(timespec="minutes")
    for k, v in status.items():
        prev = status_all.get(k) or {}
        v["time"] = stamp
        # Verlauf für die Ausfall-Warnung (check_sources.py): seit wann Fehler, wann zuletzt Daten
        v["first_seen"] = prev.get("first_seen") or today.isoformat()
        v["last_good"] = today.isoformat() if v["ok"] and v.get("count", 0) > 0 else prev.get("last_good")
        v["fail_since"] = None if v["ok"] else (prev.get("fail_since") or stamp)
        status_all[k] = {x: y for x, y in v.items() if y is not None}
    # Erledigtes austragen: Teil-Ausfälle, die beim letzten Lauf nicht mehr auftraten, und entfernte Lokale
    ids = {f"menu:{m['id']}" for m in CFG["menus"]}
    for k in list(status_all):
        base = k.removesuffix(":teilweise")
        if (k != base and k not in status and status.get(base, {}).get("ok")) or (k.startswith("menu:") and k not in ids):
            del status_all[k]
    write_json(DATA / "status.json", status_all)
    for k, v in status.items():
        print(f"{'OK ' if v['ok'] else 'FEHLER'} {k}: {v.get('count', v.get('error'))}")
    # Exit-Code 0, damit ein einzelner Quellen-Ausfall die Seite nicht blockiert
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
