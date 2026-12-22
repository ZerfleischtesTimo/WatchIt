"""Erzeugt die Zweig- und Blatt-Texturen selbst (Pillow, keine Fremdquellen): godot/assets/textures/surf/<name>_{albedo,normal}.png mit
Alpha. Aufruf: python tools/textures/gen_foliage.py [--only=fir] [--sheet=<png>]
Jede Datei ist ein Atlas 2 x 2 (Feld 0 oben links, 1 oben rechts, 2 unten links, 3 unten rechts; in Blender-UV also v 0.5..1 = oben).
Im Feld waechst der Zweig entlang U: Ansatz links in der Mitte (u=0, v=0.5), Spitze rechts. Blattgruppen fuellen das Feld ganz.
Die Farbe ist ein Faktor (Palettenfarbe kommt vom Material); Rindenteile sind darum rotbraun gegen das Gruen."""
import math, random, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "godot/assets/textures/surf"
S = 1024; SS = 2; C = S * SS // 2      # Atlas, Ueberabtastung, Feldgroesse beim Zeichnen
BARK = (150, 92, 62)

def shade(f, warm=0.0): return tuple(int(max(0, min(255, 255 * f * k))) for k in (1 + warm, 1 + warm * 0.35, 1 - warm))

class Cell:
    """Zeichenflaeche: Farbe+Alpha und Hoehe (spaeter gezeichnet = hoeher)."""
    def __init__(self): self.im = Image.new("RGBA", (C, C), (0, 0, 0, 0)); self.h = Image.new("L", (C, C), 0); self.d = ImageDraw.Draw(self.im); self.dh = ImageDraw.Draw(self.h)
    def line(self, a, b, w, col, z): self.d.line([a, b], fill=(*col, 255), width=max(1, int(w))); self.dh.line([a, b], fill=int(z), width=max(1, int(w)))
    def poly(self, pts, col, z): self.d.polygon(pts, fill=(*col, 255)); self.dh.polygon(pts, fill=int(z))

def needle(c, x, y, a, L, w, col, z):
    dx, dy = math.cos(a), math.sin(a); nx, ny = -dy * w / 2, dx * w / 2
    c.poly([(x - nx, y - ny), (x + dx * L * .55 - nx, y + dy * L * .55 - ny), (x + dx * L, y + dy * L), (x + dx * L * .55 + nx, y + dy * L * .55 + ny), (x + nx, y + ny)], col, z)

def twig(c, rng, x, y, a, L, nl, dens, light, bend=0.0, w=5, nw=6.4):
    """Trieb mit Nadeln beidseits; Nadeln unten zuerst (dunkel), oben zuletzt (hell), zur Spitze heller."""
    pts = []; n = max(6, int(L / dens)); px, py, aa = x, y, a
    for i in range(n + 1): pts.append((px, py, aa)); px += math.cos(aa) * L / n; py += math.sin(aa) * L / n; aa += bend / n
    for lay, (f, sp) in enumerate(((0.44, 1.12), (0.72, 0.86), (1.0, 0.56))):
        for i, (qx, qy, qa) in enumerate(pts):
            t = i / n; ln = nl * (1 - 0.45 * t ** 3) * rng.uniform(.8, 1.12) * (1 - .10 * lay)
            for sd in (-1, 1):
                g = f * (0.80 + 0.32 * t) * rng.uniform(.84, 1.14) * light
                needle(c, qx, qy, qa + sd * (sp + rng.uniform(-.14, .14)) * (1 - .35 * t), ln, nw, shade(g, 0.10 * t + rng.uniform(-.05, .05)), 70 + lay * 55 + 20 * t)
        if lay == 0:
            for p, q in zip(pts[:-1], pts[1:]): c.line(p[:2], q[:2], w, BARK, 120)
    return pts

