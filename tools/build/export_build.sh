#!/usr/bin/env bash
# Exportiert einen Build nach builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/ und aktualisiert builds/latest/.
# Nutzung: tools/build/export_build.sh [preset]   (Default-Preset: "Windows Desktop"; Godot 4.8 .NET im PATH als 'godot')
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PRESET="${1:-Windows Desktop}"
VERSION="$(python3 -c "import json;print(json.load(open('$ROOT/data/tuning.json'))['meta']['version'])")"
HASH="$(git -C "$ROOT" rev-parse --short HEAD)"
STAMP="$(date +%Y-%m-%d_%H%M)"
OUT="$ROOT/builds/${STAMP}_v${VERSION}_${HASH}"
mkdir -p "$OUT"
GODOT="${GODOT:-godot}"
EXT=".exe"; [[ "$PRESET" == Linux* ]] && EXT=".x86_64"
"$GODOT" --headless --path "$ROOT/godot" --export-release "$PRESET" "$OUT/SmokeSpotters$EXT"
echo "480" > "$OUT/steam_appid.txt"
cat > "$OUT/BUILD_INFO.txt" <<INFO
game=smsp
version=$VERSION
commit=$HASH
built=$(date -Iseconds)
godot=$("$GODOT" --version 2>/dev/null || echo unknown)
preset=$PRESET
INFO
rm -rf "$ROOT/builds/latest" && cp -r "$OUT" "$ROOT/builds/latest"
echo "Build: $OUT"
