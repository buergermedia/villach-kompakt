"""Einheitliche Form der Gerichte (scraper/formatierung.py) mit echten Beispielen aus den Karten."""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))
from formatierung import formatiere  # noqa: E402
from sources import menus  # noqa: E402


def f(*dishes, menu_price=None):
    """Gericht = ([Zeilen], Preis, Label); Ergebnis = (Menüpreis, [(Label, Name, Beilagen, Preis)])."""
    r = {"status": "menu", "menu_price": menu_price, "dishes": [{"lines": d[0], "price": d[1] if len(d) > 1 else None, "label": d[2] if len(d) > 2 else None} for d in dishes]}
    x = formatiere(r)
    assert formatiere(x) == x, "mehrfaches Anwenden darf nichts ändern"
    return x["menu_price"], [(d["label"], d["lines"][0], " | ".join(d["lines"][1:]), d["price"]) for d in x["dishes"]]


def test_name_und_beilagen():
    assert f((["Kärntner Steinpilznudeln mit brauner Butter und frischem Parmesan"], "17,90 €"))[1] == [(None, "Kärntner Steinpilznudeln", "mit brauner Butter und frischem Parmesan", "17,90 €")]
    assert f((["Zanderfilet vom Grill auf Belugalinsen mit Wurzelgemüse", "und Rieslingschaum"],))[1][0][1:3] == ("Zanderfilet vom Grill", "auf Belugalinsen mit Wurzelgemüse und Rieslingschaum")
    assert f((["HÜHNERKEULE im Ofen gegart", "mit Erbsenreis"], None, "Hauptspeise"))[1][0][1:3] == ("Hühnerkeule", "im Ofen gegart mit Erbsenreis")
    assert f((["Mit Speck und Zwiebel und Goudakäse", "überbackenes Schweinskotelette", "dazu Schwenkkartoffeln", "und ein gemischter Salat"],))[1][0][1:3] == (
        "Mit Speck und Zwiebel und Goudakäse überbackenes Schweinskotelette", "dazu Schwenkkartoffeln und ein gemischter Salat")
    assert f((["Rosa Kalbstafelspitz · Romanesco · zweierlei Erdäpfel"], None, "Hauptgang"))[1] == [("Hauptspeise", "Rosa Kalbstafelspitz", "Romanesco, zweierlei Erdäpfel", None)]


def test_klein_geschriebene_karte():
    assert f((["Thai Green Chicken Curry", "duftreis | buntes gemüse | erdnuss"],))[1][0][1:3] == ("Thai Green Chicken Curry", "Duftreis, buntes Gemüse, Erdnuss")
    assert f((["Gefüllte Paprika", "mit feinem hackfleisch", "bastrami-reis | paradeiser sauce"],))[1][0][2] == "mit feinem Hackfleisch, Bastrami-Reis, paradeiser Sauce"
    assert f((["Saltimbocca vom branzino", "aus der adria", "mediterranes gemüse-gröstl"],))[1][0][1:3] == ("Saltimbocca vom Branzino", "aus der Adria, mediterranes Gemüse-Gröstl")


def test_suppe_und_hauptspeise_trennen():
    assert f((["Currygeschnetzeltes", "vom Huhn mit Wildreis - Pastinakencremesuppe"], "13,90 €")) == ("13,90 €", [
        ("Vorspeise", "Pastinakencremesuppe", "", None), ("Hauptspeise", "Currygeschnetzeltes vom Huhn", "mit Wildreis", None)])
    assert [x[1] for x in f((["Gekochtes Rindfleisch", "mit Wirsing - Erdäpfelrahmgemüse - Süßkartoffelcremesuppe"],))[1]] == ["Süßkartoffelcremesuppe", "Gekochtes Rindfleisch"]
    assert [x[:2] for x in f((["Wiener Suppentopf", "Putensteak mit Bratkartoffeln"],))[1]] == [("Vorspeise", "Wiener Suppentopf"), ("Hauptspeise", "Putensteak")]
    assert [x[:2] for x in f((["Gemüsecremesuppe/ Tortellini mit Schinkenrahmsoße, Salat"],), menu_price="10,90 €")[1]] == [("Vorspeise", "Gemüsecremesuppe"), ("Hauptspeise", "Tortellini")]
    assert [x[:2] for x in f((["Penne mit geschmortem Ragù", "Kaiserschmarrn mit Apfelmus"],))[1]] == [("Hauptspeise", "Penne"), ("Dessert", "Kaiserschmarrn")]


