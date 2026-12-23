"""Felsen, Totholz, Stuempfe, Blumen, Schilf, Pilze, Weiherbewuchs (ab 22.12.2026). Runde Koerper glatt, Bruchkanten scharf, dazu Moos,
Rinde, Stirnholz und Halme aus Karten. Aussenmasse und Pivot wie bisher (Streuung, Kollision). Aufruf ueber export_trees.py."""
import math, random
import bmesh, bpy
from mathutils import Matrix, Vector, noise
from stylekit import MeshBuilder
from assets_stone import fit_box, island, _cut
from assets_trees import tube, limb, trunk, polar, bend, tuft_card, UP, SINK
import surfacekit as surf

def boulder(mb, rng, c, size, tris=600, planes=9, moss=0.0, yaw=None, tilt=.12, rough=.16, ledge=.10, cracks=1, crack_w=.045, ground=None):
    """Felsblock: fein geformt (Bruchebenen, Schichtbaenke, Kluefte mit versetzten Seiten, Bruchnarben), dann auf `tris` Dreiecke
    reduziert; das Reduzieren behaelt die Bruchkanten. Kanten ueber 30 Grad scharf, der Rest glatt. moss 0..1 waehlt das Fels-Material
    (kahl, bemoost, dick bemoost); Fels und Moos zeichnet assets/shaders/boulder.gdshader ohne Naehte. Unterseite steckt im Boden."""
    fine = 6 if tris > 500 else 5 if tris > 120 else 4
    tb = bmesh.new(); bmesh.ops.create_icosphere(tb, subdivisions=fine, radius=1.0); off = Vector([rng.uniform(-50, 50) for _ in range(3)])
    unit = lambda z, a: Vector((math.cos(a) * math.sqrt(max(0, 1 - z * z)), math.sin(a) * math.sqrt(max(0, 1 - z * z)), z))
    cut = [(unit(rng.uniform(-.2, .95), i * 2.4 + rng.uniform(-.5, .5)), rng.uniform(.60, .86)) for i in range(planes)]; cut.append((unit(.97, rng.uniform(0, 6)), .66))      # oben immer eine flache Bank, sonst wird der Block zur Pyramide
    bed = (Vector((rng.uniform(-.35, .35), rng.uniform(-.35, .35), 1))).normalized(); beds = rng.uniform(2.6, 3.6); a0 = rng.uniform(0, math.tau)
    split = [(unit(rng.uniform(-.25, .25), a0 + i * 1.7), rng.uniform(-.30, .30), rng.uniform(.03, .08)) for i in range(cracks)]
    for v in tb.verts:
        d = v.co.normalized(); p = d * (1 + rough * noise.noise(d * 1.3 + off) * 1.6)
        for n, k in cut:
            e = p.dot(n) - k - .035 * noise.noise(p * 3.1 + off)
            if e > 0: p -= n * e * .96
        t = p.dot(bed) * beds + .45 * noise.noise(p * 1.4 + off) + 20; f = t - math.floor(t); side = p - bed * p.dot(bed)      # Schichtbaenke: jede steht unten vor und springt oben zurueck
        p -= side * ledge * (.35 + .65 * abs(noise.noise(Vector((math.floor(t) * 3.7, off.x, off.y))))) * min(1, f * 5) * (.5 + f * .5)
        for m, o, drop in split:
            s = p.dot(m) - o + .10 * noise.noise(p * 1.9 + off)
            if s > 0: p = p - UP * drop - m * drop * .4
            p -= d * (.16 * math.exp(-(s / crack_w) ** 2))
        p += d * (.030 * noise.noise(p * 5.0 + off) - .045 * max(0, noise.noise(p * 3.3 - off) - .22))
        if d.z < 0: g = min(1.45, 1 / math.sqrt(max(.2, 1 - d.z * d.z))); p.x *= g; p.y *= g      # Fuss laeuft senkrecht in den Boden, kein Ueberhang
        v.co = p
    R = Matrix.Rotation(rng.uniform(0, math.tau) if yaw is None else yaw, 3, "Z") @ Matrix.Rotation(rng.uniform(-tilt, tilt), 3, "X") @ Matrix.Rotation(rng.uniform(-tilt, tilt), 3, "Y")
    sx, sy, sz = [s / 2 for s in size]; c = Vector(c)
    for v in tb.verts: v.co = R @ Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    me = bpy.data.meshes.new("crag"); tb.to_mesh(me); n0 = len(tb.faces); tb.free(); ob = bpy.data.objects.new("crag", me); bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new("d", "DECIMATE"); mod.ratio = tris / n0; dg = bpy.context.evaluated_depsgraph_get(); low = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    tb = bmesh.new(); tb.from_mesh(low); bpy.data.meshes.remove(low); mi = mb._mat_index("PAL_BoulderMossy" if moss > .6 else "PAL_Boulder" if moss else "PAL_BoulderBare"); tb.normal_update()
    for v in tb.verts: v.co += c
    if ground is not None: _cut(tb, Vector((0, 0, ground)), Vector((0, 0, -1))); bmesh.ops.triangulate(tb, faces=[f for f in tb.faces if len(f.verts) > 4]); tb.normal_update()
    for f in tb.faces: f.smooth = True; f.material_index = mi
    for e in tb.edges: e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30))
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def field_stone(mb, rng, p, size, tris=140, moss=0.0, yaw=None, flat=False, cracks=0):
    """Lesestein mit ebener Standflaeche bei z = 0, sichtbare Masse = size. flat = oben waagrecht genug, um etwas darauf zu stellen; gibt die Hoehe an der Stelle p zurueck."""
    w, d, h = size; n0 = len(mb.bm.verts); boulder(mb, rng, (p[0], p[1], h * .32), (w * 1.12, d * 1.12, h * 1.62), tris, 5 if flat else 7, moss, yaw, .02 if flat else .16, .12, .05, cracks, ground=0.0)
    mb.bm.verts.ensure_lookup_table(); return max((v.co.z for v in mb.bm.verts[n0:] if math.hypot(v.co.x - p[0], v.co.y - p[1]) < min(w, d) * .3), default=h)

