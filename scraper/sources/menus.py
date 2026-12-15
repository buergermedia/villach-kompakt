"""Mittagsmenü-Quellen.

Jede Quelle liefert eine Liste von Lokalen im einheitlichen Format:
{
  "name", "address", "town", "lat", "lon", "source", "source_url",
  "status": "menu" | "ruhetag",
  "dishes": [{"lines": [...], "price": "9,40 €" | None, "label": "Hauptspeise" | None}],
  "menu_price": "10,90 €" | None
}
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from core import PRICE_RE, blocks_from_lines, clean, find_price, html_lines, strip_price

MONTHS = {m: i for i, m in enumerate(
    ["januar", "februar", "märz", "april", "mai", "juni", "juli", "august",
     "september", "oktober", "november", "dezember"], start=1)}
MONTHS["jänner"] = 1


LABELS = (r"vorspeise|hauptgang|hauptspeise|nachspeise|dessert|suppe|salat|suppe oder salat|vegetarisch|"
          r"vegan|veggie|vegiteller|tagesteller|klassisch|menü \d|menu \d")
LABEL_RE = re.compile(rf"^({LABELS})\s*:?$", re.I)
INLINE_LABEL_RE = re.compile(rf"^({LABELS})\s*:\s+(.+)$", re.I)
ALLERGEN_LINE_RE = re.compile(r"^\(?[A-R](?:\s*[,/]\s*[A-R])*\)?$")
ALLERGEN_RE = re.compile(r"\s+[A-R](?:\s*,\s*[A-R])+\s*$|\s+[A-R]\s*$")


def _dishes_from_lines(lines: list[str]) -> list[dict]:
    dishes = []
    for block in blocks_from_lines(lines):
        # Blöcke an "Menü 1:" bzw. reinen Bezeichnungszeilen ("Hauptgang") in Gerichte aufteilen
        parts, cur, label, labels = [], [], None, []
        for l in block:
            l = re.sub(r"^(?:[•·\-–*]\s+|\d\.\s+)", "", l).strip()  # Aufzählungszeichen / "1."
            if not l or ALLERGEN_LINE_RE.match(l):
                continue
            if l.lower() == "oder":
                if cur:
                    parts.append(cur); labels.append(label); cur = []
                label = None
                continue
            m = INLINE_LABEL_RE.match(l)
            if m:
                if cur:
                    parts.append(cur); labels.append(label); cur = []
                label, l = m.group(1).capitalize(), m.group(2)
                cur.append(l)
                continue
            if LABEL_RE.match(l):
                if cur:
                    parts.append(cur); labels.append(label); cur = []
                label = l.rstrip(":").strip().capitalize()
                continue
            if re.match(r"^(menü|menu|tagesteller|teller|wahl)\s*\d*\s*[:.)]", l, re.I) and cur:
                parts.append(cur); labels.append(label); cur = []; label = None
            cur.append(l)
        if cur:
            parts.append(cur); labels.append(label)
        # Ein Preis beendet ein Gericht: folgen danach weitere Zeilen, beginnt ein neues
        split_parts, split_labels = [], []
        for p, lab in zip(parts, labels):
            cur = []
            for i, l in enumerate(p):
                # in PDFs umbrochene Zeilen ("… mit brauner Butter und" + "frischem Parmesan") verbinden
                prev = PRICE_RE.sub("", cur[-1]).rstrip() if cur else ""
                if cur and not find_price(cur[-1]) and re.search(r"[a-zäöüß]-$", prev):
                    cur[-1] = prev[:-1] + l  # Silbentrennung "Sauer-" + "kraut"
                elif cur and not find_price(cur[-1]) and re.search(r"(\bund|\bmit|,|&)$", prev):
                    cur[-1] = f"{prev} {l}"
                else:
                    cur.append(l)
                if find_price(cur[-1]) and i < len(p) - 1:
                    split_parts.append(cur); split_labels.append(lab); cur = []; lab = None
            if cur:
                split_parts.append(cur); split_labels.append(lab)
        parts, labels = split_parts, split_labels
        for p, lab in zip(parts, labels):
            price = None
            for l in p:
                price = find_price(l) or price
            text_lines = [ALLERGEN_RE.sub("", t).strip() for t in (strip_price(l) for l in p) if t]
            text_lines = [t for t in text_lines if t]
            if text_lines:
                dishes.append({"lines": text_lines, "price": price, "label": lab})
    return dishes


# --------------------------------------------------------------------------- Wochen-/Tageskarten der Lokale

WD = ["montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonntag"]
HEADER_RE = re.compile(
    r"^(?:mo|di|mi|do|fr|sa|so)?(" + "|".join(WD) + r")(?![a-zäöü])[\s,:(]*"
    r"(?:(\d{1,2})(?:\.\s*|\s+)(?:(\d{1,2})(?![\d,])\.?(?:\s*\d{2,4}(?![\d,]))?|([a-zäöü]+)))?\)?\s*[.:]?\s*(.*)$", re.I)
CLOSED_RE = re.compile(r"^[-–\s]*(ruhetag|geschlossen|(?:schönen\s+)?feiertag.*|betriebsurlaub.*|urlaub.*|kein mittagsmenü.*)[-–\s]*$", re.I)


def _unspace(l: str) -> str:
    """'M O N T A G' -> 'MONTAG', '1 6 , 9 0' -> '16,90' (gesperrte Schrift in PDFs)."""
    if re.fullmatch(r"(?:\S(?: |  ))+\S", l):
        return l.replace("  ", "\0").replace(" ", "").replace("\0", " ")
    return l


def _header(l: str):
    m = HEADER_RE.match(l)
    if not m or len(l) > 60:
        return None
    rest = re.sub(r"^[●•+\s]*(heute)?[●•+\s]*", "", m.group(5) or "", flags=re.I).strip()
    if rest and len(rest) > 40:  # ganze Sätze ("Montag bis Freitag geöffnet") sind keine Überschrift
        return None
    if re.match(r"^(bis|[-–])\s*(" + "|".join(WD) + r")", rest, re.I):  # Zeitraum "Montag, 7.12. bis Freitag, …"
        return None
    return WD.index(m.group(1).lower()), m.group(2), m.group(3), m.group(4), rest


def _week_ok(text: str, today: date) -> bool | None:
    """Prüft Wochen-Hinweise im Dokument. True/False, oder None wenn es keine gibt."""
    t = text.lower()
    m = re.search(r"(?<![a-z])kw[\s_-]*(\d{1,2}(?:\s*[_/+&,-]\s*\d{1,2})*)(?!\d)", t)
    if m:  # auch "KW 50/51" bzw. Dateiname "…_KW_50_51_…" (Plan für zwei Wochen)
        return today.isocalendar().week in [int(x) for x in re.findall(r"\d{1,2}", m.group(1))]
    m = re.search(r"(\d{1,2})[./ ](\d{1,2})[./ ](\d{2,4})\D{0,25}?(?:-|–|bis)\D{0,25}?(\d{1,2})[./ ](\d{1,2})[./ ](\d{2,4})", t)
    if m:
        y1, y2 = (int(m.group(3)), int(m.group(6)))
        y1, y2 = (y1 + 2000 if y1 < 100 else y1), (y2 + 2000 if y2 < 100 else y2)
        a = date(y1, int(m.group(2)), int(m.group(1)))
        b = date(y2, int(m.group(5)), int(m.group(4)))
        return a <= today <= b
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.\D{0,25}?(?:-|–|bis)\D{0,25}?(\d{1,2})\.(\d{1,2})\.(\d{4})", t)
    if m:  # "Montag, 07.12. bis Freitag, 11.12.2026"
        y = int(m.group(5))
        a = date(y if int(m.group(2)) <= int(m.group(4)) else y - 1, int(m.group(2)), int(m.group(1)))
        return a <= today <= date(y, int(m.group(4)), int(m.group(3)))
    m = re.search(r"vom\s*(\d{1,2})\.\s*(?:([a-zäöü]+)\s*)?bis\s*(\d{1,2})\.\s*([a-zäöü]+)\s*(\d{4})?", t)
    if m and MONTHS.get(m.group(4)):
        y = int(m.group(5) or today.year)
        b = date(y, MONTHS[m.group(4)], int(m.group(3)))
        a = date(y, MONTHS.get(m.group(2) or m.group(4)), int(m.group(1)))
        return a - timedelta(days=1) <= today <= b  # Montag vor einer Di–Fr-Woche zählt mit
    m = re.search(r"vom\s*(\d{1,2})\.(\d{1,2})\.(\d{2,4})", t)
    if m:
        y = int(m.group(3)); y = y + 2000 if y < 100 else y
        return date(y, int(m.group(2)), int(m.group(1))) == today
    return None


def parse_weekly(lines: list[str], today: date, cfg: dict, hint: str = "") -> dict:
    """Heutigen Abschnitt aus einer Wochenkarte holen. Ergebnis: {"status", "dishes", "menu_price", "reason"}."""
    # Leerzeilen aus dem HTML sind meist nur Layout; Gerichte trennen die Karten mit ***, ~~~ oder Bezeichnungen
    skip = re.compile(cfg["skip"], re.I) if cfg.get("skip") else None
    lines = [_unspace(l) for l in lines if l and not (skip and skip.search(l))]
    if cfg.get("short_days"):  # "Di 15.12." / OCR "Ds 15,12" -> "Dienstag 15.12." (Wochentag aus dem Datum)
        def _short(l: str) -> str:
            m = re.match(r"^[A-Za-z]{0,3}\.?\s*(\d{1,2})\s?[.,]\s?(\d{1,2})\.?(?=\s|$)(.*)$", l)
            if not m:
                return l
            try:
                d = date(today.year, int(m.group(2)), int(m.group(1)))
            except ValueError:  # unleserliche Überschrift ("Di 15.17"): beendet trotzdem den Tag davor
                return "§§" if len(l) < 14 else l
            if abs((d - today).days) > 180:  # Jahreswechsel
                d = d.replace(year=today.year + (1 if d < today else -1))
            return f"{WD[d.weekday()].capitalize()} {d.day}.{d.month}. {m.group(3).strip()}".strip()
        lines = [_short(l) for l in lines]
    stop = re.compile(cfg["stop"], re.I) if cfg.get("stop") else None
    full = "\n".join(lines)
    menu_price = None
    if cfg.get("menu_price"):
        m = re.search(cfg["menu_price"], full, re.I)
        menu_price = f"{m.group(1)} €" if m else None

    if cfg.get("mode") == "daily":
        ok = _week_ok(hint + "\n" + full, today)
        if ok is None:
            ok = _is_today("\n".join(lines[:12]), today)
        if ok is not True:
            return {"status": None, "reason": "Tageskarte ist nicht von heute"}
        body = []
        if cfg.get("drop_head") and "***" in lines:  # Titel und Datum vor dem ersten *** sind kein Gericht
            lines = lines[lines.index("***") + 1:]
        for l in lines:
            if stop and l and stop.search(l):
                break
            body.append(l)
        return {"status": "menu", "dishes": _dishes_from_lines(body), "menu_price": menu_price}

    # Abschnitt für heute suchen
    start, hdr = None, None
    for i, l in enumerate(lines):
        h = _header(l) if l else None
        if h and h[0] == today.weekday():
            start, hdr = i, h
            break
    if start is None:
        return {"status": None, "reason": "kein Eintrag für heute"}
    _, d, mo, mon_name, rest = hdr
    if d:  # Überschrift mit Datum -> muss heute sein
        month = int(mo) if mo else MONTHS.get((mon_name or "").lower())
        if int(d) != today.day or (month and month != today.month):
            return {"status": None, "reason": "Wochenkarte ist veraltet"}
    else:
        ok = _week_ok(hint + "\n" + full, today)
        if ok is False or (ok is None and not cfg.get("trust_weekday")):
            return {"status": None, "reason": "Woche der Karte nicht bestätigt"}
    body = [rest] if rest else []
    for l in lines[start + 1:]:
        if l and (_header(l) or l == "§§" or (stop and stop.search(l))):
            break
        body.append(l)
    text = " ".join(l for l in body if l)
    if not text or CLOSED_RE.match(text):
        return {"status": "ruhetag", "dishes": [{"lines": [text or "kein Menü"], "price": None, "label": None}],
                "menu_price": None}
    return {"status": "menu", "dishes": _dishes_from_lines(body), "menu_price": menu_price}


# --------------------------------------------------------------------------- Texterkennung (OCR)
# Notlösung für Karten, die nur als Foto/Scan vorliegen. Braucht die Programme tesseract (mit Sprache "deu")
# und pdftoppm (poppler-utils); der GitHub-Workflow installiert beide.

def _run(cmd: list[str]) -> None:
    import shutil
    import subprocess

    if not shutil.which(cmd[0]):
        raise RuntimeError(f"{cmd[0]} ist nicht installiert (für Texterkennung nötig)")
    subprocess.run(cmd, check=True, capture_output=True, timeout=180)


def _ocr_fix(text: str) -> list[str]:
    """Typische Lesefehler glätten und Zeilen ohne echten Inhalt (Rahmen, Krümel) verwerfen."""
    out = []
    for l in text.replace("\r", "").split("\n"):
        l = clean(l.replace("|", " ").replace("€", " € ").replace("—", "-").replace("–", "-"))
        l = re.sub(r"(?<=\d)[ ]?[,.][ ]?(?=\d{2}\b(?![.\d]))", ",", l)  # "9 . 90" -> "9,90", Datum "14.12." bleibt
        l = re.sub(r"\b(?:EUR|Eur|E)\s*(?=\d+,\d{2}\b)", "€ ", l)     # "E 9,90" -> "€ 9,90"
        l = re.sub(r"\s{2,}", " ", l).strip(" .:-_~*")
        if len(re.findall(r"[A-Za-zÄÖÜäöüß]", l)) >= 2 or re.search(r"\d+,\d{2}|\d{1,2}\.\d{1,2}\.", l):
            out.append(l)
        elif not l:
            out.append("")
    return out


def ocr_image_text(data: bytes, crop: list[float] | None = None, scale: float = 1) -> str:
    """crop = [links, oben, rechts, unten] als Anteile (0..1); scale vergrößert kleine Bilder."""
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "bild")
        with open(src, "wb") as fh:
            fh.write(data)
        if crop or scale != 1:
            from PIL import Image, ImageOps

            im = Image.open(src)
            if crop:
                w, h = im.size
                im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
            im = ImageOps.grayscale(im)
            if scale != 1:
                im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
            src = os.path.join(d, "bild.png")
            im.save(src)
        _run(["tesseract", src, os.path.join(d, "out"), "-l", "deu", "--psm", "4"])
        with open(os.path.join(d, "out.txt"), encoding="utf-8") as fh:
            return fh.read()


def ocr_pdf_text(data: bytes) -> str:
    import glob
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "karte.pdf")
        with open(src, "wb") as fh:
            fh.write(data)
        _run(["pdftoppm", "-r", "300", "-gray", "-png", "-l", "4", src, os.path.join(d, "s")])
        parts = []
        for png in sorted(glob.glob(os.path.join(d, "s*.png"))):
            with open(png, "rb") as fh:
                parts.append(ocr_image_text(fh.read()))
        return "\n".join(parts)


def _pdf_lines(data: bytes) -> tuple[list[str], bool]:
    """Text eines PDFs; enthält es keinen Text (Scan), wird per OCR gelesen. Ergebnis: (Zeilen, per_ocr)."""
    import io

    from pypdf import PdfReader

    text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    if len(re.sub(r"\s", "", text)) >= 40:
        return [clean(l) for l in text.replace("\r", "").split("\n")], False
    return _ocr_fix(ocr_pdf_text(data)), True


def _html_container_lines(html: str, selector: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript", "svg", "template"]):
        t.decompose()
    els = soup.select(selector)
    if not els:
        raise ValueError(f"Selektor {selector!r} nicht gefunden – Seite geändert?")
    el = min(els, key=lambda e: len(e.get_text()))  # bei verschachtelten Treffern den engsten nehmen
    return [l.replace("​", "").strip() for l in html_lines(el)]


# --------------------------------------------------------------------------- PDFs mit grafischem Layout
# Manche Karten sind gestaltete Plakate: Tageskürzel stehen links, die Gerichte daneben (teils in zwei
# Spalten "Menü 1 / Menü 2"). Der normale Textauszug wirft das durcheinander, deshalb wird hier nach
# Position gelesen (pdftotext aus poppler-utils) und daraus wieder eine lesbare Wochenkarte gebaut.

DAY_TOKENS = {"mo": 0, "di": 1, "mi": 2, "do": 3, "fr": 4, "sa": 5, "so": 6,
              **{w: i for i, w in enumerate(WD)}}
_DATE_TOKEN = re.compile(r"^\d{1,2}\.\d{1,2}\.\d{2,4}$")
_DESC_START = re.compile(r"^(mit|dazu|in|auf|vom|von|und|an|im|aus)\b")


def _pdf_words(data: bytes) -> list[dict]:
    """Seiten mit ihren Textzeilen und Wörtern samt Koordinaten."""
    import html as _html
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        src, out = os.path.join(d, "karte.pdf"), os.path.join(d, "karte.html")
        with open(src, "wb") as fh:
            fh.write(data)
        _run(["pdftotext", "-bbox-layout", src, out])
        with open(out, encoding="utf-8") as fh:
            doc = fh.read()
    pages = []
    for p in doc.split("<page ")[1:]:
        width = float(re.search(r'width="([\d.]+)"', p).group(1))
        lines = []
        for lm in re.finditer(r"<line [^>]*>(.*?)</line>", p, re.S):
            words = [{"t": _html.unescape(w.group(5)), "x0": float(w.group(1)), "y0": float(w.group(2)),
                      "x1": float(w.group(3)), "y1": float(w.group(4))}
                     for w in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">'
                                          r"([^<]*)</word>", lm.group(1))]
            if words:
                lines.append(words)
        pages.append({"width": width, "lines": lines})
    return pages


GRID_NOISE = {"veggie", "vegan", "*"}
_SMALL = {"mit", "und", "oder", "in", "im", "vom", "von", "aus", "auf", "an", "am", "der", "die", "das", "dem",
          "den", "des", "zu", "zum", "zur", "nach", "dazu", "a", "la", "al", "alla"}


def _fix_caps(t: str) -> str:
    """'WIENERSCHNITZEL VOM PREMIUM SCHWEINSKARREE' -> 'Wienerschnitzel vom Premium Schweinskarree'."""
    if sum(c.isupper() for c in t) < 0.7 * sum(c.isalpha() for c in t):
        return t
    src, words = t.split(), []
    for i, w in enumerate(src):
        lw = w.lower()
        nxt = src[i + 1].lower() if i + 1 < len(src) else None
        adjective = (i and src[i - 1].lower() in _SMALL and nxt and nxt.strip(",") not in _SMALL
                     and re.search(r"(en|er|es|em)$", lw))  # "mit GEBRATENEN Nudeln"
        if i and (lw.strip(",") in _SMALL or adjective):
            words.append(lw)
        else:
            words.append("-".join(p[:1].upper() + p[1:] for p in lw.split("-")))
    return " ".join(words)


def _grid_dish(lines: list[str]) -> list[str]:
    """Zeilen eines Gerichts: Name (fett, oft umbrochen) + Beschreibung ("mit …")."""
    name, desc = [], []
    for l in lines:
        (desc if desc or _DESC_START.match(l) else name).append(l)
    out = [" ".join(name)] if name else []
    if desc:
        out.append(" ".join(desc))
    return out


def pdf_grid_lines(data: bytes, today: date, cfg: dict) -> list[str]:
    """Wochenplakat nach Position lesen. cfg: grid_columns (1|2), grid_stop (Regex: ab hier nichts mehr)."""
    stop = re.compile(cfg["grid_stop"], re.I) if cfg.get("grid_stop") else None
    skip = re.compile(cfg.get("grid_skip", r"^(veggie|vegan|\*.*)$"), re.I)
    cols = int(cfg.get("grid_columns", 1))
    best, best_ok = None, None
    for page in _pdf_words(data):
        w = page["width"]
        labels, dates, rows, head = [], [], [], []
        stop_y = None
        for words in page["lines"]:
            txt = " ".join(x["t"] for x in words)
            ymid = sum((x["y0"] + x["y1"]) / 2 for x in words) / len(words)
            if stop and stop.search(txt) and (stop_y is None or ymid < stop_y):
                stop_y = ymid
            rest = []
            for x in words:
                tok = x["t"].lower().strip(":")  # "Mo." (in "Mo. – Fr. von 11 Uhr") ist kein Tageskürzel
                if x["t"] in GRID_NOISE:
                    continue
                if x["x1"] < w * 0.2 and tok in DAY_TOKENS:
                    labels.append({"day": DAY_TOKENS[tok], "top": x["y0"], "mid": (x["y0"] + x["y1"]) / 2})
                elif x["x1"] < w * 0.3 and _DATE_TOKEN.match(x["t"]):
                    dates.append({"t": x["t"], "mid": (x["y0"] + x["y1"]) / 2})
                else:
                    rest.append(x)
            if rest:
                rows.append({"words": rest, "y": sum((x["y0"] + x["y1"]) / 2 for x in rest) / len(rest)})
        if not labels:
            continue
        labels.sort(key=lambda l: l["top"])
        first = labels[0]["top"] - 6
        for r in rows:
            if r["y"] < first:
                head.append(" ".join(x["t"] for x in r["words"]))
        # "Gültig von 14. 12. bis 19. 12. 2026" -> "14.12. bis 19.12.2026" (für die Wochenprüfung)
        head = [re.sub(r"(\d{1,2})\.\s+(?=\d)", r"\1.", h) for h in head]
        out = list(head)
        for i, lab in enumerate(labels):
            lo = lab["top"] - 6
            hi = labels[i + 1]["top"] - 6 if i + 1 < len(labels) else (stop_y or 1e9)
            hi = min(hi, stop_y or 1e9)
            near = [d for d in dates if lo <= d["mid"] < hi]
            date_txt = min(near, key=lambda d: abs(d["mid"] - lab["mid"]))["t"] if near else ""
            out += ["", f"{WD[lab['day']].capitalize()} {date_txt}".strip()]
            for c in range(cols):
                parts = []
                for r in sorted(rows, key=lambda r: r["y"]):
                    if not lo <= r["y"] < hi:
                        continue
                    ws = [x for x in r["words"] if cols == 1 or ((x["x0"] < w * 0.53) == (c == 0))]
                    t = " ".join(x["t"] for x in ws).strip()
                    if t and not skip.match(t):
                        parts.append(_fix_caps(t) if cfg.get("fix_caps") else t)
                if not parts:
                    continue
                if cols > 1:
                    out.append("***")
                    dish = _grid_dish(parts)
                    out += [f"Menü {c + 1}: {dish[0]}", *dish[1:]]
                else:  # eine Spalte: jede Zeile ein Gericht, umbrochene Zeilen ("… MIT" + "…") zusammenfügen
                    merged = []
                    for t in parts:
                        if merged and (re.search(r"(\b(?:und|mit|in|an)|,|&)$", merged[-1], re.I)
                                       or len(t.split()) <= 2):  # "… GETROCKNETEN" + "TOMATEN"
                            merged[-1] += " " + t
                        else:
                            merged.append(t)
                    for t in merged:
                        out += ["***", t]
        ok = _week_ok("\n".join(head), today)
        if ok is True:
            return out
        if best is None or (best_ok is False and ok is None):
            best, best_ok = out, ok
    if best is None:
        raise ValueError("keine Tageskürzel im PDF gefunden – Layout geändert?")
    return best


def pdf_column_lines(data: bytes, cfg: dict) -> list[str]:
    """Zweispaltige Tageskarte: erst die linke, dann die rechte Spalte (pdftotext -layout)."""
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        src, out = os.path.join(d, "karte.pdf"), os.path.join(d, "karte.txt")
        with open(src, "wb") as fh:
            fh.write(data)
        _run(["pdftotext", "-layout", "-l", "1", src, out])
        with open(out, encoding="utf-8") as fh:
            text = fh.read()
    raw = [l.rstrip() for l in text.replace("\f", "\n").split("\n")]
    width = max((len(l) for l in raw), default=80)
    split = int(cfg.get("column_split", 0.45) * width)
    left, right, head = [], [], []
    started = False
    for l in raw:
        segs = [(m.start(), m.group(0).strip()) for m in re.finditer(r"\S+(?: {1,3}\S+)*", l)]
        if not segs:
            continue
        both = any(p < split for p, _ in segs) and any(p >= split for p, _ in segs)
        if both:
            started = True
        if not started:  # Kopf (Titel, Datum) steht mittig über beiden Spalten
            head.append(" ".join(s for _, s in segs))
            continue
        if cfg.get("stop") and re.search(cfg["stop"], l.strip(), re.I) and not both:
            break
        for p, s in segs:
            (left if p < split else right).append(s)
    return [clean(l) for l in head + ["***"] + left + ["***"] + right]


_LONG_DATE = re.compile(r"(\d{1,2})\.\s*(" + "|".join(MONTHS) + r")\s*(\d{4})", re.I)


def _is_today(text: str, today: date) -> bool | None:
    """Datum wie "Montag, 14. Dezember 2026" oder "14.12.2026" im Kopf einer Tageskarte."""
    m = _LONG_DATE.search(text)
    if m:
        return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))) == today
    m = re.search(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)", text)
    if m:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))) == today
    return None


def _find_link(page: str, base: str, pattern: str | None, label: str | None, what: str) -> str:
    """Link auf der Seite finden: über den Dateinamen (pattern) oder über die Beschriftung (label)."""
    import html as _html
    from urllib.parse import urljoin

    if label:
        for m in re.finditer(r"<a\b([^>]*)>(.*?)</a>", page, re.S | re.I):
            href = re.search(r'href="([^"]+)"', m.group(1))
            text = _html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)) + " " + m.group(1))
            if href and re.search(label, text, re.I):
                return urljoin(base, _html.unescape(href.group(1)))
    if pattern:
        m = re.search(r'href="([^"]*' + pattern + r'[^"]*)"', page, re.I)
        if m:
            return urljoin(base, m.group(1).replace("&amp;", "&"))
    raise ValueError(f"{what} nicht gefunden")


def _images_in(page: str, base: str, selector: str) -> list[str]:
    """Alle Bilder in einem Seitenbereich (z. B. Reiter "Wochenmenü")."""
    from urllib.parse import urljoin

    soup = BeautifulSoup(page, "lxml")
    els = soup.select(selector)
    if not els:
        raise ValueError(f"Bereich {selector!r} nicht gefunden – Seite geändert?")
    urls = []
    for el in els:
        for img in el.find_all("img"):
            src = img.get("data-src") or img.get("src")
            if src and not src.startswith("data:"):
                u = urljoin(base, src)
                if u not in urls:
                    urls.append(u)
    if not urls:
        raise ValueError("Bild der Karte nicht gefunden")
    return urls


def _read_pdf(data: bytes, cfg: dict, today: date) -> tuple[list[str], bool]:
    if cfg.get("pdf_layout") == "grid":
        return pdf_grid_lines(data, today, cfg), False
    if cfg.get("pdf_layout") == "columns":
        return pdf_column_lines(data, cfg), False
    return _pdf_lines(data)


def fetch_weekly(fetch, cfg: dict, today: date) -> list[dict]:
    """Eigene Website eines Lokals: Wochen- oder Tageskarte als HTML oder PDF.

    cfg: name, url, und genau eines von:
      selector   CSS-Selektor des Bereichs mit der Karte (HTML)
      pdf        true, wenn url direkt ein PDF ist
      pdf_link   Regex für den PDF-Link auf der Seite url (z. B. wechselnde Dateinamen)
      pdf_label  Regex für die Beschriftung des PDF-Links (wenn der Dateiname nichts verrät)
      image      true, wenn url direkt ein Bild der Karte ist (wird per Texterkennung gelesen)
      image_link Regex für das Bild der Karte auf der Seite url (Texterkennung)
      image_in   CSS-Selektor eines Bereichs, dessen Bilder die Karte sind (das zur Woche passende zählt)
    PDFs ohne Text (Scans) werden automatisch per Texterkennung gelesen.
    optional: mode ("weekly"|"daily"), stop (Regex fürs Ende eines Tages), menu_price (Regex mit Gruppe),
              trust_weekday (true = auch ohne Datum/KW-Angabe übernehmen), address, town,
              link (Seite, die verlinkt wird, wenn url direkt eine Datei ist),
              pdf_layout ("grid" = Plakat mit Tageskürzeln links, grid_columns 1|2, grid_stop;
                          "columns" = zweispaltige Tageskarte)
              extras_url (Seite mit zusätzlichen Tagesgerichten im „menucard“-Format, z. B. Augustin),
              extras_title (Überschrift dafür, Standard „Tagesempfehlungen“)
    """
    hint, ocr = cfg["url"], False
    if cfg.get("image_in"):
        page = fetch.text(cfg["url"])
        cands = []
        for u in _images_in(page, cfg["url"], cfg["image_in"])[:4]:
            ls = _ocr_fix(ocr_image_text(fetch.bytes(u)))
            ok = _week_ok("\n".join(ls), today)
            cands.append((ok, u, ls))
            if ok is True:
                break
        ok, hint, lines = next((c for c in cands if c[0] is True), None) or \
            next((c for c in cands if c[0] is None), cands[0])
        if ok is None and any(c[0] is False for c in cands):  # die anderen Bilder sind sicher alte Wochen
            cfg = {**cfg, "trust_weekday": True}
        ocr = True
    elif cfg.get("image") or cfg.get("image_link"):
        img_url = cfg["url"]
        if cfg.get("image_link"):
            page = fetch.text(cfg["url"])
            m = re.search(r'(?:src|href|data-src)="([^"]*' + cfg["image_link"] + r'[^"]*)"', page, re.I)
            if not m:
                raise ValueError("Bild der Karte nicht gefunden")
            from urllib.parse import urljoin

            img_url = urljoin(cfg["url"], m.group(1).replace("&amp;", "&"))
            hint = img_url
        lines = _ocr_fix(ocr_image_text(fetch.bytes(img_url), cfg.get("ocr_crop"), cfg.get("ocr_scale", 1)))
        ocr = True
    elif cfg.get("pdf_link") or cfg.get("pdf_label"):
        from urllib.parse import unquote

        pdf_url = _find_link(fetch.text(cfg["url"]), cfg["url"], cfg.get("pdf_link"), cfg.get("pdf_label"),
                             "PDF-Link")
        hint = unquote(pdf_url)
        lines, ocr = _read_pdf(fetch.bytes(pdf_url), cfg, today)
    elif cfg.get("pdf"):
        lines, ocr = _read_pdf(fetch.bytes(cfg["url"]), cfg, today)
    else:
        lines = _html_container_lines(fetch.text(cfg["url"]), cfg["selector"])
    res = parse_weekly(lines, today, cfg, hint)
    if not res.get("status"):
        print(f"  {cfg['name']}: {res.get('reason')}")
        if ocr or cfg.get("pdf_layout"):  # gelesener Text ins Protokoll, damit man Lesefehler sieht
            print("    | " + " / ".join(l for l in lines[:45] if l)[:1800])
        return []
    extras = None
    if cfg.get("extras_url"):            # zusätzliche Tagesgerichte neben dem Menü (eigene Seite)
        try:
            ex = parse_menucard_extras(fetch.text(cfg["extras_url"]), today)
            if ex:
                extras = {"title": cfg.get("extras_title", "Tagesempfehlungen"), "url": cfg["extras_url"], "dishes": ex}
        except Exception as e:  # Zusatz darf das Menü nie verhindern
            print(f"  {cfg['name']}: Zusatzkarte nicht lesbar ({e})")
    return [{
        "name": cfg["name"], "address": cfg.get("address"), "town": cfg.get("town", "Villach"),
        "lat": cfg.get("lat"), "lon": cfg.get("lon"), "status": res["status"],
        "dishes": res["dishes"], "menu_price": res.get("menu_price"),
        **({"extras": extras} if extras else {}),
        "source": cfg.get("source_label", "Website des Lokals"), "source_url": cfg.get("link", cfg["url"]),
        "website": cfg.get("website") or homepage(cfg["url"]),
        **({"ocr": True} if ocr else {}),
    }]


def parse_menucard_extras(html: str, today: date) -> list[dict] | None:
    """Zusatzkarte im Format „menucard“ (WordPress-Theme, z. B. Augustin „Tagesempfehlungen“).

    Gilt nur, wenn die Überschrift das heutige Datum nennt („… am 15.12.2026“). Kategorien
    („Aus dem Suppentopf“, „Vegetarisch“ …) werden zum Label der folgenden Gerichte.
    """
    soup = BeautifulSoup(html, "html.parser")
    items = soup.select(".menucard-list .menucard-item")
    if not items:
        return None
    dated, group, out = None, None, []
    for it in items:
        cls = it.get("class") or []
        title = clean((it.select_one(".title") or it).get_text(" "))
        if "category" in cls:
            m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", title)
            if m:
                dated = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                continue
            group = title or None
        elif "meal" in cls and title:
            desc = clean((it.select_one(".description") or BeautifulSoup("", "html.parser")).get_text(" "))
            price = find_price(clean((it.select_one(".prices") or BeautifulSoup("", "html.parser")).get_text(" ")))
            out.append({"label": group, "lines": [title, desc] if desc else [title], "price": price})
    if dated != today:
        return None                      # alte oder undatierte Karte nicht zeigen
    return out or None


def homepage(url: str | None) -> str | None:
    """https://www.lokal.at/speisen/mittag?x=1 -> https://www.lokal.at  (Tracking-Parameter weg)."""
    if not url:
        return None
    m = re.match(r"(https?://[^/?#]+)", url.strip())
    return m.group(1) if m else None


