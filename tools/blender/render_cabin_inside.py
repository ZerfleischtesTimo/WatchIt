"""Pruefbilder der Turmkabine von innen (Dach, Traufe, Ecken): laedt den Turmkern Tower_Core_<Zustand>.glb und die Huelle
aus data/tower_parts.json (gleiche Modelle und Lage wie im Spiel) und rendert Blicke von innen zur Dachkante.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/render_cabin_inside.py --out=art/review/<datum>
                       [--tag=vorher] [--state=restored|ruin] [--res=960x540] [--sky=diag|hell]
                       [--shots=ecke,grat] [--core=<pfad zu einem anderen Kern-.glb, z. B. Stand vorher>]
--sky=diag (Vorgabe): Himmel magenta, damit jede Luecke zum Himmel sofort auffaellt.
Bilder: <out>/Kabine_<state>_<tag>_<blick>.png. Blicke: ecke (Dachecke aus der Kabinenmitte), traufe (Traufe entlang einer
Wand, Auge an der Gegenwand), diag (Ecke von der Gegenecke), seite, nah (Traufe dicht an der Wand), eckenah (Ecke dicht
davor), grat (Grat von unten, nah), aussen (Turmspitze von schraeg unten aussen); Waende: wand (Bruestung einer Wand von
innen), fuge / sturz (Stoss zweier Wandteile nah), eckeinnen, eckeaussen / eckeseite (Kabinenecke vom Balkon).
Augenhoehe 10.6 m (Kabinenboden 9.045 + 1.55). Am Ende `CABIN OK -> <out>`."""
import json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda k, d=None: next((a.split("=", 1)[1] for a in args if a.startswith(f"--{k}=")), d)
OUT = ROOT / opt("out", "art/review/tmp"); TAG = opt("tag", "x"); STATE = opt("state", "restored")
RES = tuple(int(v) for v in opt("res", "960x540").split("x"))
MODELS = ROOT / "godot/assets/models"
OUT.mkdir(parents=True, exist_ok=True)
EYE = 10.6

for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)


def load(path, loc=(0, 0, 0), yaw=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.parent is None:
            o.location = Vector(o.location) + Vector(loc); o.rotation_mode = "XYZ"; o.rotation_euler.z += math.radians(yaw)  # glTF-Import: Quaternion
    return new


load(ROOT / opt("core") if opt("core") else MODELS / f"Tower_Core_{STATE.capitalize()}.glb")
rows = json.loads((ROOT / "data/tower_parts.json").read_text(encoding="utf-8"))[STATE]
for r in rows:
    if r["state"] == "missing": continue
    suffix = {"ok": "", "broken": "_Broken", "boarded": "_Boarded"}[r["state"]]
    gx, gy, gz = r["pos"]
    load(MODELS / f"SM_Build_{r['part']}{suffix}.glb", loc=(gx, -gz, gy), yaw=r["yaw_deg"])

sc = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
    try: sc.render.engine = eng; break
    except TypeError: continue
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 3.0; sun.data.angle = math.radians(3); sun.rotation_euler = (math.radians(50), 0, math.radians(35))
w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes.get("Background"); bg.inputs[1].default_value = 1.6
bg.inputs[0].default_value = (0.85, 0.93, 1.0, 1)
if opt("sky", "diag") == "diag":
    # Himmel fuer die Kamera magenta (Licht bleibt neutral): jede Luecke zum Himmel faellt sofort auf, weisse Rahmen und
    # heller Himmel waeren sonst kaum zu trennen.
    out = nt.nodes.get("World Output"); sky = nt.nodes.new("ShaderNodeBackground"); sky.inputs[0].default_value = (1.0, 0.0, 0.8, 1)
    lp = nt.nodes.new("ShaderNodeLightPath"); mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(sky.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs["Surface"])
sc.view_settings.view_transform = "Standard"; sc.render.resolution_percentage = 100

SHOTS = {   # Blick: (Auge, Ziel, Brennweite)
    "ecke": ((0.0, 0.0, EYE), (2.5, -2.5, 11.9), 18),
    "traufe": ((0.0, 2.2, EYE), (0.0, -2.5, 11.75), 18),
    "diag": ((-2.0, 2.0, EYE), (2.5, -2.5, 11.8), 22),
    "seite": ((1.6, 1.0, EYE), (2.5, -2.5, 11.6), 16),
    "nah": ((1.7, 0.3, EYE), (2.6, -0.4, 11.8), 18),
    "eckenah": ((1.5, -1.3, EYE), (2.5, -2.5, 11.8), 16),
    "grat": ((-0.6, -0.6, EYE), (-1.6, -1.6, 12.3), 30),
    "aussen": ((7.5, -9.0, 9.5), (0.0, 0.0, 12.0), 30),
    # Waende (Befund 22.12.2026: Fugen zwischen Wandteilen und in der Bruestung liessen Licht durch)
    "wand": ((0.0, 0.6, 10.2), (0.0, -2.5, 9.5), 20),          # Bruestung und Stoesse einer ganzen Wand von innen
    "fuge": ((0.5, -1.3, 9.75), (0.5, -2.5, 9.55), 30),        # Stoss zweier Wandteile (x = 0.5) in der Bruestung, nah
    "sturz": ((0.5, -1.3, 10.6), (0.5, -2.5, 11.35), 30),      # Stoss im Sturz, nah
    "eckeinnen": ((1.3, -1.3, 9.9), (2.5, -2.5, 9.6), 24),     # Innenecke unten
    "eckeaussen": ((3.45, -3.45, 10.3), (2.5, -2.5, 10.1), 35),  # Aussenecke vom Balkon, ueber die Diagonale
    "eckeseite": ((3.3, -1.2, 10.3), (2.5, -2.5, 10.1), 30),   # Aussenecke vom Balkon, von der Seite
}
WANT = [k for k in opt("shots", ",".join(SHOTS)).split(",") if k]
for key, (eye, tgt, lens) in SHOTS.items():
    if key not in WANT: continue
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam)
    cd.lens = lens; cd.clip_start = 0.02; cd.clip_end = 400
    cam.location = Vector(eye); cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.filepath = str(OUT / f"Kabine_{STATE}_{TAG}_{key}.png")
    bpy.ops.render.render(write_still=True); bpy.data.objects.remove(cam, do_unlink=True)
print("CABIN-ENGINE", sc.render.engine, "Teile", len(rows))
print("CABIN OK ->", OUT)
