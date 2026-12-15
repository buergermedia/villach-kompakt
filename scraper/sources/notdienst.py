"""Ärztlicher Wochenend- und Feiertagsdienst (hausärztlicher Bereitschaftsdienst) für Villach.

Quelle: Ärztekammer für Kärnten.
- Diensteinteilung je Sprengel (HTML-Tabelle, ein Quartal im Voraus): Datum -> eingeteilte Ärztin/eingeteilter Arzt.
- Liste „Ärzt:innen im Bereitschaftsdienst“ (PDF, nur das kommende Wochenende): mit Dienstzeit und Telefonnummer.
Aus der Einteilung kommen die Termine, aus der PDF-Liste Uhrzeit und Telefon (Zuordnung über den Namen).
Leere Felder = Dienst nicht besetzt -> Ärztenotdienst 141.
"""
from __future__ import annotations

import io
import re
import unicodedata
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup

ROSTER = "https://www.aekktn.at/apps/bereitschaftsdienst/einteilung/{id}"
LIST_PDF = "https://api.aekktn.at/service/bereitschaftsdienst/"
SPRENGEL = [
    {"id": 16, "name": "Villach Süd", "column": 0},
    {"id": 15, "name": "Villach Nord / Wernberg", "column": 0},
]
_TITLES = {"dr", "med", "mr", "mag", "dipl", "ing", "prim", "univ", "prof", "dent", "pd", "ma", "msc"}
_LINE = re.compile(r"^(?:Mo|Di|Mi|Do|Fr|Sa|So),\s*(\d{2}\.\d{2}\.\d{4})\s+(\d{1,2})h\s*-\s*(\d{1,2})h\s+(.*)$")


def _tokens(name: str) -> frozenset[str]:
    s = unicodedata.normalize("NFKD", name.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return frozenset(t for t in re.split(r"[^a-z]+", s) if len(t) > 1 and t not in _TITLES)


def parse_roster(html: str, column: int = 0) -> dict[date, str | None]:
    """Einteilungs-Tabelle -> {Datum: Name oder None (nicht besetzt)}."""
    soup = BeautifulSoup(html, "html.parser")
    out: dict[date, str | None] = {}
    for tr in soup.select("table tbody tr"):
        tds = tr.find_all("td")
        if len(tds) < 2 or not re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", tds[0].get_text(strip=True)):
            continue
        d = datetime.strptime(tds[0].get_text(strip=True), "%d.%m.%Y").date()
        cells = tds[1:]
        name = " ".join(cells[column].get_text(" ", strip=True).split()) if column < len(cells) else ""
        out[d] = name or None
    return out


def parse_list(text: str) -> dict[str, list[dict]]:
    """Text der PDF-Liste -> {Sprengel-Überschrift: [{date, from, to, name, phone}]}."""
    out: dict[str, list[dict]] = {}
    head = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _LINE.match(line)
        if not m:
            if not re.search(r"\d{4}", line) and len(line) < 90:
                head = line
            continue
        d, h1, h2, rest = m.groups()
        entry = {"date": datetime.strptime(d, "%d.%m.%Y").date().isoformat(), "from": int(h1), "to": int(h2)}
        if "nicht besetzt" in rest:
            entry.update(name=None, phone=None)
        else:
            pm = re.search(r"\s((?:\+43|0)[\d /\-]{5,}\d)\s*;?\s*$", rest)
            entry["phone"] = re.sub(r"[ /\-]", "", pm.group(1)) if pm else None
            entry["name"] = " ".join((rest[:pm.start()] if pm else rest).split())
        out.setdefault(head or "", []).append(entry)
    return out


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


def build(rosters: dict[str, dict[date, str | None]], listing: dict[str, list[dict]], today: date, days: int) -> list[dict]:
    """Je Dienst-Tag ab heute (bis days Tage voraus): Sprengel mit Name, Zeit, Telefon."""
    phones: dict[tuple[str, frozenset], dict] = {}
    for entries in listing.values():
        for e in entries:
            if e.get("name"):
                phones[(e["date"], _tokens(e["name"]))] = e
    end = today + timedelta(days=days)
    dates = sorted({d for r in rosters.values() for d in r if today <= d <= end})
    out = []
    for d in dates:
        items = []
        for sp, roster in rosters.items():
            if d not in roster:
                continue
            name = roster[d]
            item = {"area": sp, "name": name, "phone": None, "from": 8, "to": 18}
            if name:
                tk = _tokens(name)
                hit = next((v for (dd, t), v in phones.items() if dd == d.isoformat() and (t >= tk or tk >= t)), None)
                if hit:
                    item.update(phone=hit["phone"], **{"from": hit["from"], "to": hit["to"]})
            items.append(item)
        out.append({"date": d.isoformat(), "doctors": items})
    return out


def fetch_doctors(fetch, cfg: dict, today: date) -> dict:
    rosters, errors = {}, []
    for sp in cfg.get("sprengel", SPRENGEL):
        rosters[sp["name"]] = parse_roster(fetch.text(cfg.get("roster_url", ROSTER).format(id=sp["id"])), sp.get("column", 0))
    if not any(rosters.values()):
        raise ValueError("Diensteinteilung leer – Seite geändert?")
    try:
        listing = parse_list(_pdf_text(fetch.bytes(cfg.get("list_url", LIST_PDF))))
    except Exception as e:  # Telefonnummern sind ein Zusatz; Einteilung reicht zur Not
        listing, errors = {}, [f"Liste mit Telefonnummern: {e}"[:200]]
    return {"days": build(rosters, listing, today, cfg.get("days", 14)), "errors": errors}
