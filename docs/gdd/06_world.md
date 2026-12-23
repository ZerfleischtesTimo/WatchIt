# 06 · Welt: Kettle Ridge

Werte: `data/world.json`.

## Grundentscheid: fixe, handgebaute Karte (kein Generator)

| Kriterium | Fixe Karte | Prozedural generiert |
|---|---|---|
| Ambiente/Bildqualität (wichtigste Säule) | ✔ Jeder Blick vom Turm ist komponiert: Bergsilhouette, See im Osten, Abendsonne im Westen | ✗ Generische Landschaft, schwer „schön“ zu garantieren |
| Peilen & Landmarken | ✔ Spieler lernen „Brand links vom Staudamm“ | ✗ Landmarken jedes Mal neu |
| Wege für den Pickup | ✔ Handgelegte Forstwege und Serpentine | ✗ Wegfindung/Steigungen schwierig |
| Story (Kassetten, Hain, See) | ✔ Feste Orte, gezielte Inszenierung | ✗ Muss generisch bleiben |
| Wiederspielwert | ~ über Seed-Inhalte, Wetter, Brände, Neue Saison | ✔ |
| Aufwand / Performance | ✔ Einmal bauen, gezielt optimieren (Impostors, Culling) | ✗ Generator + Validierung + Bugs |

**Entscheid (vom User bestätigt):** Fixe Karte „Kettle Ridge“, und zwar **komplett fix**. Terrain, Wege, Wald, Felsen, POIs, Rohstoff-Stellen und Kassetten-Verstecke liegen fest in der Szene und sind im Editor sichtbar und bearbeitbar. **Zufall gibt es nur noch für Brände, Wetter, Ereignisse und Fehl-Rauch** (`world.json → seed_scope`). Wiederspielwert kommt über Wetter, Brände, Ausbau und Neue Saison.

### Szenen statt Laufzeit-Generierung
| Datei | Inhalt | Bearbeiten |
|---|---|---|
| `godot/scenes/world/KettleRidge.tscn` | Die Welt: Environment, Sonne, Terrain (+ Kollision), Fernkulisse, Forstweg, Wald/Büsche/Felsen (MultiMesh), Turm, Pickup, Kisten, Strommasten + Leitungen, Rauch-Demos, Kameras, POI-Marker | **Im Godot-Editor** (Quelle der Wahrheit) |
| `godot/scenes/tower/Tower_Ruin.tscn` / `Tower_Restored.tscn` | Turm-Zustände inkl. Funktionspunkten (Funk, Peiler, Treppenfuss) | Editor; Modelle aus `assets/models/*.glb` |
| `godot/scenes/fx/Smoke_Stage0..3_*.tscn` | Rauch je Brandstufe | Editor (Shader-Parameter) |
| `godot/assets/map/heights_core.bin`, `splat_core.png`, `map.json` | Quelldaten Gelände/Weg/Platzierung | `tools/world/gen_map_source.py` (einmalig), danach Splat auch in jedem Malprogramm |
| `godot/assets/env/evening.tres`, `mat_*.tres` | Licht/Dunst/Himmel, Gelände- und Wegmaterial | Editor |

**Bake-Werkzeug** `godot/tools/bake_world.gd` wandelt Quelldaten in Godot-Ressourcen (Terrain-Mesh, HeightMap-Kollision, Weg-Mesh, Leitungen, Wald-MultiMeshes). Ohne `--scene` fasst es die Szene **nicht** an, die Arbeit im Editor bleibt also erhalten. `--scene` baut die Szene einmalig neu auf, `--env` schreibt Licht/Materialien neu.

## Turmkuppe „Lookout Knob“ & Wald

