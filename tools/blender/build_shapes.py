"""Soll-Quader der setzbaren Bauteile und Moebel (ohne bpy; gemeinsam fuer assets_build.py, export_build.py und
validate_models.py). Spiegelt `BuildShapes` in godot/src/Build/BuildGrid.cs: das Spiel setzt Bauteile als Quader ins 1-m-Raster,
die Modelle `SM_Build_<Id>.glb` muessen denselben Platz einnehmen (gleicher Pivot, gleiche Ausrichtung), damit nur das Mesh
getauscht wird. Alle Masse kommen aus data/tuning.json (build.*, build.place.*), data/buildparts.json und data/furniture.json.

Koordinaten hier: Blender (Meter, Z oben, Front -Y). Godot = (x, z, -y). Der Quader des Spiels liegt in Godot so:
  Boden            Pivot Oberkante Mitte            x +-Zelle/2, z +-Zelle/2, y -Staerke..0
  Wand, Gelaender  Pivot Kantenmitte unten          Breite entlang X, Dicke +-wall_thickness/2 entlang Z, y 0..Hoehe
  Fenster-Einsatz  Pivot Kantenmitte unten (Wand!)  x +-Breite/2, y Bruestung..Bruestung+Hoehe, Dicke +-0.4*wall_thickness/2
  Tuer-Einsatz     Pivot Kantenmitte unten (Wand!)  Blatt steht 90 Grad offen um die linke Kante: x -B/2..-B/2+Blatt, z -B..0
  Treppe           Pivot Antritt Mitte              Lauf nach -Z (Blender +Y), Steigung +Y, Breite stair_width_m
  Moebel           Pivot Boden Mitte                footprint[0] entlang X, footprint[1] entlang Z, Hoehe height_m

Abweichungen der Modelle vom Quader stehen in `expect()` je Slot bzw. Id, mit Grund. Der Validator prueft genau das (T3)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOL = 0.003   # m: so genau muss ein Modell den Soll-Quader treffen (Dielen der Boeden sind 0.998 m lang; Wandteile genau 1 m, sonst Fuge)


def _load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


TUNING = _load("tuning.json")["build"]
PLACE = TUNING["place"]
PARTS = {p["id"]: p for p in _load("buildparts.json")["parts"]}
FURNITURE = {f["id"]: f for f in _load("furniture.json")["furniture"]}

CELL = TUNING["grid_cell_m"]; WALL_H = TUNING["wall_height_m"]; LEVEL_H = TUNING["level_height_m"]
WALL_T = PLACE["wall_thickness_m"]; FLOOR_T = PLACE["floor_thickness_m"]; RAIL_H = PLACE["railing_height_m"]
LEAF = WALL_T * 0.4   # Dicke von Tuerblatt und Fensterfluegel (BuildShapes: wt * 0.4)
STAIR_W = PLACE["stair_width_m"]
# Oeffnungen (Breite, Hoehe, Bruestung). Die grosse Oeffnung folgt dem Turm-Modul SM_Bld_WallWindowLarge (0.9 x 1.2 m,
# Bruestung 0.95 m), damit gesetzte Fensterwaende aussehen wie die Kabine und die Startteile des Turms deckungsgleich sitzen.
# tuning.build.place.window_large_m sagt heute [0.8, 1.2, 0.8]; das betrifft nur das Loch im Platzhalter und die Scheibe,
# nicht den Aussenquader der Wand. Empfehlung: Tuning auf [0.9, 1.2, 0.95] setzen, dann ist TOWER_WINDOW_LARGE ohne Wirkung.
TOWER_WINDOW_LARGE = (0.9, 1.2, 0.95)
OPENINGS = {"door": (PLACE["door_width_m"], PLACE["door_height_m"], 0.0),
            "window_small": tuple(PLACE["window_small_m"]),
            "window_large": TOWER_WINDOW_LARGE}
OPENING_DEVIATION = {k: (tuple(PLACE[f"{k}_m"]), v) for k, v in OPENINGS.items()
                     if k != "door" and tuple(PLACE[f"{k}_m"]) != tuple(v)}
SLOTS = set(PLACE["slots"]); STAIR_PARTS = set(PLACE["stair_parts"])
STATES = ("Broken", "Boarded")   # Namenszusatz der Zustands-Varianten: SM_Build_<Id>_<Zustand>


def placeable_parts():
    """Ids aus buildparts.json, die das Bausystem setzen kann oder nach dem Freischalten setzen wird (Reihenfolge der Datei)."""
    out = []
    for p in PARTS.values():
        if p.get("core") or p["slot"] not in SLOTS: continue
        if p["slot"] == "stair" and p["id"] not in STAIR_PARTS: continue
        out.append(p["id"])
    return out


def menu_furniture():
    """Moebel, die im Baumenue ohne Sperre stehen (BuildCatalog: nicht gefunden / aus Ausruestung / reparierbar / versteckt,
    keine unlock-Bedingung, nicht an der Wand, ohne Strom)."""
    out = []
    for f in FURNITURE.values():
        if f.get("found") or f.get("from_equipment") or f.get("repair_from") or f["id"] in PLACE["hidden"]: continue
        if f.get("unlock") or f.get("wall_mounted") or f.get("requires_power"): continue
        out.append(f["id"])
    return out


def wall_height(part):
    return part.get("height_m") or (RAIL_H if part["slot"] == "railing" else WALL_H)


def stair_run(part):
    fp = part.get("footprint") or [1, 1]
    return (fp[1] if len(fp) > 1 else 1) * CELL


def split_name(model):
    """'SM_Build_wall_planks_Broken' -> ('Build', 'wall_planks', 'Broken'); kein Bauteil/Moebel -> None."""
    for kind in ("Build", "Furn"):
        pre = f"SM_{kind}_"
        if model.startswith(pre):
            rest = model[len(pre):]
            for s in STATES:
                if rest.endswith("_" + s): return kind, rest[:-len(s) - 1], s
            return kind, rest, ""
    return None


def expect(model):
    """Soll eines Modells: dict(box=(min, max), lo=(dx, dy, dz), hi=(dx, dy, dz), loose='xyz'-Teilmenge, why=Text) oder None.
    box   = Quader des Spiels in Blender-Koordinaten.
    lo/hi = so weit darf das Modell auf der Minus- bzw. Plus-Seite ueber den Quader ragen (begruendete Abweichung).
    loose = Achsen, auf denen das Modell den Quader nicht ausfuellen muss (duennere Bretter, fehlende Teile).
    Ohne Eintrag in lo/hi/loose gilt: Aussenmasse des Modells = Quader, auf TOL genau."""
    sp = split_name(model)
    if sp is None: return None
    kind, pid, state = sp
    z0 = (0.0, 0.0, 0.0)
    if kind == "Furn":
        f = FURNITURE.get(pid)
        if f is None: return None
        w, d = f["footprint"]; h = f.get("height_m") or PLACE["furniture_height_m"]
        return dict(box=((-w / 2, -d / 2, 0.0), (w / 2, d / 2, h)), lo=z0, hi=z0, loose="", why="")
    p = PARTS.get(pid)
    if p is None: return None
    slot = p["slot"]; c = CELL / 2; t = WALL_T / 2
    if slot == "floor":
        e = dict(box=((-c, -c, -FLOOR_T), (c, c, 0.0)), lo=z0, hi=z0, loose="", why="")
    elif slot == "wall":
        h = wall_height(p)
        e = dict(box=((-c, -t, 0.0), (c, t, h)), lo=z0, hi=z0, loose="y",
                 why="Bretter 5 cm stark wie am Turm (mittig im 10-cm-Quader): die Kabinenpfosten stehen 2.5 cm hinter der Wandachse")
        if p.get("opening") in ("window_small", "window_large"):
            e["lo"] = (0.0, 0.07, 0.0); e["why"] += "; Fensterbank ragt aussen (-Y) 7 cm ueber den Quader"
    elif slot == "railing":
        h = wall_height(p)
        e = dict(box=((-c, -t, 0.0), (c, t, h)), lo=(0.05, 0.0, 0.0), hi=z0, loose="xy",
                 why="Pfosten sitzt mittig auf dem Zellen-Eckpunkt am -X-Ende (wie SM_Bld_RailingWood): ragt dort 4.5 cm ueber die "
                     "Zelle, das +X-Ende endet 4.5 cm vor dem Eckpunkt am Pfosten des Nachbarn. So stossen Gelaender in Reihe und "
                     "ueber Eck ohne Durchdringung")
    elif slot == "insert":
        ow, oh, sill = OPENINGS[p["fits"]]
        if p["fits"] == "door":
            e = dict(box=((-ow / 2, 0.0, 0.0), (-ow / 2 + LEAF, ow, oh)), lo=z0, hi=z0, loose="", why="")
        else:
            e = dict(box=((-ow / 2, -LEAF / 2, sill), (ow / 2, LEAF / 2, sill + oh)), lo=z0, hi=z0, loose="", why="")
            if "boards" in pid:
                e.update(lo=(0.06, 0.06, 0.0), hi=(0.06, 0.0, 0.0), loose="xyz",
                         why="Bretter sind aussen auf den Rahmen genagelt: liegen vor der Wand (-Y) und greifen seitlich auf die Pfosten")
    elif slot == "stair":
        run = stair_run(p)
        e = dict(box=((-STAIR_W / 2, 0.0, 0.0), (STAIR_W / 2, run, LEVEL_H)), lo=z0, hi=(0.0, 0.0, 1.2), loose="",
                 why="Handlauf steht ueber dem Lauf (der Quader des Spiels kennt nur die Stufen)")
    else:
        return None
    if state == "Broken":
        e["loose"] = "xyz"; e["why"] = (e["why"] + "; " if e["why"] else "") + "beschaedigt: Teile fehlen oder haengen"
        if slot == "railing": e["lo"] = (0.05, 0.0, 0.65); e["hi"] = (0.4, 0.0, 0.0)
        if slot == "wall": e["lo"] = (0.0, 0.07, 0.0)
    if state == "Boarded":
        e.update(lo=(0.06, 0.06, 0.0), hi=(0.06, 0.0, 0.0), loose="xyz", why="Bretter aussen auf den Rahmen genagelt")
    return e


def check(model, mn, mx):
    """Prueft die Bounding-Box (Blender) gegen expect(). -> (ok, Text). Unbekanntes Modell: (False, Grund)."""
    e = expect(model)
    if e is None: return False, "kein Bauteil bzw. Moebel mit dieser Id in data/"
    (b0, b1) = e["box"]; bad = []
    for i, ax in enumerate("xyz"):
        if mn[i] < b0[i] - e["lo"][i] - TOL: bad.append(f"{ax}min {mn[i]:+.3f} < {b0[i] - e['lo'][i]:+.3f}")
        if mx[i] > b1[i] + e["hi"][i] + TOL: bad.append(f"{ax}max {mx[i]:+.3f} > {b1[i] + e['hi'][i]:+.3f}")
        if ax not in e["loose"]:
            if mn[i] > b0[i] + TOL and e["lo"][i] == 0: bad.append(f"{ax}min {mn[i]:+.3f} statt {b0[i]:+.3f}")
            if mx[i] < b1[i] - TOL and e["hi"][i] == 0: bad.append(f"{ax}max {mx[i]:+.3f} statt {b1[i]:+.3f}")
    size = "×".join(f"{b1[i] - b0[i]:.2f}" for i in range(3))
    return not bad, f"Soll-Quader {size}" + (": " + ", ".join(bad) if bad else "")
