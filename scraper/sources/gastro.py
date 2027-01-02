"""Alle Lokale in Villach mit Öffnungszeiten (für „Jetzt geöffnet“ im Bereich Mittag).

Grundlage: OpenStreetMap (ODbL), einmal pro Woche über die Overpass-Schnittstelle geladen.
Ergänzt und berichtigt wird von Hand in scraper/gastro.json (Angaben der Betriebe, mit Quelle und Prüfdatum);
ist ein Lokal in OpenStreetMap später geprüft worden als dort, gilt OpenStreetMap.
Die Zeiten werden täglich für die nächsten Tage ausgerechnet – der Browser muss nur noch vergleichen.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

from opening_hours import OpeningHours

from sources.sprit import km

API = "https://overpass-api.de/api/interpreter"
SITE = "https://buergermedia.github.io/villach-kompakt/"
QUERY = ('[out:json][timeout:60];area["boundary"="administrative"]["admin_level"~"^(6|8)$"]["name"="Villach"]->.v;'
         'nwr["amenity"~"^(restaurant|cafe|fast_food|pub|bar|biergarten|ice_cream|food_court)$"]["name"](area.v);out center tags;')
ARTEN = {"restaurant": "restaurant", "biergarten": "restaurant", "food_court": "restaurant", "cafe": "cafe",
         "fast_food": "imbiss", "pub": "bar", "bar": "bar", "ice_cream": "eis"}
# Küche/Kategorien: Angaben „cuisine“ und „diet:…“ aus OpenStreetMap, Berichtigungen als „kueche“ in scraper/gastro.json
KUECHE = {"regional": ["Österreichisch"], "austrian": ["Österreichisch"], "local": ["Österreichisch"], "international": ["International"],
          "italian": ["Italienisch"], "pasta": ["Italienisch"], "pizza": ["Pizza"], "italian_pizza": ["Italienisch", "Pizza"],
          "greek": ["Griechisch"], "balkan": ["Balkan"], "croatian": ["Balkan"],
          "chinese": ["Chinesisch", "Asiatisch"], "japanese": ["Sushi", "Asiatisch"], "sushi": ["Sushi", "Asiatisch"], "vietnamese": ["Vietnamesisch", "Asiatisch"],
          "thai": ["Thailändisch", "Asiatisch"], "asian": ["Asiatisch"], "noodle": ["Asiatisch"], "indian": ["Indisch"], "mexican": ["Mexikanisch"],
          "kebab": ["Kebap"], "turkish": ["Kebap"], "oriental": ["Orientalisch"], "burger": ["Burger"], "steak_house": ["Steak & Grill"], "chicken": ["Steak & Grill"],
          "sausage": ["Würstel & Snacks"], "hot_dog": ["Würstel & Snacks"], "german": ["Würstel & Snacks"], "sandwich": ["Würstel & Snacks"],
          "fish": ["Fisch"], "coffee_shop": ["Kaffee & Kuchen"], "cake": ["Kaffee & Kuchen"], "donut": ["Kaffee & Kuchen"], "ice_cream": ["Eis"], "breakfast": ["Frühstück"]}
NAMEN = [(r"pizz", "Pizza"), (r"kebap|kebab|döner", "Kebap"), (r"^china", "Chinesisch"), (r"gasthaus|gasthof|wirt\b|buschenschenke|stüberl", "Österreichisch")]
KATEGORIEN = sorted({k for v in KUECHE.values() for k in v} | {"Alpe-Adria", "Vegetarisch & vegan"})
DAYS_AHEAD = 9                    # so viele Tage voraus, dazu gestern (Lokale, die nach Mitternacht noch offen haben)
MAX_AGE = 7                       # OpenStreetMap höchstens einmal pro Woche abfragen
MAX_OFFEN = 20 * 60               # mehr Stunden am Tag glauben wir nur bei „24/7“ – sonst ist die Angabe fehlerhaft
WINTER = (11, 12, 1, 2)           # Eissalons: in diesen Monaten nur glauben, wenn in diesem Winter geprüft


def _url(t: dict) -> str | None:
    for k in ("website", "contact:website", "url"):
        u = (t.get(k) or "").strip()
        if u.startswith("www."):
            u = "https://" + u
        if re.match(r"https?://(?!\d+\.)[\w.-]+\.\w{2,}", u):
            return u
    return None


def parse_osm(data: dict) -> list[dict]:
    """Overpass-Antwort in unser kleines Format bringen."""
    out = []
    for e in data.get("elements") or []:
        t, p = e.get("tags") or {}, e.get("center") or e
        art = ARTEN.get(t.get("amenity"))
        if not art or not t.get("name") or p.get("lat") is None:
            continue
        street = t.get("addr:street") or t.get("addr:place")
        addr = f"{street.strip()} {t['addr:housenumber']}" if street and t.get("addr:housenumber") else (street or "").strip() or None
        checked = t.get("check_date:opening_hours") or t.get("check_date") or ""
        out.append({
            "id": e["type"][0] + str(e["id"]), "name": " ".join(t["name"].split()), "art": art, "address": addr,
            "lat": round(p["lat"], 5), "lon": round(p["lon"], 5),
            "phone": (t.get("phone") or t.get("contact:phone") or t.get("contact:mobile") or "").split(";")[0].strip() or None,
            "website": _url(t), "hours": (t.get("opening_hours") or "").strip() or None,
            "cuisine": ";".join(x for x in [t.get("cuisine"), "veg" if {t.get("diet:vegetarian"), t.get("diet:vegan")} & {"yes", "only"} else None] if x),
            "geprueft": checked if re.fullmatch(r"\d{4}-\d\d-\d\d", checked) else None,
        })
    return out


def apply_manual(places: list[dict], manual: list[dict]) -> list[dict]:
    """Handeinträge anwenden: mit „id“ ein Lokal aus OpenStreetMap ergänzen, ohne „id“ ein eigenes hinzufügen."""
    by_id = {p["id"]: dict(p) for p in places}
    own = []
    for m in manual:
        if "id" not in m:
            own.append({"id": "x" + re.sub(r"\W+", "", m["name"].lower()), "phone": None, "website": None, "address": None, **m})
            continue
        p = by_id.get(m["id"])
        if p is None:
            continue
        if m.get("hide"):
            del by_id[m["id"]]
            continue
        newer = m.get("hours") and p["hours"] and (p["geprueft"] or "") > (m.get("geprueft") or "")
        p.update({k: v for k, v in m.items() if not (newer and k in ("hours", "geprueft", "quelle"))})
    return [*by_id.values(), *own]


def kategorien(p: dict) -> list[str]:
    """Küche eines Lokals, mehrere möglich: von Hand geprüft („kueche“), sonst OpenStreetMap, sonst eindeutiger Name."""
    if "kueche" in p:
        return p["kueche"]
    roh = [x.strip(" _") for x in re.split(r"[;,]", (p.get("cuisine") or "").lower())]
    out = [k for x in roh for k in KUECHE.get(x, [])]
    if p["art"] in ("restaurant", "imbiss") and not out:
        out = [k for rx, k in NAMEN if re.search(rx, p["name"].lower())]
    if p["art"] == "cafe":
        out.append("Kaffee & Kuchen")
    if p["art"] == "eis":
        out.append("Eis")
    if "veg" in roh:
        out.append("Vegetarisch & vegan")
    return list(dict.fromkeys(out))


def _sauber(hours: str) -> str:
    """Leerzeichen um Beistriche und Striche entfernen: „Mo, We-Fr 11:00-14:30“ liest die Bibliothek sonst als
    „Montag ganztägig, Mittwoch bis Freitag 11:00-14:30“. Text in Anführungszeichen bleibt unverändert."""
    return "".join(x if x.startswith('"') else re.sub(r"\s*([,–-])\s*", lambda m: m[1].replace("–", "-"), x)
                   for x in re.split(r'("[^"]*")', hours))


def times(hours: str | None, start: date, days: int) -> list[list[list[int]]] | None:
    """Öffnungszeiten je Tag als Minuten ab Mitternacht, z. B. [[660, 1380]]; nach Mitternacht > 1440.
    None = nicht lesbar oder keine Angabe. Zeiten „auf Anfrage“ zählen nicht."""
    if not hours:
        return None
    try:
        oh = OpeningHours(_sauber(hours), country="AT")
    except Exception:
        return None
    a, b = datetime.combine(start, datetime.min.time()), datetime.combine(start + timedelta(days=days), datetime.min.time())
    out: list[list[list[int]]] = [[] for _ in range(days)]
    for s, e, state, note in oh.intervals(a - timedelta(days=1), b + timedelta(hours=8)):
        if "open" not in str(state).lower() or note:
            continue
        e = e or b                                       # Beginn einen Tag früher, damit der Rest der Vornacht zum Vortag zählt
        while s < e:                                     # rund um die Uhr: an Mitternacht teilen
            i, day0 = (s.date() - start).days, datetime.combine(s.date(), datetime.min.time())
            stop = e if e - s < timedelta(hours=24) and e - day0 <= timedelta(hours=32) else day0 + timedelta(days=1)
            if 0 <= i < days:
                out[i].append([int((s - day0).total_seconds() // 60), int((stop - day0).total_seconds() // 60)])
            s = stop
    if "24/7" not in hours and any(sum(b - a for a, b in d) >= MAX_OFFEN for d in out):
        return None                                      # z. B. Tippfehler in OpenStreetMap: lieber „nicht bekannt“ als falsch
    return out


def _tokens(name: str) -> set[str]:
    stop = {"restaurant", "gasthof", "gasthaus", "cafe", "café", "bistro", "pizzeria", "konditorei", "villach", "zum", "der", "die", "das", "the", "und", "imbisse", "atrio", "city"}
    return {t for t in re.split(r"[^a-zäöüß0-9]+", name.lower()) if len(t) >= 3 and t not in stop}


def link_menus(places: list[dict], menus: list[dict]) -> None:
    """Lokale mit Mittagsmenü erkennen (nahe beieinander und ähnlicher Name) und gleich benennen."""
    for m in menus:
        if not m.get("lat") or not m.get("lon"):               # nur Adresse bekannt: „Ringmauergasse 9 9500 Villach“
            ort = re.sub(r",?\s*9\d{3} .*$", "", m.get("address") or "")
            p = next((p for p in places if ort and p.get("address") == ort and not p.get("menu") and p["art"] == "restaurant"), None)
            if p:
                p["menu"] = p["name"] = m["name"]
            continue
        near = [p for p in places if not p.get("menu") and p.get("lat") and km((m["lat"], m["lon"]), (p["lat"], p["lon"])) < 0.15]
        mt, kurz = _tokens(m["name"]), re.sub(r"\W", "", m["name"].lower())
        hit = [p for p in near if any(x.startswith(y) or y.startswith(x) for x in mt for y in _tokens(p["name"]) if min(len(x), len(y)) >= 4)
               or re.sub(r"\W", "", p["name"].lower()) == kurz]                          # „M & W“ = „M&W“
        if hit:
            best = min(hit, key=lambda p: km((m["lat"], m["lon"]), (p["lat"], p["lon"])))
            best["menu"] = best["name"] = m["name"]


def build(osm: list[dict], manual: list[dict], menus: list[dict], today: date) -> list[dict]:
    start, out = today - timedelta(days=1), []
    winter = date(today.year - (today.month < 11), 11, 1).isoformat()
    places = apply_manual(osm, manual)
    link_menus(places, menus)
    for p in places:
        t, note = times(p.get("hours"), start, DAYS_AHEAD + 2), p.get("hinweis")
        if not t and p.get("hours"):
            print(f"  Öffnungszeiten nicht lesbar oder unglaubwürdig: {p['name']} – {p['hours']}")
        if p.get("gilt_bis") and today.isoformat() > p["gilt_bis"]:
            t = None
        if t and p["art"] == "eis" and today.month in WINTER and (p.get("geprueft") or "") < winter:
            t, note = None, note or "Eissalons haben im Winter oft geschlossen."
        if t and p.get("saison"):
            von, bis = p["saison"]
            t = [x if von <= (start + timedelta(days=i)).month <= bis else [] for i, x in enumerate(t)]
            note = note or (None if von <= today.month <= bis else "Saisonbetrieb, im Winter geschlossen.")
        if p.get("urlaub"):
            von, bis = p["urlaub"]
            if t is None and von <= today.isoformat() and (start + timedelta(days=DAYS_AHEAD + 1)).isoformat() <= bis:
                t = [[] for _ in range(DAYS_AHEAD + 2)]  # Zeiten unbekannt, aber im ganzen Zeitraum geschlossen
            elif t:
                t = [[] if von <= (start + timedelta(days=i)).isoformat() <= bis else x for i, x in enumerate(t)]
            if von <= today.isoformat() <= bis:
                note = p.get("hinweis") or f"Betriebsurlaub bis {int(bis[8:])}.{int(bis[5:7])}."
        if p.get("hinweis_bis") and today.isoformat() > p["hinweis_bis"]:
            note = None
        row = {"name": p["name"], "art": p["art"], "address": p.get("address"), "lat": p.get("lat"), "lon": p.get("lon"), "phone": p.get("phone"),
               "website": p.get("website"), "kueche": kategorien(p) or None, "zeiten": t, "hinweis": note, "menu": p.get("menu"), "geprueft": p.get("geprueft"),
               "feiertag_offen": bool(t) and "PH" not in (p.get("hours") or "") and p.get("hours") != "24/7" or None}
        out.append({k: v for k, v in row.items() if v is not None})
    return sorted(out, key=lambda r: r["name"].lower().lstrip("\"'„"))


def load_osm(f, old: dict | None, today: date) -> dict:
    """Rohdaten aus OpenStreetMap – höchstens wöchentlich neu, bei einem Ausfall gilt der letzte Stand."""
    if old and old.get("lokale") and "cuisine" in old["lokale"][0] and (today - date.fromisoformat(old["abgerufen"])).days < MAX_AGE:
        return old
    try:
        r = f.request("POST", API, data={"data": QUERY}, headers={"Referer": SITE, "Accept": "*/*"})
        data = json.loads(r.text)
        rows = parse_osm(data)
        if len(rows) < 100:
            raise ValueError(f"nur {len(rows)} Lokale erhalten")
        return {"abgerufen": today.isoformat(), "stand": (data.get("osm3s") or {}).get("timestamp_osm_base"), "lokale": rows}
    except Exception as e:
        if old and old.get("lokale"):
            print(f"  OpenStreetMap nicht erreichbar, letzter Stand bleibt: {e}")
            return old
        raise
