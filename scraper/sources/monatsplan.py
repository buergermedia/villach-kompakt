"""Monatsplan als Bild (Landfleischerei Fruhmann, „SB-Mittagsteller“): mehrere Wochen nebeneinander, je Woche ein
grüner Balken „WOCHE: 28.12. - 02.01“, darunter sechs Zeilen Mo–Sa mit Gericht links und Preis rechts.

Gelesen wird nur der gesuchte Tag, und zwar getrennt nach Tageskürzel, Gericht und Preis – das ist deutlich
genauer als die ganze Seite auf einmal. Passt etwas nicht zusammen (Woche, Zahl der Zeilen, Wochentag), gibt es
kein Menü statt eines falschen.
"""
from __future__ import annotations

import io
import os
import re
import tempfile
from datetime import date, timedelta
from functools import lru_cache

DAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"]


def _tesseract(im, psm: int, *extra: str) -> str:
    from sources.menus import _run

    with tempfile.TemporaryDirectory() as d:
        im.save(os.path.join(d, "a.png"))
        fmt = [e for e in extra if e == "tsv"]
        opt = [e for e in extra if e != "tsv"]
        _run(["tesseract", os.path.join(d, "a.png"), os.path.join(d, "o"), "-l", "deu", "--psm", str(psm), *opt, *fmt])
        with open(os.path.join(d, "o.tsv" if fmt else "o.txt"), encoding="utf-8") as fh:
            return fh.read()


def _prep(im, box, scale: int, low: int = 70, high: int = 170):
    """Ausschnitt vergrößern, Kontrast anheben, weißer Rand (Tesseract braucht Luft um den Text)."""
    from PIL import Image, ImageOps

    c = im.crop(tuple(int(v) for v in box))
    c = c.resize((c.width * scale, c.height * scale), Image.LANCZOS)
    c = c.point(lambda v: 0 if v < low else 255 if v > high else int((v - low) * 255 / (high - low)))
    return ImageOps.expand(c, 10 * scale, 255)


def _is_green(px) -> bool:
    r, g, b = px
    return g < 110 and g > r + 12 and g >= b


