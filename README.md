# Planer

Home-Assistant-Integration für Tagesplan, Top 3, Eingang und wiederkehrende Aufgaben, für mehrere Personen.
Installation über HACS (Typ **Integration**). In die `configuration.yaml` muss nichts.

## Installation

1. HACS › Benutzerdefinierte Repositories › `https://github.com/Corineye/planer`, Typ **Integration**.
2. „Planer“ herunterladen, Home Assistant neu starten.
3. Einstellungen › Geräte & Dienste › Integration hinzufügen › **Planer**.
4. In der Seitenleiste erscheint „Planer“.

## Was es gibt (v0.11.0)

- **Aufbau wie in der Kalender-App** (v0.19): vier Reiter wie am Handy, mit denselben Farben und hell/dunkel nach Gerät.
  Die folgenden älteren Einträge nennen zum Teil noch die früheren Reiter.
  - **Kalender**: Monat, Woche, 3 Tage und Termine (die Tageskarten, vorher „Heute“).
  - **Schichten**: eigener Reiter mit Umschalter Ich, Linda, Gemeinsam.
  - **Planer**: Aufgaben, Einkauf, Notizen, Projekte. Die Aufgabenseite zeigt die nächsten sieben Tage mit Schicht, darunter Wichtig,
    Listen (= Bereiche), Heute, Demnächst, Ohne Datum und Erledigt. Der Stern setzt den ersten freien Rang 1 bis 3
    (höchstens drei pro Person und Tag) und bleibt beim Verschieben erhalten, wenn am neuen Tag einer frei ist.
    Notizen hängen als Pinnwand mit Ordnern, Projekte haben Banner und Vorlagen mit fertigen Schritten.
  - **Optionen**: die Einstellungen (nur für Administratoren).
  - Gespeicherte Daten, Sicherungen und die Befehle für die Kalender-App sind unverändert.
- **Heute** als Tageskarten für heute und die nächsten 14 Tage (Schichten oben, Termine und Aufgaben chronologisch). Überfälliges steht rot in der Heute-Karte, Aufgaben ohne Datum wandern unrot mit. Top 3 zuerst, „Heute erledigt“ darunter.
- **Filter** oben rechts: Personenknopf (C/L/G/Alle) neben Lupe und ⋯; Bereich, Sortierung und Ausblenden im ⋯-Menü unter „Filter“.
- **Kalender** kompakt (nur Uhrzeit und Titel, Details per Klick), Kalenderwoche im Kopf, Wochenraster am PC füllt die Fensterhöhe.
- **Schnelleingabe**: `morgen 15 Uhr !1 PETG bestellen #werkstatt @linda` oder `Müll rausbringen jeden Montag`.
  Erkennt heute/morgen/übermorgen, Wochentage, `24.12.`, `in 3 Tagen`, Uhrzeiten, `!1`–`!3`, `#bereich`,
  `@person`/`@gemeinsam` und Wiederholungen (täglich, jeden Montag, jeden Mo und Do, alle 2 Wochen, monatlich, jährlich).
- **Wiederholungen**: Abhaken setzt die Aufgabe auf den nächsten Termin (verpasste Termine werden übersprungen), optional mit Enddatum.
- **Mehrere Personen**: Jeder HA-Benutzer ist eine Person. Aufgaben gehören einer Person oder sind „Gemeinsam“.
  Unter „Einstellungen“ (nur Admin) legst du fest, wer zusätzlich die Aufgaben der anderen sieht.
- **To-do-Listen** in HA: `todo.planer_<name>` pro Person und `todo.planer_gemeinsam`. Damit funktionieren
  HA-App, To-do-Karten und Assist („Füge Brot zu Planer Gemeinsam hinzu“).
- **Dienst** `planer.hinzufuegen` für Automationen.
- **Bedienung**: Am Handy wischen (rechts = erledigt, links = morgen), jede Geste auch als Knopf.
  Taste `N` springt in die Schnelleingabe. Bildschirmleser bekommen Ansagen, alles ist per Tastatur erreichbar.

- **Kalender** (v0.2): Termine aller in HA eingebundenen Kalender (z. B. Google) in der Spalte „Kalender heute“
  und in „Demnächst“, dazu „Frei bis 22 Uhr“. Neue Termine über „Termin“ eintragen (auch ganztägig und wiederkehrend),
  Termine ansehen und löschen. Pro Person: welche Kalender sie sieht, wo sie eintragen darf, Standard-Kalender.
- **Erinnerungen** (v0.2): Push über die HA-App für Aufgaben mit Datum und für Termine ausgewählter Kalender.
  Standard 30 Min., 3 Std., 1 Tag vorher, pro Aufgabe änderbar, eigene Werte möglich. Knöpfe „Erledigt“ und „In 1 Stunde“.
  Handy pro Person unter „Einstellungen“ wählen. Aufgaben ohne Uhrzeit zählen ab 9:00 Uhr.

