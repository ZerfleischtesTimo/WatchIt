"""Exportiert die ganze Natur (assets_trees.py: Baeume, Straeucher, Farn, Gras; assets_forest.py: Felsen, Totholz, Blumen, Schilf, Pilze) nach godot/assets/models/. Aufruf: bash tools/blender/run_blender.sh
tools/blender/export_trees.py [--only=Fir] [--dry]. BUDGET liest auch der Validator."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import stylekit as sk
import assets_trees as T
import assets_forest as F
OUT = Path(__file__).resolve().parents[2] / "godot/assets/models"; ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = next((a.split("=", 1)[1] for a in ARGS if a.startswith("--only=")), "")
BUDGET = {"SM_Env_FirA": 1600, "SM_Env_FirB": 2200, "SM_Env_FirC": 1300, "SM_Env_FirMidA": 260, "SM_Env_FirMidB": 300, "SM_Env_FirMidC": 240,
          "SM_Env_FirFarA": 6, "SM_Env_FirFarB": 6, "SM_Env_FirFarC": 6, "SM_Env_BirchFar": 6, "SM_Env_FirYoungA": 500, "SM_Env_FirYoungB": 700, "SM_Env_PineA": 1800, "SM_Env_OakA": 2600,
          "SM_Env_BirchA": 1900, "SM_Env_BushA": 640, "SM_Env_BushRose": 2900, "SM_Env_BerryBush": 1100, "SM_Env_FernA": 180, "SM_Env_FernB": 130, "SM_Env_GrassTuft": 24,
          "SM_Env_RockA": 2200, "SM_Env_RockB": 3800, "SM_Env_MossRock": 1700, "SM_Env_PondStones": 1700, "SM_Env_ShoreStonesA": 1300, "SM_Env_ShoreStonesB": 1300, "SM_Res_Boulder": 2700,
          "SM_Env_StumpA": 3000, "SM_Env_LogA": 2900, "SM_Res_FallenTree": 2600, "SM_Env_SnagA": 3500, "SM_Env_BranchPile": 700, "SM_Env_FlowersA": 40, "SM_Env_FlowersB": 40, "SM_Env_FlowersC": 40,
          "SM_Env_FlowerPatchA": 24, "SM_Env_FlowerPatchB": 24, "SM_Env_FlowerPatchC": 24, "SM_Env_MushroomsA": 1200, "SM_Env_MushroomRing": 1300, "SM_Env_LilyPads": 1700,
          "SM_Env_ReedsA": 600, "SM_Env_ReedsB": 400, "SM_Env_ReedClump": 900, "SM_Env_LitterA": 1500, "SM_Env_LitterB": 1200, "SM_Env_MossBed": 1400, "SM_Env_Blueberry": 360, "SM_Env_BlueberryB": 240}
BLUE = "PAL_FirBoughBlue"
BUILD = {"SM_Env_FirA": lambda n: T.fir(n, "A"), "SM_Env_FirB": lambda n: T.fir(n, "B"), "SM_Env_FirC": lambda n: T.fir(n, "C", BLUE),
         "SM_Env_FirMidA": lambda n: T.fir_mid(n, "A"), "SM_Env_FirMidB": lambda n: T.fir_mid(n, "B"), "SM_Env_FirMidC": lambda n: T.fir_mid(n, "C", BLUE),
         "SM_Env_FirFarA": lambda n: T.fir_far(n, "A"), "SM_Env_FirFarB": lambda n: T.fir_far(n, "B"), "SM_Env_FirFarC": lambda n: T.fir_far(n, "C"), "SM_Env_BirchFar": T.birch_far,
         "SM_Env_FirYoungA": lambda n: T.fir(n, spec=T.YOUNG["A"]), "SM_Env_FirYoungB": lambda n: T.fir(n, spec=T.YOUNG["B"]),
         "SM_Env_PineA": T.pine, "SM_Env_OakA": T.oak, "SM_Env_BirchA": T.birch, "SM_Env_BushA": T.bush, "SM_Env_BushRose": T.rose_bush,
         "SM_Env_BerryBush": lambda n: T.bush(n, 84, "PAL_LeafBush", (.42, .38, .46), 62, .27, ("PAL_BerryBlue", .30, .017), 5, 3),
         "SM_Env_FernA": T.fern_plant, "SM_Env_FernB": lambda n: T.fern_plant(n, 92, 8, .5), "SM_Env_GrassTuft": T.grass_tuft}
BUILD.update(F.BUILD)
sk.clear_scene(); ok = True
for name, make in BUILD.items():
    if ONLY and not any(o in name for o in ONLY.split(",")): continue
    ob = make(name); me = ob.data; me.calc_loop_triangles(); n = len(me.loop_triangles); good = n <= BUDGET[name]; ok &= good
    for o in bpy.context.scene.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    if "--dry" not in ARGS: sk.surf.export_glb(OUT / f"{name}.glb")
    print(f"TREES {name:20s} tris={n}/{BUDGET[name]} dims={tuple(round(d, 2) for d in ob.dimensions)} {'OK' if good else 'FEHLER'}"); ob.location.x += 5000
print("TREES-EXPORT", "ALLES OK" if ok else "FEHLER")
if not ok: sys.exit(1)
