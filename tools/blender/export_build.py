"""Exportiert die Modelle des freien Bausystems nach godot/assets/models/ und teilt den Turm in Kern und Huelle:
  SM_Build_<Id>.glb, SM_Build_<Id>_Broken.glb / _Boarded.glb   Bauteile (assets_build.py), Soll-Quader aus build_shapes.py;
                                                               auch die noch nicht setzbaren (Daecher, Technik, weitere Treppen)
  SM_Furn_<Id>.glb                                             Moebel des Baumenues ohne Modell (assets_furn.py, assets_home.py)
  Tower_Core_Ruin.glb, Tower_Core_Restored.glb                 Turmkern: Geruest mit Podesten, Dach, Antenne (nicht abbaubar)
  data/tower_parts.json                                        Huelle des Turms als Liste von Bauteilen (Godot-Koordinaten)
Tower_Ruin.glb / Tower_Restored.glb (export_godot_assets.py) bleiben unberuehrt.

Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_build.py [--only=parts,furn,tower] [--id=door_trap,...]
--id: nur diese Bauteile samt Varianten (mit --only=parts).
Log: je Modell `BUILD <Name> tris=... size=... Soll OK|!!`, am Ende `BUILD-EXPORT ALLES OK` oder Exit-Code 1."""
import json, math, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import stylekit as sk
import build_shapes as S
import assets_build as AB
import assets_wall as AW
import assets_furn as AF
import assets_home as AH
import assets_small as ASM
AF.FURNITURE.update(ASM.SMALL)
AF.FURNITURE.update(AH.HOME)   # erst hier: assets_home benutzt assets_furn

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
TABLE = ROOT / "data/tower_parts.json"
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
IDS = next((a.split("=", 1)[1].split(",") for a in argv if a.startswith("--id=")), None); want = lambda pid: IDS is None or pid in IDS
ONLY = next((a.split("=", 1)[1].split(",") for a in argv if a.startswith("--only=")), ["parts", "furn", "tower"])
problems = []; exported = []


def export(objs, path):
    for o in bpy.context.scene.objects: o.select_set(False)
    for o in objs: o.hide_render = False; o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    sk.surf.export_glb(path)


def single(ob):
    """Pruefen (Soll-Quader, Material), exportieren, Objekt wieder entfernen."""
    me = ob.data; tris = sum(len(p.vertices) - 2 for p in me.polygons)
    mn = [min(v.co[i] for v in me.vertices) for i in range(3)]; mx = [max(v.co[i] for v in me.vertices) for i in range(3)]
    ok, info = S.check(ob.name, mn, mx)
    mats = sorted(m.name for m in me.materials)
    bad = [m for m in mats if not (m.startswith("PAL_") or m in ("PAINT_A", "PAINT_B"))]
    if bad: ok = False; info += " Material: " + ",".join(bad)
    e = S.expect(ob.name); dev = f" [Abweichung: {e['why']}]" if e and e["why"] else ""
    print(f"BUILD {ob.name}: tris={tris} size=({mx[0] - mn[0]:.3f},{mx[1] - mn[1]:.3f},{mx[2] - mn[2]:.3f}) "
          f"min=({mn[0]:+.3f},{mn[1]:+.3f},{mn[2]:+.3f}) max=({mx[0]:+.3f},{mx[1]:+.3f},{mx[2]:+.3f}) mats={','.join(mats)} "
          f"{'Soll OK' if ok else '!! ' + info}{dev}")
    if not ok: problems.append(f"{ob.name}: {info}")
    export([ob], OUT / f"{ob.name}.glb"); exported.append(ob.name)
    bpy.data.objects.remove(ob, do_unlink=True)


