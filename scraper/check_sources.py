"""Meldet Quellen, die länger ausfallen – als GitHub-Meldung („Issue“) im Repository.

Regeln (status.json wird von run.py geführt):
  * Fehler: Quelle wirft seit mehr als ERR_HOURS Stunden einen Fehler.
  * Leer: Mittagsmenü-Quelle liefert seit MENU_WORKDAYS Werktagen kein einziges Gericht
    (z. B. weil das Lokal seine Website umgebaut hat); andere Quellen seit OTHER_DAYS Tagen nichts.

Aufruf:
    python scraper/check_sources.py            # nur anzeigen
    python scraper/check_sources.py --github   # Meldung anlegen/aktualisieren/schließen (braucht GH_TOKEN)

Es gibt immer höchstens EINE offene Meldung. GitHub schickt eine Benachrichtigung (E-Mail/App),
wenn sie neu angelegt wird oder sich die Liste der betroffenen Quellen ändert; ist wieder alles
in Ordnung, wird sie automatisch geschlossen.
"""
from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core import now, read_json  # noqa: E402
from feiertage import special_day  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TITLE = "⚠️ Quellen-Warnung: Daten fehlen"
ERR_HOURS = 20
MENU_WORKDAYS = 5
OTHER_DAYS = 2


def workdays_between(a: date, b: date) -> int:
    """Werktage (Mo–Fr ohne Feiertage, Heiligabend und Silvester) nach a bis einschließlich b."""
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        n += d.weekday() < 5 and not special_day(d)
    return n


def _d(s: str | None) -> date | None:
    try:
        return date.fromisoformat(s[:10]) if s else None
    except ValueError:
        return None


def problems(status: dict, cfg: dict, today: date, now_dt: datetime) -> list[dict]:
    menu_ids = {m["id"] for m in cfg.get("menus", [])}
    names = {m["id"]: m.get("name") or m["id"] for m in cfg.get("menus", [])}
    out = []
    for key, v in sorted(status.items()):
        if key.endswith(":teilweise"):
            continue
        kind, _, sid = key.partition(":")
        if kind == "menu" and sid not in menu_ids:
            continue  # Quelle wurde entfernt
        seen = _d(v.get("time"))
        if not seen or (today - seen).days > 3:
            continue  # wird nicht mehr abgefragt
        label = names.get(sid, sid) if kind == "menu" else key
        if not v.get("ok"):
            since = v.get("fail_since") or v.get("time")
            try:
                hours = (now_dt - datetime.fromisoformat(since)).total_seconds() / 3600
            except (TypeError, ValueError):
                hours = 0
            if hours >= ERR_HOURS:
                out.append({"key": key, "label": label, "what": "Fehler", "since": since[:10],
                            "detail": (v.get("error") or "")[:200]})
            continue
        ref = _d(v.get("last_good")) or _d(v.get("first_seen"))
        if not ref:
            continue
        if kind == "menu":
            if workdays_between(ref, today) >= MENU_WORKDAYS:
                out.append({"key": key, "label": label, "what": "keine Gerichte", "since": ref.isoformat(),
                            "detail": "Website des Lokals prüfen – evtl. umgebaut oder Menü wird nicht mehr veröffentlicht."})
        elif (today - ref).days >= OTHER_DAYS:
            out.append({"key": key, "label": label, "what": "leer", "since": ref.isoformat(), "detail": ""})
    return out


def review_due(quellen: dict, today: date) -> list[dict]:
    """Wiedervorlage aus dem Quellen-Verzeichnis: Prüfung fällig oder Nutzung laut Anbieter untersagt."""
    out = []
    for q in (quellen or {}).get("quellen", []):
        due = _d(q.get("pruefung_faellig"))
        if q.get("status") == "konflikt":
            out.append({"key": f"quelle:{q['id']}", "label": q["anbieter"], "what": "Nutzung laut Bedingungen untersagt",
                        "since": q.get("geprueft") or "", "detail": (q.get("hinweis") or "")[:200]})
        elif due and due <= today:
            out.append({"key": f"quelle:{q['id']}", "label": q["anbieter"], "what": "Prüfung der Nutzungsbedingungen fällig",
                        "since": due.isoformat(), "detail": "site/data/quellen.json aktualisieren"})
    return out