def sprigs(mb, rng, spots, h=.26, mat="PAL_GrassBlades"):
    """Halmbueschel am Fuss (Karten), damit nichts nackt auf dem Boden steht."""
    for x, y in spots:
        a = rng.uniform(0, math.tau); k = h * rng.uniform(.7, 1.25)
        for i in range(2): s = polar(a + i * 1.5); d = polar(a + i * 1.5 + math.pi / 2, .04); mb.strip([Vector((x, y, -.03)), Vector((x, y, k * .55)) + d, Vector((x, y, k)) + d * 2.4], s, k * 1.1, rng.randrange(4), mat, (.42, 1.15), UP)

ring = lambda rng, n, rx, ry, j=.12: [(math.cos(a) * rx * rng.uniform(1 - j, 1 + j), math.sin(a) * ry * rng.uniform(1 - j, 1 + j)) for a in [i / n * math.tau + rng.uniform(-.3, .3) for i in range(n)]]

def rock_a(name="SM_Env_RockA"):
    rng = random.Random(3); mb = MeshBuilder(); boulder(mb, rng, (-.05, 0, .20), (1.45, 1.02, .98), 1500, 11, .55, yaw=.3, cracks=2); boulder(mb, rng, (.62, -.12, .10), (.62, .60, .50), 420, 7, .3); boulder(mb, rng, (-.55, .38, .04), (.36, .30, .24), 200, 5, .2, cracks=0)
    return fit(mb.build_object(name), (-.753, .951, -.548, .566, -.26, .667))

def rock_b(name="SM_Env_RockB"):
    rng = random.Random(8); mb = MeshBuilder(); boulder(mb, rng, (.25, .05, .34), (2.15, 1.62, 1.66), 2200, 13, .4, yaw=.2, cracks=2, crack_w=.035); boulder(mb, rng, (-.80, .02, .16), (1.15, 1.25, 1.0), 900, 9, .3); boulder(mb, rng, (.7, -.80, .08), (.85, .55, .55), 420, 7, .2); boulder(mb, rng, (-1.0, -.75, .03), (.40, .34, .28), 180, 5, cracks=0)
    return fit(mb.build_object(name), (-1.346, 1.525, -1.120, .902, -.42, 1.152))

def fit(ob, b): fit_box(ob, *b); return ob

def moss_rock(name="SM_Env_MossRock"):
    rng = random.Random(14); mb = MeshBuilder(); boulder(mb, rng, (0, 0, .14), (1.15, .84, .80), 900, 7, 1.0); boulder(mb, rng, (.48, -.20, 0), (.34, .30, .30), 200, 5, .7, cracks=0)
    sprigs(mb, rng, [(-.52, .18), (.10, -.40), (.40, .24)], .20, "PAL_FernFrond"); return mb.build_object(name)

def stones(name, seed, spots, moss=.3):
    """Flache Bachkiesel und kleine Findlinge, halb versenkt. spots = [(x, y, Durchmesser, Hoehe)]"""
    rng = random.Random(seed); mb = MeshBuilder()
    for i, (x, y, d, h) in enumerate(spots): boulder(mb, rng, (x, y, 0), (d, d * rng.uniform(.68, .9), h * 2), 260 if d > .4 else 150 if d > .24 else 60, 4 if d > .24 else 2, moss if i % 3 == 0 else 0, rough=.10, ledge=.05, cracks=0)
    return mb, rng

def pond_stones(name="SM_Env_PondStones"):
    mb, rng = stones(name, 17, [(-.62, .05, .72, .26), (.10, -.06, .62, .20), (.66, .10, .60, .17), (-.18, .24, .22, .08), (.36, -.26, .24, .09)], .8); return mb.build_object(name)

def shore_stones(name="SM_Env_ShoreStonesA", seed=3, big=.42):
    r = random.Random(seed); mb, rng = stones(name, seed, [(r.uniform(-.48, .48) * (.4 + .6 * (i > 1)), r.uniform(-.24, .24), d, d * r.uniform(.22, .34)) for i, d in enumerate((big, .30, .24, .20, .17, .15, .12, .11, .09))], .5); sprigs(mb, rng, [(.42, .2)], .22); return mb.build_object(name)