# ---------------------------------------------------------------------------------------------------------------- Bauteile
if "parts" in ONLY:
    sk.clear_scene()
    for pid in S.placeable_parts():
        if pid not in AB.PARTS: problems.append(f"{pid}: setzbar laut buildparts.json, aber keine Funktion in assets_build.PARTS"); continue
        if want(pid): single(AB.PARTS[pid](AB.model_name(pid)))
    for (pid, state), fn in AB.VARIANTS.items():
        if want(pid): single(fn(AB.model_name(pid, state)))
    for fn in AW.CORNERS:                                                       # Ecken der Waende (Build/WallCorners.cs), kein Bauteil
        ob = fn()
        if not want(ob.name[8:]): bpy.data.objects.remove(ob, do_unlink=True); continue
        print(f"BUILD {ob.name}: tris={sum(len(p.vertices) - 2 for p in ob.data.polygons)}"); export([ob], OUT / f"{ob.name}.glb"); exported.append(ob.name); bpy.data.objects.remove(ob, do_unlink=True)
    extra = [p for p in AB.PARTS if p not in S.placeable_parts()]
    for pid in filter(want, extra): single(AB.PARTS[pid](AB.model_name(pid)))
    if extra: print("BUILD Hinweis: Modelle auf Vorrat (Slot im Spiel noch nicht setzbar):", extra)
    none = [i for i, p in S.PARTS.items() if not p.get("core") and not p.get("boxes") and p.get("shape") != "pitched" and i not in AB.PARTS]
    if none: problems.append(f"Bauteile ohne Modell: {none}")

# ---------------------------------------------------------------------------------------------------------------- Moebel
if "furn" in ONLY:
    sk.clear_scene()
    for fid in S.menu_furniture():
        model = S.FURNITURE[fid].get("model")
        if model and not model.startswith("SM_Furn_"): continue                  # hat schon ein Requisiten-Modell (SM_Prop_*)
        if fid not in AF.FURNITURE: problems.append(f"{fid}: im Baumenue ohne Sperre, aber kein Modell in assets_furn.FURNITURE"); continue
        single(AF.FURNITURE[fid](f"SM_Furn_{fid}"))

