# Änderungen

## 2027-01-02 – Eigene Domain villach-kompakt.at

- Die Seite läuft unter https://villach-kompakt.at. Die alte GitHub-Adresse und `www.` leiten dorthin weiter, ebenso `villachkompakt.at` (Weiterleitung bei INWX).
- Domain bei GitHub bestätigt (TXT-Eintrag bei INWX, bitte nicht löschen). Eingetragen ist sie in den Pages-Einstellungen des Repositorys.
- Kennung der Abrufe, Story-Bild und Quellen-Verzeichnis nennen die neue Adresse.

## 2027-01-02 – Statistik zählt auch Klicks

- GoatCounter zählt zusammengefasst, welche Lokale, Filter, Küchen und Links angetippt werden (Ereignisse wie „Anruf: …“, „Küche: Pizza“).
  Weiterhin ohne Cookies. Nie gezählt: Notruf, Ärztenotdienst, Apotheke, Suchbegriffe, „Mein Gericht“-Stichwörter, einzelne Favoriten, Standort.
- Herkunft messen: Links mit `?campaign=instagram` (oder `whatsapp`, `qr-…`) erscheinen in GoatCounter unter „Campaigns“.
- Impressum ergänzt. Test: `tests/browser_klicks.py`.

## 2027-01-02 – Impressum neu gegliedert

- Quellen nach Themen zusammengefasst statt über 40 Einzelzeilen; offene Daten stehen mit Lizenz und Link extra. Datenschutz in kurzen Punkten.
  Am Computer zweispaltig. Der Inhalt der Pflichtangaben ist unverändert.

## 2027-01-02 – Menü: Küche wählbar, einheitliche Formatierung, neuer Name

- Der Bereich „Mittag“ heißt jetzt „Menü“ (Navigation, Seitentitel, Startseite, Karte). Die Adresse `#mittag` bleibt, alte Links funktionieren.
- **Küche:** Jedes Lokal hat Kategorien (z. B. Italienisch, Pizza, Griechisch), mehrere sind möglich. Filter mit Mehrfachauswahl bei den Menüs und
  bei „Jetzt geöffnet“, die Suche findet sie auch. Grundlage sind die Angaben in OpenStreetMap; rund 45 Lokale sind mit ihrer Website oder
  Speisekarte abgeglichen (`kueche` in `scraper/gastro.json`).
- **Formatierung** (`scraper/formatierung.py`): überall Name des Gerichts fett, Beilagen grau. Suppe und Hauptspeise sind getrennt, Gänge heißen
  einheitlich Vorspeise, Hauptspeise, Dessert. Ein Preis für das ganze Menü steht oben beim Lokal, nicht mehr beim letzten Gang.
- **Fehler behoben:** Gasthof Gasser – der Preis der linken Spalte wurde dem rechten Gericht zugeordnet.

## 2027-01-02 – Mittag ohne Lücken am Computer

- Die Lokal-Karten stehen nicht mehr in starren Reihen, sondern rücken in die jeweils kürzeste Spalte nach (`stapeln()` in `site/app.js`).
  Beim Aufklappen behalten alle Karten ihre Spalte. Am Handy bleibt es bei einer Spalte. Test: `tests/browser_mittag.py`.

## 2027-01-02 – Öffnungszeiten geprüft, Zauchnerwirt entfernt

- **Fehler behoben:** Angaben wie „Mo, We-Fr …“ (Leerzeichen nach dem Beistrich) wurden als „Montag rund um die Uhr“ gelesen.
  Betroffen waren Pizzeria Aroma, 29er und Der Stadtwirt.
- **Neue Sperre:** Mehr als 20 Stunden am Tag gelten nur noch bei ausdrücklichem „24/7“, sonst steht „Zeiten nicht bekannt“.
- Zeiten vieler Lokale mit deren Websites verglichen und berichtigt oder ergänzt, Quelle je Lokal in `scraper/gastro.json`.
  BILLA Marktküche und XXXLutz Restaurant zeigen die Zeiten des Marktes bzw. Möbelhauses, mit Hinweis.
- Neues Feld `gilt_bis` für befristete Angaben; Winterpause auch ohne bekannte Öffnungszeiten.
- Entfernt: Gasthof zum Zauchnerwirt (Küche geschlossen, kein Abruf mehr), da Mario (dauerhaft geschlossen).