def end_disc(mb, c, n, r, segs=14, mat="PAL_WoodEnd", thick=.006):
    """Schnittflaeche mit Jahrringen: duenne Scheibe knapp vor dem Stammende."""
    c, n = Vector(c), Vector(n).normalized(); mb.cone(r, r, thick, loc=tuple(c), mat=mat, segs=segs, flat=True, rot=UP.rotation_difference(n).to_matrix())

def shelf_fungus(mb, rng, p, d, r):
    """Baumschwamm: halbrunder Teller an der Rinde."""
    p, d = Vector(p), Vector(d).normalized(); mb.cone(r, r * .55, r * .34, loc=tuple(p + d * r * .25), mat="PAL_Rope", segs=9)

def toadstool(mb, rng, x, y, h, r, cap="PAL_MushroomCap", stem="PAL_CrateStencil", z=0.0, segs=12, dots=None):
    """Pilz mit gewoelbtem Hut aus Ringen und leicht gebogenem Stiel."""
    d = polar(rng.uniform(0, math.tau), h * rng.uniform(0, .18)); b = Vector((x, y, z)); t = b + d + UP * h; tube(mb, [b - UP * .015, b + d * .4 + UP * h * .5, t], [r * .30, r * .22, r * .20], 6, stem)
    n = (d * .8 + UP * h).normalized(); tube(mb, [t - n * r * .22, t - n * r * .16, t + n * r * .12, t + n * r * .38, t + n * r * .50], [r * .55, r, r * .86, r * .46, 0.0], segs, cap)
    if dots is None: dots = cap == "PAL_MushroomCap" and r > .025
    prof = ((r * .97, -.02), (r * .86, r * .12), (r * .46, r * .38), (0, r * .50)); u = n.orthogonal().normalized(); w = n.cross(u)
    for i in range(9 if dots else 0):      # weisse Tupfen wie beim Fliegenpilz: flache, geschlossene Plaettchen, die der Hutwoelbung folgen
        f = (.25, 1.15, 1.7, 1.3, 1.85, .95, 1.6, 1.25, 1.8)[i]; k = int(f); (r0, z0), (r1, z1) = prof[2 - k], prof[3 - k]; f -= k
        rr = r1 + (r0 - r1) * f; zz = z1 + (z0 - z1) * f; a = i * 2.4 + rng.uniform(-.3, .3); out = u * math.cos(a) + w * math.sin(a); p = t + out * rr + n * zz
        no = (out * (z1 - z0) + n * (r0 - r1)).normalized(); e1 = no.orthogonal().normalized(); e2 = no.cross(e1); q = r * rng.uniform(.075, .15)
        rim = [p - no * r * .05 + (e1 * math.cos(b) + e2 * math.sin(b)) * q * rng.uniform(.8, 1.15) for b in [j * math.tau / 5 for j in range(5)]]
        island(mb, rim + [p + no * r * .045, p - no * r * .1], [((j, (j + 1) % 5, 5), stem) for j in range(5)] + [(((j + 1) % 5, j, 6), stem) for j in range(5)])

def stump(name="SM_Env_StumpA"):
    """Baumstumpf: Wurzelanlauf, schraeg gesaegt mit Bruchsplittern, Jahrringe, Moos auf der Schulter, Pilze und Farn am Fuss."""
    rng = random.Random(51); mb = MeshBuilder(); ph = .4
    fl = lambda j, a: 1 + (.55, .46, .22, .06, 0, 0)[j] * (.3 + (.5 + .5 * math.cos((a - ph) * 5)) ** 1.5)
    tube(mb, [(0, 0, -.05), (0, 0, .02), (.01, 0, .14), (.02, 0, .30), (.02, .01, .50), (.02, .01, .53)], [.36, .36, .34, .32, .31, .29], 20, "PAL_Bark", rng, .05, fl); end_disc(mb, (.02, .01, .527), (.05, -.04, 1), .285, 18)
    for i in range(7): a = 2.2 + i * .13; h = .05 + .10 * math.sin(i / 6 * math.pi) * rng.uniform(.6, 1); mb.box((.035, .012, h), loc=tuple(Vector((.02, .01, .53 + h / 2 - .01)) + polar(a, .262)), mat="PAL_WoodFresh", bevel=.002, rot=Matrix.Rotation(a + math.pi / 2, 3, "Z"))
    moss_lumps(mb, rng, [(polar(a, .30, .50)) for a in (4.0, 4.5, 5.0)] + [polar(a, .47, .06) for a in (.4, 2.9)], .10)
    for i, a in enumerate((.95, 1.25, 1.05)): shelf_fungus(mb, rng, polar(a, .325, .18 + i * .085), polar(a), .075 - i * .012)
    for x, y, h, r in ((.46, -.26, .11, .05), (.52, -.18, .07, .036), (.40, -.36, .06, .03)): toadstool(mb, rng, x, y, h, r)
    sprigs(mb, rng, [(-.45, -.25), (-.2, .5), (.42, .34)], .30, "PAL_FernFrond"); return mb.build_object(name)