# ---------------------------------------------------------------------------------------------------------------- Turm
CORE_NODES = ("TowerFrame", "StairWell", "Roof", "Antenna", "AntennaFallen")
# Treppenloch der Kabine (build_style_scene.tower: hatch). Diese Zellen haben nie einen Boden und stehen nicht in der Liste.
HATCH = {(-1, -1), (0, -1), (1, -1), (-1, 0), (0, 0), (1, 0)}
DECK_Z = 9.045; SILL = S.OPENINGS["window_large"][2]
MODULES = {   # Mesh-Name des Turm-Moduls -> (Bauteil-Id, Zustand)
    "SM_Bld_StairFlight": ("stair_straight", "ok"), "SM_Bld_StairFlightBroken": ("stair_straight", "broken"),
    "SM_Bld_StairFlightBrokenB": ("stair_straight", "broken"),
    "SM_Bld_DeckCell": ("floor_planks", "ok"),
    "SM_Bld_WallWindowLarge": ("wall_window_large", "ok"), "SM_Bld_WallWindowLargeDamaged": ("wall_window_large", "broken"),
    "SM_Bld_WindowCross": ("window_cross", "ok"), "SM_Bld_WindowCrossBroken": ("window_cross", "broken"),
    "SM_Bld_WindowBoardsLarge": ("window_cross", "boarded"),
    "SM_Bld_RailingWood": ("railing_wood", "ok"),
}
DOC = (
    "Huelle des Turms als Bauteile (erzeugt von tools/blender/export_build.py aus build_style_scene.tower; nicht von Hand aendern). "
    "ruin / restored = Zustand bei Spielstart bzw. Zielbild. Je Eintrag: part = Id aus buildparts.json, pos = [x, y, z] in "
    "Godot-Koordinaten relativ zum Turmfuss (Turmmitte am Boden; y oben), yaw_deg = Drehung um die Hochachse (Godot Rotation.Y), "
    "state = ok | broken | boarded | missing, node = Knotenname des Teils in Tower_Ruin.glb / Tower_Restored.glb (bei missing: der "
    "Name, den das Teil im ganzen Turm haette). "
    "Umrechnung aus Blender (Z oben, Front -Y): Godot (x, y, z) = Blender (x, z, -y); yaw_deg = Blender-Drehung um Z in Grad "
    "(gleicher Drehsinn). Ausnahme Treppe: das Turm-Modul laeuft bei Drehung 0 nach Blender +X, SM_Build_stair_straight nach "
    "Blender +Y (Godot -Z, wie BuildShapes), darum yaw_deg = Modul-Drehung - 90. Fenster: pos ist die Kantenmitte unten der Wand "
    "(Pivot der Einsaetze im Bausystem), nicht die Bruestung. Haengende Gelaender der Ruine (RailHang*): pos ist die Balkonkante, "
    "das Modell traegt Absacken und Kippen selbst. "
    "Modell je Eintrag: ok -> SM_Build_<part>.glb, broken -> SM_Build_<part>_Broken.glb, boarded -> SM_Build_<part>_Boarded.glb "
    "(= SM_Build_window_boards_large.glb), missing -> kein Modell (Luecke, hier fehlt das Teil). Pivot und Ausrichtung der Modelle "
    "= Quader aus BuildShapes: Boden Oberkante Mitte, Wand/Gelaender/Einsatz Kantenmitte unten (Breite entlang X, Aussenseite "
    "Godot +Z bei yaw 0), Treppe Antritt Mitte (Lauf nach -Z). "
    "Raster: Kabinenboden-Oberkante liegt bei y = 9.045 (Dielen 4.5 cm auf den Traegern bei 9.0), die Treppenlaeufe beginnen bei "
    "y = 0 / 3.045 / 6.045 und stehen in z bei 0.5 / -0.5 / 0.65: das liegt neben dem Raster des Bausystems (Hoehenstufe 0.5 m, "
    "Treppenantritt auf einer Zellkante). Kabinenboden, Waende und Gelaender liegen in x/z genau auf Zellmitten bzw. Zellkanten. "
    "Treppenloch der Kabine: Zellen (x, z) = (-1..1, 0..1) haben nie einen Boden und fehlen in der Liste. "
    "Nicht in der Liste, sondern im Kern (Tower_Core_Ruin.glb / Tower_Core_Restored.glb): Stuetzgeruest mit Fundamenten, Streben, "
    "Traegern, Kabinenpfosten, Kopfschwelle und den beiden Podestboeden (y = 3.045 und 6.045, Teil des Geruest-Meshes), Dach, Antenne. "
    "Farben der Anmal-Slots am Turm: Ruine PAINT_A #8C5446, PAINT_B #CFC3AA, Boden und Fensterbretter PAINT_A #8E7A66; "
    "restauriert PAINT_A #9E3B2C, PAINT_B #EFE6CF, Boden PAINT_A #B98552.")


def g_pos(x, y, z):
    r = lambda v: round(v, 3) + 0.0
    return [r(x), r(z), r(-y)]


