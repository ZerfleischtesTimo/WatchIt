#!/usr/bin/env bash
# Alle automatischen Pruefungen, headless (kein Fenster), immer mit --no-steam. Bricht beim ersten Fehler ab.
# Solo:
#    1. Daten-Lint                      2. C#-Build                        3. Selbsttest in der Engine
#    4. Turm-Kollision (Bot laeuft)     5. Wald-Kollision (Tanne)          6. Sammeln
#    7. Schlafen (Zeitraffer, Tag 2)    8. Brand waechst zum Waldbrand     9. Rauch markieren und melden
# Netz, je 2 Instanzen (entfaellt mit --skip-net):
#   10. Lobbytest (LAN)                11. Direktverbindung --host/--join und Ablehnung fremder Builds
#   12. Sammeln im Netz                13. Schlafen im Netz               14. Melden im Netz
# Erfolg = letzte Zeile "ALLE TESTS OK". Nie zwei Laeufe gleichzeitig (fester ENet-Port, eine LAN-Suche pro Rechner).
# Nicht enthalten: Balancing-Sim (tools/balancing/sim.py), Modell-Validator (tools/blender/validate_models.py), Bilder, Export.
# Aufruf: tools/test/run_tests.sh [--skip-net]
set -euo pipefail
source "$(dirname "$0")/godot_env.sh"
LOG="$(mktemp -d)"
step() { echo; echo "== $1"; }

step "Daten-Lint"
"$PYTHON" "$ROOT/tools/data/lint_data.py"

step "C#-Build"
dotnet build "$ROOT/godot/SmokeSpotters.csproj" -v q -nologo 2>&1 | tail -3

step "Selbsttest (headless)"
"$GODOT" --headless --path "$ROOT/godot" -- --selftest --no-steam --settings=user://selftest.cfg >"$LOG/selftest.log" 2>&1 || true
grep -E "SELFTEST|SCRIPT ERROR|ERROR:" "$LOG/selftest.log" || true
grep -q "SELFTEST OK" "$LOG/selftest.log" || { echo "Selbsttest fehlgeschlagen, Log: $LOG/selftest.log"; exit 1; }
if grep -q -E "SCRIPT ERROR|ERROR:" "$LOG/selftest.log"; then echo "Fehler im Log: $LOG/selftest.log"; exit 1; fi

step "Turm-Kollision (Solo, headless)"
# Hoehen relativ zur Kuppe (Turmfuss y = 32): Podest 1 = 35.05, Kabinenboden = 41.05.
walk() { # <bezeichnung> <tp> <laufzeit_s> <min> <max> [achse]
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-turn=0 --bot-walk-s="$3" --tp="$2" \
    --quit-after=6 --settings=user://nettest_host.cfg >"$LOG/walk.log" 2>&1 || true
  "$PYTHON" "$ROOT/tools/test/check_pos.py" "$LOG/walk.log" "$1" "$4" "$5" "${6:-y}" || { echo "Log: $LOG/walk.log"; exit 1; }
}
walk "Intakte Treppe hinauf"        "-2.4,32.1,0.5,-90" 2.5 34.8 35.3
walk "Intakte Treppe hinunter"      "2.2,35.2,0.5,90"   1.6 31.9 32.3
walk "Kaputter Lauf bleibt gesperrt" "1.5,35.2,-0.5,90"  1.5 34.9 35.6
walk "Kabinenboden traegt"          "0,41.3,0,0"        0   40.9 41.2

step "Wald-Kollision (Solo, headless)"
# Tanne bei (-10.20, -14.23) mit freier Anlaufstrecke; ohne Stamm kaeme der Bot bis etwa z = -15.6.
walk "Tanne haelt den Spieler auf"  "-10.2,32.3,-11.2,0" 3 -14.1 -13.5 z

step "Sammeln (Solo, headless)"
"$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-gather --quit-after=14 \
  --settings=user://nettest_host.cfg >"$LOG/gather.log" 2>&1 || true
if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/gather.log"; then echo "Fehler im Log: $LOG/gather.log"; exit 1; fi
grep -o -E "inv=[a-z_]+=[0-9]\S* hostinv=\S+ nodes=[1-9][0-9]*/[0-9]+" "$LOG/gather.log" \
  || { echo "Bot hat nichts gesammelt, Log: $LOG/gather.log"; exit 1; }

