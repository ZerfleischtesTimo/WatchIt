"""Modell-Validator (Definition of Done fuer Assets). Prueft die AUSGELIEFERTEN Modelle: die .glb in godot/assets/models/.

Aufruf (Windows, ohne Fenster):  tools/blender/run_blender.sh tools/blender/validate_models.py [optionen]
        (mit bpy als Python-Modul): python3 tools/blender/validate_models.py [optionen]
Optionen:  [quellordner]      relativ zum Repo, Vorgabe godot/assets/models
           --out=<ordner>     Vorgabe art/style_scene/validation (report.md, bei Turntables contact_sheet.png, tt_<Name>.png)
           --only=<text>      nur Dateien, deren Name <text> enthaelt (dann wird report.md nicht ueberschrieben)
           --no-turntable     keine Turntables (sie entfallen auch von selbst, wenn Pillow in diesem Python fehlt)
Unter blender.exe zaehlen nur die Argumente hinter "--".
Exit-Code: 0 = keine harten Fehler, 1 = mindestens ein harter Fehler (T*), 2 = keine Modelle gefunden oder Import gescheitert.

Jede .glb wird frisch importiert (Blender dreht glTF Y-up zurueck nach Z-up, Front -Y) und so geprueft, wie sie im Spiel liegt:
T1 Naming, T2 Transforms, T3 Pivot, T4 Tri-Budget, T5 Palettenmaterial, T6 geschlossen, T7 Normalen aussen,
S1 Fasen (Warnung), S2 Proportionen (Warnung).

glTF trennt Ecken an harten Kanten und Materialgrenzen. Fuer T6/T7 werden Ecken darum ueber ihre Position verschmolzen:
eine Kante ist offen, wenn an ihr eine UNGERADE Zahl Flaechen haengt (1 = Loch/Karte, 3 = Flaeche steckt in einer Naht).
2 ist der Normalfall, 4 und mehr heisst nur, dass sich zwei geschlossene Teile genau an einer Kante beruehren.

T4: Budgets der Natur-Kleinmodelle, Requisiten und Sammelstellen kommen aus den BUDGET-Tabellen der Export-Quellen
(BUDGET_SOURCES, je Modellname; budgets.py geht vor), siehe budget_for.
S2: Liste SIZE.
Bilder im Ausgabeordner, die dieser Lauf nicht geschrieben hat (alte tt_*.png, contact_sheet.png), nennt der Report als veraltet.

Ausnahmen stehen unten in PIVOT_MODE, ASSEMBLIES und EXCEPTIONS, jede mit Begruendung. Sie erscheinen im Report.
Regeln lockern, damit ein Modell gruen wird, ist nicht vorgesehen: Modell korrigieren oder Ausnahme begruenden."""
import ast, importlib.util, math, re, sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SRC = "godot/assets/models"
DEFAULT_OUT = "art/style_scene/validation"
# Tri-Budgets. Reihenfolge der Suche (siehe budget_for): 1. genauer Modellname aus BUDGET_SOURCES,
# 2. diese Liste (erster Treffer als Teilwort), 3. 1000.
# Die Tabellen der Export-Skripte werden als Text gelesen (ast), nicht importiert: export_trees.py wuerde beim Import exportieren.
BUDGET_SOURCES = [("tools/blender/assets_pond.py", "name"), ("tools/blender/assets_birds.py", "name"), ("tools/blender/assets_character.py", "name"), ("tools/blender/assets_wildlife.py", "name"),
                  ("tools/blender/export_trees.py", "name"), ("tools/blender/budgets.py", "name")]   # zuletzt: geht bei gleichem Namen den Tabellen davor vor
BUDGET = [("Bld_TowerFrame", 24000), ("Bld_Roof", 6000), ("Veh_", 12000), ("Bld_Stair", 3000), ("Bld_Wall", 1400),
          ("Bld_Window", 1200), ("Bld_Railing", 1000), ("Bld_Deck", 700), ("Bld_", 3000), ("Env_Fir", 600), ("Env_Pine", 600),
          ("Env_Rock", 400), ("Env_Bush", 300), ("Env_", 800), ("Prop_", 3000), ("Furn_", 3000), ("Char_", 9000),
          ("Build_stair", 3000), ("Build_", 1400)]   # Bauteile des freien Bausystems (assets_build.py): wie Bld_Stair bzw. etwas ueber Bld_Wall
