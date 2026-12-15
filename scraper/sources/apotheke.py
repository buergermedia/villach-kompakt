"""Apotheken-Bereitschaftsdienst in Villach.

Quelle: Bereitschaftskalender der Perau Apotheke (gilt für alle Villacher Apotheken).
Der Dienst dauert immer bis 8:00 Uhr am Folgetag; wochentags ab 18 Uhr, samstags ab 12 Uhr,
an Sonn- und Feiertagen ab 8 Uhr. Die Seite rechnet daraus aus, wer *gerade* Dienst hat.
"""
from __future__ import annotations

import html
import re
from datetime import date, timedelta

LINK_RE = re.compile(r'<a\b[^>]*href="([^"]*events/[^"]+)"[^>]*title="([^"]+?)\s*\(\w+,\s*(\d{2})\.(\d{2})\.(\d{4})\)"', re.I)
LINK_RE2 = re.compile(r'<a\b[^>]*title="([^"]+?)\s*\(\w+,\s*(\d{2})\.(\d{2})\.(\d{4})\)"[^>]*href="([^"]*events/[^"]+)"', re.I)
PHONE_RE = re.compile(r"(\+?\d[\d /-]{6,}\d)\s*$")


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


def fetch_pharmacy(fetch, cfg: dict, today: date) -> list[dict]:
    """Dienste von gestern (läuft bis 8 Uhr früh) bis in einer Woche."""
    base = cfg.get("url", "https://www.perauapotheke.at/apothekenbereitschaft")
    days = [today + timedelta(days=i) for i in range(-1, cfg.get("days", 7))]
    cal: dict[date, dict] = {}
    for ym in sorted({(d.year, d.month) for d in days}):
        cal.update(parse_calendar(fetch.text(f"{base}?month={ym[0]}{ym[1]:02d}"), base))
    if not any(d in cal for d in days):
        raise ValueError("keine Bereitschaftstermine gefunden – Seite geändert?")
    details: dict[str, dict] = {}
    out = []
    for d in days:
        e = cal.get(d)
        if not e:
            continue
        key = e["url"]
        if key not in details:
            try:
                details[key] = parse_detail(fetch.text(e["url"]))
            except Exception as ex:  # Adresse ist nett, aber nicht nötig
                print(f"  Apotheke {e['name']}: {ex}")
                details[key] = {}
        out.append({"date": d.isoformat(), "name": e["name"], **details[key]})
    return out
