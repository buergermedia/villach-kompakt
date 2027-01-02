"""Gemeinsame Hilfsfunktionen: HTTP-Abruf, Textbereinigung, Preise, Speichern."""
from __future__ import annotations

import json
import math
import os
import re
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import urllib3.util.connection

# GitHub-Server haben kein IPv6. Manche Lokal-/Apotheken-Websites melden aber auch eine IPv6-Adresse,
# die dann zuerst probiert wird und mit „Network is unreachable“ scheitert -> immer IPv4 verwenden.
urllib3.util.connection.HAS_IPV6 = False

TZ = ZoneInfo("Europe/Vienna")
USER_AGENT = (
    "VillachKompakt/1.0 (+https://github.com/; privates Info-Portal fuer Villach; "
    "ruft jede Quelle hoechstens wenige Male pro Tag ab)"
)
# Villach Hauptplatz
VILLACH_CENTER = (46.6143, 13.8463)


def now() -> datetime:
    return datetime.now(TZ)


class Fetcher:
    """Hoeflicher HTTP-Client: eigener User-Agent, Pause zwischen Abrufen, Wiederholung bei Fehlern."""

    def __init__(self, delay: float = 1.5, timeout: int = 25, retries: int = 2):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "de-AT,de;q=0.9"})
        self.delay = delay
        self.timeout = timeout
        self.retries = retries
        self._last = 0.0

    def _wait(self):
        dt = time.time() - self._last
        if dt < self.delay:
            time.sleep(self.delay - dt)
        self._last = time.time()

    def request(self, method: str, url: str, **kw) -> requests.Response:
        err = None
        for attempt in range(self.retries + 1):
            self._wait()
            try:
                r = self.s.request(method, url, timeout=self.timeout, **kw)
                r.raise_for_status()
                return r
            except requests.RequestException as e:  # pragma: no cover - Netzwerk
                err = e
                time.sleep(2 * (attempt + 1))
        raise err  # type: ignore[misc]

    def text(self, url: str, headers: dict | None = None) -> str:
        r = self.request("GET", url, headers=headers) if headers else self.request("GET", url)
        r.encoding = r.encoding or "utf-8"
        if r.encoding.lower() in ("iso-8859-1", "latin-1") and "utf-8" in r.text[:500].lower():
            r.encoding = "utf-8"
        return r.text

    def bytes(self, url: str) -> bytes:
        return self.request("GET", url).content

    def post_json(self, url: str, payload: dict) -> dict:
        return self.request("POST", url, json=payload).json()


def clean(s: str | None) -> str:
    if not s:
        return ""
    s = s.replace("\xa0", " ").replace("´", "")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    return s.strip()


PRICE_RE = re.compile(r"(?:(?:€|EUR)\s*)?(\d{1,3},\d{2})\s*(?:€|EUR|Euro)?", re.I)


def find_price(s: str) -> str | None:
    """Letzten Preis im Text finden und einheitlich als '9,40 €' zurückgeben ('9,40/11,60' bleibt erhalten)."""
    two = re.search(r"(\d{1,3},\d{2})\s*/\s*(\d{1,3},\d{2})", s or "")
    if two:
        return f"{two.group(1)} / {two.group(2)} €"
    m = None
    for m in PRICE_RE.finditer(s or ""):
        pass
    return f"{m.group(1)} €" if m else None


def strip_price(s: str) -> str:
    s = re.sub(r"(\d{1,3},\d{2})\s*/\s*(?=\d)", "", s or "")
    s = PRICE_RE.sub("", s)
    s = re.sub(r"\|\s*\|", "", s)
    return clean(s).strip("|· -–/")


def html_lines(el) -> list[str]:
    """Element-Text mit <br> und Absätzen als Zeilen (leere Zeilen bleiben als '')."""
    from bs4 import NavigableString

    for br in el.find_all("br"):
        br.replace_with(NavigableString("\n"))
    for p in el.find_all(["p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6"]):
        p.append(NavigableString("\n"))
    txt = el.get_text("")
    return [clean(l) for l in txt.replace("\r", "").split("\n")]


def blocks_from_lines(lines: list[str]) -> list[list[str]]:
    """Zeilen an Leerzeilen in Gerichte/Blöcke teilen."""
    is_sep = lambda l: bool(re.fullmatch(r"[*\-_·=~]{2,}", l.replace("\\", "")))  # noqa: E731
    # Verwendet das Lokal "***" als Trenner, gelten Leerzeilen nur als Zeilenumbruch
    sep_mode = any(is_sep(l) for l in lines if l) and sum(1 for l in lines if l and not is_sep(l)) > 2
    out, cur = [], []
    for l in lines:
        if (not l and not sep_mode) or (l and is_sep(l)):
            if cur:
                out.append(cur)
                cur = []
        elif l:
            cur.append(l)
    if cur:
        out.append(cur)
    return out


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    R = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def norm_name(s: str) -> str:
    s = s.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("´", ""), ("'", "")):
        s = s.replace(a, b)
    s = re.sub(r"\b(restaurant|gasthof|gasthaus|cafe|café|konditorei|pizzeria|zum|zur|der|die|das)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def write_json(path: Path, data, kompakt: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, **({"separators": (",", ":")} if kompakt else {"indent": 1})), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default