step "Schlafen (Solo, headless)"
# Start 05:36 neben dem Feldbett: Ohne Schlaf waere nach 14 s erst 05:50, mit Zeitraffer beginnt Tag 2.
"$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-sleep --hour=5.6 --tp=6,32.3,5,0 --quit-after=14 \
  --settings=user://nettest_host.cfg >"$LOG/sleep.log" 2>&1 || true
if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/sleep.log"; then echo "Fehler im Log: $LOG/sleep.log"; exit 1; fi
grep -q "\[Schlaf\] Alle wach, Tag 2" "$LOG/sleep.log" && grep -o -E "sleep=0/1 .*time=running/2/06:[0-9]+/morning" "$LOG/sleep.log" \
  || { echo "Schlafen hat den Tag nicht gewechselt, Log: $LOG/sleep.log"; exit 1; }

step "Brand waechst zum Waldbrand (Solo, Zeitraffer, headless)"
# 15:00 (keine Patrouille mehr), Brand im Nordosten: 420 Spielminuten bis zum Waldbrand, bei x60 rund 8 s.
"$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --hour=15 --fire-at=45,400 --time-scale=60 --quit-after=12 \
  --settings=user://nettest_host.cfg >"$LOG/fire.log" 2>&1 || true
if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/fire.log"; then echo "Fehler im Log: $LOG/fire.log"; exit 1; fi
for want in "1 entsteht: Peilung 45, 400 m" "(Tutorial-Brand)" "1 Stufe 3" "1 wird zum Waldbrand, Vertrauen -12"; do
  grep -q -F "[Brand] $want" "$LOG/fire.log" || grep -q -F "$want" "$LOG/fire.log" || { echo "Fehlt im Log: $want ($LOG/fire.log)"; exit 1; }
done
# Der Tutorial-Brand bleibt ohne Meldung auf Stufe 1 stehen.
grep -o -E "fires=2:s1 eco=0/[0-9]+/candidate" "$LOG/fire.log" || { echo "Tutorial-Brand nicht auf Stufe 1, Log: $LOG/fire.log"; exit 1; }

step "Rauch markieren und melden (Solo, headless)"
"$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-report --bot-hold-scale=0.2 --hour=15 --fire-at=120,900 \
  --tp=3,32.3,6,0 --quit-after=14 --settings=user://nettest_host.cfg >"$LOG/report.log" 2>&1 || true
if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/report.log"; then echo "Fehler im Log: $LOG/report.log"; exit 1; fi
grep -o -E "fires=1:s0mr\S* eco=2/84/candidate" "$LOG/report.log" || { echo "Meldung nicht gutgeschrieben, Log: $LOG/report.log"; exit 1; }