def fir_bough(rng, kind):
    """Tannenast: wenige Haupttriebe in ungleichen Abstaenden, jeder mit eigenen kurzen Nebentrieben. Keine Fiedern in gleichem Takt (das wirkt wie Farn)."""
    c = Cell(); mid = C / 2; L = C * .97; sag = rng.uniform(-.05, .05); nl = C * .041; back, front = [], []
    ax = lambda t: (L * t, mid + math.sin(t * 2.6) * C * sag)
    for sd in (-1, 1):
        t = rng.uniform(.03, .08)
        while t < .90:
            env = C * .455 * (.50 + .62 * math.sin(math.pi * min(1, t * 1.05 + .16))) * (1 - t ** 2.4 * .72); wid = env * rng.uniform(.66, 1.04); a = sd * (rng.uniform(.74, 1.12) - .22 * t); x, y = ax(t); bd = -sd * rng.uniform(.10, .55); f = rng.uniform(.66, .92) + .10 * t
            for k in range(max(2, int(wid / (C * .052)))):                      # Nebentriebe, zur Spitze kuerzer
                u = (k + rng.uniform(.5, 1.0)) / (wid / (C * .052) + .4); aa = a + bd * u; l2 = wid * (.44 - .26 * u) * rng.uniform(.65, 1.15); s2 = 1 if k % 2 else -1
                if u < .95: back.append((x + math.cos(a + bd * u * .5) * wid * u, y + math.sin(a + bd * u * .5) * wid * u, aa + s2 * rng.uniform(.55, .85), l2, f * rng.uniform(.74, 1.02)))
            front.append((x, y, a, wid, f, bd)); t += rng.uniform(.060, .125) * (1.18 if kind == 2 else 1)
    rng.shuffle(back); rng.shuffle(front)
    for x, y, a, l, f in back: twig(c, rng, x, y, a, l, nl * .92, 7, f, rng.uniform(-.2, .2), 3, 4.2)
    for x, y, a, l, f, bd in front: twig(c, rng, x, y, a, l, nl, 7, f, bd, 4, 4.2)
    twig(c, rng, 0, mid, 0, L * .98, nl, 7, .74, sag * .2, 9, 4.2); return c

def pine_tuft(rng, kind):
    """Foehrenbueschel: lange Nadeln strahlen von den Triebenden aus."""
    c = Cell(); tips = [(C * (.24 + .16 * i + rng.uniform(-.03, .03)), C * (.5 + (.22 if i % 2 else -.22) * rng.uniform(.5, 1.05))) for i in range(4)] + [(C * .72, C * .5)]
    for x, y in tips: c.line((0, C / 2), (x, y), 9, BARK, 90)
    for lay, f in enumerate((.5, .74, .98)):
        for x, y in tips:
            for _ in range(64): a = rng.uniform(-2.5, 2.5); needle(c, x, y, a, C * rng.uniform(.15, .25) * (1 - .12 * lay), 5.6, shade(f * rng.uniform(.8, 1.15), rng.uniform(-.05, .12)), 70 + 55 * lay)
    return c

def leaf(c, x, y, a, L, W, col, z, lobes=0, serr=0):
    """Blatt mit zwei Haelften (eine heller) und Mittelrippe; lobes = Eichenbuchten."""
    dx, dy = math.cos(a), math.sin(a); n = 16; halves = ([], [])
    for i in range(n + 1):
        t = i / n; prof = math.sin(math.pi * t ** .8) ** .85
        if lobes: prof *= .72 + .28 * math.cos(t * lobes * 2 * math.pi)
        if serr: prof *= 1 - .10 * (i % 2)
        for k, sd in enumerate((-1, 1)): halves[k].append((x + dx * L * t - dy * W / 2 * prof * sd, y + dy * L * t + dx * W / 2 * prof * sd))
    for k, f in enumerate((1.0, .80)): c.poly([(x, y)] + halves[k] + [(x + dx * L, y + dy * L)], tuple(int(v * f) for v in col), z + (10 if k else -10))
    c.line((x, y), (x + dx * L * .92, y + dy * L * .92), 3, tuple(min(255, int(v * 1.15)) for v in col), z + 14)