## 2027-01-02 – Alle Lokale und „Jetzt geöffnet“

- Mittag: neue Ansicht „Jetzt geöffnet“ mit allen Lokalen in Villach, egal ob mit Mittagsmenü. Gruppen: geöffnet, öffnet heute noch,
  geschlossen, Zeiten nicht bekannt; Filter Restaurants, Cafés, Imbiss, Bars, Eis; Suche, Favoriten und „In der Nähe“ gelten auch hier.
  Aufgeklappt: Zeiten der nächsten sieben Tage, Anruf, Website, Karte.
- Startseite: Schnellzugriff „Jetzt geöffnete Lokale“. Karte: neue Ebene „Alle Lokale“; der gewählte Punkt liegt nie unter den Angaben.
- Daten: OpenStreetMap (ODbL), einmal pro Woche; berichtigt und ergänzt in `scraper/gastro.json` mit Quelle und Prüfdatum.
  Feiertage, Betriebsurlaub und Saisonbetrieb sind berücksichtigt (`scraper/sources/gastro.py`).

## 2027-01-02 – Neues, einheitliches Design

- Alle Bereiche und das Impressum haben denselben Aufbau: gelber Kopf mit Farbsymbol, Titel und Filterzeile, darunter weiße
  Karten mit gleich gebauten Zeilen (links Zeit, Preis oder Datum, rechts Titel, Zusatz und Knöpfe).
- Menü: am Handy unten (Heute, Mittag, Karte, Termine, Mehr), am Computer links mit allen Bereichen. „Events“ heißt jetzt „Termine“.
- Ein Symbolsatz (`site/icons.svg`) statt Emojis. Schrift Atkinson Hyperlegible Next (SIL OFL), liegt im Repository, kein Abruf bei Google.
- Hell, Dunkel und Automatisch wie bisher; der Knopf gilt jetzt auch im Impressum (`site/thema.js`).
- Karte: graue Karte von basemap.at als Standard, an das Farbschema angepasst; OpenStreetMap und Luftbild zur Auswahl.
  Punkte in den Bereichsfarben, nahe Punkte mit Zahl zusammengefasst, Angaben in einer Karte am unteren Rand, dazu eine Ortsliste.
- Termine: Filter Alle, Heute, Morgen, Laufend. Verkehr: Filter Stadt, Umland, Autobahn, Tanken; Angekündigtes steht getrennt,
  abgelaufene Meldungen („noch bis 18. Dezember“) werden ausgeblendet. News nach Tagen gruppiert.
- **Mittagsmenüs auch am Wochenende und an Feiertagen:** Der Abruf läuft jetzt täglich. Samstag und Sonntag stehen in der
  Vorschau, sobald ein Lokal dafür ein Menü hat. Reine Öffnungszeiten und Grüße („10.00 - 20.00 geöffnet“, „Samstag, Sonntag geöffnet“, „Happy New Year“)
  gelten nicht als Gericht, Geschäfte (BILLA, INTERSPAR) am Sonntag als geschlossen.
- Bacherwirt: Die Jahreszahl aus der Überschrift („2026“) erscheint nicht mehr als Gericht.
- Neuer Browser-Test `tests/browser_design.py` für alle Bereiche, Hell/Dunkel und drei Breiten.

## 2026-12-30 – Fleischerei Fruhmann wieder dabei

- Der SB-Mittagsteller der Fleischerei Fruhmann (Wernberg) kommt jetzt direkt von fruhmann.at. Der Monatsplan steht dort
  als Bild; gelesen wird per Texterkennung nur der jeweilige Tag, auf der Karte steht deshalb „Aus Bild“.
- Passen Woche, Zahl der Zeilen oder Wochentag nicht zusammen, wird kein Menü gezeigt statt eines falschen.

## 2026-12-24 – Impressum vor Bots geschützt

- Name und E-Mail-Adresse stehen nicht mehr lesbar im Quelltext, sondern werden erst im Browser eingesetzt.
- Suchmaschinen werden per „noindex“ gebeten, die Impressum-Seite nicht aufzunehmen. Die Startseite bleibt auffindbar.

## 2026-12-22 – Startseite am Computer neu, Floorball

- Startseite ab 760 px Breite: links Sport, Termine, Mittagsmenüs, Nachrichten, Kino, rechts Apotheke, Arzt, Verkehr und Sprit.
  Zur Mittagszeit stehen die Menüs ganz oben. Kacheln sind nur noch so hoch wie ihr Inhalt; die Seite nutzt bis zu 1240 px.