- Der Turm steht auf einer **felsigen Kuppe**, 32 m über dem Waldboden (`world.terrain.tower_hill`). Die Gipfel-Lichtung hat r ≈ 14 m mit Felsnasen, Gras und lichtem Jungwuchs. Darunter fällt die Kuppe mit max. 28° ab. So ragt die Kabine (9 m) deutlich über die Baumkronen. Das ist wichtig für die Sicht (Gameplay) und für die Silhouette (Ambiente).
- **Dichter Wald:** ~400 Bäume/ha (60 % Tanne, 30 % Kiefer, 5 % tote Fichte, 5 % Birke), Mindestabstand 2.6 m. Lichtungen gibt es nur an POIs. Unterholz: Farn, Büsche, liegende Stämme, kleine Felsen. Abseits der Wege läuft man mit 90 % Tempo, weil man sich durchschlängeln muss.
- **Felsen** als Gestaltungsmittel: Felsnasen auf der Kuppe, Blockfelder am Steinbruch, Findlinge am Weg. Sie sind auch Ressourcen-Nodes (Stein).
- **Technik:** Bäume als MultiMesh pro 256-m-Chunk, LOD0 < 60 m, LOD1 < 400 m, ab da Impostor-Karten. Eine Ebene „Waldhimmel“ (Kronendach-Impostor) bis 3 km sorgt für das „Tannenmeer“ vom Turm aus.

## Vögel (reine Deko)

Vögel machen die Kuppe lebendig und haben **keinen Einfluss aufs Spiel**: Sie stehlen nichts, fressen nichts an, haben keine Kollision und sind nicht synchronisiert (jeder Spieler sieht seine eigenen). Umsetzung: `World/Birds.cs`, Werte in `tuning.json` → `birds`, abschaltbar (`birds.enabled`, Startargument `--no-birds`).

- **Singvögel:** kleine Schwärme (2–5 Vögel, meisenartig, blau-gelb) ziehen in Wipfelhöhe weiche Bahnen um Turm und Spieler: Flügelschlag mit kurzen Gleitphasen, Schräglage in Kurven, sie weichen dem Turm aus.
- **Landen:** Ab und zu setzt sich ein Vogel auf das Geländer, die Dachkante, den Kamin, die Dachspitze oder die Antenne des Turms, auf eine Tannenspitze oder einen Findling. Er sitzt 5–20 s (dreht sich ruckartig, hüpft, pickt) und flattert auf, sobald ein Spieler näher als 4 m kommt; Nachbarn fliegen mit auf. Landeplätze am Turm gelten nur, wo das Bauteil wirklich steht (Ruine: fehlende Geländer und Dachlöcher fallen weg, nach Reparatur oder Umbau kommen sie dazu).
- **Greifvögel:** 1–2 kreisen langsam 80–150 m über dem Turm.
- **Tageslauf:** morgens am meisten, mittags weniger, **nachts keine** (`birds.activity` je Tagesphase). Schwärme kommen von aussen angeflogen und ziehen ab, sie erscheinen nicht aus dem Nichts.
- **Klang:** Der Tagesteppich `audio.ambience.birds` läuft bereits über dieselben Tageszeiten. Einzelne Rufe an sitzenden Vögeln sind vorbereitet, aber noch nicht gebaut (Kap. 11).

## Rehe und Hasen (reine Deko)

Wie die Vögel ohne Einfluss aufs Spiel: keine Jagd, keine Kollision, nicht synchronisiert. Umsetzung: `World/Wildlife.cs`, Werte in `tuning.json` → `wildlife`, abschaltbar (`wildlife.enabled`, Startargument `--no-wildlife`).

- **Rehe:** Rudel von 1–3 Tieren (Bock mit Gehörn, Geiss ohne) äsen zwischen den Bäumen, ziehen langsam weiter und heben ab und zu den Kopf. Unter 26 m schauen sie zum Spieler, unter 15 m springt das ganze Rudel ab.
- **Hasen:** einzeln oder zu zweit nahe an der Lichtung, sie hoppeln und lassen den Spieler bis auf 7 m heran.
- **Tageslauf:** am meisten in der Dämmerung, mittags halb so viele, bei Regen halb so viele. Sie erscheinen und verschwinden nur ausserhalb des Blickfelds oder weit weg.

## Hennen am Hühnerstall (nur Bild und Ton)

Jeder gebaute Hühnerstall (Kap. 05) bringt drei Hennen mit (braun, weiss, dunkel). Umsetzung: `World/Hens.cs`, Werte in `tuning.json` → `hens`, nur lokal wie Rehe und Vögel.