def moss_lumps(mb, rng, pts, r, sub=2):
    for p in pts:
        tb = bmesh.new(); bmesh.ops.create_icosphere(tb, subdivisions=sub, radius=1.0); off = Vector([rng.uniform(-9, 9) for _ in range(3)]); k = r * rng.uniform(.75, 1.3); sx, sy = rng.uniform(.9, 1.5), rng.uniform(.8, 1.2)
        for v in tb.verts: q = v.co * (1 + .28 * noise.noise(v.co * 1.8 + off)); v.co = Vector(p) + Vector((q.x * k * sx, q.y * k * sy, q.z * k * .42))
        mi = mb._mat_index("PAL_Moss")
        for f in tb.faces: f.smooth = True; f.material_index = mi
        tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def fallen(mb, rng, x0, x1, r, axis_z, segs=16, stubs=5, moss=7):
    """Liegender Stamm entlang X: leicht krumm, Rinde, Aststummel, Jahrringe an beiden Enden, Moos auf dem Ruecken."""
    n = 7; P = [Vector((x0 + (x1 - x0) * i / (n - 1), .05 * math.sin(i * 1.1), axis_z + .015 * math.sin(i * 1.7))) for i in range(n)]; R = [r * (1.10 - .22 * i / (n - 1)) for i in range(n)]
    tube(mb, P, R, segs, "PAL_Bark", rng, .05); end_disc(mb, P[0] - Vector((.004, 0, 0)), P[0] - P[1], R[0] * .90, segs); end_disc(mb, P[-1] + Vector((.004, 0, 0)), P[-1] - P[-2], R[-1] * .90, segs)
    for i in range(stubs):
        t = (i + rng.uniform(.3, .7)) / stubs; k = t * (n - 1); a = P[int(k)].lerp(P[min(int(k) + 1, n - 1)], k % 1); d = Vector((rng.uniform(.2, .5), rng.choice((-1, 1)) * rng.uniform(.4, .9), rng.uniform(.2, .9))).normalized(); L = rng.uniform(.18, .42); tube(mb, [a + d * r * .6, a + d * (r + L * .6), a + d * (r + L) + UP * .04], [.045, .034, .026], 6, "PAL_Bark"); end_disc(mb, a + d * (r + L) + UP * .04, d, .024, 6)
    moss_lumps(mb, rng, [Vector((x0 + (x1 - x0) * rng.uniform(.08, .92), rng.uniform(-.4, .4) * r, axis_z + r * rng.uniform(.80, .92))) for _ in range(moss)], r * .42)

def log(name="SM_Env_LogA"):
    rng = random.Random(61); mb = MeshBuilder(); fallen(mb, rng, -1.5, 1.5, .235, .20)
    for i, (x, a) in enumerate(((-.5, .5), (-.36, .7), (.55, -.6), (.68, -.4))): shelf_fungus(mb, rng, (x, math.sin(1.1 + a) * .23 * (1 if i < 2 else -1), .24 + .05 * i % .1), (0, 1 if i < 2 else -1, .2), .06)
    for x, y, h, r in ((-.9, -.32, .10, .045), (-.82, -.38, .07, .034), (.9, .32, .09, .042)): toadstool(mb, rng, x, y, h, r)
    sprigs(mb, rng, [(-1.2, .3), (.2, -.33), (1.1, -.28)], .30, "PAL_FernFrond"); return mb.build_object(name)

def res_fallen_tree(name="SM_Res_FallenTree"):
    """Sammelstelle: liegender Stamm auf zwei Unterlagen, frisch angesaegt, Spaene, Axtkerben."""
    rng = random.Random(7); mb = MeshBuilder(); fallen(mb, rng, -1.2, 1.2, .285, .36, 18, 4, 4)
    for x in (-.72, .62): tube(mb, [(x, -.40, .055), (x + .04, .40, .055)], [.06, .055], 9, "PAL_Bark", rng, .04); end_disc(mb, (x, -.404, .055), (0, -1, 0), .054, 9); end_disc(mb, (x + .04, .404, .055), (0, 1, 0), .05, 9)
    for i in range(16): p = polar(rng.uniform(0, math.tau), rng.uniform(.05, .34)); mb.box((rng.uniform(.03, .07), .018, .006), loc=(p.x + 1.0, p.y - .15, .006 + .004 * (i % 3)), mat="PAL_WoodFresh", bevel=.001, rot=Matrix.Rotation(rng.uniform(0, 3), 3, "Z"))
    ob = mb.build_object(name); return fit(ob, (-1.23, 1.23, -.43, .43, -.03, .72))

def res_boulder(name="SM_Res_Boulder"):
    """Sammelstelle: grosser Findling mit frischem Bruch, daneben abgeschlagene Brocken. Kreidemarke vom Vorgaenger."""
    rng = random.Random(5); mb = MeshBuilder(); boulder(mb, rng, (.02, .04, .34), (1.22, 1.05, 1.12), 1900, 12, .25, yaw=.5, cracks=2)
    for x, y, d in ((-.42, -.46, .26), (.20, -.52, .20), (.48, -.42, .28), (.02, -.44, .13), (-.18, -.54, .11), (.34, -.55, .10)): boulder(mb, rng, (x, y, d * .22 - .19), (d, d * .8, d * .7), 130 if d > .18 else 60, 6, 0, rough=.08, ledge=.05, cracks=0)
    return fit(mb.build_object(name), (-.65, .65, -.60, .60, -.04, .90))