def leaves(rng, kind, L=.095, W=.056, n=190, lobes=0, serr=0, warm=.06, fill=.46):
    """Laubgruppe, die das Feld als lockeres Kissen fuellt: aussen Umriss aus Blattspitzen, innen dunkler."""
    c = Cell(); m = C / 2; hub = [(m, m, .20)] + [(m + math.cos(k * 1.05 + kind) * C * fill * .60 * rng.uniform(.75, 1.1), m + math.sin(k * 1.05 + kind) * C * fill * .60 * rng.uniform(.75, 1.1), .15) for k in range(6)]
    for x, y, _ in hub: c.line((m, m), (x, y), 7, BARK, 40)
    for lay, f in enumerate((.42, .64, .84, 1.0)):
        for i in range(int(n * (1.15 - lay * .20))):
            hx, hy, hr = hub[rng.randrange(7)]; a = rng.uniform(0, math.tau); q = math.sqrt(rng.random()) * C * hr * (1 - .10 * lay); x, y = hx + math.cos(a) * q, hy + math.sin(a) * q; out = math.atan2(y - m, x - m)
            leaf(c, x, y, out + rng.gauss(0, 1.0), C * L * rng.uniform(.7, 1.15), C * W * rng.uniform(.8, 1.1), shade(f * rng.uniform(.84, 1.1), rng.uniform(-.06, warm)), 50 + lay * 55, lobes, serr)
    return c

def fern(rng, kind):
    """Farnwedel: schmale, gezaehnte Fiedern mit Luft dazwischen, nach vorn kuerzer."""
    c = Cell(); mid = C / 2; k = 21
    for i in range(k):
        t = (i + .6) / k; ln = C * .40 * math.sin(math.pi * min(1, .20 + t * .80)) ** .85 * rng.uniform(.93, 1.05); w = min(C * .040, C * .97 / k * .80)
        for sd in (-1, 1):
            x = C * .97 * t; a = sd * (1.28 - .42 * t + rng.uniform(-.04, .04)); ca, sa = math.cos(a), math.sin(a); f = rng.uniform(.80, 1.0) * (1.0 if sd > 0 else .88); m = 9; up, dn = [], []
            for j in range(m + 1):
                u = j / m; q = w * .5 * (1 - u) ** .6; px, py = x + ca * ln * u + ln * .06 * u * u, mid + sa * ln * u
                for r, out in ((1.0, up), (-1.0, dn)):
                    out.append((px - sa * q * r * .55, py + ca * q * r * .55)); out.append((px + ca * w * .22 - sa * q * r * 1.25, py + sa * w * .22 + ca * q * r * 1.25))
            c.poly(up + dn[::-1], shade(f, .04 * t), 130 + sd * 15); c.line((x, mid), (x + ca * ln * .9 + ln * .05, mid + sa * ln * .9), 2, shade(min(1.0, f * 1.15), .12), 190)
    c.line((0, mid), (C * .97, mid), 7, shade(.78, .22), 210); return c

def grass(rng, kind):
    """Grasbueschel: Halme wachsen entlang U (Fuss links), gefaechert."""
    c = Cell(); mid = C / 2
    for i in range(46):
        f = .45 + .55 * i / 46; y0 = mid + rng.uniform(-.13, .13) * C; a = (y0 - mid) / C * 2.4 + rng.uniform(-.22, .22); L = C * rng.uniform(.55, .96); w = C * rng.uniform(.016, .028); b = rng.uniform(-.5, .5); p = []; x, y = 0.0, y0
        for k in range(9): p.append((x, y)); x += math.cos(a) * L / 8; y += math.sin(a) * L / 8; a += b / 8
        up = [(x, y - w * (1 - k / 8) / 2) for k, (x, y) in enumerate(p)]; dn = [(x, y + w * (1 - k / 8) / 2) for k, (x, y) in enumerate(p)]
        c.poly(up + dn[::-1], shade(f * rng.uniform(.9, 1.1), rng.uniform(-.02, .20)), 40 + 200 * i / 46)
    return c

