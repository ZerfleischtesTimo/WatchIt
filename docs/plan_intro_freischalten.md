# Plan: Einstieg, Tutorial und Freischalten

Auslöser: Playtest-Feedback vom 21.12.2026 (`docs/feedback/2026-12-21_playtest.md`). Entscheide in diesem Dokument sind von Claude getroffen und können vom User umgestossen werden.

## Einstieg (rund 60 Sekunden, überspringbar)

Ziel: Man weiss nach einer Minute, wo man ist, warum man hier ist und was der Turm bedeutet. Kein Textblock, keine Zwischensequenz mit Figuren.

1. Schwarz. Motorgeräusch, dann Stille. Eine Zeile: «Kettle Ridge, erster Tag der Saison.»
2. Aufblende am Landeplatz neben Abes Pickup, Blick zum Turm auf der Kuppe. Der Spieler kann sich sofort bewegen.
3. Das Funkgerät im Pickup knackt. Die Leitstelle (Stimme «Zentrale», vorerst nur Text) meldet sich in drei kurzen Sätzen:
   - Der Posten war zwei Jahre unbesetzt, der Turm ist heruntergekommen.
   - Die letzte Wächterin, Margit, hat ihn rot und creme gestrichen. Davon ist nicht viel übrig.
   - «Richte dich ein. Wenn du oben bist, melde dich über das Funkgerät.»
4. Eine Kiste auf der Ladefläche: Startausrüstung (Hammer, Pinsel, Taschenlampe, etwas Proviant). Aufheben ist der erste Handgriff.

Im Coop sehen alle denselben Einstieg; wer später beitritt, bekommt nur die Zeile mit dem Ort.

## Tutorial = die ersten Aufträge, vom Funk erzählt

Kein eigenes Tutorial-System. Die ersten Aufträge führen durch alles, und jeder hat einen Satz von der Zentrale, der sagt, wozu es gut ist. Texte kurz, in der Sprache einer Leitstelle, nicht in der Sprache eines Menüs.

| Nr. | Auftrag | Was man lernt | Satz der Zentrale |
|---|---|---|---|
| 1 | Geh zum Turm | Bewegen, Blick | «Der Turm steht auf der Kuppe. Schau ihn dir an.» |
| 2 | Hebe 6 Äste auf | Aufheben mit E | «Holz liegt überall. Nimm mit, was du tragen kannst.» |
| 3 | Öffne das Inventar, stelle 3 Bretter her | Inventar, Herstellen | «Bretter machst du dir selbst.» |
| 4 | Flicke den zweiten Treppenlauf | Reparieren | «Ohne Treppe kommst du nicht hoch.» |
| 5 | Baue eine Lagerkiste | Baumenü, Bauplan, Setzen | «Stell sie hin, wo du willst. Es ist dein Posten.» |
| 6 | Flicke den dritten Lauf und geh in die Kabine | Turm erleben | «Oben siehst du, wofür du hier bist.» |
| 7 | Stelle das Funkgerät auf und melde dich | Funk, Morgenmeldung | «Zentrale hört.» |
| 8 | Schau mit dem Fernglas nach Rauch und melde ihn | Kernaufgabe | «Wenn du Rauch siehst: Richtung peilen, melden.» |
| 9 | Schlaf eine Nacht | Tagesrhythmus | «Leg dich hin. Morgen um acht will ich dich hören.» |

Danach übernehmen die normalen Aufträge und das Anschlagbrett. Wer das Tutorial kennt, schaltet es in den Einstellungen ab («Einführung überspringen»); dann startet man mit Auftrag 9 als erledigt.

Hinweise zur Bedienung erscheinen nur beim ersten Mal und nur als Taste am Gegenstand («[E] aufheben», «[Tab] Inventar»), nie als Fenster.

## Freischalten

Leitidee: Man schaltet frei, indem man seinen Dienst tut, nicht indem man Material mahlt. Drei Quellen, alle schon in den Daten angelegt (`unlock` in `furniture.json` und `buildparts.json`):

