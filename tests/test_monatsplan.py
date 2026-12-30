"""Monatsplan als Bild (Fleischerei Fruhmann). Das Testbild wird gezeichnet, Aufbau wie im Original."""
import io
import json
import shutil
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))
from sources import menus, monatsplan  # noqa: E402

FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
WEEKS = [(35, 343, "30.11. - 05.12"), (300, 343, "07.12. - 12.12"), (567, 343, "14.12. - 19.12"), (35, 743, "21.12. - 26.12"), (300, 743, "28.12. - 02.01")]
FOOD = [("Schweinsbraten", "mit Knödel & Saft"), ("Faschierte Laibchen", "mit Erdäpfelpüree"), ("Wokpfanne", "mit Gemüse und Reis"),
        ("Cordon Bleu", "mit Reis"), ("Feiertag", ""), ("Rindfleisch gekocht", "mit Rösterdäpfel")]


def plan(days=6, swap=False) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    f = lambda n: ImageFont.truetype(str(FONT), n)  # noqa: E731
    im = Image.new("RGB", (849, 1200), (243, 240, 235))
    d = ImageDraw.Draw(im)
    for x, y, t in WEEKS:
        d.rectangle((x, y, x + 258, y + 50), fill=(28, 58, 42))
        d.text((x + 7, y + 17), "WOCHE: " + t, fill="white", font=f(15))
        for i, (a, b) in enumerate(FOOD[:days]):
            yy = y + 68 + i * 54
            tag = ["Mo", "Di", "Mi", "Do", "Fr", "Sa"][5 - i if swap else i]
            d.text((x + 10, yy + 7), tag, fill=(25, 25, 25), font=f(11))
            d.text((x + 41, yy), a, fill=(25, 25, 25), font=f(12))
            if b:
                d.text((x + 41, yy + 15), b, fill=(25, 25, 25), font=f(10))
                d.text((x + 196, yy + 5), "€ 9,40", fill=(165, 30, 40), font=f(14))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def test_wochenbeginn_aus_balken():
    m = lambda t: monatsplan._monday(t, date(2026, 12, 30))  # noqa: E731
    assert m("WOCHE: 28.12. - 02.01") == date(2026, 12, 28)
    assert m("WOCHE: 30.1. - 05.12") == date(2026, 11, 30)       # Beginn verlesen, das Ende stimmt
    assert m("WOCHE: 4.12. - 9.12") is None                      # nichts passt: lieber kein Menü
    assert m("WOCHE: 28.12. - 19.12") is None                    # widersprüchlich


@pytest.mark.skipif(not (shutil.which("tesseract") and FONT.exists()), reason="tesseract oder Schrift fehlt")
def test_monatsplan_lesen():
    cfg = next(c for c in json.loads((ROOT / "scraper" / "config.json").read_text(encoding="utf-8"))["menus"] if c["id"] == "fruhmann")
    pics = {"/wp-content/uploads/2026/11/Mittagsteller_12_2026.png": plan()}

    class F:
        def text(self, url):
            return ('<a href="https://www.fruhmann.at/wp-content/uploads/2020/09/sb_mittagsteller_1120-1024x683.jpg">x</a>'
                    '<a href="https://www.fruhmann.at/wp-content/uploads/2026/11/Mittagsteller_12_2026.png#9320">Plan</a>')

        def bytes(self, url):
            return pics[url.replace("https://www.fruhmann.at", "")]
    r = menus.fetch_weekly(F(), cfg, date(2026, 12, 30))[0]
    assert r["status"] == "menu" and r["ocr"] is True
    assert r["dishes"][0]["lines"][0] == "Wokpfanne" and r["dishes"][0]["price"] == "9,40 €"
    assert menus.fetch_weekly(F(), cfg, date(2027, 1, 1))[0]["status"] == "ruhetag"      # Feiertag
    assert menus.fetch_weekly(F(), cfg, date(2027, 1, 4)) == []                          # Woche nicht im Plan
    with pytest.raises(ValueError, match="statt 6"):
        monatsplan.month_plan_lines(plan(days=5), date(2026, 12, 30))
    with pytest.raises(ValueError, match="gehört zu"):
        monatsplan.month_plan_lines(plan(swap=True), date(2026, 12, 31))
