#!/usr/bin/env python3
"""Setzt Vorher/Nachher- und Kachelbilder zusammen (z. B. art/engine/Compare_<Thema>_<JJJJ-MM-TT>.png).

Aufruf:   python tools/test/compare.py <ausgabe.png> <bild.png=Beschriftung> [<bild.png=Beschriftung> ...] [optionen]
Beispiel: python tools/test/compare.py art/engine/Compare_Lager_2026-12-21.png \\
              art/engine/Vorher_Lager.png=Vorher art/engine/Nachher_Lager.png="Nachher: Lampe, Glühwürmchen" --cols=2

Optionen: --cols=N        Kacheln pro Zeile (Vorgabe: 2, bei einem Bild 1)
          --tile=BxH      Kachelgroesse in Pixeln (Vorgabe 960x540). Bilder werden eingepasst, nie verzerrt.
          --crop          Kachel fuellen und Ueberstand mittig abschneiden (statt einpassen mit Rand)
          --font=<ttf>    Schrift (Vorgabe godot/assets/fonts/CourierPrime-Regular.ttf, damit Umlaute stimmen)
          --font-size=N   Schriftgroesse (Vorgabe: Kachelhoehe / 22)
          --gap=N         Abstand zwischen den Kacheln (Vorgabe 8)
          --title=<text>  Titelzeile ueber allen Kacheln
Ein Eintrag ohne "=" bekommt den Dateinamen als Beschriftung, "bild.png=" bleibt ohne Beschriftung.
Braucht Pillow im System-Python (pip install pillow). Exit-Code 2 bei Aufruf- oder Dateifehlern."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FONT = ROOT / "godot/assets/fonts/CourierPrime-Regular.ttf"
BG = (24, 22, 20); BAND = (38, 34, 30); TEXT = (236, 228, 210)


def fail(msg):
    print("compare.py:", msg, file=sys.stderr); sys.exit(2)


def main():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        fail("Pillow fehlt (pip install pillow).")
    opt = {"cols": None, "tile": "960x540", "font": str(DEFAULT_FONT), "font-size": None, "gap": "8", "title": "", "crop": False}
    pos = []
    for a in sys.argv[1:]:
        if a.startswith("--"):
            k, _, v = a[2:].partition("=")
            if k not in opt: fail(f"unbekannte Option --{k}\n{__doc__}")
            opt[k] = True if k == "crop" else v
        else: pos.append(a)
    if len(pos) < 2: fail(__doc__)
    out = Path(pos[0]); items = []
    for p in pos[1:]:
        path, sep, label = p.partition("=")
        if not Path(path).is_file(): fail(f"Bild nicht gefunden: {path}")
        items.append((Path(path), label if sep else Path(path).stem))
    try:
        tw, th = (int(x) for x in opt["tile"].lower().split("x"))
        gap = int(opt["gap"]); cols = int(opt["cols"]) if opt["cols"] else min(2, len(items))
        fsize = int(opt["font-size"]) if opt["font-size"] else max(14, th // 22)
    except ValueError:
        fail("--tile=BxH, --cols, --gap und --font-size brauchen ganze Zahlen")
    if cols < 1 or tw < 16 or th < 16: fail("--cols >= 1, Kachel mindestens 16x16")
    if not Path(opt["font"]).is_file(): fail(f"Schrift nicht gefunden: {opt['font']}")
    font = ImageFont.truetype(opt["font"], fsize); title_font = ImageFont.truetype(opt["font"], int(fsize * 1.3))
    has_labels = any(label for _, label in items)
    band = int(fsize * 1.9) if has_labels else 0
    title_h = int(fsize * 2.6) if opt["title"] else 0
    rows = (len(items) + cols - 1) // cols
    W = gap + cols * (tw + gap); H = title_h + gap + rows * (th + band + gap)
    sheet = Image.new("RGB", (W, H), BG); draw = ImageDraw.Draw(sheet)
    if opt["title"]: draw.text((gap + 4, title_h // 2), opt["title"], font=title_font, fill=TEXT, anchor="lm")
    for i, (path, label) in enumerate(items):
        x = gap + (i % cols) * (tw + gap); y = title_h + gap + (i // cols) * (th + band + gap)
        im = Image.open(path).convert("RGB")
        scale = (max if opt["crop"] else min)(tw / im.width, th / im.height)
        nw, nh = max(1, round(im.width * scale)), max(1, round(im.height * scale))
        im = im.resize((nw, nh), Image.LANCZOS)
        if opt["crop"]:
            l, t = (nw - tw) // 2, (nh - th) // 2; im = im.crop((l, t, l + tw, t + th)); nw, nh = tw, th
        sheet.paste(im, (x + (tw - nw) // 2, y + (th - nh) // 2))
        if band:
            draw.rectangle((x, y + th, x + tw - 1, y + th + band - 1), fill=BAND)
            text = label
            while text and draw.textlength(text, font=font) > tw - 16: text = text[:-2].rstrip() + "…" if len(text) > 2 else ""
            draw.text((x + 8, y + th + band // 2), text, font=font, fill=TEXT, anchor="lm")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"{out} ({W}x{H}, {len(items)} Bilder, {cols} pro Zeile)")


if __name__ == "__main__":
    main()
