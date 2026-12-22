"""Sport: ICE-Tabelle, nächstes VSV-Heimspiel, Floorball (VSV Unihockey), Sportnachrichten mit Villach-Bezug.

Datenquelle Liga: die offenen JSON-Dateien, aus denen www.ice.hockey selbst Tabelle und Spielplan lädt
(S3-Bucket „icehl.hokejovyzapis.cz“). Keine Anmeldung nötig.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

from core import TZ
from sources.floorball import fetch_floorball
from sources.info import ICEHL, parse_rss

BASE = "https://s3.eu-west-1.amazonaws.com/icehl.hokejovyzapis.cz"

# Kurznamen für die Tabelle (Liga-Namen sind lang und enthalten Sponsoren)
SHORT = {**ICEHL, "VSV": "VSV", "KAC": "KAC", "HCB": "Bozen", "HCI": "Innsbruck", "HCP": "Pustertal",
         "MHC": "Milano", "AVS": "Fehérvár", "OLL": "Ljubljana", "BWL": "Linz", "RBS": "Salzburg",
         "G99": "Graz99ers", "VIC": "Vienna Capitals", "PIV": "Vorarlberg", "FTC": "FTC Budapest"}


def season_start(today: date) -> int:
    """ICE-Saison 2026/27 heißt in den Daten „2026“ und beginnt im September."""
    return today.year if today.month >= 7 else today.year - 1


def _name(short: str, long: str | None = None) -> str:
    return SHORT.get(short) or long or short


def parse_table(data) -> list[dict]:
    groups = data if isinstance(data, list) else [data]
    clubs = [c for g in groups for c in (g.get("clubs") or [])]
    rows = []
    for c in sorted(clubs, key=lambda c: c.get("position") or 99):
        w, wot, lot, l = (c.get(k) or 0 for k in ("wins", "winsOt", "lostsOt", "losts"))
        gf, ga = c.get("score1") or 0, c.get("score2") or 0
        rows.append({"pos": c.get("position"), "id": c.get("id"), "short": c.get("shortcut"),
                     "team": _name(c.get("shortcut"), c.get("name")), "full": c.get("name"),
                     "gp": c.get("games") or 0, "w": w, "wot": wot, "lot": lot, "l": l,
                     "gf": gf, "ga": ga, "diff": gf - ga, "pts": c.get("points") or 0,
                     "live": bool(c.get("live"))})
    return rows


def _match(m: dict, team_id: int) -> dict:
    start = datetime.strptime(m["start_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ)
    home = m["home"]["id"] == team_id
    opp = m["guest"] if home else m["home"]
    fin = ((m.get("results") or {}).get("score") or {}).get("final") or {}
    res = m.get("results") or {}
    out = {"id": m["id"], "start": start.isoformat(timespec="minutes"), "home": home,
           "opponent": _name(opp["shortcut"], opp["name"]), "opponent_short": opp["shortcut"],
           "arena": (m.get("arena") or "").strip() or None, "tickets": m.get("tickets_url") or None,
           "tv": ((m.get("television") or {}).get("name")) or None, "status": m.get("status"),
           "url": "https://www.ecvsv.at/spielplan/"}
    if m.get("status") == "AFTER_MATCH":
        us, them = (fin.get("score_home"), fin.get("score_guest")) if home else (fin.get("score_guest"), fin.get("score_home"))
        out.update({"score": f"{fin.get('score_home')}:{fin.get('score_guest')}",
                    "won": us is not None and them is not None and us > them,
                    "extra": "n.P." if res.get("shooting") else ("n.V." if res.get("extra_time") else None)})
    return out


def parse_matches(data, team_id: int, now: datetime) -> dict:
    ms = [m for m in (data.get("matches") if isinstance(data, dict) else data) or []
          if team_id in (m["home"]["id"], m["guest"]["id"])]
    ms.sort(key=lambda m: m["start_date"])
    now_s = now.strftime("%Y-%m-%d %H:%M:%S")
    # Ein Spiel gilt bis ca. 3 h nach Beginn als „aktuell“, danach als vorbei (falls Status hinterherhinkt)
    upcoming = [m for m in ms if m.get("status") != "AFTER_MATCH"
                and m["start_date"] >= (now.replace(tzinfo=None) - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S")]
    played = [m for m in ms if m.get("status") == "AFTER_MATCH"]
    nh = next((m for m in upcoming if m["home"]["id"] == team_id), None)
    ng = upcoming[0] if upcoming else None
    out = {"next_home": _match(nh, team_id) if nh else None,
           "next_game": _match(ng, team_id) if ng and ng is not nh else None,
           "last_game": _match(played[-1], team_id) if played else None,
           "upcoming": [_match(m, team_id) for m in upcoming[:5]]}
    out["live"] = bool(ng and ng.get("status") not in ("BEFORE_MATCH", "AFTER_MATCH") and ng["start_date"] <= now_s)
    return out




def is_sport(item: dict, rx: re.Pattern, url_rx: re.Pattern, cfg: dict | None = None) -> bool:
    """Sportmeldung? Nicht dazu zählen Berufswettbewerbe („Medaillen für Lehrlinge“), Meldungen aus dem Wirtschafts-
    oder Politikteil und Vereinsthemen ohne Spielbezug (Finanzen, Spenden, Politik) – die bleiben bei den Nachrichten."""
    cfg = cfg or {}
    text = f"{item.get('title', '')} {item.get('teaser') or ''}"
    if cfg.get("not_url_regex") and re.search(cfg["not_url_regex"], item.get("url") or "", re.I):
        return False
    if cfg.get("not_regex") and re.search(cfg["not_regex"], text, re.I):
        return False
    if url_rx.search(item.get("url") or ""):
        return True
    return bool(rx.search(text))


def fetch_sport(fetch, cfg: dict, today: date, news_items: list[dict] | None = None, now: datetime | None = None,
                prev: dict | None = None) -> dict:
    now = now or datetime.now(TZ)
    season, league, team = season_start(today), cfg.get("league_id", 1), cfg.get("team_id", 1)
    errors, out = [], {"season": f"{season}/{str(season + 1)[2:]}", "team": cfg.get("team", "VSV"),
                       "table": [], "vsv": None, "news": []}
    try:
        out["table"] = parse_table(json.loads(fetch.text(f"{BASE}/tables/{season}/{league}.json")))
    except Exception as e:
        errors.append(f"Tabelle: {e}")
    try:
        out["vsv"] = parse_matches(json.loads(fetch.text(f"{BASE}/league-matches/{season}/{league}.json")), team, now)
    except Exception as e:
        errors.append(f"Spielplan: {e}")
    if cfg.get("floorball"):
        try:
            out["floorball"] = fetch_floorball(fetch, now)
        except Exception as e:      # Website nicht erreichbar: letzter Stand bleibt
            errors.append(f"Floorball: {e}")
            out["floorball"] = (prev or {}).get("floorball")

    # Sportnachrichten: eigener Feed des Vereins + Sportmeldungen aus den bereits gefilterten Villach-News
    news, seen = [], set()
    for f in cfg.get("feeds", []):
        try:
            for it in parse_rss(fetch.text(f["url"]), f["name"], publisher=f.get("publisher", False))[: f.get("max", 6)]:
                news.append(it)
        except Exception as e:
            errors.append(f"{f['name']}: {e}")
    rx = re.compile(cfg["news_regex"], re.I)
    url_rx = re.compile(cfg.get("news_url_regex", r"$^"), re.I)
    news += [i for i in (news_items or []) if is_sport(i, rx, url_rx, cfg)]
    cutoff = (now - timedelta(days=cfg.get("max_age_days", 10))).isoformat()
    final = []
    for i in sorted(news, key=lambda x: x.get("date") or "", reverse=True):
        key = re.sub(r"[^a-z0-9äöüß]+", "", i["title"].lower())[:60]
        if key in seen or (i.get("date") and i["date"] < cutoff):
            continue
        seen.add(key)
        final.append(i)
    out["news"] = final[: cfg.get("news_limit", 20)]
    out["errors"] = errors
    return out
