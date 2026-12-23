#!/usr/bin/env bash
# Spielt eine Eingabefolge im echten Spiel ab (godot/tools/dev_play.gd), unsichtbar und ohne Ton, und legt Bilder ab.
# Aufruf: tools/test/play.sh <eingabe.txt> <bildordner> [weitere Spielargumente, z. B. --hour=11 --give=wood:8]
# Umgebung: SIZE=BxH (Vorgabe 1280x720), TIMEOUT Sekunden (Vorgabe 180). Nie zwei Laeufe gleichzeitig.
set -euo pipefail
source "$(dirname "$0")/godot_env.sh"
SCRIPT="$(cygpath -m "$(realpath "$1")")"; mkdir -p "$2"; OUT="$(cygpath -m "$(realpath "$2")")"; shift 2
SIZE="${SIZE:-1280x720}"
LOGFILE="$(cygpath -m "$(mktemp)")"
"$PYTHON" "$ROOT/tools/test/hidden_run.py" --timeout="${TIMEOUT:-180}" "$(cygpath -w "$GODOT")" \
  --path "$(cygpath -w "$ROOT/godot")" --log-file "$LOGFILE" --audio-driver Dummy --resolution "$SIZE" \
  -- --solo --no-steam --no-save --settings=user://capture.cfg --play="$SCRIPT" --play-out="$OUT" "$@" \
  || echo "Godot endete mit Code $?"
grep -E "PLAY|ERROR|SCRIPT|\[Bot\]|\[Bau\]|\[Sammeln\]|\[Reparatur\]|\[Auftrag\]|\[Funk\]|\[Admin\]" "$LOGFILE" | cut -c1-220 || true
echo "Log: $LOGFILE"
