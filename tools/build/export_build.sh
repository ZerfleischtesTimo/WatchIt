#!/usr/bin/env bash
# Exportiert einen Build nach builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/ und aktualisiert builds/latest/.
# Nutzung: tools/build/export_build.sh [preset] [--debug]
#   Default-Preset: "Windows Desktop". --debug exportiert einen Debug-Build (Dev-Konsole F1 aktiv).
#   Godot 4.8 .NET wird ueber tools/test/godot_env.sh gefunden (oder GODOT=<pfad> setzen).
# Ablauf: data/*.json + Build-Hash nach godot/data kopieren (nicht im Git) -> Export -> Beipackdateien.
set -euo pipefail
source "$(dirname "$0")/../test/godot_env.sh"
PRESET="Windows Desktop"; MODE="--export-release"; KIND="release"
for a in "$@"; do
  if [[ "$a" == "--debug" ]]; then MODE="--export-debug"; KIND="debug"; else PRESET="$a"; fi
done
VERSION="$("$PYTHON" -c "import json,sys;print(json.load(open(sys.argv[1],encoding='utf-8'))['meta']['version'])" "$ROOT/data/tuning.json")"
HASH="$(git -C "$ROOT" rev-parse --short HEAD)"
if [[ -n "$(git -C "$ROOT" status --porcelain)" ]]; then HASH="${HASH}-dirty"; fi
STAMP="$(date +%Y-%m-%d_%H%M)"
OUT="$ROOT/builds/${STAMP}_v${VERSION}_${HASH}"
mkdir -p "$OUT"

# Daten ins Projekt legen: Im Export liest GameData aus res://data (siehe src/Core/GameData.cs).
PACK="$ROOT/godot/data"
rm -rf "$PACK"; mkdir -p "$PACK"
trap 'rm -rf "$PACK"' EXIT
cp "$ROOT"/data/*.json "$PACK/"
printf '%s' "$HASH" > "$PACK/build_hash.txt"

EXT=".exe"; [[ "$PRESET" == Linux* ]] && EXT=".x86_64"
"$GODOT" --headless --path "$ROOT/godot" "$MODE" "$PRESET" "$OUT/SmokeSpotters$EXT" >"$OUT/export.log" 2>&1 || true
if grep -q -E "^ERROR:|completed with warnings|SCRIPT ERROR" "$OUT/export.log" || [[ ! -f "$OUT/SmokeSpotters$EXT" ]]; then
  grep -E "^ERROR:|WARNING:|SCRIPT ERROR" "$OUT/export.log" | sort -u | head -20 >&2
  mv "$OUT" "$OUT.FEHLGESCHLAGEN"
  echo "Export fehlgeschlagen, Log: $OUT.FEHLGESCHLAGEN/export.log" >&2; exit 1
fi
rm -f "$OUT/export.log"

echo "480" > "$OUT/steam_appid.txt"
cat > "$OUT/BUILD_INFO.txt" <<INFO
game=smsp
version=$VERSION
commit=$HASH
build=$VERSION+$HASH
kind=$KIND
built=$(date -Iseconds)
godot=$("$GODOT" --version 2>/dev/null || echo unknown)
preset=$PRESET
INFO
rm -rf "$ROOT/builds/latest" && cp -r "$OUT" "$ROOT/builds/latest"
echo "Build: $OUT"