- **Woche** (v0.3): sieben Tage mit Terminen und Aufgaben, bis zu drei Wochenziele zum Abhaken, Wochen vor- und
  zurückblättern. Aufgaben am PC auf einen Tag ziehen, auch aus dem Eingang; am Handy und mit Tastatur über „Öffnen“ und Datum.
- **Gemeinsame Termine** (v0.3): In den Einstellungen einen Kalender für gemeinsame Termine wählen (z. B. „Linda und Corin“).
  Beim Termin „Gemeinsam“ wählen oder `@gemeinsam` tippen, dann landet er dort.

- **Woche wie Google Kalender** (v0.10): sieben Spalten Mo–So mit Ganztags-Zeile und Stundenraster. Termine und Aufgaben mit
  Uhrzeit als Blöcke nach Dauer, Schichten als farbiges Band hinter den Terminen, rote Jetzt-Linie. Am Handy passen alle sieben Tage ohne Seitwärts-Scrollen.
- **Monat neu** (v0.10): Am Handy der ganze Monat ohne Scrollen (einzeilig, „+n“ für den Rest), am PC alle Einträge mit Uhrzeit und Ort.
  Schichten als Kürzel-Chips in der Schichtfarbe unter dem Datum, Aufgaben mit leerem Kreis.
- **Schichtfarben** (v0.10): überall die Farbe aus dem Schichtplaner, Schrift automatisch hell oder dunkel.

- **Teilaufgaben** (v0.4): Checkliste in jeder Aufgabe, Fortschritt (z. B. 1/3) und „Nächster Schritt“ in der Liste.
  Bei wiederkehrenden Aufgaben werden die Teilaufgaben beim nächsten Termin wieder geöffnet.
- **Bereiche mit Farben** (v0.4): Arbeit, Lernen, Haushalt, Werkstatt, Privat … mit Farbstreifen und Filter.
  Farben unter „Einstellungen“ änderbar, neue Bereiche einfach mit `#name`.
- **Nächstes zuerst** (v0.4): Listen sind nach Fälligkeit sortiert (Datum, dann Uhrzeit, dann Top-Rang);
  die nächste Aufgabe ist in „Heute“ mit „Als Nächstes“ markiert.
- **Mehr Wiederholungen** (v0.4): werktags, am Wochenende, alle n Tage/Wochen/Monate/Jahre, mit Enddatum.

- **Kalender-Reiter** (v0.4.1): Monatsansicht und Wochenansicht zum Umschalten.
- **Hashtags** (v0.4.1): beliebig viele `#tags` pro Aufgabe, filterbar; das erste ist der Bereich.
- **Einkauf** (v0.5): Bring!-Listen (oder jede andere To-do-Liste in HA) im Reiter „Einkauf“. Artikel
  hinzufügen (`Milch, 2 Liter`), abhaken, löschen. Alles läuft über die HA-Dienste und ist sofort in der Bring!-App.
  Welche Listen erscheinen, stellt ein Admin unter Einstellungen › Einkaufslisten ein (Standard: alle Bring!-Listen).
- **Design** (v0.5): Liquid-Glass-Stil nach Apple-Vorbild, hell und dunkel nach Gerät, schwebende Tab-Leiste am Handy.

- **Zeitraster** (v0.6): Woche (heute oben, dann die nächsten 7 Tage) und Tages-Pop-up (Tag im Monat antippen)
  mit Stundenzeilen wie im Google-Kalender, ganztägige Termine oben, Blöcke nach Dauer. Bereich pro Person
  unter Einstellungen („Kalender-Raster ab/bis“).
- **Heute als Zeitleiste** (v0.6): Termine und Aufgaben mit Uhrzeit im Tagesverlauf mit „Jetzt“-Markierung.
- **Aufgaben-Reiter** (v0.6, vorher „Eingang“): alle offenen Aufgaben, gruppiert nach Überfällig, Heute, Demnächst, Ohne Datum.
  Überfälliges rot mit „Alle auf heute“.
- **Gesten und Rückgängig** (v0.6): rechts wischen = erledigt, links = verschieben (Morgen, Montag, Datum …).
  Nach Erledigen, Verschieben und Löschen erscheint „Rückgängig“. Auch in Einkauf (rechts gekauft, links löschen).
- **Suche** (v0.6): Lupe oder Taste `/` durchsucht Aufgaben, Termine und Einkauf.
- **Termin-Details** (v0.6): Beschreibung bleibt im Fenster, ab 3 Zeilen „Mehr lesen“, Links anklickbar, Ort öffnet Google Maps.
- **Eine Eingabeleiste** (v0.6): in jedem Reiter gleich und an derselben Stelle; in Einkauf landet der Text auf der Einkaufsliste.
- **Automatisch speichern** (v0.6): Änderungen in einer bestehenden Aufgabe (auch Notiz) werden sofort gespeichert, „Fertig“ schließt nur. Details öffnen ohne Tastatur.
- **Animationen** (v0.6): Pop-ups gleiten sanft auf und zu, Ansichten blenden ein, Abhaken mit kleiner Animation.

