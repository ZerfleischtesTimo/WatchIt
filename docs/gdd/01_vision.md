# 01 · Vision & Core Loop

## Pitch

**Ein Turm, ein Wald, eine Saison.** Ihr stolpert über einen heruntergekommenen Feuerturm auf einer Kuppe mitten im dichten Tannenwald des Kettle Ridge. Er steht noch, aber die Fenster sind kaputt, das Dach ist löchrig und einige Stufen fehlen. Im Schutt rauscht ein altes Funkgerät, und die Forstzentrale fragt: „Wollt ihr den Job?“ Ab jetzt sammelt ihr am Morgen Holz, Steine und Schrott, solange die Luftpatrouille den Wald im Blick hat. Am Nachmittag übernehmt ihr selbst: Ihr baut, hämmert und streicht in eurem Turm und behaltet dabei den Horizont im Auge. Steigt irgendwo Rauch auf, greift ihr zum Fernglas, peilt mit dem Feuerpeiler und funkt die Meldung durch. Als Lohn kommen Kisten per Helikopter, neue Bauteile und eines Tages die Ablösung. Unterwegs findet ihr Kassetten des alten Wächters Abe und erfahrt, was hier oben wirklich passiert ist.

**Genre:** Cozy Coop-Bau-/Überwachungsspiel · **Spieler:** 1–4 (Online-Coop, Solo vollwertig) · **Perspektive:** First-Person · **Dauer bis zum ersten Ende:** ca. 10 h · **Plattform:** PC (Steam), Steam Deck als Ziel

## Referenzen (Gefühl, keine Kopie)

| Referenz | Was wir übernehmen wollen | Was wir anders machen |
|---|---|---|
| Klassische Feuerturm-Illustrationen (vom User als Zielbild geliefert) | Turm-Silhouette (schlanker Holzturm, Kabine mit Fensterband, Zeltdach mit Vorsprung, Rundum-Balkon), Abendlicht, Dunst in Schichten, Tannen-Silhouetten | Eigene Farbpalette und Komposition. Wir kopieren keine bestehende Key-Art und keinen Markenlook. |
| RV There Yet? | Einfacher, warmer, leicht comichafter Look; Coop-Chaos ohne Hardcore; Proximity-Gefühl | Statischer Ort statt Reise; Bau- und Einrichtungsfokus |
| Feuerturm-Romantik (Lookout-Kultur) | Funkritual, Weite, Abendlicht, Einsamkeit als Gemütlichkeit | Kein Horror, kein Thriller; Mysterium ist warm und skurril |
| Cozy-Builder (z. B. Hausbau-/Einrichtungsspiele) | Freies Platzieren, Anmalen, Varianten, „mein Turm“-Gefühl | Bauen hat Gameplay-Wirkung (Sicht, Lager, Schlaf) |
| Survival-Lite | Hunger und Sammeln geben dem Tag einen Rhythmus | Verlieren gibt es nicht: Strafen werfen zurück, beenden aber nie den Run |

**Abgrenzung zum Markt:** Turm-Spiele auf Steam sind fast alle Horror/Thriller (z. B. „Lookout Wardens“, „Still Pines: Watchtower“). Smoke Spotters ist die **gemütliche, humorvolle Coop-Variante mit tiefem Ausbau**. Das ist unser USP.

## Design-Säulen

0. **Ambiente zuerst (cozy).** Licht, Dunst, Geräusche und Musik sind das Wichtigste am Spiel. Jede Tageszeit hat eine eigene Stimmung, Abendlicht über dem Tannenmeer ist der Moment, für den man spielt. Nichts ist hektisch, nichts ist gruselig.
1. **Mein Turm.** Jede Wand, Tür, Treppe und Farbe ist eure Entscheidung. Kein Turm sieht wie der andere aus. Screenshots zu teilen soll Spass machen.
2. **Der Blick zählt.** Bauen ist nie nur Deko: Fenster, Höhe, Balkon und Optik verändern, wie gut ihr Rauch seht.
3. **Rhythmus statt Stress.** Morgens ist der Wald bewacht, am Nachmittag seid ihr dran. Ein klarer Tagesrhythmus, der Sammeln und Wachen trennt.
4. **Rückschläge, keine Niederlagen.** Ein übersehener Brand oder Hunger tut spürbar weh (Material, Schäden, Vertrauen), der Turm und der Rang bleiben aber. Man spielt immer weiter.
5. **Warmes Mysterium.** Abes Kassetten, Lichter im Hain, ein Nachbar mit sehr grossen Füssen. Das ist neugierig machend und rührend, nicht gruselig.

## Core Loop

