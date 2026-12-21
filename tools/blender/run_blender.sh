#!/usr/bin/env bash
# Startet ein Blender-Python-Skript im Hintergrund, ohne dass der Benutzer ein Fenster sieht.
# Windows: schreibt eine .bat (cd /d ins Repo, blender.exe --background --python <skript> -- args > log 2>&1) in einen
# Temp-Ordner, startet sie ueber tools/test/hidden_run.py auf dem unsichtbaren Desktop, gibt danach das Log aus und
# reicht den Exit-Code durch. Andere Systeme: Blender direkt mit --background (oeffnet dort kein Fenster).
#
# Aufruf:   tools/blender/run_blender.sh <skript.py> [argumente fuer das Skript...]
# Beispiel: tools/blender/run_blender.sh tools/blender/validate_models.py --no-turntable
# Umgebung: BLENDER          Pfad zu blender(.exe), Vorgabe siehe unten
#           BLENDER_TIMEOUT  Sekunden bis zum Abbruch (Vorgabe 900)
#           BLENDER_LOG      Log-Datei (Vorgabe: im Temp-Ordner; der Pfad steht in der letzten Zeile)
# Exit-Code: der von Blender. Ein Python-Fehler im Skript ergibt 1 (--python-exit-code), sys.exit(n) ergibt n.
#            124 = Zeitueberschreitung, 3 = unsichtbarer Desktop nicht anlegbar (nichts gestartet), 2 = Start fehlgeschlagen.
# Argumente duerfen keine doppelten Anfuehrungszeichen enthalten (Grenze der .bat).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BLENDER="${BLENDER:-C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe}"
TIMEOUT="${BLENDER_TIMEOUT:-900}"

if [[ $# -lt 1 ]]; then sed -n '2,14p' "${BASH_SOURCE[0]}" >&2; exit 64; fi
SCRIPT="$1"; shift
if [[ ! -f "$SCRIPT" && -f "$ROOT/$SCRIPT" ]]; then SCRIPT="$ROOT/$SCRIPT"; fi
if [[ ! -f "$SCRIPT" ]]; then echo "Skript nicht gefunden: $SCRIPT" >&2; exit 66; fi

PYTHON="$(command -v python3 2>/dev/null || command -v python)"
if ! "$PYTHON" -c "" 2>/dev/null; then PYTHON="$(command -v python)"; fi   # Windows-Store-Platzhalter 'python3' meiden

if ! command -v cygpath >/dev/null 2>&1; then
  # Kein Windows: --background oeffnet kein Fenster, hidden_run.py gibt es dort nicht.
  cd "$ROOT"
  exec "${BLENDER_BIN:-${BLENDER##*\\}}" --background --python-exit-code 1 --python "$SCRIPT" -- "$@"
fi

if [[ ! -f "$(cygpath -u "$BLENDER")" ]]; then echo "Blender nicht gefunden: $BLENDER (BLENDER=<pfad> setzen)" >&2; exit 2; fi
WORK="$(mktemp -d)"
BAT="$WORK/run_blender.bat"
LOG="${BLENDER_LOG:-$WORK/blender.log}"
ARGS=""
for a in "$@"; do
  if [[ "$a" == *'"'* ]]; then echo "Argument mit Anfuehrungszeichen geht nicht durch die .bat: $a" >&2; exit 64; fi
  ARGS+=" \"${a//%/%%}\""
done
{
  printf '@echo off\r\n'
  printf 'chcp 65001 >nul\r\n'
  printf 'cd /d "%s"\r\n' "$(cygpath -w "$ROOT")"
  printf '"%s" --background --python-exit-code 1 --python "%s" --%s > "%s" 2>&1\r\n' \
    "$(cygpath -w "$BLENDER")" "$(cygpath -w "$SCRIPT")" "$ARGS" "$(cygpath -w "$LOG")"
  printf 'exit /b %%ERRORLEVEL%%\r\n'
} > "$BAT"

CODE=0
# MSYS_NO_PATHCONV: sonst macht Git Bash aus "/c" einen Laufwerkspfad.
MSYS_NO_PATHCONV=1 "$PYTHON" "$(cygpath -w "$ROOT/tools/test/hidden_run.py")" --timeout="$TIMEOUT" \
  cmd.exe /d /c "$(cygpath -w "$BAT")" || CODE=$?
if [[ -f "$LOG" ]]; then cat "$LOG"; else echo "Kein Log entstanden: $LOG" >&2; fi
case "$CODE" in
  124) echo "run_blender: Zeitueberschreitung nach ${TIMEOUT} s (BLENDER_TIMEOUT erhoehen)" >&2 ;;
  3)   echo "run_blender: unsichtbarer Desktop nicht anlegbar, nichts gestartet" >&2 ;;
esac
echo "run_blender: Exit-Code $CODE, Log: $(cygpath -m "$LOG")"
exit "$CODE"
