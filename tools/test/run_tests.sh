#!/usr/bin/env bash
# Alle automatischen Pruefungen, headless (kein Fenster), immer mit --no-steam. Bricht beim ersten Fehler ab.
# Solo:
#    1. Daten-Lint                      2. C#-Build                        3. Selbsttest in der Engine
#    4. Turm-Kollision (Bot laeuft)     5. Wald-Kollision (Tanne)          6. Sammeln
#    7. Schlafen (Zeitraffer, Tag 2)    8. Brand waechst zum Waldbrand     9. Rauch markieren und melden
#    duty: Tagesdienst beim Tageswechsel (+2 V, +10 CR ohne Waldbrand) und Morgenmeldung am Funkgeraet (+1 V)
#    store: Lager am Turm (einlagern), Bauen und Reparieren bezahlt aus dem Lager, ueberall auf dem Stationsgelaende, sonst nicht
#    orders: Bestellen am Anschlagbrett (Gutschriften sinken), Lieferung beim Tageswechsel, Abwurfkiste oeffnen (Werkzeug erhalten)
#    cook: Kochen am Lagerfeuer (Bot braet 3 Pilze zur Pilzpfanne ueber die Liste; roher Fisch wird gebraten und danach gegessen)
#    food: Hunger und Essen aus der Hand (Bot isst Beeren aus der Hotbar, Saettigung steigt; ueber die Nacht sinkt sie, aber nicht auf 0)
#    drop: Ablegen in die Welt (G) und wieder aufheben (Bot legt 5 Holz ab und nimmt sie zurueck)
#    quests: Auftraege (erster Auftrag durch Sammeln erledigt, Sprung per --quest, Reparatur-Auftrag gibt die Axt, Bau-Auftrag, schon Erfuelltes zaehlt sofort)
#    binoculars: Fernglas (Bot haelt es ans Auge: Sichtfeld eng; Glimmen auf 2000 m ist nur durchs Fernglas markierbar)
#    basebuild: Setzen, Aufwerten gegen den Kostenunterschied, Abbauen, Tor und Hochbeet benutzen, Beispiel-Station (--base-demo) mit Gemuetlichkeit speichern und laden
#    danger: Gefahrenstufe des Tages (Tag 1 = Stufe 1, --danger=5 gilt auch nach dem Tageswechsel; die Raten prueft der Selbsttest)
# Netz, je 2 Instanzen (entfaellt mit --skip-net):
#   10. Lobbytest (LAN)                11. Direktverbindung --host/--join und Ablehnung fremder Builds
#   12. Sammeln im Netz                13. Schlafen im Netz               14. Melden im Netz
#    net-store: Einlagern im Netz (Client lagert ein, Nachzuegler bekommt den Bestand)
# Erfolg = letzte Zeile "ALLE TESTS OK". Nie zwei Laeufe gleichzeitig (fester ENet-Port, eine LAN-Suche pro Rechner).
# Nicht enthalten: Balancing-Sim (tools/balancing/sim.py), Modell-Validator (tools/blender/validate_models.py), Bilder, Export.
# Aufruf: tools/test/run_tests.sh [--parallel[=N]] [--skip-net] [--only=<schritt>[,<schritt>...]] [--list]
#   TEST_BASE=<n>  (Umgebung) verschiebt die Plaetze: laeuft in einer zweiten Arbeitskopie (git worktree) gleichzeitig ein Test, dort z. B.
#                TEST_BASE=20 mit --parallel bzw. TEST_SLOT=20 mit --only setzen (sonst gleiche Ports und Einstellungsdateien).
#   --parallel   alle Schritte, aber N (Vorgabe 4) unabhaengige gleichzeitig: erst lint und build, dann der Rest. Jeder Platz hat
#                eigene Einstellungsdateien und einen eigenen Port. Gleiche Pruefungen, meldet am Ende ebenso "ALLE TESTS OK".
#   --skip-net   Schritte 10-14 auslassen
#   --only=...   nur die genannten Schritte, in der gewohnten Reihenfolge (zum Wiederholen eines einzelnen Schritts).
#                Namen: lint build selftest tower forest gather sleep fire report repair store save duty food drop faint orders cook tools binoculars quests danger furniture basebuild | lobby direct net-gather net-sleep net-report net-repair net-store net-food net-drop net-order net-reward net-cook net-tools net-duty net-furniture net-basebuild net-state
#                Die letzte Zeile lautet dann "NUR ... OK", NICHT "ALLE TESTS OK": Vor einem Commit zaehlt nur der volle Lauf.
#                --only baut nicht von selbst: nach C#-Aenderungen "build" mit angeben (--only=build,selftest).
#   --list       Schrittnamen ausgeben und beenden
set -euo pipefail
STEPS_SOLO=(lint build selftest tower forest gather sleep fire report repair store save duty food drop faint orders cook tools binoculars quests danger furniture basebuild)
STEPS_NET=(lobby direct net-gather net-sleep net-report net-repair net-store net-food net-drop net-order net-reward net-cook net-tools net-duty net-furniture net-basebuild net-photo net-state)
SKIP_NET=0; ONLY=""; PARALLEL=0
SLOT="${TEST_SLOT:-}"; SLOT_TAG="${SLOT:+_$SLOT}"   # Platz im parallelen Lauf (leer = allein)
for arg in "$@"; do
  case "$arg" in
    --skip-net) SKIP_NET=1 ;;
    --parallel) PARALLEL=4 ;;
    --parallel=*) PARALLEL="${arg#*=}" ;;
    --only=*)   ONLY="${arg#*=}" ;;
    --list)     printf '%s\n' "${STEPS_SOLO[@]}" "${STEPS_NET[@]}"; exit 0 ;;
    *)          echo "Unbekanntes Argument: $arg (erlaubt: --skip-net, --only=<schritt>[,...], --list)" >&2; exit 64 ;;
  esac
