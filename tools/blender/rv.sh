#!/usr/bin/env bash
# Pruefbilder fuer die Modell-Durchsicht: rendert die genannten Modelle (render_review.py) und setzt die zwei Ansichten
# je Modell zu einem Bogen zusammen (tools/test/compare.py).
# Aufruf: tools/blender/rv.sh <tag> <Bogenname> <Modell> [<Modell> ...]     Ausgabe: art/review/<REVIEW_DIR>/Bogen_<tag>_<Bogenname>.png
# Umgebung: REVIEW_DIR (Unterordner von art/review, Vorgabe 2026-12-21), REVIEW_RES (Vorgabe 640), REVIEW_FLOOR=min (Grund an
# die Unterkante legen: Handwerkzeuge mit Pivot am Griff, haengende Lampe).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DIR="art/review/${REVIEW_DIR:-2026-12-21}"; TAG="$1"; SHEET="$2"; shift 2
LIST="$(IFS=,; echo "$*")"
bash "$ROOT/tools/blender/run_blender.sh" "$ROOT/tools/blender/render_review.py" "--out=$DIR" "--tag=$TAG" "--models=$LIST" "--res=${REVIEW_RES:-640}" "--floor=${REVIEW_FLOOR:-}" \
  | grep -E "^REVIEW|Error|Traceback|run_blender" || true
cd "$ROOT/$DIR"; ARGS=()
for n in "$@"; do ARGS+=("${n}_${TAG}_a.png=$n a" "${n}_${TAG}_b.png=$n b"); done
python "$ROOT/tools/test/compare.py" "Bogen_${TAG}_${SHEET}.png" "${ARGS[@]}" --cols=4 --tile=480x480 >/dev/null
echo "$DIR/Bogen_${TAG}_${SHEET}.png"
