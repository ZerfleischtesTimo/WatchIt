"""Pruefbilder zum aufgeteilten Turm: rendert den Turm einmal ALT (Tower_<Zustand>.glb, ein Modell) und einmal NEU
(Tower_Core_<Zustand>.glb + jedes Teil aus data/tower_parts.json mit seinem SM_Build_-Modell an seinem Platz) aus denselben
Blickwinkeln. Beide muessen praktisch deckungsgleich sein. Dazu ein Baukasten-Bild: Bauteile im Raster zusammengesetzt
(Stoesse, Ecken, Einsaetze in ihren Oeffnungen).
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/render_tower_parts.py --out=art/review/<datum> [--res=960x720]
Bilder: <out>/tp_<zustand>_<alt|neu>_<a|b|c>.png, <out>/tp_baukasten_<a|b>.png. Zusammensetzen und Pixelvergleich macht danach
tools/test/compare.py bzw. Pillow im System-Python (Blenders Python hat kein Pillow)."""
import json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "godot/assets/models"
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda k, d=None: next((a.split("=", 1)[1] for a in args if a.startswith(f"--{k}=")), d)
OUT = ROOT / opt("out", "art/review/tmp"); OUT.mkdir(parents=True, exist_ok=True)
RES = tuple(int(v) for v in opt("res", "960x720").split("x"))
TABLE = json.loads((ROOT / "data/tower_parts.json").read_text(encoding="utf-8"))
# Farben der Anmal-Slots wie in build_style_scene.tower (im Spiel setzt sie das Anmal-System)
PAINT = {"ruin": dict(A="#8C5446", B="#CFC3AA", deck="#8E7A66"), "restored": dict(A="#9E3B2C", B="#EFE6CF", deck="#B98552")}
VIEWS = {"a": ((15.0, -19.0, 14.5), (0.0, 0.0, 8.2), 50), "b": ((-10.0, 7.5, 1.8), (0.4, -0.4, 7.2), 28), "c": ((8.5, -9.5, 12.4), (1.0, -1.5, 10.2), 50)}


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def reset():
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            if d.users == 0: coll.remove(d)


def load(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SRC / f"{name}.glb"))
    return [o for o in bpy.data.objects if o not in before and o.type == "MESH"]


def colour(name, hexcol):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF"); b.inputs["Base Color"].default_value = (*lin(hexcol), 1); b.inputs["Roughness"].default_value = 0.75
        m.diffuse_color = (*lin(hexcol), 1)
    return m


class Kit:
    """Laedt jedes Bauteil-Modell einmal und setzt Kopien (gleiches Mesh) an ihren Platz; Anmal-Slots je Kopie gefaerbt."""
    def __init__(self): self.src = {}
    def put(self, model, gpos, yaw, paint):
        if model not in self.src:
            o = load(model)[0]; o.hide_render = True; o.hide_viewport = True; self.src[model] = o
        s = self.src[model]; ob = bpy.data.objects.new(f"P_{model}", s.data); bpy.context.scene.collection.objects.link(ob)
        ob.location = (gpos[0], -gpos[2], gpos[1]); ob.rotation_euler = (0, 0, math.radians(yaw))      # Godot (x, y, z) -> Blender (x, -z, y)
        for slot in ob.material_slots:
            base = slot.material.name.split(".")[0] if slot.material else ""
            if base in paint: slot.link = "OBJECT"; slot.material = paint[base]
        return ob


def stage(center, size):
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=size, location=(center[0], center[1], -0.02))
    g = bpy.context.active_object; m = colour("TP_Ground", "#A09A8C"); g.data.materials.append(m)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.2; sun.data.angle = math.radians(3); sun.rotation_euler = (math.radians(50), 0, math.radians(28))
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (0.62, 0.70, 0.80, 1); bg.inputs[1].default_value = 1.0
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
        try: sc.render.engine = eng; break
        except TypeError: continue
    sc.view_settings.view_transform = "Standard"; sc.render.resolution_percentage = 100; sc.render.film_transparent = False


def shoot(path, loc, look, lens):
    sc = bpy.context.scene; cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam)
    cd.lens = lens; cd.clip_start = 0.05; cd.clip_end = 400
    cam.location = Vector(loc); cam.rotation_euler = (Vector(look) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = RES; sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True); bpy.data.objects.remove(cam, do_unlink=True)


def model_of(row):
    return f"SM_Build_{row['part']}" + ("" if row["state"] == "ok" else "_" + row["state"].capitalize())


for state in ("ruin", "restored"):
    cap = state.capitalize()
    reset(); load(f"Tower_{cap}"); stage((0, 0), 60)
    for v, (loc, look, lens) in VIEWS.items(): shoot(OUT / f"tp_{state}_alt_{v}.png", loc, look, lens)
    reset(); load(f"Tower_Core_{cap}"); stage((0, 0), 60); kit = Kit(); p = PAINT[state]; n = 0
    wall = {"PAINT_A": colour(f"TP_A_{state}", p["A"]), "PAINT_B": colour(f"TP_B_{state}", p["B"])}
    deck = {"PAINT_A": colour(f"TP_D_{state}", p["deck"]), "PAINT_B": wall["PAINT_B"]}
    for row in TABLE[state]:
        if row["state"] == "missing": continue
        kit.put(model_of(row), row["pos"], row["yaw_deg"], deck if row["part"] == "floor_planks" or row["state"] == "boarded" else wall); n += 1
    for v, (loc, look, lens) in VIEWS.items(): shoot(OUT / f"tp_{state}_neu_{v}.png", loc, look, lens)
    print(f"TP {state}: Kern + {n} Teile aus tower_parts.json")

