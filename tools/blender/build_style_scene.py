"""Stil-Szene v2: Turm auf der Kuppe 'Lookout Knob', dichter Tannenwald, Serpentinenweg, Abes Pickup, Strommast,
Berg im Hintergrund, warmes Abendlicht + Luftperspektive (Dunst per Shader-Mix nach Kameradistanz).
Zustaende: ruin (heruntergekommen, Spielstart) und restored (Zielbild Turmstufe 4).
Aufruf: python3 tools/blender/build_style_scene.py [--samples 48] [--res 1280x720] [--shots gamecam,hero_ruin,hero_restored]"""
import argparse, json, math, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy, bmesh
import mathutils.noise as N
from mathutils import Vector, Euler
import stylekit as sk
import assets_style as A

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "art" / "style_scene"
FOG = "#EDC39A"; FOG_K = 420.0   # Dunstfarbe (Abend) und Sichtweite-Konstante in m

# ------------------------------------------------------------------ Assets
def make_assets(export=True):
    sk.clear_scene()
    obs = [A.fir("SM_Env_FirA", "A"), A.fir("SM_Env_FirB", "B"),
           A.fir("SM_Env_FirC", "C"), A.rock("SM_Env_RockA"), A.rock("SM_Env_RockB", seed=8, size=2.4),
           A.supply_crate(), A.tower_frame("SM_Bld_TowerFrame", restored=True), A.tower_frame("SM_Bld_TowerFrameRuin", restored=False),
           A.stair_well("SM_Bld_StairWell", restored=True), A.stair_well("SM_Bld_StairWellRuin", restored=False),
           A.stair_flight("SM_Bld_StairFlight"), A.stair_flight("SM_Bld_StairFlightBroken", broken=True),
           A.stair_flight("SM_Bld_StairFlightBrokenB", broken=True, missing=(1, 5, 9), tilted=(4,)),
           A.deck_cell(), A.wall_window_large(), A.wall_window_large("SM_Bld_WallWindowLargeDamaged", damaged=True),
           A.window_cross(), A.window_cross("SM_Bld_WindowCrossBroken", broken=True), A.window_boards(),
           A.roof_pyramid(), A.roof_pyramid("SM_Bld_RoofPyramidHoles", holes=[(0, 2, 0), (0, 3, 0), (0, 4, 2), (1, 1, 1), (3, 3, 1), (3, 2, 2)]),
           A.railing_wood(), A.antenna_mast(), A.antenna_mast("SM_Bld_AntennaMastFallen", fallen=True), A.utility_pole(), A.pickup(), A.bush()]
    if export:
        for ob in obs: sk.export_asset(ob, OUT / "glb")
    for ob in obs: ob.hide_render = True; ob.location.x += 5000
    return {o.name: o for o in obs}

def inst(src, name, loc, rot_z=0.0, scale=1.0, mats=None, rot=None):
    ob = bpy.data.objects.new(name, src.data); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = rot or (0, 0, math.radians(rot_z)); ob.scale = (scale,) * 3
    if mats:
        for slot in ob.material_slots:
            nm = slot.material.name if slot.material else None
            if nm in mats: slot.link = "OBJECT"; slot.material = mats[nm]
    return ob

# ------------------------------------------------------------------ Gelaende
SUMMIT = 32.0
def road_pts():
    """Serpentine vom Kuppenfuss (Sueden) zur Lichtung, Kehren links/rechts."""
    pts = [Vector((0, -150, 0))]
    for k in range(5):
        y = -130 + k * 22; x = -34 if k % 2 == 0 else 34
        pts.append(Vector((x, y, 0)))
    pts += [Vector((-14, -26, 0)), Vector((-6, -14, 0)), Vector((-2, -8, 0))]
    return pts
ROAD = None
def road_dist(x, y):
    best = 1e9; p = Vector((x, y, 0))
    for a, b in zip(ROAD[:-1], ROAD[1:]):
        ab = b - a; t = max(0, min(1, (p - a).dot(ab) / max(ab.length_squared, 1e-6)))
        best = min(best, (a + ab * t - p).length)
    return best