@lru_cache(maxsize=4)
def _bars(data: bytes) -> list[tuple[int, int, int, int]]:
    """Die grünen Wochenbalken (links, oben, rechts, unten), gefunden über das Wort „WOCHE“."""
    from PIL import Image, ImageOps

    im = Image.open(io.BytesIO(data)).convert("RGB")
    g = ImageOps.grayscale(im)
    s = max(1, round(2550 / im.width))
    out = []
    for psm in (6, 11):
        if len(out) >= 4:       # ein Monat hat vier bis fünf Wochen
            break
        for l in _tesseract(g.resize((g.width * s, g.height * s), Image.LANCZOS), psm, "tsv").split("\n"):
            f = l.split("\t")
            if len(f) < 12 or not re.match(r"WOCHE", f[11].strip(), re.I):
                continue
            x, y, h = int(f[6]) // s, int(f[7]) // s, int(f[9]) // s
            yy = max(0, y - max(4, h // 3))
            if not _is_green(im.getpixel((x, yy))):
                continue
            left = right = x
            while left > 0 and _is_green(im.getpixel((left - 1, yy))):
                left -= 1
            while right < im.width - 1 and _is_green(im.getpixel((right + 1, yy))):
                right += 1
            top = bottom = yy
            probe = max(left + 2, x - 4)
            while top > 0 and _is_green(im.getpixel((probe, top - 1))):
                top -= 1
            while bottom < im.height - 1 and _is_green(im.getpixel((probe, bottom + 1))):
                bottom += 1
            if right - left > 0.15 * im.width and not any(abs(left - o[0]) < 15 and abs(top - o[1]) < 15 for o in out):
                out.append((left, top, right, bottom))
    return out


def _monday(text: str, today: date) -> date | None:
    """Wochenbeginn aus „30.11. - 05.12“. Zählt nur, wenn Beginn ein Montag bzw. Ende ein Samstag ist (Lesefehler)."""
    dates = []
    for d, m in re.findall(r"(\d{1,2})\s*[.,]\s*(\d{1,2})", text)[:2]:
        opts = []
        for y in (today.year - 1, today.year, today.year + 1):
            try:
                opts.append(date(y, int(m), int(d)))
            except ValueError:
                pass
        dates.append(min(opts, key=lambda x: abs((x - today).days)) if opts else None)
    votes = []
    if dates and dates[0] and dates[0].weekday() == 0:
        votes.append(dates[0])
    if len(dates) > 1 and dates[1] and dates[1].weekday() == 5:
        votes.append(dates[1] - timedelta(days=5))
    return votes[0] if votes and len(set(votes)) == 1 else None


def _blocks(dark, box, gap: int) -> list[tuple[int, int]]:
    """Textblöcke untereinander: Zeilen mit dunklen Punkten, getrennt durch mindestens gap leere Zeilen."""
    c = dark.crop(tuple(int(v) for v in box)).point(lambda v: 1 if v < 110 else 0)
    w, px = c.width, c.tobytes()
    ink = [sum(px[y * w:(y + 1) * w]) >= 2 for y in range(c.height)]
    out, start, last = [], None, None
    for y, on in enumerate(ink):
        if not on:
            continue
        if start is None:
            start = y
        elif y - last > gap:
            out.append((start, last)); start = y
        last = y
    if start is not None:
        out.append((start, last))
    return [(int(box[1]) + a, int(box[1]) + b) for a, b in out if b - a >= 4]


def _tidy(l: str) -> str:
    l = l.replace("£", "&").replace("ı", "t").replace("|", " ").replace("fß", "ß")
    l = re.sub(r"\s(?:S|8|€|E)\s(?=[A-ZÄÖÜ])", " & ", l)
    l = re.sub(r"(?<=[a-zäöüß])\. (?=[A-ZÄÖÜ])", ", ", l)
    l = re.sub(r"\s+", " ", l).strip(" .,;:'\"`´“”‘’*_~=<>«»^/\\-")
    return l


def month_plan_lines(data: bytes, day: date) -> list[str]:
    """Zeilen für parse_weekly: [„Mittwoch 30.12.2026“, Gericht, Beilage + Preis]. Leer, wenn die Woche nicht im Plan steht."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps

    if day.weekday() > 5:
        return []
    im = Image.open(io.BytesIO(data)).convert("RGB")
    r, g, b = im.split()
    dark = ImageChops.lighter(r, ImageChops.lighter(g, b))      # nur schwarze Schrift bleibt dunkel (kein Rot/Gelb)
    # gelber Aufkleber „Kärntner Küchen Schmankerl“: samt Beschriftung weiß übermalen
    yellow = ImageChops.multiply(ImageChops.multiply(r.point(lambda v: 255 if v > 200 else 0), g.point(lambda v: 255 if v > 150 else 0)),
                                 b.point(lambda v: 255 if v < 110 else 0))
    dark = ImageChops.lighter(dark, yellow.filter(ImageFilter.MaxFilter(5)))
    want = day - timedelta(days=day.weekday())
    bars = _bars(data)
    if not bars:
        raise ValueError("Monatsplan: keine Wochenbalken gefunden – Aufbau geändert?")
    white = ImageOps.invert(ImageChops.darker(r, ImageChops.darker(g, b)))
    for left, top, right, bottom in bars:
        if _monday(_tesseract(_prep(white, (left + 2, top + 2, right - 2, bottom - 2), 4, 60, 150), 7), day) != want:
            continue
        w = right - left
        below = [t for l, t, rr, _ in bars if t > bottom and l < right - w / 2 and rr > left + w / 2]
        end = min(below) if below else im.height
        cols = {"day": (0, 0.12), "text": (0.125, 0.735), "price": (0.735, 1.0)}
        x = {k: (left + a * w, left + z * w) for k, (a, z) in cols.items()}
        blocks = _blocks(dark, (x["text"][0], bottom + 3, x["text"][1], end - 2), gap=max(8, round(0.0095 * im.height)))[:6]
        if len(blocks) != 6:
            raise ValueError(f"Monatsplan: {len(blocks)} statt 6 Tage erkannt")
        y0, y1 = blocks[day.weekday()]
        mid = (y0 + y1) / 2
        tag = re.sub(r"[^A-Za-z]", "", _tesseract(_prep(dark, (x["day"][0], mid - 11, x["day"][1], mid + 11), 5), 7))[:2].title()
        if tag in {d[:2] for d in DAYS} and tag != DAYS[day.weekday()][:2]:
            raise ValueError(f"Monatsplan: Zeile gehört zu {tag}, gesucht {DAYS[day.weekday()]}")
        text = _tesseract(_prep(dark, (x["text"][0], y0 - 3, x["text"][1], y1 + 4), 4), 6)
        lines = [t for t in (_tidy(l) for l in text.split("\n")) if len(re.findall(r"[A-Za-zÄÖÜäöüß]", t)) >= 3]
        if not lines:
            raise ValueError("Monatsplan: Gericht nicht lesbar")
        m = re.search(r"(\d{1,2})\s*[.,]\s*(\d{2})\b", _tesseract(_prep(ImageChops.darker(g, b), (x["price"][0], mid - 13, x["price"][1], mid + 13), 4, 90, 190), 7))
        rest = " ".join(lines[1:])
        out = [f"{DAYS[day.weekday()]} {day:%d.%m.%Y}", lines[0]] + ([rest] if rest else [])
        if m:
            out[-1] += f" € {m.group(1)},{m.group(2)}"
        return out
    return []
