"""Feiertage in Österreich und Feiertags-Prüfung der Mittagsmenüs.

Wochenkarten nennen an Feiertagen oft nur Grüße („Fröhliche Weihnachten!“) oder Hinweise („geöffnet“) oder laufen
einfach durch. check_menus() macht daraus: kein Gericht -> „kein Menü“ (mit dem Text des Lokals), Menü an einem
Feiertag -> Hinweis auf der Karte, dass man vorher nachfragen soll.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

FIXED = {(1, 1): "Neujahr", (1, 6): "Heilige Drei Könige", (5, 1): "Staatsfeiertag", (8, 15): "Mariä Himmelfahrt",
         (10, 26): "Nationalfeiertag", (11, 1): "Allerheiligen", (12, 8): "Mariä Empfängnis", (12, 25): "Christtag",
         (12, 26): "Stefanitag"}
MOVABLE = {1: "Ostermontag", 39: "Christi Himmelfahrt", 50: "Pfingstmontag", 60: "Fronleichnam"}
HALF = {(12, 24): "Heiligabend", (12, 31): "Silvester"}          # kein gesetzlicher Feiertag, aber oft kürzer offen


def easter(y: int) -> date:
    a, b, c = y % 19, y // 100, y % 100
    d, e = divmod(b, 4)
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return date(y, month, day + 1)


def holiday(d: date) -> str | None:
    """Name des gesetzlichen Feiertags oder None."""
    return FIXED.get((d.month, d.day)) or MOVABLE.get((d - easter(d.year)).days)


def special_day(d: date) -> str | None:
    return holiday(d) or HALF.get((d.month, d.day))


_NAMES = "|".join([*FIXED.values(), *MOVABLE.values(), *HALF.values(), "Heiliger Abend", "Ostersonntag", "Feiertag"])
# Zeile, mit der kein Gericht beginnt: Gruß, Öffnungshinweis, bloßer Name des Feiertags
NOTE_RE = re.compile(
    r"\b(?:froh\w*|fröhlich\w*|gesegnet\w*|schön\w*|besinnlich\w*)\s+(?:weihnacht\w*|ostern|osterfest|feiertag\w*|pfingst\w*|fest\w*)"
    r"|\bwir\s+wünschen\b|\bgeschlossen\b|\bbetriebsurlaub\b|\bruhetag\b|\bguten\s+rutsch\b|\bprosit\s+neujahr\b|\bhappy\s+new\s+year\b"
    r"|^\W*(?:wieder\s+)?geöffnet\b|^\W*reservier\w*\b|^\W*wir\s+haben\b.*\b(?:geöffnet|offen|urlaub)\b"
    rf"|^\W*(?:{_NAMES})\b\W*(?:$|tag\b|unsere?\b|geöffnet|ab\s+\d|von\s+\d)", re.I)


HOURS = re.compile(r"\d{1,2}(?:[.:]\d{2})?\s*(?:uhr)?\s*(?:-|–|bis)\s*\d{1,2}(?:[.:]\d{2})?\s*(?:uhr)?", re.I)
HOUR_WORDS = re.compile(r"\b(?:geöffnet|offen|geschlossen|uhr|von|bis|ab|und|durchgehend|warme?|küche|küchenzeiten|öffnungszeiten|restaurant|konditorei|café|cafe|bar|"
                        r"montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|feiertag\w*|sonn|mo|di|mi|do|fr|sa|so)\b", re.I)


def is_hours(line: str) -> bool:
    """Reine Öffnungszeiten, z. B. „Restaurant 10.00 - 16.00 geöffnet“ oder „11 bis 14 Uhr“."""
    rest, n = HOURS.subn(" ", line)
    return bool(n) and not re.search(r"[A-Za-zÄÖÜäöüß]{2}", HOUR_WORDS.sub(" ", rest))


WEEKDAYS_ONLY = re.compile(r"(?:\W|\b(?:mon|diens|donners|frei|sams|sonn)tag|\bmittwoch|\bund\b|\bbis\b)+", re.I)


def is_note(dish: dict) -> bool:
    lines = [l for l in dish.get("lines") or [] if re.search(r"[A-Za-zÄÖÜäöüß]{2}", l) and not WEEKDAYS_ONLY.fullmatch(l)]   # „Samstag, Sonntag“ + „geöffnet“
    return not lines or bool(NOTE_RE.search(lines[0])) or is_hours(lines[0])


def check_menus(rests: list[dict], day: date, closed_names: list[str] = ()) -> list[dict]:
    """Grüße/Hinweise aussortieren (jeden Tag) und Menüs an Feiertagen kennzeichnen."""
    fest, special = holiday(day) or ("Sonntag" if day.weekday() == 6 else None), special_day(day)
    out = []
    for r in rests:
        if r.get("status") != "menu":
            out.append(r)
            continue
        dishes = r.get("dishes") or []
        real = [d for d in dishes if not is_note(d)]
        if dishes and not real:
            text = " · ".join(l for d in dishes for l in d.get("lines") or [])
            out.append({**r, "status": "ruhetag", "menu_price": None,
                        "dishes": [{"lines": [text[:140]], "price": None, "label": None}]})
        elif fest and (day.month, day.day) != (12, 8) and r["name"].startswith(tuple(closed_names)):   # am 8.12. dürfen Geschäfte öffnen
            out.append({**r, "status": "ruhetag", "menu_price": None,
                        "dishes": [{"lines": [f"{fest} – Geschäft geschlossen"], "price": None, "label": None}]})
        else:
            out.append({**r, "dishes": real, **({"holiday": special} if special else {})})
    return out
