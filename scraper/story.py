"""Story-Bild „Mittag in Villach“ (1080×1920) aus menus.json – zum Posten auf Instagram.

Ergebnis: site/data/story.png und site/data/story.json (Bildtext + gewählte Lokale).
Wird nur an Tagen mit Menüs von heute erzeugt; die Auswahl wechselt täglich, damit nicht
immer dieselben Lokale vorne stehen (Favoriten aus der Konfiguration kommen bevorzugt dran).
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

W, H = 1080, 1920
BG, CARD, GOLD, CREAM, MUTED = (17, 17, 17), (30, 28, 25), (244, 194, 13), (243, 235, 221), (164, 155, 139)
STARTER = re.compile(r"suppe|salat|vorspeise|dessert|nachspeise|strudel$|^tagessuppe", re.I)
WD = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONTHS = ["Jänner", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/Library/Fonts"]


def _font(bold: bool, size: int):
    from PIL import ImageFont

    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in FONT_DIRS:
        p = Path(d) / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size=size)


def main_dish(r: dict) -> dict | None:
    """Das „Hauptgericht“ eines Lokals: erstes Gericht, das keine Suppe/Vorspeise ist."""
    dishes = r.get("dishes") or []
    for d in dishes:
        text = " ".join(d.get("lines") or [])
        if not STARTER.search((d.get("label") or "") + " " + (d.get("lines") or [""])[0]) and len(text) > 3:
            return d
    return dishes[0] if dishes else None


def pick(restaurants: list[dict], today: date, n: int = 5) -> list[tuple[dict, dict]]:
    cands = []
    for r in restaurants:
        if r.get("status") != "menu":
            continue
        d = main_dish(r)
        if d:
            cands.append((r, d))
    # täglich andere Reihenfolge, aber reproduzierbar (gleiches Bild bei mehreren Läufen am Tag)
    cands.sort(key=lambda x: hashlib.md5(f"{today}{x[0]['name']}".encode()).hexdigest())
    with_price = [c for c in cands if c[1].get("price") or c[0].get("menu_price")]
    rest = [c for c in cands if c not in with_price]
    return (with_price + rest)[:n]


def _wrap(draw, text: str, font, width: int, max_lines: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if draw.textlength(t, font=font) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
            if len(lines) == max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and " ".join(lines) != " ".join(words):
        while lines[-1] and draw.textlength(lines[-1] + " …", font=font) > width:
            lines[-1] = lines[-1].rsplit(" ", 1)[0] if " " in lines[-1] else lines[-1][:-1]
        lines[-1] += " …"
    return lines


def render(items: list[tuple[dict, dict]], today: date, total: int, site: str) -> "Image":
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (W, H), BG)
    dr = ImageDraw.Draw(img)
    f_kicker, f_title, f_date = _font(True, 34), _font(True, 92), _font(False, 40)
    f_name, f_dish, f_price, f_foot = _font(True, 40), _font(False, 34), _font(True, 34), _font(False, 32)

    x0 = 70  # oben/unten je ca. 250 px frei lassen: dort liegen Instagrams Profilzeile und Antwortfeld
    dr.text((x0, 240), "VI KOMPAKT", font=f_kicker, fill=GOLD)
    dr.text((x0, 290), "Mittag in Villach", font=f_title, fill=CREAM)
    dr.text((x0, 410), f"{WD[today.weekday()]}, {today.day}. {MONTHS[today.month - 1]}", font=f_date, fill=MUTED)

    y = 500
    card_w = W - 2 * x0
    shown = 0
    for r, d in items:
        price = d.get("price") or r.get("menu_price") or ""
        name_lines = _wrap(dr, r["name"], f_name, card_w - 60 - (dr.textlength(price, font=f_price) + 30 if price else 0), 1)
        dish_text = " – ".join(d.get("lines") or [])[:160]
        dish_lines = _wrap(dr, dish_text, f_dish, card_w - 60, 2)
        h = 40 + 50 + len(dish_lines) * 44 + 30
        if y + h > H - 390:
            break
        dr.rounded_rectangle((x0, y, x0 + card_w, y + h), radius=28, fill=CARD)
        dr.rectangle((x0, y + 26, x0 + 8, y + h - 26), fill=GOLD)
        dr.text((x0 + 36, y + 32), name_lines[0], font=f_name, fill=GOLD)
        if price:
            dr.text((x0 + card_w - 30 - dr.textlength(price, font=f_price), y + 36), price, font=f_price, fill=CREAM)
        for i, line in enumerate(dish_lines):
            dr.text((x0 + 36, y + 92 + i * 44), line, font=f_dish, fill=CREAM)
        y += h + 26
        shown += 1

    more = total - shown
    foot = f"+ {more} weitere Lokale" if more > 0 else "Alle Menüs auf einen Blick"
    dr.text((x0, H - 360), foot, font=f_name, fill=CREAM)
    dr.text((x0, H - 300), site, font=f_foot, fill=GOLD)
    return img


def make_story(data_dir: Path, today: date, site: str = "buergermedia.github.io/villach-kompakt") -> bool:
    menus = json.loads((data_dir / "menus.json").read_text(encoding="utf-8"))
    if menus.get("date") != today.isoformat():
        return False
    rs = menus.get("restaurants") or []
    total = sum(1 for r in rs if r.get("status") == "menu")
    items = pick(rs, today)
    if len(items) < 3:
        return False
    render(items, today, total, site).save(data_dir / "story.png", optimize=False)
    names = [r["name"] for r, _ in items]
    caption = (f"🍽️ Mittag in Villach – {WD[today.weekday()]}, {today.day}. {MONTHS[today.month - 1]}\n\n"
               + "\n".join(f"• {r['name']}: {' '.join(d['lines'])[:70]}" for r, d in items)
               + f"\n\nAlle {total} Menüs von heute: {site}\n#villach #mittagsmenü #mittagessen #kärnten")
    (data_dir / "story.json").write_text(json.dumps({"date": today.isoformat(), "restaurants": names,
                                                      "caption": caption}, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    return True