```
          ┌──────────────── Morgenmeldung (08:00 Funk) ────────────────┐
          ▼                                                            │
  [SAMMELN 06–14]  Patrouille wacht  →  Holz/Stein/Schrott/Beeren,     │
   Nahrung, Kassetten, Lieferkisten holen                             │
          │                                                            │
          ▼                                                            │
  [BAUEN & WACHEN 14–21]  im Turm bauen/streichen/einrichten,          │
   Horizont scannen → Rauch? → Fernglas → Feuerpeiler → Funkmeldung    │
          │                     │                                      │
          │                     ├─ früh gemeldet → Gutschriften + Vertrauen
          │                     └─ verpasst → Waldbrand → Schaden/Verlust
          ▼                                                            │
  [NACHT 21–06]  Schlafen (Zeitraffer ×6) oder Nachtwache (Glut sehen)  │
          │                                                            │
          ▼                                                            │
  Bestellen im Funkkatalog → Lieferung jeden 2. Tag um 10:00 (Helikopter)┘
```

### Loops nach Zeitskala

| Skala | Loop |
|---|---|
| Sekunden | Laufen, Aufheben, Hämmern, Platzieren, Pinseln; Fernglas schwenken; Peilung einstellen. |
| Minuten | Sammeltour (Rucksack füllen → Turm → Seilzug), ein Bauteil setzen, ein Brand vom Erspähen bis zur Meldung (ca. 1–3 min). |
| Tag (~16,5 min) | Morgenmeldung → Sammeln → Übergabe an euch (14:00) → Bauen & Wachen → Schlafen. |
| Mehrere Tage | Turmstufe erreichen, Rang aufsteigen, Lieferungen planen, Kassetten finden. |
| Saison (~30–40 Tage) | Ruine → Hauptwache; erstes Ende (Ablösung) nach ca. 10 h; weitere Enden optional. |

## Run-Struktur („Saison“)

- Ein Spielstand ist **eine Saison** auf Kettle Ridge, beginnend an Tag 1, 06:00. Es gibt kein hartes Saisonende. Ab Tag 33 bleibt das Risiko-Band stabil (`world.weather.risk_by_day_band`).
- **Waldbrandgefahr** (1–5) steigt über die Tage: Tag 1–5 Basis 1 … Tag 23–32 Basis 4, dazu Wetter-Modifikator. Stand: umgesetzt als Gefahrenstufe des Tages (Kap. 03).
- **Tutorial-Brand** an Tag 1 um 15:00 im Ring Nah (`fire.tutorial_fire_*`). Ab Tag 2 echte Brände.

## Sieg und Rückschläge (Formeln)

**Es gibt kein Game Over.** Fortschritt ist: Turmstufe (0–5), Rang (0–3), Kassetten (0–12), Enden.

| Ereignis | Auslöser | Folge (Werte in `tuning.penalties`) |
|---|---|---|
| **Waldbrand** | Brand erreicht Ende von Stufe 3 ungemeldet: `age >= Σ duration_s[0..3]` (Spielzeit; nachts × `night_growth_mult`) | Vertrauen −12; 3 zufällige Nicht-Kern-Bauteile „verkohlt“ (Funktion aus, Reparatur = 50 % der Kosten; höchstens 25 % des verbauten Werts); Aussenlager −25 % (Innenlager und feuerfeste Truhe sicher); betroffene Zone liefert 3 Tage nur 30 %. Höchstens **1 Waldbrand-Strafe pro Tag**, weitere Brände kosten je −4 Vertrauen. |
| **Ohnmacht (Hunger)** | Sättigung 0 für 60 s (Coop: Mitspieler kann in dieser Zeit füttern) | 50 % der getragenen Materialien weg (Werkzeuge bleiben), Aufwachen im Turmbett (bzw. am Spawn), +3 Spielstunden, Sättigung 30, Vertrauen −2. Stand: gebaut (`SurvivalService.Faint.cs`), aber mit `survival.faint_enabled` false abgeschaltet; bei Sättigung 0 gelten darum nur die milden Folgen aus Kap. 04 (Ausdauer, Tempo). Aufwachen am Feldbett beim Turm; das Füttern durch Mitspieler fehlt. Offener User-Entscheid, siehe Kap. 04. |
| **Fehlmeldung** | Funkmeldung ohne echten Brand im Sektor (± 10°) | Vertrauen −2. |

**Leitplanken:** Kernteile unzerstörbar · Vertrauen ≥ 0 · **Rang sinkt nie** · keine Strafe stapelt sich am selben Tag über die Grenzen oben hinaus.

## Story: Abe Lindqvist und der Nachbar

**Hintergrund (nur über Kassetten, Notizen, Fundstücke erzählt):** Abe Lindqvist (geb. 1946) kam 1971 als junger Wächter auf den Kettle Ridge, später mit seiner Frau Margit. Nach dem grossen Brand von 1988 und Budgetkürzungen wurde die Station 1994 offiziell geschlossen. Abe blieb, inoffiziell geduldet, und hielt den Turm bis ins hohe Alter in Schuss. Margit starb 2009, Abe sprach danach seine Gedanken auf Kassetten, „damit es jemand hört, wenn ich nicht mehr hier bin“. Ein Sturm 2021 riss den Turm halb ein, Abe war da schon fort. Wohin, verraten erst die Kassetten.