# S2 (Warnung): erwartete groesste Ausdehnung in Metern, erster Treffer als Teilwort (darum Env_FirFar vor Env_Fir).
# Natur-Kleinmodelle, Lager-Requisiten und Sammelstellen: Entwurfsmass aus den Docstrings in assets_forest.py bzw.
# assets_camp.py ("ca. 8 m", "Steinring ca. 1.1 m" ...) mit rund einem Viertel Spielraum. Wo dort kein Mass steht
# (Farn-Breite, Stumpf mit Wurzeln, Asthaufen, Schrott, Kiste, Strauch, Steine, Pilzstelle, Bretterstapel, Funkgeraet mit
# Antenne, Feldbett, Lampe, Grasbueschel), ist das Mass des Modells vom 21.12.2026 die Mitte: Das faengt Ausreisser beim Umbau.
SIZE = [("Furn_flagpole", (4.8, 5.6)), ("Furn_sun_sail", (2.9, 3.5)), ("Furn_signpost", (2.2, 2.7)), ("Furn_birdhouse", (2.2, 2.7)), ("Furn_lamp_post", (2.5, 3.2)), ("Furn_lamp_mast", (2.8, 3.5)), ("Res_Boulder", (1.0, 1.7)), ("Res_FallenTree", (1.9, 3.0)), ("Env_ReedClump", (1.2, 2.7)), ("Env_ShoreStones", (0.7, 1.7)),
        ("Env_MushroomRing", (0.6, 1.3)),
        ("Fauna_Deer", (1.0, 1.4)), ("Fauna_Hare", (0.3, 0.6)), ("Fauna_Hen", (0.35, 0.5)), ("Fauna_Cat", (0.3, 0.65)), ("Furn_cat_basket", (0.65, 0.8)), ("Furn_chicken_coop", (1.9, 2.1)), ("Char_Ranger", (1.6, 1.9)), ("Env_FirYoungA", (1.2, 2.0)), ("Env_FirYoungB", (2.2, 3.4)), ("Env_Flowers", (0.4, 0.8)), ("Env_BranchPile", (1.4, 2.3)),
        ("Env_MossRock", (1.1, 1.8)), ("Env_BerryBush", (0.7, 1.15)),
        ("Env_Reeds", (1.2, 2.7)), ("Env_LilyPads", (1.0, 1.7)), ("Env_PondStones", (1.5, 2.6)), ("Res_FishingSpot", (2.1, 3.3)),
        ("Env_FirFar", (8, 14)), ("Env_Fir", (2, 20)), ("Env_Pine", (9.5, 14.5)), ("Env_Oak", (7.5, 11.5)), ("Env_BirchFar", (8, 13)), ("Env_Jetty", (4, 6)), ("Env_Rowboat", (2.8, 4)), ("Env_LakeHut", (7, 11)), ("Env_Footbridge", (4.5, 6)), ("Env_Birch", (5.5, 8.5)),
        ("Env_Snag", (6, 10)), ("Env_Log", (2.2, 3.8)), ("Env_Stump", (0.6, 1.6)), ("Env_Fern", (0.6, 1.6)),
        ("Env_FlowerPatch", (0.2, 0.5)), ("Env_Mushrooms", (0.15, 0.5)), ("Env_GrassTuft", (0.3, 0.8)),
        ("Env_Rock", (0.3, 4)), ("Env_Bush", (0.3, 3)), ("Env_UtilityPole", (6, 10)),
        ("Prop_WashLine", (2.4, 3.6)), ("Prop_SupplyCrate", (0.4, 1.2)), ("Prop_OilLantern", (0.25, 0.45)), ("Prop_FieldCot", (1.7, 2.1)),
        ("Prop_FieldRadio", (0.9, 1.5)), ("Prop_Campfire", (0.9, 1.3)), ("Prop_LogSeat", (0.35, 0.65)),
        ("Prop_CookTripod", (1.05, 1.7)), ("Prop_GrillGrate", (0.45, 0.8)), ("Prop_CurioStump", (0.7, 1.1)), ("Prop_Curio", (0.09, 0.26)), ("Prop_", (0.1, 2.5)),
        ("Res_BranchPile", (0.5, 1.2)), ("Res_LumberStack", (1.0, 1.6)), ("Res_LooseStones", (0.3, 0.8)), ("Res_ScrapPile", (0.5, 1.2)),
        ("Res_JunkCrate", (0.5, 1.0)), ("Res_BerryBush", (0.7, 1.4)), ("Res_MushroomSpot", (0.25, 0.6)), ("Res_", (0.2, 1.6)),
        ("Fauna_Hawk", (1.0, 1.4)), ("Fauna_Bird", (0.08, 0.25)),
        ("Bld_Wall", (0.9, 2.6)), ("Bld_Window", (0.5, 1.3)), ("Bld_Deck", (0.9, 1.05)), ("Bld_Railing", (0.9, 1.2)), ("Bld_Stair", (2.5, 4.5)),
        ("Bld_TowerFrame", (6, 13)), ("Bld_Roof", (6, 8)), ("Veh_Pickup", (4, 6)), ("Bld_AntennaMast", (3, 5)),
        ("Build_stair", (3.5, 5.5)), ("Build_", (0.5, 2.6)), ("Furn_", (0.3, 2.2))]
NAME_RE = re.compile(r"^S[MK]_[A-Z][a-z]+_[A-Za-z0-9]+$")
# Bauteile und Moebel des freien Bausystems heissen nach ihrer Daten-Id (snake_case), damit der Code das Modell ohne Tabelle
# findet: SM_Build_<id aus buildparts.json>[_Broken|_Boarded|_Logs|_Shingles|_Metal|_Leaf], SM_Furn_<id aus furniture.json>. T1 prueft zusaetzlich, dass es
# die Id in data/ gibt; T3 prueft die Bounding-Box gegen den Quader des Spiels (tools/blender/build_shapes.py).
DATA_NAME_RE = re.compile(r"^SM_(Build|Furn)_[a-z][a-z0-9_]*[a-z0-9](_Broken|_Boarded|_Logs|_Shingles|_Metal|_Stone|_Timber|_Leaf)?$")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_shapes, surfacekit
KEYS = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "S1", "S2"]
GROUND_TOL = 0.07   # Unterkante darf bis 7 cm ueber oder unter dem Pivot liegen (Modelle stecken bewusst einige mm im Boden)