def test_zusammengesetzte_woerter_bleiben_ganz():
    assert f((["Karotten - Ingwercremesuppe"], "7,20 €"))[1] == [(None, "Karotten-Ingwercremesuppe", "", "7,20 €")]
    assert f((["Gemüse – Kartoffelgröstl mit Käse"],))[1][0][1] == "Gemüse-Kartoffelgröstl"
    assert f((["Schweinsbraten - Schopf oder Karree"],))[1][0][1:3] == ("Schweinsbraten", "Schopf oder Karree")
    assert len(f((["Schnitzel vom Schwein", "Salat"],))[1]) == 1                                    # Beilagensalat ist kein eigener Gang


def test_preis_des_ganzen_menues():
    assert f((["Rindsbouillon", "mit Fleischstrudel"],), (["Gegrilltes Schweinsrückensteak", "mit Pommes frites"],), (["Zitroneneis mit frischen Früchten", "Schlagobers"], "24,90 €")) == ("24,90 €", [
        ("Vorspeise", "Rindsbouillon", "mit Fleischstrudel", None), ("Hauptspeise", "Gegrilltes Schweinsrückensteak", "mit Pommes frites", None),
        ("Dessert", "Zitroneneis", "mit frischen Früchten, Schlagobers", None)])
    p, d = f((["Gulasch"], "9,90 €"), (["Kürbiscremesuppe mit Kernöl"], "8,50 €"))                    # einzelne Gerichte: jeder Preis bleibt
    assert p is None and [x[3] for x in d] == ["9,90 €", "8,50 €"]


def test_hinweise_bleiben_unveraendert():
    t = "Heiliger Abend verbringen wir mit unseren Stammgästen"
    assert f(([t],))[1][0][1:3] == (t, "")


def test_zwei_spalten_preise(monkeypatch):
    """Gasthof Gasser, 2.1.2027: die Preise der linken Spalte stehen an ihrem rechten Rand."""
    karte = """                                    Tagesempfehlungen
                                            Samstag.02. Jänner 2027

                     Tagessuppe                                                         Tagessuppe
                   ***                                                                   ***
    Mit Speck und Zwiebel und Goudakäse                                       Würziges „Chili con Carne“
         überbackenes Schweinskotelette                                            im Kräuterreisring
              dazu Schwenkkartoffeln                                           dazu Endivien-Kartoffelsalat
                                                    18,90                                                      17,90
Kleinere Portion                                    17,90         Kleinere Portion                             16,90

                                                   Saisonales
                                          Hausgemachte Blutwurst
"""
    monkeypatch.setattr(menus, "_run", lambda cmd: Path(cmd[-1]).write_text(karte, encoding="utf-8"))
    cfg = next(m for m in json.loads((ROOT / "scraper" / "config.json").read_text(encoding="utf-8"))["menus"] if m["id"] == "gasser")
    r = formatiere(menus.parse_weekly(menus.pdf_column_lines(b"", cfg), date(2027, 1, 2), cfg))
    assert [d["price"] for d in r["dishes"]] == ["18,90 €", "17,90 €"] and r["dishes"][1]["lines"] == ["Würziges „Chili con Carne“", "im Kräuterreisring, dazu Endivien-Kartoffelsalat"]
    assert r["dishes"][0]["lines"][0].endswith("überbackenes Schweinskotelette")
