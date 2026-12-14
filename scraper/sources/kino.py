"""Kinoprogramm: Cineplexx Villach und Stadtkino (Cineplexx-Schnittstelle), Filmstudio (uncut.at)."""
from __future__ import annotations

import json
from urllib.parse import urljoin
import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from core import clean

CPX_API = "https://app.cineplexx.at/api/v1/cinemasweb/{cid}/movies?date={d}"
GENRES = {"comedy": "Komödie", "family": "Familie", "crime": "Krimi", "thriller": "Thriller", "documentary": "Doku",
          "drama": "Drama", "action": "Action", "adventure": "Abenteuer", "animation": "Animation", "horror": "Horror",
          "fantasy": "Fantasy", "romance": "Romanze", "music": "Musik", "science fiction": "Science-Fiction"}


def _rating(r: str | None) -> str | None:
    if not r:
        return None
    m = re.search(r"(\d{1,2})", r)
    if m:
        return f"ab {m.group(1)}"
    return "jugendfrei" if re.search(r"jugendfrei|youth free|all ages|o\.?\s*a", r, re.I) else r


SHOW_TAGS = {"3D", "OV", "OmU", "OmeU", "ATMOS", "DOLBY ATMOS", "IMAX", "4DX", "ScreenX"}


def parse_cineplexx(data: list[dict], day: date, cinema: str) -> list[dict]:
    out = []
    for m in data:
        times = []
        for s in m.get("sessions") or []:
            st = s.get("showtime") or ""
            if not st.startswith(day.isoformat()):
                continue
            tags = [a.get("shortName") for a in s.get("attributes") or [] if a.get("shortName") in SHOW_TAGS]
            times.append({"t": st[11:16], "tag": " ".join(tags) or None})
        if not times:
            continue
        times.sort(key=lambda x: x["t"])
        slug = m.get("shortURL")
        out.append({
            "date": day.isoformat(), "cinema": cinema,
            "title": clean(m.get("titleCalculated") or m.get("title") or "").lstrip("*"),
            "times": times,
            "runtime": m.get("runTime"),
            "genre": ", ".join(GENRES.get(g.lower(), g) for g in (m.get("genres") or [])[:2]) or None,
            "rating": _rating(m.get("rating")),
            "url": f"https://www.cineplexx.at/film/{slug}" if slug else "https://www.cineplexx.at",
        })
    return sorted(out, key=lambda x: x["times"][0]["t"])


def parse_uncut(html: str, cinema: str, link: str) -> list[dict]:
    """uncut.at-Kinoseite: Überschrift 'Dienstag, 15.12.2026' + Liste mit Titel und Zeiten."""
    soup = BeautifulSoup(html, "lxml")
    out = []
    for h4 in soup.find_all("h4"):
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", h4.get_text())
        if not m:
            continue
        d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        box = h4.find_parent("div", class_="tab-content")
        ul = box.find("ul", class_="kinoprogrammliste") if box else h4.find_next("ul", class_="kinoprogrammliste")
        if not ul:
            continue
        for li in ul.find_all("li"):
            title_el = li.find("strong")
            span = title_el.find_next_sibling("span") if title_el else None
            if not title_el or not span:
                continue
            raw = clean(span.get_text(" "))
            times = []
            for t, tag in re.findall(r"(\d{1,2}:\d{2})\s*(?:\(([^)]+)\))?", raw):
                times.append({"t": t.zfill(5), "tag": tag or None})
            if times:
                a = li.find("a")
                out.append({"date": d.isoformat(), "cinema": cinema, "title": clean(title_el.get_text()),
                            "times": times, "runtime": None, "genre": None, "rating": None,
                            "url": urljoin(link, a["href"]) if a and a.get("href") else link})  # Links auf uncut.at sind relativ
    return out


def fetch_kino(fetch, cfg: dict, today: date) -> dict:
    days = [today + timedelta(days=i) for i in range(cfg.get("days", 3))]
    shows, cinemas, errors = [], [], []
    for src in cfg["sources"]:
        cinemas.append({"name": src["name"], "url": src.get("link") or src.get("url"), "phone": src.get("phone")})
        try:
            if src["type"] == "cineplexx":
                for d in days:  # jeder Tag einzeln, damit ein Fehler nicht die anderen Tage kostet
                    try:
                        data = json.loads(fetch.text(CPX_API.format(cid=src["id"], d=d.isoformat())))
                        shows += parse_cineplexx(data, d, src["name"])
                    except Exception as e:
                        errors.append(f"{src['name']} {d.isoformat()}: {e}")
            elif src["type"] == "uncut":
                shows += [s for s in parse_uncut(fetch.text(src["url"]), src["name"], src["url"])
                          if s["date"] in {d.isoformat() for d in days}]
        except Exception as e:
            errors.append(f"{src['name']}: {e}")
    if errors and not shows:
        raise RuntimeError("; ".join(errors))
    return {"cinemas": cinemas, "shows": shows, "errors": errors}