- **Woche kompakt** (v0.7): heute und die nächsten 7 Tage als Karten mit Terminen und Aufgaben als Chips.
  Antippen öffnet den Tag mit Stundenraster als Pop-up.
- **Termin ziehen** (v0.7): Im Tages-Pop-up ein Zeitfenster ziehen (PC) oder auf eine freie Stunde tippen (Handy),
  dann Titel eingeben und als Termin oder Aufgabe speichern. „Weitere Optionen“ öffnet das volle Formular.
- **Pop-ups** (v0.7): schließen beim Klick außerhalb.
- **Erinnerungen** (v0.7): Zeitpunkte direkt antippen (30 Min., 3 Std., 1 Tag …); neue Aufgaben haben keine Erinnerung, bis du eine wählst.
- **Kleinigkeiten** (v0.7): Eingabeleiste auch in Einkauf, gewählte „Wann“-Option farbig, Top 3 nur sichtbar, wenn es Top-Aufgaben gibt.

- **Heute neu** (v0.8): Der Reiter „Aufgaben“ ist in Heute aufgegangen. Links stehen Überfällig, Top 3, alle Aufgaben von heute
  (auch mit Uhrzeit und ohne Datum) und Demnächst. Rechts ist die Zeitleiste, die sich scrollen lässt und 14 Tage vorausreicht.
- **Kalender auswählen** (v0.8): Im Kalender oben über „Kalender“ wählt jede Person selbst, welche Kalender sie sieht.
- **Hashtags beim Bearbeiten** (v0.8): `#tag` im Titel wird auch nachträglich zu Bereich bzw. Hashtag.
- **Pop-ups** (v0.8): blitzen beim Schließen nicht mehr auf.
- **Zeitleiste** (v0.8.1): Datumsköpfe blenden die Einträge beim Scrollen weich aus. Unter Einstellungen pro Person
  in der Spalte „Zeitleiste“ wählen, welche Kalender dort erscheinen.
- **Aufgaben farbig** (v0.8.1): Aufgaben im Kalender sind in der Farbe ihres Bereichs hinterlegt (sonst blau) und haben einen kleinen Kreis.
- **Notizen** (v0.9): eigener Tab wie Apple Notizen. Erste Zeile = Titel, Checklisten zum Abhaken, Liste nach Datum
  gruppiert (Angeheftet, Heute, Gestern, …), (seit v0.19 Pinnwand) und zum Anheften/Löschen lange drücken oder ⋯. Speichert automatisch.
- **Bilder in Notizen** (v0.17): Fotos und Handzeichnungen aus der Kalender-App (ab 1.17) erscheinen im Planer in der Notiz.
  Zeichnen und Aufnehmen geht in der App, entfernen auch hier. Sehen kann ein Bild nur, wer auch die Notiz sieht.
- **Projekte** (v0.18): eigener Reiter mit Fortschritt, Zieldatum und Abschnitten. Schritte sind normale Aufgaben: Mit Datum
  stehen sie auch unter Heute und im Kalender, ohne Datum nur im Projekt. Vorhandene Aufgaben lassen sich über ⋯ › Projekt
  zuordnen. Die Kalender-App (ab 1.21) zeigt dieselben Projekte und legt neue aus Vorlagen an.
- **Schichtplan** (v0.9): Kalender › Schichten. Eigene Schichten anlegen (Name, Kürzel, Farbe, Zeiten, Pause), dann
  Tage per Stempel antippen. **Schichtrotation** (v0.16, wie in der Kalender-App): im Raster mit Wochenzeilen unten
  eine Schicht wählen und die Tage antippen, mehrere Rotationen mit Titel je Person (gespeichert im Planer). Dann
  „Tag 1 ist am“ und „Eintragen bis“ wählen (3/6/12 Monate), Vorschau prüfen und als einzelne Tage eintragen;
  vorhandene Schichten bleiben, außer man schaltet „überschreiben“ ein. „Zeitraum wiederholen“ trägt einen schon
  geplanten Zeitraum fortlaufend ein.