# --- Ausnahmen (jede mit Grund) ---------------------------------------------------------------------------------------
# Pivot-Art, wenn sie nicht "Boden-Mitte" ist und sich nicht aus dem Namen ergibt (Deck, Stair, Window, Railing).
PIVOT_MODE = {
    "SM_Prop_OilLantern": ("top", "Pivot ist der Aufhaengepunkt oben (haengt am Haken in der Kabine)"),
    "SM_Prop_Flag": ("mast", "Pivot ist die Mastkante oben, das Tuch haengt nach +X (der Wind im Shader rechnet ab dem Mast)"),
    "SM_Prop_StringBulb": ("top", "Pivot ist das Kabel der Lichterkette (Birne haengt darunter)"),
    "SM_Prop_SwingSeat": ("top", "Pivot ist die Aufhaengung der Schaukel (Build/Sway.cs dreht darum)"),
    "SM_Prop_WindChime": ("top", "Pivot ist der Haken des Windspiels (Build/Sway.cs dreht darum)"),
}
# Handwerkzeuge (tools/blender/assets_tools.py): Pivot ist der Griffpunkt, damit das Spiel sie ohne Versatz in die Hand
# haengt. Gilt nur fuer die hier genannten Namen; SM_Tool_SpottingScope steht auf dem Boden und bleibt bei Boden-Mitte.
# Geprueft wird statt der Unterkante: Ursprung liegt im Modell, hoechstens 3 cm neben der Mitte in X, Kopf nach +Z.
PIVOT_MODE.update({f"SM_Tool_{n}": ("grip", "Pivot ist der Griffpunkt (Werkzeug wird in der Hand gehalten), Kopf nach +Z")
                   for n in ("Axe", "Pickaxe", "SawBow", "Hammer", "PaintBrush", "PaintRoller", "StencilSet", "Rod", "Flashlight",
                             "HandheldRadio", "CameraPhoto", "BinocularsOld", "Binoculars8x")})
# Weiher-Modelle (tools/blender/assets_pond.py): Pivot ist der Wasserspiegel. Was im Wasser oder am schraegen Ufer steht,
# reicht bis WATER_DEPTH_MAX unter den Pivot, damit am Hang nichts schwebt. Geprueft: Unterkante zwischen -WATER_DEPTH_MAX
# und +GROUND_TOL, Pivot in der Mitte. SM_Env_LilyPads liegt auf dem Wasser und gilt als normale Boden-Mitte.
WATER_DEPTH_MAX = 0.45
PIVOT_MODE.update({n: ("water", "Pivot ist der Wasserspiegel; Halme, Pfaehle und Steine reichen bis 0.4 m darunter (Uferboeschung)")
                   for n in ("SM_Env_ReedsA", "SM_Env_ReedsB", "SM_Env_ReedClump", "SM_Env_PondStones", "SM_Res_FishingSpot")})
# Findling im Hang (tools/blender/assets_forest.py): reicht bis SUNK_MAX unter den Pivot, damit er am Hang nicht schwebt.
# Geprueft: Unterkante zwischen -SUNK_MAX und +GROUND_TOL, Pivot in der Mitte.
SUNK_MAX = 0.2
# Steg, Boot und Haeuschen (tools/blender/assets_lake.py): Pfaehle stehen im tiefen Wasser
WATER_DEEP_MAX = 1.25
PIVOT_MODE.update({n: ("deep", "Pivot ist der Wasserspiegel; Rammpfaehle reichen 1.2 m, der Bootsrumpf 0.17 m darunter") for n in ("SM_Env_Jetty", "SM_Env_Rowboat", "SM_Env_LakeHut", "SM_Env_Footbridge")})
PIVOT_MODE["SM_Env_MossRock"] = ("sunk", "Pivot ist die Bodenlinie; der Findling reicht 0.15 m darunter (Hanglage)")
# Bausteine des Satteldachs (tools/blender/assets_roof.py): Pivot ist die Mitte ihres Dachfelds auf der Ebene der Decke, jeder Baustein
# liegt an seinem Platz in diesem Feld. Geprueft: Rahmen aus Feld, Ueberstaenden und Dachhoehe (build_shapes.ROOF_CELL), je Achse.
PIVOT_ROOF = ("roofcell", "Pivot ist die Feldmitte auf der Deckenebene; Traufe, Giebel und First sitzen an ihrem Platz im Feld")
# Kiesel (tools/blender/assets_forest.py) und Tannen (assets_trees.py): gleiche Pivot-Art.
PIVOT_MODE.update({n: ("sunk", "Pivot ist die Bodenlinie; die Kiesel reichen 0.12 m darunter (Ufer, Hang)") for n in ("SM_Env_ShoreStonesA", "SM_Env_ShoreStonesB")})
PIVOT_MODE.update({n: ("sunk", "Pivot ist die Bodenlinie; Stammfuss und Wurzeln reichen 0.18 m darunter (am Hang schwebt die Talseite sonst)")
                   for n in ("SM_Env_FirA", "SM_Env_FirB", "SM_Env_FirC")})
from moved import MOVED
for _n in MOVED:                                                                # Natur aus export_trees.py: im Boden verankert (Zweig-Karten, Stammfuss, Felsen)
    if _n not in PIVOT_MODE: PIVOT_MODE[_n] = ("rooted", "Pivot ist die Bodenlinie am Stamm; Stammfuss, Zweigkarten und Felsen reichen bis 0.4 m darunter, die Krone darf ausladen")
