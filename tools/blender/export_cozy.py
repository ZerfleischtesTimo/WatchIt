"""Exportiert die Einrichtung als .glb nach godot/assets/models/: alle Moebel (assets_furn.py, SM_Furn_<id aus furniture.json>, auch die im
Baumenue noch gesperrten), Lager-Requisiten und Sammelstellen (assets_camp.py), Werkplatz und Lieferung (assets_work.py), Kochstelle (assets_cozy.py)
und die Vorratskiste (assets_crate.py). export_camp.py und export_work.py rufen `run` mit ihrer Teilmenge auf.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_cozy.py [--only=Furn_bed,Prop_Campfire] [--dry]
Geprueft je Modell: Dreiecke (budgets.py bzw. 3000), geschlossen (ohne Zweig-Karten), Normalen aussen, Material, bei Moebeln der Soll-Quader
(build_shapes.expect). Ende: «COZY-EXPORT ALLES OK» oder Exit-Code 1."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy, bmesh
import stylekit as sk
import surfacekit as surf
import build_shapes as S
from budgets import BUDGET as LIMITS

OUT = Path(__file__).resolve().parents[2] / "godot/assets/models"
DEFAULT_LIMIT = 3000

def stats(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); leaf = [surf.surface_of(m.name) in surf.FOLIAGE for m in ob.data.materials]
    solid = [f for f in bm.faces if not leaf[f.material_index]]; tris = sum(len(f.verts) - 2 for f in bm.faces); seen = set(); inverted = 0; ends = []
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2 and not any(leaf[f.material_index] for f in e.link_faces))
    for f0 in solid:                                                           # je Insel muss das Volumen positiv sein
        if f0 in seen: continue
        stack = [f0]; seen.add(f0); vol = 0.0; isl = []
        while stack:
            g = stack.pop(); isl.append(g); vol += sum(g.verts[0].co.dot(g.verts[i].co.cross(g.verts[i + 1].co)) / 6 for i in range(1, len(g.verts) - 1))
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen: seen.add(h); stack.append(h)
        if vol < 1e-13: inverted += 1; ends.append((round(vol, 12), tuple(round(c, 3) for c in isl[0].verts[0].co), ob.data.materials[isl[0].material_index].name))
    vs = [v.co for v in bm.verts]; mn = [min(v[i] for v in vs) for i in range(3)]; mx = [max(v[i] for v in vs) for i in range(3)]; bm.free()
    return tris, mn, mx, [m.name for m in ob.data.materials], open_edges, inverted, ends

def run(models, label):
    """models = {Name: Funktion}. Baut, prueft und schreibt jedes Modell; beendet Blender mit 1, wenn eines nicht stimmt."""
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; dry = "--dry" in args; bad = []; done = 0
    only = [t for t in next((a.split("=", 1)[1] for a in args if a.startswith("--only=")), "").split(",") if t]
    sk.clear_scene(); OUT.mkdir(parents=True, exist_ok=True)
    for name, make in models.items():
        if only and not any(t in name for t in only): continue
        ob = make(); assert ob.name == name, (ob.name, name); done += 1
        tris, mn, mx, mats, open_edges, inverted, ends = stats(ob); limit = LIMITS.get(name, DEFAULT_LIMIT); why = []
        if tris > limit: why.append(f"Budget {limit}")
        if open_edges: why.append(f"{open_edges} offene Kanten")
        if inverted: why.append(f"{inverted} Inseln innen {ends[:3]}")
        if any(not (m.startswith("PAL_") or m in ("PAINT_A", "PAINT_B")) for m in mats): why.append(f"Material {mats}")
        if name.startswith(("SM_Furn_", "SM_Build_")):
            ok, info = S.check(name, mn, mx)
            if not ok: why.append(info)
        print(f"COZY {name:28s} tris={tris:4d}/{limit} size=({mx[0] - mn[0]:.3f}, {mx[1] - mn[1]:.3f}, {mx[2] - mn[2]:.3f}) z={mn[2]:+.3f}..{mx[2]:+.3f} mats={len(mats)} {'!! ' + '; '.join(why) if why else 'OK'}")
        if why: bad.append(name)
        if not dry:
            for o in bpy.context.scene.objects: o.select_set(False)
            ob.select_set(True); bpy.context.view_layer.objects.active = ob; surf.export_glb(OUT / f"{name}.glb")
        bpy.data.objects.remove(ob, do_unlink=True); sk.clear_scene()
    print(f"{label}-EXPORT", f"BEFUND {bad}" if bad else "ALLES OK", f"({done} Modelle{', nichts geschrieben' if dry else ''})")
    if bad or not done: sys.exit(1)

def named(functions): return {fn.__defaults__[0]: fn for fn in functions}

if __name__ == "__main__":
    import assets_furn as AF, assets_camp as AC, assets_work as AW, assets_cozy as AZ, assets_crate as AK, assets_home as AH, assets_tent as AT, assets_store as AST, assets_small as ASM, assets_cat as ACT, assets_curio as ACU
    run({**{f"SM_Furn_{k}": fn for k, fn in {**AF.FURNITURE, **AH.HOME, **ASM.SMALL}.items()}, **named(AC.ALL + AW.ALL + AZ.ALL + AT.ALL + AST.ALL + ACU.ALL + [AK.supply_crate, ACT.cat_basket])}, "COZY")
