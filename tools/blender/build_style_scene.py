"""Baut die Stil-Szenen-Assets, exportiert .glb/.blend und rendert die Stil-Szene aus der Spielkamera.
Aufruf: python3 tools/blender/build_style_scene.py [--samples 64] [--res 1280x720] [--no-render]"""
import argparse, math, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector, Matrix, Euler
import stylekit as sk
import assets_style as A

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "art" / "style_scene"

def make_assets():
    sk.clear_scene()
    assets = [A.pine("SM_Env_PineA", seed=1, height=8.5), A.pine("SM_Env_PineB", seed=7, height=11.0, tiers=5),
              A.rock("SM_Env_RockA"), A.supply_crate(), A.wall_planks(), A.wall_window_small(), A.window_single(),
              A.stair_flight("SM_Bld_StairFlight"), A.stair_flight("SM_Bld_StairFlightBroken", broken=True), A.deck_cell(),
              A.tower_frame()]
    for ob in assets:
        sk.export_asset(ob, OUT / "glb")
    return {ob.name: ob for ob in assets}

def inst(src, name, loc, rot_z=0.0, scale=1.0, mats=None):
    ob = bpy.data.objects.new(name, src.data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = (0, 0, math.radians(rot_z)); ob.scale = (scale,) * 3
    if mats:
        for i, slot in enumerate(ob.material_slots):
            name = slot.material.name if slot.material else None
            if name in mats:
                slot.link = "OBJECT"; slot.material = mats[name]
    return ob

def ground(radius=160):
    me = bpy.data.meshes.new("Ground"); import bmesh
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=120, y_segments=120, size=radius)
    rng = random.Random(4)
    import mathutils.noise as N
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y)
        h = N.noise(Vector((v.co.x * 0.03, v.co.y * 0.03, 0.5))) * 1.2 + N.noise(Vector((v.co.x * 0.1, v.co.y * 0.1, 3))) * 0.25
        h *= min(1.0, max(0.0, (r - 9) / 20))   # flach um den Turm
        if v.co.y > 60: h += (v.co.y - 60) * 0.25  # Hang im Hintergrund
        v.co.z = h - 0.02
    mats = [sk.material("PAL_Grass"), sk.material("PAL_Dirt"), sk.material("PAL_GrassDry")]
    for f in bm.faces:
        c = f.calc_center_median(); r = math.hypot(c.x, c.y)
        f.material_index = 1 if r < 6.5 + N.noise(Vector((c.x * .3, c.y * .3, 1))) * 1.5 else (2 if N.noise(Vector((c.x * .05, c.y * .05, 9))) > 0.35 else 0)
        f.smooth = True
    bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    ob = bpy.data.objects.new("Ground", me); bpy.context.scene.collection.objects.link(ob)
    return ob

def assemble(a):
    weathered = sk.material("PAINT_A.weathered", "#8E7A66"); weathered_b = sk.material("PAINT_B.weathered", "#8E7A66")
    fresh = sk.material("PAINT_A.fresh", "#C9915A")
    green = sk.material("PAINT_A.ranger_green", "#3E6B4A"); cream = sk.material("PAINT_B.cream", "#EFE6CF")
    W = {"PAINT_A": weathered, "PAINT_B": weathered_b}
    NEW = {"PAINT_A": green, "PAINT_B": cream}
    FR = {"PAINT_A": fresh, "PAINT_B": cream}
    inst(a["SM_Bld_TowerFrame"], "TowerFrame", (0, 0, 0))
    inst(a["SM_Bld_StairFlight"], "Flight1", (-1.5, -0.5, 0.0))
    inst(a["SM_Bld_StairFlightBroken"], "Flight2", (1.5, 0.5, 3.045), rot_z=180)
    Z = 9.045
    for (cx, cy) in [(-2, -1), (-2, 0), (-1, -1), (0, 0), (-2, 2), (-2, 1)]:
        inst(a["SM_Bld_DeckCell"], f"Deck_{cx}_{cy}", (cx, cy, Z), mats=W)
    for (cx, cy) in [(-2, -2), (-1, -2), (0, -2), (1, -2)]:
        inst(a["SM_Bld_DeckCell"], f"DeckNew_{cx}_{cy}", (cx, cy, Z), mats=FR)
    # Waende: Kante vorne (y=-2.5): neu & gestrichen; links (x=-2.5) und hinten verwittert
    inst(a["SM_Bld_WallPlanks"], "WallNew_A", (-2, -2.5, Z), mats=NEW)
    inst(a["SM_Bld_WallWindowSmall"], "WallNew_Win", (-1, -2.5, Z), mats=NEW)
    inst(a["SM_Bld_WindowSingle"], "Window_Ins", (-1, -2.5, Z + 1.0), mats=NEW)
    inst(a["SM_Bld_WallPlanks"], "WallNew_B", (0, -2.5, Z), mats=NEW)
    inst(a["SM_Bld_WallPlanks"], "WallOld_L1", (-2.5, -1, Z), rot_z=90, mats=W)
    inst(a["SM_Bld_WallWindowSmall"], "WallOld_L2", (-2.5, 0, Z), rot_z=90, mats=W)
    inst(a["SM_Bld_WallPlanks"], "WallOld_B", (-2, 2.5, Z), rot_z=180, mats=W)
    # Umgebung
    rng = random.Random(9); placed = []
    for i in range(140):
        r = rng.uniform(14, 120); ang = rng.uniform(0, math.tau)
        x, y = math.cos(ang) * r, math.sin(ang) * r
        if -30 < x < 20 and y < -4 and abs(x + 3) < (abs(y) * 0.8):  # Blickachse frei halten
            continue
        if any((x - px) ** 2 + (y - py) ** 2 < 16 for px, py in placed): continue
        placed.append((x, y))
        z = 0 if r < 30 else 0.4
        src = a["SM_Env_PineA"] if rng.random() < 0.55 else a["SM_Env_PineB"]
        inst(src, f"Tree{i}", (x, y, z - 0.1), rot_z=rng.uniform(0, 360), scale=rng.uniform(0.85, 1.2))
    for i, (x, y, s, rz) in enumerate([(5.5, -6.5, 1.0, 20), (-7.5, -3, 0.7, 140), (9, 4, 1.3, 70), (-4, 8, 0.9, 200)]):
        inst(a["SM_Env_RockA"], f"Rock{i}", (x, y, 0), rot_z=rz, scale=s)
    inst(a["SM_Prop_SupplyCrate"], "Crate1", (-7.6, -8.6, 0.0), rot_z=-18)
    inst(a["SM_Prop_SupplyCrate"], "Crate2", (-6.6, -7.9, 0.0), rot_z=12)
    inst(a["SM_Prop_SupplyCrate"], "Crate3", (-7.15, -8.3, 0.59), rot_z=40)
    # ein Brett-Stapel als Material (Bretter = Deck-Zelle verwittert, liegend) + Rauch am Horizont
    for k in range(3):
        inst(a["SM_Bld_DeckCell"], f"PlankPile{k}", (3.6, -5.2, 0.045 + k * 0.046), rot_z=8 * k, mats=FR)
    smoke = sk.material("PAL_Smoke")
    import bmesh
    for k in range(12):
        me = bpy.data.meshes.new(f"Smoke{k}"); bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=3.0 + k * 1.1); bm.to_mesh(me); bm.free()
        me.materials.append(smoke)
        for p in me.polygons: p.use_smooth = True
        ob = bpy.data.objects.new(f"Smoke{k}", me); bpy.context.scene.collection.objects.link(ob)
        ob.location = (150 + k * 3.2 + math.sin(k * 1.7) * 2.0, 330, 12 + k * 6.0)
    ground()

