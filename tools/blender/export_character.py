"""Exportiert die Spielfigur (assets_character.py) als EINE .glb mit dreizehn starren Teilen nach godot/assets/models/ und
schreibt je Teil Dreieckszahl, Ausdehnung und Materialien ins Log.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_character.py [--dry] [--shots=<ordner>] [--tag=<text>]
--dry: nur bauen und pruefen, nichts schreiben.
--shots=<ordner>: Pruefbilder (EEVEE, Sonne, Grund): vorn, Seite, Dreiviertel, hinten, Gehpose, vier Spielerfarben und
                  die Sicht aus dem Spiel (Augenhoehe, 6 m, 75 Grad Sichtfeld, 16:9). Dateien <ordner>/Ranger_<tag>_<ansicht>.png.
Geprueft wird hier: Budget, jede Insel geschlossen, nur PAL_*/PAINT_A/PAINT_B, Unterkante am Boden, Hoehe, alles in der Kapsel."""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector, Euler
import stylekit as sk
import assets_character as AC

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRY = "--dry" in ARGS
opt = lambda k, d=None: next((a.split("=", 1)[1] for a in ARGS if a.startswith(f"--{k}=")), d)
SHOTS = opt("shots"); TAG = opt("tag", "x")
CAPSULE_R, CAPSULE_H = 0.35, 1.8          # wie player.capsule_radius_m / capsule_height_m in data/tuning.json
# Farben der Anmal-Slots in der .glb (das Spiel faerbt je Spieler um) und die vier Spielerfarben fuers Pruefbild:
# gleiche Werte wie player.avatar_colors in data/tuning.json (Hemd, Halstuch/Hutband)
DEFAULT = ("#3E6B4A", "#C8402E")
PLAYER_COLORS = [("#3E6B4A", "#C8402E"), ("#3F6F8F", "#E8C25A"), ("#B5533A", "#EFE6CF"), ("#C9A227", "#2F7C76")]

def stats(ob):
    me = ob.data; me.calc_loop_triangles()
    pts = [ob.matrix_world @ v.co for v in me.vertices]
    edges = {}
    for p in me.polygons:
        for k in p.edge_keys: edges[k] = edges.get(k, 0) + 1
    nonman = sum(1 for c in edges.values() if c != 2)
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    return len(me.loop_triangles), mn, mx, [m.name for m in me.materials], nonman, max(math.hypot(p.x, p.y) for p in pts)

sk.clear_scene()
sk.material("PAINT_A", DEFAULT[0]); sk.material("PAINT_B", DEFAULT[1])
root, nodes = AC.ranger()
ok = True; total = 0; lo = 9.0; hi = -9.0; reach = 0.0
print("CHAR-EXPORT ------------------------------------------------------------------")
for part in AC.PARTS:
    tris, mn, mx, mats, nonman, r = stats(nodes[part])
    good = nonman == 0 and all(m.startswith("PAL_") or m in ("PAINT_A", "PAINT_B") for m in mats)
    ok = ok and good; total += tris; lo = min(lo, mn.z); hi = max(hi, mx.z); reach = max(reach, r)
    print(f"CHAR {part:9s} tris={tris:4d} z={mn.z:.3f}..{mx.z:.3f} x={mn.x:+.3f}..{mx.x:+.3f} y={mn.y:+.3f}..{mx.y:+.3f} "
          f"nonmanifold={nonman} mats={','.join(mats)} {'OK' if good else 'FEHLER'}")
budget = AC.BUDGET[AC.NAME]
whole = total <= budget and abs(lo) < 0.005 and abs(hi - AC.HEIGHT) < 0.03 and reach <= CAPSULE_R and hi <= CAPSULE_H
ok = ok and whole
print(f"CHAR {AC.NAME} tris={total}/{budget} hoehe={hi:.3f} (Soll {AC.HEIGHT}) unterkante={lo:.3f} "
      f"groesster Abstand zur Achse={reach:.3f} (Kapsel {CAPSULE_R}) {'OK' if whole else 'FEHLER'}")
if not DRY:
    for o in bpy.context.scene.objects: o.select_set(False)
    root.select_set(True)
    for o in nodes.values(): o.select_set(True)
    bpy.context.view_layer.objects.active = root
    sk.surf.export_glb(OUT / f"{AC.NAME}.glb")
print("CHAR-EXPORT", "ALLES OK" if ok else "FEHLER", "(nichts geschrieben, --dry)" if DRY else f"-> {OUT}")

# --- Pruefbilder -------------------------------------------------------------------------------
def stage():
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    g = bpy.context.active_object; m = bpy.data.materials.new("REVIEW_Ground"); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF"); b.inputs["Base Color"].default_value = (0.30, 0.36, 0.22, 1); b.inputs["Roughness"].default_value = 1.0
    g.data.materials.append(m)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.4; sun.data.angle = math.radians(3); sun.data.color = (1.0, 0.93, 0.82)
    sun.rotation_euler = (math.radians(55), 0, math.radians(-40))
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (0.62, 0.70, 0.80, 1); bg.inputs[1].default_value = 1.0
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
        try: sc.render.engine = eng; break
        except TypeError: continue
    sc.view_settings.view_transform = "Standard"; sc.render.film_transparent = False

