#!/usr/bin/env bash
# Bildfolge fuer Zeitraffer oder Kamerafahrt: ruft tools/test/capture.sh je Bild einmal auf (unsichtbarer Desktop,
# kein Fenster), schreibt nummerierte PNGs in einen Ordner und baut daraus mit ffmpeg ein MP4, falls ffmpeg da ist.
# Jedes Bild ist ein eigener Godot-Start (rund 10-20 s). 33 Bilder dauern also etliche Minuten. Nie parallel zu
# anderen Godot-Laeufen (Tests, Export, andere Aufnahmen) starten.
#
# Aufruf: tools/test/capture_series.sh <ausgabe-ordner> [optionen] [-- weitere Argumente fuer capture.sh / das Spiel]
#
# Was sich von Bild zu Bild aendert (mindestens eines davon):
#   --hours=VON:BIS:SCHRITT   Tagesablauf, z. B. 6:22:0.5 (33 Bilder, 06:00 bis 22:00). BIS < VON laeuft ueber Mitternacht.
#   --tp="x,y,z,gier;x,y,z,gier;..."   Liste von Standorten der Figur (Grad), mit ; getrennt
#   --tp-file=<datei>         dasselbe, eine Position pro Zeile (Leerzeilen und #-Zeilen werden uebersprungen)
#   --tp-from=x,y,z,gier --tp-to=x,y,z,gier --steps=N   gerade Fahrt in N Bildern (Gier wird mit interpoliert)
# Fest fuer alle Bilder:
#   --cam=<Name>              Kamera aus der Szene (z. B. Cam_Balcony_View). Ohne --cam: Blick der Figur (mit --tp).
#   --hour=H                  Uhrzeit, wenn --hours fehlt (Vorgabe 19)
#   --scene=<res://...>       Vorgabe res://scenes/game/Game.tscn
#   --frames=N                Bilder abwarten vor dem Speichern (Vorgabe 60)
#   --size=BxH | --portrait   Bildgroesse (Vorgabe 1280x720; --portrait = 1080x1920 fuer Shorts)
#   --hide-hud                HUD ausblenden (fuer Videos fast immer sinnvoll)
# Ausgabe:
#   --name=<praefix>          Dateien <praefix>_0001.png ... (Vorgabe frame)
#   --fps=N                   Bilder pro Sekunde im Video (Vorgabe 12)
#   --mp4=<datei>             Vorgabe <ausgabe-ordner>/<praefix>.mp4
#   --no-video                nur Bilder
#   --resume                  vorhandene Bilder nicht neu aufnehmen (nach einem Abbruch)
#   --dry-run                 nichts starten, nur die Befehle ausgeben
# Eine Liste mit einem Eintrag gilt fuer alle Bilder (z. B. --hours=6:22:0.5 mit einem einzelnen --tp). Zwei Listen
# muessen gleich lang sein und laufen dann gemeinsam (Fahrt waehrend des Tagesablaufs).
#
# Beispiele:
#   tools/test/capture_series.sh "$OUT/tag" --hours=6:22:0.5 --cam=Cam_Balcony_View --hide-hud
#   tools/test/capture_series.sh "$OUT/fahrt" --tp-from=-20,32.3,20,-45 --tp-to=-6,32.3,8,-45 --steps=48 --hour=19 --portrait --hide-hud --fps=24
# Exit-Code: 0 = alle Bilder da (Video gebaut oder Hinweis ausgegeben), 1 = ein Bild fehlt auch nach dem zweiten Versuch,
#            64 = Aufruffehler.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() { sed -n '2,36p' "${BASH_SOURCE[0]}" >&2; exit 64; }
fail() { echo "capture_series: $*" >&2; exit 64; }

[[ $# -ge 1 && "$1" != --* ]] || usage
OUTDIR="$1"; shift
HOURS=""; TP_LIST=""; TP_FILE=""; TP_FROM=""; TP_TO=""; STEPS=""
CAM=""; HOUR="19"; SCENE="res://scenes/game/Game.tscn"; FRAMES="60"; SIZE_ARG=""; PORTRAIT=0; HIDE_HUD=0
NAME="frame"; FPS="12"; MP4=""; NO_VIDEO=0; RESUME=0; DRY=0
EXTRA=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --hours=*)   HOURS="${1#*=}" ;;
    --tp=*)      TP_LIST="${1#*=}" ;;
    --tp-file=*) TP_FILE="${1#*=}" ;;
    --tp-from=*) TP_FROM="${1#*=}" ;;
    --tp-to=*)   TP_TO="${1#*=}" ;;
    --steps=*)   STEPS="${1#*=}" ;;
    --cam=*)     CAM="${1#*=}" ;;
    --hour=*)    HOUR="${1#*=}" ;;
    --scene=*)   SCENE="${1#*=}" ;;
    --frames=*)  FRAMES="${1#*=}" ;;
    --size=*)    SIZE_ARG="${1#*=}" ;;
    --portrait)  PORTRAIT=1 ;;
    --hide-hud)  HIDE_HUD=1 ;;
    --name=*)    NAME="${1#*=}" ;;
    --fps=*)     FPS="${1#*=}" ;;
    --mp4=*)     MP4="${1#*=}" ;;
    --no-video)  NO_VIDEO=1 ;;
    --resume)    RESUME=1 ;;
    --dry-run)   DRY=1 ;;
    --)          shift; EXTRA=("$@"); break ;;
    -h|--help)   usage ;;
    *)           fail "unbekannte Option: $1 (weitere Argumente fuer das Spiel nach --)" ;;
  esac
  shift
