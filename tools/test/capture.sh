#!/usr/bin/env bash
# Screenshot aus der Engine, ohne dass der Benutzer ein Fenster sieht.
# Windows: Godot laeuft ueber tools/test/hidden_run.py auf einem eigenen, unsichtbaren Desktop (echter Renderer,
# kein Fenster, kein Fokuswechsel). Der fruehere Weg (Fenster ohne Fokus ausserhalb des Bildschirms) kam beim User
# in den Vordergrund und ist entfernt. Andere Systeme: nur mit CAPTURE_ALLOW=1 (oeffnet ein Fenster; Linux: xvfb-run).
# Aufruf: tools/test/capture.sh <szene> <ausgabe.png> [weitere Argumente fuer dev_capture / das Spiel]
# Beispiel: tools/test/capture.sh res://scenes/game/Game.tscn out.png --frames=40 --solo --bot --hour=15
set -euo pipefail
source "$(dirname "$0")/godot_env.sh"
SCENE="$1"; OUT="$2"; shift 2
ARGS=(-- --capture="$SCENE" --out="$OUT" --size="${SIZE:-1280x720}" --settings=user://capture.cfg --no-steam "$@")
if command -v cygpath >/dev/null 2>&1; then
  LOGFILE="$(cygpath -m "$(mktemp)")"
  "$PYTHON" "$ROOT/tools/test/hidden_run.py" --timeout="${TIMEOUT:-120}" "$(cygpath -w "$GODOT")" \
    --path "$(cygpath -w "$ROOT/godot")" --log-file "$LOGFILE" "${ARGS[@]}" || echo "Godot endete mit Code $?"
  grep -E "CAPTURED|ERROR|SCRIPT" "$LOGFILE" || true
elif [[ "${CAPTURE_ALLOW:-}" == "1" ]]; then
  "$GODOT" --path "$ROOT/godot" "${ARGS[@]}" 2>&1 | grep -E "CAPTURED|ERROR|SCRIPT" || true
else
  echo "capture.sh wuerde hier ein Godot-Fenster oeffnen. Nur mit Freigabe des Users: CAPTURE_ALLOW=1 (Linux: xvfb-run)." >&2
  exit 3
fi