for _n in ("SM_Env_LitterA", "SM_Env_LitterB", "SM_Env_MossBed"): PIVOT_MODE[_n] = ("rooted", "Pivot ist die Bodenlinie; die Mooskissen stecken bis 0.13 m im Boden (Hanglage), die Streu liegt unregelmaessig darum")
PIVOT_MODE["SM_Env_MossRock"] = ("rooted", "Pivot ist die Bodenlinie; der Findling steckt bis 0.3 m im Boden (Hanglage)")
for _n in ("SM_Bld_StairWell", "SM_Bld_StairWellRuin"): PIVOT_MODE[_n] = ("rooted", "Pivot ist die Oberkante der Dielen; die Pfosten reichen 0.25 m darunter und sind seitlich an die Traeger geschraubt")
ROOTED_MAX = 0.45
# Baugruppen: mehrere Bauteile an ihrem Platz in einer .glb. Der Dateiname folgt nicht SM_<Kat>_<Name>, die Teile sind
# verschoben und gedreht. T2 entfaellt darum; alle anderen Regeln gelten je Bauteil in dessen eigenen Koordinaten.
# Ein Bauteil erkennt man am Namen seines Meshes (SM_Bld_...), der Knoten traegt den Namen des Einbauplatzes (Deck_-1_-1).
# In Baugruppen sind die Anmal-Slots mit einer Farbe belegt: PAINT_A.<farbe> / PAINT_B.<farbe> gelten dort als PAINT_A / PAINT_B.
ASSEMBLIES = {
    "Tower_Ruin": "zusammengesetzter Turm (Ruine) aus SM_Bld_*-Teilen",
    "Tower_Restored": "zusammengesetzter Turm (restauriert) aus SM_Bld_*-Teilen",
    "Tower_Core_Ruin": "Turmkern der Ruine (Geruest, Dach, gestuerzte Antenne) ohne die abbaubare Huelle, siehe data/tower_parts.json",
    "Tower_Core_Restored": "Turmkern restauriert (Geruest, Dach, Antenne) ohne die abbaubare Huelle, siehe data/tower_parts.json",
}
# Gliederfiguren (tools/blender/assets_character.py): mehrere starre Teile in einer .glb, jedes mit dem Pivot am Gelenk,
# damit das Spiel sie ohne Armature bewegt. Der Modellname steht am leeren Wurzelknoten, die Meshes heissen wie die Gelenke.
# T1: Dateiname nach Muster und genau diese Teile vorhanden. T2: Teile duerfen verschoben sein (Gelenkpunkt), aber nicht
# gedreht oder skaliert. Alle anderen Regeln gelten fuer die ganze Figur in Ruhestellung (Pivot Boden-Mitte).
JOINTED = {
    "SM_Char_Ranger": ("Hips", "Torso", "Head", "Hat", "ArmL", "ArmR", "ForearmL", "ForearmR", "LegL", "LegR", "ShinL", "ShinR", "Backpack"),
    "SM_Fauna_Deer": ("Body", "Neck", "Head", "Antlers", "LegFL", "LegFR", "LegBL", "LegBR", "ShinFL", "ShinFR", "ShinBL", "ShinBR"),
    "SM_Fauna_Hare": ("Body", "Head", "Front", "Hind"),
    **{f"SM_Fauna_Cat{k}": ("Body", "Head", "Tail", "LegFL", "LegFR", "LegBL", "LegBR") for k in ("Ginger", "Grey")},
    **{f"SM_Fauna_Cat{k}Sit": ("Body", "Head", "Tail") for k in ("Ginger", "Grey")}, **{f"SM_Fauna_Cat{k}Sleep": ("Body", "Head") for k in ("Ginger", "Grey")},
    **{f"SM_Fauna_Hen{k}": ("Body", "Head", "LegL", "LegR") for k in ("Brown", "White", "Dark")},
}
# Einzelne Regel fuer ein Modell aussetzen: {"SM_Kat_Name": {"T6": "Grund"}}. Im Report als "–" mit dem Grund.
EXCEPTIONS = {
    "SM_Fauna_Deer": {"T3": "Pivot liegt zwischen den Laeufen, der Kopf ragt nach vorn hinaus."},
    "SM_Fauna_Hare": {"T3": "Pivot liegt zwischen den Laeufen, der Kopf ragt nach vorn hinaus."},
    "SM_Prop_FootingA": {"T3": "Sockelmauer: Pivot ist die Oberkante (Unterseite des Bodens darueber), das Modell reicht 0.9 m nach unten ins Gelaende."},
    "SM_Prop_FootingB": {"T3": "Sockelmauer: Pivot ist die Oberkante (Unterseite des Bodens darueber), das Modell reicht 0.9 m nach unten ins Gelaende."},
    "SM_Prop_DoorStep": {"T3": "Tuerstufe: Pivot ist die Trittflaeche, das Modell reicht 0.9 m nach unten ins Gelaende."},
    "SM_Prop_FootingPier": {"T3": "Sockelmauer: Pivot ist die Oberkante (Unterseite des Bodens darueber), das Modell reicht 0.9 m nach unten ins Gelaende."},
    "SM_Prop_FlueCap": {"T3": "Kamin: Pivot ist der Durchstosspunkt durchs Dach, Kragen und Rohr reichen 0.3 m darunter."},
    "SM_Prop_CornerLogs": {"T3": "Hausecke: Pivot ist der Eckpunkt der Waende, das Modell fuellt das freie Viertel (Build/WallCorners.cs)."},
    "SM_Prop_CornerStone": {"T3": "Hausecke: Pivot ist der Eckpunkt der Waende, das Modell fuellt das freie Viertel (Build/WallCorners.cs)."},
    "SM_Prop_CornerTimber": {"T3": "Hausecke: Pivot ist der Eckpunkt der Waende, das Modell fuellt das freie Viertel (Build/WallCorners.cs)."},
    "SM_Prop_LanternPost": {"T3": "Pivot ist der Fuss des Pfostens, der Ausleger mit der Laterne ragt nach vorn hinaus."},
    "SM_Prop_CookTripod": {"T3": "Dreibein: Pivot ist die Feuermitte (Schwerpunkt der drei Fuesse, Unterkante bei 0); die Bounding-Box "
                                 "eines Dreiecks liegt um ein Viertel des Fussradius (0.17 m) neben dem Pivot"},
}
# ----------------------------------------------------------------------------------------------------------------------


def lookup(table, name, default):
    for k, v in table:
        if k in name: return v
    return default


def base_name(n): return re.sub(r"\.\d{3}$", "", n)


BUDGET_BY_NAME = {}     # aus BUDGET_SOURCES: genauer Modellname -> Obergrenze
BUDGET_BY_PREFIX = {}   # Quellen der Art «prefix»: Namensanfang -> Obergrenze
BUDGET_NOTES = []       # fuer den Report: was gelesen wurde bzw. was nicht lesbar war