1. **Rang (Vertrauen der Leitstelle).** Gute Meldungen, Morgenmeldung, ruhige Tage geben Vertrauen. Jeder Rang öffnet eine Gruppe im Baumenü: Anwärter = Grundausstattung (Feldbett, Lagerkiste, Stuhl, Tisch, einfache Wände und Böden), Ranger = Wohnliches (Holzbett, Sessel, Ofen, Fenster mit Glas), danach Technik.
2. **Turmstufe.** Wer den Turm instand setzt, darf ihn erweitern: Stufe 1 (begehbar, Funk steht) öffnet Balkon und Geländer, Stufe 2 Anbauten und die zweite Treppe, Stufe 4 Strom (Lichterkette, Kamerapult).
3. **Fundstücke.** Kassetten und Kataloge, die im Wald liegen (alte Lager, Margits Verstecke), öffnen einzelne Dinge mit Charakter: Hängematte, Blitzhocker, Farben. Das gibt dem Erkunden einen Grund.

Gutschriften (CR) kaufen Material und Werkzeug am Anschlagbrett, aber keine Baupläne. So bleibt Geld nützlich, ohne dass man Fortschritt kauft.

Im Baumenü steht jedes gesperrte Teil mit Schloss und einem Halbsatz: «ab Rang Ranger», «ab Turmstufe 2», «Katalog fehlt».

## Stand (22.12.2026)

Gebaut:

- **Einstieg** (`godot/src/Core/IntroService.cs`, Werte `tuning.intro`): Schwarzblende mit «Kettle Ridge, erster Tag der Saison.», Aufblende am Landeplatz mit Blick zum Turm (der Spawn war schon so), nach kurzer Stille die drei Sätze der Zentrale. Man kann sich von Anfang an bewegen. Esc oder Leertaste beenden die Blende und verwerfen die drei Sätze. Nur bei neuem Spiel, nie nach dem Laden, nie headless, mit `--bot`, `--no-intro`, `--play`, `--capture`, `--quit-after`, `--quest` oder `--tutorial-done`; `--intro` erzwingt ihn für Bilder. Wer am ersten Tag später beitritt, bekommt nur die Zeile zum Ort.
- **Funk-Einblendungen** (`godot/src/UI/RadioCaption.cs`): Tafel unten Mitte über der Hotbar, Sprecher und ein Satz, Warteschlange, Lesedauer aus der Textlänge. `RadioCaption.Say(sprecher, textschlüssel, werte…)`. Die Ansagen des Tages (13:30, 14:00, 20:00) und «Irgendwo steigt Rauch auf» laufen jetzt darüber.
- **Aufträge** (`data/quests.json`, `QuestService`): elf Einführungs-Aufträge mit je einem Satz der Zentrale (`radio`), zwei davon mit Antwort beim Abschluss (`radio_done`), fünf mit einem Bedienhinweis (`hint`, Tasten aus der Belegung). Neue Zielart `reach` mit Orten `tower` und `cabin`. Funksatz und Hinweis fallen nur, wenn ein Auftrag im laufenden Spiel aktiv wird, nicht nach dem Laden und nicht für Nachzügler.
- **Überspringen:** Einstellung `game/skip_intro` (Standard aus) und Dev-Argument `--tutorial-done`: kein Einstieg, das neue Spiel beginnt bei Auftrag 12 (`axe`).

Abweichungen von der Tabelle oben, mit Grund:

