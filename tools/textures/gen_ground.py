"""Bodenbilder, selbst gezeichnet und kachelbar: godot/assets/textures/surf/{meadow,forest,earth}_{albedo,normal}.png (Wiese aus kurzen Halmen und
Klee, Waldboden aus Nadeln, Zweigen, Zapfenschuppen und Laub, Erde mit Kieseln). Mittelwerte nach ground.json. Aufruf: python tools/textures/gen_ground.py [--sheet=png]"""
import json, math, random, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
OUT = Path(__file__).resolve().parents[2] / "godot/assets/textures/surf"; S = 1024; K = 2; W = S * K

class Pad:
    def __init__(self, base): self.im = Image.new("RGB", (W, W), base); self.h = Image.new("L", (W, W), 60); self.d = ImageDraw.Draw(self.im); self.dh = ImageDraw.Draw(self.h)
    def poly(self, pts, col, z):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        for ox in ([0] + ([W] if min(xs) < 0 else []) + ([-W] if max(xs) > W else [])):
            for oy in ([0] + ([W] if min(ys) < 0 else []) + ([-W] if max(ys) > W else [])):
                q = [(x + ox, y + oy) for x, y in pts]; self.d.polygon(q, fill=col); self.dh.polygon(q, fill=int(z))
    def stroke(self, x, y, a, L, w, col, z, bend=0.0):
        c, s = math.cos(a), math.sin(a); c2, s2 = math.cos(a + bend), math.sin(a + bend); mx, my = x + c * L * .5, y + s * L * .5; ex, ey = mx + c2 * L * .5, my + s2 * L * .5
        self.poly([(x - s * w / 2, y + c * w / 2), (mx - s * w * .45, my + c * w * .45), (ex, ey), (mx + s * w * .45, my - c * w * .45), (x + s * w / 2, y - c * w / 2)], col, z)
    def blob(self, x, y, r, col, z, n=9, rng=random): self.poly([(x + math.cos(i / n * math.tau) * r * rng.uniform(.8, 1.15), y + math.sin(i / n * math.tau) * r * rng.uniform(.8, 1.15)) for i in range(n)], col, z)

def C(r, g, b, f=1.0): return tuple(int(max(0, min(255, v * f))) for v in (r, g, b))

def meadow():
    rng = random.Random(5); p = Pad(C(96, 104, 58))
    for _ in range(500): p.blob(rng.uniform(0, W), rng.uniform(0, W), rng.uniform(30, 90), C(98, 106, 60, rng.uniform(.75, 1.15)), 55, rng=rng)
    for lay, (n, f) in enumerate(((5200, .78), (5200, 1.0), (4200, 1.25))):
        for _ in range(n):
            x, y = rng.uniform(0, W), rng.uniform(0, W); a0 = math.sin(x / W * math.tau * 2) * 1.5 + math.cos(y / W * math.tau * 3) * 1.3; q = rng.random(); hue = (rng.uniform(140, 170), rng.uniform(150, 172), rng.uniform(80, 98)) if q > .12 else (196, 176, 112)
            for _ in range(rng.randint(2, 4)): p.stroke(x + rng.uniform(-9, 9), y + rng.uniform(-9, 9), a0 + rng.gauss(0, .8), rng.uniform(34, 84), rng.uniform(5, 9), C(*hue, f * rng.uniform(.82, 1.12)), 80 + lay * 45 + rng.uniform(-15, 15), rng.uniform(-.5, .5))
    for _ in range(150):                                                       # Klee
        x, y = rng.uniform(0, W), rng.uniform(0, W); a = rng.uniform(0, math.tau); r = rng.uniform(9, 14)
        for k in range(3): p.blob(x + math.cos(a + k * 2.09) * r * .95, y + math.sin(a + k * 2.09) * r * .95, r, C(122, 158, 84, rng.uniform(.9, 1.15)), 190, 8, rng)
    return p

def forest():
    rng = random.Random(8); p = Pad(C(92, 74, 54))
    for _ in range(700): p.blob(rng.uniform(0, W), rng.uniform(0, W), rng.uniform(26, 100), C(96, 78, 56, rng.uniform(.68, 1.18)), rng.uniform(45, 70), rng=rng)
    for lay, (n, f) in enumerate(((15000, .72), (15000, .98), (9000, 1.28))):
        for _ in range(n):
            q = rng.random(); hue = (160, 122, 82) if q < .55 else (128, 100, 74) if q < .85 else (150, 146, 92)
            p.stroke(rng.uniform(0, W), rng.uniform(0, W), rng.uniform(0, math.tau), rng.uniform(22, 46), rng.uniform(3, 4.6), C(*hue, f * rng.uniform(.8, 1.15)), 75 + lay * 40 + rng.uniform(-12, 12), rng.uniform(-.25, .25))
    for _ in range(70):                                                        # Zweige
        x, y, a = rng.uniform(0, W), rng.uniform(0, W), rng.uniform(0, math.tau); L = rng.uniform(90, 260); col = C(118, 92, 70, rng.uniform(.75, 1.15)); p.stroke(x, y, a, L, rng.uniform(7, 13), col, 225, rng.uniform(-.3, .3))
        for _ in range(rng.randint(1, 3)): t = rng.uniform(.2, .6); p.stroke(x + math.cos(a) * L * t, y + math.sin(a) * L * t, a + rng.choice((-1, 1)) * rng.uniform(.5, .9), L * .35, 6, col, 215)
    for _ in range(130):                                                       # duerres Laub, Zapfenschuppen
        x, y, a = rng.uniform(0, W), rng.uniform(0, W), rng.uniform(0, math.tau); L = rng.uniform(26, 48); w = L * .5; f = rng.uniform(.8, 1.2); col = C(*rng.choice(((178, 124, 66), (150, 96, 56), (186, 154, 92))), f); c, s = math.cos(a), math.sin(a)
        pts = [(x + c * L * t - s * w * math.sin(math.pi * t) * sd, y + s * L * t + c * w * math.sin(math.pi * t) * sd) for sd, ts in ((1, (0, .25, .5, .75, 1)), (-1, (.75, .5, .25))) for t in ts]; p.poly(pts, col, 210); p.stroke(x, y, a, L, 2.4, C(*col, .75), 215)
    return p