def snag(name="SM_Env_SnagA"):
    """Duerrer Baum: kraeftiger silbriger Stamm mit abgebrochenem, gesplittertem Wipfel, unten noch in der Rinde, die in Platten abblaettert, zwei Spechthoehlen,
    Stummel und kahle Aeste, Baumschwaemme am Fuss."""
    rng = random.Random(71); mb = MeshBuilder(); wood = "PAL_WoodWeathered"; H = 6.3
    ax = [(0, 0, 0), (.10, .04, 2.2), (-.05, .13, 4.4), (.12, .06, 6.6)]; yaw = 0
    def bole(r, top, mat):      # stumpfer Stamm mit Wurzelanlauf, oben offen abgebrochen statt spitz
        f0 = {0: 1.0, 1: .80, 2: .42, 3: .13, 4: .03}; zs = [0, .02, .16, .42, .9] + [.9 + (top - .9) * (i + 1) / 5 for i in range(5)]; rr = lambda z: r * (1 - .42 * z / H)
        tube(mb, [bend(ax, z) - UP * (.05 if k == 0 else 0) for k, z in enumerate(zs)], [rr(z) for z in zs], 12, mat, rng, .06, lambda j, a: 1 + f0.get(j, 0) * (.35 + 1.2 * (.5 + .5 * math.cos((a - .7) * 5)) ** 1.6)); return rr
    rad = bole(.285, H, wood)
    out = lambda a, z, k=1.0: bend(ax, z) + polar(a, rad(z) * k)
    # Wipfel: Splitter im Kranz, auf der Bruchseite lang, dazwischen kurze
    for i in range(11):
        a = i / 11 * math.tau; L = .16 + .62 * max(0, math.cos(a - 1.1)) ** 1.5 + rng.uniform(0, .12); c = out(a, H - .06, .62)
        mb.box((.085, .035, L), loc=tuple(c + UP * (L / 2 - .05)), mat=wood if i % 3 else "PAL_WoodRaw", bevel=.004, rot=Matrix.Rotation(a - math.pi / 2, 3, "Z") @ Matrix.Rotation(rng.uniform(-.05, .14), 3, "X") @ Matrix.Rotation(rng.uniform(-.09, .09), 3, "Y"))
    # Rinde: Mantel um den Fuss, oben in ungleich hohen Platten, einzelne haengen schraeg
    bole(.318, 1.75, "PAL_Bark")
    for i in range(15):
        a = i / 15 * math.tau + rng.uniform(-.06, .06); L = rng.uniform(.45, 1.25); z = 1.60 + L / 2
        mb.box((.155, .034, L), loc=tuple(out(a, z, 1.0) + polar(a, .022)), mat="PAL_Bark", bevel=.006, rot=Matrix.Rotation(a - math.pi / 2, 3, "Z") @ Matrix.Rotation(rng.uniform(-.075, -.01), 3, "X") @ Matrix.Rotation(rng.uniform(-.05, .05), 3, "Y"))
    for a, z, L in ((.6, 3.7, .62), (2.9, 4.4, .50), (4.4, 3.4, .74)):
        mb.box((.13, .030, L), loc=tuple(out(a, z, 1.0) + polar(a, .018)), mat="PAL_Bark", bevel=.006, rot=Matrix.Rotation(a - math.pi / 2, 3, "Z") @ Matrix.Rotation(-.06, 3, "X"))
    # Spechthoehlen: heller Ring um ein dunkles Loch
    for a, z, r in ((5.35, 3.75, .062), (5.05, 4.75, .050)):
        c = out(a, z, 1.0); n = polar(a); t = polar(a + math.pi / 2); ring_ = [c + n * .004 + (t * math.cos(q) + UP * 1.25 * math.sin(q)) * r for q in [k / 9 * math.tau for k in range(10)]]
        tube(mb, ring_, [.017] * 10, 5, "PAL_WoodRaw"); tube(mb, [c - n * .03, c + n * .007], [r * 1.02, r * 1.02], 9, "PAL_WoodCharred", cap="PAL_WoodCharred")
    # Aeste: unten dicke Stummel, oben lange, gebogene
    for i in range(5): z = 2.5 + i * .62; yaw += 2.2; limb(mb, rng, bend(ax, z), polar(yaw) + UP * .25, rad(z) + rng.uniform(.12, .30), rad(z) * .42, 7, wood, .1, 2, .8)
    for i in range(10):
        z = 2.9 + i * .33; yaw += 2.4; L = rng.uniform(.9, 1.9) * (1.1 - i * .03); P = limb(mb, rng, bend(ax, z), polar(yaw) + UP * rng.uniform(-.1, .5), L, rad(z) * .30, 6, wood, rng.uniform(-.2, .5), 4, .08)
        if i % 2: limb(mb, rng, P[2], (P[3] - P[2]).normalized() + polar(yaw + 1.2) * .8, L * .42, rad(z) * .13, 4, wood, .2, 2, .05)
    for i in range(4): shelf_fungus(mb, rng, polar(.7 + i * .22, .325, .75 + i * .26), polar(.7 + i * .22), .15 - .02 * i)
    moss_lumps(mb, rng, [polar(a, .37, .05) for a in (.2, 1.6, 2.6, 3.7, 4.7)], .16); return mb.build_object(name)

