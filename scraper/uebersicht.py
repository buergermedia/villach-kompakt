"""Vollständige Lokal-Übersicht: jedes bekannte Lokal steht an jedem Tag in der Liste.

Ohne Menü bekommt es einen kurzen Text ("label"), z. B. „Geschlossen“ oder „Kein Mittagsmenü“. Als Menü gezählt
werden nur Einträge mit status == "menu". "info" ist der Originaltext des Lokals, falls er mehr sagt als das Label.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from core import norm_name
from feiertage import holiday

KEEP_DAYS = 30          # so lange bleibt ein Lokal ohne eigene Quelle (nur Stadtmarketing) in der Übersicht
FIELDS = ("name", "address", "town", "lat", "lon", "website", "source", "source_url")
CLOSED = [(re.compile(r"betriebsurlaub|\burlaub", re.I), "Betriebsurlaub"), (re.compile(r"ruhetag", re.I), "Ruhetag"),
          (re.compile(r"geschlossen", re.I), "Geschlossen")]
PLAIN = re.compile(r"^\W*(?:kein (?:mittags)?men(?:ü|u)|geschlossen|ruhetag|geöffnet)\W*$", re.I)


def label_for(r: dict, day: date) -> dict:
    """Beschriftung für ein Lokal, das an diesem Tag kein Gericht nennt."""
    text = " ".join((r.get("dishes") or [{}])[0].get("lines") or []).strip()
    label = next((l for rx, l in CLOSED if rx.search(text)), "Kein Mittagsmenü")
    fest = holiday(day)
    if fest and label != "Kein Mittagsmenü":
        label = f"{label} ({fest})"
    rest = re.sub(rf"(?i)feiertag|geschlossen|geschäft|ruhetag|{fest or 'feiertag'}|\W", "", text)       # sagt der Text mehr als das Label?
    info = "" if not rest or PLAIN.match(text) else text
    if re.fullmatch(r"\W*geöffnet\W*", text, re.I):
        info = "Lokal hat geöffnet"
    return {**r, "label": label, "info": info}


def known_places(cfg: dict, prev: dict | None, today_list: list[dict], today: date) -> list[dict]:
    """Lokale nur aus dem Stadtmarketing merken (mit Datum), damit sie an Tagen ohne Eintrag nicht verschwinden."""
    own = {norm_name(m["name"]) for m in cfg["menus"] if m["type"] == "weekly"}
    old = (prev or {}).get("known")
    if old is None:
        old = [{**{k: r.get(k) for k in FIELDS}, "seen": (prev or {}).get("date")} for r in (prev or {}).get("restaurants", [])
               if r.get("source") == "villach.at"]
    by = {norm_name(k["name"]): k for k in old if k.get("seen") and k["seen"] >= (today - timedelta(days=KEEP_DAYS)).isoformat()}
    for r in today_list:
        if r.get("source") == "villach.at" and not r.get("label"):
            by[norm_name(r["name"])] = {**{k: r.get(k) for k in FIELDS}, "seen": today.isoformat()}
    return sorted((k for n, k in by.items() if n not in own), key=lambda k: k["name"].lower())


def complete(rests: list[dict], cfg: dict, known: list[dict], failed: set[str], day: date, today: date, same_place, overrides, early: bool = False) -> list[dict]:
    """Fehlende Lokale ergänzen und alle Einträge ohne Menü beschriften.
    early = vor 11 Uhr: Lokale können ihr heutiges Menü noch veröffentlichen."""
    out = [r if r.get("status") == "menu" else label_for(r, day) for r in rests]
    names = {norm_name(n) for r in rests for n in [r["name"], *r.get("aliases", [])]}
    weekend = day.weekday() >= 5
    fest = holiday(day) or ("Sonntag" if day.weekday() == 6 else None)
    shops = tuple(cfg.get("holiday_closed", [])) if fest and (day.month, day.day) != (12, 8) else ()      # Geschäfte: feiertags zu
    none = "Am Wochenende meist kein Mittagsmenü" if weekend else "Kein Mittagsmenü" if fest or (day == today and not early) else "Noch kein Menü veröffentlicht"
    extra = []
    for m in cfg["menus"]:
        if m["type"] != "weekly":
            continue
        base = {"name": m["name"], "address": m.get("address"), "town": "Villach", "lat": m.get("lat"), "lon": m.get("lon"),
                "website": m.get("website"), "source": "Website des Lokals", "source_url": m.get("link", m["url"])}
        extra.append({**base, "label": "Website gerade nicht erreichbar" if m["id"] in failed else
                      none,
                      "info": "Menü bitte direkt beim Lokal ansehen" if m["id"] in failed else ""})
    for k in known:
        extra.append({**{f: k.get(f) for f in FIELDS}, "label": none if weekend or fest or day == today else "Menü erscheint erst am selben Tag",
                      "info": ""})
    for r in overrides([{**r, "status": "kein", "dishes": [], "menu_price": None} for r in extra]):
        if norm_name(r["name"]) in names or any(same_place(o, r) for o in out):
            continue
        if shops and r["name"].startswith(shops):
            r = {**r, "label": f"Geschlossen ({fest})", "info": ""}
        out.append(r)
    return sorted(out, key=lambda r: (r["status"] != "menu", r["name"].lower()))