# --- Baukasten: Bauteile im Raster (Godot-Koordinaten, y = 0 ist die Bodenoberkante) --------------------------------------
reset(); stage((2, -2), 40); kit = Kit()
paint = {"PAINT_A": colour("TP_A_demo", "#9E3B2C"), "PAINT_B": colour("TP_B_demo", "#EFE6CF")}
wood = {"PAINT_A": colour("TP_W_demo", "#B98552"), "PAINT_B": colour("TP_W2_demo", "#8E7A66")}
floors = ["floor_planks", "floor_logs", "floor_parquet", "floor_stone", "floor_grate"]
for cx in range(5):
    for cz in range(3): kit.put(f"SM_Build_{floors[cx] if cz < 2 else 'floor_planks'}", (cx, 0, cz), 90 if cz == 2 else 0, wood)
south = ["wall_window_large", "wall_door_frame", "wall_window_small", "wall_panorama", "wall_window_large"]      # Front bei z = +1.5 (aussen +Z)
inserts = {0: "window_cross", 1: "door_plank", 2: "window_single", 4: "window_slide"}
for cx, w in enumerate(south):
    kit.put(f"SM_Build_{w}", (cx, 0, 1.5), 0, paint)
    if cx in inserts: kit.put(f"SM_Build_{inserts[cx]}", (cx, 0, 1.5), 0, paint)
north = ["wall_planks", "wall_logs", "wall_shingles", "wall_metal", "wall_window_small"]                        # Rueckwand bei z = -0.5 (aussen -Z)
for cx, w in enumerate(north): kit.put(f"SM_Build_{w}", (cx, 0, -0.5), 180, paint)
kit.put("SM_Build_window_shutters", (4, 0, -0.5), 180, paint)
for cz, w in enumerate(["wall_window_large", "wall_half"]):                                                     # Ostwand bei x = 4.5 (aussen +X)
    kit.put(f"SM_Build_{w}", (4.5, 0, cz), 90, paint)
kit.put("SM_Build_window_boards_large", (4.5, 0, 0), 90, wood)
for cz, w in enumerate(["wall_window_small", "wall_door_frame"]):                                               # Westwand bei x = -0.5 (aussen -X)
    kit.put(f"SM_Build_{w}", (-0.5, 0, cz), 270, paint)
kit.put("SM_Build_window_round", (-0.5, 0, 0), 270, paint); kit.put("SM_Build_door_glass", (-0.5, 0, 1), 270, paint)
rails = ["railing_wood", "railing_wood", "railing_lattice", "railing_rope", "railing_metal"]                   # Terrasse z = 2, Gelaender bei z = 2.5
for cx, r in enumerate(rails): kit.put(f"SM_Build_{r}", (cx, 0, 2.5), 0, paint)
kit.put("SM_Build_railing_wood", (4.5, 0, 2), 90, paint)                                                        # ueber Eck
kit.put("SM_Build_stair_straight", (6.0, -0.02, 2.5), 0, paint)                                                  # Treppe frei daneben, Lauf nach -Z
kit.put("SM_Build_stair_straight_Broken", (7.2, -0.02, 2.5), 0, paint)
kit.put("SM_Build_door_dutch", (6.6, -0.02, 3.4), 0, paint)
for i, f in enumerate(["chair_wood", "table_small", "stove_wood", "plant_pot", "hat_rack", "map_table", "firefinder_stand", "rug_round"]):
    kit.put(f"SM_Furn_{f}", (-1.2 + i * 1.5, -0.02, 4.6), 0, wood)
shoot(OUT / "tp_baukasten_a.png", (7.5, -9.5, 6.0), (2.6, -0.8, 0.9), 35)        # von vorn rechts (Front = Godot +Z = Blender -Y)
shoot(OUT / "tp_baukasten_b.png", (-4.5, 6.5, 4.5), (2.0, -0.2, 0.9), 35)        # von hinten links
shoot(OUT / "tp_baukasten_c.png", (2.2, -4.2, 1.6), (1.6, 0.0, 1.2), 24)         # Spielerblick auf die Front
# --- Boeden: liegen unter ihrem Pivot (Oberkante), darum hier angehoben auf Latten gezeigt ------------------------------
reset(); stage((2, 0), 30); kit = Kit()
wood = {"PAINT_A": colour("TP_W_demo2", "#B98552"), "PAINT_B": colour("TP_W2_demo2", "#8E7A66")}   # reset() hat die Materialien entfernt
for i, f in enumerate(floors): kit.put(f"SM_Build_{f}", (i * 1.15, 0.45, 0), 0, wood)
shoot(OUT / "tp_boeden_a.png", (2.3, -3.2, 2.6), (2.3, 0.0, 0.4), 35)
shoot(OUT / "tp_boeden_b.png", (5.6, -2.2, 0.12), (2.6, 0.0, 0.42), 35)          # von unten: Traglatten
print("TP OK ->", OUT)