def branch_pile(name="SM_Env_BranchPile"):
    """Reisig: gebogene, verzweigte Aeste uebereinander, ein paar noch mit duerrem Laub."""
    rng = random.Random(33); mb = MeshBuilder()
    for i in range(9): a = rng.uniform(-.7, .7) + (i % 2) * 1.2; c = Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), .03 + i * .022)); d = polar(a); L = rng.uniform(.9, 1.5); s = polar(a + math.pi / 2); tube(mb, [c - d * L / 2, c - d * L * .15 + s * .05 + UP * .02, c + d * L * .2 - s * .03 + UP * .03, c + d * L / 2 + UP * rng.uniform(0, .10)], [.030, .026, .018, .006], 6, "PAL_Bark" if i % 3 else "PAL_WoodWeathered"); q = c + d * L * .1; tube(mb, [q, q + (d + s * rng.choice((-1, 1)) * .9).normalized() * L * .28 + UP * .05], [.014, .004], 4, "PAL_Bark")
    for _ in range(4): tuft_card(mb, rng, Vector((rng.uniform(-.5, .5), rng.uniform(-.4, .4), .14)), .34, "PAL_LeafAutumn", UP, (.6, 1.1))
    return mb.build_object(name)

def bloom(name, cells, n=4, H=.42, spread=.13, seed=5):
    """Blumenbueschel: gekreuzte Karten mit ganzen Pflanzen (Atlas bloom: 0 Margerite, 1 Mohn, 2 Glockenblume, 3 Hahnenfuss)."""
    rng = random.Random(seed); mb = MeshBuilder()
    for i in range(n):
        a = i * 2.4 + rng.uniform(-.3, .3); c = polar(a, spread * (i > 0) * rng.uniform(.6, 1)); h = H * rng.uniform(.78, 1.12); cell = cells[i % len(cells)]
        for k in range(2): s = polar(a + k * math.pi / 2); lean = polar(a + rng.uniform(-1, 1), h * .10); mb.strip([c - UP * .02, c + UP * h * .5 + lean * .3, c + UP * h + lean], s, h * 1.0, cell, "PAL_Bloom", (.62, 1.16), UP)
    return mb.build_object(name)

def mushroom_group(name="SM_Env_MushroomsA", seed=41):
    rng = random.Random(seed); mb = MeshBuilder()
    for x, y, h, r in ((0, 0, .15, .072), (.10, .05, .10, .052), (-.09, .06, .11, .050), (.03, -.11, .075, .040), (-.06, -.08, .05, .028)): toadstool(mb, rng, x, y, h, r)
    sprigs(mb, rng, [(.08, -.08)], .16); return mb.build_object(name)

def mushroom_ring(name="SM_Env_MushroomRing", seed=17):
    rng = random.Random(seed); mb = MeshBuilder()
    for i in range(12): a = i / 12 * math.tau + rng.uniform(-.15, .15); r = .40 * rng.uniform(.86, 1.06); toadstool(mb, rng, math.cos(a) * r, math.sin(a) * r, rng.uniform(.05, .11), rng.uniform(.026, .046), "PAL_Rope" if i % 4 else "PAL_WoodWeathered", segs=7)
    return mb.build_object(name)

def cone(mb, rng, p, L=.085, r=.021):
    """Fichtenzapfen, liegt auf dem Boden: Spindel aus versetzten Schuppenringen."""
    d = polar(rng.uniform(0, math.tau)); a = Vector(p) + UP * r * .8; tube(mb, [a + d * L * t for t in (0, .12, .35, .37, .62, .64, .86, 1)], [.004, r * .8, r * 1.05, r * .9, r, r * .8, r * .62, .003], 7, "PAL_WoodWeathered", rng, .10)

def twig(mb, rng, p, L):
    """Duerres Zweiglein am Boden mit einer Gabel."""
    a = rng.uniform(0, math.tau); d = polar(a); s = polar(a + math.pi / 2); c = Vector(p); m = c + d * L * .45 + s * rng.uniform(-.03, .03) + UP * .015
    tube(mb, [c, m, c + d * L + UP * rng.uniform(.005, .05)], [.009, .007, .002], 4, "PAL_Bark"); tube(mb, [m, m + (d + s * rng.choice((-1, 1)) * .9).normalized() * L * .4 + UP * .03], [.005, .002], 3, "PAL_Bark")