def bloom(rng, kind):
    """Ganze Blumen in echten Farben (Material PAL_Bloom = Mittelfarbe): 0 Margerite, 1 Mohn, 2 Glockenblume, 3 Hahnenfuss. Fuss links."""
    c = Cell(); mid = C / 2; G = lambda f: tuple(int(max(0, min(255, v * f))) for v in (104, 142, 66)); heads = []
    for _ in range(15):                                                        # Blaetter am Fuss
        a = rng.uniform(-.75, .75); L = C * rng.uniform(.22, .46); leaf(c, 0, mid + rng.uniform(-.06, .06) * C, a, L, L * (.16 if kind != 1 else .24), G(rng.uniform(.55, 1.0)), 40 + rng.uniform(0, 60), 0 if kind != 1 else 4, 1 if kind == 1 else 0)
    for i in range((6, 5, 5, 8)[kind]):
        y0 = mid + rng.uniform(-.05, .05) * C; a = ((i + .5) / (6, 5, 5, 8)[kind] - .5) * 1.05 + rng.uniform(-.06, .06); L = C * rng.uniform(.60, .86); b = rng.uniform(-.35, .35); x, y, aa = 0.0, y0, a
        for k in range(12): x2, y2 = x + math.cos(aa) * L / 12, y + math.sin(aa) * L / 12; c.line((x, y), (x2, y2), 8 - k * .25, G(.62 + .03 * k), 110 + k); x, y, aa = x2, y2, aa + b / 12
        for t in (.35, .55): q = L * t; leaf(c, math.cos(a) * q, y0 + math.sin(a) * q, a + rng.choice((-1, 1)) * .7, C * .10, C * .024, G(.85), 130)
        heads.append((x, y, aa))
    rot = lambda x, y, a, L, W, col, z: leaf(c, x, y, a, L, W, col, z)
    for x, y, aa in heads:
        x = min(x, C * .885); y = min(max(y, C * .11), C * .89); f = rng.uniform(.88, 1.0); r = C * rng.uniform(.070, .092)
        if kind == 0:
            for lay in (0, 1):
                for k in range(13): rot(x, y, k / 13 * math.tau + lay * .24, r * (1.12 - .10 * lay), r * .36, tuple(int(v * f * (.86 + .14 * lay) * rng.uniform(.95, 1.0)) for v in (250, 247, 236)), 180 + lay * 15)
            for q, col in ((.36, (206, 146, 34)), (.26, (240, 190, 56))): c.poly([(x + math.cos(j / 12 * math.tau) * r * q, y + math.sin(j / 12 * math.tau) * r * q) for j in range(12)], col, 235)
        elif kind == 1:
            for lay, (n, k0, g) in enumerate(((4, 0, .78), (4, .75, 1.0))):
                for k in range(n): a = k / n * math.tau + k0; rot(x - math.cos(a) * r * .1, y - math.sin(a) * r * .1, a, r * 1.18, r * 1.25, tuple(int(v * f * g) for v in (222, 66, 44)), 180 + lay * 18)
            c.poly([(x + math.cos(j / 10 * math.tau) * r * .24, y + math.sin(j / 10 * math.tau) * r * .24) for j in range(10)], (44, 34, 38), 230)
            for j in range(12): c.line((x, y), (x + math.cos(j * .52) * r * .40, y + math.sin(j * .52) * r * .40), 2, (60, 44, 50), 232)
        elif kind == 2:
            for k in range(6): t = k / 6; px, py = x - math.cos(aa) * C * .30 * t, y - math.sin(aa) * C * .30 * t; a = aa + (-1) ** k * (1.0 + .3 * t); q = r * (.60 + .55 * t); [rot(px, py, a + d, q * (1.4 if d == 0 else 1.25), q * .72, tuple(int(v * f * g) for v in (136, 108, 206)), 180 + 10 * j) for j, (d, g) in enumerate(((-.42, .78), (.42, .88), (0, 1.06)))]
        else:
            for k in range(5): rot(x, y, k / 5 * math.tau, r * .86, r * .88, tuple(int(v * f) for v in (250, 206, 52)), 185)
            c.poly([(x + math.cos(j / 9 * math.tau) * r * .25, y + math.sin(j / 9 * math.tau) * r * .25) for j in range(9)], (216, 160, 36), 230)
    return c

KINDS = {"bloom": (bloom, {}, 38), "fir": (fir_bough, {}, 31), "pine": (pine_tuft, {}, 32), "leaf": (leaves, {}, 33), "oak": (leaves, dict(L=.140, W=.090, n=125, lobes=3, warm=.10), 34),
         "birch": (leaves, dict(L=.080, W=.060, n=190, serr=1, warm=.12, fill=.48), 35), "fern": (fern, {}, 36), "grass": (grass, {}, 37)}

