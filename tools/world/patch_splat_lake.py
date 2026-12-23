#!/usr/bin/env python3
"""Uferwiese am Ostrand der Kernkarte: Bodenart in tuning.json -> far_land.core_meadow auf Gras, ausgefranster Rand.

Dazu gehoert bake_world.gd -- --core-meadow (nimmt dort die Tannen heraus, damit man vom Turm aus den See sieht).
Mehrfach ausfuehren schadet nicht.   python tools/world/patch_splat_lake.py [--check]
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shape_far import vnoise

ROOT = Path(__file__).resolve().parents[2]
PNG = ROOT / "godot/assets/map/splat_core.png"
HALF = 320.0          # wie gen_map_source.py

x, z, rx, rz = json.loads((ROOT / "data/tuning.json").read_text(encoding="utf-8"))["far_land"]["core_meadow"]
img = np.asarray(Image.open(PNG).convert("RGBA")).astype(np.float32)
lin = np.linspace(-HALF, HALF, img.shape[0])
X, Z = np.meshgrid(lin, lin)
d = np.hypot((X - x) / rx, (Z - z) / rz) + (vnoise(X / 17, Z / 17, 8) - 0.5) * 0.35
mask = np.clip((1.02 - d) / 0.10, 0, 1)[..., None]
mask *= 1 - np.clip(img[..., 1:2] / 60, 0, 1)            # der Weg bleibt
out = np.maximum(img * (1 - mask), np.array([255, 0, 0, 0], np.float32) * mask)
changed = int((np.abs(out - img).max(-1) > 2).sum())
print(f"Uferwiese bei ({x}, {z}): {changed} Pixel geaendert")
if "--check" not in sys.argv and changed:
    Image.fromarray(out.round().astype(np.uint8), "RGBA").save(PNG)
