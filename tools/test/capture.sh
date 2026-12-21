#!/usr/bin/env bash
# Screenshot aus der Engine, ohne den Benutzer zu stoeren: Das Fenster bekommt keinen Fokus
# und liegt ausserhalb des Bildschirms (temporaere godot/override.cfg, wird danach geloescht).
# Aufruf: tools/test/capture.sh <szene> <ausgabe.png> [weitere Argumente fuer dev_capture / das Spiel]
# Beispiel: tools/test/capture.sh res://scenes/ui/MainMenu.tscn /tmp/menu.png --frames=30 --menu-view=play
set -euo pipefail
# ACHTUNG: Dieses Skript oeffnet ein echtes Godot-Fenster. Der Versuch, es ohne Fokus ausserhalb des Bildschirms
# zu halten, hat auf dem Rechner des Users NICHT zuverlaessig funktioniert (Fenster kam in den Vordergrund).
# Darum laeuft es nur mit ausdruecklicher Freigabe: CAPTURE_ALLOW=1 tools/test/capture.sh ...
if [[ "${CAPTURE_ALLOW:-}" != "1" ]]; then
  echo "capture.sh oeffnet ein Godot-Fenster und ist gesperrt. Nur mit Freigabe des Users: CAPTURE_ALLOW=1 setzen." >&2
  exit 3
fi
source "$(dirname "$0")/godot_env.sh"
SCENE="$1"; OUT="$2"; shift 2
OVR="$ROOT/godot/override.cfg"
trap 'rm -f "$OVR"' EXIT
printf '[display]\nwindow/size/no_focus=true\nwindow/size/initial_position_type=0\nwindow/size/initial_position=Vector2i(-4000, -4000)\n' > "$OVR"
"$GODOT" --path "$ROOT/godot" -- --capture="$SCENE" --out="$OUT" --size="${SIZE:-1280x720}" --settings=user://capture.cfg --no-steam "$@" 2>&1 \
  | grep -E "CAPTURED|ERROR|SCRIPT" || true
