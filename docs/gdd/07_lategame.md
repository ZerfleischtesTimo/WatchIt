# 07 · Lategame-Systeme

**Problem:** Der Spieler ist an einen Ort gebunden. Sammeln (weg vom Turm) und Wachen (im Turm) schliessen sich aus. Das ist anfangs die Spannung, später wird es zur Grenze. Die Sim bestätigt: Solo erreicht Turmstufe 5 in Saison 1 nicht.
**Lösung:** Das Lategame kauft **Zeit und Reichweite**. Technik übernimmt Teile des Wachens, und so öffnet sich der Nachmittag wieder für Bauen, Erkunden und Mysterium.

## Systeme

### 1. Strom (Rang 2, Turmstufe 4)
- **Solarpanel** (200 CR, 60 W, braucht Solarhalterung) erzeugt Leistung abhängig von der Sonnenhöhe: `P = 60 W × max(0, sin(Sonnenwinkel)) × Wetterfaktor (klar 1, Dunst .7, Regen/Nebel .3, Gewitter .2)`.
- **Batteriebank** (140 CR, 1200 Wh).
- **Verbraucher:** Kamera 15 W, Rauchsensor 5 W, Lichterkette 5 W, Kamerapult 10 W.
- **Bilanz-Beispiel:** 2 Solar ≈ 600 Wh/Tag bei klarem Wetter. 4 Kameras 24 h = 1440 Wh. Das reicht nicht. Spieler müssen also abwägen (Kameras nur 14–06 Uhr per Zeitschaltung am Pult, mehr Solar, Nachtbetrieb einschränken). Strom ist das neue Puzzle.
- Kabel: Jedes Gerät braucht eine Kabelverbindung zur Batterie. Die wird automatisch gezogen, Kabellänge max. 1500 m (Kameras im Ring Mittel), kostet 1 Altmetall pro 100 m. Der Kabelweg folgt einem gezeichneten Pfad, den man im Kartentisch-Modus setzt.

### 2. Waldkameras (Rang 2, 300 CR)
- Platzierung an einem **Kameramast-Punkt** (vorgegebene Hügelpunkte, 2 pro Sektor). Man muss also hinlaufen, das ist eine Expedition.
- Deckt `sector_near_mid` des jeweiligen Sektors ab und zählt als Beobachter mit `attention 0.6`. Entdeckt sie Rauch, gibt es Alarm am Kamerapult und auf dem Handfunk sowie eine Markierung mit Peilung ± 5°.
- Nachts blind, ausser mit **IR-Modul** (Rang 3, 150 CR).
- Am **Kamerapult** live durchschalten (Render-to-Texture, 1 Kamera gleichzeitig aktiv mit 10 fps). Der Nachbar kann auf Kamerabildern erscheinen, das ist ein Foto-Weg zum Geheimende.
- Wartung: Nach Gewitter fällt eine Kamera mit 20 % Chance aus. Dann muss man hinlaufen und reparieren (1 Altmetall). Das hält das Erkunden lebendig.

### 3. Rauchsensor-Mast (Rang 3, 220 CR)
- Deckt einen Sektor im **Ring Fern** ab: Er meldet automatisch ab Brandstufe 1 mit Sektor, aber ohne Peilung. Den Peiler braucht man also weiterhin.

### 4. Erkundungsdrohne (nach Ende 1, 600 CR)
- 120 s Flugzeit, Start vom Dachausguck. Sie kann einen gemeldeten Brand anfliegen und **bestätigen**: Dann gibt es Genauigkeit 1.0 auch im Ring Fern und +20 % Belohnung. Ausserdem lassen sich damit Fotos machen. Bei Rückkehr wird der Akku gewechselt (Batteriebank −100 Wh).

### 5. Spektiv 20x (Rang 2)
- Stationär (Stativ), höchste Optik. Mit dem Dachausguck die stärkste Kombi für den Ring Fern.

## Kosten & Leitplanken

| Leitplanke | Begründung |
|---|---|
| Max. 8 Kameras (1 pro Sektor nötig für Ende 3, 16 Mastpunkte vorhanden) | Performance (Render-to-Texture) + Ziel bleibt erreichbar |
| Kameras zählen höchstens 0.6 Beobachter, Spieler bleibt wertvoll | Kein „Spiel spielt sich selbst“ |
| Rauchsensor ohne Peilung | Kernritual (Peilen + Funken) bleibt erhalten |
| Strombilanz knapp | Neue Entscheidung statt „kaufen und vergessen“ |
| Brandrisiko nach Tag 33 bleibt bei Basis 3–4 | Late-Saison bleibt lebendig, nicht strafend |

**Kosten Stufe 5 (Sim):** ≈ 170 SE + 1 856 CR. Bei ~70–100 CR/Tag sind das ca. 15–25 Tage Lategame nach dem Erreichen von Rang 2. Bei Solo landet das nach dem ersten Ende, im Coop teils davor.

## Nach dem Ende

- **Weiterspielen:** Alles bleibt. Die Funkzentrale vergibt **Spätsaison-Aufträge** (z. B. „Alte Station am Steinbruch reaktivieren“ als zweiter Mini-Ausguck, „Fotowettbewerb der Zentrale“, „Besuch einer Schulklasse“ mit NPC-Gruppe zu Fuss, nur Deko).
- **Neue Saison (Prestige):** Der Turm wird übernommen, Rang und Risiko-Bänder starten neu, man erhält 1 Prestige-Stern pro Saison. Sterne schalten kosmetische Extras frei: goldene Glocke, Abes Hut, Wimpel und die Farbe „Ranger-Gold“.
- **Turm-Postkarte:** Ein Export-Knopf im Logbuch rendert den eigenen Turm als hübsche Postkarte (1080×1350 und 1080×1920) mit Seed und Saisonbilanz. Das ist der Social-Hook (Kap. 14).
