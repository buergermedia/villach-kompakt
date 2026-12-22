"""Floorball: Spiele und Tabellen von VSV Unihockey (Herren und Damen) von der Vereinsseite.

Die Seiten /spielplan und /tabellen enthalten ihre Daten als JSON im Quelltext (__NEXT_DATA__); die Spieldaten kommen
dort vom Verbandsportal floorballflash.at. Übernommen werden nur Fakten (Datum, Gegner, Ort, Ergebnis, Tabelle) –
keine Wappen, Fotos, Texte oder Spielernamen, und nichts zu den Nachwuchsteams.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from core import TZ

SITE = "https://www.vsv-unihockey.at"
TEAMS = {"kampfmannschaft": "Herren", "damen": "Damen"}
SHORT = {"SU Wiener FV": "Wiener FV", "Wiener Floorball Vereien": "Wiener FV", "Wiener Floorball Verein": "Wiener FV"}


def _name(side: dict) -> str:
    return "VSV Unihockey" if side.get("istVsv") else SHORT.get(side.get("name"), side.get("name"))


def page_props(html: str) -> dict:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("Aufbau der Vereinsseite geändert (keine Daten im Quelltext)")
    return json.loads(m.group(1))["props"]["pageProps"]


def _game(g: dict) -> dict:
    home = bool(g["heim"].get("istVsv"))
    us, opp = (g["heim"], g["gast"]) if home else (g["gast"], g["heim"])
    hall = g.get("halle") or {}
    out = {"id": g["id"], "home": home, "opponent": _name(opp), "url": f"{SITE}/spiele/{g['id']}",
           "start": datetime.fromisoformat(g["beginn"]).replace(tzinfo=TZ).isoformat(timespec="minutes"),
           "arena": ", ".join(x for x in (hall.get("name"), hall.get("ort")) if x) or None}
    if g.get("state") == "Finished" and us.get("goals") is not None and opp.get("goals") is not None:
        out.update({"score": f"{g['heim']['goals']}:{g['gast']['goals']}", "won": us["goals"] > opp["goals"],
                    "extra": None if g.get("ende") in (None, "", "REGULAR") else "n.V." if g["ende"] == "OVERTIME" else "n.P."})
    return out


def parse_games(props: dict, now: datetime) -> dict:
    """Je Mannschaft die nächsten Spiele und das letzte Ergebnis. Spiele ohne Termin bleiben weg."""
    out = {}
    cutoff = (now.replace(tzinfo=None) - timedelta(hours=2, minutes=30)).isoformat()
    for slug in TEAMS:
        games = sorted((g for g in props.get("spiele") or [] if g.get("teamSlug") == slug and g.get("beginn")), key=lambda g: g["beginn"])
        nxt = [_game(g) for g in games if g.get("state") not in ("Finished", "Disciplinary") and g["beginn"] >= cutoff]
        last = [_game(g) for g in games if g.get("state") == "Finished"]
        out[slug] = {"upcoming": nxt[:4], "next_home": next((g for g in nxt if g["home"]), None), "last": last[-1] if last else None}
    return out


def parse_tables(props: dict) -> dict:
    """Je Mannschaft die Ligatabelle (die erste Tabelle des Bewerbs, nicht die österreichische Zwischenwertung)."""
    out = {}
    for e in props.get("eintraege") or []:
        if e.get("slug") in TEAMS and e["slug"] not in out and e.get("tabellen"):
            rows = [{"pos": r["rank"], "team": _name(r), "gp": r["spiele"], "pts": r["punkte"], "diff": r["tore"] - r["gegentore"],
                     "me": bool(r.get("istVsv"))} for r in e["tabellen"][0]["rows"]]
            out[e["slug"]] = {"league": e.get("bewerb"), "rows": sorted(rows, key=lambda r: r["pos"])}
    return out


def fetch_floorball(fetch, now: datetime) -> dict:
    sp = page_props(fetch.text(f"{SITE}/spielplan"))
    games, tables = parse_games(sp, now), parse_tables(page_props(fetch.text(f"{SITE}/tabellen")))
    if not tables and not any(g["upcoming"] or g["last"] for g in games.values()):
        raise ValueError("keine Spiele und Tabellen gefunden")
    year = int(sp.get("saison") or now.year)
    return {"season": f"{year}/{str(year + 1)[2:]}", "updated": now.isoformat(timespec="minutes"),
            "teams": [{"slug": s, "name": n, **games[s], "table": tables.get(s)} for s, n in TEAMS.items()]}