done

# ---- Listen aufbauen
HOUR_ARR=()
if [[ -n "$HOURS" ]]; then
  IFS=: read -r H_FROM H_TO H_STEP <<<"$HOURS"
  [[ -n "${H_FROM:-}" && -n "${H_TO:-}" && -n "${H_STEP:-}" ]] || fail "--hours braucht VON:BIS:SCHRITT, z. B. 6:22:0.5"
  mapfile -t HOUR_ARR < <(awk -v a="$H_FROM" -v b="$H_TO" -v s="$H_STEP" 'BEGIN {
    if (s <= 0) exit 1
    if (b < a) b += 24                       # ueber Mitternacht
    n = int((b - a) / s + 1e-6)
    for (i = 0; i <= n; i++) { h = a + i * s; while (h >= 24) h -= 24; printf "%g\n", h }
  }') || fail "--hours: SCHRITT muss groesser als 0 sein"
  [[ ${#HOUR_ARR[@]} -ge 1 ]] || fail "--hours ergibt keine Bilder: $HOURS"
fi

TP_ARR=()
TP_SOURCES=0
[[ -n "$TP_LIST" ]] && TP_SOURCES=$((TP_SOURCES + 1))
[[ -n "$TP_FILE" ]] && TP_SOURCES=$((TP_SOURCES + 1))
[[ -n "$TP_FROM$TP_TO" ]] && TP_SOURCES=$((TP_SOURCES + 1))
[[ $TP_SOURCES -le 1 ]] || fail "nur eine von --tp, --tp-file, --tp-from/--tp-to"
if [[ -n "$TP_LIST" ]]; then
  IFS=';' read -r -a TP_ARR <<<"$TP_LIST"
elif [[ -n "$TP_FILE" ]]; then
  [[ -f "$TP_FILE" ]] || fail "--tp-file nicht gefunden: $TP_FILE"
  mapfile -t TP_ARR < <(tr -d '\r' <"$TP_FILE" | sed -e 's/[[:space:]]//g' -e '/^#/d' -e '/^$/d')
elif [[ -n "$TP_FROM$TP_TO" ]]; then
  [[ -n "$TP_FROM" && -n "$TP_TO" && -n "$STEPS" ]] || fail "--tp-from, --tp-to und --steps gehoeren zusammen"
  mapfile -t TP_ARR < <(awk -v a="$TP_FROM" -v b="$TP_TO" -v n="$STEPS" 'BEGIN {
    na = split(a, A, ","); nb = split(b, B, ",")
    if (na != nb || na < 3 || na > 4 || n < 2) exit 1
    for (i = 0; i < n; i++) {
      t = i / (n - 1); line = ""
      for (k = 1; k <= na; k++) line = line (k > 1 ? "," : "") sprintf("%.3f", A[k] + (B[k] - A[k]) * t)
      print line
    }
  }') || fail "--tp-from/--tp-to: je 3 oder 4 Zahlen (x,y,z[,gier]), --steps mindestens 2"
fi
for tp in ${TP_ARR[@]+"${TP_ARR[@]}"}; do
  [[ "$tp" =~ ^-?[0-9.]+(,-?[0-9.]+){2,3}$ ]] || fail "Position unlesbar: '$tp' (erwartet x,y,z[,gier])"
done

NH=${#HOUR_ARR[@]}; NT=${#TP_ARR[@]}
[[ $NH -gt 0 || $NT -gt 0 ]] || fail "nichts aendert sich: --hours oder eine --tp-Liste angeben"
COUNT=$(( NH > NT ? NH : NT ))
if [[ $NH -gt 1 && $NT -gt 1 && $NH -ne $NT ]]; then
  fail "--hours ergibt $NH Bilder, die Positionen $NT: gleich lang machen oder eine Liste auf einen Eintrag kuerzen"
fi
[[ $NT -gt 0 || -n "$CAM" ]] || echo "capture_series: Hinweis: weder --cam noch --tp, das Bild zeigt den Blick der Figur am Startpunkt." >&2
[[ "$FPS" =~ ^[0-9]+$ && "$FPS" -gt 0 ]] || fail "--fps muss eine ganze Zahl groesser 0 sein"
[[ "$NAME" =~ ^[A-Za-z0-9_-]+$ ]] || fail "--name nur aus Buchstaben, Ziffern, _ und -"
# Windows: Godot und ffmpeg bekommen Pfade der Form C:/... (Git Bash wandelt /c/... in --out=... nicht verlaesslich um).
if command -v cygpath >/dev/null 2>&1; then
  OUTDIR="$(cygpath -m "$OUTDIR")"
  [[ -z "$MP4" ]] || MP4="$(cygpath -m "$MP4")"
fi
OUTDIR="${OUTDIR%/}"
[[ -n "$MP4" ]] || MP4="$OUTDIR/$NAME.mp4"

FIXED=(--frames="$FRAMES" --solo --bot --bot-walk-s=0)
[[ -n "$CAM" ]] && FIXED+=(--cam="$CAM")
[[ -n "$SIZE_ARG" ]] && FIXED+=(--size="$SIZE_ARG")
[[ $PORTRAIT -eq 1 ]] && FIXED+=(--portrait)
[[ $HIDE_HUD -eq 1 ]] && FIXED+=(--hide-hud)

show() { printf '%q ' "$@"; echo; }

echo "capture_series: $COUNT Bilder nach $OUTDIR (${NAME}_0001.png ...)"
[[ $DRY -eq 1 ]] || mkdir -p "$OUTDIR"

MISSING=0
for ((i = 0; i < COUNT; i++)); do
  if [[ $NH -eq 0 ]]; then h="$HOUR"; elif [[ $NH -eq 1 ]]; then h="${HOUR_ARR[0]}"; else h="${HOUR_ARR[$i]}"; fi
  tp=""
  if [[ $NT -eq 1 ]]; then tp="${TP_ARR[0]}"; elif [[ $NT -gt 1 ]]; then tp="${TP_ARR[$i]}"; fi
  png="$OUTDIR/$(printf '%s_%04d.png' "$NAME" $((i + 1)))"
  CMD=("$HERE/capture.sh" "$SCENE" "$png" "${FIXED[@]}" --hour="$h")
  [[ -n "$tp" ]] && CMD+=(--tp="$tp")
  [[ ${#EXTRA[@]} -gt 0 ]] && CMD+=("${EXTRA[@]}")
  if [[ $DRY -eq 1 ]]; then show "${CMD[@]}"; continue; fi
  if [[ $RESUME -eq 1 && -s "$png" ]]; then echo "[$((i + 1))/$COUNT] vorhanden: $png"; continue; fi
  rm -f "$png"
  for attempt in 1 2; do
    note=""; [[ $attempt -eq 2 ]] && note=" (zweiter Versuch)"
    echo "[$((i + 1))/$COUNT] Stunde $h${tp:+, Position $tp}$note"
    "${CMD[@]}" || true
    [[ -s "$png" ]] && break
  done
  if [[ ! -s "$png" ]]; then echo "capture_series: Bild fehlt auch nach dem zweiten Versuch: $png" >&2; MISSING=1; break; fi
done
if [[ $MISSING -eq 1 ]]; then
  echo "capture_series: abgebrochen. Nach der Ursache sehen und mit --resume fortsetzen." >&2
  exit 1
fi

# ---- Video
# pad: H.264 mit yuv420p braucht gerade Kantenlaengen.
FF=(ffmpeg -y -loglevel error -framerate "$FPS" -start_number 1 -i "$OUTDIR/${NAME}_%04d.png" -vf "pad=ceil(iw/2)*2:ceil(ih/2)*2"
    -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart "$MP4")
if [[ $NO_VIDEO -eq 1 ]]; then
  echo "capture_series: fertig, $COUNT Bilder (ohne Video)."
elif [[ $DRY -eq 1 ]]; then
  if command -v ffmpeg >/dev/null 2>&1; then echo "# danach (ffmpeg gefunden):"; else echo "# ffmpeg fehlt; spaeter von Hand:"; fi
  show "${FF[@]}"
elif command -v ffmpeg >/dev/null 2>&1; then
  "${FF[@]}"
  echo "capture_series: fertig, $COUNT Bilder, Video: $MP4 (${FPS} Bilder/s, $(awk -v c="$COUNT" -v f="$FPS" 'BEGIN { printf "%.1f", c / f }') s)"
else
  echo "capture_series: fertig, $COUNT Bilder. ffmpeg ist nicht installiert (nichts wird installiert). Video spaeter bauen mit:"
  show "${FF[@]}"
fi