def load_budget_tables():
    """Liest die Zuweisung BUDGET = {...} aus den Export-Quellen, ohne sie auszufuehren."""
    BUDGET_BY_NAME.clear(); BUDGET_BY_PREFIX.clear(); BUDGET_NOTES.clear()
    for rel, kind in BUDGET_SOURCES:
        table = None
        try:
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
            for node in tree.body:
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "BUDGET" for t in node.targets):
                    table = ast.literal_eval(node.value)
        except Exception as e:
            BUDGET_NOTES.append(f"`{rel}`: NICHT lesbar ({type(e).__name__}: {e}), es gelten die pauschalen Budgets"); continue
        if not isinstance(table, dict) or not all(isinstance(k, str) and isinstance(v, int) for k, v in table.items()):
            BUDGET_NOTES.append(f"`{rel}`: keine Tabelle `BUDGET = {{name: zahl}}` gefunden, es gelten die pauschalen Budgets"); continue
        (BUDGET_BY_NAME if kind == "name" else BUDGET_BY_PREFIX).update(table)
        what = "je Modellname" if kind == "name" else "je Praefix (" + ", ".join(f"{k}* = {v}" for k, v in sorted(table.items())) + ")"
        BUDGET_NOTES.append(f"`{rel}`: {len(table)} Eintraege, {what}")


def budget_for(name):
    if name in BUDGET_BY_NAME: return BUDGET_BY_NAME[name]
    for prefix in sorted(BUDGET_BY_PREFIX, key=len, reverse=True):
        if name.startswith(prefix): return BUDGET_BY_PREFIX[prefix]
    return lookup(BUDGET, name, 1000)


def clear_scene():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.cameras):
        for d in list(coll):
            if d.users == 0: coll.remove(d)


def import_glb(path):
    clear_scene()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    bpy.context.view_layer.update()
    return [o for o in bpy.data.objects if o not in before and o.type == "MESH"]


def geometry(obs, local=False):
    """Dreiecke aller Objekte als Positionslisten, Ecken ueber die Position verschmolzen (0.01 mm)."""
    key_of = {}; pts = []; faces = []; mats = []; solid = []   # solid = ohne Zweig-Karten (die sind bewusst offen: surfacekit.FOLIAGE)
    for ob in obs:
        me = ob.data; mw = ob.matrix_world
        for m in me.materials:
            if m and m.name not in mats: mats.append(m.name)
        if any(p.material_index >= len(me.materials) or me.materials[p.material_index] is None for p in me.polygons) and "<ohne Material>" not in mats:
            mats.append("<ohne Material>")
        idx = []; card = [bool(m) and surfacekit.surface_of(base_name(m.name)) in surfacekit.FOLIAGE for m in me.materials]
        for v in me.vertices:
            co = v.co if local else mw @ v.co
            k = (round(co.x, 5), round(co.y, 5), round(co.z, 5))
            i = key_of.get(k)
            if i is None: i = key_of[k] = len(pts); pts.append(Vector(co))
            idx.append(i)
        for p in me.polygons:
            f = [idx[v] for v in p.vertices]
            f = [v for j, v in enumerate(f) if v != f[j - 1]]   # entartete Ecken weg
            if len(f) < 3: continue
            faces.append(f)
            if not (p.material_index < len(card) and card[p.material_index]): solid.append(f)
    return pts, faces, mats, solid


def topology(pts, faces):
    """-> (offene Kanten, beruehrende Kanten, Inseln mit negativem Volumen, kurze Kanten < 5 cm)"""
    edge_faces = {}
    for fi, f in enumerate(faces):
        for j in range(len(f)):
            a, b = f[j - 1], f[j]
            edge_faces.setdefault((a, b) if a < b else (b, a), []).append(fi)
    odd = sum(1 for fl in edge_faces.values() if len(fl) % 2 == 1)
    touching = sum(1 for fl in edge_faces.values() if len(fl) > 2 and len(fl) % 2 == 0)
    short = sum(1 for (a, b) in edge_faces if (pts[a] - pts[b]).length < 0.05)
    parent = list(range(len(faces)))
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for fl in edge_faces.values():
        r = find(fl[0])
        for o in fl[1:]: parent[find(o)] = r
    vol = {}; origin = {}                                                       # Volumen ab einem Punkt der Insel: ab dem Weltursprung rauscht float32 bei Nagelkoepfen
    for fi, f in enumerate(faces):
        r = find(fi); o = pts[origin.setdefault(r, f[0])]; v = 0.0
        for i in range(1, len(f) - 1): v += (pts[f[0]] - o).dot((pts[f[i]] - o).cross(pts[f[i + 1]] - o)) / 6.0
        vol[r] = vol.get(r, 0.0) + v
    inverted = sum(1 for v in vol.values() if v < -1e-10)
    return odd, touching, inverted, short, len(vol)


