# Villach kompakt

Eine Website (am Handy auch als „App“ nutzbar), die jeden Werktag automatisch zeigt:

- **Start – „Villach auf einen Blick“** – Wetter-Widget (jetzt + 3 Tage, MET Norway) und Kacheln, die sich nach Tageszeit, Wochentag und Relevanz selbst ordnen: Wetterwarnungen immer ganz oben; vormittags Verkehr und Nachrichten, mittags die Menüs, abends Veranstaltungen, Kino und die Apotheke im Dienst; an Sonn- und Feiertagen Apotheke und Ärztedienst zuerst; ab Donnerstagnachmittag Wochenendtipps; das VSV-Spiel am Spieltag weit oben (mit Ticket-Link bei Heimspielen). Dazu „Sport & Freizeit“ (Plätze buchen) und unten immer die Schnellzugriffe (Rathaus-Termin, Müllkalender, Formulare, Amtstafel, Stadtbus, Fahrpläne, Parken) samt Notrufnummern. Sind Daten älter als erwartet, steht in der Kachel „⏳ Stand … – evtl. nicht aktuell“.
- **Mittag** – die Mittagsmenüs der Villacher Lokale (von den Websites der Lokale und von villach.at), mit Suche, Favoriten, Preisfilter und „In der Nähe“
- **Jetzt geöffnet** (im Bereich Mittag) – alle Lokale in Villach mit Öffnungszeiten aus OpenStreetMap, ergänzt in `scraper/gastro.json` (dort auch Betriebsurlaub, Saison und eigene Lokale eintragen)
- **Termine** – Veranstaltungen der nächsten 10 Tage: Kalender der Stadt Villach, Veranstaltungskalender der Region Villach – Faaker See – Ossiacher See, VSV-Heimspiele und Publikumseislauf in der Stadthalle; jeder Termin mit „Kalender“ (Apple/Outlook-Datei, Google, Outlook.com, Microsoft 365)
- **Kino** – Programm für heute und die nächsten 2 Tage: Cineplexx Villach, Stadtkino Villach und Filmstudio
- **Sport** – oben nächstes VSV-Spiel und nächstes Heimspiel (mit Tickets, TV und letztem Ergebnis), darunter Sportmeldungen mit Villach-Bezug und daneben eine kompakte ICE-Tabelle
- **Verkehr** – Meldungen der Stadt Villach plus EVIS.AT (ASFINAG, Land Kärnten, ÖAMTC, Polizei) für Villach und Umgebung inkl. A2/A10/A11; Details unten
- **News** – Schlagzeilen mit Kurztext aus 8 Quellen, filterbar nach Quelle (Details unten)
- **G'schichten** – deine Reels und Videos

Alles läuft gratis auf GitHub: Ein Roboter holt die Daten mehrmals am Tag und veröffentlicht die Seite neu.
Du brauchst keinen eigenen Server.

---

## Einmalig einrichten (ca. 15 Minuten)

### 1. GitHub-Konto anlegen
Auf <https://github.com> registrieren (kostenlos).

### 2. Neues Repository anlegen
Oben rechts **+ → New repository**
- Name: z. B. `villach-kompakt`
- **Public** auswählen (nur dann ist GitHub Pages gratis)
- auf **Create repository** klicken

### 3. Dateien hochladen
Im neuen, leeren Repository auf **„uploading an existing file“** klicken.
Den entpackten Inhalt des ZIP-Ordners `drau-portal` hineinziehen – also die Ordner `site`, `scraper`, `tests`,
`.github` und die Dateien `README.md`, `requirements.txt`, `.gitignore`.
Unten auf **Commit changes** klicken.

> **Wichtig:** Der Ordner `.github` beginnt mit einem Punkt und ist auf dem Mac im Finder unsichtbar.
> Drücke im Finder **⌘ + ⇧ + .** (Cmd + Shift + Punkt), dann wird er sichtbar und du kannst ihn mit hineinziehen.
> Ohne diesen Ordner läuft die Automatik nicht.

### 4. GitHub Pages einschalten
**Settings → Pages** → bei „Source“ **GitHub Actions** auswählen.

