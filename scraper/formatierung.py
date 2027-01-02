"""Einheitliche Form der Gerichte aller Lokale – zuletzt, nachdem alle Quellen gelesen und zusammengeführt sind.

Jede Karte ist anders gesetzt. Angezeigt wird überall gleich:
  lines[0]  Name des Gerichts (fett)           „Currygeschnetzeltes vom Huhn“
  lines[1]  Beilagen und Zubereitung (grau)    „mit Wildreis“
  label     Gang bei Menüs („Vorspeise“, „Hauptspeise“, „Dessert“) oder Bezeichnung der Karte („Vegetarisch“)
  price     Preis des Gerichts; gilt ein Preis für das ganze Menü, steht er als menu_price beim Lokal
Am Wortlaut wird nichts geändert, nur Trennzeichen, Groß-/Kleinschreibung und Aufteilung. Mehrfaches Anwenden ändert nichts."""
from __future__ import annotations

import re

SUPPE = re.compile(r"(suppe|suppentopf|bouillon|consomm[eé])$", re.I)
SALAT = re.compile(r"^(?:(?:tages)?suppe(?:\s+(?:nach wahl|des tages))?(?:\s+oder\s+.*)?|(?:kleiner |gemischter |grüner |bunter )?salat)$", re.I)
DESSERT = re.compile(r"\b(?:(?:vanille|zitronen|schoko\w*|erdbeer|himbeer|nuss|joghurt|früchte)?eis|sorbet|tiramisu|panna cotta|mousse|palatschinken?|parfait|dessert)\b|schmarrn|(?:topfen|apfel|marillen|mohn)strudel|(?<!fleisch)(?:kuchen|torte)\b|eisbecher", re.I)
LABEL = {"hauptgang": "Hauptspeise", "hauptgericht": "Hauptspeise", "nachspeise": "Dessert", "nachtisch": "Dessert", "suppe": "Vorspeise"}
WEITER = re.compile(r"\s+(?=(?:mit|auf|dazu|in|im|an|aus|serviert)\s)", re.I)                       # ab hier Beilage oder Zubereitung
ANSCHLUSS = re.compile(r"^(?:mit|auf|dazu|in|im|an|aus|vom|von|und|oder|serviert|&)\b|^&", re.I)     # Zeile gehört zur vorigen
VORANGESTELLT = re.compile(r"^(?:mit|auf|in|im|aus)\s", re.I)                                       # „Mit Speck und Käse“ / „überbackenes Kotelett“
PARTIZIP = re.compile(r"(gemacht|gebacken|gekocht|gegrillt|gebraten|mariniert|gratiniert|geröstet|paniert|dazu|gedünstet)$")
KLEINWORT = {"vom", "von", "der", "aus", "mit", "und", "oder", "im", "in", "auf", "an", "am", "à", "la", "di", "al", "con", "dem", "den", "zum", "zur"}


def _kern(t: str) -> str:
    """Name ohne Beilage: „Gemüsesuppe mit Nudeln“ -> „Gemüsesuppe“."""
    return WEITER.split(t.strip(), maxsplit=1)[0].split(",")[0].strip()


def ist_vorspeise(t: str) -> bool:
    k = _kern(t)
    return bool(SUPPE.search(k) or SALAT.match(t.strip()) or SALAT.match(k))


def _ist_suppe(t: str) -> bool:
    return bool(SUPPE.search(_kern(t)))


def _gross(w: str) -> str:
    return "-".join(x[:1].upper() + x[1:] for x in w.split("-"))


def _hauptwoerter(t: str) -> str:
    """Durchgehend klein geschriebene Karten („buntes gemüse, erdnuss“): letztes Wort jeder Zutat ist ein Hauptwort."""
    out = []
    for teil in t.split(", "):
        if teil and teil == teil.lower():
            stuecke = re.split(r"((?:^| )(?:aus|mit|auf|in|und|im) )", teil)
            for i in range(0, len(stuecke), 2):
                w = stuecke[i].split(" ")
                if w[-1] and not PARTIZIP.search(w[-1]) and w[-1] not in KLEINWORT:
                    w[-1] = _gross(w[-1])
                stuecke[i] = " ".join(w)
            teil = "".join(stuecke)
        out.append(teil)
    return ", ".join(out)


def _sauber(t: str) -> str:
    t = re.sub(r"\s*[|·•]\s*", ", ", t)
    t = re.sub(r"(?<=[a-zäöüß])\((?=\w)", " (", t)                              # „Paprika(für Udo)“
    t = re.sub(r"\)(?=\w)", ") ", t)
    t = re.sub(r"\b([A-ZÄÖÜ])([A-ZÄÖÜ]{4,})\b", lambda m: m[1] + m[2].lower(), t)     # „HÜHNERKEULE“
    t = re.sub(r"(\w+) [-–] (\w+)(?= oder )", r"\1, \2", t)                     # „Schweinsbraten - Schopf oder Karree“
    t = re.sub(r"(?<=[a-zäöüß]) [-–] (?=[A-ZÄÖÜ])", "-", t)                      # „Erdäpfel - Endiviensalat“ ist ein Wort
    t = re.sub(r"\s+,", ",", re.sub(r"\s{2,}", " ", t))
    return re.sub(r"(,\s*){2,}", ", ", t).strip(" ,;–-")