# --------------------------------------------------------------------------- mittag.at

def parse_mittag_overview(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for dl in soup.select("section#menus dl[id^=r-]"):
        slug = dl["id"][2:]
        dt = dl.find("dt")
        a = dt.find("a")
        geo = dt.find("span", attrs={"data-lat": True})
        town = None
        for sp in dt.find_all("span"):
            t = clean(sp.get_text())
            if t.startswith("·"):
                town = t.strip("· ").strip()
        menu_dd = next((dd for dd in dl.find_all("dd") if not set(dd.get("class", [])) & {"actions", "control", "rm"}), None)
        lines = html_lines(menu_dd) if menu_dd else []
        joined = " ".join(l for l in lines if l)
        status = "ruhetag" if re.fullmatch(r"(ruhetag|geschlossen|urlaub.*|betriebsurlaub.*)", joined.lower()) else "menu"
        truncated = joined.endswith("...") or bool(dl.select_one(".rm-link"))
        out.append({
            "slug": slug,
            "name": clean(a.get_text()) if a else slug,
            "lat": float(geo["data-lat"]) if geo else None,
            "lon": float(geo["data-lon"]) if geo else None,
            "town": town or "Villach",
            "status": status,
            "lines": lines,
            "truncated": truncated,
            "source": "mittag.at",
            "source_url": f"https://www.mittag.at/r/{slug}",
        })
    return out


def parse_mittag_detail(html: str, today: date) -> dict:
    """Vollständiges Tagesmenü + Adresse aus der Detailseite. Liefert lines=None, wenn das Datum nicht passt."""
    soup = BeautifulSoup(html, "lxml")
    res: dict = {"lines": None, "address": None, "website": None}
    web = soup.select_one("a.web[href], a[itemprop=url][href]")
    home = homepage(web["href"]) if web else None
    if home and "mittag.at" not in home:
        res["website"] = home
    adr = soup.select_one("address.adr")
    if adr:
        res["address"] = clean(" ".join(adr.get_text(" ").split()))
        res["address"] = res["address"].replace(" ,", ",")
    cur = soup.select_one("#current-menu .current-menu")
    d = soup.select_one("#current-menu p.menu-date")
    if cur and d:
        m = re.search(r"(\d{1,2})\.\s*([A-Za-zäöüÄÖÜ]+)", d.get_text())
        if m and MONTHS.get(m.group(2).lower()) == today.month and int(m.group(1)) == today.day:
            res["lines"] = html_lines(cur)
    return res


def fetch_mittag(fetch, cfg: dict, today: date) -> list[dict]:
    from core import VILLACH_CENTER, distance_km

    items = parse_mittag_overview(fetch.text(cfg["url"]))
    max_km = cfg.get("max_distance_km")
    out = []
    for it in items:
        if max_km and it["lat"] is not None and distance_km(VILLACH_CENTER, (it["lat"], it["lon"])) > max_km:
            continue
        if cfg.get("fetch_details", True) and it["status"] == "menu":
            try:
                det = parse_mittag_detail(fetch.text(it["source_url"]), today)
                it["address"] = det["address"]
                it["website"] = det.get("website")
                if det["lines"]:
                    it["lines"] = det["lines"]
            except Exception as e:  # Detailseite ist optional
                it["detail_error"] = str(e)
        it["dishes"] = _dishes_from_lines(it.pop("lines")) if it["status"] == "menu" else []
        it.pop("truncated", None)
        it.pop("slug", None)
        it.setdefault("address", None)
        it["menu_price"] = None
        out.append(it)
    return out


# --------------------------------------------------------------------------- villach.at Stadtmarketing

def parse_villach(html: str, today: date) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    h = soup.find("h5", string=re.compile(r"AUF DEN TISCH", re.I))
    if h:
        m = re.search(r"(\d{2})-(\d{2})-(\d{4})", h.get_text())
        if m and date(int(m.group(3)), int(m.group(2)), int(m.group(1))) != today:
            return []  # Seite zeigt einen anderen Tag
    out = []
    for item in soup.select("div.lunch-item"):
        cols = item.select(":scope > div")
        info = cols[1] if len(cols) > 1 else item
        name_el = info.find("strong")
        name = clean(name_el.get_text()) if name_el else "?"
        grey = info.select_one(".grey-VM")
        address = None
        if grey:
            first = grey.find("div")
            address = clean(first.get_text(" ")) if first else None
        link = info.find("a", href=re.compile(r"mittagsmenue/details"))
        dishes = []
        for row in item.select(".lunch-info-with-price"):
            li = row.select_one(".lunch-info")
            if not li:
                continue
            label_el = li.find("strong", recursive=False) or li.find("strong")
            label = clean(label_el.get_text()) if label_el else None
            if label_el:
                label_el.extract()
            lines = [l for l in html_lines(li) if l]
            if not lines:
                continue
            pr = row.select_one(".price")
            dishes.append({"lines": lines, "price": find_price(pr.get_text()) if pr else None, "label": label})
        mp = item.select_one(".MenuPrice")
        out.append({
            "name": name,
            "address": address,
            "town": "Villach",
            "lat": None, "lon": None,
            "status": "menu" if dishes else "ruhetag",
            "dishes": dishes,
            "menu_price": find_price(mp.get_text()) if mp else None,
            "source": "villach.at",
            "source_url": link["href"] if link else "https://villach.at/stadtmarketing/mittagsmenue",
        })
    return out


def fetch_villach(fetch, cfg: dict, today: date) -> list[dict]:
    return parse_villach(fetch.text(cfg["url"]), today)


# --------------------------------------------------------------------------- einzelnes Lokal per CSS-Selektor

def fetch_html_selector(fetch, cfg: dict, today: date) -> list[dict]:
    """Für Lokale mit eigener Website: Text aus einem CSS-Selektor lesen.

    cfg: {"name", "url", "selector", "address"?, "lat"?, "lon"?}
    """
    soup = BeautifulSoup(fetch.text(cfg["url"]), "lxml")
    el = soup.select_one(cfg["selector"])
    if not el:
        raise ValueError(f"Selektor {cfg['selector']!r} nicht gefunden")
    return [{
        "name": cfg["name"], "address": cfg.get("address"), "town": cfg.get("town", "Villach"),
        "lat": cfg.get("lat"), "lon": cfg.get("lon"), "status": "menu",
        "dishes": _dishes_from_lines(html_lines(el)), "menu_price": None,
        "source": cfg.get("source_label", "Website"), "source_url": cfg["url"],
        "website": cfg.get("website") or homepage(cfg["url"]),
    }]


ADAPTERS = {
    "mittag_at": fetch_mittag,
    "villach_stadtmarketing": fetch_villach,
    "html_selector": fetch_html_selector,
    "weekly": fetch_weekly,
}
