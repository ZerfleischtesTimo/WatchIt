#!/usr/bin/env python3
"""Ufer des Weihers in splat_core.png begruenen.

Der Weiher wurde nach dem Erzeugen der Karte eingetieft; die Bodenart-Textur stammt von davor und zeigt an der
steilen Boeschung Fels (grau) und Erde (orange) als einzelne Dreiecke. Dieses Skript setzt die Bodenart in einer
Ellipse um den Weiher (tuning.pond.center_xz / size_m plus Rand) auf Gras, mit weichem Auslauf. Die Karte selbst
(gen_map_source.py, «komplett fix») bleibt unangetastet. Nur einmal ausfuehren: im weichen Auslauf verschiebt jeder Lauf den Rand etwas weiter (am 22.12.2026 gelaufen).

  python tools/world/patch_splat_pond.py [--check]
  python tools/world/patch_splat_pond.py --road [--check]     nur den Weg wieder eintragen (beliebig oft)

Der gruene Rand reicht bis ueber den Weg. Dort fehlte darum bis zum 23.12.2026 die Erde in der Bodenart, und Streuung und Gras
wuchsen auf der Fahrbahn. Der Weg (map.json) wird jetzt nach dem Begruenen wieder eingetragen, mit demselben Querschnitt wie ueberall.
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
ROAD_G = 127.0        # Anteil Erde in der Fahrbahn, wie auf dem uebrigen Weg
ROAD_M = (1.6, 5.0)   # bis hier voll, ab hier keine Erde mehr (Abstand zur Wegmitte)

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
out = img if "--road" in sys.argv else img * (1 - mask) + grass * mask

road = np.array(json.loads((ROOT / "godot/assets/map/map.json").read_text(encoding="utf-8"))["road"])[:, [0, 2]]
road = road[np.hypot(road[:, 0] - cx, road[:, 1] - cz) < 60]
away = np.full(X.shape, 99.0)
for x, z in road: away = np.minimum(away, np.hypot(X - x, Z - z))
want = ROAD_G * np.clip((ROAD_M[1] - away) / (ROAD_M[1] - ROAD_M[0]), 0, 1)
lack = (want > out[..., 1]) & (d < 3)                                                     # nur im Umkreis des Weihers
rest = np.where(lack, (255 - want) / np.maximum(out[..., [0, 2, 3]].sum(-1), 1), 1)       # die uebrigen Arten teilen sich, was bleibt
out = np.where(lack[..., None], np.stack([out[..., 0] * rest, want, out[..., 2] * rest, out[..., 3] * rest], -1), out)

changed = int((np.abs(out - img).max(-1) > 0.5).sum())
print(f"Weiher bei ({cx}, {cz}), Ellipse {2*a:.0f} x {2*b:.0f} m, Weg auf {int(lack.sum())} Pixeln: {changed} Pixel geaendert")
if "--check" not in sys.argv and changed:
    Image.fromarray(out.round().astype(np.uint8), "RGBA").save(PNG)