def height(x, y):
    r = math.hypot(x, y)
    t = min(1.0, max(0.0, (r - 15) / 62)); hill = SUMMIT * (1 - (3 * t * t - 2 * t * t * t))
    n = N.noise(Vector((x * 0.02, y * 0.02, 0.3))) * 2.2 + N.noise(Vector((x * 0.08, y * 0.08, 2))) * 0.4
    n *= min(1.0, max(0.0, (r - 14) / 12))
    far = max(0.0, y - 160) * 0.18
    return hill + n + far

def ground(size=520, seg=420):
    me = bpy.data.meshes.new("Ground"); bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=seg, y_segments=seg, size=size / 2)
    for v in bm.verts: v.co.z = height(v.co.x, v.co.y)
    mats = [sk.material("PAL_Grass"), sk.material("PAL_Dirt"), sk.material("PAL_GrassDry"), sk.material("PAL_PinNeedleDark")]
    for f in bm.faces:
        c = f.calc_center_median(); r = math.hypot(c.x, c.y)
        if r < 8.5 + N.noise(Vector((c.x * .3, c.y * .3, 1))) * 2: f.material_index = 1
        elif r < 170 and road_dist(c.x, c.y) < 1.6: f.material_index = 1
        elif r > 17: f.material_index = 3
        else: f.material_index = 2 if N.noise(Vector((c.x * .08, c.y * .08, 9))) > 0.2 else 0
        f.smooth = True
    bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    ob = bpy.data.objects.new("Ground", me); bpy.context.scene.collection.objects.link(ob)

def mountain():
    mb = sk.MeshBuilder(); rng = random.Random(21)
    mb.lump(520, scale=(1.6, 0.6, 0.62), loc=(-150, 1500, 0), mat="PAL_RockDark", subdiv=2, jitter=0.07, rng=rng)
    mb.lump(380, scale=(1.4, 0.6, 0.55), loc=(650, 1700, 0), mat="PAL_RockDark", subdiv=2, jitter=0.08, rng=rng)
    mb.build_object("BG_Mountains")

def forest(a):
    rng = random.Random(9); srcs = [a["SM_Env_FirA"], a["SM_Env_FirB"], a["SM_Env_FirC"]]
    sp = 3.4; n = 0
    for gx in range(-75, 76):
        for gy in range(-75, 90):
            x = gx * sp + rng.uniform(-1.2, 1.2); y = gy * sp + rng.uniform(-1.2, 1.2); r = math.hypot(x, y)
            if r < 17 or r > 250: continue
            if r < 170 and road_dist(x, y) < 4.2: continue
            if (x + 6) ** 2 + (y + 30) ** 2 < 40: continue
            if rng.random() < 0.08: continue
            if r < 30 and rng.random() < 0.55: continue          # felsige Kuppe: lichter, kleinere Baeume
            src = srcs[0] if rng.random() < 0.5 else (srcs[1] if rng.random() < 0.6 else srcs[2])
            sc = rng.uniform(0.55, 0.8) if r < 30 else rng.uniform(0.8, 1.25)
            inst(src, f"Tree{n}", (x, y, height(x, y) - 0.15), rot_z=rng.uniform(0, 360), scale=sc); n += 1
    for i in range(70):
        ang = rng.uniform(0, math.tau); r = rng.uniform(10, 140); x, y = math.cos(ang) * r, math.sin(ang) * r
        if r < 170 and road_dist(x, y) < 3: continue
        inst(a["SM_Env_RockA" if rng.random() < 0.7 else "SM_Env_RockB"], f"Rock{i}", (x, y, height(x, y) - 0.1), rot_z=rng.uniform(0, 360), scale=rng.uniform(0.6, 1.6))
    for i in range(260):   # Unterholz: Buesche an Weg- und Lichtungsraendern
        ang = rng.uniform(0, math.tau); r = rng.uniform(9, 60); x, y = math.cos(ang) * r, math.sin(ang) * r
        if road_dist(x, y) < 2.4: continue
        inst(a["SM_Env_BushA"], f"Bush{i}", (x, y, height(x, y) - 0.05), rot_z=rng.uniform(0, 360), scale=rng.uniform(0.7, 1.5))
    for i, (x, y, s) in enumerate([(9, -6, 1.3), (-10, 5, 1.0), (7, 9, 0.8), (-12, -4, 1.4), (13, 2, 0.9)]):
        inst(a["SM_Env_RockB"], f"KnobRock{i}", (x, y, height(x, y) - 0.2), rot_z=40 * i, scale=s)
    return n

