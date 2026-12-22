"""Angelstelle am Weiher (Sammelstelle). Schilf, Seerosen und Ufersteine stehen in assets_forest.py.
Pivot = Wasserspiegel (z = 0), Front -Y zeigt aufs Wasser. Pfaehle und Astgabel reichen WATER_DEPTH unter den Pivot.
Aufruf ueber tools/blender/export_pond.py."""
import math, random
from mathutils import Vector
import cozykit as K
from cozykit import V, at, polar, rz
from stylekit import MeshBuilder

WATER_DEPTH = 0.4      # m: so tief reichen Pfaehle unter den Wasserspiegel (Pivot)
DECK_TOP = 0.25        # m: Oberkante des Stegs ueber Wasser
BUDGET = {"SM_Res_FishingSpot": 6500}

def fishing_spot(name="SM_Res_FishingSpot"):
    """Kurzer Steg aus zwei Laengsbalken mit quer genagelten Brettern auf einem Joch im Wasser. Darauf Eimer mit Fisch, Koederdose und
    Seil, am Kopf eine Astgabel mit aufgelegter Rute, davor der Schwimmer. Moos und Farn am Ufer.
    Stegkopf bei y = -0.35, Uferende bei y = +1.25 (Masse wie bisher, die Stelle ist in world.json gesetzt)."""
    rng = random.Random(23); mb = MeshBuilder(); y0, y1 = -.35, 1.25; t = .032
    for sx in (-1, 1): K.log(mb, (sx * .27, y0 + .02, DECK_TOP - t - .045), (sx * .26, y1 + .02, DECK_TOP - t - .05), .048, .044, rng, segs=9)
    y = y0; i = 0                                                               # Querbretter: ungleich breit, eins neu, eins kuerzer
    while y < y1 - .05:
        w = rng.uniform(.115, .165); w = min(w, y1 - y); L = .74 + rng.uniform(-.05, .05) - (.12 if i == 4 else 0); m = "PAL_WoodFresh" if i in (3, 8) else ("PAL_WoodDark" if i % 3 == 1 else "PAL_WoodWeathered"); x = rng.uniform(-.018, .018) + (.05 if i == 4 else 0)
        K.plank(mb, (L, w - .012, t), (x, y + w / 2, DECK_TOP - t / 2 + rng.uniform(-.002, .002)), m, rng, rot=rz(rng.uniform(-1.4, 1.4)))
        for sx in (-1, 1): K.stud(mb, (sx * .265 + rng.uniform(-.01, .01), y + w / 2 + rng.uniform(-.02, .02), DECK_TOP + .001), (0, 0, 1), .0065, .003, "PAL_MetalDark")
        y += w; i += 1
    yp = y0 + .14                                                               # Joch: zwei Pfaehle, Querholz, Seilwicklung
    for sx, top in ((-1, .56), (1, .44)):
        K.log(mb, (sx * .43, yp, -WATER_DEPTH), (sx * .445, yp + .01, top), .056, .047, rng, bend=.012); K.turn(mb, [(.047, 0), (.036, .012), (0, .016)], "PAL_WoodEnd", at((sx * .445, yp + .01, top - .002)), 11)
        for k in range(4): K.turn(mb, [(.052, -.010), (.0625, 0), (.052, .010)], "PAL_Rope", at((sx * .4345, yp + .006, DECK_TOP - .115 + k * .0185)), 11, wob=.02, rng=rng)
    K.log(mb, (-.52, yp + .075, DECK_TOP - .135), (.52, yp + .07, DECK_TOP - .13), .042, .038, rng)
    K.log(mb, (-.47, y1 - .10, DECK_TOP - .20), (.47, y1 - .12, DECK_TOP - .19), .085, .078, rng)   # Schwelle im Ufer
    for sx in (-1, 1): K.moss(mb, rng, (sx * .40, y1 - .10, DECK_TOP - .13), .055)
    # Blecheimer mit Wasser und einem Fischschwanz, Henkel haengt
    b = V((-.18, .84, DECK_TOP)); r = .115
    K.turn(mb, [(0, .004), (.092, .004), (.095, 0), (.099, .012), (.112, .10), (.1125, .108), (.118, .113), (.1185, .120), (.114, .125), (.131, .232), (.137, .238), (.137, .248), (.128, .25), (.122, .235), (.115, .18), (.112, .178, "PAL_Glass"), (0, .178)], "PAL_MetalGrey", at(b), 18)
    hz = b.z + .232; K.tube(mb, K.spline([b + V((-.137, 0, .222)), (b.x - .13, b.y - .09, hz - .055), (b.x, b.y - .165, hz - .10), (b.x + .13, b.y - .09, hz - .055), b + V((.137, 0, .222))], 5), .0045, "PAL_MetalDark", 6)
    K.cyl(mb, (b.x - .045, b.y - .164, hz - .099), (b.x + .045, b.y - .164, hz - .099), .012, mat="PAL_WoodDark", segs=8)
    for sx in (-1, 1): K.stud(mb, b + V((sx * .131, 0, .222)), (sx, 0, 0), .012, .006, "PAL_MetalDark", 8)
    f = b + V((.03, .01, .17)); K.tube(mb, [f, f + V((.012, .01, .06)), f + V((.02, .02, .105))], [.026, .019, .009], "PAL_Steel", 8)
    K.slab(mb, [(0, 0), (.045, .055), (.012, .040), (-.012, .040), (-.045, .055)], .005, "PAL_Steel", at(f + V((.02, .022, .10)), K.rx(80)))
    # Koederdose, offener Deckel, aufgeschossenes Seil am Pfahl
    K.tin(mb, (.20, .98, DECK_TOP), .042, .055, "PAL_MetalGrey", "PAL_WoolOchre", open_top=True); K.turn(mb, [(0, 0), (.044, 0), (.044, .007), (0, .009)], "PAL_MetalGrey", at((.275, .93, DECK_TOP + .001)), 14)
    for k in range(3): a = rng.uniform(0, 6); c = V((.20, .98, DECK_TOP + .046)); K.tube(mb, [c + polar(a, .02), c + polar(a + .8, .025, .012), c + polar(a + 1.7, .03, .004)], [.003, .004, .002], "PAL_Copper", 5)
    K.coil(mb, (-.24, .16, DECK_TOP), .085, .009, 4, rng=rng)
    # Astgabel vor dem Kopf, Rute mit Schnur und Schwimmer
    fx, fy, fz = .20, y0 - .27, .60; K.log(mb, (fx, fy, -WATER_DEPTH), (fx + .008, fy, fz), .028, .021, rng, bend=.012)
    for sx in (-1, 1): K.tube(mb, [(fx + .008, fy, fz - .03), (fx + .008 + sx * .05, fy, fz + .06), (fx + .008 + sx * .085, fy + .01, fz + .15 + .03 * sx)], [.020, .015, .010], "PAL_Bark", 7, cap="PAL_WoodEnd")
    butt = V((fx + .008, .52, DECK_TOP + .024)); rest = V((fx + .008, fy, fz + .02)); d = (rest - butt).normalized(); tip = butt + d * 1.98
    pts = [butt.lerp(tip, k / 8) - V((0, 0, .055 * (k / 8) ** 3)) for k in range(9)]
    K.tube(mb, pts, [.013 - .0105 * k / 8 for k in range(9)], "PAL_WoodDark", 8); K.cyl(mb, butt - d * .02, butt + d * .26, .0165, .0145, "PAL_Cork", 10)
    q = d.to_track_quat("Z", "Y").to_matrix().to_4x4(); [K.turn(mb, [(.0135, -.012), (.0155, 0), (.0135, .012)], "PAL_WoolRed", at(butt + d * s) @ q, 10) for s in (.30, .62, 1.0)]
    rc = butt + d * .20 - V((0, 0, .045)); R = at(rc, K.ry(90)); K.turn(mb, [(0, -.016), (.034, -.016), (.036, -.011), (.018, -.009), (.018, .009), (.036, .011), (.034, .016), (0, .016)], "PAL_Brass", R, 14); K.cyl(mb, rc + V((.014, 0, 0)), rc + V((.034, .018, 0)), .003, mat="PAL_MetalDark", segs=6); K.ball(mb, rc + V((.036, .019, 0)), .0075, "PAL_WoodDark"); K.tube(mb, [rc + V((0, 0, .03)), butt + d * .20], .006, "PAL_MetalDark", 6)
    fl = V((.08, -1.17, 0)); K.tube(mb, K.spline([pts[-1], pts[-1].lerp(fl, .5) + V((0, 0, -.07)), fl + V((0, 0, .11))], 5), .0016, "PAL_Paper", 3)
    K.turn(mb, [(0, -.075), (.012, -.07), (.045, -.03), (.052, 0), (.050, .012, "PAL_SignalRed"), (.040, .045), (.016, .066), (.006, .070, "PAL_WoodDark"), (.005, .125), (0, .127)], "PAL_CrateStencil", at(fl), 14)
    K.frond_plant(mb, rng, (.46, y1 - .02, .10), 7, .30, .10, "PAL_FernFrond"); K.frond_plant(mb, rng, (-.44, y1 + .0, .10), 6, .26, .09, "PAL_FernFrond")
    mb.lump(.09, (1.2, 1, .7), (.43, y1 - .28, .06), "PAL_Rock", 2, .16, rng); mb.lump(.075, (1, 1.2, .7), (-.46, y1 - .26, .06), "PAL_Rock", 2, .16, rng)
    return mb.build_object(name)

def make_all():
    return {"SM_Res_FishingSpot": fishing_spot()}