def earth():
    """Festgetretene Erde: Krume, flache Kiesel mit Schatten, ein paar Nadeln und Halme."""
    rng = random.Random(11); p = Pad(C(150, 122, 94))
    for _ in range(900): p.blob(rng.uniform(0, W), rng.uniform(0, W), rng.uniform(30, 120), C(150, 122, 94, rng.uniform(.86, 1.10)), rng.uniform(80, 110), 11, rng)
    for lay, (n, r0, r1) in enumerate(((5200, 5, 16), (9000, 3, 8))):
        for _ in range(n): x, y, r, f = rng.uniform(0, W), rng.uniform(0, W), rng.uniform(r0, r1), rng.uniform(.84, 1.16); p.blob(x + 2, y + 3, r, C(150, 122, 94, .74), 70, 7, rng); p.blob(x, y, r, C(152, 125, 98, f), 120 + lay * 10 + r, 7, rng)
    for _ in range(420):                                                       # Kiesel
        x, y, r = rng.uniform(0, W), rng.uniform(0, W), rng.choice((7, 9, 11, 14, 20)) * rng.uniform(.8, 1.2); f = rng.uniform(.78, 1.18); hue = rng.choice(((164, 154, 142), (150, 138, 126), (176, 156, 132))); p.blob(x + r * .25, y + r * .35, r * 1.08, C(110, 88, 68), 70, 9, rng); st = rng.getstate(); p.blob(x, y, r, C(*hue, f * .9), 190, 9, rng); rng.setstate(st); p.blob(x - r * .15, y - r * .2, r * .68, C(*hue, f * 1.08), 215, 9, rng)
    for _ in range(900): p.stroke(rng.uniform(0, W), rng.uniform(0, W), rng.uniform(0, math.tau), rng.uniform(18, 44), rng.uniform(2.5, 4), C(*rng.choice(((176, 140, 98), (120, 92, 68), (170, 160, 104))), rng.uniform(.8, 1.15)), 165, rng.uniform(-.3, .3))
    return p

def write(name):
    p = {"meadow": meadow, "forest": forest, "earth": earth}[name](); im = p.im.resize((S, S), Image.LANCZOS); h = p.h.filter(ImageFilter.GaussianBlur(2)).resize((S, S), Image.LANCZOS)
    im.save(OUT / f"{name}_albedo.png"); h = np.asarray(h).astype(np.float32) / 255; gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 3, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 3; l = np.sqrt(gx * gx + gy * gy + 1)
    Image.fromarray(((np.stack([-gx / l, gy / l, 1 / l], -1) * .5 + .5) * 255 + .5).astype(np.uint8)).save(OUT / f"{name}_normal.png")
    a = np.asarray(im).astype(np.float32) / 255; lin = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4); return name, {"mean": [round(float(v), 4) for v in lin.reshape(-1, 3).mean(0)]}

def trodden(S2=512):
    """Festgetretener Platz als Aufkleber (Decal): Erde mit ausgefranstem Rand, aussen durchsichtig."""
    im = Image.open(OUT / "earth_albedo.png").convert("RGB").resize((S2, S2), Image.LANCZOS); rng = np.random.default_rng(4); n = np.zeros((S2, S2), np.float32)
    for k, a in ((5, .5), (11, .3), (26, .22), (60, .16)): n += a * (np.asarray(Image.fromarray((rng.random((k, k)) * 255).astype(np.uint8)).resize((S2, S2), Image.BICUBIC)).astype(np.float32) / 255 - .5)
    y, x = np.mgrid[0:S2, 0:S2]; r = np.hypot(x - S2 / 2 + .5, y - S2 / 2 + .5) / (S2 / 2); a = np.clip((.74 + n * .85 - r) / .20, 0, 1) * np.clip((1 - r) / .08, 0, 1); a = a * a * (3 - 2 * a)
    out = OUT.parent / "decal"; out.mkdir(exist_ok=True); Image.fromarray(np.dstack([np.asarray(im), (a * 235).astype(np.uint8)])).save(out / "trodden.png")

if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex: meta = dict(ex.map(write, ("meadow", "forest", "earth")))
    (OUT / "ground.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8", newline="\n"); trodden(); print("GROUND OK", meta)
    sheet = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--sheet=")), "")
    if sheet: im = Image.new("RGB", (2100, 700)); [im.paste(Image.open(OUT / f"{n}_albedo.png").resize((700, 700)), (i * 700, 0)) for i, n in enumerate(meta)]; im.save(sheet)
