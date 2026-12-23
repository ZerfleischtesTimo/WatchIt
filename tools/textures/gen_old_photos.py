"""Alte Farbabzuege fuer die Bilderrahmen: Aufnahmen aus dem Spiel, ausgeblichen wie ein Foto aus den Siebzigern.
Zuerst die Blicke aufnehmen: SIZE=1600x1200 bash tools/test/shots.sh tools/textures/old_photos.txt <ordner> --unlock-all
Dann:                        python tools/textures/gen_old_photos.py <ordner>
Schreibt godot/assets/textures/photos/old_<n>.jpg (Groesse aus tuning.json -> photo), eingetragen in photo.old."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
photo = json.loads((ROOT / "data/tuning.json").read_text(encoding="utf-8"))["photo"]
size = (photo["width_px"], photo["height_px"])
names = [l.split(":")[0] for l in (Path(__file__).parent / "old_photos.txt").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
out = ROOT / "godot/assets/textures/photos"
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(1974)
for n, name in enumerate(names, 1):
    img = Image.open(Path(sys.argv[1]) / f"{name}.png").convert("RGB").resize(size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
    x = np.asarray(img, float) / 255
    grey = x @ [0.3, 0.59, 0.11]
    x = grey[..., None] + (x - grey[..., None]) * 0.62                          # Farben ausgeblichen
    x = x * [0.80, 0.74, 0.62] + [0.15, 0.115, 0.085]                          # Schwarz angehoben, Blau verloren, warmer Stich
    h, w = grey.shape
    yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
    x *= (1 - 0.20 * np.clip(xx ** 2 + yy ** 2 - 0.35, 0, 1))[..., None]       # Linse dunkelt zu den Ecken ab
    x += rng.normal(0, 0.016, (h, w, 1))                                        # Korn
    Image.fromarray((np.clip(x, 0, 1) * 255).astype("uint8")).save(out / f"old_{n}.jpg", quality=88)
    print(f"old_{n}.jpg <- {name}")