def litter(name="SM_Env_LitterA", seed=51, cones=7, twigs=6, sprays=5, leaves=6, moss=2, R=.62):
    """Waldstreu: Zapfen, Zweiglein, abgefallene Nadelzweige und Blaetter flach am Boden, dazwischen Mooskissen. Haelt sich unter 12 cm."""
    rng = random.Random(seed); mb = MeshBuilder(); at = lambda k=1.0: polar(rng.uniform(0, math.tau), R * k * math.sqrt(rng.random()))
    for _ in range(sprays):
        c = at(); a = rng.uniform(0, math.tau); d = polar(a); L = rng.uniform(.34, .55); mb.strip([c + UP * .012, c + d * L * .5 + UP * .045, c + d * L + UP * .012], polar(a + math.pi / 2), L * .55, rng.randrange(4), "PAL_FirBough", (.55, .95), UP)
    for _ in range(leaves): c = at(1.1); tuft_card(mb, rng, c + UP * .02, rng.uniform(.09, .15), "PAL_LeafAutumn", UP, (.38, .72), None, .18)
    [twig(mb, rng, at() + UP * .012, rng.uniform(.22, .46)) for _ in range(twigs)]; [cone(mb, rng, at(.9), rng.uniform(.065, .10)) for _ in range(cones)]
    moss_lumps(mb, rng, [at(.7) - UP * .01 for _ in range(moss)], .13)
    return mb.build_object(name)

def moss_bed(name="SM_Env_MossBed", seed=61):
    """Moosteppich: flache, ineinander laufende Kissen, darauf junge Farnspitzen, zwei Pilzchen und ein Zapfen."""
    rng = random.Random(seed); mb = MeshBuilder(); moss_lumps(mb, rng, [polar(i * 2.4 + rng.uniform(-.3, .3), .17 * math.sqrt(i), -.022) for i in range(9)], .19)
    sprigs(mb, rng, [polar(a, r)[:2] for a, r in ((.4, .34), (2.2, .42), (3.9, .30), (5.3, .45))], .20, "PAL_FernFrond"); toadstool(mb, rng, .12, -.16, .075, .034, z=.05); toadstool(mb, rng, .19, -.11, .055, .024, z=.04); cone(mb, rng, (-.22, -.24, .02))
    return mb.build_object(name)

def blueberry(name="SM_Env_Blueberry", seed=71, n=44, R=.56, H=.25):
    """Heidelbeerkraut: niedriger, dichter Teppich aus kleinen Laubkarten auf duennen Stielen, ein paar blaue Beeren."""
    rng = random.Random(seed); mb = MeshBuilder()
    for i in range(n):
        r = R * math.sqrt((i + .5) / n); a = i * 2.4 + rng.uniform(-.2, .2); h = H * rng.uniform(.62, 1.05) * (1 - .45 * (r / R) ** 2); c = polar(a, r, h); v = (polar(a, r / R * .7) + UP).normalized(); b = .52 + .55 * h / H
        tuft_card(mb, rng, c, rng.uniform(.17, .25), "PAL_LeafBush", v, (b * .66, b * 1.12), None, .5)
        if i % 4 == 0: q = polar(a, r * .8); tube(mb, [q - UP * .02, c], [.005, .002], 3)
        if i % 5 == 1:
            tb = bmesh.new(); bmesh.ops.create_icosphere(tb, subdivisions=1, radius=.013); bmesh.ops.translate(tb, vec=c + v * .02 + polar(a + 1, .03), verts=tb.verts); mi = mb._mat_index("PAL_BerryBlue")
            for f in tb.faces: f.smooth = True; f.material_index = mi
            tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)
    return mb.build_object(name)

def reeds(name="SM_Env_ReedsA", seed=11, H=1.55, n=11, tails=5, R=(.36, .34), depth=.40):
    """Schilf im Wasser: Halmkarten, dazwischen Rohrkolben auf runden Stielen, einzelne geknickt. Fuss auf Tiefe `depth`."""
    rng = random.Random(seed); mb = MeshBuilder()
    for i in range(n):
        a = i * 2.4; f = math.sqrt((i + .4) / n); c = Vector((math.cos(a) * R[0] * f, math.sin(a) * R[1] * f, -depth)); h = (H * .92 + depth) * rng.uniform(.72, 1.08); s = polar(rng.uniform(0, math.pi)); d = polar(a, h * .10); mb.strip([c, c + UP * h * .55 + d * .4, c + UP * h + d * 1.6], s, h * .52, rng.randrange(4), "PAL_GrassBlades" if i % 3 else "PAL_ReedDry", (.40, 1.15), UP)
    for i in range(tails):
        a = i * 2.4 + 1; f = math.sqrt((i + .5) / tails) * .8; c = Vector((math.cos(a) * R[0] * f, math.sin(a) * R[1] * f, -depth)); h = H * rng.uniform(.82, 1.15) + depth; d = polar(a, h * rng.uniform(.03, .10)); t = c + UP * h + d; u = (UP * h * .5 + d * .7).normalized(); tube(mb, [c, c + UP * h * .55 + d * .3, t], [.011, .009, .007], 5, "PAL_GrassDry"); tube(mb, [t - u * .02, t, t + u * .17, t + u * .19], [.010, .026, .026, .008], 9, "PAL_Bark"); tube(mb, [t + u * .18, t + u * .30], [.006, 0.0], 4, "PAL_GrassDry")
    return mb.build_object(name)

