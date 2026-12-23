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

Leitidee (User, 21.12.2026: «kein Survival-Game, ein Tower-Dings»): Der Reiz ist, den Aussenposten auszubauen und zu verschönern. Im Baumenü sieht man von Anfang an alles; was gesperrt ist, trägt ein Schloss und einen Halbsatz, der sagt, wie es aufgeht. Keine Sperre ohne Weg, den es heute im Spiel gibt.

Vier Wege, alle in den Daten (`unlock` am Möbel oder Bauteil in `furniture.json` / `buildparts.json`, Kurve in `progression.json → unlocks`):

1. **Rang** (`unlock.rank`): Vertrauen der Leitstelle. Öffnet die grossen Gruppen.
2. **Turmstufe** (`unlock.tower_stage`): Wer den Turm instand setzt, darf ihn schmücken.
3. **Bestellung** (`unlock.catalog`): Musterbücher und Sets am Anschlagbrett. Sie liegen nicht in der Kiste, sie gelten mit der Lieferung am nächsten Morgen, einmal für die ganze Gruppe.
4. **Fundstück** (`unlock.find`): alte Baupläne in alten Kisten (`junk_crate`). Jede geleerte Kiste hat 25 % Chance auf den nächsten Plan, spätestens die vierte seit dem letzten Fund liefert ihn. Vier Pläne in fester Reihenfolge, 26 Kisten in der Welt (16 reichen sicher).

### Kurve (Stand 22.12.2026, gebaut)

| Wann | Wie | Geht auf | Schloss-Text |
|---|---|---|---|
| Start | – | Dielenboden, Rundholzboden, Bretterwand, Blockbohlenwand, Brüstungswand, Verandapfosten, Veranda mit Brüstung, Wände mit Fenster- und Türöffnung, Brettertür, Fensterladen, Einfachfenster, Sprossenfenster, vernagelte Bretter, gerade Treppe, Holzgeländer · Feldbett, Lagerkiste, Stuhl, Tisch, Kartentisch, Feuerpeiler-Sockel, Petroleumlampe | – |
| Turmstufe 1 «Begehbar» (Tag 2) | Treppen, Strebe, Dielen, Funkstation | Seilgeländer, Hutständer, Topfpflanze | «ab Turmstufe 1» |
| Turmstufe 2 «Unterschlupf» | Dach flicken, Kabine dicht (Wände heil, Fenster verglast oder vernagelt), Bett im Turm | Blechwand, Metallgeländer | «ab Turmstufe 2» |
| Turmstufe 3 «Wachstation» | Rang Feuerwächter, 10 verglaste Fenster, Kartentisch, Feuerpeiler-Sockel | Glastür, Fachwerkwand (später: Wendeltreppe, Blitzableiter, Balkonzelle) | «ab Turmstufe 3» |
| Turmstufe 4 «Ausgebaut» | Boden und Geländer des Umgangs vollständig, Wohnlichkeit 30 | Ohrensessel (später: Dachausguck, Solarhalterung, Lichterkette, Kamerapult) | «ab Turmstufe 4» |
| Turmstufe 5 «Hauptwache» | Rang Oberwächter, 16 verglaste Fenster, Holzofen, 3 Lagermöbel, Wohnlichkeit 50 | Feuerfeste Truhe | «ab Turmstufe 5» |
| Rang 1 Feuerwächter (10 V, Tag 2) | Dienst tun | Schindelwand, Holzbett, Holzofen (später: Satteldach) | «ab Rang Feuerwächter» |
| Rang 2 Oberwächter (60 V, etwa Tag 14 solo, Tag 10 zu viert) | Dienst tun | Gitterrost, Feldsteinwand (später: Wellblechdach) | «ab Rang Oberwächter» |
| Rang 3 Hauptwächter (180 V, Saisonende) | Dienst tun | Steinplatten | «ab Rang Hauptwächter» |
| Musterbuch «Hinterland» (50 CR, Rang 0) | bestellen | Fischgratparkett, Bullauge | «am Brett bestellen: Musterbuch 'Hinterland'» |
| Hängematten-Set (45 CR, Rang 0) | bestellen | Hängematte | «am Brett bestellen: …» |
| Musterbuch «Weitblick» (80 CR, ab Rang 1) | bestellen | Panoramawand, Schiebefenster | «am Brett bestellen: …» |
| Fund 1: Margits Webmuster | alte Kiste | Runder Teppich | «Bauplan finden (Alte Kiste)» |
| Fund 2: Bauplan «Stalltür» | alte Kiste | Stalltür | wie oben |
| Fund 3: Bauplan «Gittergeländer» | alte Kiste | Gittergeländer | wie oben |
| Fund 4: Abes Skizze «Blitzhocker» | alte Kiste | Blitzhocker | wie oben |
| «kommt später» | System fehlt | Dächer, Leiter, Wendeltreppe, Podesttreppe, Falltür, Technik (Seilzug, Glocke, Blitzableiter …), Balkonzelle, Wandmöbel, alles mit Strom | «kommt später» |