### 5. Dem Roboter Schreibrechte geben
**Settings → Actions → General** → ganz unten bei „Workflow permissions“
**Read and write permissions** auswählen → **Save**.

### 6. Wetter freischalten (einmalig, Pflicht)
Das Wetter kommt vom Norwegischen Meteorologischen Institut (MET Norway, Daten frei unter CC BY 4.0, auch kommerziell).
Dessen Bedingungen verlangen, dass **eine verantwortliche Person** sie liest und akzeptiert, und dass sich jede Seite
mit Kontaktangabe ausweist:
1. Nutzungsbedingungen lesen: https://api.met.no/doc/TermsOfService
2. In `scraper/config.json` bei `"weather"` → `"user_agent"` den Platzhalter ersetzen, z. B.
   `"villach-kompakt/1.0 (+https://DEINNAME.github.io/villach-kompakt; deine@email.at)"`

Solange dort noch `BITTE-ANPASSEN` steht, wird kein Wetter abgerufen (das Widget bleibt einfach weg, alles andere läuft).

### 7. Ersten Lauf starten
Reiter **Actions** → links **„Daten aktualisieren & veröffentlichen“** → rechts **Run workflow** → grüner Knopf.
Nach 1–2 Minuten ist der Lauf grün. Die Adresse deiner Seite steht dann unter **Settings → Pages**
(etwa `https://DEINNAME.github.io/villach-kompakt/`).

### 8. Am Handy als App speichern
Seite im Browser öffnen →
- **iPhone (Safari):** Teilen-Symbol → „Zum Home-Bildschirm“
- **Android (Chrome):** ⋮ → „Zum Startbildschirm hinzufügen“

---

## Wann wird aktualisiert?

| Was | Wann (Wiener Zeit, Winter) |
|---|---|
| Alles inkl. Mittagsmenüs | täglich, auch am Wochenende und an Feiertagen, stündlich ca. 7:17 bis 11:17 Uhr |
| Events, Kino, Verkehr, News, Sport | täglich ca. 6, 15 und 19 Uhr |
| Mittagsmenüs der neuen Woche (Vorschau) | Sonntag ca. 18 Uhr |
| Sport (Tabelle nach den Abendspielen) | täglich ca. 22:40 Uhr |

GitHub startet geplante Läufe manchmal ein paar Minuten später – das ist normal.
Die Zeiten stehen in `.github/workflows/update.yml` (in UTC, also im Winter 1 Stunde früher als bei uns).

---

## Menüs der nächsten Tage

Über die Tag-Buttons im Mittag-Tab (Heute, Morgen, Mi., …) siehst du eine Vorschau auf die nächsten vier Werktage. Samstag und Sonntag erscheinen, sobald ein Lokal dafür ein Menü hat.

- **Woher die Vorschau kommt:** nur aus den **Wochenkarten** auf den Websites der Lokale. Das Stadtmarketing zeigt immer nur den heutigen Tag. Diese Lokale erscheinen deshalb erst am jeweiligen Tag. Darauf weist der Hinweis bei jedem Vorschau-Tag hin.
- **Wochenkarten ohne Datum oder Kalenderwoche** werden nur für die laufende Woche übernommen. So erscheint am Freitag nicht die alte Montagskarte als „nächster Montag“.
- **Neue Woche:** Am Sonntag um ca. 18 Uhr läuft ein zusätzlicher Abruf, damit die Karten der neuen Woche (soweit schon veröffentlicht) am Montag früh da sind.
- **Anzahl der Tage:** `"menu_preview_days"` in `config.json`, Standard 4.

## Welche Lokale sind dabei?

Automatisch alle Lokale auf der **Mittagsmenü-Seite der Stadt**. mittag.at wird bewusst **nicht** verwendet (die AGB untersagen das automatische Auslesen).
Dazu kommen diese Lokale direkt von ihrer eigenen Website:

