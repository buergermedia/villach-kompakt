"""Apotheken-Bereitschaftsdienst in Villach.

Quelle: Bereitschaftskalender der Perau Apotheke (gilt für alle Villacher Apotheken).
Der Dienst dauert immer bis 8:00 Uhr am Folgetag; wochentags ab 18 Uhr, samstags ab 12 Uhr,
an Sonn- und Feiertagen ab 8 Uhr. Die Seite rechnet daraus aus, wer *gerade* Dienst hat.

Zweite Quelle ohne Abruf: die Dienstreihenfolge aus dem gedruckten Nachtdienstkalender Villach 2026 (planned()).
14 Apotheken wechseln täglich; nach je 14 Tagen wird eine übersprungen, damit sich die Wochentage verschieben.
Sie springt ein, wenn der Kalender nicht erreichbar ist, und dient als Gegenprobe.
"""
from __future__ import annotations

import html
import re
from datetime import date, timedelta

LINK_RE = re.compile(r'<a\b[^>]*href="([^"]*events/[^"]+)"[^>]*title="([^"]+?)\s*\(\w+,\s*(\d{2})\.(\d{2})\.(\d{4})\)"', re.I)
LINK_RE2 = re.compile(r'<a\b[^>]*title="([^"]+?)\s*\(\w+,\s*(\d{2})\.(\d{2})\.(\d{4})\)"[^>]*href="([^"]*events/[^"]+)"', re.I)
PHONE_RE = re.compile(r"(\+?\d[\d /-]{6,}\d)\s*$")


ORDER = [("Obere Apotheke", "10. Oktober-Straße 4", "24128"), ("Leonhard-Apotheke", "Ernst-Pliwa-Gasse 4", "42137"),
         ("Wulfenia Apotheke", "Hans-Gasser-Platz 2", "24903"), ("Lind-Apotheke", "Genotteallee 12", "25654"),
         ("Engel-Apotheke", "Bahnhofstraße 17", "24472"), ("Völkendorf-Apotheke", "Völkendorfer Straße 23a", "55966"),
         ("Drau Apotheke", "Ossiacher Zeile 45", "28464"), ("Apotheke Landskron", "Ossiacher Straße 34", "41988"),
         ("St. Martin Apotheke", "St. Martiner Straße 44", "59512"), ("Marien-Apotheke", "Maria-Gailer-Straße 36", "31393"),
         ("Sonnen Apotheke", "Kärntner Straße 11", "35350"), ("Kreis-Apotheke", "Hauptplatz 9", "24118"),
         ("Perau Apotheke", "Ossiacher Zeile 11", "23529"), ("Flora-Apotheke", "Badstubenweg 93", "56130")]
ANCHOR = date(2026, 11, 6)      # an diesem Tag beginnt ein 14-Tage-Block mit der Leonhard-Apotheke
WITH = {"Marien-Apotheke": {"name": "Gerlitzen Apotheke", "address": "Eichrainweg 9, 9521 Treffen", "phone": "+43 4248 29628"}}


def _entry(name: str) -> dict:
    n, street, phone = next(o for o in ORDER if o[0] == name)
    return {"name": n, "address": f"{street}, 9500 Villach", "phone": f"+43 4242 {phone}", **({"also": WITH[n]} if n in WITH else {})}


def planned(d: date) -> str:
    """Diensthabende Apotheke laut Dienstreihenfolge."""
    n = (d - ANCHOR).days
    return ORDER[(1 + n + n // 14) % 14][0]


def parse_calendar(page: str, base: str = "https://www.perauapotheke.at/") -> dict[date, dict]:
    """{datum: {"name", "url"}} aus einer Monatsansicht (Links sind meist relativ: "events/…")."""
    from urllib.parse import urljoin

    out: dict[date, dict] = {}
    for m in LINK_RE.finditer(page):
        url, name, d, mo, y = m.groups()
        out[date(int(y), int(mo), int(d))] = {"name": html.unescape(name).strip(), "url": urljoin(base, html.unescape(url))}
    for m in LINK_RE2.finditer(page):
        name, d, mo, y, url = m.groups()
        out.setdefault(date(int(y), int(mo), int(d)),
                       {"name": html.unescape(name).strip(), "url": urljoin(base, html.unescape(url))})
    return out


def parse_detail(page: str) -> dict:
    """Adresse und Telefon aus der Detailseite (steht in der Seitenbeschreibung)."""
    m = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', page, re.I)
    if not m:
        return {}
    text = html.unescape(m.group(1)).strip()
    p = PHONE_RE.search(text)
    phone = p.group(1).strip() if p else None
    address = text[:p.start()].strip(" ,") if p else text
    return {"address": f"{address}, 9500 Villach" if address and "villach" not in address.lower() else address,
            "phone": phone}


def fetch_pharmacy(fetch, cfg: dict, today: date) -> dict:
    """Dienste von gestern (läuft bis 8 Uhr früh) bis in einer Woche."""
    base = cfg.get("url", "https://www.perauapotheke.at/apothekenbereitschaft")
    days = [today + timedelta(days=i) for i in range(-1, cfg.get("days", 7))]
    cal, errors = {}, []
    try:
        for ym in sorted({(d.year, d.month) for d in days}):
            cal.update(parse_calendar(fetch.text(f"{base}?month={ym[0]}{ym[1]:02d}"), base))
        if not any(d in cal for d in days):
            errors.append("Kalender ohne Termine – Seite geändert?")
    except Exception as e:
        errors.append(f"Kalender nicht erreichbar: {e}")
    known = {o[0] for o in ORDER}
    duties = []
    for d in days:
        plan, live = planned(d), (cal.get(d) or {}).get("name")
        if live and live not in known:                       # neue/umbenannte Apotheke: Angaben von der Detailseite
            try:
                info = parse_detail(fetch.text(cal[d]["url"]))
            except Exception:
                info = {}
            errors.append(f"unbekannte Apotheke „{live}“ am {d:%d.%m.}")
            duties.append({"date": d.isoformat(), "name": live, **info, "source": "kalender"})
            continue
        x = {"date": d.isoformat(), **_entry(live or plan), "source": "kalender" if live else "reihenfolge"}
        if live and live != plan:                            # Tausch oder geänderte Reihenfolge: Kalender gilt, aber melden
            x["differs"] = plan
            errors.append(f"{d:%d.%m.}: Kalender {live}, Reihenfolge {plan}")
        duties.append(x)
    return {"duties": duties, "errors": errors}