- Sind heute kaum noch Termine oder keine Kinovorstellungen übrig, zeigen die Kacheln das Programm von morgen.
- Neu: Floorball von VSV Unihockey (Herren und Damen) mit nächsten Spielen, letzten Ergebnissen und Ligatabellen im Reiter
  Sport, dazu eine Zeile in der VSV-Kachel und eine eigene Kachel an Spieltagen. Quelle: vsv-unihockey.at.

## 2026-12-22 – Spritpreise in zwei Spalten

- Diesel und Super 95 stehen auch am Handy nebeneinander; Tankstelle und Adresse in eigenen Zeilen, „jetzt zu“ neben dem Preis.

## 2026-12-22 – Apotheken-Kachel ruhiger

- Startseite: sichtbar ist nur die Apotheke, die gerade Dienst hat; die nächsten Tage lassen sich ausklappen.
  Der Hinweis auf den berechneten Dienst steht klein in der Quellenzeile statt in Rot.

## 2026-12-22 – Weniger und treffendere Quellen-Warnungen

- „Keine Wetterwarnung“ gilt nicht mehr als Ausfall; gemeldet wird nur noch, wenn die Abfrage selbst scheitert.
- Benachrichtigung nur, wenn eine Quelle neu ausfällt oder alles wieder läuft. Mittagsmenüs werden bei Fehlern erst
  gemeldet, wenn der letzte gute Stand zwei Werktage alt ist.
- Primavera: Die Karte auf der Website stammt vom 7.–11. Dezember. Veraltete Karten lösen dort keine Meldung mehr aus;
  eine neue Karte erscheint weiterhin automatisch.

## 2026-12-22 – Menükarten aufgeräumt

- Fußzeile der Menükarten: „Website“, „Karte“ und Herkunft („Aus Bild“, „Stand …“) in einer Zeile, Menüpreis oben neben
  dem Lokalnamen. Hinweis zu Heiligabend und Silvester einmal über der Liste statt auf jeder Karte.
- Brunch, Buffet und Frühstück werden nicht mehr automatisch als vegetarisch markiert.

## 2026-12-22 – Lokale ohne Menü eingeklappt

- Reiter Mittag: Lokale ohne Mittagsmenü sind standardmäßig eingeklappt und lassen sich oben neben der Anzahl oder unter
  den Menüs ein- und ausklappen. Bei Suche und Favoriten-Filter werden passende Lokale direkt gezeigt.

## 2026-12-22 – Produkte von hier

- Neue Seite „Produkte von hier“ mit 18 Herstellern aus Villach und Umgebung: Kurztext, Adresse, Telefon, Website, Karte
  und Route, filterbar nach Art. Erreichbar über eine Kachel auf der Startseite, dazu eine Kartenebene; kein eigener Reiter.
- Daten von Hand in `site/data/orte.json` → `produkte`. Bewusst ohne Öffnungszeiten, Preise, Fotos und Bestellung.

## 2026-12-22 – Alle Lokale in der Übersicht, Apotheken-Ersatzquelle, Nachrichtenquellen

- Reiter Mittag: jedes bekannte Lokal steht an jedem Werktag in der Liste. Ohne Menü trägt es einen Text, z. B.
  „Geschlossen“, „Ruhetag“, „Betriebsurlaub“, „Kein Mittagsmenü“, „Noch kein Menü veröffentlicht“ oder „Website gerade
  nicht erreichbar“ (`scraper/uebersicht.py`). „x Menüs gefunden“ zählt nur echte Menüs.
- Fällt eine Website aus, bleibt auch in der Vorschau das zuletzt gelesene Menü stehen.
- Apotheke im Dienst: zweite Quelle ohne Abruf – die Dienstreihenfolge laut gedrucktem Nachtdienstkalender Villach 2026.
  Sie springt bei Ausfall ein und dient als Gegenprobe (November 2026 bis Februar 2027: 120 von 120 Tagen gleich).
  Neu: Gerlitzen Apotheke (Treffen) als zweite Dienstapotheke, wenn die Marien-Apotheke Dienst hat; Beginn an
  Feiertagen richtig (8 Uhr); Telefonnummer der Kreis-Apotheke korrigiert.
