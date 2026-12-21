#!/usr/bin/env bash
# Alle automatischen Pruefungen, headless (kein Fenster):
#   1. Daten-Lint   2. C#-Build   3. Selbsttest in der Engine   4. Lobbytest (LAN) und Direktverbindung mit je 2 Instanzen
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
fi

echo; echo "ALLE TESTS OK"