def pivot_ok(name, mn, mx):
    if DATA_NAME_RE.match(name):   # Bauteil / Moebel: Bounding-Box gegen den Quader des Spiels, Abweichungen stehen in build_shapes.expect
        return build_shapes.check(name, mn, mx)
    dims = mx - mn; cx, cy = (mn.x + mx.x) / 2, (mn.y + mx.y) / 2
    centred = abs(cx) < max(0.15, dims.x * 0.12) and abs(cy) < max(0.15, dims.y * 0.12)
    mode = PIVOT_MODE.get(name, (None,))[0]
    if name.startswith("SM_Bld_Pitch"):
        lo, hi = build_shapes.ROOF_CELL
        return all(mn[i] >= lo[i] - 1e-3 and mx[i] <= hi[i] + 1e-3 for i in range(3)), f"x {mn.x:+.2f}..{mx.x:+.2f}, y {mn.y:+.2f}..{mx.y:+.2f}, z {mn.z:+.2f}..{mx.z:+.2f} im Dachfeld"
    if mode == "grip":
        inside = all(mn[i] - 1e-3 <= 0.0 <= mx[i] + 1e-3 for i in range(3))
        return inside and abs(cx) < 0.03 and mx.z >= -mn.z, f"z {mn.z:+.3f}..{mx.z:+.3f}, y {mn.y:+.3f}..{mx.y:+.3f}, Mitte x={cx:+.3f}"
    if mode == "top": return abs(mx.z) < GROUND_TOL and centred, f"Oberkante z={mx.z:+.3f}, Mitte ({cx:+.2f}, {cy:+.2f})"
    if mode == "mast": return abs(mn.x) < .03 and abs(mx.z) < .03 and abs(cy) < .03, f"Mastkante x={mn.x:+.3f}, Oberkante z={mx.z:+.3f}"
    info = f"Unterkante z={mn.z:+.3f}, Mitte ({cx:+.2f}, {cy:+.2f})"
    if mode == "deep": return -WATER_DEEP_MAX < mn.z < GROUND_TOL and centred, info
    if mode == "water": return -WATER_DEPTH_MAX < mn.z < GROUND_TOL and centred, info
    if mode == "rooted": return -ROOTED_MAX < mn.z < GROUND_TOL and abs(cx) < max(.15, dims.x * .15) and abs(cy) < max(.15, dims.y * .15), info
    if mode == "sunk": return -SUNK_MAX < mn.z < GROUND_TOL and centred, info
    if "Deck" in name: return abs(mx.z) < 0.02 and abs(cx) < 0.05 and abs(cy) < 0.05, f"Oberkante z={mx.z:+.3f}, Mitte ({cx:+.2f}, {cy:+.2f})"
    if "Stair" in name: return abs(mn.z) < 0.15 and abs(mn.x) < 0.2, f"Unterkante z={mn.z:+.3f}, min x={mn.x:+.2f}"
    if "Window" in name and "Wall" not in name: return -0.02 < mn.z < 0.2 and abs(cx) < 0.05, info
    if "Railing" in name: return abs(mn.z) < 0.02 and abs(cy) < 0.1, info
    return -GROUND_TOL < mn.z < GROUND_TOL and centred, info


PAINTED_RE = re.compile(r"^PAINT_[AB]\.[a-z0-9_]+$")


def check(name, obs, part=False, count=1):
    """name = erwarteter Modellname. part=True: Bauteil einer Baugruppe (eigene Koordinaten, T2 entfaellt)."""
    res = {}; hints = []
    pts, faces, mats, solid = geometry(obs[:1] if part else obs, local=part)
    tris = sum(len(f) - 2 for f in faces)
    joints = JOINTED.get(name)
    if joints and not part:
        res["T1"] = bool(NAME_RE.match(name)) and sorted(base_name(o.name) for o in obs) == sorted(joints)
        if not res["T1"]: hints.append(f"Teile {', '.join(sorted(o.name for o in obs))} statt {', '.join(sorted(joints))}")
        bad = [o.name for o in obs if (any(abs(s - 1) > 1e-4 for s in o.matrix_world.to_scale()) or abs(o.matrix_world.to_quaternion().angle) > 1e-4)]
        res["T2"] = not bad
        if bad: hints.append("Teil gedreht oder skaliert: " + ", ".join(bad))
        hints.append(f"Gliederfigur aus {len(joints)} starren Teilen, Pivots an den Gelenken")
    else:
        named = bool(NAME_RE.match(name)) or (bool(DATA_NAME_RE.match(name)) and build_shapes.expect(name) is not None)
        res["T1"] = named and (part or any(base_name(o.name) == name for o in obs))
        if not res["T1"]: hints.append("Name passt nicht zum Muster bzw. Id fehlt in data/" if not named else f"Objekt heisst {', '.join(sorted({o.name for o in obs}))}")
    if joints and not part: pass
    elif part: res["T2"] = None
    else:
        bad = [o.name for o in obs if (o.matrix_world.to_translation().length > 1e-4 or any(abs(s - 1) > 1e-4 for s in o.matrix_world.to_scale())
                                       or abs(o.matrix_world.to_quaternion().angle) > 1e-4)]
        res["T2"] = not bad
        if bad: hints.append("Transform nicht angewendet: " + ", ".join(bad))
    if not pts:
        return dict(name=name, count=count, tris=0, budget=0, dims=(0, 0, 0), mats=[], res={k: False for k in KEYS}, hints=["kein Mesh"])
    mn = Vector((min(v.x for v in pts), min(v.y for v in pts), min(v.z for v in pts)))
    mx = Vector((max(v.x for v in pts), max(v.y for v in pts), max(v.z for v in pts)))
    dims = mx - mn
    ok, info = pivot_ok(name, mn, mx); res["T3"] = ok
    if not ok: hints.append("Pivot: " + info)
    budget = budget_for(name); res["T4"] = tris <= budget
    if not res["T4"]: hints.append(f"{tris - budget} Dreiecke ueber dem Budget")
    base = [base_name(m) for m in mats]
    wrong = [m for m in base if not (m.startswith("PAL_") or m in ("PAINT_A", "PAINT_B") or (part and PAINTED_RE.match(m)))]
    res["T5"] = not wrong and len(base) > 0
    if wrong: hints.append("Material: " + ", ".join(wrong))
    odd, touching, inverted, short, n_isl = topology(pts, solid)
    res["T6"] = odd == 0
    if odd: hints.append(f"{odd} offene Kanten")
    res["T7"] = inverted == 0
    if inverted: hints.append(f"{inverted} von {n_isl} Inseln mit Normalen nach innen")
    res["S1"] = short > 0 or "Glass" in name
    if not res["S1"]: hints.append("keine Fasen gefunden (S1)")
    lo, hi = lookup(SIZE, name, (0.05, 30)); big = max(dims)
    res["S2"] = lo <= big <= hi
    if not res["S2"]: hints.append(f"Groesse {big:.2f} m ausserhalb {lo}–{hi} m (S2)")
    exc = dict(EXCEPTIONS.get(name, {}))
    if name.startswith("SM_Bld_Pitch"): hints.append("Pivot-Art «" + PIVOT_ROOF[0] + "»: " + PIVOT_ROOF[1])
    if name in PIVOT_MODE: hints.append("Pivot-Art «" + PIVOT_MODE[name][0] + "»: " + PIVOT_MODE[name][1])
    exp = build_shapes.expect(name) if DATA_NAME_RE.match(name) else None
    if exp and res["T3"]: hints.append(info + (" · Abweichung: " + exp["why"] if exp["why"] else ""))
    for k, why in exc.items():
        if res.get(k) is False: res[k] = None; hints.append(f"Ausnahme {k}: {why}")
    return dict(name=name, count=count, tris=tris, budget=budget, dims=tuple(round(d, 2) for d in dims), mats=mats, res=res, hints=hints)