def setup_render(samples, res, cam_loc, look_at, fov_deg, path):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try: sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception: pass
    sc.cycles.max_bounces = 4
    w, h = res; sc.render.resolution_x, sc.render.resolution_y = w, h; sc.render.resolution_percentage = 100
    try: sc.view_settings.view_transform = "AgX"
    except Exception: pass
    sc.view_settings.look = "None"
    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World"); sc.world = world; world.use_nodes = True
    nt = world.node_tree; bg = nt.nodes.get("Background")
    grad = nt.nodes.new("ShaderNodeValToRGB"); tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], grad.inputs["Fac"])
    grad.color_ramp.elements[0].position = 0.0; grad.color_ramp.elements[0].color = (*sk.hex_to_lin("#E9D3A8"), 1)
    grad.color_ramp.elements[1].position = 0.35; grad.color_ramp.elements[1].color = (*sk.hex_to_lin("#7FB2D6"), 1)
    nt.links.new(grad.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.9
    if "Sun" not in bpy.data.objects:
        sun = bpy.data.lights.new("Sun", "SUN"); sun.energy = 3.2; sun.color = (1.0, 0.86, 0.68); sun.angle = math.radians(2.5)
        so = bpy.data.objects.new("Sun", sun); sc.collection.objects.link(so)
        so.rotation_euler = Euler((math.radians(66), 0, math.radians(-125)))
    cam = bpy.data.objects.get("Cam")
    if cam is None:
        cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam)
    cam.data.sensor_fit = "HORIZONTAL"; cam.data.angle = math.radians(fov_deg); cam.data.clip_end = 2000
    cam.location = Vector(cam_loc)
    d = Vector(look_at) - cam.location; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.filepath = str(path); sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--samples", type=int, default=64); ap.add_argument("--res", default="1280x720")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--variant-only", action="store_true", help="nur Spielkamera rendern, Datei mit Stil-Suffix, keine Exporte ueberschreiben")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    global OUT
    if a.variant_only:
        OUT = ROOT / "art" / "style_scene" / "variants" / A.STYLE
    assets = make_assets()
    for ob in assets.values(): ob.hide_render = True; ob.location.x += 5000
    assemble(assets)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "style_scene.blend"))
    if a.no_render: return
    w, h = map(int, a.res.split("x"))
    if a.variant_only:
        setup_render(a.samples, (w, h), (-3.0, -19.5, 1.62), (0.0, 0.0, 6.0), 75, OUT / f"gamecam_{A.STYLE}.png"); return
    # 1) echte Spielkamera: Augenhoehe 1.62 m, FOV 75 Grad horizontal
    setup_render(a.samples, (w, h), (-3.0, -19.5, 1.62), (0.0, 0.0, 6.0), 75, OUT / "style_scene_gamecam.png")
    # 2) Detail-Ansicht vom Nachbarhuegel (Marketing-/Pruefwinkel)
    setup_render(a.samples, (w, h), (-11.0, -16.0, 13.5), (-0.6, -0.5, 8.4), 50, OUT / "style_scene_detail.png")

if __name__ == "__main__":
    main()