- **Tageslauf:** Ab 6 Uhr kommen sie nacheinander über die Leiter heraus, scharren und picken bis 4.5 m um den Stall und gehen ab 19:40 Uhr oder bei Regen wieder hinein.
- **Zaun:** Ein Hof aus Holzzaun und Gartentor hält sie drin (der freie Weg wird auf der Höhe des unteren Riegels geprüft).
- **Verhalten:** Wer ihnen zu nahe kommt, vor dem laufen sie ein Stück davon. Ab und zu gackern sie (`audio.build.sounds.cluck`, vier eigene Laute; nur über Zahlen geprüft).

## Margits Schatzsuche (Stand 23.12.2026)

Acht Fundstücke liegen auf niedrigen Baumstümpfen mit rotem Wollband, vom Lager weg immer weiter hinaus: hinter dem Holzschuppen, am Westhang, zwischen Weg und Weiher, an der Bachquelle, in der weiten Kehre, bei den Felsen im Norden, an der Holzbrücke, auf der Uferwiese am See. Der Stumpf bleibt nach dem Fund stehen. Lage, Reihenfolge und Fach im Regal stehen in `data/world.json` → `curios`, um den Stumpf hält die Streuung `tuning.curios.clear_m` frei. Der Host führt die Liste, sie steht im Spielstand. Tests: `--curios=<n>`, `--bot-curio=<s>`. Das Regal dazu: Kap. 05.

## Hüttenkatze

Jeder gebaute Katzenkorb (Kap. 05) bringt eine Katze mit, rot oder grau getigert, mit Namen aus `cats.names`. Umsetzung: `World/Cats.cs`, Werte in `tuning.json` → `cats`, Modelle `assets_cat.py` (gehen, sitzen, eingerollt schlafen).

- **Tagesablauf:** Alle anderthalb Spielstunden sucht sie sich einen neuen Platz: den Korb, den Boden vor Ofen oder Kamin, ein Bett, einen Sessel, einen Teppich oder irgendeinen freien Fleck im Umkreis von 5 m. Von 21 bis 6 Uhr schläft sie nur. Auf Möbel springt sie. Welche Möbel sie mag, steht in `cats.places`.
- **Für alle gleich:** Der Platz folgt aus Spielzeit und Korb (`Cats.Roll`), jeder Rechner kommt auf dasselbe. Übertragen wird nur das Streicheln (Anfrage an den Host).
- **Wege:** nur wo sie geradeaus durchkommt, notfalls über den Korb. Vor einer geschlossenen Tür setzt sie sich hin und miaut, bis jemand aufmacht; nach zweieinhalb Minuten hat sie selbst einen Weg gefunden (`cats.door_*`).
- **Streicheln:** `E` an der Katze; sie schnurrt vier Sekunden. Kein Einfluss auf Werte.

## Forstwege & Abes Pickup

**Wegenetz** (`world.terrain.roads`, Breite 4.6 m inkl. Bankett, Catmull-Rom-Spline, **max. 11 % Steigung**, in den Hang eingeschnitten): Fahrspuren dunkel, grasiger Mittelstreifen, weicher Rand ins Gelände. Umgesetzt ist bisher die Serpentine (544 m, 6 Kehren) bis in den Talgrund. Weitere Äste: Von der Kuppe führen Äste zu Wiese/Landeplatz-Abwurf, Bach, Holzfällerlager, Lasterwrack → Steinbruch, Zeltplatz. Zum Alten Hain führt nur ein **Fusspfad**, das Mysterium bleibt zu Fuss.

**Abes Pickup** steht unter einer Plane am Kuppenfuss (POI `pickup_wreck`). Er ist eine Reparatur-Quest ab Rang 1 (`equipment.vehicle`):
1. Reifen flicken (4 Altmetall, 2 Stoff)
2. Batterie (2 Elektronik, 4 Altmetall)
3. Motor-Teile (18 Altmetall + Katalog „Motor-Ersatzteile“ 90 CR)
4. Tanken (10 l Benzin)

| Wert | Zahl (`tuning.vehicle`) |
|---|---|
| Tempo Weg / offroad | 13 m/s / 4.5 m/s (Steckenbleib-Chance 8 % pro 100 m offroad) |
| Verbrauch / Tank | 0.8 l/km / 30 l |
| Ladefläche | 200 Einheiten, bis 4 Lieferkisten |
| Sitzplätze | 4 (2 Kabine, 2 Ladefläche = Coop-Clip-Moment) |
| Schaden | keiner. Umgekippt → nach 10 s Respawn am Kuppenfuss |