- **Schicht-Karte fürs Dashboard** (v0.16, wie das Schichten-Widget der Kalender-App): Dashboard bearbeiten ›
  Karte hinzufügen › „Planer: Schichten“ (`type: custom:planer-schicht-card`). `groesse: klein` (heute und morgen),
  `woche` (die nächsten 7 Tage) oder `gross` (`wochen: 2–6` ab dieser Woche, die Schichten der anderen Person als
  Streifen darunter), `naechste` (klein 2×2: nächste Schicht von dir und Linda) oder `woche_beide` (klein 2×2:
  7 Tage, eine Zeile pro Person), optional `titel`. Antippen öffnet den Planer. Wird von der Integration automatisch geladen. Plan pro Person: oben „Ich“/„Linda“ wählt, wessen Plan bearbeitet wird, „Alle“ zeigt beide.
  Schichten erscheinen in Zeitleiste, Woche, Monat und Tages-Pop-up und werden automatisch in den Kalender
  „<Vorname> Arbeit“ übertragen (oder einen anderen, unter „Kalender & Erinnerung“). Dort auch die Push-Erinnerung
  pro Person: am Vorabend zu einer Uhrzeit oder 30 Min. bis 3 Std. vor Schichtbeginn.
- **Schneller speichern** (v0.9): Änderungen an Aufgaben werden nach 300 ms gesichert, sofort beim Verlassen eines Feldes,
  beim Schließen und wenn die App in den Hintergrund geht.
- **Schichten anlegen** (v0.9.1): ein übersichtliches Formular pro Schicht (Name, Kürzel, Farbe, Uhrzeit, Pause, Kalender).
  „Schichten bearbeiten“ zeigt die Liste, Tippen öffnet die Schicht. Der heutige Tag ist im Kalender und bei den Schichten rot umrandet.
- **Eigene Schichtfarbe** (v0.9.2): neben den Standardfarben gibt es einen Farbwähler mit beliebiger Farbe.
- **Desktop-Kopfzeile** (v0.9.2): bei breitem Fenster sitzen die Reiter in der Kopfzeile, und Monat/Woche/Schichten stehen neben Heute und den Pfeilen.
- **Gemeinsames überall** (v0.9.2): Aufgaben mit „Gemeinsam“ erscheinen auch dann, wenn oben eine bestimmte Person (z. B. Linda) gewählt ist, nicht nur bei „Ich“.
- **Handy** (v0.9): größere Tippflächen, Verschieben-Knopf in jeder Zeile, Plus-Knopf weicht beim Scrollen aus,
  deckende Tab-Leiste, kompakter Tages-Dialog, Einstellungen speichern beim Schließen automatisch.
- **Sicherung** (v0.10): jede Nacht um 03:30 (und beim Start, falls die heutige fehlt) eine Kopie der Planer-Daten in `planer_sicherungen/` (die letzten 14). Einstellungen › Sicherung: „Jetzt sichern“ und „Wiederherstellen“ mit Bestätigung.
- **Schichten ohne Flackern** (v0.10): mehrere Schichten schnell nacheinander stempeln lässt nichts mehr verschwinden.
- **Aufgabenlisten sortieren und ausblenden** (v0.10): im „⋯“-Menü von Heute und Demnächst nach Fällig, Priorität, Bereich, Neueste zuerst oder A–Z sortieren und #Hashtags ausblenden („n ausgeblendet“ zeigt sie wieder). Gilt pro Person.
- **Gemeinsamer Kalender mit Einzel-To-dos** (v0.10): bei „Gemeinsam“ und „Alle“ zeigt der Kalender-Reiter auch die Aufgaben von Corin und Linda, mit Avatar.
- **Schicht-Statistik** (v0.10): Kalender › Schichten › „⋯“ › „Statistik …“: Arbeitsstunden, Schichtarten, Wochenenden, Nachtstunden, freie Tage und Vergleich zum Vormonat.
- **Verknüpfte Listen** (v0.15): Einstellungen › Verknüpfte Listen gleicht eine To-do-Liste aus Home Assistant mit dem Planer ab, zum Beispiel eine Alexa-Liste aus der Integration „Alexa Devices“. Einträge der Liste werden Aufgaben der gewählten Person; Abhaken, Wieder-öffnen, Umbenennen und Löschen wirkt in beide Richtungen. Bei „In beide Richtungen“ gehen neue Planer-Aufgaben der Person (ab dem Verknüpfen, optional nur aus einem Bereich) auch in die Liste. Abgleich sofort bei Änderungen und alle 2 Minuten. Schutz: verschwinden auf einmal mehr als 5 Einträge (oder ist die Liste leer), wird nichts gelöscht.

## Daten

Gespeichert in `.storage/planer.daten` (im HA-Backup enthalten), inklusive Notizen, Projekten und Schichtplänen.

Bilder aus Notizen liegen als Dateien im Ordner `planer_bilder` der Konfiguration und sind damit ebenfalls im HA-Backup
(nicht in den nächtlichen Planer-Sicherungen). Steht ein Bild 30 Tage in keiner Notiz mehr, wird es gelöscht.
Grenzen: 8 MB je Foto, zusammen 1 GB.

## Geplant

Assist-Sätze, Verknüpfung mit der Filament-Werkstatt.
