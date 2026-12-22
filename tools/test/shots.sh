#!/usr/bin/env bash
# Mehrere Bilder aus dem Spiel in EINEM Godot-Start (unsichtbar, ohne Ton), danach ein Kachelbild. Ersetzt Reihen von capture.sh.
# Aufruf: tools/test/shots.sh <liste.txt> <ordner> [weitere Spielargumente]
# Liste:  je Zeile "name: befehl; befehl" mit Konsolenbefehlen, z. B.  "abend: time 18.5; tp 7.3 32.6 6.7 150 -5"
#         Feste Vergleichsblicke: tools/test/views.txt. Umgebung: SIZE, TIMEOUT, COLS (Spalten im Kachelbild), wie capture.sh.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; source "$HERE/godot_env.sh"
LIST="$1"; OUT="$2"; shift 2; mkdir -p "$OUT"
A() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$(realpath "$1")"; else realpath "$1"; fi; }
LIST="$(A "$LIST")"; OUT="$(A "$OUT")"
NAMES=(); while IFS= read -r l; do l="${l%$'\r'}"; [[ -z "$l" || "$l" == \#* ]] || NAMES+=("${l%%:*}"); done < "$LIST"
for n in "${NAMES[@]}"; do rm -f "$OUT/$n.png"; done
"$HERE/capture.sh" res://scenes/game/Game.tscn "$OUT" --shots="$LIST" --solo --bot --bot-walk-s=0 --bot-turn=0 --no-save --no-intro --hide-hud "$@"
TILES=(); for n in "${NAMES[@]}"; do [[ -f "$OUT/$n.png" ]] && TILES+=("$OUT/$n.png=$n") || echo "FEHLT: $n"; done
"$PYTHON" "$HERE/compare.py" "$OUT/_alle.png" "${TILES[@]}" --cols="${COLS:-2}"