def body(probs: list[dict], stamp: str) -> str:
    rows = "\n".join(f"| {p['label']} | {p['what']} | seit {p['since']} | {p['detail'].replace('|', '/')} |"
                     for p in probs)
    keys = ",".join(p["key"] for p in probs)
    return (f"Automatische Prüfung vom {stamp}. Diese Quellen brauchen Aufmerksamkeit (Ausfall oder Wiedervorlage aus dem Quellen-Verzeichnis):\n\n"
            f"| Quelle | Problem | Zeitraum | Hinweis |\n|---|---|---|---|\n{rows}\n\n"
            "Die Seite zeigt solange die letzten guten Daten bzw. das Lokal ohne Menü. "
            "Details stehen im Protokoll des letzten Laufs (Actions → „Daten holen“). "
            "Diese Meldung wird automatisch geschlossen, sobald wieder alles läuft.\n\n"
            f"<!-- keys: {keys} -->")


def sync_github(probs: list[dict], stamp: str) -> None:
    import requests

    token, repo = os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("GH_TOKEN/GITHUB_REPOSITORY fehlen – nichts gemeldet")
        return
    api = f"https://api.github.com/repos/{repo}"
    h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    issues = requests.get(f"{api}/issues", headers=h, params={"state": "open", "per_page": 100}, timeout=30).json()
    mine = next((i for i in issues if isinstance(i, dict) and i.get("title") == TITLE and "pull_request" not in i), None)
    keys = ",".join(p["key"] for p in probs)
    if not probs:
        if mine:
            requests.post(f"{api}/issues/{mine['number']}/comments", headers=h, timeout=30,
                          json={"body": f"✅ Alle Quellen liefern wieder ({stamp}). Meldung wird geschlossen."})
            requests.patch(f"{api}/issues/{mine['number']}", headers=h, json={"state": "closed"}, timeout=30)
            print(f"Meldung #{mine['number']} geschlossen")
        return
    text = body(probs, stamp)
    if not mine:
        owner = repo.split("/")[0]
        r = requests.post(f"{api}/issues", headers=h, timeout=30,
                          json={"title": TITLE, "body": text, "assignees": [owner]})
        print(f"Meldung angelegt: {r.status_code} {r.json().get('html_url')}")
        return
    old_keys = (mine.get("body") or "").rsplit("<!-- keys: ", 1)[-1].split(" -->")[0]
    requests.patch(f"{api}/issues/{mine['number']}", headers=h, json={"body": text}, timeout=30)
    if old_keys != keys:  # Liste geändert -> Kommentar, damit eine Benachrichtigung kommt
        names = ", ".join(p["label"] for p in probs)
        requests.post(f"{api}/issues/{mine['number']}/comments", headers=h, timeout=30,
                      json={"body": f"Aktualisiert ({stamp}): betroffen sind jetzt {names}."})
    print(f"Meldung #{mine['number']} aktualisiert")


def main(argv: list[str]) -> int:
    status = read_json(ROOT / "site" / "data" / "status.json", {}) or {}
    cfg = read_json(Path(__file__).parent / "config.json", {}) or {}
    n = now()
    probs = problems(status, cfg, n.date(), n)
    probs += review_due(read_json(ROOT / "site" / "data" / "quellen.json", {}) or {}, n.date())
    stamp = n.strftime("%d.%m.%Y %H:%M")
    for p in probs:
        print(f"PROBLEM {p['label']}: {p['what']} seit {p['since']} {p['detail']}")
    if not probs:
        print("Alle Quellen in Ordnung.")
    if "--github" in argv:
        try:
            sync_github(probs, stamp)
        except Exception as e:  # Meldung ist Zusatz – darf den Lauf nicht scheitern lassen
            print(f"Meldung an GitHub fehlgeschlagen: {e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