**Gameplay-Wirkung:** Sammelfahrten in den Ring Mittel gehen ×1.6 schneller (Sim: insgesamt ×1.27). Lieferkisten von der Wiese holt man in einem Rutsch. Man kann den Pickup anmalen (Lackier-Set) wie den Turm. **Risiko-Balance:** Der Pickup verführt zu weiten Touren. Wer um 13:30 noch am Zeltplatz ist, braucht 3–4 min zurück zum Turm. Mit dem Handfunkgerät hört man unterwegs, dass die Patrouille abdreht.

## Struktur

```
                         N  (Alter Hain, versteckter See)
              NW (Kiefern)      NO (Kiefern, Abes Werkschuppen)
      W (Felsen, Steinbruch, Laster) ── TURM ── O (See, Bach)
              SW (Zeltplatz)    SO (Holzfällerlager, Staudamm)
                         S  (Wiese, Landeplatz)
Ringe: Nah 0–600 m (begehbar) · Mittel 600–1500 m (begehbar) · Fern 1500–3200 m (nur Sicht)
Spielbare Grenze: r = 1500 m (weiche Grenze: Dickicht, Felsen, Funkspruch „Zu weit, Wächter!“)
```

| Sektor | Biom | Brandgewicht | Besonderheit |
|---|---|---|---|
| N | Alter Wald | 1.0 | Alter Hain (1050 m), versteckter See (1400 m, erst nach Kassette 12) |
| NO | Kiefern | 1.2 | Abes Werkschuppen (260 m): Axt, Kassette 2 |
| O | See | 0.7 | Bach mit Angelstellen (380 m), Nebel am Morgen (Fehl-Rauch) |
| SO | Holzfäller | 1.3 | Lager (900 m): Holzstapel, Kisten; Holzlaster-Staub (Fehl-Rauch) |
| S | Wiese | 1.1 | Landeplatz (70 m), Grosse Wiese (420 m) |
| SW | Zeltplatz | 1.4 | Zeltplatz (1250 m): Lagerfeuer-Brände abends, Auftrag „Zeltplatz kontrollieren“ |
| W | Felsen | 0.8 | Lasterwrack (700 m, Schrott), Steinbruch (1100 m, Steine) |
| NW | Kiefern | 1.0 | – |

## Land um die Kernkarte

Der Kern (640 × 640 m) ist begehbar, rundherum liegt ein grobes Fern-Gelände von 6 × 6 km. `tools/world/shape_far.py` formt es aus den Rohhöhen: Am Kernrand schliesst es ohne Stufe an, im Osten liegt der **See** (560 × 800 m, Pegel −5 m, drei Inseln). Am Ostrand des Kerns ist eine **Uferwiese** frei, damit man vom Turm aus das Wasser sieht. Der Fernwald hat Lichtungen, Birkenbestände und kühle und warme Bestände; Boden und Bäume rechnen mit demselben Rauschen. Im See brennt nichts, Brände suchen sich eine Stelle an Land. Werte: `tuning.json → far_land`, Code `World/FarLand.cs`.

Der **Bach** (291 m) entspringt am Ostfuss des Turmhügels, fällt dort über kleine Stufen, läuft unter einer Holzbrücke durch die Uferwiese und mündet in eine Bucht des Sees. Bett, Wasserband und Ufer kommen aus `tuning.json → brook`: `python tools/world/shape_brook.py`, `python tools/world/shape_far.py`, `bake_world.gd -- --brook` und `-- --only-far`, danach die Papierkarte. Code `World/Brook.cs`, Klang `audio.sources.brook`. Zwei Angelstellen liegen an ruhigen Stellen des Bachs (`interact.node_fixed.fishing_spot`), eine davon kurz vor der Mündung.

Das **Westufer** des Sees ist bewachsen (`far_land.shore`, `World/FarLand.Shore.cs`): Schilfgürtel im flachen Wasser, Seerosen davor, Steine und Büsche am Rand, in Beständen statt gleichmässig. Morgens und abends ziehen breite, flache Schwaden über das Wasser (`ambience.lake_mist`). Beides ist nur Bild.