Gründe für die Verteilung:

- Der Start reicht für eine ganze Hütte aus Holz und für alles, was die Aufträge und die Turmstufen verlangen (Lagerkiste, Stuhl, Bett, Kartentisch). Alle Startteile des Turms sind frei: Was man abbaut, kann man wieder setzen.
- In den ersten zwei Tagen gehen zwei Gruppen auf (Turmstufe 1 und Rang 1), und das erste Musterbuch ist mit dem Startgeld (60 CR) bezahlbar. Danach tragen Musterbuch «Weitblick» (Panorama, der Blickfang eines Wachturms) und die Fundstücke durch die lange Strecke bis Rang 2.
- **Bauen schaltet Bauen frei** (22.12.2026, seit alle Turmstufen erreichbar sind): Blechwand und Metallgeländer gehen mit Stufe 2 auf statt mit Rang 2, die Glastür mit Stufe 3 statt mit Rang 3, der Ohrensessel mit Stufe 4 statt mit Rang 1, die feuerfeste Truhe mit Stufe 5 statt mit Rang 2. Jeder Rang behält ein setzbares Teil (Rang 2 Gitterrost, Rang 3 Steinplatten), jede Stufe hat eines.
- Blech braucht weiter Blechbündel vom Brett (ab Rang 1) oder die Werkbank; Stufe 2 selbst verlangt kein Blech.
- Kein Zirkel: Keine Stufe verlangt ein Teil, das erst sie selbst oder eine spätere öffnet, und keines hinter Bestellung oder Fund (Lint: «nicht erfüllbar mit Teilen, die vor dieser Stufe setzbar sind»; Selbsttest: Beispiel-Turm je Stufe).
- Sinkt die Turmstufe durch Abbauen, bleibt offen, was sie geöffnet hat (höchste erreichte Stufe, `TowerRepair.BestStage`).
- **Aufträge nach der Einführung** (22.12.2026): Auf «Turm auf Stufe 1» folgen die Stufen 2–5 als Aufträge (`tower_stage_2` … `_5`, Funksatz der Zentrale, beim ersten der Hinweis auf den Reiter «Aufträge»). Sie zahlen nichts aus, weil die Summe aller Auftragsbelohnungen bei zwei Tagesdiensten bleibt (Lint); der Lohn sind die Freischaltungen der Stufe. Was fehlt, steht im Reiter «Aufträge» unter dem Turmbalken (`TowerRepair.Missing`).
- Gutschriften kaufen jetzt auch Baupläne (Musterbücher). Das ändert den früheren Entscheid «CR kaufen keine Baupläne»: Im Spiel fehlte Gutschriften sonst ein Ziel, das man sieht.

### Was dafür geändert wurde

| Vorher | Jetzt | Grund |
|---|---|---|
| Katalog-Sperren (Fischgratparkett, Bullauge, Hängematte) gingen nie auf | Musterbücher und Sets stehen im Bestellkatalog und schalten mit der Lieferung frei | Der Katalog zeigte nur Posten mit `gives`; `BuildService.Context` meldete nie einen Besitz |
| Blitzhocker hinter `tape_06` | Fundstück 4 | Tonbänder gibt es im Spiel nicht |
| Gitterrost, Blechwand, Metallgeländer, feuerfeste Truhe ab Turmstufe 2 bzw. 3 | zuerst Rang 2 (Stufen waren nicht erreichbar); seit 22.12.2026 Blechwand und Metallgeländer ab Turmstufe 2, feuerfeste Truhe ab Turmstufe 5, Gitterrost bleibt Rang 2 | Turmstufen 2 bis 5 sind jetzt erreichbar (`TowerRules`, GDD Kap. 05) |
| Steinplatten, Glastür ab Turmstufe 3 | zuerst Rang 3; seit 22.12.2026 Glastür ab Turmstufe 3, Steinplatten bleiben Rang 3 | gleicher Grund; jeder Rang soll etwas Setzbares öffnen |
| Panoramawand ab Turmstufe 3, Schiebefenster ab Rang 2 | Musterbuch «Weitblick» | gleicher Grund; Glas soll früher als am Saisonende kommen |
| Stalltür, Gittergeländer ab Rang 1 | Fundstücke 2 und 3 | Erkunden bekommt einen Grund |
| Seilgeländer, Hutständer, Topfpflanze, Teppich, Holzofen frei | Turmstufe 1 / Fund 1 / Rang 1 | sonst gäbe es am Anfang nichts zu holen |
| Rang 1 ab 35 V (Sim: Tag 5), Rang 2 ab 100 V (Tag 21) | 10 V (Tag 2) und 60 V (Tag 14) | erster Aufstieg in den ersten zwei Tagen; Rang 3 (180 V) bleibt, weil Ende 1 daran hängt |