| Lokal | Quelle | Hinweis |
|---|---|---|
| Augustin Atrio | Wochenkarte (Website) | |
| Gasthof zum Zauchnerwirt | Wochenkarte (Website) | |
| Gasthaus Inside | Wochenkarte (Website) | |
| Frierss feines Haus | Wochenkarte (Website) | |
| Stadtschenke | Wochenkarte (Website) | wird nur angezeigt, wenn die Kalenderwoche stimmt |
| SEVEN FOUR EIGHT | Wochenkarte (Website) | auch auf villach.at |
| Bacherwirt | Wochenkarte (PDF) | |
| Der Stadtwirt | Tageskarte (PDF, wechselnder Dateiname) | nur wenn das PDF von heute ist |
| Hanschur Imbisse | Tagesgerichte der Woche (PDF) | |
| Stern | Mittagskarte der Woche (PDF) | Tagesteller + vegetarisch/vegan |
| Josef Villach | Wochenmenü (Bild, Texterkennung) | |
| Fleischerei Fruhmann (Wernberg) | SB-Mittagsteller (Monatsplan als Bild, Texterkennung) | `scraper/sources/monatsplan.py` liest nur den gesuchten Tag; passen Woche, Zeilenzahl oder Wochentag nicht, gibt es kein Menü |
| Gasthof Hopf | Wochenmenü (Website) | Di–Fr |
| Primavera | Wochenmenü (Website) | Website wird nur unregelmäßig aktualisiert (`leer_ok`: keine Meldung, wenn die Karte veraltet ist) |
| Cafe Bistro Bellini | Tagesangebote (Website) | auch auf villach.at |
| Gasthaus Bacchus | Wochenkarte (Website) | |

Ist eine Karte nicht von dieser Woche bzw. von heute, wird sie **nicht** angezeigt – lieber kein Menü als ein falsches.
Steht ein Lokal in mehreren Quellen, wird es nur einmal gezeigt (zuerst die eigene Website).

**Nicht automatisch lesbar:** FantasTisch (Menü nur auf Facebook),
GPS-Kantine im Technologiepark (nur Bild), Restaurant Charles (PDF ohne lesbare Tageszuordnung),
sowie Lokale, die ihr Menü nur auf Facebook oder Instagram posten (z. B. Villacher Brauhof, Café Post Office).

---

## Als App speichern

- **iPhone:** Seite in Safari öffnen → Teilen → **Zum Home-Bildschirm** (Schalter „Als Web-App öffnen“ an lassen).
- **Mac:** Seite in Safari öffnen → **Ablage → Zum Dock hinzufügen…**; in Chrome: Installieren-Symbol in der Adressleiste.
- Name unter dem Icon: **VI kompakt**. Ohne Internet zeigt die App den zuletzt geladenen Stand (Offline-Speicher `site/sw.js`).
- **Design:** Alle Bereiche nutzen denselben Baukasten (Regeln am Anfang von `site/style.css`, Bausteine `zeile`, `act`, `karte` in `site/app.js`, Symbole in `site/icons.svg`).
- **Hell / Dunkel / Auto:** Knopf rechts oben. „Auto“ folgt der Einstellung des Geräts; die Wahl wird im Browser gemerkt.

## Texterkennung und doppelte Einträge

- **Gescannte PDFs** (ohne Textebene) werden automatisch per Texterkennung (Tesseract, Deutsch) gelesen.
- **Karten, die nur als Foto/Bild online stehen**, lassen sich in `scraper/config.json` als Quelle eintragen:
  ```json
  {"id": "beispielwirt", "type": "weekly", "name": "Beispielwirt", "url": "https://beispielwirt.at/mittag",
   "image_link": "wochenkarte", "mode": "weekly", "address": "…"}
  ```
  `image_link` ist ein Teil des Bild-Dateinamens auf der Seite; ist `url` direkt das Bild, stattdessen `"image": true`.
- Per Texterkennung gelesene Menüs tragen auf der Karte den Hinweis **„aus Bild gelesen · Original“** – Tippfehler
  sind möglich, ein Tipp öffnet das Original.
- **Doppelte Gerichte** eines Lokals (z. B. gleiche Zeile in Wochen- und Tageskarte) werden nur einmal gezeigt; Preise
  und Allergen-Kürzel werden beim Vergleich ignoriert, der Eintrag mit Preis bleibt. **Doppelte Lokale** aus mehreren
  Quellen werden zusammengeführt.

## Alltägliche Änderungen (alles direkt auf github.com)

Datei anklicken → Stift-Symbol (✏️) → ändern → **Commit changes**.

