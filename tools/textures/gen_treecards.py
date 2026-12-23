"""Setzt die Fernbilder der Tannen (render_treecards.py: card_0..3.png) zu trees_{albedo,normal}.png zusammen, traegt den Mittelwert in
foliage.json und die Mittelfarben als TreeCard und TreeCardBirch in data/palette.json ein. Aufruf: python tools/textures/gen_treecards.py <Ordner>"""
import json, re, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
ROOT = Path(__file__).resolve().parents[2]; TEX = ROOT / "godot/assets/textures/surf"; C = 1024; at = Image.new("RGBA", (2 * C, 2 * C), (0, 0, 0, 0))
for i in range(4): at.paste(Image.open(Path(sys.argv[1]) / f"card_{i}.png").convert("RGBA"), (i % 2 * C, i // 2 * C))
a = np.asarray(at).astype(np.float32) / 255; al = a[..., 3:]; lin = np.where(a[..., :3] <= .04045, a[..., :3] / 12.92, ((a[..., :3] + .055) / 1.055) ** 2.4)
# Tannen (Felder 0..2) und Birke (Feld 3) je um den eigenen Mittelwert, sonst wird die helle Birke beschnitten
birch = np.zeros(al.shape[:2], bool); birch[C:, C:] = True; avg = lambda m: (lin[m] * al[m]).sum(0) / al[m].sum(); means = {"TreeCard": avg(~birch), "TreeCardBirch": avg(birch)}
mean = np.where(birch[..., None], means["TreeCardBirch"], means["TreeCard"])
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, None) ** (1 / 2.4) - .055)
n = np.clip(lin / mean * .42, 0, 1) ; rgb = srgb(n)                              # neutral um 0.42, die Farbe steckt im Material
acc = rgb * al; w = al.copy(); fill = np.full_like(rgb, srgb(np.array(.42)))
for r in (81, 27, 9, 3):
    b = np.stack([np.asarray(Image.fromarray((ch * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(r))).astype(np.float32) / 255 for ch in np.moveaxis(np.concatenate([acc, w], -1), -1, 0)], -1); fill = np.where(b[..., 3:] > .03, np.clip(b[..., :3] / np.maximum(b[..., 3:], .03), 0, 1), fill)
out = np.concatenate([np.where(al > .5, rgb, fill), al], -1); Image.fromarray((out * 255 + .5).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS).save(TEX / "trees_albedo.png"); Image.new("RGB", (64, 64), (128, 128, 255)).save(TEX / "trees_normal.png")
m = (np.clip(n, 0, 1) * al).sum((0, 1)) / al.sum(); f = json.loads((TEX / "foliage.json").read_text()); f["trees"] = {"mean": [round(float(x), 4) for x in m]}; (TEX / "foliage.json").write_text(json.dumps(f, indent=1) + "\n", encoding="utf-8", newline="\n")
p = ROOT / "data/palette.json"; s = p.read_text(encoding="utf-8")
for key, v in means.items():
    if f'"{key}"' not in s: sys.exit(f"FEHLER: Farbe {key} fehlt in data/palette.json")
    hexc = "#" + "".join("%02X" % round(float(x) * 255) for x in srgb(v)); s = re.sub(r'("' + key + r'":\s*\{[^}]*?"hex":\s*")#[0-9A-Fa-f]{6}', r"\g<1>" + hexc, s); print("TREECARDS", key, hexc)
p.write_text(s, encoding="utf-8", newline="\n"); print("TREECARDS OK", m)