def write(name):
    fn, kw, seed = KINDS[name]; atlas = Image.new("RGBA", (2 * C, 2 * C), (0, 0, 0, 0)); hh = Image.new("L", (2 * C, 2 * C), 0)
    for i in range(4):
        c = fn(random.Random(seed * 10 + i), i, **kw); m = Image.new("L", (C, C), 0); g = 10; m.paste(255, (0, g, C - g, C - g)); a = Image.composite(c.im.getchannel("A"), Image.new("L", (C, C), 0), m); c.im.putalpha(a)
        atlas.paste(c.im, (i % 2 * C, i // 2 * C)); hh.paste(c.h, (i % 2 * C, i // 2 * C))
    # Farbe unter die durchsichtigen Stellen ziehen (sonst dunkle Saeume in den Mip-Stufen)
    a = np.asarray(atlas).astype(np.float32) / 255; al = a[..., 3:]; rgb = a[..., :3] * al; w = al.copy(); fill = np.zeros_like(rgb); have = np.zeros_like(al)
    for r in (3, 9, 27, 81):
        b = np.stack([np.asarray(Image.fromarray((ch * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(r))).astype(np.float32) / 255 for ch in np.moveaxis(np.concatenate([rgb, w], -1), -1, 0)], -1)
        ok = (b[..., 3:] > .02) & (have == 0); fill = np.where(ok, b[..., :3] / np.maximum(b[..., 3:], .02), fill); have = np.where(ok, 1, have)
    mean = (rgb.sum((0, 1)) / al.sum()); fill = np.where(have > 0, fill, mean); out = np.concatenate([np.where(al > .5, a[..., :3], np.clip(fill, 0, 1)), al], -1)
    im = Image.fromarray((out * 255 + .5).astype(np.uint8)); im.resize((S, S), Image.LANCZOS).save(OUT / f"{name}_albedo.png")
    h = np.asarray(hh.filter(ImageFilter.GaussianBlur(3)).resize((S, S), Image.LANCZOS)).astype(np.float32) / 255
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 2.4, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 2.4; l = np.sqrt(gx * gx + gy * gy + 1)
    Image.fromarray(((np.stack([-gx / l, gy / l, 1 / l], -1) * .5 + .5) * 255 + .5).astype(np.uint8)).save(OUT / f"{name}_normal.png")
    lin = np.where(out[..., :3] <= .04045, out[..., :3] / 12.92, ((out[..., :3] + .055) / 1.055) ** 2.4)
    return name, [round(float(x), 4) for x in (lin * al).sum((0, 1)) / al.sum()], float(al.mean())

if __name__ == "__main__":
    import json
    OUT.mkdir(parents=True, exist_ok=True); arg = lambda k: next((a.split("=", 1)[1] for a in sys.argv if a.startswith(f"--{k}=")), "")
    names = [n for n in KINDS if not arg("only") or n in arg("only").split(",")]; f = OUT / "foliage.json"; meta = json.loads(f.read_text()) if f.exists() else {}
    with ProcessPoolExecutor(3) as ex:
        for n, mean, cov in ex.map(write, names): meta[n] = {"mean": mean}; print(f"{n}: Deckung {cov:.2f}")
    if "bloom" in meta:                                                         # Farbe steckt im Bild: Material = Mittelfarbe
        import re; pal = OUT.parents[3] / "data/palette.json"; hexc = "#" + "".join("%02X" % round((1.055 * v ** (1 / 2.4) - .055) * 255) for v in meta["bloom"]["mean"]); t = pal.read_text(encoding="utf-8"); pal.write_text(re.sub(r'("Bloom":\s*\{[^}]*?"hex":\s*")#[0-9A-Fa-f]{6}', r"\g<1>" + hexc, t), encoding="utf-8", newline="\n")
    f.write_text(json.dumps({k: meta[k] for k in [*KINDS, "trees"] if k in meta}, indent=1) + "\n", encoding="utf-8")
    if arg("sheet"):
        s = 512; sh = Image.new("RGB", (s * 4, s * 2), (120, 150, 190))
        for i, n in enumerate(names): im = Image.open(OUT / f"{n}_albedo.png").resize((s, s)); sh.paste(im, (i % 4 * s, i // 4 * s), im)
        sh.save(arg("sheet"))