**Adresse, Name oder Standort eines Lokals ergänzen:** `scraper/lokale.json`. Beispiel:

```json
"Restaurant Milo": { "address": "Hauptplatz 1, 9500 Villach", "lat": 46.6143, "lon": 13.8463 }
```

Mit `"hide": true` blendest du ein Lokal aus (so ist z. B. der doppelte INTERSPAR-Eintrag gelöst).
Die Koordinaten brauchst du nur, damit das Lokal bei „In der Nähe“ richtig sortiert wird
(Google Maps → Rechtsklick auf den Ort → die Zahlen anklicken, dann sind sie kopiert).

**Neues Reel bei G'schichten eintragen:** `site/data/geschichten.json` – oben in `stories` einen Eintrag kopieren
und Titel, Kurztext, Link und Datum anpassen.

**YouTube-Videos automatisch anzeigen:** In `scraper/config.json` bei `youtube` → `channel_id` die Kanal-ID eintragen
(beginnt mit `UC…`; zu finden in YouTube Studio → Einstellungen → Kanal → Erweiterte Einstellungen).

**Weiteres Lokal mit eigener Website aufnehmen:** In `scraper/config.json` steht ein Beispiel-Block
`_beispiel_eigenes_lokal`. Den in die Liste `menus` kopieren und Name, Adresse, Link und den „selector“
(die Stelle auf der Seite, wo das Menü steht) anpassen. Beim Selektor helfe ich dir gern.

**Event-Gebiet einstellen:** In `scraper/config.json` bei der Quelle „Region Villach“ legt `localities` fest, welche Orte
aus dem Regionskalender übernommen werden (z. B. Treffen, Faak, Ossiach). Ort entfernen = Events von dort ausblenden.

**Events ausblenden (z. B. Selbsthilfegruppen):** In `scraper/config.json` bei `exclude_title_patterns`
Wörter eintragen, z. B. `["^SHG ", "Deutschkurs"]`.

**Impressum:** `site/impressum.html` – die Platzhalter in eckigen Klammern **vor dem Teilen der Seite** ausfüllen.

---

## Quellen-Verzeichnis (welche Daten dürfen wir verwenden?)

Alle Datenquellen stehen in `site/data/quellen.json` – je Quelle Anbieter, Adresse, Lizenz oder Genehmigung,
erlaubte Nutzung, vorgeschriebene Quellenangabe, erlaubtes und genutztes Abrufintervall, Datum der letzten Prüfung,
Wiedervorlage und Kontakt. `status` fasst zusammen: **lizenz** (freie Lizenz), **ungeregelt** (öffentlich, keine
Regelung gefunden), **konflikt** (Bedingungen untersagen die Nutzung), **link** (nur verlinkt), **eigen**, **dienst**.

- **Neue Quelle?** Erst den Eintrag anlegen. Der Test `tests/test_quellen.py` schlägt fehl, sobald der Scraper eine
  Adresse abruft, die im Verzeichnis fehlt.
- **Wiedervorlage:** Ist `pruefung_faellig` erreicht oder steht eine Quelle auf `konflikt`, meldet die automatische
  Quellen-Warnung das als GitHub-Meldung.
- **Liegt eine Genehmigung vor?** `status` auf `lizenz` setzen, unter `lizenz` „schriftliche Genehmigung vom …“ und
  Ansprechperson eintragen, `geprueft` aktualisieren. Die Genehmigung selbst nicht ins (öffentliche) Repository legen.
- Im Impressum erscheint automatisch eine Liste der Datenanbieter.

## Wenn etwas nicht stimmt

- Reiter **Actions**: Ein roter Lauf zeigt, wo es hakt. Ein einzelner Quellen-Ausfall stoppt die Seite nicht –
  es bleiben dann die zuletzt geholten Daten stehen.
- Die Datei `site/data/status.json` zeigt pro Quelle `ok: true/false` und die Fehlermeldung.
  Sie liegt – wie alle automatisch geholten Daten – im Zweig **data** (oben links Zweig „main“ auf „data“ umstellen).

