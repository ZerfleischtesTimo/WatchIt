# Shorts-Plan: Entwicklung zeigen, Wishlists holen

Ergänzt GDD Kap. 14 (Kanäle, Rhythmus, Regeln). Hier steht, **wie ein Short entsteht** und **welche Shorts zuerst kommen**.

Vorbild für das Format: vedinad (Megabonk). Kurze Clips aus der laufenden Entwicklung: Was ist der Stand, woran sitze ich, was ging schief. Kein Trailer-Ton, kein Skript-Vorlesen.

## Grundidee

Wir erzählen die Entstehung in der Reihenfolge, in der ein Zuschauer sie verstehen will: erst die Idee, dann die Bäume, dann der Turm, dann die Welt, dann das Spiel. Tatsächlich ist manches davon schon gebaut. Darum gilt:

- **Nachgestellt ist nur die Reihenfolge.** Alles, was im Bild ist, gibt es wirklich. Wenn ein Short «drei Baumarten» zeigt, werden die drei gebaut, auch wenn die Tanne schon feststeht.
- **Keine erfundenen Aussagen**: keine falschen Zeitangaben («seit zwei Jahren»), keine Features, die nicht laufen.
- **Offen (Entscheid User):** Wie wir mit dem KI-Anteil umgehen. Steam verlangt bei der Einreichung Angaben zu KI-generierten Inhalten. Empfehlung: in den Shorts nicht «alles von Hand» behaupten; ob und wie wir es aktiv erwähnen, entscheidet der User.

## So entsteht ein Short

1. **Thema wählen** aus der Liste unten. Ein Short = eine Frage oder ein Problem.
2. **Material bauen**, falls es noch fehlt (Spalte «Dafür nötig»). Das ist echte Arbeit am Spiel, kein Wegwerf-Material.
3. **Aufnehmen:** Engine-Aufnahmen über `tools/test/capture.sh` (Einzelbilder, Fahrten kommen mit der Clip-Kamera), Blender-Ansichten aus dem Viewport, Referenzbilder als Collage. Hochformat 1080×1920.
4. **Schneiden:** 20–40 s. Erstes Bild ist schon das Thema, kein Logo. Harte Schnitte, Untertitel immer.
5. **Ton:** Stimme (User oder später entschieden) oder nur Text-Einblendungen. Die Sprechtexte unten sind Stichworte, frei gesprochen, nicht abgelesen.
6. **Ende:** eine Frage an die Zuschauer, dann «Wishlist auf Steam» (sobald die Seite steht; vorher «Folgen, dann siehst du, wie es weitergeht»).
7. **Posten:** YouTube Shorts zuerst, dann TikTok und Reels. Kommentare in den ersten zwei Stunden beantworten. Antworten, die etwas entscheiden, landen im nächsten Short.

**Offen:** Sprache der Shorts. Englisch bringt mehr Reichweite, Deutsch ist für den User einfacher zu sprechen. Möglich: Englisch gesprochen oder nur englische Einblendungen.

## Staffel 1: Von der Idee zum ersten Abend im Turm

Jeder Eintrag: was man sieht, was gesagt wird (Stichworte), Schlussfrage, was dafür noch gebaut werden muss.

### 1 · Die Idee
- **Bild:** Leere Godot-Szene, ein grauer Klotz auf einer Fläche. Schnitt auf zwei, drei Fotos von echten Feuerwachtürmen.
- **Sagen:** Ich will ein Coop-Spiel machen, in dem man zusammen einen alten Feuerwachturm herrichtet und über den Wald wacht. Im Moment habe ich das hier. (Klotz.)
- **Frage:** Würdest du so etwas mit Freunden spielen?
- **Dafür nötig:** Graubox-Szene (schnell gebaut), 2–3 Fotos mit freier Lizenz.

### 2 · Welche Bäume?
- **Bild:** Drei Baumarten nebeneinander im Blender-Viewport: Tanne, Kiefer, Laubbaum. Dann je ein kleiner Wald aus jeder Art in der Engine.
- **Sagen:** Erste Frage: Was für ein Wald? Ich habe drei Bäume modelliert. Kiefern sehen von oben löchrig aus, Laubbäume wirken wie ein Park. Tannen geben diese gezackte Linie am Horizont. Ich nehme Tannen.
- **Frage:** Team Tanne oder hätte ich anders wählen sollen?
- **Dafür nötig:** Kiefer und Laubbaum als Modelle (Birke entsteht ohnehin als Akzent), drei Testwäldchen.

### 3 · Ein Baum ist kein Wald
- **Bild:** 45 000-mal derselbe Baum, sieht kopiert aus. Dann drei Varianten, zufällige Grösse und Drehung. Vorher/Nachher-Wischer.
- **Sagen:** 45 000 Bäume. Problem: Es ist 45 000-mal derselbe. Drei Varianten, etwas Zufall, fertig.
- **Frage:** Fällt dir die Wiederholung noch auf?
- **Dafür nötig:** Aufnahme mit nur einer Variante (Schalter in der Streuung).

### 4 · Wie soll der Turm aussehen?
- **Bild:** Collage aus Referenzfotos echter Ausgucke (Holzgerüst, Stahlgerüst, Hütte auf Fels). Dann die Graubox des Turms, dann das heutige Modell.
- **Sagen:** Der Turm ist die Hauptfigur. Ich habe mir echte angeschaut. Mir gefällt der hohe Holzturm mit der kleinen Kabine und dem Balkon rundherum. So in die Richtung.
- **Frage:** Welcher der drei gefällt dir?
- **Dafür nötig:** Referenzbilder mit freier Lizenz, Graubox-Turm.

