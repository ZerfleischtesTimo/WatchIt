# Plan: Basebuilding statt Crafting

Auftrag des Users vom 22.12.2026: «es soll nicht so sehr ein crafting game sein sondern ein Basebuilding und so». Dieses Dokument geht älteren Angaben zu Materialien, Rezepten und Baumenü vor (`docs/plan_bausystem.md`, GDD Kap. 05).

## Grundsatz

Sammeln → sofort bauen. Es gibt keine Zwischenprodukte und kein Herstellen mehr. Was man holt, verbaut man direkt am Turm und am Platz darum herum. Der Reiz liegt im Ausbauen, Einrichten und Verschönern, nicht im Verarbeiten.

## 1. Materialien

Es bleiben: Holz, Stein, Altmetall, Glas, Stoff, Farbe, Elektronik, Benzin.

| fällt weg | wird zu |
|---|---|
| Bretter (`plank`) | 1 Holz |
| Blech (`metal_sheet`) | 2 Altmetall |
| Kleinteile (`small_parts`) | 0.5 Altmetall; in Rezepten unter 3 Stück ganz weg |

- Kosten je Teil: höchstens zwei Materialien, bei Besonderem drei. Grundteile (Boden, Wand, Geländer) kosten nur Holz und wenig davon.
- Sammelstellen geben entsprechend: Bretterstapel → Holz, alte Kiste → Altmetall, Stoff, Glas, Baupläne.
- Alte Spielstände: Bestand im Lager, im Rucksack und auf dem Boden nach obiger Tabelle umrechnen (aufrunden).
- Bezahlt wird aus Rucksack **und** Lager, ohne Rücksicht auf die Entfernung zur Kiste, solange man auf dem Stationsgelände steht.

## 2. Werkzeuge

Keine Rezepte. Hammer, Pinsel und Taschenlampe hat man von Anfang an. Die Axt liegt als Dank der Zentrale bei einem frühen Auftrag bei, die Spitzhacke bei einem späteren (`reward.tool` in `quests.json`). Bügelsäge, Angelrute und Farbroller gibt es im Bestellkatalog.

## 3. Baumenü

- Kein Reiter «Herstellen» mehr. Kategorien: Böden, Wände, Dächer, Türen und Fenster, Treppen, Geländer und Zäune, Platz und Wege, Möbel, Licht, Deko, Technik.
- Nach dem Setzen bleibt das Teil in der Hand (Reihe bauen), bis man abbricht oder das Material ausgeht.
- **Vor Ort aufwerten:** Mit dem Hammer auf ein gesetztes Teil schauen und ein anderes Teil derselben Art wählen: Bretterwand → Schindelwand, Holzgeländer → Metallgeländer. Es zählt nur die Differenz der Kosten.

## 4. Neue Teile

- **Dächer** (bisher «kommt später»): Flachdachzelle, Giebel- und Pyramidendach, Wellblech, Dachterrasse. Damit werden Nebenbauten möglich: Holzschuppen, Vordach, Aussenküche.
- **Technik und Turm:** Seilzug, Glocke, Blitzableiter, Blumenkasten, Balkonfeld, Leiter, Podesttreppe, Wendeltreppe, Falltür.
- **Platz ums Lager:** Zaun, Gartentor, Trittsteine, Kiesweg, Laternenpfahl, Lichterkette mit Masten, Sitzbank, Picknicktisch, Hochbeet, Holzstapel, Wegweiser, Fahnenmast, Sonnensegel, Vogelhaus, Hängematte.

## 5. Gemütlichkeit

Jedes Teil hat einen Wert. Die Summe der Station (gedeckelt je Art) ergibt Stufen mit Namen und Wirkung: besser schlafen, weniger Hunger, mehr Besuch von Vögeln, Bonus der Zentrale. Die nächste Stufe steht im Baumenü.
