#!/usr/bin/env python3
"""UI-Stilprobe 'Ranger-Logbuch': Hauptmenue ueber dem Szenen-Render, Funkprotokoll mit Stempel, HUD-Uhr, Kompassband, Font-Muster.
Aufruf: python3 tools/ui/ui_style_sample.py  -> art/ui/ui_style_sample.png"""
import json, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
UI = json.loads((ROOT / "data/palette.json").read_text(encoding="utf-8"))["ui"]
F = ROOT / "assets/fonts"
def font(n, s):
    f = ImageFont.truetype(str(F / n), s)
    if "Caveat" in n:
        try: f.set_variation_by_axes([600])
        except Exception: pass
    return f
TITLE = lambda s: font("AlfaSlabOne-Regular.ttf", s)
MONO = lambda s: font("CourierPrime-Regular.ttf", s)
MONOB = lambda s: font("CourierPrime-Bold.ttf", s)
HAND = lambda s: font("Caveat-Variable.ttf", s)
def C(k, a=255):
    h = UI[k].lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)

W, H = 1600, 900
rng = random.Random(3)

def paper(w, h, tone="paper"):
    im = Image.new("RGBA", (w, h), C(tone)); px = im.load()
    for _ in range(w * h // 9):   # feine Papierfaser
        x, y = rng.randrange(w), rng.randrange(h); r, g, b, a = px[x, y]; d = rng.randint(-7, 5)
        px[x, y] = (max(0, r + d), max(0, g + d), max(0, b + d), a)
    d = ImageDraw.Draw(im); d.rectangle([0, 0, w - 1, h - 1], outline=C("paper_edge"), width=2)
    return im

def shadowed(card, angle=0.0):
    pad = 24; base = Image.new("RGBA", (card.width + pad * 2, card.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rectangle([pad + 4, pad + 6, pad + card.width + 4, pad + card.height + 6], fill=(20, 15, 10, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(7)); base.alpha_composite(sh); base.alpha_composite(card, (pad, pad))
    return base.rotate(angle, resample=Image.BICUBIC, expand=True) if angle else base

def tape(w=150, h=38, angle=-8):
    t = Image.new("RGBA", (w, h), C("tape_yellow", 170)); d = ImageDraw.Draw(t)
    for x in range(0, w, 7): d.line([(x, 0), (x + 3, 3)], fill=C("tape_yellow", 120))
    return t.rotate(angle, resample=Image.BICUBIC, expand=True)

def stamp(text, col, size=46, angle=-12):
    f = TITLE(size); tw = int(f.getlength(text)); th = size + 18
    im = Image.new("RGBA", (tw + 40, th + 16), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, tw + 36, th + 12], radius=8, outline=col, width=5)
    d.text((20, 10), text, font=f, fill=col)
    px = im.load()   # Stempel-Unregelmaessigkeit
    for _ in range(im.width * im.height // 14):
        x, y = rng.randrange(im.width), rng.randrange(im.height)
        if px[x, y][3] > 0: px[x, y] = px[x, y][:3] + (rng.randint(60, 200),)
    return im.rotate(angle, resample=Image.BICUBIC, expand=True)

# Hintergrund: Szenen-Render (Zielbild) oder Verlauf
bgp = ROOT / "art/style_scene/hero_restored.png"
if bgp.exists():
    bg = Image.open(bgp).convert("RGBA").resize((W, H), Image.LANCZOS)
else:
    bg = Image.new("RGBA", (W, H), (240, 200, 160, 255))
shade = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(shade)
for x in range(700):
    ds.line([(x, 0), (x, H)], fill=(30, 24, 20, int(120 * (1 - x / 700) ** 1.4)))
bg.alpha_composite(shade)

# ---------------- Hauptmenue-Karte
card = paper(470, 640); d = ImageDraw.Draw(card)
d.text((38, 40), "SMOKE", font=TITLE(64), fill=C("ink")); d.text((38, 108), "SPOTTERS", font=TITLE(64), fill=C("stamp_red"))
d.text((42, 188), "Saison 1 · Kettle Ridge", font=HAND(36), fill=C("ink_soft"))
d.line([(38, 240), (432, 240)], fill=C("paper_edge"), width=2)
btns = [("SPIELEN", True), ("EINSTELLUNGEN", False), ("CREDITS", False), ("BEENDEN", False)]
for i, (t, primary) in enumerate(btns):
    y = 272 + i * 74
    tab = Image.new("RGBA", (360, 56), C("paper_shade") if not primary else C("paper")); td = ImageDraw.Draw(tab)
    td.rectangle([0, 0, 359, 55], outline=C("paper_edge"), width=2)
    if primary:
        td.rectangle([10, 16, 250, 44], fill=C("highlight"))   # Textmarker (Hover/Fokus)
        td.rectangle([0, 0, 359, 55], outline=C("ranger_green"), width=4)
    td.text((22, 12), t, font=MONOB(28), fill=C("ink"))
    if primary: td.text((310, 6), "›", font=MONOB(36), fill=C("ranger_green"))
    card.alpha_composite(tab, (38, y))
d.text((40, 586), "v0.1.0+a5efccd   ·   Timo (Steam)", font=MONO(17), fill=C("ink_soft"))
c1 = shadowed(card, 0.8); bg.alpha_composite(c1, (70, 90)); bg.alpha_composite(tape(), (300, 84))

# ---------------- Funkprotokoll
fp = paper(520, 430); d = ImageDraw.Draw(fp)
d.text((28, 22), "FUNKPROTOKOLL  Nr. 0042", font=MONOB(26), fill=C("ink"))
d.line([(28, 62), (492, 62)], fill=C("ink"), width=2)
rows = [("Datum", "Tag 7"), ("Zeit", "15:42"), ("Wächter", "Timo")]
for i, (k, v) in enumerate(rows):
    d.text((28 + i * 160, 76), f"{k}:", font=MONO(20), fill=C("ink_soft")); d.text((28 + i * 160 + 2, 100), v, font=HAND(32), fill=C("stamp_blue"))
d.text((28, 150), "Sektor:", font=MONO(20), fill=C("ink_soft"))
for i, s in enumerate(["N", "NO", "O", "SO", "S", "SW", "W", "NW"]):
    x = 120 + i * 47; sel = s == "SW"
    d.rectangle([x, 146, x + 40, 176], outline=C("ink"), width=2, fill=C("highlight") if sel else None)
    d.text((x + 20 - MONOB(18).getlength(s) / 2, 150), s, font=MONOB(18), fill=C("ink"))
d.text((28, 196), "Peilung:", font=MONO(20), fill=C("ink_soft")); d.text((140, 186), "214.5°", font=MONOB(34), fill=C("ink"))
d.line([(300, 208), (307, 216), (320, 198)], fill=C("ranger_green"), width=4)
d.text((328, 198), "vom Feuerpeiler", font=MONO(18), fill=C("ranger_green"))
d.text((28, 246), "Entfernung:  ( ) Nah  (•) Mittel  ( ) Fern", font=MONO(18), fill=C("ink"))
d.text((28, 280), "Beobachtung: ( ) Glimmen  (•) Rauchsäule", font=MONO(18), fill=C("ink"))
d.rounded_rectangle([28, 330, 300, 386], radius=6, outline=C("ranger_green"), width=4, fill=C("paper_shade"))
d.text((46, 342), "SENDEN  [E]", font=MONOB(26), fill=C("ink"))
d.ellipse([246, 344, 276, 374], outline=C("ink"), width=3); d.pieslice([246, 344, 276, 374], -90, 30, fill=C("ranger_green"))
d.text((318, 338), "Abe: „Ruhig bleiben,\n  erst peilen!“", font=HAND(26), fill=C("pencil"))
c2 = shadowed(fp, -1.4); bg.alpha_composite(c2, (1020, 330))
bg.alpha_composite(stamp("GEMELDET", C("stamp_red", 235), 40, -10), (1330, 700))
g = Image.new("RGBA", (300, 60), (0, 0, 0, 0)); ImageDraw.Draw(g).text((4, 6), "+32 CR · +2 V", font=MONOB(30), fill=C("paper"))
bg.alpha_composite(g, (1060, 800))

# ---------------- HUD: Uhr-Karte + Kompassband
hc = paper(250, 116); d = ImageDraw.Draw(hc)
d.text((18, 10), "15:42", font=MONOB(40), fill=C("ink")); d.text((150, 22), "Tag 7", font=MONO(22), fill=C("ink_soft"))
d.text((18, 62), "Gefahr", font=MONO(18), fill=C("ink_soft"))
for i in range(5):
    d.rectangle([96 + i * 26, 64, 116 + i * 26, 84], fill=C("stamp_red") if i < 3 else None, outline=C("ink"), width=2)
bg.alpha_composite(shadowed(hc), (1310, 20)); bg.alpha_composite(stamp("DIENST", C("ranger_green", 230), 26, -6), (1395, 140))
band = Image.new("RGBA", (560, 44), C("paper", 215)); d = ImageDraw.Draw(band)
for i, x in enumerate(range(10, 560, 35)):
    d.line([(x, 30), (x, 42)], fill=C("ink"), width=2)
for t, x in (("SW", 60), ("W", 200), ("NW", 340), ("N", 480)):
    d.text((x - 10, 4), t, font=MONOB(22), fill=C("ink"))
d.polygon([(118, 8), (130, 8), (124, 22)], fill=C("stamp_red"))
bg.alpha_composite(band, (520, 24))

# ---------------- Font-Muster
fs = paper(640, 150, "paper_shade"); d = ImageDraw.Draw(fs)
d.text((20, 12), "Alfa Slab One", font=TITLE(30), fill=C("ink")); d.text((290, 22), "Titel · Stempel", font=MONO(18), fill=C("ink_soft"))
d.text((20, 58), "Courier Prime 0123456789", font=MONO(26), fill=C("ink")); d.text((420, 64), "Text · Zahlen", font=MONO(18), fill=C("ink_soft"))
d.text((20, 98), "Caveat: Abes Randnotizen", font=HAND(34), fill=C("stamp_blue")); d.text((420, 108), "nur Akzente", font=MONO(18), fill=C("ink_soft"))
bg.alpha_composite(shadowed(fs, 0.4), (330, 720))

out = ROOT / "art/ui/ui_style_sample.png"; out.parent.mkdir(parents=True, exist_ok=True)
bg.convert("RGB").save(out); print("->", out)