# ------------------------------------------------------------------ Turm
def tower(a, state, z0=None, with_pole=True):
    Z0 = SUMMIT if z0 is None else z0; ruin = state == "ruin"
    if ruin:
        A_ = sk.material("PAINT_A.faded_red", "#8C5446"); B_ = sk.material("PAINT_B.faded_cream", "#CFC3AA")
    else:
        A_ = sk.material("PAINT_A.barn_red", "#9E3B2C"); B_ = sk.material("PAINT_B.cream", "#EFE6CF")
    deck = sk.material("PAINT_A.deck_weathered" if ruin else "PAINT_A.deck_honey", "#8E7A66" if ruin else "#B98552")
    # Dielenstreifen am Treppenloch: gehoert zum Kern, sieht aus wie die Startboeden der Huelle
    rgb = json.loads((Path(__file__).resolve().parents[2] / "data" / "tuning.json").read_text(encoding="utf-8"))["build"]["place"]["start_paint"]["floor_a"]
    start = sk.material("PAINT_A.start_floor", "#" + "".join(f"{round(c * 255):02X}" for c in rgb[:3]))
    P = {"PAINT_A": A_, "PAINT_B": B_}; D = {"PAINT_A": deck, "PAINT_B": B_}
    inst(a["SM_Bld_TowerFrameRuin" if ruin else "SM_Bld_TowerFrame"], "TowerFrame", (0, 0, Z0))
    inst(a["SM_Bld_StairWellRuin" if ruin else "SM_Bld_StairWell"], "StairWell", (A.WELL_PIVOT[0], A.WELL_PIVOT[1], Z0 + A.WELL_PIVOT[2]), mats={"PAINT_A": start})
    inst(a["SM_Bld_StairFlight"], "Flight1", (-1.5, -0.5, Z0))
    inst(a["SM_Bld_StairFlightBroken" if ruin else "SM_Bld_StairFlight"], "Flight2", (1.5, 0.5, Z0 + 3.045), rot_z=180)
    inst(a["SM_Bld_StairFlightBrokenB" if ruin else "SM_Bld_StairFlight"], "Flight3", (-1.5, -0.65, Z0 + 6.045))
    Z = Z0 + 9.045; rng = random.Random(5)
    # Treppenloch ueber dem ganzen dritten Lauf: Wo der Lauf weniger als 2 m unter dem Kabinenboden liegt, darf keine
    # Diele sein, sonst stoesst man mit dem Kopf an (User-Befund 21.12.2026).
    hatch = {(-1, -1), (0, -1), (1, -1), (-1, 0), (0, 0), (1, 0)}
    rotten = {(-2, 1), (2, -2), (-1, 2)} if ruin else set()
    for cx in range(-3, 4):
        for cy in range(-3, 4):
            if (cx, cy) in hatch or (cx, cy) in rotten: continue
            ring = max(abs(cx), abs(cy)) == 3
            if ruin and ring and rng.random() < 0.42: continue
            inst(a["SM_Bld_DeckCell"], f"Deck_{cx}_{cy}", (cx, cy, Z), rot_z=90, mats=D)
    k = 0
    for side, (nx, ny, rz) in enumerate([(0, -1, 0), (1, 0, 90), (0, 1, 180), (-1, 0, 270)]):
        for i in range(5):
            t = -2 + i
            x = nx * 2.5 + (t if ny != 0 else 0); y = ny * 2.5 + (t if nx != 0 else 0)
            dmg = ruin and (side, i) in {(0, 3), (1, 1), (3, 4)}
            inst(a["SM_Bld_WallWindowLargeDamaged" if dmg else "SM_Bld_WallWindowLarge"], f"Wall{k}", (x, y, Z), rot_z=rz, mats=P)
            if ruin:
                c = (side * 5 + i) % 7
                ins = "SM_Bld_WindowCross" if c == 0 else ("SM_Bld_WindowBoardsLarge" if c in (2, 5) else "SM_Bld_WindowCrossBroken")
            else:
                ins = "SM_Bld_WindowCross"
            inst(a[ins], f"Win{k}", (x, y, Z + 0.95), rot_z=rz, mats=P if ins != "SM_Bld_WindowBoardsLarge" else {"PAINT_A": deck}); k += 1
    inst(a["SM_Bld_RoofPyramidHoles" if ruin else "SM_Bld_RoofPyramid"], "Roof", (0, 0, Z0 + 9.0 + 2.445 + 0.14),
         mats={"PAINT_A": sk.material("PAINT_A.roof_old" if ruin else "PAINT_A.roof", "#6A6058" if ruin else "#63544A"), "PAINT_B": B_})
    k = 0
    for side, (nx, ny, rz) in enumerate([(0, -1, 0), (1, 0, 90), (0, 1, 180), (-1, 0, 270)]):
        for i in range(7):
            t = -3 + i
            x = nx * 3.5 + (t if ny != 0 else 0); y = ny * 3.5 + (t if nx != 0 else 0)
            if ruin and rng.random() < 0.5:
                if rng.random() < 0.25:
                    inst(a["SM_Bld_RailingWood"], f"RailHang{k}", (x, y, Z - 0.35), rot=(math.radians(25 * nx), math.radians(-25 * ny), math.radians(rz)), mats=P)
                k += 1; continue
            inst(a["SM_Bld_RailingWood"], f"Rail{k}", (x, y, Z), rot_z=rz, mats=P); k += 1
    if ruin:
        inst(a["SM_Bld_AntennaMastFallen"], "AntennaFallen", (2.7, -3.0, Z + 0.05), rot=(0, math.radians(84), math.radians(10)))
    else:
        inst(a["SM_Bld_AntennaMast"], "Antenna", (-2.6, 2.6, Z0 + 9.0 + 2.445 + 0.14 + 0.2))
    if not with_pole: return
    px, py = 16.0, -9.0; pz = height(px, py)
    inst(a["SM_Env_UtilityPole"], "Pole", (px, py, pz - 0.2), rot_z=-30)
    cable(Vector((px - 0.48, py + 0.28, pz + 7.3)), Vector((3.45, -2.2, Z + 1.9)), sag=1.6, broken=ruin)