| Tabelle | Gebaut | Grund |
|---|---|---|
| 2: 6 Äste | 8 Holz | Der zweite Treppenlauf kostet 4 Bretter (8 × 0.5), das sind 8 Holz. Mit 6 Holz bliebe man vor der Treppe stehen. |
| 3: 3 Bretter | 4 Bretter | Gleicher Grund. |
| (fehlt) | 4: 2 Kleinteile aus einer alten Kiste | Der Treppenlauf kostet zusätzlich 2 Kleinteile. Ohne diesen Schritt weiss ein neuer Spieler nicht, woher sie kommen. Im Sammelradius liegen 6 alte Kisten mit je 2 bis 4 Stück. |
| 6: dritter Lauf und Kabine | zwei Aufträge (`repair_stair_3`, `reach_cabin`) | Ein Auftrag hat genau ein Ziel. |
| 7: Funkgerät aufstellen und melden | `checkin` als Auftrag 11 nach dem Schlafen, `radio_station` als Auftrag 15 nach der Einführung | Die Funkstation verlangt vorher Strebe und drei Dielen und kostet mit ihnen 32 Holz, 12 Kleinteile und 2 Schrott; zusammen mit den Treppen sind das 16 Kleinteile bei 12 bis 24 im Sammelradius (Kisten wachsen nicht nach). Das ist kein Schritt für die erste Viertelstunde. Melden kann man von Anfang an am Feldfunkgerät am Turmfuss. Die Morgenmeldung geht nur von 08:00 bis 10:00, also in den Spielminuten 2 bis 4; am ersten Tag ist das Fenster zu, bevor man beim Turm ist. Der Satz zum Schlafen kündigt sie für den nächsten Morgen an. |
| 8: mit dem Fernglas | ohne Fernglas | Ein Fernglas hat man am Anfang nicht. Der Tutorial-Brand (Tag 1, 15:00) liegt im Nah-Ring und ist mit blossem Auge zu sehen. |
| Hinweis als Taste am Gegenstand | Hinweis in der Funk-Tafel, Sprecher «Hinweis» | Die Taste am Gegenstand zeigt das HUD ohnehin. Der Hinweis nennt zusätzlich, was man dort tut. |

Kosten je Schritt, geprüft gegen `buildparts.json`, `furniture.json`, `tower.json` (`repair_cost_share` 0.5) und `world.json` (im Sammelradius 30 Asthaufen mit je 2 bis 3 Holz, täglich neu; 6 alte Kisten; 4 Schrotthaufen): Bretter 8 Holz · Lauf 2: 4 Bretter, 2 Kleinteile · Lagerkiste: 4 Bretter (8 Holz) · Lauf 3: 4 Bretter (8 Holz), 2 Kleinteile. Bis in die Kabine sind das 24 Holz und 4 Kleinteile, also 8 bis 12 Asthaufen und 1 bis 2 Kisten. Der Selbsttest prüft, dass die Aufträge vor dem Treppenlauf dessen Kosten decken.

Belohnungen bleiben bei zusammen 4 V und 20 CR (höchstens zwei Tagesdienste). `reach_tower` und `reach_cabin` geben nichts. Die Sim liest `quests.json` nicht.

Nicht gebaut:

- **Pickup mit Funkgerät als Ort.** Der Funk kommt als Einblendung, nicht aus dem Wagen.
- **Startkiste auf der Ladefläche.** Es gibt keine Startausrüstung; der erste Handgriff ist der Gang zum Turm.
- **Motorgeräusch** in der Schwarzblende (kein Klang vorhanden).
- **Freischalten über Fundstücke**, Rang und Turmstufe als Gruppen im Baumenü: nur geplant (Abschnitt Freischalten).
- **Schalter im Einstellungsmenü.** Die Einstellung gibt es (`set game/skip_intro true` in der Konsole), der Text `SET_SKIP_INTRO` liegt bereit; die Zeile in `MainMenu.BuildSettingsRows` fehlt noch.
- Im HUD steht beim Abschluss von `reach_tower` «+0 Vertrauen · +0 Gutschriften». Die Zeile sollte Belohnungen von 0 weglassen (`DebugHud.Quests.cs`).

## Offen

- Stimme der Zentrale (Sprecher oder nur Text) ist ein User-Entscheid, siehe Marketing-Plan.
- Der Einstieg braucht den Pickup am Landeplatz als Ort mit Funkgerät; heute steht dort nur das Modell.
