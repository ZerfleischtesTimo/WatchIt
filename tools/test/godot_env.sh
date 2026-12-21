#!/usr/bin/env bash
# Gemeinsame Einstellungen fuer Test- und Build-Skripte. Wird per 'source' eingebunden.
# GODOT = Pfad zur Godot 4.8 .NET Konsolen-Binary. Ueberschreibbar per Umgebungsvariable.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [[ -z "${GODOT:-}" ]]; then
  for c in \
    "$HOME/Desktop/Godot App/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe" \
    "$(command -v godot 2>/dev/null || true)"; do
    if [[ -n "$c" && -x "$c" ]]; then GODOT="$c"; break; fi
  done
fi
if [[ -z "${GODOT:-}" ]]; then echo "Godot 4.8 .NET nicht gefunden. GODOT=<pfad> setzen." >&2; exit 2; fi
PYTHON="$(command -v python3 2>/dev/null || command -v python)"
# Windows-Store-Platzhalter 'python3' meiden
if ! "$PYTHON" -c "" 2>/dev/null; then PYTHON="$(command -v python)"; fi
export ROOT GODOT PYTHON
