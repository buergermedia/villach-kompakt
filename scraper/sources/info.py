"""Lokale Infos: Veranstaltungen, Verkehr/Baustellen, Nachrichten, YouTube."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape

from bs4 import BeautifulSoup

from core import TZ, clean

# --------------------------------------------------------------------------- Veranstaltungen (dataCycle-API der Stadt Villach)

WEEKDAYS = {d: i for i, d in enumerate(
    ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])}


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s[:10]) if s else None


def occurrences(ev: dict, start: date, end: date) -> list[date]:
    """Termine eines Events im Zeitraum [start, end] – über alle seine schema.org-Schedules."""
    days: set[date] = set()
    for sch in ev.get("eventSchedule") or [{}]:
        days.update(_schedule_days(sch, ev, start, end))
    return sorted(days)


def _schedule_days(sch: dict, ev: dict, start: date, end: date) -> list[date]:
    s = _d(sch.get("startDate")) or _d(ev.get("startDate"))
    if not s:
        return []
    e = _d(sch.get("endDate")) or _d(ev.get("endDate"))
    freq = sch.get("repeatFrequency")
    excl = {_d(x) for x in sch.get("exceptDate", []) or []}
    by = [WEEKDAYS[x.rsplit("/", 1)[-1]] for x in sch.get("byDay", []) or [] if x.rsplit("/", 1)[-1] in WEEKDAYS]
    if not freq:
        # Einzeltermin (kann mehrere Tage dauern)
        e = e or s
        return [d for d in _days(max(s, start), min(e, end))] if s <= end and e >= start else []
    last = min(e, end) if e else end
    days = []
    for d in _days(max(s, start), last):
        if d in excl:
            continue
        if freq == "P1D":
            days.append(d)
        elif re.fullmatch(r"P\d+W", freq):
            n = int(freq[1:-1])
            if ((d - s).days // 7) % n == 0 and ((by and d.weekday() in by) or (not by and d.weekday() == s.weekday())):
                days.append(d)
        else:
            m = re.fullmatch(r"P(\d+)D", freq)
            if m and (d - s).days % int(m.group(1)) == 0:
                days.append(d)
            elif freq == "P1M" and d.day == s.day:
                days.append(d)
    return days


def _days(a: date, b: date):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


def build_events(raw: list[dict], today: date, days_ahead: int, exclude: list[str],
                 source: str = "Stadt Villach", localities: str | None = None) -> dict:
    """dataCycle-Rohdaten (Stadt bzw. Region Villach) in Termine umwandeln."""
    end = today + timedelta(days=days_ahead)
    rx = re.compile("|".join(exclude), re.I) if exclude else None
    loc_rx = re.compile(localities, re.I) if localities else None
    upcoming, ongoing = [], []
    for ev in raw:
        name = clean(ev.get("name"))
        if not name or (rx and rx.search(name)):
            continue
        sch = (ev.get("eventSchedule") or [{}])[0]
        loc = (ev.get("location") or [{}])[0]
        town = clean(((loc.get("address") or {}).get("addressLocality")) or "") or None
        if loc_rx and town and not loc_rx.search(town):
            continue  # außerhalb des gewünschten Gebiets (z. B. Feldkirchen)
        url = next((a.get("url") for a in ev.get("potentialAction") or [] if a.get("url")), None)
        img = next((i.get("thumbnailUrl") for i in ev.get("image") or [] if i.get("thumbnailUrl")), None)
        adr = loc.get("address") or {}
        street = clean(adr.get("streetAddress") or "")
        place = clean(f"{adr.get('postalCode') or ''} {adr.get('addressLocality') or ''}")
        base = {
            "title": name,
            "location": clean(loc.get("name")) or None,
            "address": ", ".join(x for x in (street, place) if x) or None,
            "town": town if town and not re.match(r"^villach\b", town, re.I) else None,
            "time": sch.get("startTime") if sch.get("startTime") not in (None, "00:00", "00:01") else None,
            "end_time": sch.get("endTime") if sch.get("endTime") not in (None, "23:59", "00:00") else None,
            "url": url or "https://villach.at/stadt-erleben/veranstaltungen",
            "image": img,
            "source": source,
        }
        occ = occurrences(ev, today, end)
        if not occ:
            continue
        s, e = _d(sch.get("startDate") or ev.get("startDate")), _d(sch.get("endDate") or ev.get("endDate"))
        # Lang laufende tägliche Angebote (Advent, Ausstellungen) nur einmal als "laufend" zeigen
        if len(occ) > days_ahead * 0.6 or (not sch.get("repeatFrequency") and e and s and (e - s).days >= 3):
            ongoing.append({**base, "until": e.isoformat() if e else None})
            continue
        if sch.get("repeatFrequency"):
            # Regelmäßige Termine (Kurse, Märkte) nur mit dem nächsten Datum zeigen
            upcoming.append({**base, "date": occ[0].isoformat(), "recurring": True})
            continue
        for d in occ:
            upcoming.append({**base, "date": d.isoformat()})
    return {"upcoming": upcoming, "ongoing": ongoing}


def fetch_datacycle(fetch, src: dict, cfg: dict, today: date) -> dict:
    raw, page = [], 1
    while page <= src.get("max_pages", 8):
        j = fetch.post_json(src["api"], {
            "page": {"number": page, "size": 50}, "language": "de",
            "include": "location,eventSchedule,image,potentialAction",
            "fields": "name,startDate,endDate,location.name,location.address,eventSchedule,"
                      "image.thumbnailUrl,potentialAction.url",
        })
        raw += j.get("@graph", [])
        if page >= j.get("meta", {}).get("pages", 1):
            break
        page += 1
    return build_events(raw, today, cfg.get("days_ahead", 10), cfg.get("exclude_title_patterns", []),
                        src.get("name", "Stadt Villach"), src.get("localities"))


# ---- EC VSV: Heimspiele in der Stadthalle

ICEHL = {"HCI": "HC Innsbruck", "HCB": "HC Bozen", "AVS": "Fehérvár AV19", "VIC": "Vienna Capitals",
         "FTC": "FTC Budapest", "BWL": "Black Wings Linz", "RBS": "Red Bull Salzburg", "PIV": "Pioneers Vorarlberg",
         "G99": "Graz99ers", "OLL": "Olimpija Ljubljana", "KAC": "EC KAC", "HCP": "HC Pustertal"}


def parse_vsv(html: str, today: date, days_ahead: int) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, end = [], today + timedelta(days=days_ahead)
    season_start = today.year if today.month >= 7 else today.year - 1
    for tr in soup.select("tr"):
        t = tr.select_one(".vsv-gs-termin")
        home = tr.select_one(".vsv-gs-heim")
        guest = tr.select_one(".vsv-gs-gast")
        if not (t and home and guest):
            continue
        venue_el = t.select_one(".vsv-gs-venue")
        venue = clean(venue_el.get_text()) if venue_el else ""
        if venue_el:
            venue_el.extract()
        if clean(home.get_text()) != "VSV" or "villach" not in venue.lower():
            continue
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.\s*·\s*(\d{1,2}:\d{2})", t.get_text())
        if not m:
            continue
        mo = int(m.group(2))
        d = date(season_start if mo >= 7 else season_start + 1, mo, int(m.group(1)))
        if not (today <= d <= end):
            continue
        g = clean(guest.get_text())
        out.append({"title": f"Eishockey: VSV – {ICEHL.get(g, g)}", "location": "Stadthalle Villach", "town": None,
                    "time": m.group(3), "end_time": None, "url": "https://www.ecvsv.at/spielplan/",
                    "image": None, "source": "EC VSV", "date": d.isoformat(), "tag": "Sport"})
    return out


# ---- Stadthalle: Publikumseislauf

def parse_eislauf(html: str, today: date, days_ahead: int) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, end, seen = [], today + timedelta(days=days_ahead), set()
    for tr in soup.select("tr"):
        cells = [clean(td.get_text()) for td in tr.find_all("td")]
        if len(cells) < 3 or not re.search(r"publikumseislauf", cells[2], re.I):
            continue
        h = tr.find_previous(string=re.compile(r"\d{1,2}\.\d{1,2}\.\d{4}"))
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", h or "")
        if not m:
            continue
        d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        key = (d, cells[0])
        if not (today <= d <= end) or key in seen:
            continue
        seen.add(key)
        out.append({"title": "Publikumseislauf", "location": "Stadthalle Villach", "town": None,
                    "time": cells[0], "end_time": cells[1], "url": "https://villach.at/eistermine",
                    "image": None, "source": "Stadthalle Villach", "date": d.isoformat(), "tag": "Freizeit"})
    return out


def _key(e: dict) -> str:
    t = re.sub(r"[^a-z0-9äöü]+", "", e["title"].lower())
    return f"{t}|{e.get('date') or e.get('until')}"


def fetch_events(fetch, cfg: dict, today: date) -> dict:
    """Alle Event-Quellen holen, zusammenführen und Doppelte entfernen (erste Quelle gewinnt)."""
    sources = cfg.get("sources") or [{"type": "datacycle", "api": cfg["api"], "name": "Stadt Villach"}]
    days = cfg.get("days_ahead", 10)
    upcoming, ongoing, errors = [], [], []
    for src in sources:
        try:
            if src["type"] == "datacycle":
                r = fetch_datacycle(fetch, src, cfg, today)
                upcoming += r["upcoming"]; ongoing += r["ongoing"]
            elif src["type"] == "vsv":
                upcoming += parse_vsv(fetch.text(src["url"]), today, days)
            elif src["type"] == "eislauf":
                upcoming += parse_eislauf(fetch.text(src["url"]), today, days)
        except Exception as e:  # eine kaputte Quelle stoppt die anderen nicht
            errors.append(f"{src.get('name', src['type'])}: {e}")
    seen, up, og = set(), [], []
    for e in upcoming:
        if _key(e) not in seen:
            seen.add(_key(e)); up.append(e)
    for e in ongoing:
        if _key(e) not in seen:
            seen.add(_key(e)); og.append(e)
    up.sort(key=lambda x: (x["date"], x["time"] or "99"))
    og.sort(key=lambda x: x["until"] or "9999")
    if errors and not up:
        raise RuntimeError("; ".join(errors))
    return {"upcoming": up, "ongoing": og, "errors": errors}


# --------------------------------------------------------------------------- Verkehr (villach.at/verkehrsmeldungen)

def parse_traffic(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    content = soup.select_one(".content__text") or soup
    stand = soup.select_one(".sub-heading2__date")
    for br in content.find_all("br"):
        br.replace_with("\n")
    from bs4 import NavigableString, Tag

    items, section, buf = [], "Meldungen", []

    def flush():
        for chunk in " ".join(buf).split("+++")[1:]:  # Meldungen beginnen mit "+++"
            t = clean(" ".join(chunk.split()))
            if len(t) > 25:
                items.append({"section": section, "text": t})
        buf.clear()

    for node in content.descendants:
        if isinstance(node, Tag) and node.name in ("h1", "h2"):
            flush()
            section = clean(node.get_text())
        elif isinstance(node, NavigableString) and not node.find_parent(["h1", "h2", "h3", "script", "style"]):
            buf.append(str(node))
    flush()
    return {"stand": clean(stand.get_text()) if stand else None, "items": items,
            "source_url": "https://villach.at/verkehrsmeldungen"}


# --- EVIS.AT (ASFINAG-Plattform): Autobahn, Land Kärnten, Stadt Villach, ÖAMTC, Polizei -------------
ATOM = "{http://www.w3.org/2005/Atom}"
_MONTHS = {m: i for i, m in enumerate(["jänner", "februar", "märz", "april", "mai", "juni", "juli", "august",
                                         "september", "oktober", "november", "dezember"], 1)} | {"januar": 1}
_DATE_RE = re.compile(r"(\d{1,2})\.\s?(?:(\d{1,2})\.|(" + "|".join(_MONTHS) + r"))\s?(\d{4})", re.I)
# Fahrtrichtungen nennen fast immer „Villach“ (A10 „Salzburg Richtung Villach“) – vor dem Ortsfilter entfernen
_DIRECTION_RE = re.compile(
    r"(?:In\s+)?Fahrtrichtung\s+(?:von\s+)?[^,:]+?\s+nach\s+[^,:]+?(?=\s+(?:bei|zwischen|ist|sind|gesperrt|veränd|Die|Verkehr)\b|,)"
    r"|Fahrtrichtung\s+(?:Knoten\s+)?[\w./()-]+"
    r"|\b[\w./()-]+\s+Richtung\s+[\w./()-]+(?:\s*\(SLO\))?", re.I)


def _dates(text: str) -> list[date]:
    out = []
    for m in _DATE_RE.finditer(text):
        try:
            month = int(m.group(2)) if m.group(2) else _MONTHS[m.group(3).lower()]
            out.append(date(int(m.group(4)), month, int(m.group(1))))
        except (ValueError, KeyError):
            pass
    return out


def parse_evis(xml, section: str, region: str | None, exclude: str | None = None,
               today: date | None = None, ahead_days: int = 14) -> list[dict]:
    """EVIS-Atom-Feed -> Verkehrsmeldungen für Villach & Umgebung.

    - Ortsfilter `region` greift erst NACH dem Entfernen von Fahrtrichtungen.
    - Abgelaufene Meldungen (letztes Datum < heute) und solche, die erst in mehr als
      `ahead_days` Tagen beginnen, werden weggelassen.
    """
    if isinstance(xml, bytes):
        xml = xml.decode("utf-8-sig", errors="replace")
    root = ET.fromstring(xml.lstrip("\ufeff \r\n\t").encode("utf-8"))
    rx = re.compile(region, re.I) if region else None
    ex = re.compile(exclude, re.I) if exclude else None
    out = []
    for e in root.iter(ATOM + "entry"):
        title = clean(e.findtext(ATOM + "title"))
        text = clean(e.findtext(ATOM + "content"))
        if not text:
            continue
        where = _DIRECTION_RE.sub(" ", text)
        if ex:
            where = ex.sub(" ", where)
        if rx and not rx.search(where):
            continue
        ds = _dates(text)
        if today and ds:
            start, end = ds[0], ds[-1]
            if len(ds) > 1 and end < today:
                continue
            if len(ds) == 1 and re.search(r"\bbis\b", text[:text.find(str(ds[0].year))]) and ds[0] < today:
                continue
            if start > today + timedelta(days=ahead_days) and len(ds) > 1:
                continue
        upd = e.findtext(ATOM + "updated")
        out.append({"section": section, "title": title, "text": text,
                    "author": clean(e.findtext(f"{ATOM}author/{ATOM}name")) or None,
                    "updated": upd, "id": clean(e.findtext(ATOM + "id"))})
    return out


def fetch_traffic(fetch, cfg: dict, today: date) -> dict:
    """Stadt Villach (Webseite) + EVIS-Feeds. Ein Ausfall einer Quelle stoppt die anderen nicht."""
    out = {"stand": None, "items": [], "source_url": cfg["url"], "sources": [], "errors": []}
    try:
        city = parse_traffic(fetch.text(cfg["url"]))
        out["stand"] = city["stand"]
        for it in city["items"]:
            out["items"].append({**it, "origin": "Stadt Villach"})
        out["sources"].append({"name": "Stadt Villach", "url": cfg["url"]})
    except Exception as e:
        out["errors"].append(f"Stadt Villach: {e}")
    seen = set()
    for f in cfg.get("evis", []):
        try:
            items = parse_evis(fetch.text(f["url"]), f["section"], cfg.get("region"),
                               cfg.get("exclude"), today, cfg.get("ahead_days", 14))
        except Exception as e:
            out["errors"].append(f"{f['name']}: {e}")
            continue
        for it in items:
            key = re.sub(r"\W+", "", it["text"].lower())[:120]
            if key in seen or it["id"] in seen:
                continue
            seen.update({key, it["id"]})
            out["items"].append({**it, "origin": it.get("author") or f["name"]})
        out["sources"].append({"name": f["name"], "url": f.get("home", "https://evis.asfinag.at")})
    order = {s: i for i, s in enumerate(cfg.get("section_order", []))}
    out["items"].sort(key=lambda x: order.get(x["section"], 50))  # stabil: innerhalb der Rubrik Feed-Reihenfolge
    return out


# --------------------------------------------------------------------------- Nachrichten (RSS)

_TAG_RE = re.compile(r"<[^>]+>")
_TEASER_STRIP = re.compile(r"^(?:Aktuelle(?:s| Meldungen)?\s*)?(?:Presseaussendung der Polizei Kärnten\s*)?", re.I)


def _teaser(html: str | None, n: int = 200) -> str | None:
    if not html:
        return None
    t = _TEASER_STRIP.sub("", re.sub(r"\s+", " ", unescape(_TAG_RE.sub(" ", unescape(html)))).strip()).strip()
    if not t:
        return None
    if len(t) > n:
        t = t[:n].rsplit(" ", 1)[0].rstrip(",;:–-") + " …"
    return t


def _item_date(it) -> str | None:
    pub = it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date")
    if pub:
        try:
            return parsedate_to_datetime(pub).astimezone(TZ).isoformat()
        except Exception:
            try:
                return datetime.fromisoformat(pub.strip()).astimezone(TZ).isoformat()
            except Exception:
                pass
    d = clean(it.findtext("date"))  # Stadt Villach: <date>13.12.2026</date>
    m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})$", d or "")
    if m:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()  # nur Tag, ohne Uhrzeit
    return None


def parse_rss(xml, source: str, keyword: str | None = None, exclude: str | None = None,
              link: str | None = None, title_only: bool = False, publisher: bool = False,
              teaser: bool = True) -> list[dict]:
    """RSS 2.0 -> Liste von Schlagzeilen.

    keyword: Regex, der im Titel/Text vorkommen muss (Ortsfilter).
    exclude: Regex für Stellen, die NICHT als Treffer zählen (z. B. „ins LKH Villach“,
             „von Villach kommend“) – werden vor der keyword-Suche entfernt.
    link:    Ersatzlink, wenn ein Eintrag keinen eigenen Link hat (Polizei-Feed).
    publisher: Presseverleger (§ 76f UrhG). Kurztext NUR aus dem <description>-Feld, das der
             Verlag selbst in seinem RSS-Feed verbreitet – nie aus dem Volltext (content:encoded)
             und nie von der Artikelseite. Liefert der Verlag keinen Kurztext, bleibt er leer.
    teaser:  False = gar keinen Kurztext zeigen.
    """
    if isinstance(xml, bytes):
        xml = xml.decode("utf-8-sig", errors="replace")
    xml = xml.lstrip("\ufeff \r\n\t")
    root = ET.fromstring(xml.encode("utf-8"))
    rx = re.compile(keyword, re.I) if keyword else None
    ex = re.compile(exclude, re.I) if exclude else None
    out = []
    for it in root.iter("item"):
        title = re.sub(r"\s+", " ", unescape(it.findtext("title") or "")).strip()
        raw_desc = it.findtext("description") or ""
        if not raw_desc.strip() and not publisher:
            raw_desc = it.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or ""
        desc = clean(unescape(_TAG_RE.sub(" ", unescape(raw_desc))))
        if not title:
            continue
        if rx:
            hay = title if title_only else f"{title} {desc} " + " ".join(clean(c.text) for c in it.findall("category"))
            if ex:
                hay = ex.sub(" ", hay)
            if not rx.search(hay):
                continue
        url = clean(it.findtext("link")) or link
        if not url:
            continue
        out.append({"title": title, "url": url, "date": _item_date(it), "source": source,
                    "teaser": _teaser(raw_desc) if teaser else None})
    return out


def _norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9äöüß]+", "", t.lower())[:60]


def fetch_news(fetch, cfg: dict, today: date) -> dict:
    """Alle Feeds holen, filtern, doppelte Meldungen (gleicher Link/Titel) entfernen."""
    region = cfg.get("region")
    exclude = cfg.get("exclude")
    skip = re.compile(cfg["skip_titles"], re.I) if cfg.get("skip_titles") else None
    items, errors, seen = [], [], set()
    max_age = cfg.get("max_age_days", 7)
    cutoff = (datetime.combine(today, datetime.min.time(), TZ) - timedelta(days=max_age)).isoformat()
    for f in cfg["feeds"]:
        kw = f.get("keyword")
        if kw == "region":
            kw = region
        try:
            got = parse_rss(fetch.text(f["url"]), f["name"], kw, f.get("exclude", exclude if kw else None),
                            f.get("link"), f.get("title_only", False), f.get("publisher", False),
                            f.get("teaser", True))
        except Exception as e:
            errors.append(f"{f['name']}: {e}")
            continue
        if skip:
            got = [g for g in got if not skip.search(g["title"])]
        for it in got[: f.get("max", cfg.get("per_feed", 10))]:
            if it["date"] and it["date"] < cutoff:
                continue
            key = _norm_title(it["title"])
            ukey = None if it["url"] == f.get("link") else it["url"]   # Ersatzlink ist nicht eindeutig
            if key in seen or (ukey and ukey in seen):
                continue
            seen.update({key, ukey} - {None})
            items.append(it)
    items.sort(key=lambda x: x["date"] or "", reverse=True)
    return {"items": items[: cfg.get("limit", 40)],
            "sources": [{"name": f["name"], "url": f.get("home", f["url"])} for f in cfg["feeds"]],
            "errors": errors}


# --------------------------------------------------------------------------- YouTube (Drau G'schichten)

def parse_youtube(xml: str) -> list[dict]:
    """Öffentlicher Video-Feed eines Kanals (letzte 15 Videos/Shorts)."""
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
          "media": "http://search.yahoo.com/mrss/"}
    root = ET.fromstring(xml.encode("utf-8"))
    out = []
    for e in root.findall("a:entry", ns):
        vid = e.findtext("yt:videoId", namespaces=ns)
        link = e.find("a:link[@rel='alternate']", ns)
        title = clean(re.sub(r"(\s#[\wÄÖÜäöüß]+)+\s*$", "", e.findtext("a:title", default="", namespaces=ns)))
        title = re.sub(r"#(\w)", r"\1", title)                        # "#Stadtpfarrturm" -> "Stadtpfarrturm"
        desc = e.findtext("media:group/media:description", default="", namespaces=ns)
        first = clean(desc.strip().split("\n")[0]) if desc else ""
        if first.startswith("#") or len(first) < 15:
            first = ""
        m = re.match(r"(.{20,170}?(?<!\d)[.!?])(\s|$)", first)  # "am 30." ist kein Satzende
        out.append({
            "title": title,
            "teaser": m.group(1) if m else first[:170],
            "url": link.get("href") if link is not None else f"https://www.youtube.com/watch?v={vid}",
            "date": e.findtext("a:published", namespaces=ns),
            "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "platform": "YouTube",
        })
    return out


def fetch_youtube(fetch, cfg: dict, today: date) -> list[dict]:
    if not cfg.get("channel_id"):
        return []
    return parse_youtube(fetch.text(f"https://www.youtube.com/feeds/videos.xml?channel_id={cfg['channel_id']}"))
