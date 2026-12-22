#!/usr/bin/env python3
"""Ufer des Weihers in splat_core.png begruenen.

Der Weiher wurde nach dem Erzeugen der Karte eingetieft; die Bodenart-Textur stammt von davor und zeigt an der
steilen Boeschung Fels (grau) und Erde (orange) als einzelne Dreiecke. Dieses Skript setzt die Bodenart in einer
Ellipse um den Weiher (tuning.pond.center_xz / size_m plus Rand) auf Gras, mit weichem Auslauf. Die Karte selbst
(gen_map_source.py, «komplett fix») bleibt unangetastet. Nur einmal ausfuehren: im weichen Auslauf verschiebt jeder Lauf den Rand etwas weiter (am 22.12.2026 gelaufen).

  python tools/world/patch_splat_pond.py [--check]
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PNG = ROOT / "godot/assets/map/splat_core.png"
CORE = 640.0          # wie gen_map_source.py
MARGIN_M = 5.0        # Rand um die Wasserflaeche, der noch gruen wird
SOFT_M = 4.0          # Auslauf danach

pond = json.loads((ROOT / "data/tuning.json").read_text(encoding="utf-8"))["pond"]
cx, cz = pond["center_xz"]; sx, sz = pond["size_m"]
img = np.asarray(Image.open(PNG).convert("RGBA")).astype(np.float32)
n = img.shape[0]
lin = np.linspace(-CORE / 2, CORE / 2, n)
X, Z = np.meshgrid(lin, lin)
a, b = sx / 2 + MARGIN_M, sz / 2 + MARGIN_M
d = np.hypot((X - cx) / a, (Z - cz) / b)                 # 1 = Rand der gruenen Ellipse
mask = np.clip(1 - (d - 1) * min(a, b) / SOFT_M, 0, 1)[..., None]
grass = np.array([255, 0, 0, 0], np.float32)
out = img * (1 - mask) + grass * mask
changed = int((np.abs(out - img).max(-1) > 0.5).sum())
print(f"Weiher bei ({cx}, {cz}), Ellipse {2*a:.0f} x {2*b:.0f} m: {changed} Pixel geaendert")
if "--check" not in sys.argv and changed:
    Image.fromarray(out.round().astype(np.uint8), "RGBA").save(PNG)