### 5 · «Sieht aus wie aus Knete»
- **Bild:** Altes Turm-Modell mit runden Kanten gross im Bild. Dann das kantige. Vergleich liegt schon vor: `art/engine/Compare_Edges_2026-12-21.png`.
- **Sagen:** Erster Versuch: alles weich und rund. Sah aus wie Knete. Holz ist gesägt, nicht gegossen. Also Kanten hart, nur eine winzige Fase.
- **Frage:** Siehst du den Unterschied?
- **Dafür nötig:** nichts, Material ist da.

### 6 · Warum ist der Turm kaputt?
- **Bild:** Ruine: fehlende Stufen, Bretter vor den Fenstern, Loch im Dach. Kamera steigt die Treppe hoch bis zur gesperrten Stelle.
- **Sagen:** Der Turm steht seit Jahren leer. Der alte Wächter, Abe, ist verschwunden. Ihr übernehmt und baut ihn wieder auf. Was mit Abe passiert ist, findet ihr unterwegs heraus.
- **Frage:** Was glaubst du, ist mit Abe passiert?
- **Dafür nötig:** Kamerafahrt die Treppe hoch.

### 7 · Der Himmel war leer
- **Bild:** Vorher: blauer Verlauf, eine graue Bergwand. Nachher: Wolken, gestaffelte Bergketten, Abendlicht. Liegt vor: `art/engine/Compare_Ambiente_2026-12-21.png`.
- **Sagen:** Vom Turm schaut man die meiste Zeit in die Ferne. Und da war nichts. Jetzt: Wolken, drei Bergketten hintereinander, Dunst dazwischen.
- **Frage:** Morgen, Mittag oder Abend: Welche Stimmung gewinnt?
- **Dafür nötig:** Zeitraffer eines Tages vom Balkon.

### 8 · Nacht im Turm
- **Bild:** Es wird dunkel, die Lampe in der Kabine geht an, Sterne, Mond. Von aussen: das eine helle Fenster im Wald.
- **Sagen:** Das wollte ich von Anfang an: nachts im Turm sitzen, Lampe an, draussen alles ruhig.
- **Frage:** Fehlt noch was für die Stimmung?
- **Dafür nötig:** Lampen-Modell, Ton (Grillen, Wind).

### 9 · Rauch
- **Bild:** Panorama, fünf Sekunden nichts sagen. Dann Zoom auf die dünne Säule am Horizont.
- **Sagen:** Siehst du ihn? … Da. Das ist das Spiel: Rauch finden, bevor es ein Waldbrand wird.
- **Frage:** Wie lange hast du gebraucht?
- **Dafür nötig:** Rauch bei Tag sauber (nachts leuchtet er noch zu hell).

### 10 · Wo genau brennt es?
- **Bild:** Markieren mit F, zum Funkgerät, Meldung, Gutschrift erscheint. Daneben ein Foto eines echten Feuerpeilers (Osborne Fire Finder).
- **Sagen:** Sehen reicht nicht, man muss melden, wo. Echte Wächter hatten dafür eine Peilscheibe. Die kommt auch ins Spiel. Im Moment: markieren und funken.
- **Frage:** Soll die Peilung von Hand sein oder automatisch?
- **Dafür nötig:** Funkgerät-Modell; die Peilscheibe ist ein späteres Paket.

### 11 · Zu zweit
- **Bild:** Zwei Spieler: einer sammelt Holz, einer steht oben und ruft den Rauch aus. Lobby-Bildschirm kurz.
- **Sagen:** Das Ganze ist für Freunde gedacht. Einer baut, einer wacht. Oder beide verschlafen den Brand.
- **Frage:** Wärst du der, der baut, oder der, der oben sitzt?
- **Dafür nötig:** Spielerfigur (wartet auf Referenzbilder des Users), Aufnahme mit zwei Clients.

### 12 · Was ging schief
- **Bild:** Sammlung echter Fehler: Sammelstelle mitten in einer Tanne, Rucksack-Anzeige oben links statt unten, Rauch 15° daneben.
- **Sagen:** Nicht alles klappt beim ersten Mal. (Clips laufen lassen.)
- **Frage:** Welcher Bug soll im Spiel bleiben?
- **Dafür nötig:** Fehler beim Auftreten aufnehmen (ab jetzt jedes Mal ein Bild nach `art/engine/bugs/`).

## Danach (Themen-Vorrat)

Bodenbewuchs (Farne, Pilze, Stümpfe), Lagerfeuer und Feldbett, Bauen und Anmalen des Turms, Fernglas, Fehlalarme (Nebel, Staub, Grillrauch), Helikopter-Lieferung, Abes Kassetten, Tiere, Musik und Ton, erstes Mal mit Fremden gespielt.

## Was der Plan vom Spiel braucht

| Für Short | Arbeit | Stand |
|---|---|---|
| 1, 4 | Graubox-Szene und Graubox-Turm | offen |
| 2 | Kiefer, Laubbaum, drei Testwäldchen | Birke in Arbeit, Kiefer offen |
| 3 | Schalter «nur eine Baumvariante» | offen |
| 6, 7 | Clip-Kamera (Fahrt, Zeitraffer), Hochformat-Aufnahme | offen, `capture.sh` kann Einzelbilder |
| 8 | Lampen-Modell, Ton | Modell in Arbeit, Ton offen |
| 9 | Rauch bei Nacht und Peilung prüfen | offen |
| 11 | Spielerfigur | wartet auf Referenzen |
| alle | Steam-Seite für den Wishlist-Link | offen (User) |