def lily_pads(name="SM_Env_LilyPads", seed=5):
    """Seerosen: runde Blaetter mit Kerbe und leicht aufgebogenem Rand, eine offene Bluete aus drei Blattkraenzen, eine Knospe."""
    rng = random.Random(seed); mb = MeshBuilder()
    def pad(x, y, r, mat):
        n = 20; a0 = rng.uniform(0, math.tau); top = [Vector((x, y, .010))]; low = [Vector((x, y, .002))]
        for i in range(n + 1): a = a0 + .16 + (math.tau - .32) * i / n; q = r * (1 + .03 * math.sin(a * 5)); top += [Vector((x, y, .008)) + polar(a, q * .6), Vector((x, y, .016 + .008 * math.sin(a * 3))) + polar(a, q)]; low += [Vector((x, y, .002)) + polar(a, q)]
        tb = bmesh.new(); T = [tb.verts.new(v) for v in top]; B = [tb.verts.new(v) for v in low]; mi, mu = mb._mat_index(mat), mb._mat_index("PAL_Leaf"); F = []
        for i in range(n): a, b, c, d = T[1 + 2 * i], T[2 + 2 * i], T[4 + 2 * i], T[3 + 2 * i]; F += [((T[0], a, d), mi), ((a, b, c, d), mi), ((b, B[1 + i], B[2 + i], c), mi), ((B[0], B[2 + i], B[1 + i]), mu)]
        F += [((T[0], B[0], B[1], T[2], T[1]), mi), ((T[0], T[1 + 2 * n], T[2 + 2 * n], B[1 + n], B[0]), mi)]
        for f, m in F: g = tb.faces.new(f); g.material_index = m; g.smooth = False
        bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)
    for i, (x, y, r) in enumerate(((-.30, .18, .27), (.28, .26, .24), (.02, -.24, .28), (-.46, -.26, .15), (.48, -.16, .16), (.0, .46, .12))): pad(x, y, r, "PAL_Leaf" if i % 3 else "PAL_Moss")
    c = Vector((.20, .0, .02))
    for lay, (k, L, up) in enumerate(((7, .115, .28), (6, .095, .75), (4, .070, 1.25))):
        for i in range(k): a = (i + lay * .5) / k * math.tau; d = polar(a); s = Vector((-d.y, d.x, 0)); u = (d * math.cos(up) + UP * math.sin(up)); w = (UP * math.cos(up) - d * math.sin(up)); m = c + u * L * .5; mb.box((L, L * .42, .008), loc=tuple(m + u * .01), mat="PAL_FlowerWhite", bevel=.003, rot=Matrix((u, s, w)).transposed())
    tube(mb, [c + UP * .01, c + UP * .05, c + UP * .065], [.026, .024, .010], 9, "PAL_FlowerYellow"); tube(mb, [(-.18, -.02, 0), (-.18, -.02, .05), (-.18, -.02, .11), (-.18, -.02, .15)], [.012, .030, .026, 0], 8, "PAL_FlowerWhite"); return mb.build_object(name)

BUILD = {"SM_Env_RockA": rock_a, "SM_Env_RockB": rock_b, "SM_Env_MossRock": moss_rock, "SM_Env_PondStones": pond_stones, "SM_Env_ShoreStonesA": lambda n: shore_stones(n, 3), "SM_Env_ShoreStonesB": lambda n: shore_stones(n, 9, .34),
         "SM_Res_Boulder": res_boulder, "SM_Env_StumpA": stump, "SM_Env_LogA": log, "SM_Res_FallenTree": res_fallen_tree, "SM_Env_SnagA": snag, "SM_Env_BranchPile": branch_pile,
         "SM_Env_FlowersA": lambda n: bloom(n, (0, 0, 3), 5, .44, .16, 5), "SM_Env_FlowersB": lambda n: bloom(n, (2, 2, 0), 5, .42, .16, 8), "SM_Env_FlowersC": lambda n: bloom(n, (1, 1, 1, 0), 5, .46, .16, 12),
         "SM_Env_FlowerPatchA": lambda n: bloom(n, (0,), 3, .30, .10, 31), "SM_Env_FlowerPatchB": lambda n: bloom(n, (3, 0), 3, .28, .10, 32), "SM_Env_FlowerPatchC": lambda n: bloom(n, (2, 3), 3, .32, .10, 33),
         "SM_Env_LitterA": litter, "SM_Env_LitterB": lambda n: litter(n, 57, 4, 8, 3, 11, 1, .70), "SM_Env_MossBed": moss_bed, "SM_Env_Blueberry": blueberry, "SM_Env_BlueberryB": lambda n: blueberry(n, 77, 28, .42, .20),
         "SM_Env_MushroomsA": mushroom_group, "SM_Env_MushroomRing": mushroom_ring, "SM_Env_LilyPads": lily_pads,
         "SM_Env_ReedsA": reeds, "SM_Env_ReedsB": lambda n: reeds(n, 14, .85, 12, 2, (.46, .5)), "SM_Env_ReedClump": lambda n: reeds(n, 31, 1.6, 17, 8, (.68, .42))}
