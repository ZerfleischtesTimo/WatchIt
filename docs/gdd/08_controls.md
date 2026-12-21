# 08 · Steuerung & Kamera

**Stand der Umsetzung (21.12.2026):** Gebaut sind First-Person-Kamera (Sichtfeld, Maus-Empfindlichkeit, Y umkehren aus den Einstellungen), Gehen, Sprinten mit Ausdauer, Springen, Interaktion mit Blickstrahl und Halten, Markieren, Pausenmenü, Dev-Konsole und Hot-Reload. Alle Werte stehen in `tuning.json → player, survival, interact`. Noch nicht umgesetzt: Ducken, Schritthöhe (Treppen laufen über Rampen), Kopfwippen, Gamepad, Rebinding, Fernglas, Feuerpeiler, Fotomodus, Tragen, Leiter, Benommenheit, Absturzsicherung, Fahren.

## Kamera (First-Person)

| Parameter | Wert |
|---|---|
| FOV | 75° (Einstellung 60–100°) |
| Augenhöhe | 1.62 m, Ducken 1.05 m |
| Maus-Empfindlichkeit | 0.12 °/px Standard (0.02–0.5), Y invertierbar |
| Gamepad | 180 °/s bei Vollausschlag, Response-Kurve quadratisch, Deadzone 0.15 |
| Kopfwippen | 0.02 m Amplitude (Barrierefreiheit: aus) |
| Fernglas | FOV = 75° / zoom (4x → 18.75°, 8x → 9.4°), Empfindlichkeit × 1/zoom, leichtes Atemwackeln (aus per Option), Vignette |
| Feuerpeiler | Kamera rastet am Visier ein (fester Punkt), Maus X dreht den Peilring (0.25°/px), Mausrad = Feinjustage 0.1° |
| Fotomodus | Freie Kamera ± 5 m um den Spieler, Filter (Polaroid, Sepia, s/w), HUD aus, Speichern in `user://photos/` |

## Bewegung

| Wert | Zahl |
|---|---|
| Gehen | 4.2 m/s |
| Sprinten | 6.5 m/s (Ausdauer 100, −12/s, +18/s Regeneration) |
| Ducken | 2.0 m/s |
| Tragen schwer (Kiste) | 2.8 m/s, kein Sprint |
| Schwach (Hunger < 15) | × 0.7 |
| Sprung | 1.1 m Höhe |
| Leiter | 2.0 m/s vertikal |
| Fallschaden | keiner. Ab > 6 m Fallhöhe: 1 s „benommen“ (Kamera wackelt, kein Schaden). Bleibt bewusst cozy. |
| Absturzsicherung | Geländerlose Kanten im Turm: Ab Turmstufe 1 verhindert eine unsichtbare Kante das versehentliche Hinunterfallen beim Bauen, solange man im Baumodus ist. |

Spieler-Controller: `CharacterBody3D`, Kapsel r 0.35 m, h 1.8 m, Schritthöhe 0.35 m, max. Neigung 46°.

Stand: Gehen 4.2 m/s, Sprinten 6.5 m/s (nur vorwärts und am Boden, Ausdauer 100, −12/s, +18/s), Sprung 1.1 m, Kapsel und Neigung wie oben. Wer schläft, kann sich nicht bewegen. Fällt die Figur unter die Karte, steht sie wieder am Startpunkt. Die übrigen Zeilen der Tabelle sind noch nicht umgesetzt.

## InputMap

| Aktion (`InputMap`-Name) | Tastatur/Maus | Gamepad |
|---|---|---|
| `move_*` | WASD | Linker Stick |
| `look` | Maus | Rechter Stick |
| `jump` | Leertaste | A / Kreuz |
| `sprint` | Shift (halten; Option: umschalten) | L3 |
| `crouch` | Strg / C | B / Kreis |
| `interact` | E (halten für Halte-Aktionen) | X / Viereck |
| `primary` | Linksklick (Hammer setzen, Werkzeug benutzen) | RT / R2 |
| `secondary` | Rechtsklick (Abbauen/Reparieren, Fernglas ansetzen) | LT / L2 |
| `build_book` | Tab | Y / Dreieck (halten = Radial) |
| `rotate` | R / Mausrad | Schultertasten |
| `free_place` | Shift (im Baumodus) | L3 im Baumodus |
| `eyedropper` | Q | Steuerkreuz oben |
| `hotbar_1..6` | 1–6 | Steuerkreuz links/rechts zum Blättern |
| `mark` | Mittlere Maustaste / F (mit Fernglas) | RB / R1 mit Fernglas |
| `logbook` | J | Select / Touchpad |
| `map` | M | Steuerkreuz unten |
| `ping` | Z (Ort pingen, Coop) | Steuerkreuz oben halten |
| `voice` | V (Push-to-Talk, Option: offen) | – |
| `pause` | Esc | Start / Options |
| `photo` | P | – (über Pausenmenü) |
| `console` | F1 (nur Dev-Builds) | – |
| `reload_tuning` | F5 (Dev, Host) | – |