Seit 22.12.2026 sind alle fünf Turmstufen erreichbar; Blech (Stufe 2) und Glastür (Stufe 3) hängen wieder am Turm. Der Lint lässt Turmstufen-Sperren nur bis zur höchsten erreichbaren Stufe zu, verlangt je erreichbarer Stufe ein setzbares Teil und prüft jede Stufen-Bedingung auf bekannte Art und Erfüllbarkeit.

### Rückmeldung und Technik

- Geht etwas auf, sagt es eine Hinweis-Einblendung («Rang Feuerwächter. Neu im Baumenü: Holzbett, Ohrensessel, Holzofen und 1 weitere.»), das Log schreibt je Teil `[Freischalten] <id> (<grund>)` mit Grund `rang 1`, `turmstufe 1`, `katalog pattern_book_1`, `fund plan_rug_round` oder `dev`.
- `BuildCatalog.RecentUnlocks` (höchstens 12, das Neuste hinten), `BuildCatalog.Unlocked` (Ereignis je Teil) und `BuildCatalog.UnlocksChanged` stehen für die «Neu»-Markierung bereit; `BuildCatalog.MarkSeen(id)` nimmt ein Teil heraus. Text `HUD_BUILD_NEW`. Das HUD zeigt die Markierung noch nicht.
- Host-autoritativ (`Build/UnlockService.cs`, Knoten `Craft/Unlocks`): Der Host führt Besitz und Zähler, alle Peers und Nachzügler bekommen den Stand. Nach dem Laden und für Nachzügler wird nichts gemeldet. Im Spielstand: `unlocks` (`owned`, `since_find`); alte Stände laden ohne.
- Dev: Startargument `--unlock-all`, Konsole `unlock` (zeigt Besitz und alle Sperren mit Grund), `unlock <id>` (Möbel, Bauteil, Katalogposten oder Fundstück), `unlock all`. «Kommt später» bleibt auch damit zu.
- Lint (`tools/data/lint_data.py`): jede `unlock`-Referenz existiert, Katalog und Fundstück nennen das Teil und umgekehrt, Turmstufe erreichbar, Tonband-Sperren verboten, Startset und Startteile des Turms frei, genug Kisten für alle Funde. Ausnahme nur mit `later: true` am Teil. Der Selbsttest prüft dasselbe gegen den Code (`SelfTest.Unlock.cs`).

### Offen beim Freischalten

- Turmstufe 2 bis 5 sind seit 22.12.2026 erreichbar (GDD Kap. 05 «Turmstufen»). Offen: Das HUD zeigt noch nicht, was zur nächsten Stufe fehlt (`TowerRepair.Missing()` und die Texte `TOWER_NEED_…` stehen bereit), und die höchste erreichte Stufe steht noch nicht im Spielstand.
- **Farbmuster** (`palette_pack_1/2`) stehen nicht im Katalog, weil es kein Farbsystem gibt, das Paletten sperrt.
- **Tonbänder** (`progression.tapes`) sind nicht im Spiel; `tape_04` (Pfannkuchen) und `tape_12` hängen daran.
- **Fundorte:** Die Pläne liegen in beliebigen alten Kisten, nicht an festen Orten (Margits Verstecke). Feste Fundorte wären stimmungsvoller, brauchen aber eigene Objekte in der Welt.
- Ein reines Musterbuch in der Lieferung füllt die Abwurfkiste nicht; die Einblendung «… ist da» ersetzt die Meldung zur Lieferung.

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
- **Schalter im Einstellungsmenü.** Die Einstellung gibt es (`set game/skip_intro true` in der Konsole), der Text `SET_SKIP_INTRO` liegt bereit; die Zeile in `MainMenu.BuildSettingsRows` fehlt noch.
- Im HUD steht beim Abschluss von `reach_tower` «+0 Vertrauen · +0 Gutschriften». Die Zeile sollte Belohnungen von 0 weglassen (`DebugHud.Quests.cs`).

## Offen

- Stimme der Zentrale (Sprecher oder nur Text) ist ein User-Entscheid, siehe Marketing-Plan.
- Der Einstieg braucht den Pickup am Landeplatz als Ort mit Funkgerät; heute steht dort nur das Modell.