def tower_rows(objs, ruin):
    rows = []; seen = set()
    for o in objs:
        node = o.name; seen.add(node)
        if node in CORE_NODES: continue
        mesh = o.data.name.split(".")[0]
        if mesh not in MODULES: problems.append(f"Turm: Modul {mesh} (Knoten {node}) hat keine Zuordnung"); continue
        part, state = MODULES[mesh]; x, y, z = o.location; yaw = math.degrees(o.rotation_euler.z)
        if part == "stair_straight": yaw -= 90
        if part == "window_cross": z -= SILL
        if node.startswith("RailHang"): state = "broken"; z = DECK_Z
        rows.append(dict(part=part, pos=g_pos(x, y, z), yaw_deg=int(round(yaw)) % 360, state=state, node=node))
    for cx in range(-3, 4):                                                    # fehlende Bodenzellen (morsch oder abgestuerzt)
        for cy in range(-3, 4):
            node = f"Deck_{cx}_{cy}"
            if (cx, cy) in HATCH:
                if node in seen: problems.append(f"Turm: {node} liegt im Treppenloch")
                continue
            if node not in seen: rows.append(dict(part="floor_planks", pos=g_pos(cx, cy, DECK_Z), yaw_deg=90, state="missing", node=node))
    k = 0
    for nx, ny, rz in ((0, -1, 0), (1, 0, 90), (0, 1, 180), (-1, 0, 270)):       # fehlende Gelaender (gleiche Zaehlung wie tower())
        for i in range(7):
            t = -3 + i; x = nx * 3.5 + (t if ny != 0 else 0); y = ny * 3.5 + (t if nx != 0 else 0)
            if f"Rail{k}" not in seen and f"RailHang{k}" not in seen:
                rows.append(dict(part="railing_wood", pos=g_pos(x, y, DECK_Z), yaw_deg=rz, state="missing", node=f"Rail{k}"))
            k += 1
    order = {"stair_straight": 0, "floor_planks": 1, "wall_window_large": 2, "window_cross": 3, "railing_wood": 4}
    nat = lambda s: [(0, int(t), "") if re.fullmatch(r"-?\d+", t) else (1, 0, t) for t in re.split(r"(-?\d+)", s) if t]
    rows.sort(key=lambda r: (order[r["part"]], nat(r["node"])))
    if not ruin and any(r["state"] != "ok" for r in rows): problems.append("Turm: restaurierter Zustand enthaelt beschaedigte Teile")
    return rows


if "tower" in ONLY:
    import build_style_scene as B
    a = B.make_assets(export=False)
    table = {"_doc": DOC}
    for state in ("ruin", "restored"):
        before = set(bpy.data.objects)
        B.tower(a, state, z0=0.0, with_pole=False)
        objs = [o for o in bpy.data.objects if o not in before]
        core = [o for o in objs if o.name in CORE_NODES]
        if len(core) != 4: problems.append(f"Turm {state}: Kern hat {len(core)} statt 4 Knoten ({[o.name for o in core]})")
        export(core, OUT / f"Tower_Core_{state.capitalize()}.glb"); exported.append(f"Tower_Core_{state.capitalize()}")
        table[state] = rows = tower_rows(objs, state == "ruin")
        cnt = {}
        for r in rows: cnt[(r["part"], r["state"])] = cnt.get((r["part"], r["state"]), 0) + 1
        print(f"TOWER {state}: Kern {[o.name for o in core]}, Huelle {len(rows)} Eintraege: " +
              ", ".join(f"{p}/{s}={n}" for (p, s), n in sorted(cnt.items())))
        for r in rows:                                                         # jedes Teil braucht sein Modell
            if r["state"] == "missing": continue
            m = AB.model_name(r["part"], "" if r["state"] == "ok" else r["state"].capitalize())
            if not (OUT / f"{m}.glb").is_file(): problems.append(f"Turm {state}: Modell {m}.glb fehlt (Knoten {r['node']})")
        for o in objs: bpy.data.objects.remove(o, do_unlink=True)
    lines = ["{", f'  "_doc": {json.dumps(table["_doc"], ensure_ascii=False)},']
    for i, state in enumerate(("ruin", "restored")):
        lines.append(f'  "{state}": [')
        lines += ["    " + json.dumps(r, ensure_ascii=False) + ("," if j < len(table[state]) - 1 else "") for j, r in enumerate(table[state])]
        lines.append("  ]" + ("," if i == 0 else ""))
    lines.append("}")
    TABLE.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    json.loads(TABLE.read_text(encoding="utf-8"))
    print("TOWER Tabelle:", TABLE)

for k, (was, now) in S.OPENING_DEVIATION.items():
    print(f"BUILD Abweichung Oeffnung {k}: tuning.build.place.{k}_m = {list(was)}, Modelle nutzen {list(now)} (Turm-Modul)")
print("exportiert:", len(exported), exported)
if problems:
    for p in problems: print("PROBLEM", p)
    print(f"BUILD-EXPORT {len(problems)} PROBLEME"); sys.exit(1)
print("BUILD-EXPORT ALLES OK")