if [[ "${1:-}" != "--skip-net" ]]; then
  # Steam bleibt in den Tests aus (--no-steam), sonst erscheint der Benutzer als "spielt Spacewar".
  COMMON=(--headless --path "$ROOT/godot" -- --no-steam --bot)

  step "Lobbytest (LAN-Lobby oeffnen, finden, beitreten, headless)"
  "$GODOT" "${COMMON[@]}" --lobby-host=Testturm --quit-after=22 --settings=user://nettest_host.cfg >"$LOG/host.log" 2>&1 &
  HOST_PID=$!
  sleep 4
  "$GODOT" "${COMMON[@]}" --lobby-join --quit-after=8 --settings=user://nettest_client.cfg >"$LOG/client.log" 2>&1 || true
  wait $HOST_PID || true
  "$PYTHON" "$ROOT/tools/test/check_netstate.py" "$LOG/host.log" "$LOG/client.log" || { echo "Logs: $LOG"; exit 1; }

  step "Direktverbindung (--host / --join) und Ablehnung fremder Builds"
  "$GODOT" "${COMMON[@]}" --host --quit-after=30 --settings=user://nettest_host.cfg >"$LOG/host2.log" 2>&1 &
  HOST_PID=$!
  sleep 4
  "$GODOT" "${COMMON[@]}" --join=127.0.0.1 --quit-after=6 --settings=user://nettest_client.cfg >"$LOG/client2.log" 2>&1 || true
  # Nur exakt gleicher Build darf beitreten (GDD Kap. 09).
  "$GODOT" "${COMMON[@]}" --join=127.0.0.1 --quit-after=6 --build-hash=fremd --settings=user://nettest_client.cfg >"$LOG/reject.log" 2>&1 || true
  wait $HOST_PID || true
  "$PYTHON" "$ROOT/tools/test/check_netstate.py" "$LOG/host2.log" "$LOG/client2.log" || { echo "Logs: $LOG"; exit 1; }
  grep -q "NETSTATE ended reason=Anderer Build" "$LOG/reject.log" || { echo "Fremder Build wurde nicht abgelehnt, Log: $LOG/reject.log"; exit 1; }
  echo "Ablehnung fremder Build OK"

  step "Sammeln im Netz (Client fragt an, Host schreibt gut)"
  "$GODOT" "${COMMON[@]}" --bot-gather --host --quit-after=24 --settings=user://nettest_host.cfg >"$LOG/host3.log" 2>&1 &
  HOST_PID=$!
  sleep 4
  "$GODOT" "${COMMON[@]}" --bot-gather --join=127.0.0.1 --quit-after=14 --settings=user://nettest_client.cfg >"$LOG/client3.log" 2>&1 || true
  wait $HOST_PID || true
  "$PYTHON" "$ROOT/tools/test/check_gather.py" "$LOG/host3.log" "$LOG/client3.log" || { echo "Logs: $LOG"; exit 1; }

  step "Schlafen im Netz (Zeitraffer erst, wenn beide schlafen)"
  "$GODOT" "${COMMON[@]}" --bot-sleep --hour=4.5 --tp=6,32.3,5,0 --host --quit-after=28 --settings=user://nettest_host.cfg >"$LOG/host4.log" 2>&1 &
  HOST_PID=$!
  sleep 4
  "$GODOT" "${COMMON[@]}" --bot-sleep --tp=6,32.3,5,0 --join=127.0.0.1 --quit-after=18 --settings=user://nettest_client.cfg >"$LOG/client4.log" 2>&1 || true
  wait $HOST_PID || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/host4.log" "$LOG/client4.log"; then echo "Fehler in den Logs: $LOG"; exit 1; fi
  grep -q "schlaeft, 2/2" "$LOG/host4.log" && grep -q "\[Schlaf\] Alle wach, Tag 2" "$LOG/host4.log" \
    || { echo "Host: nicht beide eingeschlafen oder kein Wecken, Log: $LOG/host4.log"; exit 1; }
  grep -o -E "sleep=0/2 .*time=running/2/06:[0-9]+/morning" "$LOG/client4.log" \
    || { echo "Client: Tag 2 nicht erreicht oder noch im Schlaf, Log: $LOG/client4.log"; exit 1; }

  step "Melden im Netz (Client markiert und funkt, Host schreibt gut)"
  "$GODOT" "${COMMON[@]}" --hour=15 --fire-at=120,900 --host --quit-after=26 --settings=user://nettest_host.cfg >"$LOG/host5.log" 2>&1 &
  HOST_PID=$!
  sleep 4
  "$GODOT" "${COMMON[@]}" --bot-report --bot-hold-scale=0.2 --tp=3,32.3,6,0 --join=127.0.0.1 --quit-after=16 --settings=user://nettest_client.cfg >"$LOG/client5.log" 2>&1 || true
  wait $HOST_PID || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/host5.log" "$LOG/client5.log"; then echo "Fehler in den Logs: $LOG"; exit 1; fi
  grep -E "\[Brand\] 1 gemeldet von Peer [0-9]{2,}: Stufe 0, \+24 CR, \+1 V" "$LOG/host5.log" \
    || { echo "Host: keine Meldung vom Client, Log: $LOG/host5.log"; exit 1; }
  # Zu zweit gibt es weniger Vertrauen pro Meldung (1 statt 2); der Client muss den Stand des Hosts haben.
  grep -o -E "fires=1:s0mr\S* eco=1/84/candidate" "$LOG/client5.log" \
    || { echo "Client: Stand nach der Meldung falsch, Log: $LOG/client5.log"; exit 1; }
fi

echo; echo "ALLE TESTS OK"