**Wo liegen die Daten?** Der Roboter speichert alles, was er holt (Menüs, Events, Spritpreise, Story-Bild …), im
Zweig **data**, und zwar immer nur den neuesten Stand als einen einzigen Commit. Im Zweig **main** bleiben nur das
Programm und die von Hand gepflegten Dateien `site/data/orte.json`, `site/data/geschichten.json` und `site/data/quellen.json`. Vor jedem
Veröffentlichen werden beide zusammengeführt.
- Ändert ein Anbieter seine Website, muss der passende Teil in `scraper/sources/` angepasst werden.
  Schick mir dann einfach die Fehlermeldung.

---

## Wetter

Quelle: MET Norway Locationforecast 2.0 für Villach (46,61° N, 13,86° O, 501 m). Gezeigt werden jetzt,
Höchst-/Tiefstwert für heute und die nächsten 3 Tage mit Symbol (Mittag) und Niederschlag ab 0,5 mm.
Aktualisiert bei jedem Lauf (mehrmals täglich). Die österreichische GeoSphere bietet zwar ebenfalls offene Daten,
ihre frei zugänglichen Modelle reichen aber nur ca. 2½ Tage voraus – für „3 Tage Ausblick“ zu kurz.

## Zum Kalender hinzufügen

Bei jedem Termin unter **Events** öffnet „📅 Zum Kalender“ vier Möglichkeiten:
- **Apple / Outlook (.ics)** – lädt eine Kalenderdatei; iPhone/Mac öffnen sie direkt im Kalender, Outlook am PC ebenso
- **Google Kalender**, **Outlook.com** (privat), **Microsoft 365** (Firmen-/Schulkonto) – öffnen ein vorausgefülltes Formular

Enthalten sind Titel, Beginn/Ende (ohne Endzeit: 2 Stunden; ohne Uhrzeit: ganztägig), Veranstaltungsort mit Adresse
und in der Beschreibung der Link zur Veranstaltung. Die Stadt Villach liefert die genaue Adresse mit, beim
Regionskalender ist es oft nur der Ort.

## Verkehrsquellen

| Quelle | Inhalt |
|---|---|
| Stadt Villach (villach.at/verkehrsmeldungen) | Sperren, Umleitungen, Behinderungen im Stadtgebiet |
| EVIS.AT – ASFINAG, ungeplant | Unfälle, Staus, kurzfristige Sperren auf A2, A10, A11 |
| EVIS.AT – ASFINAG, geplant | Autobahn-Baustellen (nur die nächsten 14 Tage) |
| EVIS.AT – Kärnten, geplant/ungeplant | Baustellen und Sperren von Land Kärnten, Stadt Villach und ÖAMTC |
| EVIS.AT – Polizei Kärnten | Verkehrsmeldungen der Polizei |

EVIS.AT ist die offizielle Plattform der ASFINAG für Echtzeit-Verkehrsinformationen. Ihre RSS-Feeds sind ohne Anmeldung abrufbar.

- **Ortsfilter:** `config.json` → `traffic` → `region`. Fahrtrichtungen wie „Salzburg Richtung Villach“ oder „von Wien nach Villach“ werden vorher entfernt. So erscheint eine Tunnelsperre im Salzburger Land nicht, nur weil die A10 nach Villach führt.
- **Abgelaufene Meldungen** werden ausgeblendet.
- **Geplante Baustellen** erscheinen erst 14 Tage vor Beginn (`ahead_days`).

## Sport

- **Tabelle und Spielplan** kommen aus den offenen Datendateien, aus denen die Liga-Website www.ice.hockey selbst lädt. Eine Anmeldung ist nicht nötig. Die Saison wird automatisch bestimmt: Ab Juli gilt die neue Saison.
- **Floorball (VSV Unihockey):** Spiele, Ergebnisse und Tabellen von Herren und Damen kommen von vsv-unihockey.at (`scraper/sources/floorball.py`). Übernommen werden nur Spieldaten, keine Wappen, Fotos oder Namen. Ist die Seite nicht erreichbar, bleibt der letzte Stand. Abschalten: `config.json` → `sport` → `floorball` auf `false`.
- **Nächstes Heimspiel:** das nächste Spiel des VSV in der Villacher Stadthalle. Ein Spiel bleibt bis etwa drei Stunden nach Beginn sichtbar. Ist davor noch ein Auswärtsspiel, steht es klein darunter, ebenso das letzte Ergebnis.
- **Sportmeldungen:** der Feed des EC VSV und alle Villach-Meldungen aus dem News-Bereich, die nach Sport aussehen. Erkannt werden Sportrubriken in der Adresse (z. B. `/c-sport/`) und Schlagwörter wie VSV, Eishockey oder Fußball. Die Liste steht in `config.json` unter `sport` → `news_regex`.
- **Anderes Team:** In `config.json` → `sport` die `team_id` ändern (KAC = 2) und `team` auf das Kürzel setzen.