def _verbinden(zeilen: list[str]) -> str:
    t = ""
    for z in (x.strip() for x in zeilen if x and x.strip()):
        if not t:
            t = z
        elif VORANGESTELLT.match(t) and not re.search(r"[,.]", t) and z[:1].islower():
            t = f"{t} {z}"                                                    # Name geht in der nächsten Zeile weiter
        else:
            t = t + (" " if ANSCHLUSS.match(z) and not z.lower().startswith("dazu ") or t.endswith((",", "-")) else ", ") + z
    return t


def _gaenge(d: dict) -> list[dict]:
    """Suppe und Hauptspeise (oder Dessert) in einem Eintrag trennen."""
    zeilen = [z for z in d.get("lines") or [] if z and z.strip()]
    if d.get("label"):
        return [{**d, "lines": zeilen}]
    # a) eigene Zeilen: „Tomatencremesuppe“ / „Faschierte Laibchen mit …“, „Penne …“ / „Kaiserschmarrn …“
    if len(zeilen) == 2 and zeilen[1][:1].isupper() and not ANSCHLUSS.match(zeilen[1]):
        a, b = zeilen
        if ist_vorspeise(a) != ist_vorspeise(b) and (ist_vorspeise(a) or _ist_suppe(b) and len(a.split()) > 1):
            return [{**d, "lines": [a]}, {**d, "lines": [b]}]
        if DESSERT.search(_kern(b)) and not DESSERT.search(_kern(a)) and len(a.split()) > 2:
            return [{**d, "lines": [a]}, {**d, "lines": [b]}]
    # b) in einer Zeile: „Suppe - Spaghetti Bolognese“, „Gemüsecremesuppe/ Tortellini“, „… mit Parmesan - Pastinakencremesuppe“
    t = _verbinden(zeilen)
    for m in re.finditer(r"\s+[-–]\s+|\s*/\s+", t):
        a, b = t[:m.start()].strip(), t[m.end():].strip()
        if a and b and (ist_vorspeise(a) or (_ist_suppe(b) and not re.search(r" [-–] |/", b) and len(a.split()) > 1)):
            return [{**d, "lines": [a]}, {**d, "lines": [b]}]
    return [{**d, "lines": zeilen}]


def _teilen(zeilen: list[str]) -> list[str]:
    """[Name, Beilagen] aus beliebig umbrochenen Zeilen."""
    t = _sauber(_verbinden(zeilen))
    rest = ", ".join(zeilen[1:])
    klein = len(zeilen) > 1 and len(rest) > 4 and rest == rest.lower()      # ganze Karte klein geschrieben
    if klein:
        t = re.sub(r"\b(vom|von|aus der|aus dem) ([a-zäöü][\wäöüß-]+)(?=,|$| aus| mit)", lambda m: f"{m[1]} {_gross(m[2])}", t)
    if VORANGESTELLT.match(t):
        m = re.search(r",\s+|\s+(?=dazu\s)", t)
    else:
        m = min((x for x in (WEITER.search(t, 3), re.compile(r",\s+").search(t, 3)) if x), key=lambda x: x.start(), default=None)
    a, b = (t[:m.start()], t[m.end():]) if m else (t, "")
    a, b = a[:1].upper() + a[1:], _hauptwoerter(b) if klein else b
    return [a, b] if b else [a]


def _hinweis(d: dict) -> bool:
    return bool(re.search(r"\b(wir|unser\w*|ihnen|ihr)\b", " ".join(d.get("lines") or []), re.I))


def formatiere(r: dict) -> dict:
    if r.get("status") != "menu" or not r.get("dishes"):
        return r
    alt = r["dishes"]
    gerichte: list[dict] = []
    menue = r.get("menu_price")
    for d in alt:
        if _hinweis(d):
            gerichte.append(d)
            continue
        teile = _gaenge(d)
        if len(teile) > 1:
            teile.sort(key=lambda x: not ist_vorspeise(x["lines"][0]))         # Suppe zuerst
            for x in teile:
                k = x["lines"][0]
                x["label"] = "Vorspeise" if ist_vorspeise(k) else "Dessert" if x is teile[-1] and DESSERT.search(_kern(k)) else "Hauptspeise"
                x["price"] = None
            if len(alt) == 1:
                menue = menue or d.get("price")                                # Preis gilt für beide Gänge
            else:
                next(x for x in teile if x["label"] != "Vorspeise")["price"] = d.get("price")
        gerichte += teile
    # Menü mit einem Preis am Ende: „Rindsbouillon“, „Steak“, „Zitroneneis  24,90“ – Preis gilt für alle Gänge
    frei = [d for d in gerichte if not d.get("label")]
    if 2 <= len(gerichte) <= 4 and len(frei) == len(gerichte) and ist_vorspeise(gerichte[0]["lines"][0]) and \
            not any(ist_vorspeise(d["lines"][0]) for d in gerichte[1:]) and not any(d.get("price") for d in gerichte[:-1]):
        menue = menue or gerichte[-1].get("price")
        for i, d in enumerate(gerichte):
            letzter = i == len(gerichte) - 1 and i > 1 or DESSERT.search(_kern(d["lines"][0]))
            gerichte[i] = {**d, "price": None, "label": "Vorspeise" if i == 0 else "Dessert" if letzter else "Hauptspeise"}
    out = []
    for d in gerichte:
        lab = (d.get("label") or "").strip()
        out.append({**d, "label": LABEL.get(lab.lower(), lab) or None, "lines": d["lines"] if _hinweis(d) else _teilen(d["lines"])})
    r = {**r, "dishes": out, "menu_price": menue}
    if r.get("extras"):
        r["extras"] = {**r["extras"], "dishes": [{**d, "lines": _teilen(d["lines"])} for d in r["extras"]["dishes"]]}
    return r