Rebinding für alle Aktionen (Tastatur + Gamepad getrennt). Die Prompts wechseln automatisch nach dem letzten Eingabegerät (Kenney Input Prompts, CC0).

**Stand (`Core/InputSetup.cs`):** In der `InputMap` eingetragen sind `move_forward`, `move_back`, `move_left`, `move_right` (WASD), `jump` (Leertaste), `sprint` (Shift), `crouch` (Strg / C, belegt, aber noch ohne Wirkung), `interact` (E), `mark` (F / mittlere Maustaste), `pause` (Esc), `console` und `reload_tuning` (Tasten aus `tuning.json → debug`, F1 und F5). Die Maus dreht die Kamera direkt, eine Aktion `look` gibt es nicht. `mark` wirkt vorerst **ohne** Fernglas (Kap. 03). Alle anderen Aktionen der Tabelle, die Gamepad-Spalte und das Rebinding sind noch nicht umgesetzt.

## Fahren (Pickup)

Stand: noch nicht umgesetzt (der Pickup steht als Modell in der Welt).

| Aktion | Tastatur | Gamepad |
|---|---|---|
| Einsteigen / Platz wechseln | E (Fahrer, Beifahrer, Ladefläche) | X |
| Gas / Bremse-Rückwärts | W / S | RT / LT |
| Lenken | A / D | Linker Stick |
| Handbremse | Leertaste | A |
| Hupe (Coop-Spass) | H | L3 |
| Aussteigen | E halten | X halten |
Kamera: First-Person im Fahrerhaus (Blick frei drehbar ±110°), optional Third-Person (C). `VehicleBody3D` mit Arcade-Tuning: niedriger Schwerpunkt, Auto-Aufrichten nach 10 s.

## Interaktionssystem

- **Raycast** aus der Kamera, 2.5 m Reichweite (`interact.range_m`; Baumodus: 6 m). Der Strahl prüft die Layer `world` und `interactable`, damit Wände und Gelände die Sicht auf ein Objekt verdecken.
- Jedes interagierbare Objekt implementiert `IInteractable { string PromptText; float HoldTimeS; bool Available; void Interact(); }` (so im Code: der Text ist bereits übersetzt, der Aufrufer ist immer der lokale Spieler, die Wirkung entscheidet der Host). Umgesetzt für Sammelstellen, Bett und Feldfunkgerät.
- Prompt-HUD: kleiner Zettel neben dem Fadenkreuz („[E] Funkstation reparieren · 6 Kleinteile, 2 Altmetall“). Halte-Aktionen zeigen einen Bleistift-Kreis als Fortschritt. Stand: vorläufig eine Textzeile «[E] Asthaufen» unter dem Fadenkreuz mit einem Haltebalken.
- **Sammeln:** Halten an Node (Zeit aus `world.resource_nodes`), Werkzeug wird automatisch gewählt, wenn vorhanden. Stand: nur Sammelstellen ohne Werkzeug; die mit Werkzeug stehen noch nicht in der Welt.
- **Tragen:** Kisten und lange Bretterstapel = 2-Hand-Objekte (physikalisch an Hand-Gelenk, Coop: zweiter Spieler hebt mit → Tempo normal). Stand: noch nicht umgesetzt.
- **Netz:** Interaktionen gehen als RPC-Request an den Host, der validiert (Distanz, Kosten, Zustand) und das Ergebnis broadcastet (Kap. 09). Clients zeigen sofort eine Vorhersage-Animation, die bei Ablehnung zurückgerollt wird. Stand: Der Host prüft Distanz (Reichweite + `interact.host_range_slack_m`), Zustand und Rucksack, aber noch nicht die Haltedauer; eine Vorhersage-Animation gibt es nicht.