done
if [[ -n "$ONLY" ]]; then
  for o in ${ONLY//,/ }; do
    known=0
    for s in "${STEPS_SOLO[@]}" "${STEPS_NET[@]}"; do [[ "$s" == "$o" ]] && known=1; done
    [[ $known -eq 1 ]] || { echo "Unbekannter Schritt: $o. Schritte: ${STEPS_SOLO[*]} ${STEPS_NET[*]}" >&2; exit 64; }
    if [[ $SKIP_NET -eq 1 ]]; then
      for s in "${STEPS_NET[@]}"; do
        [[ "$s" != "$o" ]] || { echo "--only=$o ist ein Netz-Schritt und vertraegt sich nicht mit --skip-net." >&2; exit 64; }
      done
    fi
  done
elif [[ "${*}" == *"--only="* ]]; then
  echo "--only braucht einen Schrittnamen (--list zeigt sie)." >&2; exit 64
fi
if [[ $PARALLEL -gt 0 ]]; then
  [[ -z "$ONLY" ]] || { echo "--parallel und --only schliessen sich aus." >&2; exit 64; }
  SELF="$(cd "$(dirname "$0")" && pwd)/run_tests.sh"
  "$SELF" --only=lint,build | grep -v "^NUR " || { echo "FEHLER in lint/build"; exit 1; }
  # Lange Schritte zuerst, damit am Ende kein einzelner Platz nachlaeuft.
  ORDER=(furniture cook selftest tools faint direct net-furniture store food duty quests orders tower danger binoculars save report repair)
  for s in "${STEPS_SOLO[@]}" "${STEPS_NET[@]}"; do [[ " ${ORDER[*]} lint build " == *" $s "* ]] || ORDER+=("$s"); done
  if [[ $SKIP_NET -eq 1 ]]; then KEEP=(); for s in "${ORDER[@]}"; do [[ " ${STEPS_NET[*]} " == *" $s "* ]] || KEEP+=("$s"); done; ORDER=("${KEEP[@]}"); fi
  PLOG="$(mktemp -d)"; export SELF PLOG
  printf '%s\n' "${ORDER[@]}" | xargs -P "$PARALLEL" -I{} --process-slot-var=TEST_SLOT bash -c \
    'export TEST_SLOT=$((TEST_SLOT + ${TEST_BASE:-0})); t=$SECONDS; if "$SELF" --only={} >"$PLOG/{}.log" 2>&1; then echo "OK      {} ($((SECONDS-t)) s)"; else echo "FEHLER  {} ($((SECONDS-t)) s)"; touch "$PLOG/{}.failed"; fi' || true
  DONE=0; for s in "${ORDER[@]}"; do grep -q "^NUR $s OK" "$PLOG/$s.log" 2>/dev/null && DONE=$((DONE+1)) || { touch "$PLOG/$s.failed"; }; done
  if ls "$PLOG"/*.failed >/dev/null 2>&1; then
    for f in "$PLOG"/*.failed; do n="$(basename "$f" .failed)"; echo; echo "---- $n"; tail -15 "$PLOG/$n.log"; done
    echo; echo "TESTS FEHLGESCHLAGEN ($DONE/${#ORDER[@]} OK), Logs: $PLOG"; exit 1
  fi
  grep -h "SELFTEST OK" "$PLOG/selftest.log" | tail -1
  echo "$DONE Schritte OK, Logs: $PLOG"
  if [[ $SKIP_NET -eq 1 ]]; then echo "ALLE SOLO-TESTS OK (ohne Netz)"; else echo "ALLE TESTS OK"; fi
  exit 0
fi
source "$(dirname "$0")/godot_env.sh"
LOG="$(mktemp -d)"
# step <name> <titel>: gibt den Titel aus und liefert 0, wenn der Schritt laufen soll (ohne --only: immer).
step() {
  if [[ -n "$ONLY" && ",$ONLY," != *",$1,"* ]]; then return 1; fi
  echo; echo "== $2"
}
# Bot laeuft eine Strecke, check_pos.py prueft die Endposition. Von "tower" und "forest" benutzt.
# Hoehen relativ zur Kuppe (Turmfuss y = 32): Podest 1 = 35.05, Kabinenboden = 41.05.
walk() { # <bezeichnung> <tp> <laufzeit_s> <min> <max> [achse]
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-turn=0 --bot-walk-s="$3" --tp="$2" \
    --quit-after=6 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/walk.log" 2>&1 || true
  "$PYTHON" "$ROOT/tools/test/check_pos.py" "$LOG/walk.log" "$1" "$4" "$5" "${6:-y}" || { echo "Log: $LOG/walk.log"; exit 1; }
}

if step lint "Daten-Lint"; then
  "$PYTHON" "$ROOT/tools/data/lint_data.py"
fi

if step build "C#-Build"; then
  dotnet build "$ROOT/godot/SmokeSpotters.csproj" -v q -nologo 2>&1 | tail -3
fi

if step selftest "Selbsttest (headless)"; then
  "$GODOT" --headless --path "$ROOT/godot" -- --selftest --no-steam --settings=user://selftest$SLOT_TAG.cfg >"$LOG/selftest.log" 2>&1 || true
  grep -E "SELFTEST|SCRIPT ERROR|ERROR:" "$LOG/selftest.log" || true
  grep -q "SELFTEST OK" "$LOG/selftest.log" || { echo "Selbsttest fehlgeschlagen, Log: $LOG/selftest.log"; exit 1; }
  if grep -q -E "SCRIPT ERROR|ERROR:" "$LOG/selftest.log"; then echo "Fehler im Log: $LOG/selftest.log"; exit 1; fi
fi

if step tower "Turm-Kollision (Solo, headless)"; then
  walk "Intakte Treppe hinauf"        "-2.4,32.1,0.5,-90" 2.5 34.8 35.3
  # Von aussen (Westseite) unter den Kopfbaendern durch zum Antritt und die Treppe hinauf: kein Balken im Weg.
  walk "Einstieg von aussen"          "-5.5,32.2,0.5,-90" 3.6 33.2 35.3
  walk "Intakte Treppe hinunter"      "2.2,35.2,0.5,90"   1.6 31.9 32.3
  # Seit dem Stufensteigen kommt man die ersten heilen Stufen hinauf (gemessen 36.6), an der Luecke ist Schluss (Podest 2 = 38.05).
  walk "Kaputter Lauf bleibt gesperrt" "1.5,35.2,-0.5,90"  3.0 34.9 37.4
  walk "Kabinenboden traegt"          "0,41.3,0,0"        0   40.9 41.2
  # Ganzer Aufstieg ohne Sprung: Boden, Podest 1, Podest 2, durch das Treppenloch in die Kabine (User-Befund 21.12.2026:
  # Bretterkante am Podest, Gelaender im Weg, Kopf an der Kabinendiele).
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --repaired=stair_2,stair_3,floor_1,floor_2,floor_3 \
    --tp=-4.5,32.2,0.5,-90 "--bot-path=-2.0,0.5;2.2,0.5;2.2,-0.5;-2.2,-0.5;-2.2,0.65;2.2,0.65;2.2,-0.5;0,-1.2;-1.5,-1.5" \
    --quit-after=24 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/climb.log" 2>&1 || true
  grep -q "Pfad Punkt 8 erreicht y=41.0" "$LOG/climb.log" || { echo "Aufstieg bis in die Kabine fehlgeschlagen, Log: $LOG/climb.log"; grep "HAENGT\|Hindernis" "$LOG/climb.log" | head -3; exit 1; }
  echo "OK  Aufstieg vom Boden bis in die Kabine ohne Sprung"
fi

if step forest "Wald-Kollision (Solo, headless)"; then
  # Tanne bei (-10.20, -14.23) mit freier Anlaufstrecke; ohne Stamm kaeme der Bot bis etwa z = -15.6.
  walk "Tanne haelt den Spieler auf"  "-10.2,32.3,-11.2,0" 3 -14.1 -13.5 z
  # Gestreute Kiefer (scatter.layers "pine", collide) bei (4.2, 54.9), Skala 1.23; ohne Stamm kaeme der Bot bis etwa z = 53.2.
  walk "Kiefer haelt den Spieler auf" "4.2,21.4,57.6,0" 3 55.3 55.9 z
fi

if step gather "Sammeln (Solo, headless)"; then
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-gather --quit-after=14 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/gather.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/gather.log"; then echo "Fehler im Log: $LOG/gather.log"; exit 1; fi
  grep -o -E "inv=[a-z_]+=[0-9]\S* hostinv=\S+ nodes=[1-9][0-9]*/[0-9]+" "$LOG/gather.log" \
    || { echo "Bot hat nichts gesammelt, Log: $LOG/gather.log"; exit 1; }
fi

if step sleep "Schlafen (Solo, headless)"; then
  # Start 05:36 neben dem Feldbett: Ohne Schlaf waere nach 14 s erst 05:50, mit Zeitraffer beginnt Tag 2.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-sleep --hour=5.6 --tp=6,32.3,5,0 --quit-after=14 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/sleep.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/sleep.log"; then echo "Fehler im Log: $LOG/sleep.log"; exit 1; fi
  grep -q "\[Schlaf\] Alle wach, Tag 2" "$LOG/sleep.log" && grep -o -E "sleep=0/1 .*time=running/2/06:[0-9]+/morning" "$LOG/sleep.log" \
    || { echo "Schlafen hat den Tag nicht gewechselt, Log: $LOG/sleep.log"; exit 1; }
fi

if step fire "Brand waechst zum Waldbrand (Solo, Zeitraffer, headless)"; then
  # 15:00 (keine Patrouille mehr), Brand im Nordosten: 420 Spielminuten bis zum Waldbrand, bei x60 rund 8 s.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --hour=15 --fire-at=45,400 --time-scale=60 --quit-after=12 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/fire.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/fire.log"; then echo "Fehler im Log: $LOG/fire.log"; exit 1; fi
  for want in "1 entsteht: Peilung 45, 400 m" "(Tutorial-Brand)" "1 Stufe 3" "1 wird zum Waldbrand, Vertrauen -12"; do
    grep -q -F "[Brand] $want" "$LOG/fire.log" || grep -q -F "$want" "$LOG/fire.log" || { echo "Fehlt im Log: $want ($LOG/fire.log)"; exit 1; }
  done
  # Der Tutorial-Brand bleibt ohne Meldung auf Stufe 1 stehen.
  grep -o -E "fires=2:s1 danger=[0-9] eco=0/[0-9]+/candidate" "$LOG/fire.log" || { echo "Tutorial-Brand nicht auf Stufe 1, Log: $LOG/fire.log"; exit 1; }
fi

if step danger "Gefahrenstufe des Tages (Solo, headless)"; then
  # Dass bei hoher Stufe mehr Braende entstehen, ist in einem kurzen Lauf nicht verlaesslich messbar (Zufall, Obergrenze,
  # Mindestabstand): die Raten prueft der Selbsttest (Abschnitt "Gefahrenstufe"), hier nur das Feld danger= und der Tageswechsel.
  # TODO Erwartungen ungemessen. Lauf 1: Tag 1 hat Band-Grundwert 1 und das Startwetter (clear, Zuschlag 0), also Stufe 1.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-walk-s=0 --bot-turn=0 --quit-after=3 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/danger1.log" 2>&1 || true
  # Lauf 2: Start 05:54, bei x60 beginnt nach 0.1 s Tag 2; die festgesetzte Stufe 5 gilt an beiden Tagen.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-walk-s=0 --bot-turn=0 --danger=5 --hour=5.9 --time-scale=60 \
    --quit-after=3 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/danger2.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/danger1.log" "$LOG/danger2.log"; then echo "Fehler im Log: $LOG/danger1.log, danger2.log"; exit 1; fi
  grep -q -F "[Gefahr] Tag 1: Stufe 1" "$LOG/danger1.log" && grep -o -E "fires=\S+ danger=1 eco=" "$LOG/danger1.log" \
    || { echo "Tag 1 hat nicht Stufe 1, Log: $LOG/danger1.log"; exit 1; }
  grep -q -F "[Gefahr] Tag 2: Stufe 5" "$LOG/danger2.log" \
    && grep -o -E "fires=\S+ danger=5 eco=.* time=running/2/" "$LOG/danger2.log" \
    || { echo "--danger=5 gilt nicht ueber den Tageswechsel, Log: $LOG/danger2.log"; exit 1; }
fi

if step report "Rauch markieren und melden (Solo, headless)"; then
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-report --bot-hold-scale=0.2 --hour=15 --fire-at=120,900 \
    --tp=3,32.3,6,0 --quit-after=14 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/report.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/report.log"; then echo "Fehler im Log: $LOG/report.log"; exit 1; fi
  grep -o -E "fires=1:s0mr\S* danger=[0-9] eco=2/84/candidate" "$LOG/report.log" || { echo "Meldung nicht gutgeschrieben, Log: $LOG/report.log"; exit 1; }
  # Mit Feuerpeiler (Beispiel-Turm Stufe 3 hat einen): genaue Peilung, volle Gutschrift (40 statt 24 CR)
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-report --bot-hold-scale=0.2 --hour=15 --fire-at=120,900 \
    --stage-demo=3 --tp=3,32.3,6,0 --quit-after=14 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/report2.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/report2.log"; then echo "Fehler im Log: $LOG/report2.log"; exit 1; fi
  grep -o -E "\[Brand\] 1 gemeldet von Peer 1: Stufe 0, \+40 CR, \+3 V, mit Feuerpeiler" "$LOG/report2.log" || { echo "Feuerpeiler wirkt nicht, Log: $LOG/report2.log"; exit 1; }
fi

if step drop "Ablegen und Aufheben (Solo, headless)"; then
  # Der Bot nimmt 5 Holz, legt sie nach 2 s vor die Fuesse und hebt sie 1 s spaeter wieder auf.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-walk-s=0 --bot-turn=0 --give=wood:5 --bot-drop=wood --hour=15 --tp=6,32.3,5,0 \
    --quit-after=8 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/drop.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/drop.log"; then echo "Fehler im Log: $LOG/drop.log"; exit 1; fi
  grep -E "\[Ablegen\] Peer 1 legt wood x5 ab" "$LOG/drop.log" || { echo "Nichts abgelegt, Log: $LOG/drop.log"; exit 1; }
  grep -E "\[Ablegen\] Peer 1 hebt wood x5 auf$" "$LOG/drop.log" || { echo "Nicht wieder aufgehoben, Log: $LOG/drop.log"; exit 1; }
fi

if step save "Speichern und Laden (Solo, headless)"; then
  # Lauf 1 sammelt, repariert und hat einen Brand; beim Testende wird in einen eigenen Ordner gespeichert.
  # Lauf 2 laedt den Stand: Lage, Rucksack, geleerte Stellen, Braende, Wirtschaft und Turm muessen gleich sein,
  # ebenso Werkzeuge im Besitz, Auftrag, Lager, Bestellungen und Tageszaehler. Die Saettigung startet in Lauf 1
  # bei 55 (--hunger, klar unter dem Startwert 80) und darf nach dem Laden hoechstens einen Punkt abweichen (sie sinkt weiter).
  # TODO Erwartung ungemessen: food rund 54 in Lauf 1 (55 minus 4 pro Spielstunde ueber 14 s), gerechnet, nicht gemessen.
  SAVE_DIR="$(cygpath -m "$LOG" 2>/dev/null || echo "$LOG")/save_test"; rm -rf "$SAVE_DIR"
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-gather --hour=15 --fire-at=120,900 \
    --repaired=stair_2 --stock=wood:6,scrap:2 --order=binoculars_8x --delivered=camera_photo --tools=axe --hunger=55 \
    --give=scrap:2 --bot-drop=scrap --bot-drop-keep --save-dir="$SAVE_DIR" --quit-after=14 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/save1.log" 2>&1 || true
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-walk-s=0 --bot-turn=0 --load \
    --save-dir="$SAVE_DIR" --quit-after=4 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/save2.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/save1.log" "$LOG/save2.log"; then echo "Fehler im Log: $LOG/save1.log, save2.log"; exit 1; fi
  grep -q "\[Speichern\] Geladen: Tag 1" "$LOG/save2.log" || { echo "Spielstand nicht geladen, Log: $LOG/save2.log"; exit 1; }
  # Lauf 1 legt 2 Altmetall ab und laesst sie liegen: der Haufen muss nach dem Laden wieder da sein.
  grep -q -E "ground=1/2$" "$LOG/save1.log" && grep -q -E "ground=1/2$" "$LOG/save2.log" \
    || { echo "Abgelegter Haufen nicht gespeichert oder nicht geladen, Logs: $LOG/save1.log, save2.log"; exit 1; }
  "$PYTHON" - "$LOG/save1.log" "$LOG/save2.log" <<'PY' || { echo "Logs: $LOG/save1.log, save2.log"; exit 1; }
import re, sys
def state(path):
    m = re.search(r"NETSTATE .* 1:(-?[\d.]+),(-?[\d.]+),(-?[\d.]+):\S+ .*inv=(\S+) .*nodes=(\S+) .*fires=(\S+) danger=\d+ eco=(\S+) tool=[a-z_]+:(\S+) (?:aim=\S+ )?tower=(\S+) quest=(\S+) store=(\S+) orders=(\S+) duty=(\S+) food=(\d+) time=\w+/(\d+)/",
                  open(path, encoding="utf-8", errors="replace").read())
    if not m: sys.exit(f"FEHLER keine NETSTATE-Zeile in {path}")
    g = m.groups()
    return [float(v) for v in g[:3]], g[3:-2] + g[-1:], int(g[-2])
(p1, s1, f1), (p2, s2, f2) = state(sys.argv[1]), state(sys.argv[2])
if s1 != s2: sys.exit(f"FEHLER Stand nach dem Laden anders: {s1} -> {s2}")
if s1[0] == "-" or s1[1].startswith("0/") or s1[2] == "-" or not s1[5].endswith("1/" + s1[5].split("/")[1]):
    sys.exit(f"FEHLER Lauf 1 hat nichts Pruefbares gespeichert: {s1}")
if "axe" not in s1[4] or s1[7] == "-" or s1[8] != "binoculars_8x/camera_photo":
    sys.exit(f"FEHLER Lauf 1 hat Werkzeug, Lager oder Bestellung nicht gesetzt: {s1}")
if not 40 <= f1 <= 55: sys.exit(f"FEHLER Lauf 1 hat die Saettigung nicht gesetzt (--hunger=55): food={f1}")
if abs(f1 - f2) > 1: sys.exit(f"FEHLER Saettigung nach dem Laden anders: {f1} -> {f2}")
if max(abs(a - b) for a, b in zip(p1, p2)) > 0.6: sys.exit(f"FEHLER Lage nach dem Laden anders: {p1} -> {p2}")
print(f"SPEICHERTEST OK  Rucksack {s1[0]}  Stellen {s1[1]}  Braende {s1[2]}  Turm {s1[5]}  Auftrag {s1[6]}  Lager {s1[7]}  Bestellt {s1[8]}  Saettigung {f1}->{f2}  Lage {p2}")
PY
  # Lauf 3: derselbe Stand mit den frueheren Materialien (Bretter, Blech, Kleinteile) und Feldern: Beim Laden werden sie umgerechnet
  # und je Fundort aufgerundet (materials.legacy: Brett 1 Holz, Blech 2 Altmetall, Kleinteil 0.5 Altmetall).
  "$PYTHON" - "$SAVE_DIR" <<'PY' || { echo "Alter Stand nicht vorbereitet: $SAVE_DIR"; exit 1; }
import json, pathlib, sys
files = [p for p in pathlib.Path(sys.argv[1]).rglob("*.json") if "storage" in json.loads(p.read_text(encoding="utf-8"))]
if not files: sys.exit("FEHLER kein Spielstand gefunden")
for p in files:
    d = json.loads(p.read_text(encoding="utf-8"))
    d["storage"].update(items={"wood": 2, "plank": 4, "small_parts": 3}, sawhorse_built=True, stations=["workbench"])
    for who in d["players"].values(): who["inventory"] = {"plank": 3, "metal_sheet": 1}
    d["ground"][0].update(id="metal_sheet", count=2)
    d["orders"]["pending"] = [{"id": "parts_box", "buyer": ""}]
    p.write_text(json.dumps(d), encoding="utf-8")
PY
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-walk-s=0 --bot-turn=0 --load --no-save \
    --save-dir="$SAVE_DIR" --quit-after=4 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/save3.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/save3.log"; then echo "Fehler im Log: $LOG/save3.log"; exit 1; fi
  grep -F "[Speichern] Alter Stand:" "$LOG/save3.log" && grep -o -E "inv=scrap=2,wood=3 .*store=scrap=2,wood=6 orders=scrap_bundle/camera_photo .*ground=1/4$" "$LOG/save3.log" \
    || { echo "Fruehere Materialien nicht umgerechnet, Log: $LOG/save3.log"; exit 1; }
fi

if step repair "Turm-Reparatur (Solo, headless)"; then
  # Bot steht auf Podest 1 vor dem kaputten Lauf 2 und hat genau das Material fuer beide Laeufe (je 4 Holz).
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-repair --give=wood:8 \
    --tp=2.2,35.2,-0.5,90 --quit-after=14 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/repair.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/repair.log"; then echo "Fehler im Log: $LOG/repair.log"; exit 1; fi
  grep -E "\[Reparatur\] Peer [0-9]+ repariert stair_2, Turmstufe 0" "$LOG/repair.log" \
    || { echo "Bot hat Lauf 2 nicht repariert, Log: $LOG/repair.log"; exit 1; }
  # TODO Erwartung ungemessen: sicher ist nur Lauf 2 (1/N, Rest 4 Holz). Ob der Bot danach ueber den
  # reparierten Lauf bis zu Lauf 3 kommt (2/N, Rucksack leer), ist noch nicht gemessen; beides gilt als bestanden.
  grep -o -E "inv=(-|wood=4) .*tower=0:[12]/[0-9]+ .*time=" "$LOG/repair.log" \
    || { echo "Material nicht verbraucht oder Stand falsch, Log: $LOG/repair.log"; exit 1; }
  # Startzustand --repaired: Der reparierte Lauf 2 traegt (Rampe), Podest 2 liegt auf 38.05.
  # TODO Erwartung ungemessen: Hoehe 37.8..38.3 ist aus den Modellmassen gerechnet (Podest 2 = 32 + 6.045), nicht gemessen.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-turn=0 --bot-walk-s=2.5 --tp=2.2,35.2,-0.5,90 \
    --repaired=stair_2 --quit-after=6 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/repairwalk.log" 2>&1 || true
  "$PYTHON" "$ROOT/tools/test/check_pos.py" "$LOG/repairwalk.log" "Reparierter Lauf traegt" 37.8 38.3 || { echo "Log: $LOG/repairwalk.log"; exit 1; }
  grep -o -E "tower=0:1/[0-9]+ .*time=" "$LOG/repairwalk.log" || { echo "--repaired=stair_2 nicht uebernommen, Log: $LOG/repairwalk.log"; exit 1; }
fi

if step faint "Ohnmacht bei Saettigung 0 (Solo, headless)"; then
  # Ohnmacht ist per Daten aus (survival.faint_enabled false, offener User-Entscheid); --faint-s schaltet sie fuer den Test ein.
  # Gemessen: nach 3 s bei Saettigung 0 genau eine Ohnmacht, 5 Holz -> 3, Saettigung 30, Spieler am Feldbett (6/9).
  run_faint() { # $1 = Logname, Rest = Argumente
    local name="$1"; shift
    "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-walk-s=0 --bot-turn=0 \
      --hunger=0 --give=wood:5,berries:2 --settings=user://nettest_host$SLOT_TAG.cfg "$@" >"$LOG/$name.log" 2>&1 || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/$name.log"; then echo "Fehler im Log: $LOG/$name.log"; exit 1; fi
  }
  run_faint faint_on --faint-s=3 --quit-after=10
  [ "$(grep -c "ohnmaechtig" "$LOG/faint_on.log")" = "1" ] || { echo "Nicht genau eine Ohnmacht, Log: $LOG/faint_on.log"; exit 1; }
  grep -o -E "1:6\.0,[0-9.]+,9\.8:.* inv=berries=2,wood=3 .* food=(29|30) " "$LOG/faint_on.log" >/dev/null || { echo "Zustand nach der Ohnmacht falsch, Log: $LOG/faint_on.log"; exit 1; }
  run_faint faint_off --quit-after=6
  if grep -q "ohnmaechtig" "$LOG/faint_off.log"; then echo "Ohnmacht trotz ausgeschaltetem Schalter, Log: $LOG/faint_off.log"; exit 1; fi
  echo "OHNMACHTTEST OK"
fi

if step tools "Werkzeuge: Baum, Fels und Angelstelle (Solo, headless)"; then
  # Der Bot steht neben dem umgestuerzten Baum (Stelle 80). Wer keine Axt besitzt, bekommt nichts; wer eine besitzt,
  # benutzt sie von selbst. Neben dem Felsbrocken (Stelle 87) mit Spitzhacke Stein. Gemessen: 13 Holz aus zwei Baeumen, 5 Stein.
  run_tool() { # $1 = Logname, Rest = Argumente
    local name="$1"; shift
    "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-gather \
      --bot-hold-scale=0.2 --quit-after=10 --settings=user://nettest_host$SLOT_TAG.cfg "$@" >"$LOG/$name.log" 2>&1 || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/$name.log"; then echo "Fehler im Log: $LOG/$name.log"; exit 1; fi
  }
  run_tool tools_hands --bot-gather-type=fallen_tree --tp=-9.5,32.3,17.9
  grep -q -E "hostinv=- .*tool=[a-z_]+:" "$LOG/tools_hands.log" || { echo "Baum ohne Axt gesammelt, Log: $LOG/tools_hands.log"; exit 1; }
  run_tool tools_axe --bot-gather-type=fallen_tree --tools=axe --tp=-9.5,32.3,17.9
  grep -o -E "hostinv=1:wood=[0-9]+ .*tool=[a-z_]+:[a-z_,]*axe" "$LOG/tools_axe.log" || { echo "Kein Holz mit der Axt, Log: $LOG/tools_axe.log"; exit 1; }
  # Faellen: mit der Axt in der Hand eine stehende Fichte; mit der blossen Hand geht es nicht.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-fell --tools=axe --bot-hold=axe --tp=-10.2,32.3,-11.2,0 \
    --quit-after=11 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/tools_fell.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/tools_fell.log"; then echo "Fehler im Log: $LOG/tools_fell.log"; exit 1; fi
  grep -m1 -E "\[Faellen\] Peer 1 faellt fir -102,-142 \(\+3 wood\)" "$LOG/tools_fell.log" || { echo "Fichte nicht gefaellt, Log: $LOG/tools_fell.log"; exit 1; }
  run_tool tools_pick --bot-gather-type=boulder --tools=pickaxe --tp=-12.1,32.4,-1.5
  grep -o -E "hostinv=1:stone=[0-9]+ .*tool=[a-z_]+:[a-z_,]*pickaxe" "$LOG/tools_pick.log" || { echo "Kein Stein mit der Spitzhacke, Log: $LOG/tools_pick.log"; exit 1; }
  # Angelstelle am Weiher (interact.node_fixed.fishing_spot, Stelle 92 bei -35.5/51.0): ohne Rute nichts, mit Rute 1 Fisch.
  run_tool tools_nofish --bot-gather-type=fishing_spot --tp=-33.7,23.0,52.5,50
  grep -q -E "hostinv=- .*tool=[a-z_]+:" "$LOG/tools_nofish.log" || { echo "Fisch ohne Rute gefangen, Log: $LOG/tools_nofish.log"; exit 1; }
  run_tool tools_rod --bot-gather-type=fishing_spot --tools=rod --tp=-33.7,23.0,52.5,50
  grep -o -E "hostinv=1:fish_raw=[0-9]+ .*tool=[a-z_]+:[a-z_,]*rod" "$LOG/tools_rod.log" || { echo "Kein Fisch mit der Rute, Log: $LOG/tools_rod.log"; exit 1; }
  echo "WERKZEUGTEST OK"
fi

if step binoculars "Fernglas: Durchschauen und Markieren (Solo, headless)"; then
  # NETSTATE-Feld aim=<0|1>:<Sichtfeld in Grad, gerundet>, direkt nach tool=. Abes altes Fernglas (zoom 4):
  # player.fov_deg 75 / 4 = 18.75, gerundet 19. Ohne Fernglas bleibt das Sichtfeld der Einstellungen (60..100, Standard 75).
  # Markieren (FireRules.CanMark): Glimmen (Stufe 0) ist im Fern-Ring mit blossem Auge unsichtbar (fires.json vis.far = 0).
  # Das alte Fernglas (optic_mult 1.5) holt 2000 m auf 1333 m heran (Mittel-Ring, vis 0.2): markierbar.
  # Kein Zeitraffer und kurze Laeufe, damit der Brand Stufe 0 bleibt (90 Spielminuten = 90 s).
  # 14:30: keine Patrouille mehr (patrol.fade_to_hour 14) und noch kein Tutorial-Brand (15:00), der zufaellig im Blick laege.
  # TODO Erwartung ungemessen: aim=1:19, aim=0:<60..100>, fires=1:s0 ohne und fires=1:s0m mit Fernglas sind gerechnet, nicht gemessen.
  run_bino() { # $1 = Logname, Rest = Argumente
    local name="$1"; shift
    "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-walk-s=0 --bot-turn=0 \
      --tp=3,32.3,6,0 --quit-after=8 --settings=user://nettest_host$SLOT_TAG.cfg "$@" >"$LOG/$name.log" 2>&1 || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/$name.log"; then echo "Fehler im Log: $LOG/$name.log"; exit 1; fi
  }
  # Lauf 1: Der Bot waehlt das Fernglas und haelt es ans Auge.
  run_bino bino1 --tools=binoculars_old --bot-aim
  grep -o -E "tool=binoculars_old:\S*binoculars_old\S* aim=1:19 " "$LOG/bino1.log" \
    || { echo "Bot schaut nicht durchs Fernglas (erwartet aim=1:19), Log: $LOG/bino1.log"; exit 1; }
  # Lauf 2: Ohne Fernglas bleibt --bot-aim ohne Wirkung.
  run_bino bino2 --bot-aim
  grep -o -E "tool=[a-z_]+:\S+ aim=0:(6[0-9]|[7-9][0-9]|100) " "$LOG/bino2.log" \
    || { echo "Ohne Fernglas gezoomt oder Feld aim fehlt, Log: $LOG/bino2.log"; exit 1; }
  # Lauf 3: Glimmen auf 2000 m. Ohne Fernglas keine Markierung, mit Fernglas am Auge schon.
  run_bino bino3 --bot-report --hour=14.5 --fire-at=45,2000
  grep -q -F "1 entsteht: Peilung 45, 2000 m" "$LOG/bino3.log" || { echo "Brand nicht gesetzt, Log: $LOG/bino3.log"; exit 1; }
  if grep -q -F "markiert von Peer" "$LOG/bino3.log"; then echo "Glimmen auf 2000 m ohne Fernglas markiert, Log: $LOG/bino3.log"; exit 1; fi
  grep -o -E "fires=1:s0 danger=" "$LOG/bino3.log" || { echo "Brand fehlt oder ist nicht mehr Stufe 0, Log: $LOG/bino3.log"; exit 1; }
  run_bino bino4 --bot-report --hour=14.5 --fire-at=45,2000 --tools=binoculars_old --bot-aim
  grep -F "[Brand] 1 markiert von Peer 1 (durch binoculars_old)" "$LOG/bino4.log" \
    || { echo "Glimmen auf 2000 m durchs Fernglas nicht markiert, Log: $LOG/bino4.log"; exit 1; }
  grep -o -E "fires=1:s0m\S* danger=.* aim=1:19 " "$LOG/bino4.log" || { echo "Markierung fehlt im Endstand, Log: $LOG/bino4.log"; exit 1; }
  echo "FERNGLASTEST OK"
fi

if step store "Lager und Bezahlen auf dem Stationsgelaende (Solo, headless)"; then
  # TODO Erwartungen ungemessen (alle drei Laeufe): Startpunkte und Laufzeiten sind aus den Lagen in tuning.json gerechnet
  # (Lager -5/3), nicht in der Engine gemessen.
  # Lauf 1: Bot steht neben dem Lager und lagert ein. Nahrung (berries) bleibt im Rucksack.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-store --give=wood:10,scrap:3,berries:2 \
    --tp=-5,32.6,5.5,180 --quit-after=10 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/store.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/store.log"; then echo "Fehler im Log: $LOG/store.log"; exit 1; fi
  grep -E "\[Lager\] Peer [0-9]+ lagert ein: scrap=3,wood=10" "$LOG/store.log" \
    || { echo "Bot hat nichts eingelagert, Log: $LOG/store.log"; exit 1; }
  grep -o -E "inv=berries=2 .*store=scrap=3,wood=10 " "$LOG/store.log" \
    || { echo "Rucksack oder Lagerbestand nach dem Einlagern falsch, Log: $LOG/store.log"; exit 1; }
  # Lauf 2: Bauen mit leerem Rucksack am anderen Ende des Stationsgelaendes (17 m von der Kiste, 11 m vom Turm): Das Lager zahlt.
  # Ausserhalb (26 m vom Turm) zahlt es nicht.
  run_pay() { # $1 = Logname, $2 = Startpunkt
    "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-walk-s=0 --bot-turn=0 --bot-build=chair_wood \
      --stock=wood:6 --tp="$2" --quit-after=8 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/$1.log" 2>&1 || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/$1.log"; then echo "Fehler im Log: $LOG/$1.log"; exit 1; fi
  }
  run_pay pay_near 9,33,-4,0
  grep -E "\[Bau\] Peer [0-9]+ setzt chair_wood" "$LOG/pay_near.log" && grep -o -E "inv=- .*store=wood=3 " "$LOG/pay_near.log" \
    || { echo "Auf dem Stationsgelaende zahlt das Lager nicht, Log: $LOG/pay_near.log"; exit 1; }
  run_pay pay_far 26,33,0,0
  if grep -q -F "setzt chair_wood" "$LOG/pay_far.log"; then echo "Ausserhalb des Stationsgelaendes aus dem Lager bezahlt, Log: $LOG/pay_far.log"; exit 1; fi
  grep -o -E "inv=- .*store=wood=6 " "$LOG/pay_far.log" || { echo "Lager ausserhalb des Gelaendes veraendert, Log: $LOG/pay_far.log"; exit 1; }
  # Lauf 3: leerer Rucksack, die Stuetzstrebe (brace_1, am Turmbein neben dem Lager) wird ganz aus dem Lager bezahlt.
  # TODO Erwartung ungemessen: ob der Bot die Strebe von Westen frei erreicht und der Blickstrahl ihren Quader trifft.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-repair --stock=wood:40,scrap:20 \
    --tp=-5.5,32.6,0.5,-90 --quit-after=14 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/storerepair.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/storerepair.log"; then echo "Fehler im Log: $LOG/storerepair.log"; exit 1; fi
  grep -E "\[Lager\] Peer [0-9]+ nimmt aus dem Lager: scrap=[0-9]+,wood=[0-9]+" "$LOG/storerepair.log" \
    && grep -E "\[Reparatur\] Peer [0-9]+ repariert brace_1" "$LOG/storerepair.log" \
    || { echo "Reparatur hat nicht aus dem Lager gezogen, Log: $LOG/storerepair.log"; exit 1; }
  grep -o -E "inv=- .*tower=0:1/[0-9]+ .*store=scrap=[0-9]+,wood=[0-9]+ " "$LOG/storerepair.log" \
    || { echo "Stand nach der Reparatur aus dem Lager falsch, Log: $LOG/storerepair.log"; exit 1; }
fi

if step duty "Tagesdienst und Morgenmeldung (Solo, headless)"; then
  # Lauf 1 wie der Schlaf-Test: Start 05:36 im Feldbett, um 06:00 beginnt Tag 2. Tag 1 hatte keinen Waldbrand: +2 V, +10 CR.
  # TODO Erwartung ungemessen: eco=2/70 ist aus tuning.json gerechnet (Start 0/60 + economy.daily_duty_*), nicht gemessen.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-sleep --hour=5.6 --tp=6,32.3,5,0 --quit-after=14 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/duty1.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/duty1.log"; then echo "Fehler im Log: $LOG/duty1.log"; exit 1; fi
  grep -F "[Dienst] Tag 1 ohne Waldbrand: +2 V, +10 CR" "$LOG/duty1.log" \
    || { echo "Tagesdienst nicht gutgeschrieben, Log: $LOG/duty1.log"; exit 1; }
  grep -o -E "eco=2/70/candidate .*duty=0/0/0 .*time=running/2/" "$LOG/duty1.log" \
    || { echo "Stand nach dem Tagesdienst falsch, Log: $LOG/duty1.log"; exit 1; }
  # Lauf 2: 08:06 neben dem Feldfunkgeraet, kein Rauch markiert: Der Bot haelt die Morgenmeldung (3 s), einmal, +1 V.
  # TODO Erwartung ungemessen: Der Weg zum Funkgeraet ist derselbe wie im Schritt "report", die Haltezeit hier ungekuerzt.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-checkin --hour=8.1 --tp=3,32.3,6,0 --quit-after=12 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/duty2.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/duty2.log"; then echo "Fehler im Log: $LOG/duty2.log"; exit 1; fi
  grep -E "\[Dienst\] Morgenmeldung von Peer [0-9]+: \+1 V" "$LOG/duty2.log" \
    || { echo "Keine Morgenmeldung, Log: $LOG/duty2.log"; exit 1; }
  grep -o -E "eco=1/60/candidate .*duty=1/0/0 .*time=" "$LOG/duty2.log" \
    || { echo "Stand nach der Morgenmeldung falsch, Log: $LOG/duty2.log"; exit 1; }
fi

if step food "Hunger und Essen aus der Hand (Solo, headless)"; then
  # Lauf 1: Start mit Saettigung 40 und 3 Beeren (je +6, materials.json). Der Bot waehlt die Beeren in der Hotbar und isst
  # alle 2 s eine: Rucksack leer, Saettigung ueber 40 (3 x 6 = 58, minus 4 pro Spielstunde = rund 1 Punkt in 10 s).
  # TODO Erwartung ungemessen: food 50..58 ist aus tuning.json und materials.json gerechnet, nicht in der Engine gemessen;
  # ebenso, dass der Bot in 10 s alle drei Beeren schafft (erste sofort, dann nach 2 s und 4 s).
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-walk-s=0 --bot-turn=0 --hunger=40 --give=berries:3 \
    --bot-eat=berries --quit-after=10 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/food1.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/food1.log"; then echo "Fehler im Log: $LOG/food1.log"; exit 1; fi
  grep -E "\[Essen\] Peer [0-9]+ isst berries: \+6, Saettigung [0-9.]+" "$LOG/food1.log" \
    || { echo "Bot hat nicht gegessen, Log: $LOG/food1.log"; exit 1; }
  grep -o -E "inv=- .*food=5[0-8] time=" "$LOG/food1.log" \
    || { echo "Beeren nicht verbraucht oder Saettigung nicht gestiegen, Log: $LOG/food1.log"; exit 1; }
  # Lauf 2 wie der Schritt duty: Start 05:36 im Feldbett mit Saettigung 50, um 06:00 beginnt Tag 2. Ueber die Nacht sinkt
  # die Saettigung weiter (im Schlaf 1.5 pro Spielstunde, wach 4), bleibt aber ueber 0.
  # TODO Erwartung ungemessen: food 45..49 gerechnet (14 s Lauf: mindestens rund 1 Punkt, hoechstens rund 2), nicht gemessen.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-sleep --hunger=50 --hour=5.6 --tp=6,32.3,5,0 --quit-after=14 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/food2.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/food2.log"; then echo "Fehler im Log: $LOG/food2.log"; exit 1; fi
  grep -q "\[Schlaf\] Alle wach, Tag 2" "$LOG/food2.log" || { echo "Nacht nicht durchgeschlafen, Log: $LOG/food2.log"; exit 1; }
  grep -o -E "food=4[5-9] time=running/2/" "$LOG/food2.log" \
    || { echo "Saettigung ueber die Nacht nicht gesunken oder zu tief, Log: $LOG/food2.log"; exit 1; }
  # Lauf 3: Wer unter dem Schlafdeckel (survival.sleep_satiety_floor = 10) einschlaeft, wacht nicht bei 0 auf.
  # TODO Erwartung ungemessen: food 1..3 gerechnet (Start 3, wach hoechstens rund 1 Punkt, im Schlaf kein Verbrauch unter dem Deckel).
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-sleep --hunger=3 --hour=5.6 --tp=6,32.3,5,0 --quit-after=14 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/food3.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/food3.log"; then echo "Fehler im Log: $LOG/food3.log"; exit 1; fi
  grep -o -E "food=[1-3] time=running/2/" "$LOG/food3.log" \
    || { echo "Mit leerem Magen eingeschlafen und bei 0 aufgewacht (oder Tag 2 nicht erreicht), Log: $LOG/food3.log"; exit 1; }
  echo "HUNGERTEST OK"
fi

if step quests "Auftraege (Solo, headless)"; then
  # Reihe aus data/quests.json: reach_tower (0/0) -> gather_wood (8 Holz, +0 V/+1 CR) -> repair_stair (+1 V/+2 CR, Axt) -> build_floor (3 Dielenboeden) -> build_wall -> build_crate ...
  # Lauf 1: wie im Schritt "tools" neben dem umgestuerzten Baum, Axt in der Hand (dort gemessen: 13 Holz). Der erste Auftrag
  # wird erledigt, der Reparatur-Auftrag ist aktiv und steht bei 0.
  # TODO Erwartung ungemessen: eco=0/61 ist aus den Daten gerechnet (Start 0/60 + Belohnung gather_wood); die 13 Holz stammen aus dem Schritt "tools".
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-gather --tools=axe --quest=gather_wood \
    --bot-gather-type=fallen_tree --tp=-9.5,32.3,17.9 --bot-hold-scale=0.2 --quit-after=10 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/quest1.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/quest1.log"; then echo "Fehler im Log: $LOG/quest1.log"; exit 1; fi
  grep -F "[Auftrag] gather_wood erledigt: +0 V, +1 CR" "$LOG/quest1.log" \
    || { echo "Erster Auftrag nicht erledigt, Log: $LOG/quest1.log"; exit 1; }
  grep -o -E "eco=0/61/candidate .*quest=repair_stair:0/1 " "$LOG/quest1.log" \
    || { echo "Stand nach dem ersten Auftrag falsch, Log: $LOG/quest1.log"; exit 1; }
  # Lauf 2: Sprung zum Reparatur-Auftrag, Bot und Material wie im Schritt "repair": Lauf 2 repariert -> Auftrag erledigt, die Axt
  # gehoert dem Spieler (reward.tool).
  # TODO Erwartung ungemessen: eco=1/62 gerechnet (0/60 + repair_stair); tower 1/N oder 2/N wie im Schritt "repair".
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-repair --quest=repair_stair --give=wood:8 \
    --tp=2.2,35.2,-0.5,90 --quit-after=14 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/quest2.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/quest2.log"; then echo "Fehler im Log: $LOG/quest2.log"; exit 1; fi
  grep -F "[Auftrag] Sprung zu repair_stair" "$LOG/quest2.log" && grep -F "[Auftrag] repair_stair erledigt: +1 V, +2 CR, axe" "$LOG/quest2.log" \
    || { echo "Reparatur-Auftrag nicht erledigt, Log: $LOG/quest2.log"; exit 1; }
  grep -o -E "eco=1/62/candidate tool=[a-z_]+:[a-z_,]*axe\S* .*tower=0:[12]/[0-9]+ quest=build_floor:0/3 " "$LOG/quest2.log" \
    || { echo "Stand nach dem Reparatur-Auftrag falsch, Log: $LOG/quest2.log"; exit 1; }
  # Lauf 3: Was beim Aktivieren schon erfuellt ist, zaehlt sofort (Lauf 2 steht per --repaired schon), ohne dass der Bot etwas tut.
  # TODO Erwartung ungemessen (gerechnet wie Lauf 2).
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-turn=0 --bot-walk-s=0 --quest=repair_stair --repaired=stair_2 \
    --quit-after=4 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/quest3.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/quest3.log"; then echo "Fehler im Log: $LOG/quest3.log"; exit 1; fi
  grep -o -E "eco=1/62/candidate tool=[a-z_]+:[a-z_,]*axe\S* .*tower=0:1/[0-9]+ quest=build_floor:0/3 " "$LOG/quest3.log" \
    || { echo "Schon reparierter Lauf zaehlt nicht sofort, Log: $LOG/quest3.log"; exit 1; }
  # Lauf 4: Bau-Auftrag. Eine gesetzte Diele zaehlt (1/3); die Axt gibt es schon beim Sprung (der Auftrag davor gilt als erledigt).
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-turn=0 --bot-walk-s=0 --quest=build_floor --bot-build=floor_planks \
    --give=wood:3 --quit-after=8 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/quest4.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/quest4.log"; then echo "Fehler im Log: $LOG/quest4.log"; exit 1; fi
  grep -o -E "inv=- .*tool=[a-z_]+:[a-z_,]*axe\S* .*quest=build_floor:1/3 " "$LOG/quest4.log" \
    || { echo "Gesetzte Diele zaehlt nicht oder Axt fehlt nach dem Sprung, Log: $LOG/quest4.log"; exit 1; }
  # Eigenes Haus, Farbe, Gemuetlichkeit an der Beispiel-Station: Zustand zaehlt sofort, Material der Zentrale liegt im Lager.
  qrun() { local name="$1"; shift
    "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-turn=0 --bot-walk-s=0 --base-demo "$@" --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/$name.log" 2>&1 || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/$name.log"; then echo "Fehler im Log: $LOG/$name.log"; exit 1; fi; }
  qrun quest5 --quest=house_room --quit-after=7
  grep -F "[Auftrag] house_room erledigt: +0 V, +0 CR, glass=2" "$LOG/quest5.log" && grep -o -E "quest=house_window:0/1 store=glass=2 " "$LOG/quest5.log" \
    || { echo "Geschlossenes Haus zaehlt nicht oder Glas fehlt im Lager, Log: $LOG/quest5.log"; exit 1; }
  qrun quest6 --quest=paint_house --tp=8.5,33,-9.7,0 --give=paint:3 --tools=paint_roller --bot-paint=wall_planks:PAINT_TEAL:Face:all --quit-after=9
  grep -E "\[Bau\] Peer 1 streicht [2-9]x wall_planks" "$LOG/quest6.log" && grep -o -E "quest=(paint_house:[2-3]/4|radio_station:0/1) " "$LOG/quest6.log" \
    || { echo "Gestrichene Waende zaehlen nicht, Log: $LOG/quest6.log"; exit 1; }
  qrun quest7 --quest=cozy_2 --quit-after=7
  grep -F "[Auftrag] cozy_2 erledigt: +0 V, +0 CR, cloth=3" "$LOG/quest7.log" && grep -o -E "quest=tower_stage_2:0/2 store=cloth=3 " "$LOG/quest7.log" \
    || { echo "Gemuetlichkeit zaehlt nicht, Log: $LOG/quest7.log"; exit 1; }
fi

if step orders "Bestellen und Lieferung (Solo, headless)"; then
  # TODO Erwartungen ungemessen (alle drei Laeufe): Startpunkte sind aus den Lagen in tuning.json gerechnet
  # (Anschlagbrett 4.5/4.0, Abwurfstelle 9.0/2.0), Betraege aus equipment.json (Fotokamera 30 CR) und economy.credits_start (60).
  # Bestellt wird die Fotokamera: Axt und Spitzhacke kommen aus Auftraegen und stehen nicht im Katalog.
  # TODO Erwartungen mit camera_photo ungemessen (vorher axe, 50 CR, eco=0/10).
  # Lauf 1: Bot steht 2.8 m vor dem Brett, oeffnet die Liste und bestellt die Kamera: 60 - 30 = 30 CR, Bestellung wartet.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-order=camera_photo --tp=6.5,32.3,6,0 --quit-after=8 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/orders1.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/orders1.log"; then echo "Fehler im Log: $LOG/orders1.log"; exit 1; fi
  grep -E "\[Bestellung\] Peer [0-9]+ bestellt camera_photo fuer 30 CR" "$LOG/orders1.log" \
    || { echo "Bot hat nicht bestellt, Log: $LOG/orders1.log"; exit 1; }
  grep -o -E "eco=0/30/candidate .*orders=camera_photo/- duty=" "$LOG/orders1.log" \
    || { echo "Gutschriften oder Warteliste nach dem Bestellen falsch, Log: $LOG/orders1.log"; exit 1; }
  # Lauf 2 wie der Schritt duty: Start 05:36 im Feldbett mit einer wartenden Bestellung, um 06:00 beginnt Tag 2 und die Kiste liegt da.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-sleep --order=camera_photo --hour=5.6 --tp=6,32.3,5,0 --quit-after=14 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/orders2.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/orders2.log"; then echo "Fehler im Log: $LOG/orders2.log"; exit 1; fi
  grep -F "[Lieferung] Tag 2: camera_photo" "$LOG/orders2.log" || { echo "Keine Lieferung beim Tageswechsel, Log: $LOG/orders2.log"; exit 1; }
  grep -o -E "orders=-/camera_photo duty=\S+ .*time=running/2/" "$LOG/orders2.log" \
    || { echo "Stand nach der Lieferung falsch, Log: $LOG/orders2.log"; exit 1; }
  # Lauf 3: Die Kiste liegt schon da, der Bot geht hin und haelt sie auf (2 s): Kamera im Besitz, Kiste weg.
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-open-drop --delivered=camera_photo --tp=7,32.3,3.5,0 --quit-after=10 \
    --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/orders3.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/orders3.log"; then echo "Fehler im Log: $LOG/orders3.log"; exit 1; fi
  grep -E "\[Lieferung\] Peer [0-9]+ oeffnet: camera_photo" "$LOG/orders3.log" || { echo "Bot hat die Kiste nicht geoeffnet, Log: $LOG/orders3.log"; exit 1; }
  grep -o -E "tool=[a-z_]+:[a-z_,]*camera_photo\S* .*orders=-/- duty=" "$LOG/orders3.log" \
    || { echo "Kamera nicht erhalten oder Kiste nicht leer, Log: $LOG/orders3.log"; exit 1; }
  echo "BESTELLTEST OK"
fi

if step cook "Kochen am Lagerfeuer (Solo, headless)"; then
  # Die Kochstelle steht immer (tuning.cook, Lage camp.fire_position_xz -1.2/9.0).
  # Rezepte folgen aus materials.food: cook_mushroom_pan (3 Pilze -> 1 Pilzpfanne), cook_fish_raw (1 roher Fisch -> 1 gebratener).
  # TODO Erwartungen ungemessen (beide Laeufe): Startpunkt 2 m noerdlich des Feuers und die Hoehe 32.6 sind geschaetzt
  # (das Gelaende am Feuer ist nicht gemessen); ob der Blickstrahl den 0.5 m hohen Quader ueber dem
  # Feuer trifft und die Laufzeiten sind nicht in der Engine gemessen.
  # Kochzeit: Die Zutaten gehen beim Start weg ([Kochen] ... kocht), das Ergebnis kommt nach cook.time_s (3 s) in den Rucksack
  # ([Kochen] ... fertig: <rezept>). Darum --quit-after=12 statt 8.
  # TODO Erwartung ungemessen: dass 12 s fuer Hinlaufen, Liste, 3 s Kochzeit und (Lauf 2) Essen reichen, ist gerechnet.
  run_cook() { # $1 = Logname, Rest = Argumente
    local name="$1"; shift
    "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot \
      --tp=-1.2,32.6,7.0,180 --quit-after=12 --settings=user://nettest_host$SLOT_TAG.cfg "$@" >"$LOG/$name.log" 2>&1 || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/$name.log"; then echo "Fehler im Log: $LOG/$name.log"; exit 1; fi
  }
  # Lauf 1: Bot hat genau 3 Pilze, oeffnet die Liste am Feuer und kocht die Pilzpfanne: Pilze weg, eine Pfanne im Rucksack.
  run_cook cook1 --bot-campfire=cook_mushroom_pan --give=mushrooms:3
  grep -E "\[Kochen\] Peer [0-9]+ kocht cook_mushroom_pan: mushrooms=3 -> mushroom_pan=1" "$LOG/cook1.log" \
    || { echo "Bot hat nicht gekocht, Log: $LOG/cook1.log"; exit 1; }
  grep -E "\[Kochen\] Peer [0-9]+ fertig: cook_mushroom_pan" "$LOG/cook1.log" \
    || { echo "Kochzeit nicht abgelaufen, Log: $LOG/cook1.log"; exit 1; }
  grep -o -E "inv=mushroom_pan=1 " "$LOG/cook1.log" \
    || { echo "Pilzpfanne nicht im Rucksack oder Pilze nicht verbraucht, Log: $LOG/cook1.log"; exit 1; }
  # Lauf 2: Start mit Saettigung 40 und einem rohen Fisch. Der Bot braet ihn und isst den gebratenen (+28, materials.json):
  # Rucksack leer, Saettigung rund 68.
  # TODO Erwartung ungemessen: food 66..68 gerechnet (40 + 28, minus 4 pro Spielstunde ueber 12 s = rund 1 Punkt).
  run_cook cook2 --bot-campfire=cook_fish_raw --give=fish_raw:1 --hunger=40 --bot-eat=fish_cooked
  grep -E "\[Kochen\] Peer [0-9]+ kocht cook_fish_raw" "$LOG/cook2.log" \
    || { echo "Bot hat den Fisch nicht gebraten, Log: $LOG/cook2.log"; exit 1; }
  grep -E "\[Essen\] Peer [0-9]+ isst fish_cooked: \+28, Saettigung [0-9.]+" "$LOG/cook2.log" \
    || { echo "Bot hat den gebratenen Fisch nicht gegessen, Log: $LOG/cook2.log"; exit 1; }
  grep -o -E "inv=- .*food=6[6-8] time=" "$LOG/cook2.log" \
    || { echo "Fisch nicht verbraucht oder Saettigung nicht gestiegen, Log: $LOG/cook2.log"; exit 1; }
  # Lauf 3: Ohne Zutaten kocht niemand, und Rohes laesst sich nicht essen (der Fisch bleibt im Rucksack, wenn nicht gekocht wird).
  run_cook cook3 --bot-walk-s=0 --bot-turn=0 --give=fish_raw:1 --hunger=40 --bot-eat=fish_raw
  if grep -q -F "[Kochen]" "$LOG/cook3.log" || grep -q -F "[Essen]" "$LOG/cook3.log"; then
    echo "Ohne Auftrag gekocht oder Rohes gegessen, Log: $LOG/cook3.log"; exit 1
  fi
  grep -o -E "inv=fish_raw=1 .*food=(39|40) time=" "$LOG/cook3.log" \
    || { echo "Roher Fisch fehlt oder Saettigung veraendert, Log: $LOG/cook3.log"; exit 1; }
  # Kochstelle im Spielstand: kochend speichern (--cook-busy), beim Laden wartet das Gericht und der Bot nimmt es. Gemessen 21.12.2026.
  COOKSAVE="$LOG/cooksave"; rm -rf "$COOKSAVE"; mkdir -p "$COOKSAVE"
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-walk-s=0 --bot-turn=0 --cook-busy=mushroom_pan:600 \
    --tp=-1.2,32.6,7.0,180 --save-dir="$COOKSAVE" --quit-after=4 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/cooksave1.log" 2>&1 || true
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-campfire=cook_mushroom_pan --load \
    --save-dir="$COOKSAVE" --quit-after=12 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/cooksave2.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/cooksave1.log" "$LOG/cooksave2.log"; then echo "Fehler im Log: $LOG/cooksave2.log"; exit 1; fi
  grep -F "kochte beim Speichern noch" "$LOG/cooksave2.log" >/dev/null || { echo "Kochstelle nicht aus dem Spielstand geladen, Log: $LOG/cooksave2.log"; exit 1; }
  grep -E "\[Kochen\] Peer 1 nimmt mushroom_pan=1 von der Kochstelle" "$LOG/cooksave2.log" || { echo "Geladenes Gericht nicht genommen, Log: $LOG/cooksave2.log"; exit 1; }
  echo "KOCHTEST OK"
fi

if [[ $SKIP_NET -eq 0 ]]; then
  # Steam bleibt in den Tests aus (--no-steam), sonst erscheint der Benutzer als "spielt Spacewar".
  COMMON=(--headless --path "$ROOT/godot" -- --no-steam --bot)
  if [[ -n "$SLOT" ]]; then COMMON+=(--port=$((24600 + 10 * SLOT))); fi   # eigener Port je Platz

  if step furniture "Moebel mit Funktion, Sperren und Turmstufen (Solo, headless)"; then
  # Gemessen am 22.12.2026: Kiste gibt 4 Plaetze (8 -> 12) und nimmt Holz; Bett laesst schlafen; der Holzofen ist bis Rang 1
  # gesperrt (ohne --unlock-all nicht setzbar) und kocht mit --unlock-all einen Fisch.
  frun() { # $1 = Logname, Rest = Argumente
    local name="$1"; shift
    "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-walk-s=0 --bot-turn=0 "$@" \
      --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/furn_$name.log" 2>&1 || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/furn_$name.log"; then echo "Fehler im Log: $LOG/furn_$name.log"; exit 1; fi
  }
  frun crate --bot-build=crate_storage --bot-use=crate_storage --give=wood:14 --quit-after=14
  grep -F "[Lager] Plaetze 8 -> 12 (1 gesetzte Lagermoebel)" "$LOG/furn_crate.log" && grep -F "[Lager] Peer 1 lagert ein: wood=10" "$LOG/furn_crate.log" \
    && grep -o -E "store=wood=10 .*built=92" "$LOG/furn_crate.log" | tail -1 \
    || { echo "Gesetzte Lagerkiste nimmt nichts auf, Log: $LOG/furn_crate.log"; exit 1; }
  frun bed --bot-build=bed_cot --bot-use=bed_cot --give=wood:6,cloth:2 --hour=22 --quit-after=14
  grep -F "[Schlaf] Peer 1 liegt im gesetzten Bett bed_cot" "$LOG/furn_bed.log" && grep -F "[Schlaf] Peer 1 schlaeft, 1/1" "$LOG/furn_bed.log" \
    || { echo "Im gesetzten Bett schlaeft niemand, Log: $LOG/furn_bed.log"; exit 1; }
  frun locked --bot-build=stove_wood --give=scrap:8,stone:4 --quit-after=10
  if grep -q -F "setzt stove_wood" "$LOG/furn_locked.log"; then echo "Gesperrter Holzofen liess sich setzen, Log: $LOG/furn_locked.log"; exit 1; fi
  grep -o -E "inv=scrap=8,stone=4 .*built=91" "$LOG/furn_locked.log" | tail -1 | cut -c1-60 \
    || { echo "Gesperrter Holzofen hat Material gekostet, Log: $LOG/furn_locked.log"; exit 1; }
  frun stove --unlock-all --bot-build=stove_wood --bot-cook=cook_fish_raw --give=scrap:8,stone:4,fish_raw:1 --bot-hold-scale=0.2 --quit-after=30
  grep -F "[Kochen] Peer 1 steht am Ofen stove_wood" "$LOG/furn_stove.log" && grep -F "[Kochen] Peer 1 fertig: cook_fish_raw" "$LOG/furn_stove.log" \
    && grep -o -E "inv=fish_cooked=1 " "$LOG/furn_stove.log" | tail -1 \
    || { echo "Am gesetzten Ofen wurde nicht gekocht, Log: $LOG/furn_stove.log"; exit 1; }
  # Turmstufen: Bett in den Stufe-2-Turm ohne Bett setzen hebt auf Stufe 2 und schaltet frei; ein Fenster ausbauen senkt sie wieder.
  frun stage_up --stage-demo=2 --stage-demo-without=bed_cot --tp=0.5,41.2,-1.5,90 --bot-build=bed_cot --give=wood:6,cloth:2 --quit-after=12
  grep -F "[Turm] Stufe 2 erreicht (shelter)" "$LOG/furn_stage_up.log" && grep -F "[Freischalten] wall_metal (turmstufe 2)" "$LOG/furn_stage_up.log" \
    && grep -o -E "tower=2:11/11" "$LOG/furn_stage_up.log" | tail -1 \
    || { echo "Bett im Turm hebt die Stufe nicht, Log: $LOG/furn_stage_up.log"; exit 1; }
  frun stage_down --stage-demo=2 --tp=-1.0,41.2,1.5,180 --bot-dismantle-node=Win3 --quit-after=12
  grep -F "[Turm] Stufe sinkt auf 1 (fehlt: weather_tight_openings 19/20)" "$LOG/furn_stage_down.log" \
    && grep -o -E "tower=1:11/11" "$LOG/furn_stage_down.log" | tail -1 \
    || { echo "Ausgebautes Fenster senkt die Stufe nicht, Log: $LOG/furn_stage_down.log"; exit 1; }
  frun stage_top --stage-demo=5 --quit-after=8
  grep -F "[Turm] Demo Stufe 5 gesetzt: Turmstufe 5" "$LOG/furn_stage_top.log" || { echo "Stufe 5 nicht erreichbar, Log: $LOG/furn_stage_top.log"; exit 1; }
  # Sitzen: E auf dem Stuhl setzt sich hin (rein lokal, Log-Zeile vom Spieler)
  frun chair --bot-build=chair_wood --bot-use=chair_wood --give=wood:3 --quit-after=12
  grep -F "[Sitzen] Peer 1 sitzt auf chair_wood" "$LOG/furn_chair.log" || { echo "Auf dem Stuhl sitzt niemand, Log: $LOG/furn_chair.log"; exit 1; }
  # Moebel stehen ganz auf: ein Bett ueber dem Treppenloch haengt ueber die Kante
  frun overhang --stage-demo=2 --stage-demo-without=bed_cot --tp=-1.0,41.2,-1.0,180 --bot-build=bed_cot --give=wood:6,cloth:2 --quit-after=10
  grep -F "nicht setzen" "$LOG/furn_overhang.log" | grep -F "BUILD_OVERHANG" | head -1 || { echo "Bett ueber dem Treppenloch wurde nicht abgelehnt, Log: $LOG/furn_overhang.log"; exit 1; }
  if grep -q -F "setzt bed_cot" "$LOG/furn_overhang.log"; then echo "Bett ueber dem Treppenloch gesetzt, Log: $LOG/furn_overhang.log"; exit 1; fi
  echo "MOEBELTEST OK"
fi

if step basebuild "Basebuilding (Solo, headless): setzen, aufwerten, abbauen, benutzen, speichern, laden"; then
  brun() { # $1 = Logname, Rest = Argumente
    local name="$1"; shift
    "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-walk-s=0 --bot-turn=0 "$@" \
      --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/base_$name.log" 2>&1 || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/base_$name.log"; then echo "Fehler im Log: $LOG/base_$name.log"; exit 1; fi
  }
  # Dielen (3 Holz) zu Bohlen (4): nur der Unterschied; danach das letzte Teil abbauen: am Ende ist alles Holz wieder da.
  brun swap --no-save --tp=-12,32.6,-8,90 --give=wood:4 --bot-build=floor_planks --bot-replace=floor_planks:floor_logs --bot-dismantle --quit-after=16
  grep -F "setzt floor_planks" "$LOG/base_swap.log" && grep -E "\[Bau\] Peer 1 .*floor_planks.*floor_logs" "$LOG/base_swap.log" \
    && grep -o -E "inv=wood=4 .*built=91" "$LOG/base_swap.log" | tail -1 | cut -c1-40 \
    || { echo "Setzen, Aufwerten, Abbauen: Material oder Teile falsch, Log: $LOG/base_swap.log"; exit 1; }
  brun gate --no-save --tp=-12,32.6,-8,90 --give=wood:3,scrap:1 --bot-build=fence_gate --bot-use=fence_gate --quit-after=10
  grep -E "\[Bau\] Peer 1 oeffnet fence_gate" "$LOG/base_gate.log" || { echo "Gartentor geht nicht auf, Log: $LOG/base_gate.log"; exit 1; }
  # Streichen: Der Strich kostet eine Einheit Farbe, in der offenen Dose bleiben drei Flaechen, der zweite Versuch aendert nichts mehr.
  brun paint --no-save --tp=-12,32.6,-8,90 --give=wood:2,paint:1 --bot-build=fence_wood --bot-paint=fence_wood:PAINT_BARN_RED --quit-after=12
  [[ "$(grep -c -E "\[Bau\] Peer 1 streicht 1x fence_wood \(Face\) PAINT_BARN_RED \(Farbe 1, offen 3\)" "$LOG/base_paint.log")" == 1 ]] && grep -o -E "inv=- .*painted=1/\S+" "$LOG/base_paint.log" | tail -1 | grep -o -E "painted=\S+" \
    || { echo "Streichen: Farbe oder Anstrich falsch, Log: $LOG/base_paint.log"; exit 1; }
  # Gleich gestrichen setzen (Teil uebernehmen), dann zuruecknehmen: Holz wieder da, Farbe verbraucht, ein zweites Mal ist nichts mehr da.
  brun again --no-save --tp=-12,32.6,-8,90 --give=wood:2,paint:1 --bot-build=fence_wood:PAINT_BARN_RED --bot-undo=2 --quit-after=12
  grep -E "setzt fence_wood gestrichen \(1 Flaechen, offen 3\)" "$LOG/base_again.log" && [[ "$(grep -c "baut ab fence_wood" "$LOG/base_again.log")" == 1 ]] && grep -o -E "inv=wood=2 .*painted=0/" "$LOG/base_again.log" | tail -1 | cut -c1-20 \
    || { echo "Gestrichen setzen oder zuruecknehmen falsch, Log: $LOG/base_again.log"; exit 1; }
  # Beispiel-Station: jedes Teil geht durch die echten Regeln, keines wird abgelehnt. Danach speichern und laden.
  BASE_SAVE="$(cygpath -m "$LOG" 2>/dev/null || echo "$LOG")/base_save"; rm -rf "$BASE_SAVE"
  brun demo --base-demo --tp=-12,32.6,-8,180 --give=wood:6,stone:2 --bot-build=raised_bed --bot-use=raised_bed --save-dir="$BASE_SAVE" --quit-after=14
  grep -E "\[Beispiel\] Station .* 0 abgelehnt" "$LOG/base_demo.log" || { echo "Beispiel-Station: Teile abgelehnt, Log: $LOG/base_demo.log"; exit 1; }
  # Sockel: unter den Haeusern steht Mauer (Wandmoebel prueft die Zeile oben mit: 0 abgelehnt)
  brun hang --base-demo --no-save --list-corners --list-nodes --tp=-12,32.6,-8,180 --quit-after=6
  grep -qE "\[Bau\] Sockel: [1-9][0-9]+ Zellen, [1-9][0-9]+ Stuecke" "$LOG/base_hang.log" || { echo "Kein Sockel unter den Boeden, Log: $LOG/base_hang.log"; exit 1; }
  # Sammelstellen unter einem Boden sind weg (kein Felsbrocken im Zimmer)
  grep -qE "\[Welt\] [1-9][0-9]* Sammelstellen ueberbaut" "$LOG/base_hang.log" || { echo "Ueberbaute Sammelstellen bleiben stehen, Log: $LOG/base_hang.log"; exit 1; }
  # Verkleidung: Fenster- und Tuerwaende der Haeuser aus Bohlen, Schindeln und Blech passen sich an (je Haus 3)
  grep -qE "\[Bau\] Verkleidung: ([1-9]|[1-9][0-9]+) Waende" "$LOG/base_hang.log" || { echo "Waende mit Oeffnung passen sich den Nachbarn nicht an, Log: $LOG/base_hang.log"; exit 1; }
  # Satteldach aus Feldern: Langhaus 6 x 4 mit Anbau 3 x 2 und Veranda 3 x 2, First, Giebel und Kehle ergeben sich
  grep -qE "\[Bau\] Satteldach: 36 Felder, 10 mit First, 11 mit Giebel, 3 mit Kehle, Hoehe 2 Stufen" "$LOG/base_hang.log" || { echo "Satteldach aus Feldern hat die falsche Form, Log: $LOG/base_hang.log"; exit 1; }
  # Bewohnt: Rohre der vier Oefen gehen durchs Dach, Fenster neben Lampe oder Ofen leuchten
  grep -qE "\[Bau\] Bewohnt: 4 Kamine, [1-9][0-9]* helle Fenster" "$LOG/base_demo.log" || { echo "Ofenrohre oder helle Fenster fehlen, Log: $LOG/base_demo.log"; exit 1; }
  # Tageslicht: verglaste Fenster fuehren in geschlossene Raeume (dazu Strahlen in der Kabine)
  grep -qE "\[Bau\] Tageslicht: [1-9][0-9]* Fenster in Raeume, [1-9][0-9]* Strahlen" "$LOG/base_demo.log" || { echo "Tageslicht durch Fenster fehlt, Log: $LOG/base_demo.log"; exit 1; }
  grep -E "\[Gemuetlich\] Stufe [3-5] " "$LOG/base_demo.log" | tail -1 || { echo "Beispiel-Station ist nicht gemuetlich, Log: $LOG/base_demo.log"; exit 1; }
  if grep -q -F "[Garten] Peer 1 erntet" "$LOG/base_demo.log"; then echo "Frisches Hochbeet liess sich ernten, Log: $LOG/base_demo.log"; exit 1; fi
  # Haustreppe zu Fuss: vom Podest auf die eigene Decke (+2.5 m), hinunter und wieder hinauf.
  brun stairs --base-demo --no-save --tp=22,32.3,-12,0 "--bot-path=22,-16;22,-17;22,-12;22,-17" --quit-after=14
  grep -F "[Bot] Pfad Punkt 3 erreicht y=34.50" "$LOG/base_stairs.log" || { echo "Haustreppe nicht begehbar, Log: $LOG/base_stairs.log"; exit 1; }
  # Die Beete zurueckdatieren: nach dem Laden sind sie reif, eine Ernte gibt Beeren.
  "$PYTHON" - "$BASE_SAVE" <<'PY' || { echo "Spielstand nicht vorbereitet: $BASE_SAVE"; exit 1; }
import json, pathlib, sys
beds = 0
for p in pathlib.Path(sys.argv[1]).rglob("*.json"):
    d = json.loads(p.read_text(encoding="utf-8"))
    for b in d.get("built", []):
        if b["id"] == "raised_bed": b["flag"] = -5; beds += 1
        if b["id"] == "chicken_coop": b["flag"] = -5
    p.write_text(json.dumps(d), encoding="utf-8")
if beds < 3: sys.exit(f"FEHLER {beds} Hochbeete im Spielstand, erwartet mindestens 3")
PY
  brun load --load --no-save --save-dir="$BASE_SAVE" --bot-use=raised_bed --quit-after=8
  grep -E "\[Garten\] Peer 1 erntet berries" "$LOG/base_load.log" | head -1 || { echo "Reifes Hochbeet nach dem Laden nicht geerntet, Log: $LOG/base_load.log"; exit 1; }
  # Huehnerstall: die Eier der letzten Tage liegen nach dem Laden im Nest
  brun coop --load --no-save --save-dir="$BASE_SAVE" --tp=-4.4,32.4,-7,90 --bot-use=chicken_coop --quit-after=8
  grep -E "\[Stall\] Peer 1 nimmt eggs x[1-9]" "$LOG/base_coop.log" | head -1 || { echo "Eier im Huehnerstall nach dem Laden nicht genommen, Log: $LOG/base_coop.log"; exit 1; }
  A="$(grep -o -E "cozy=\S+ built=\S+ felled=[1-9]\S* painted=[1-9]\S*" "$LOG/base_demo.log" | tail -1)"; B="$(grep -o -E "cozy=\S+ built=\S+ felled=[1-9]\S* painted=[1-9]\S*" "$LOG/base_load.log" | tail -1)"
  [[ -n "$A" && "$A" == "$B" ]] || { echo "Nach dem Laden anders: '$A' -> '$B', Logs: $LOG/base_demo.log, base_load.log"; exit 1; }
  # Huettenkatze: wohnt im Korb der Beispielstation und laesst sich streicheln
  brun cat --base-demo --no-save --hour=23 --tp=2.1,32.6,-18.4,-90 --bot-pet=4 --quit-after=7
  grep -E "\[Katze\] Peer 1 streichelt" "$LOG/base_cat.log" | head -1 || { echo "Katze nicht gestreichelt, Log: $LOG/base_cat.log"; exit 1; }
  # Geschlossene Tuer: die Katze setzt sich davor und geht nicht hindurch
  brun cat2 --base-demo --no-save --hour=23 --tp=1.1,32.6,-19.8,-153 --bot-cat=2,-18.8,2,-16 --quit-after=9
  grep -E "\[Katze\] .* wartet vor der Tuer" "$LOG/base_cat2.log" && ! grep -E "\[Katze\] .* geht weiter" "$LOG/base_cat2.log" || { echo "Katze wartet nicht vor der Tuer, Log: $LOG/base_cat2.log"; exit 1; }
  # Tuerstufen: von der Wiese (31.9) ohne Sprung vor die Haustuer (Boden 32.5), der Spieler wie die Katze
  brun steps --base-demo --no-save --tp=1.9,33,-14.5,0 "--bot-path=2,-15.5;2,-17.35" --quit-after=7
  grep -E "Pfad Punkt 1 erreicht y=32\.[34]" "$LOG/base_steps.log" || { echo "Spieler kommt die Tuerstufen nicht hinauf, Log: $LOG/base_steps.log"; exit 1; }
  brun cat3 --base-demo --no-save --hour=23 --tp=6,33,-14,45 --bot-cat=2,-15.5,2,-18.8 --base-doors=6 --quit-after=15
  grep -E "\[Katze\] .* wartet vor der Tuer y=32\.[1-4]" "$LOG/base_cat3.log" || { echo "Katze kommt die Tuerstufen nicht hinauf, Log: $LOG/base_cat3.log"; exit 1; }
  grep -E "\[Katze\] Spur [0-9.]+,32\.5[0-9]*,-18\." "$LOG/base_cat3.log" | head -1 | grep . || { echo "Katze geht nicht durch die offene Tuer, Log: $LOG/base_cat3.log"; exit 1; }
  # Fotokamera: Foto ins Album, in den Rahmen, uebersteht Speichern und Laden (Bilddatei neben save.json)
  brun photo --base-demo --save-dir="$BASE_SAVE/foto" --tp=6.4,32.4,-12.7,90 --tools=camera_photo --bot-photo=1 --bot-use=photo_large --quit-after=9
  grep -F "[Foto] Peer 1 haengt Foto 1 in den Rahmen" "$LOG/base_photo.log" | head -1 && ls "$BASE_SAVE"/foto/photos/*_1.jpg >/dev/null \
    || { echo "Foto nicht im Rahmen oder nicht gespeichert, Log: $LOG/base_photo.log"; exit 1; }
  brun photo2 --load --no-save --save-dir="$BASE_SAVE/foto" --quit-after=4
  grep -o -E "photos=1/1" "$LOG/base_photo2.log" || { echo "Foto nach dem Laden nicht im Rahmen, Log: $LOG/base_photo2.log"; exit 1; }
  # Schatzsuche: Abes Tasse hinter dem Holzschuppen mitnehmen, sie steht danach im Regal, auch nach dem Laden
  brun curio --base-demo --save-dir="$BASE_SAVE/schatz" --tp=-13,32.4,10.4,0 --bot-curio=3 --quit-after=6
  grep -F "[Fundstueck] Peer 1 findet mug (1/" "$LOG/base_curio.log" && grep -q "curios=1/1" "$LOG/base_curio.log" || { echo "Fundstueck nicht mitgenommen oder nicht im Regal, Log: $LOG/base_curio.log"; exit 1; }
  brun curio2 --load --no-save --save-dir="$BASE_SAVE/schatz" --quit-after=4
  grep -o -E "curios=1/1" "$LOG/base_curio2.log" || { echo "Fundstueck nach dem Laden nicht im Regal, Log: $LOG/base_curio2.log"; exit 1; }
  # Post: der erste Brief liegt am ersten Tag im Briefkasten, danach ist er leer (genau einmal geoeffnet)
  brun mail --base-demo --no-save --tp=1.9,32.6,-4,-90 --bot-use=mailbox --quit-after=7
  [[ "$(grep -c -F "[Post] Peer 1 oeffnet Brief 0" "$LOG/base_mail.log")" == 1 ]] || { echo "Brief nicht geoeffnet, Log: $LOG/base_mail.log"; exit 1; }
  echo "BASEBUILDING OK  $B"
fi

if step lobby "Lobbytest (LAN-Lobby oeffnen, finden, beitreten, headless)"; then
    "$GODOT" "${COMMON[@]}" --lobby-host=Testturm --quit-after=22 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host.log" 2>&1 &
    HOST_PID=$!
    sleep 4
    "$GODOT" "${COMMON[@]}" --lobby-join --quit-after=8 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client.log" 2>&1 || true
    wait $HOST_PID || true
    "$PYTHON" "$ROOT/tools/test/check_netstate.py" "$LOG/host.log" "$LOG/client.log" || { echo "Logs: $LOG"; exit 1; }
  fi

  if step direct "Direktverbindung (--host / --join) und Ablehnung fremder Builds"; then
    "$GODOT" "${COMMON[@]}" --host --quit-after=30 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host2.log" 2>&1 &
    HOST_PID=$!
    sleep 4
    # Ein Peer, der sich nie anmeldet (--no-hello), muss vom Host nach coop.hello_timeout_s getrennt werden.
    "$GODOT" "${COMMON[@]}" --join=127.0.0.1 --no-hello --quit-after=22 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/nohello.log" 2>&1 &
    NOHELLO_PID=$!
    "$GODOT" "${COMMON[@]}" --join=127.0.0.1 --quit-after=6 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client2.log" 2>&1 || true
    # Nur exakt gleicher Build darf beitreten (GDD Kap. 09).
    "$GODOT" "${COMMON[@]}" --join=127.0.0.1 --quit-after=6 --build-hash=fremd --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/reject.log" 2>&1 || true
    wait $HOST_PID || true
    wait $NOHELLO_PID || true
    "$PYTHON" "$ROOT/tools/test/check_netstate.py" "$LOG/host2.log" "$LOG/client2.log" || { echo "Logs: $LOG"; exit 1; }
    grep -E "\[Net\] Peer [0-9]+ ohne angenommenes Hello nach [0-9]+ s getrennt" "$LOG/host2.log" || { echo "Stummer Peer nicht getrennt, Log: $LOG/host2.log"; exit 1; }
    grep -q "NETSTATE ended reason=Der Host hat die Sitzung beendet" "$LOG/nohello.log" || { echo "Stummer Peer hat die Trennung nicht bemerkt, Log: $LOG/nohello.log"; exit 1; }
    grep -q "NETSTATE ended reason=Anderer Build" "$LOG/reject.log" || { echo "Fremder Build wurde nicht abgelehnt, Log: $LOG/reject.log"; exit 1; }
    echo "Ablehnung fremder Build OK"
  fi

  if step net-gather "Sammeln im Netz (Client fragt an, Host schreibt gut)"; then
    "$GODOT" "${COMMON[@]}" --bot-gather --host --quit-after=24 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host3.log" 2>&1 &
    HOST_PID=$!
    sleep 4
    "$GODOT" "${COMMON[@]}" --bot-gather --join=127.0.0.1 --quit-after=14 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client3.log" 2>&1 || true
    wait $HOST_PID || true
    "$PYTHON" "$ROOT/tools/test/check_gather.py" "$LOG/host3.log" "$LOG/client3.log" || { echo "Logs: $LOG"; exit 1; }
  fi

  if step net-sleep "Schlafen im Netz (Zeitraffer erst, wenn beide schlafen)"; then
    "$GODOT" "${COMMON[@]}" --bot-sleep --hour=4.5 --tp=6,32.3,5,0 --host --quit-after=28 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host4.log" 2>&1 &
    HOST_PID=$!
    sleep 4
    "$GODOT" "${COMMON[@]}" --bot-sleep --tp=6,32.3,5,0 --join=127.0.0.1 --quit-after=18 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client4.log" 2>&1 || true
    wait $HOST_PID || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/host4.log" "$LOG/client4.log"; then echo "Fehler in den Logs: $LOG"; exit 1; fi
    grep -q "schlaeft, 2/2" "$LOG/host4.log" && grep -q "\[Schlaf\] Alle wach, Tag 2" "$LOG/host4.log" \
      || { echo "Host: nicht beide eingeschlafen oder kein Wecken, Log: $LOG/host4.log"; exit 1; }
    grep -o -E "sleep=0/2 .*time=running/2/06:[0-9]+/morning" "$LOG/client4.log" \
      || { echo "Client: Tag 2 nicht erreicht oder noch im Schlaf, Log: $LOG/client4.log"; exit 1; }
  fi

  if step net-report "Melden im Netz (Client markiert und funkt, Host schreibt gut)"; then
    "$GODOT" "${COMMON[@]}" --hour=15 --fire-at=120,900 --host --quit-after=26 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host5.log" 2>&1 &
    HOST_PID=$!
    sleep 4
    "$GODOT" "${COMMON[@]}" --bot-report --bot-hold-scale=0.2 --tp=3,32.3,6,0 --join=127.0.0.1 --quit-after=16 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client5.log" 2>&1 || true
    wait $HOST_PID || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/host5.log" "$LOG/client5.log"; then echo "Fehler in den Logs: $LOG"; exit 1; fi
    grep -E "\[Brand\] 1 gemeldet von Peer [0-9]{2,}: Stufe 0, \+24 CR, \+1 V" "$LOG/host5.log" \
      || { echo "Host: keine Meldung vom Client, Log: $LOG/host5.log"; exit 1; }
    # Zu zweit gibt es weniger Vertrauen pro Meldung (1 statt 2); der Client muss den Stand des Hosts haben.
    grep -o -E "fires=1:s0mr\S* danger=[0-9] eco=1/84/candidate" "$LOG/client5.log" \
      || { echo "Client: Stand nach der Meldung falsch, Log: $LOG/client5.log"; exit 1; }
  fi

  if step net-repair "Reparieren im Netz (Client fragt an, Host nimmt Material und verteilt den Stand)"; then
    # Der Host startet mit einer erledigten Stelle (brace_1): Der Client muss sie als Nachzuegler bekommen.
    "$GODOT" "${COMMON[@]}" --give-all=wood:8 --repaired=brace_1 --host --quit-after=26 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host6.log" 2>&1 &
    HOST_PID=$!
    sleep 4
    "$GODOT" "${COMMON[@]}" --bot-repair --tp=2.2,35.2,-0.5,90 --join=127.0.0.1 --quit-after=16 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client6.log" 2>&1 || true
    wait $HOST_PID || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/host6.log" "$LOG/client6.log"; then echo "Fehler in den Logs: $LOG"; exit 1; fi
    grep -E "\[Reparatur\] Peer [0-9]{2,} repariert stair_2, Turmstufe 0" "$LOG/host6.log" \
      || { echo "Host: keine Reparatur vom Client, Log: $LOG/host6.log"; exit 1; }
    # TODO Erwartung ungemessen: brace_1 + Lauf 2 = 2/N sicher; 3/N, falls der Bot auch Lauf 3 erreicht (siehe Solo-Schritt).
    grep -o -E "inv=(-|wood=4) .*tower=0:[23]/[0-9]+ .*time=" "$LOG/client6.log" \
      || { echo "Client: Material oder Stand nach der Reparatur falsch, Log: $LOG/client6.log"; exit 1; }
    grep -o -E "tower=0:[23]/[0-9]+ .*time=" "$LOG/host6.log" || { echo "Host: Stand falsch, Log: $LOG/host6.log"; exit 1; }
  fi

  if step net-store "Einlagern im Netz (Client lagert ein, Host fuehrt den Bestand)"; then
    # Der Host startet mit 6 Holz im Lager: Der Client muss sie als Nachzuegler bekommen und legt 5 Holz und 2 Altmetall dazu.
    # TODO Erwartung ungemessen (Startpunkt wie im Solo-Schritt gerechnet).
    "$GODOT" "${COMMON[@]}" --give-all=wood:5,scrap:2 --stock=wood:6 --host --quit-after=24 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host7.log" 2>&1 &
    HOST_PID=$!
    sleep 4
    "$GODOT" "${COMMON[@]}" --bot-store --tp=-5,32.6,5.5,180 --join=127.0.0.1 --quit-after=14 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client7.log" 2>&1 || true
    wait $HOST_PID || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/host7.log" "$LOG/client7.log"; then echo "Fehler in den Logs: $LOG"; exit 1; fi
    grep -E "\[Lager\] Peer [0-9]{2,} lagert ein: scrap=2,wood=5" "$LOG/host7.log" \
      || { echo "Host: kein Einlagern vom Client, Log: $LOG/host7.log"; exit 1; }
    grep -o -E "inv=- .*store=scrap=2,wood=11 " "$LOG/client7.log" \
      || { echo "Client: Rucksack oder Lagerbestand falsch, Log: $LOG/client7.log"; exit 1; }
    grep -o -E "store=scrap=2,wood=11 " "$LOG/host7.log" || { echo "Host: Lagerbestand falsch, Log: $LOG/host7.log"; exit 1; }
  fi

  # Gemeinsamer Ablauf der drei folgenden Schritte: Host mit Startstand, Client-Bot fuehrt eine Anfrage aus.
  net_pair() { # $1 = Kennung der Logs, $2 = Host-Argumente, $3 = Client-Argumente, $4 = Sekunden mehr als sonst (Vorgabe 0)
    local more="${4:-0}"
    # shellcheck disable=SC2086
    "$GODOT" "${COMMON[@]}" --bot-walk-s=0 $2 --host --quit-after=$((24 + more)) --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host_$1.log" 2>&1 &
    HOST_PID=$!
    sleep 4
    # shellcheck disable=SC2086
    "$GODOT" "${COMMON[@]}" $3 --join=127.0.0.1 --quit-after=$((14 + more)) --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client_$1.log" 2>&1 || true
    wait $HOST_PID || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/host_$1.log" "$LOG/client_$1.log"; then echo "Fehler in den Logs: $LOG"; exit 1; fi
  }

  if step net-food "Essen im Netz (Client isst, Host fuehrt Rucksack und Saettigung)"; then
    net_pair food "--hunger=40 --give-all=berries:3" "--bot-walk-s=0 --bot-turn=0 --bot-eat=berries"
    grep -E "\[Essen\] Peer [0-9]{2,} isst berries" "$LOG/host_food.log" || { echo "Host: Client hat nicht gegessen, Log: $LOG/host_food.log"; exit 1; }
    grep -o -E "inv=- .*food=5[0-8] time=" "$LOG/client_food.log" || { echo "Client: Beeren oder Saettigung falsch, Log: $LOG/client_food.log"; exit 1; }
  fi

  if step net-drop "Ablegen im Netz (Client legt Holz ab, Host fuehrt den Haufen, beide sehen ihn)"; then
    net_pair drop "--give-all=wood:4" "--bot-walk-s=0 --bot-turn=0 --bot-drop=wood --bot-drop-keep"
    grep -E "\[Ablegen\] Peer [0-9]{2,} legt wood x4 ab" "$LOG/host_drop.log" || { echo "Host: Client hat nichts abgelegt, Log: $LOG/host_drop.log"; exit 1; }
    grep -o -E "ground=1/4$" "$LOG/host_drop.log" || { echo "Host: Haufen fehlt, Log: $LOG/host_drop.log"; exit 1; }
    grep -o -E "ground=1/4$" "$LOG/client_drop.log" || { echo "Client: Haufen fehlt, Log: $LOG/client_drop.log"; exit 1; }
  fi

  if step net-order "Bestellen im Netz (Client bestellt, Host zieht Gutschriften ab)"; then
    net_pair order "" "--bot-order=camera_photo --tp=6.5,32.3,6,0"
    grep -E "\[Bestellung\] Peer [0-9]{2,} bestellt camera_photo fuer 30 CR" "$LOG/host_order.log" || { echo "Host: keine Bestellung vom Client, Log: $LOG/host_order.log"; exit 1; }
    grep -o -E "eco=0/30/candidate .*orders=camera_photo/- duty=" "$LOG/host_order.log" || { echo "Host: Stand nach dem Bestellen falsch, Log: $LOG/host_order.log"; exit 1; }
    grep -o -E "eco=0/30/candidate .*orders=camera_photo/- duty=" "$LOG/client_order.log" || { echo "Client: Stand nach dem Bestellen falsch, Log: $LOG/client_order.log"; exit 1; }
  fi

  if step net-reward "Werkzeug aus einem Auftrag im Netz (Client erledigt ihn, beide bekommen die Axt)"; then
    net_pair reward "--quest=repair_stair --give-all=wood:8" "--bot-repair --tp=2.2,35.2,-0.5,90"
    grep -F "[Auftrag] repair_stair erledigt: +1 V, +2 CR, axe" "$LOG/host_reward.log" || { echo "Host: Auftrag nicht erledigt, Log: $LOG/host_reward.log"; exit 1; }
    grep -o -E "tool=[a-z_]+:[a-z_,]*axe\S* " "$LOG/client_reward.log" || { echo "Client: Axt nicht erhalten, Log: $LOG/client_reward.log"; exit 1; }
    grep -o -E "tool=[a-z_]+:[a-z_,]*axe\S* " "$LOG/host_reward.log" || { echo "Host: Axt nicht erhalten, Log: $LOG/host_reward.log"; exit 1; }
  fi

  if step net-cook "Kochen im Netz (Client kocht am Lagerfeuer, Host fuehrt den Rucksack)"; then
    net_pair cook "--give-all=mushrooms:3" "--bot-campfire=cook_mushroom_pan --tp=-1.2,32.6,7.0,180"
    grep -E "\[Kochen\] Peer [0-9]{2,} kocht cook_mushroom_pan" "$LOG/host_cook.log" || { echo "Host: Client hat nicht gekocht, Log: $LOG/host_cook.log"; exit 1; }
    grep -E "\[Kochen\] Peer [0-9]{2,} fertig: cook_mushroom_pan" "$LOG/host_cook.log" || { echo "Host: Kochzeit nicht abgelaufen, Log: $LOG/host_cook.log"; exit 1; }
    grep -o -E "inv=mushroom_pan=1 " "$LOG/client_cook.log" || { echo "Client: Rucksack falsch, Log: $LOG/client_cook.log"; exit 1; }
  fi

  if step net-tools "Werkzeug-Stelle im Netz (Client angelt am Weiher, Host fuehrt Besitz und Rucksack)"; then
    # Der Host gibt jedem Spieler die Rute (--tools); der Client steht am Steg (Stelle 92) und haelt die Taste verkuerzt.
    net_pair tools "--tools=rod" "--bot-gather --bot-gather-type=fishing_spot --bot-hold-scale=0.2 --tp=-33.7,23.0,52.5,50"
    grep -m1 -E "\[Sammeln\] Peer [0-9]{2,} \+1 fish_raw Stelle 92" "$LOG/host_tools.log" || { echo "Host: Client hat nicht geangelt, Log: $LOG/host_tools.log"; exit 1; }
    grep -o -E "inv=fish_raw=[0-9]+ " "$LOG/client_tools.log" || { echo "Client: Rucksack falsch, Log: $LOG/client_tools.log"; exit 1; }
  fi

  if step net-duty "Morgenmeldung im Netz (Client meldet am Funkgeraet, Host schreibt Vertrauen gut)"; then
    net_pair duty "--hour=8.1" "--bot-checkin --tp=3,32.3,6,0"
    grep -E "\[Dienst\] Morgenmeldung von Peer [0-9]{2,}: \+1 V" "$LOG/host_duty.log" || { echo "Host: keine Morgenmeldung vom Client, Log: $LOG/host_duty.log"; exit 1; }
    grep -o -E "eco=1/60/candidate .*duty=1/0/0 " "$LOG/client_duty.log" || { echo "Client: Stand nach der Morgenmeldung falsch, Log: $LOG/client_duty.log"; exit 1; }
  fi

  if step net-furniture "Moebel im Netz (Client baut das Bett, Host hebt die Turmstufe; Client setzt sich, Host sieht es)"; then
    net_pair stage "--stage-demo=2 --stage-demo-without=bed_cot --give-all=wood:6,cloth:2" "--bot-walk-s=0 --bot-turn=0 --tp=0.5,41.2,-1.5,90 --bot-build=bed_cot"
    grep -E "\[Bau\] Peer [0-9]{2,} setzt bed_cot" "$LOG/host_stage.log" || { echo "Host: Client hat das Bett nicht gesetzt, Log: $LOG/host_stage.log"; exit 1; }
    grep -E "\[Turm\] Stufe 2 erreicht \(shelter\)" "$LOG/host_stage.log" || { echo "Host: Stufe 2 nicht erreicht, Log: $LOG/host_stage.log"; exit 1; }
    grep -o -E "tower=2:11/11 .*built=115" "$LOG/client_stage.log" | tail -1 | grep -q . || { echo "Client: Turmstufe oder Teile falsch, Log: $LOG/client_stage.log"; exit 1; }
    net_pair seat "--give-all=wood:3" "--bot-walk-s=0 --bot-turn=0 --bot-build=chair_wood --bot-use=chair_wood"
    grep -E "\[Sitzen\] Mitspieler Peer [0-9]{2,} sitzt" "$LOG/host_seat.log" || { echo "Host: sitzender Client nicht angekommen, Log: $LOG/host_seat.log"; exit 1; }
    echo "MOEBEL IM NETZ OK"
  fi

  if step net-basebuild "Basebuilding im Netz (Nachzuegler bekommt die Station, setzt, wertet auf, baut ab)"; then
    net_pair base "--base-demo --give-all=wood:12,scrap:1,paint:1" "--bot-walk-s=0 --bot-turn=0 --tp=-12,32.6,-8,90 --bot-build=fence_wood --bot-paint=fence_wood:PAINT_TEAL --bot-replace=fence_wood:fence_gate --bot-use=fence_gate --bot-dismantle" 10
    grep -E "\[Bau\] Peer [0-9]{2,} setzt fence_wood" "$LOG/host_base.log" && grep -E "\[Bau\] Peer [0-9]{2,} .*fence_wood.*fence_gate" "$LOG/host_base.log" \
      && grep -E "\[Bau\] Peer [0-9]{2,} oeffnet fence_gate" "$LOG/host_base.log" && grep -E "\[Bau\] Peer [0-9]{2,} baut ab fence_gate" "$LOG/host_base.log" \
      && grep -E "\[Bau\] Peer [0-9]{2,} streicht 1x fence_wood .*PAINT_TEAL" "$LOG/host_base.log" \
      || { echo "Host: Setzen, Streichen, Aufwerten, Oeffnen oder Abbauen fehlt, Log: $LOG/host_base.log"; exit 1; }
    A="$(grep -o -E "cozy=\S+ built=\S+ felled=[1-9]\S* painted=[1-9]\S*" "$LOG/host_base.log" | tail -1)"; B="$(grep -o -E "cozy=\S+ built=\S+ felled=[1-9]\S* painted=[1-9]\S*" "$LOG/client_base.log" | tail -1)"
    [[ -n "$A" && "$A" == "$B" && "$A" != cozy=0/* ]] || { echo "Station beim Nachzuegler anders: '$A' / '$B', Logs: $LOG/host_base.log, client_base.log"; exit 1; }
    grep -q -E "inv=scrap=1,wood=12 " "$LOG/client_base.log" || { echo "Client: Material nach dem Abbauen falsch, Log: $LOG/client_base.log"; exit 1; }
    net_pair fell "--tools=axe" "--bot-fell --bot-hold=axe --tp=-10.2,32.3,-11.2,0"
    grep -m1 -E "\[Faellen\] Peer [0-9]{2,} faellt fir" "$LOG/host_fell.log" || { echo "Host: Client hat keine Fichte gefaellt, Log: $LOG/host_fell.log"; exit 1; }
    grep -o -E "inv=wood=[1-9]\S* .*felled=[1-9]" "$LOG/client_fell.log" | tail -1 | grep -q . || { echo "Client: Baum steht noch oder Holz fehlt, Log: $LOG/client_fell.log"; exit 1; }
    echo "BASEBUILDING IM NETZ OK  $B"
  fi

  if step net-photo "Foto und Katze im Netz (Host haengt eins auf, der Nachzuegler holt sich das Bild, macht selbst eins und streichelt die Katze)"; then
    net_pair photo "--base-demo --tools=camera_photo --bot-photo=1 --bot-use=photo_large --tp=6.4,32.4,-12.7,90 --bot-turn=0" "--bot-walk-s=0 --bot-turn=0 --bot-photo=2 --bot-pet=3 --tp=2.1,32.6,-18.4,-90"
    grep -E "\[Foto\] Peer [0-9]{2,} macht Foto 2" "$LOG/host_photo.log" && grep -F "[Foto] Foto 1 vom Host erhalten" "$LOG/client_photo.log" \
      && grep -o "photos=2/1" "$LOG/host_photo.log" && grep -o "photos=2/1" "$LOG/client_photo.log" \
      || { echo "Foto im Netz fehlt, Logs: $LOG/host_photo.log, client_photo.log"; exit 1; }
    # Huettenkatze: beide rechnen denselben Platz aus, der Client streichelt ueber den Host
    A="$(grep -a -o -E "\[Katze\] .*Abschnitt.*" "$LOG/host_photo.log" | tail -1)"; B="$(grep -a -o -E "\[Katze\] .*Abschnitt.*" "$LOG/client_photo.log" | tail -1)"
    [[ -n "$A" && "$A" == "$B" ]] || { echo "Katze an verschiedenen Orten: '$A' / '$B', Logs: $LOG/host_photo.log, client_photo.log"; exit 1; }
    grep -q -E "\[Katze\] Peer [0-9]{2,} streichelt" "$LOG/host_photo.log" && grep -q -E "\[Katze\] Peer [0-9]{2,} streichelt" "$LOG/client_photo.log" \
      || { echo "Client hat die Katze nicht gestreichelt, Logs: $LOG/host_photo.log, client_photo.log"; exit 1; }
    echo "FOTO IM NETZ OK  $A"
  fi

  if step net-state "Nachzuegler bekommt den Stand (Lager, Lieferung, Auftrag samt Werkzeug, Turm, Gefahrenstufe)"; then
    # Der Host startet mit gesetztem Stand; der Client tritt spaeter bei und muss in seiner NETSTATE-Zeile dieselben Felder zeigen.
    "$GODOT" "${COMMON[@]}" --bot-walk-s=0 --stock=wood:6,scrap:2 --delivered=camera_photo --order=binoculars_8x \
      --repaired=stair_2 --quest=first_report --danger=4 --curios=2 --host --quit-after=22 --settings=user://nettest_host$SLOT_TAG.cfg >"$LOG/host8.log" 2>&1 &
    HOST_PID=$!
    sleep 5
    # Der Client bekommt zwei Fundstuecke mit dem Stand und nimmt das dritte (Schneekugel am Weiher) selbst.
    "$GODOT" "${COMMON[@]}" --bot-walk-s=0 --bot-turn=0 --tp=-42,29.4,37.4,0 --bot-curio=4 --join=127.0.0.1 --quit-after=10 --settings=user://nettest_client$SLOT_TAG.cfg >"$LOG/client8.log" 2>&1 || true
    wait $HOST_PID || true
    if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/host8.log" "$LOG/client8.log"; then echo "Fehler in den Logs: $LOG"; exit 1; fi
    "$PYTHON" - "$LOG/host8.log" "$LOG/client8.log" <<'PY' || { echo "Logs: $LOG/host8.log, client8.log"; exit 1; }
import re, sys
def fields(path):
    m = re.search(r"NETSTATE .*", open(path, encoding="utf-8", errors="replace").read())
    if not m: sys.exit(f"FEHLER keine NETSTATE-Zeile in {path}")
    return {k: re.search(rf" {k}=(\S+)", m.group(0)).group(1) for k in ("tower", "quest", "store", "orders", "built", "danger", "curios")}
host, client = fields(sys.argv[1]), fields(sys.argv[2])
if host != client: sys.exit(f"FEHLER Client-Stand weicht ab: Host {host} Client {client}")
if host["curios"] != "3/0": sys.exit(f"FEHLER Client hat das dritte Fundstueck nicht genommen: {host['curios']}")
if host["store"] == "-" or host["orders"] == "-/-" or not host["tower"].startswith("0:1/") or host["danger"] != "4":
    sys.exit(f"FEHLER Host hat den Startstand nicht gesetzt: {host}")
print(f"NACHZUEGLERTEST OK  {host}")
PY
    # Der Auftrag mit der Axt ist beim Beitritt schon vorbei: Der Nachzuegler hat sie trotzdem, die Spitzhacke (spaeterer Auftrag) nicht.
    grep -o -E "tool=[a-z_]+:[a-z_,]*axe\S* " "$LOG/client8.log" || { echo "Nachzuegler hat die Axt nicht, Log: $LOG/client8.log"; exit 1; }
    if grep -q -E "tool=[a-z_]+:\S*pickaxe" "$LOG/client8.log"; then echo "Nachzuegler hat die Spitzhacke zu frueh, Log: $LOG/client8.log"; exit 1; fi
  fi
fi

echo
if [[ -n "$ONLY" ]]; then
  echo "NUR $ONLY OK (Teillauf, ersetzt den vollen Lauf nicht)"
else
  echo "ALLE TESTS OK"
fi
