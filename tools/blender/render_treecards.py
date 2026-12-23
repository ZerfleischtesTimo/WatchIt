"""Fernbilder der Tannen: rendert SM_Env_FirA/B/C orthografisch ohne Licht (Textur * Palettenfarbe * Vertexfarbe) in einen 2x2-Atlas
<out>/trees_raw.png (Feld 3: Birke). tools/textures/gen_treecards.py macht daraus trees_albedo.png und trees_normal.png.
Aufruf: bash tools/blender/run_blender.sh tools/blender/render_treecards.py --out=<Ordner>"""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import stylekit as sk
import assets_trees as T
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; OUT = Path(next(a.split("=", 1)[1] for a in ARGS if a.startswith("--out="))); OUT.mkdir(parents=True, exist_ok=True)
TEX = Path(__file__).resolve().parents[2] / "godot/assets/textures/surf"; import json; MEAN = {**json.loads((TEX / "surfaces.json").read_text()), **json.loads((TEX / "foliage.json").read_text())}
import surfacekit as surf
def flat(m):
    """Material auf reine Farbe umstellen: Emission = Textur * Farbe / Mittel * Vertexfarbe."""
    if m.get("flat"): return
    m["flat"] = True; base = m.name.split(".")[0]; s = surf.surface_of(base); m.use_nodes = True; nt = m.node_tree; col = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None).inputs["Base Color"].default_value[:]; nt.nodes.clear(); N, L = nt.nodes, nt.links
    tex = N.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(str(TEX / f"{s}_albedo.png"), check_existing=True); vc = N.new("ShaderNodeVertexColor"); vc.layer_name = "Col"; g = [c / (k * surf.BASE) for c, k in zip(col, MEAN[s]["mean"])]
    a = N.new("ShaderNodeVectorMath"); a.operation = "MULTIPLY"; L.new(tex.outputs["Color"], a.inputs[0]); L.new(vc.outputs["Color"], a.inputs[1]); b = N.new("ShaderNodeVectorMath"); b.operation = "MULTIPLY"; L.new(a.outputs[0], b.inputs[0]); b.inputs[1].default_value = g
    em = N.new("ShaderNodeEmission"); L.new(b.outputs[0], em.inputs["Color"]); out = N.new("ShaderNodeOutputMaterial")
    if s in surf.FOLIAGE:
        th = N.new("ShaderNodeMath"); th.operation = "GREATER_THAN"; th.inputs[1].default_value = .4; L.new(tex.outputs["Alpha"], th.inputs[0]); tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); L.new(th.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs["Surface"])
    else: L.new(em.outputs[0], out.inputs["Surface"])
sk.clear_scene(); sc = bpy.context.scene; cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"; cam.rotation_euler = (math.radians(86), 0, 0)
sc.render.film_transparent = True; sc.render.resolution_x = sc.render.resolution_y = 1024; sc.view_settings.view_transform = "Standard"; sc.render.image_settings.color_mode = "RGBA"; sc.world = None
for v, (cell, H) in {**T.CARDS, "Birch": T.LEAF_CARD}.items():
    ob = T.birch("CardBirch") if v == "Birch" else T.fir("Card" + v, v, "PAL_FirBoughBlue" if v == "C" else "PAL_FirBough"); [flat(m) for m in ob.data.materials]
    S = H * 1.02; cam.data.ortho_scale = S; z = S * (.5 - T.CARD_LOW); cam.location = (0, -40, z + 40 * math.tan(math.radians(-4)) * -1); cam.location.z = z - 40 * math.tan(math.radians(-4)); sc.render.filepath = str(OUT / f"card_{cell}.png"); bpy.ops.render.render(write_still=True); bpy.data.objects.remove(ob, do_unlink=True)
print("TREECARDS OK")