def shoot(path, loc, target, res=(720, 960), fov_y=None, lens=70):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam)
    if fov_y: cd.sensor_fit = "VERTICAL"; cd.angle_y = math.radians(fov_y)
    else: cd.lens = lens
    cam.location = Vector(loc); cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cd.clip_start = 0.05; cd.clip_end = 200
    sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.filepath = str(path); bpy.ops.render.render(write_still=True); bpy.data.objects.remove(cam, do_unlink=True)

def pose(n, phase, pitch=0.0):
    """Gehpose wie im Spiel: Beine und Arme gegengleich um die Querachse (X), Kopf nickt."""
    s = math.sin(phase)
    turn = lambda part, deg: setattr(n[part], "rotation_euler", Euler((math.radians(deg), 0, 0)))          # negativ = nach vorn
    for sx, side in ((1, "L"), (-1, "R")):                                                          # Knie beugt beim Vorschwingen, Ellbogen immer etwas
        turn(f"Leg{side}", -28 * s * sx); turn(f"Shin{side}", 5 + 52 * max(0, sx * math.cos(phase)) * (phase != 0))
        turn(f"Arm{side}", 24 * s * sx); turn(f"Forearm{side}", -38 if phase else -12)
    turn("Head", pitch)

def sit(n):
    """Sitzhaltung wie im Spiel: Oberschenkel nach vorn, Unterschenkel hinunter, Haende auf den Knien."""
    for side in "LR":
        for part, deg in (("Leg", -84), ("Shin", 80), ("Arm", -24), ("Forearm", -48)): n[part + side].rotation_euler = Euler((math.radians(deg), 0, 0))

def clone(dx, colors, tag):
    """Kopie der ganzen Figur, um dx verschoben, mit eigenen Anmal-Farben."""
    mats = {"PAINT_A": sk.material(f"PAINT_A_{tag}", colors[0]), "PAINT_B": sk.material(f"PAINT_B_{tag}", colors[1])}
    r = root.copy(); bpy.context.scene.collection.objects.link(r); r.location.x += dx
    new = {}
    for part, ob in nodes.items():
        c = ob.copy(); bpy.context.scene.collection.objects.link(c); new[part] = c
        if ob.data:
            c.data = ob.data.copy()
            for i, m in enumerate(c.data.materials):
                if m.name in mats: c.data.materials[i] = mats[m.name]
    for part, c in new.items(): c.parent = new[AC.PARENT[part]] if AC.PARENT[part] else r
    return new

if SHOTS:
    out = ROOT / SHOTS; out.mkdir(parents=True, exist_ok=True); stage()
    mid = (0, 0, 0.9); name = lambda v: out / f"Ranger_{TAG}_{v}.png"
    d = 5.2
    shoot(name("vorn"), (0, -d, 1.0), mid)
    shoot(name("seite"), (d, 0, 1.0), mid)
    shoot(name("dreiviertel"), (d * 0.62, -d * 0.78, 1.5), mid)
    shoot(name("hinten"), (-d * 0.55, d * 0.83, 1.4), mid)
    shoot(name("kopf"), (0.55, -1.25, 1.62), (0, 0, 1.52), res=(720, 720), lens=50)
    pose(nodes, math.pi / 2, pitch=-12)
    shoot(name("gehen_seite"), (d, 0, 1.0), mid)
    shoot(name("gehen_dreiviertel"), (d * 0.62, -d * 0.78, 1.5), mid)
    pose(nodes, 0.35, pitch=0); shoot(name("schritt"), (d, 0, 1.0), mid)
    sit(nodes); nodes["Backpack"].hide_render = True; shoot(name("sitzen"), (d * 0.75, -d * 0.62, 1.4), mid); nodes["Backpack"].hide_render = False
    pose(nodes, -math.pi / 2, pitch=20)
    shoot(name("gehen_hinten"), (-d * 0.55, d * 0.83, 1.4), mid)
    pose(nodes, 0)
    # Sicht aus dem Spiel: Augenhoehe 1.62 m, 6 m entfernt, 75 Grad, 16:9; vier Spieler nebeneinander, zwei davon im Schritt
    others = [clone((i + 1) * 0.95, PLAYER_COLORS[i + 1], str(i + 1)) for i in range(3)]
    pose(others[0], math.pi / 2); pose(others[2], -math.pi / 2, pitch=-10)
    others[1][next(iter(others[1]))].parent.rotation_euler = Euler((0, 0, math.radians(140)))
    shoot(name("spiel_6m"), (1.42, -6.0, 1.62), (1.42, 0, 1.2), res=(1280, 720), fov_y=75)
    shoot(name("farben"), (1.42, -5.6, 1.3), (1.42, 0, 0.9), res=(1280, 720), lens=40)
    print("CHAR-SHOTS ->", out)
if not ok: sys.exit(1)