| # | Titel | Inhalt (Kurzfassung, Ton: warm, trocken-witzig) |
|---|---|---|
| 1 | Willkommen auf Kettle Ridge | Abe begrüsst „wer auch immer das findet“, erklärt die Morgenmeldung und dass man den Rauch „im Bauch spürt, bevor man ihn sieht“. |
| 2 | Margits Werkbank | Erinnerungen an Margit, die alles im Turm in fröhlichen Farben gestrichen hat. Er erklärt, warum er nie neu gestrichen hat. |
| 3 | Die Saison 1988 | Der grosse Brand, den Abe zu spät sah. Daher kommt seine Regel: „Nach 14 Uhr gehört der Wald dir.“ |
| 4 | Pfannkuchen für den Nachbarn | Abe stellt jeden Sonntag Pfannkuchen an den Waldrand, „für den Nachbarn“. Schaltet das Rezept frei. |
| 5 | Sie schliessen die Station | Ein Brief aus der Zentrale 1994. Abe trägt ihn vor und knüllt ihn hörbar zusammen. |
| 6 | Wie man ein Gewitter überlebt | Der Blitzhocker mit Glasfüssen. Abe erzählt halb Anleitung, halb Anekdote. Schaltet den Blitzhocker frei. |
| 7 | Lichter im Hain | Seltsame, sanfte Lichter im Alten Hain. Abe ist nicht beunruhigt, eher neugierig. |
| 8 | Ich bleibe | Abe entscheidet sich bewusst, hier oben alt zu werden. Er spricht über Ruhe, Vögel und den Blick vom Balkon. |
| 9 | Spuren, so gross wie Teller | Fussabdrücke am Hain. Abe lacht: „Der Nachbar hat Schuhgrösse 60.“ |
| 10 | Ein Paket ohne Absender | Liegt an Tag 18 in einer Lieferkiste (die Zentrale hat es in Abes Postfach gefunden). Abe bedankt sich bei „wem auch immer“ für Hilfe in einem harten Winter. |
| 11 | Die Hand zittert | Abe wird gebrechlich. Er hat sich entschieden, seine letzten Wochen an seinem Lieblingsort zu verbringen, „wo Margit und ich die Sterne gezählt haben“. |
| 12 | Peilung 012, zwei Meilen | Versteckt im Sockel des Feuerpeilers (nur mit repariertem Peiler zu finden). Abe nennt die Peilung zum versteckten See. Damit wird der POI freigeschaltet. |

**Ende 2 (Abes Vermächtnis):** Am versteckten See steht Abes kleine Hütte. Dort liegen sein Hut, ein letzter Brief („Halt den Turm am Leben. Und vergiss die Pfannkuchen nicht.“) und frische Wildblumen, die jemand hingelegt hat. Ein Grabkreuz gibt es nicht, nur einen Stein mit seinen und Margits Initialen. Den Hut nehmt ihr mit und hängt ihn an den Hutständer im Turm. Danach gibt es einen kurzen Abspann, und ihr spielt weiter.

## Enden (Daten: `progression.endings`)

| Ende | Bedingung | Inszenierung | Ziel |
|---|---|---|---|
| **1 · Die Ablösung** | Rang 3 (Hauptwächter) **und** Turmstufe ≥ 4 | Die Zentrale kündigt die Ablösung an. Beim nächsten Liefertermin landet ein Helikopter mit einem jungen Ablöser. Wahl: **Einsteigen** (Abflug über den eigenen Turm, Credits, danach Rückkehr in den Spielstand) oder **Bleiben** (die Zentrale ernennt euch zur Dauerbesatzung). | ~10 h |
| **2 · Abes Vermächtnis** | 12 Kassetten + versteckten See besucht + Turmstufe ≥ 3 | siehe oben | ~9 h (parallel) |
| **3 · Perfekte Saison** | 10 Tage ohne Waldbrand am Stück, 8 Kameras, Turmstufe 5 | Die Station wird offiziell Hauptwache. Feier mit Pfannkuchen auf dem Dachausguck. | ~18 h |
| **4 · Der Nachbar** (geheim) | 3 Fotos des Nachbarn + 3× Pfannkuchen am Hain abgelegt | Der Nachbar (gross, zottelig, schüchtern) stapft nachts zum Turm, setzt sich unten hin und schaut mit euch in die Sterne. Danach liegt ein riesiger Tannenzapfen als Geschenk vor der Tür. | ~14 h |

Nach **jedem** Ende: Weiterspielen im selben Spielstand möglich (`post_ending.continue_allowed`). Nach dem ersten Ende werden Drohne, Goldfarbe und Abes Hut (kosmetisch) freigeschaltet. Optional gibt es eine **Neue Saison**: Der Turm bleibt, die Risiko-Bänder starten neu, und man erhält +1 Prestige-Stern.

## Session-Länge

- Spieltag ≈ **16,5 min Echtzeit** (15 h wach × 60 s + 9 h Schlaf ÷ 6).
- Typische Session 60–90 min ≈ 4–5 Tage. Speichern beim Schlafen (Autosave) und jederzeit im Pausenmenü (Host).
- Erstes Ende (Ablösung) laut Sim: Median Tag 34 solo / Tag 32 coop ≈ 8,8–9,5 h reine Spielzeit + Overhead (Menüs, Kassetten, Erkundung) ≈ **10 h**.
