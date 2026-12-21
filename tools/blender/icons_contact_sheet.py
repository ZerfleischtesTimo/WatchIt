"""Kontaktbogen aller HUD-Icons auf dem Slot-Braun, je Kennung gross (128 px) und in Spielgroesse (48 px).
Aufruf (System-Python mit Pillow, kein Blender): python tools/blender/icons_contact_sheet.py [--out=pfad.png] [--pages=ordner]
Liest art/review/icons_manifest.json (schreibt tools/blender/render_icons.py) und godot/assets/icons/<id>.png.
Rahmenfarbe der Beschriftung: weiss = Modell, gelb = Stellvertreter, blau = Alias, rot = Rueckfall/fehlt.
--pages schreibt zusaetzlich Teilbilder mit je 4 Reihen (zum genauen Ansehen)."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
opt = lambda k, d=None: next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith(f"--{k}=")), d)
CFG = json.loads((Path(__file__).with_name("icon_map.json")).read_text(encoding="utf-8"))["sheet"]
ICONS = ROOT / "godot" / "assets" / "icons"
manifest = json.loads((ROOT / "art" / "review" / "icons_manifest.json").read_text(encoding="utf-8"))
out = ROOT / opt("out", CFG["out"])
BIG, SMALL, COLS, PAD, LABEL = 128, CFG["small_px"], CFG["columns"], 8, 26
CW, CH = BIG + SMALL + PAD * 3, BIG + LABEL + PAD * 2
rows = -(-len(manifest) // COLS)
bg = tuple(int(CFG["bg_hex"].lstrip("#")[k:k + 2], 16) for k in (0, 2, 4))
sheet = Image.new("RGB", (CW * COLS, CH * rows), bg); draw = ImageDraw.Draw(sheet)
try: font = ImageFont.truetype("arial.ttf", 11)
except OSError: font = ImageFont.load_default()
slot = tuple(max(0, c - 18) for c in bg)
for n, e in enumerate(manifest):
    x, y = (n % COLS) * CW + PAD, (n // COLS) * CH + PAD
    path = ICONS / f"{e['id']}.png"
    colour = (235, 90, 80) if e["fallback"] or not path.exists() else (120, 170, 235) if e["alias_of"] else (235, 200, 90) if e["kind"] == "proxy" else (235, 235, 235)
    draw.rectangle([x + BIG + PAD - 4, y + BIG - SMALL - 8, x + BIG + PAD + SMALL + 3, y + BIG - 1], fill=slot)
    if path.exists():
        im = Image.open(path).convert("RGBA")
        sheet.paste(im, (x, y), im)
        sm = im.resize((SMALL, SMALL), Image.LANCZOS); sheet.paste(sm, (x + BIG + PAD, y + BIG - SMALL - 4), sm)
    draw.text((x, y + BIG + 2), e["id"], fill=colour, font=font)
    draw.text((x, y + BIG + 14), e["group"] + (" > " + e["alias_of"] if e["alias_of"] else ""), fill=(150, 135, 120), font=font)
out.parent.mkdir(parents=True, exist_ok=True); sheet.save(out)
print(f"KONTAKTBOGEN {out.relative_to(ROOT).as_posix()} {sheet.size[0]}x{sheet.size[1]} {len(manifest)} Icons")
pages = opt("pages")
if pages:
    Path(pages).mkdir(parents=True, exist_ok=True); per = 4
    for p in range(-(-rows // per)):
        for half, (x0, x1) in enumerate(((0, CW * COLS // 2), (CW * COLS // 2, CW * COLS))):
            sheet.crop((x0, p * per * CH, x1, min((p + 1) * per * CH, sheet.size[1]))).save(Path(pages) / f"page_{p}_{half}.png")