def cable(p0, p1, sag=1.2, broken=False):
    mb = sk.MeshBuilder(); n = 14
    pts = []
    for i in range(n + 1):
        t = i / n; p = p0.lerp(p1, t); p.z -= sag * 4 * t * (1 - t); pts.append(p)
    if broken:
        pts = [p0 + Vector((i * 0.12, -i * 0.05, -i * 0.55)) for i in range(10)]
    for a_, b_ in zip(pts[:-1], pts[1:]):
        mb.beam(a_, b_, 0.035, 0.035, mat="PAL_MetalDark", bevel=0.0)
    mb.build_object("Cable")

def props(a, state):
    ruin = state == "ruin"
    paint = {"PAINT_A": sk.material("PAINT_A.pickup_faded" if ruin else "PAINT_A.pickup_teal", "#6F8B8C" if ruin else "#2F7C76"),
             "PAINT_B": sk.material("PAINT_B.chrome_dull", "#8E8E86")}
    x, y = -6.0, -30.0
    inst(a["SM_Veh_Pickup"], "Pickup", (x, y, height(x, y) - 0.05), rot_z=-35 if ruin else 20, mats=paint)
    for i, (cx, cy, rz) in enumerate([(-7.5, -7.5, 15), (-6.6, -8.4, -10)]):
        inst(a["SM_Prop_SupplyCrate"], f"Crate{i}", (cx, cy, height(cx, cy)), rot_z=rz)
    inst(a["SM_Prop_SupplyCrate"], "Crate2", (-7.05, -7.95, height(-7, -8) + 0.59), rot_z=30)