- Nachrichten: „5 Minuten“ entfernt (Anbieter lehnt Abrufe ab), MeinBezirk nur noch mit Schlagzeile und Link.

## 2026-12-22 – Feiertags-Prüfung und genauerer Sportfilter

- Neu `scraper/feiertage.py`: kennt alle gesetzlichen Feiertage (auch die beweglichen, jedes Jahr automatisch) sowie
  Heiligabend und Silvester. Grüße und Hinweise („Fröhliche Weihnachten!“, „geöffnet“) gelten nicht mehr als Gericht,
  sondern stehen unter „kein Menü“. Menüs an diesen Tagen tragen den Hinweis „bitte beim Lokal nachfragen“.
  BILLA und INTERSPAR sind an Feiertagen geschlossen (`holiday_closed`, Ausnahme 8. Dezember).
- Stadtschenke, Bellini, Bacchus: Karte wird auch in Feiertagswochen ohne „Freitag“ gefunden.
- Ausfall-Warnung zählt Feiertage nicht mehr als Werktage; erledigte Teil-Ausfälle verschwinden aus `status.json`.
- Sportfilter: Berufswettbewerbe, Wirtschafts-/Politikteil und Vereinsfinanzen („Spendenaktion“, „Existenz“) bleiben
  bei den Nachrichten (`not_regex`, `not_url_regex`).

## 2026-12-22 – mittag.at vollständig entfernt

- Kein Abruf und kein Link mehr zu mittag.at (AGB 5.1 untersagt automatisches Auslesen): Quelle, Programmteil, Testdaten
  und Hinweise im Fußbereich sind gelöscht. Ein Test verhindert, dass die Adresse wieder auftaucht.
- Es entfallen FantasTisch, Restaurant Jagersberg und Fleischerei Fruhmann (keine eigene lesbare Quelle).
  INTERSPAR kommt über die Mittagsmenü-Seite der Stadt; interspar.at und Moser's Nudelküche (Texterkennung) folgen.
- Doppelter Eintrag „Stern“ entfällt damit.
- Quellen-Verzeichnis: Status „entfernt“ für mittag.at (bleibt zur Nachvollziehbarkeit stehen).

## 2026-12-21 – Quellen-Verzeichnis

- Neu: `site/data/quellen.json` mit 46 Einträgen (alle vom Scraper abgerufenen Quellen, eigene Daten, Dienste, reine Links).
  Ergebnis der Prüfung: 4 freie Lizenzen (MET Norway, GeoSphere, OpenStreetMap-Kacheln, basemap.at), 35 ohne ausdrückliche
  Regelung, **2 Konflikte**: mittag.at (AGB 5.1 untersagt automatisches Auslesen) und MeinBezirk (Crawler untersagt,
  Weiterverwendung nur mit schriftlicher Zustimmung).
- Test `tests/test_quellen.py`: jede abgerufene Adresse muss im Verzeichnis stehen; Pflichtfelder und Datumsformat.
- Quellen-Warnung (`check_sources.py`) meldet zusätzlich fällige Prüfungen und Quellen mit Status „konflikt“.
- Quellenangaben korrigiert: GeoSphere jetzt wie vorgeschrieben „Datenquelle: GeoSphere Austria - https://data.hub.geosphere.at“,
  MET Norway mit Link zur Lizenz CC BY 4.0.
- Impressum: Abschnitt „Datenquellen“ mit Liste der Anbieter (aus dem Verzeichnis) und Hinweis auf Entfernung auf Wunsch.

## 2026-12-21 – Nachrichten ohne Sport, „Augen auf!“

- Sportmeldungen erscheinen nur noch im Reiter Sport: der Scraper markiert sie in `news.json` („sport“),
  die Seite blendet sie bei Nachrichten und auf der Startseite aus (zusätzlich alles, was im Sport-Reiter steht).
- Sport-Erkennung erweitert (u. a. Radsport/Vuelta, Olympia, Welt-/Europa-/Staatsmeister, Medaillen, Play-offs,
  Torhüter, Ski-/Snowboard-, Wassersport); „Meisterin“ zählt nicht mehr (Bäckermeisterin u. Ä.).
- Schnellzugriffe → Stadt-Service: „Augen auf! Mangel melden“.

## 2026-12-21 – Etappe 2: Sport & Freizeit