def check_assembly(stem, obs):
    """Je Bauteil-Art (Mesh-Name ohne .001) eine Zeile; Exemplare mit gleichem Befund werden zusammengefasst."""
    groups = {}
    for o in obs: groups.setdefault(base_name(o.data.name), []).append(o)
    rows = []
    for pname in sorted(groups):
        variants = {}
        for o in groups[pname]:
            r = check(pname, [o], part=True)
            sig = (r["tris"], r["dims"], tuple(sorted(r["res"].items(), key=lambda kv: kv[0])), tuple(r["hints"]))
            if sig in variants: variants[sig]["count"] += 1
            else: variants[sig] = r
        for r in variants.values():
            r["name"] = f"{stem} › {pname}"; rows.append(r)
    return rows


def turntable(obs, out_png, size=256):
    from PIL import Image
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_cavity = True
    sc.render.resolution_x = sc.render.resolution_y = size; sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("W"); sc.world.color = (0.93, 0.9, 0.84)
    cam = bpy.data.objects.get("TTCam") or bpy.data.objects.new("TTCam", bpy.data.cameras.new("TTCam"))
    if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
    sc.camera = cam
    bb = [ob.matrix_world @ Vector(c) for ob in obs for c in ob.bound_box]
    mn = Vector((min(c.x for c in bb), min(c.y for c in bb), min(c.z for c in bb)))
    mx = Vector((max(c.x for c in bb), max(c.y for c in bb), max(c.z for c in bb)))
    ctr = (mn + mx) / 2; rad = max((c - ctr).length for c in bb)
    cam.data.lens = 50; dist = rad / math.tan(math.radians(18)) * 1.05
    cam.data.clip_end = max(100.0, dist * 4)
    tiles = []
    for i, ang in enumerate((-35, 55, 145, 235)):
        a = math.radians(ang)
        cam.location = ctr + Vector((math.cos(a) * dist, math.sin(a) * dist, dist * 0.45))
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        p = str(out_png).replace(".png", f"_{i}.png"); sc.render.filepath = p
        bpy.ops.render.render(write_still=True); tiles.append(Image.open(p).convert("RGB"))
    sheet = Image.new("RGB", (size * 4, size), "white")
    for i, t in enumerate(tiles): sheet.paste(t, (i * size, 0))
    sheet.save(out_png)
    for i in range(4): Path(str(out_png).replace(".png", f"_{i}.png")).unlink()
    return sheet


def stale_images(out, rendered):
    """tt_<Name>.png und contact_sheet.png im Ausgabeordner, die dieser Lauf nicht geschrieben hat -> [(datei, datum)], juengstes zuerst."""
    import datetime
    old = []
    for f in list(out.glob("tt_*.png")) + [out / "contact_sheet.png"]:
        if not f.is_file(): continue
        if f.name == "contact_sheet.png":
            if rendered: continue
        elif f.stem[3:] in rendered: continue
        old.append((f.stat().st_mtime, f.name))
    old.sort(reverse=True)
    return [(n, datetime.date.fromtimestamp(t).isoformat()) for t, n in old]


def script_args():
    """Unter blender.exe stehen die eigenen Argumente hinter "--" (davor: blender.exe --background --python <skript>)."""
    if "--" in sys.argv: return sys.argv[sys.argv.index("--") + 1:]
    if Path(sys.argv[0]).stem.lower().startswith("blender"): return []
    return sys.argv[1:]


