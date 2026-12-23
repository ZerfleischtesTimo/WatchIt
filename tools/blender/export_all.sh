#!/usr/bin/env bash
# Exportiert alle Modelle neu: mehrere Blender-Laeufe gleichzeitig (unsichtbar, JOBS=3), jede Familie in eigene Dateien.
# Aufruf: tools/blender/export_all.sh [familie ...]   z. B. export_all.sh props build   (ohne Angabe: alle)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; export HERE; export LOGS="$(mktemp -d)"
ALL=(godot_assets build roof cozy yard garden tools trees pond lake birds wildlife character vehicle)
[[ $# -gt 0 ]] && ALL=("$@")
printf '%s\n' "${ALL[@]}" | xargs -P "${JOBS:-3}" -I{} bash -c 't=$SECONDS; if bash "$HERE/run_blender.sh" "$HERE/export_{}.py" >"$LOGS/{}.log" 2>&1; then echo "OK      {} ($((SECONDS-t)) s)"; else echo "FEHLER  {} ($((SECONDS-t)) s)"; grep -E "Error|FEHLER|Traceback" "$LOGS/{}.log" | tail -6; fi'
echo "Logs: $LOGS"