- Neuer Bereich „🏃 Sport & Freizeit“ im Reiter Sport mit 14 geprüften Angeboten (nur offizielle Seiten):
  Eiszeit am Rathausplatz, Publikumseislauf Stadthalle (Tarife), KärntenTherme (Online-Ticket), Strandbäder
  Silbersee, Vassacher See, Magdalensee, Kletterhalle, Boulderwand, Villacher Alpen Arena, Naturpark Dobratsch
  (Schnee-/Loipenbericht, Webcam, Winterbus), Gerlitzen (geöffnete Lifte & Pisten, Skiticket, Webcams),
  Radwege, Sportvereine (inkl. Broschüre für Kinder), Hallen- und Turnsaalvermietung.
- Filter nach Sportart, „Gratis“ und „Für Familien“; Sporttermine (heute / morgen / 7 Tage) automatisch aus den
  Veranstaltungen (Eishockey, Publikumseislauf, Schwimmen, Yoga, Läufe …).
- Kartenebene „🎾 Sport“ zeigt jetzt auch diese Orte; „🗺 Karte“ springt direkt hin.
- Sprungleiste oben im Reiter Sport (VSV & Tabelle · Platz buchen · Sport & Freizeit); Startseiten-Kachel verlinkt
  zusätzlich „Eis, Baden, Berg …“.
- Rechtliches: keine Ergebnisse von Flashscore o. ä.; Live-Liftstatus der Gerlitzen wird nicht ausgelesen,
  sondern direkt verlinkt. Daten von Hand gepflegt in `site/data/orte.json` → `freizeit`.

## 2026-12-21 – Menü-Korrekturen

- Fällt die Website eines Lokals aus, bleibt ein schon gelesenes Menü für heute stehen (aus einem früheren Lauf
  oder der Vorschau vom Vortag) – mit Hinweis „Stand … Uhr · Original“.
- Lokale, deren Karte gar nicht lesbar war, verschwinden nicht mehr still: im Reiter Mittag steht ein Hinweis
  „Menü gerade nicht abrufbar“ mit Link zur Website.
- Hanschur: Tagesgerichte-PDF wird über die Beschriftung gefunden (auch „weihnacht_26.pdf“); „Montag: 1. …“ ist
  eine Nummer, kein Datum; Zeitraum „21.12.2026 und 23.12.2025“ (Jahres-Tippfehler) wird erkannt.
- Silbentrennung: vor Großbuchstaben bleibt der Bindestrich („Erbsen-Reis“).
- SEVEN FOUR EIGHT: Link „Lunch-Updates per WhatsApp“ auf der Karte (nur https-Links werden angezeigt).
- Hinweis: 748, M&W, BILLA und Josef waren am 21.12. nur vorübergehend nicht erreichbar und ab 10:20 Uhr wieder da.
- Tests: 64 (neu: Hanschur-Weihnachtskarte, letzter Stand, nicht abrufbare Lokale).

## 2026-12-21 – Etappe 1: Startseite „Villach auf einen Blick“

- Kacheln ordnen sich nach Tageszeit, Wochentag, Feiertag und Relevanz (österreichische Feiertage werden selbst berechnet).
- Neu: Wochenendtipps (Do ab 15 Uhr bis Sa), „Sport & Freizeit“ mit Sprung zu „Platz buchen“ (Filter Tennis/Padel), Schnellzugriffe
  zu offiziellen Seiten der Stadt Villach, Kärntner Linien und ÖBB sowie eine Notrufleiste (112, 144, 122, 133, 140, 141, 1450, 1455).
- VSV-Kachel: am Spieltag weit oben, bei Heimspielen mit Ticket-Link.
- Hinweis „⏳ Stand … – evtl. nicht aktuell“, wenn Wetter, Verkehr, Nachrichten, Events, Sport oder Menüs älter als erwartet sind.
- Desktop: keine Lücken mehr im Kachelraster.
- Tests: 62 Parser-Tests; Browser-Tests der Startseite zu sechs Zeitpunkten (Werktag früh/mittag/abend, Heiligabend, Christtag,
  Stefanitag) auf Handy- und Desktop-Breite, ohne JavaScript-Fehler; Sprung „Padel“ → gefilterte Platzliste.

## 2026-12-20

- Sport: Abschnitt „Platz buchen“ (Tennis, Padel; Villach, Annenheim, Faaker See) und Kartenebene 🎾.
- Nudelfabrik entfernt.