def main():
    argv = script_args()
    pos = [a for a in argv if not a.startswith("--")]
    opt = {a.split("=", 1)[0]: (a.split("=", 1)[1] if "=" in a else "") for a in argv if a.startswith("--")}
    unknown = [k for k in opt if k not in ("--out", "--only", "--no-turntable")]
    if unknown or len(pos) > 1:
        print("Unbekannte Argumente:", unknown + pos[1:]); return 2
    src = Path(pos[0]) if pos else Path(DEFAULT_SRC)
    if not src.is_absolute(): src = ROOT / src
    out = Path(opt.get("--out") or DEFAULT_OUT)
    if not out.is_absolute(): out = ROOT / out
    only = opt.get("--only", "")
    files = [p for p in sorted(src.glob("*.glb")) if only in p.stem]
    if not files:
        print(f"FEHLER: keine .glb in {src}" + (f" (Filter «{only}»)" if only else "") + ". Nichts geprueft."); return 2
    load_budget_tables()
    have_pil = importlib.util.find_spec("PIL") is not None
    do_tt = "--no-turntable" not in opt and have_pil
    if "--no-turntable" in opt: tt_note = "Turntables: nicht gerendert (--no-turntable)."
    elif not have_pil: tt_note = "Turntables: uebersprungen, Pillow fehlt in diesem Python (Blender bringt es nicht mit)."
    else: tt_note = "Turntables: gerendert (tt_<Name>.png, contact_sheet.png)."
    print(tt_note)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    rows = []; sheets = []; broken = []
    for path in files:
        stem = path.stem
        try: obs = import_glb(path)
        except Exception as e:
            broken.append(f"{path.name}: Import gescheitert ({e})"); continue
        if not obs: broken.append(f"{path.name}: enthaelt kein Mesh"); continue
        if stem in ASSEMBLIES: rows += check_assembly(stem, obs)
        else: rows.append(check(stem, obs))
        if do_tt: sheets.append((stem, turntable(obs, out / f"tt_{stem}.png")))

    try: src_txt = src.relative_to(ROOT).as_posix()
    except ValueError: src_txt = str(src)
    n_files = len(files) - len(broken)
    lines = ["# Modell-Validierung", "",
             f"Quelle: `{src_txt}` (ausgelieferte .glb, frisch importiert) · {n_files} Modelle, {len(rows)} Zeilen", "", tt_note, "",
             "| Modell | Anz. | Tris / Budget | Masse (m) | " + " | ".join(KEYS) + " | Hinweise |", "|---" * (5 + len(KEYS)) + "|"]
    fails = 0; failed = []; warned = 0
    for r in rows:
        cells = []
        for k in KEYS:
            ok = r["res"][k]
            cells.append("–" if ok is None else "✔" if ok else ("⚠" if k.startswith("S") else "✗"))
            if ok is False and k.startswith("T"): fails += 1; failed.append(f"{r['name']}: {k}")
            if ok is False and k.startswith("S"): warned += 1
        lines.append(f"| {r['name']} | {r['count']} | {r['tris']} / {r['budget']} | {r['dims'][0]}×{r['dims'][1]}×{r['dims'][2]} | "
                     + " | ".join(cells) + f" | {'; '.join(r['hints'])} |")
    fails += len(broken)
    lines += ["", f"**Ergebnis:** {fails} harte Fehler (T*), {warned} Warnungen (S*)."]
    if broken: lines += ["", "Nicht pruefbar:", ""] + [f"- {b}" for b in broken]
    lines += ["", "T1 Naming · T2 Transforms angewendet · T3 Pivot · T4 Tri-Budget · T5 nur Palettenmaterial · T6 geschlossen (keine Kante mit "
              "ungerader Flaechenzahl, Ecken ueber die Position verschmolzen) · T7 Normalen aussen · S1 Fasen · S2 Proportionen · – = entfaellt bzw. Ausnahme",
              "", "## Ausnahmen", ""]
    lines += [f"- `{k}`: Pivot-Art «{v[0]}». {v[1]}." for k, v in PIVOT_MODE.items()]
    lines += [f"- `{k}.glb`: Baugruppe, {v}. T2 entfaellt, uebrige Regeln je Bauteil (Mesh-Name) in eigenen Koordinaten; "
              f"belegte Anmal-Slots `PAINT_A.<farbe>` / `PAINT_B.<farbe>` zaehlen als Anmal-Slot." for k, v in ASSEMBLIES.items()]
    lines += [f"- `{k}.glb`: Gliederfigur aus {len(v)} starren Teilen ({', '.join(v)}), Pivots an den Gelenken. T1 prueft die Teile, "
              f"T2 nur Drehung und Skalierung; uebrige Regeln fuer die ganze Figur." for k, v in JOINTED.items()]
    lines += [f"- `{k}` {rule}: {why}." for k, d in EXCEPTIONS.items() for rule, why in d.items()]
    lines += ["- `SM_Build_<id>` / `SM_Furn_<id>`: Name = Daten-Id (snake_case, optional `_Broken` / `_Boarded`). T1 verlangt die Id in "
              "`data/buildparts.json` bzw. `data/furniture.json`; T3 prueft die Bounding-Box gegen den Quader des Spiels "
              "(`tools/blender/build_shapes.py`, auf 3 mm), begruendete Abweichungen stehen in der Hinweis-Spalte."]
    lines += [f"- Alle: Unterkante darf ±{GROUND_TOL * 100:.0f} cm um den Pivot liegen (Modelle stecken bewusst einige Millimeter im Boden).",
              "", "Detail-Regeln D1–D8 werden zusaetzlich visuell geprueft (Turntable, Engine-Bild)."]
    lines += ["", "## Budgets und Groessen", "",
              "T4: zuerst der genaue Modellname, dann der Praefix aus den Export-Quellen, sonst die Liste `BUDGET` im Validator (Rest 1000).", ""]
    lines += [f"- {n}" for n in BUDGET_NOTES]
    lines += ["- S2 (Warnung): groesste Ausdehnung gegen die Liste `SIZE` im Validator; Natur-Kleinmodelle, Requisiten und Sammelstellen "
              "nach den Entwurfsmassen in `assets_forest.py` / `assets_camp.py`."]
    stale = stale_images(out, {n for n, _ in sheets})
    if stale:
        lines += ["", "## Veraltete Bilder", "",
                  f"In diesem Ordner liegen {len(stale)} Bilder aus einem frueheren Lauf, die NICHT zu diesem Report gehoeren "
                  f"(juengstes vom {stale[0][1]}). Sie zeigen den Stand von damals, nicht die geprueften Modelle:", "",
                  ", ".join(f"`{n}`" for n, _ in sorted(stale))]
    if not only: (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    if sheets and not only:
        from PIL import Image, ImageDraw
        w = sheets[0][1].width; h = sheets[0][1].height
        cs = Image.new("RGB", (w, (h + 22) * len(sheets)), "white"); d = ImageDraw.Draw(cs)
        for i, (n, sh) in enumerate(sheets):
            d.text((6, i * (h + 22) + 4), n, fill=(40, 40, 40)); cs.paste(sh, (0, i * (h + 22) + 20))
        cs.save(out / "contact_sheet.png")
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    print("\n".join(lines))
    for f in failed: print("FAIL", f)
    for b in broken: print("FAIL", b)
    print(f"MODELLE {n_files} FAILS {fails} WARNUNGEN {warned}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