## Nachrichtenquellen

| Quelle | Feed | Filter |
|---|---|---|
| Stadt Villach | villach.at, News-RSS | alle Meldungen |
| MeinBezirk Villach | meinbezirk.at/villach/rss | alle, nur Schlagzeile und Link |
| MeinBezirk Villach-Land | meinbezirk.at/villach-land/rss | alle, nur Schlagzeile und Link |
| Kleine Zeitung | Villach-Ressort (RSS) | alle |
| Krone Kärnten | api.krone.at (Kärnten-RSS) | nur Villach & Umgebung |
| ORF Kärnten | rss.orf.at/kaernten.xml | nur Villach & Umgebung |
| Polizei Kärnten | Presseaussendungen der LPD (RSS des BMI) | nur Villach & Umgebung |

Einstellungen in `scraper/config.json` unter `"news"`:

- **`region`**: Ortsnamen, nach denen die Kärnten-weiten Feeds gefiltert werden (Villach und die Gemeinden von Villach-Land).
- **`exclude`**: Stellen, die *nicht* als Villach-Treffer zählen, z. B. „ins LKH Villach gebracht“, „von Villach kommend“, „Richtung Villach“, „aus dem Bezirk Villach“ oder „FF Villach“. So erscheint ein Unfall im Gailtal nicht nur deshalb, weil der Verletzte nach Villach gebracht wurde.
- **Homepage-Links auf den Menükarten:** Bei Lokalen mit eigener Website steht die Homepage in `config.json` (`website`).
- **`skip_titles`**: Titel, die immer ausgeblendet werden. Derzeit sind das die täglich nach oben geschobenen Dauerartikel von MeinBezirk zu Tankstellen und Apotheken.
- **`per_feed`** (10) und **`limit`** (60) begrenzen die Meldungen pro Quelle und insgesamt. **`max_age_days`** (7) blendet ältere Meldungen aus.

Weitere Hinweise:

- **Kurztexte bei Presseverlegern** (alle Quellen außer Stadt und Polizei, in der Konfiguration mit `"publisher": true` markiert): Der Kurztext stammt nur aus dem Feld, das der Verlag selbst in seinem RSS-Feed als Kurzbeschreibung verbreitet. Er wird nie aus dem mitgelieferten Volltext und nie von der Artikelseite genommen. Liefert ein Verlag keinen Kurztext, erscheint nur die Schlagzeile. Mit `"teaser": false` bei einer Quelle schaltest du den Kurztext dort ganz ab.
- Die Polizei-Meldungen haben im Feed keinen eigenen Link. Sie führen deshalb zur Übersicht der Presseaussendungen.
- Gleiche Meldungen (gleicher Link oder gleicher Titel) werden nur einmal gezeigt.
- Fällt ein Feed aus, erscheinen die anderen trotzdem. Der Ausfall steht in `status.json`.

## Aufbau (für Technik-Interessierte)

```
scraper/
  run.py            Startpunkt: holt alles, schreibt site/data/*.json
  config.json       Quellen und Einstellungen
  core.py           Abruf (höflich, mit Pausen), Text- und Preis-Hilfen
  sources/menus.py  villach.at, eigene Lokal-Seiten
  sources/info.py   Events (API der Stadt), Verkehr, RSS-News, YouTube
site/               die Website (HTML/CSS/JS, ohne Abhängigkeiten)
tests/              Tests mit gespeicherten Originalseiten:  python -m pytest -q
.github/workflows/  Zeitplan für GitHub Actions
```

Lokal ausprobieren (optional): `pip install -r requirements.txt pytest`, dann `python scraper/run.py`
und im Ordner `site` `python -m http.server` → <http://localhost:8000>.
