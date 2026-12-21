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

## Offen

- Stimme der Zentrale (Sprecher oder nur Text) ist ein User-Entscheid, siehe Marketing-Plan.
- Der Einstieg braucht den Pickup am Landeplatz als Ort mit Funkgerät; heute steht dort nur das Modell.