# ------------------------------------------------------------------ Licht, Dunst, Render
def add_fog_to_materials():
    col = sk.hex_to_lin(FOG)
    for m in bpy.data.materials:
        if not m.use_nodes or m.get("fogged"): continue
        nt = m.node_tree; out = nt.nodes.get("Material Output"); bsdf = nt.nodes.get("Principled BSDF")
        if not out or not bsdf: continue
        cam = nt.nodes.new("ShaderNodeCameraData"); mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = -1.0 / FOG_K
        mul.name = "FOG_MUL"
        ex = nt.nodes.new("ShaderNodeMath"); ex.operation = "EXPONENT"; inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*col, 1); em.inputs["Strength"].default_value = 1.0
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(cam.outputs["View Distance"], mul.inputs[0]); nt.links.new(mul.outputs[0], ex.inputs[0]); nt.links.new(ex.outputs[0], inv.inputs[1])
        nt.links.new(inv.outputs[0], mix.inputs[0]); nt.links.new(bsdf.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"]); m["fogged"] = True

def set_fog(k):
    for m in bpy.data.materials:
        if m.use_nodes and m.node_tree.nodes.get("FOG_MUL"): m.node_tree.nodes["FOG_MUL"].inputs[1].default_value = -1.0 / k

def world_and_sun():
    sc = bpy.context.scene
    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World"); sc.world = world; world.use_nodes = True
    nt = world.node_tree; bg = nt.nodes.get("Background")
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); g = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], g.inputs["Fac"])
    g.color_ramp.elements[0].position = 0.0; g.color_ramp.elements[0].color = (*sk.hex_to_lin("#F4B27C"), 1)
    g.color_ramp.elements[1].position = 0.5; g.color_ramp.elements[1].color = (*sk.hex_to_lin("#A3B3D2"), 1)
    e = g.color_ramp.elements.new(0.15); e.color = (*sk.hex_to_lin("#F2C9A2"), 1)
    nt.links.new(g.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.95
    sun = bpy.data.lights.new("Sun", "SUN"); sun.energy = 5.0; sun.color = (1.0, 0.66, 0.40); sun.angle = math.radians(3)
    so = bpy.data.objects.new("Sun", sun); sc.collection.objects.link(so)
    so.rotation_euler = Euler((math.radians(74), 0, math.radians(235)))

def render(samples, res, cam_loc, look_at, fov, path):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "None"
    cam = bpy.data.objects.get("Cam")
    if cam is None:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam)
    cam.data.sensor_fit = "HORIZONTAL"; cam.data.angle = math.radians(fov); cam.data.clip_end = 4000
    cam.location = Vector(cam_loc); cam.rotation_euler = (Vector(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam; sc.render.filepath = str(path); sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)

def build(state, a):
    for o in list(bpy.data.objects):
        if not o.name.startswith(("SM_", "Sun", "Cam")): bpy.data.objects.remove(o, do_unlink=True)
    ground(); mountain(); n = forest(a); tower(a, state); props(a, state); add_fog_to_materials()
    return n

SHOTS = {
    # (x, y, Hoehe ueber Boden), Blickziel, FOV
    "gamecam":       ("ruin",     ((-10.5, -19.5, 1.62), (0.0, 0.0, SUMMIT + 6.5), 75), 420.0),
    "hero_ruin":     ("ruin",     ((34.0, -95.0, 30.0), (0.0, 0.0, SUMMIT + 7.0), 22), 900.0),
    "hero_restored": ("restored", ((34.0, -95.0, 30.0), (0.0, 0.0, SUMMIT + 7.0), 22), 900.0),
}

def main():
    global ROAD
    ap = argparse.ArgumentParser(); ap.add_argument("--samples", type=int, default=48); ap.add_argument("--res", default="1280x720")
    ap.add_argument("--shots", default="gamecam,hero_ruin,hero_restored"); ap.add_argument("--no-export", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    ROAD = road_pts()
    a = make_assets(export=not args.no_export); world_and_sun()
    w, h = map(int, args.res.split("x")); cur = None
    for shot in args.shots.split(","):
        state, ((cx, cy, ch), look, fov), fogk = SHOTS[shot]
        if state != cur:
            n = build(state, a); cur = state; print(f"[scene] {state}: {n} Baeume")
            bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"style_scene_{state}.blend"))
        set_fog(fogk)
        render(args.samples, (w, h), (cx, cy, height(cx, cy) + ch), look, fov, OUT / f"{shot}.png")

if __name__ == "__main__":
    main()