Nach Änderungen an `far_land`: `python tools/world/shape_far.py`, `bake_world.gd -- --only-far` (bei der Uferwiese auch `--core-meadow` und `patch_splat_lake.py`), dann `python tools/map/gen_map_image.py --out godot/assets/map/map_paper.png --size-m 3200`.

## Seeds (nur Brände/Wetter/Ereignisse)

- `world_seed` (uint64) wird beim Erstellen einer Saison im Lobby-Raum gewürfelt oder eingegeben. Er steht im Savegame.
- Abgeleitete Streams (Xoshiro256**, eigener Stream pro System): `seed ^ hash("fires")`, `^ hash("weather")`, `^ hash("events")`, `^ hash("fauna")`. Dadurch verschiebt ein neuer Inhalt in einem System nicht die anderen Systeme.
- **Determinismus:** Das Wetter wird beim Saisonstart vorab gewürfelt und gespeichert. Brände werden live auf dem Host gewürfelt (Stream „fires“), auch deterministisch reproduzierbar mit `fire_log` im Save (für Bug-Reports).

## Validierung (Map-Lint, Editor-Tool `tools/data/lint_map.py`, M1)

- Jeder Kassetten-Kandidat ist zu Fuss erreichbar (NavMesh-Pfad existiert).
- Jeder Brandherd-Kandidat ist vom Turm aus (L3, 9 m) mit Sichtlinie zum Rauchpunkt in 45 m Höhe sichtbar (Raycast gegen Terrain). Mindestens 85 % pro Sektor.
- Pro Sektor×Ring mindestens 12 Brandherd-Kandidaten.
- Nodes: Dichte gemäss `density_near/mid` ± 20 %, Mindestabstand 6 m.

## Lobby-Raum

Die **Ranger-Station** ist eine kleine Blockhütte am Fuss des Berges (eigene Szene, kein Teil der Karte). Sie enthält:
- **Spind** für die Figuren-Anpassung: Körperform (4), Hautton, Jacke (Farben aus der Palette), Hut (aus Fundstücken freigeschaltet), Rucksackfarbe.
- **Pinnwand** mit Saison-Parametern: Seed (Würfel-Knopf), Schwierigkeit, Vorschau der Karte als gezeichnete Wanderkarte mit Turm-Symbol.
- **Funkgerät** für die Lobby-Einstellungen: Sichtbarkeit (Privat/Freunde/Öffentlich), Einladen über das Steam-Overlay.
- **Tür** = „Bereit“. Sind alle bereit, öffnet sich die Tür. Die Kamera fliegt hinaus und einen Waldweg hinauf und landet am Fuss des Turms, ohne Ladebildschirm-Bruch (Karte lädt im Hintergrund während der Fahrt, Fahrt wartet bei Bedarf in einer Schleife am Waldrand).

### Schwierigkeit (Lobby, beeinflusst `tuning` per Multiplikator)

| Stufe | Brandrate | Brandwachstum | Strafen | Patrouille |
|---|---|---|---|---|
| Gemütlich | ×0.7 | ×0.8 | ×0.5 | +1 h |
| **Normal** (Standard) | ×1.0 | ×1.0 | ×1.0 | – |
| Brandsaison | ×1.3 | ×1.2 | ×1.25 | −1 h |

## Feste Umgebungs-Sets

| Set | Zweck |
|---|---|
| Turm-Ruine (modular aus Kernteilen + Schutt) | Startzustand |
| Abes Werkschuppen | Tutorial-Fundort (Axt, Kassette 2, Bauplan) |
| Holzfällerlager | Holzstapel, Kisten, Kassette 3/7 |
| Lasterwrack | Schrott |
| Zeltplatz | Brandquelle, Auftrag |
| Alter Hain | Riesenbäume, leuchtende Pilze, Pfannkuchen-Stein (Ablageort) |
| Versteckter See | Abes Hütte (Ende 2) |
| Landeplatz | 6 Hindernisse (Baumstümpfe, Felsen) zum Räumen |
| Kuppenfuss | Wegkreuzung, Abes Pickup unter Plane, Wegweiser |
| Strommast-Linie | Alte Telefon-/Stromleitung von der Kuppe ins Tal (Ruine: Leitung gerissen, Reparatur als Auftrag für die Antenne) |
