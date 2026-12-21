#!/usr/bin/env bash
# Screenshot aus der Engine, ohne den Benutzer zu stoeren: Das Fenster bekommt keinen Fokus
# und liegt ausserhalb des Bildschirms (temporaere godot/override.cfg, wird danach geloescht).
# Aufruf: tools/test/capture.sh <szene> <ausgabe.png> [weitere Argumente fuer dev_capture / das Spiel]
# Beispiel: tools/test/capture.sh res://scenes/ui/MainMenu.tscn /tmp/menu.png --frames=30 --menu-view=play
set -euo pipefail
source "$(dirname "$0")/godot_env.sh"
SCENE="$1"; OUT="$2"; shift 2
OVR="$ROOT/godot/override.cfg"
trap 'rm -f "$OVR"' EXIT
printf '[display]\nwindow/size/no_focus=true\nwindow/size/initial_position_type=0\nwindow/size/initial_position=Vector2i(-4000, -4000)\n' > "$OVR"
"$GODOT" --path "$ROOT/godot" -- --capture="$SCENE" --out="$OUT" --size="${SIZE:-1280x720}" --settings=user://capture.cfg --no-steam "$@" 2>&1 \
  | grep -E "CAPTURED|ERROR|SCRIPT" || true
