"""Exportiert NUR Requisiten, Werkzeuge, Trag-Gegenstaende, Sammelstellen, Felsen und Unterwuchs als .glb nach
godot/assets/models/ (Review-Durchgang 2 vom 21.12.2026). Fasst weder Baeume noch Turm- und Gebaeudeteile an (dafuer:
export_forest.py, export_nature.py, export_godot_assets.py) und baut aus den Familien nur die hier genannten Modelle:
assets_camp.py (alle), assets_tools.py (alle), assets_style.py (nur SM_Env_RockA/B), assets_under.py (ohne Jungtannen),
assets_pond.py (nur SM_Env_PondStones).
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_props.py [--dry] [--only=Res_,Tool_Axe]
--dry: nur bauen und pruefen, nichts schreiben. --only=<Text,Text>: nur Modelle, deren Name einen der Texte enthaelt.
Geprueft je Modell: Tri-Budget (BUDGET unten), geschlossen, Normalen aussen (Volumen je Insel positiv), nur PAL_*.
Pivot und Unterkante prueft der Validator (validate_models.py). Ende: «PROPS-EXPORT ALLES OK» oder Exit-Code 1."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy, bmesh
import stylekit as sk
import assets_style as AS
import assets_camp as AC
import assets_tools as AT
import assets_under as AU
import assets_pond as AP

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRY = "--dry" in ARGS
ONLY = [t for t in next((a.split("=", 1)[1] for a in ARGS if a.startswith("--only=")), "").split(",") if t]

# Tri-Budgets (Obergrenzen) je Modellname; der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES)
# und sie geht dort den Praefix-Tabellen aus export_camp.py / export_work.py vor.
# Sammelstellen und Lager-Requisiten stehen einzeln oder zu wenigen in der Welt, Werkzeuge haelt man gross vor der Kamera:
# dort darf Detail etwas kosten. Felsen und Unterwuchs sind gestreut bzw. gebacken und bleiben knapp.
BUDGET = {
    "SM_Res_BerryBush": 520, "SM_Res_LooseStones": 280, "SM_Res_BranchPile": 320, "SM_Res_MushroomSpot": 460, "SM_Res_ScrapPile": 560,
    "SM_Res_JunkCrate": 360, "SM_Res_LumberStack": 320,
    "SM_Prop_Campfire": 600, "SM_Prop_LogSeat": 220, "SM_Prop_FieldCot": 600, "SM_Prop_FieldRadio": 600, "SM_Prop_OilLantern": 600,
    "SM_Prop_Backpack": 500, "SM_Prop_ToolRack": 500, "SM_Prop_CookTripod": 500, "SM_Prop_GrillGrate": 600,
    "SM_Tool_Axe": 450, "SM_Tool_Pickaxe": 450, "SM_Tool_Hammer": 450, "SM_Tool_SawBow": 450, "SM_Tool_Flashlight": 450, "SM_Tool_Rod": 450,
    "SM_Tool_BinocularsOld": 450, "SM_Tool_Binoculars8x": 450, "SM_Tool_SpottingScope": 450, "SM_Tool_HandheldRadio": 450,
    "SM_Tool_CameraPhoto": 450, "SM_Tool_PaintBrush": 450, "SM_Tool_PaintRoller": 450, "SM_Tool_StencilSet": 450,
    "SM_Env_RockA": 340, "SM_Env_RockB": 340, "SM_Env_MossRock": 200, "SM_Env_BranchPile": 90, "SM_Env_BerryBush": 90,
    "SM_Env_FlowersA": 200, "SM_Env_FlowersB": 200, "SM_Env_FlowersC": 170, "SM_Env_PondStones": 300,
}
ITEM_BUDGET = 200       # alle SM_Item_* (Trag-Gegenstaende)

BUILD = {}
for fn in AC.ALL + AT.ALL: BUILD[fn.__defaults__[0]] = fn
BUILD.update({"SM_Env_RockA": lambda: AS.rock("SM_Env_RockA"), "SM_Env_RockB": lambda: AS.rock("SM_Env_RockB", seed=8, size=2.4),
              "SM_Env_PondStones": AP.pond_stones, "SM_Env_MossRock": AU.moss_rock, "SM_Env_BranchPile": AU.branch_pile, "SM_Env_BerryBush": AU.berry_bush,
              "SM_Env_FlowersA": lambda: AU.flowers("SM_Env_FlowersA", seed=5, kind="A"),
              "SM_Env_FlowersB": lambda: AU.flowers("SM_Env_FlowersB", seed=8, kind="B"),
              "SM_Env_FlowersC": lambda: AU.flowers("SM_Env_FlowersC", seed=12, kind="C")})

def budget_for(name):
    return BUDGET.get(name, ITEM_BUDGET if name.startswith("SM_Item_") else 600)

def export_one(ob, path):
    for o in bpy.context.scene.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True, export_format="GLB", export_yup=True, export_apply=True)

def stats(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    seen = set(); inverted = 0
    for f0 in bm.faces:                                                        # je Insel: Volumen muss positiv sein
        if f0 in seen: continue
        stack = [f0]; seen.add(f0); vol = 0.0
        while stack:
            g = stack.pop()
            vol += sum(g.verts[0].co.dot(g.verts[i].co.cross(g.verts[i + 1].co)) / 6 for i in range(1, len(g.verts) - 1))
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen: seen.add(h); stack.append(h)
        if vol < 1e-12: inverted += 1
    vs = [v.co for v in bm.verts]
    mn = [min(v[i] for v in vs) for i in range(3)]; mx = [max(v[i] for v in vs) for i in range(3)]
    bm.free()
    return tris, mn, mx, [m.name for m in ob.data.materials], open_edges, inverted

sk.clear_scene()
ok = True; done = []
print("PROPS-EXPORT -----------------------------------------------------------------")
for name, make in BUILD.items():
    if ONLY and not any(t in name for t in ONLY): continue
    ob = make(); assert ob.name == name, (ob.name, name)
    tris, mn, mx, mats, open_edges, inverted = stats(ob); budget = budget_for(name)
    if not DRY: export_one(ob, OUT / f"{name}.glb")
    good = tris <= budget and open_edges == 0 and inverted == 0 and all(m.startswith("PAL_") for m in mats)
    ok = ok and good; done.append(name)
    print(f"PROPS {name:24s} tris={tris:4d}/{budget:<4d} size=({mx[0] - mn[0]:.2f}, {mx[1] - mn[1]:.2f}, {mx[2] - mn[2]:.2f}) zmin={mn[2]:.3f} "
          f"offen={open_edges} innen={inverted} mats={len(mats)} {'OK' if good else 'FEHLER'}")
    bpy.data.objects.remove(ob, do_unlink=True)
print("PROPS-EXPORT", "ALLES OK" if ok else "FEHLER", f"({len(done)} Modelle)", "(nichts geschrieben, --dry)" if DRY else f"-> {OUT}")
if not ok or not done: sys.exit(1)
