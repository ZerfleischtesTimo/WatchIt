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
  Auf Vorrat modelliert, vom Spiel noch nicht setzbar (BuildShapes.Part liefert dort keinen Quader; Vorschlag fuer Pivot und Lage):
  Leiter           Pivot Antritt Mitte              eine Zelle, lehnt nach +Y, oben 0.9 m Haltegriff
  Podesttreppe     Pivot Antritt Mitte              x -0.5..1.5, y 0..2: hinauf nach +Y, Podest auf 1.5 m, zurueck bei x 0.55..1.45
  Wendeltreppe     Pivot Antritt Mitte              x -0.5..1.5, y 0..2: Saeule bei (0.5, 1.0), eine Umdrehung gegen den Uhrzeigersinn
  Falltuer         Pivot Oberkante Mitte            wie Boden
  Kabinendach      Pivot Mitte auf Kopfschwelle     Traufe +-3.3 m (Rinnen bis 3.5 m), Kabinenwand aussen 2.525 m
  Vordach-Zelle    Pivot Unterkante Mitte           Wand bei y = +0.5, faellt nach -Y, in X reihbar
  Dachflicken      Pivot Unterseite Mitte           flach in XY, 1.0 x 0.8 m
  util_*           Pivot = Fuss der Wandkante, ragt nach -Y (Dachteile: Boden Mitte); util_balcony_cell wie Boden, Wand bei y = +0.5
  Moebel           Pivot Boden Mitte                footprint[0] entlang X, footprint[1] entlang Z, Hoehe height_m

Abweichungen der Modelle vom Quader stehen in `expect()` je Slot bzw. Id, mit Grund. Der Validator prueft genau das (T3)."""
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOL = 0.003   # m: so genau muss ein Modell den Soll-Quader treffen (Dielen der Boeden sind 0.998 m lang; Wandteile genau 1 m, sonst Fuge)


def _load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


TUNING = _load("tuning.json")["build"]
PLACE = TUNING["place"]
PARTS = {p["id"]: p for p in _load("buildparts.json")["parts"]}
FURNITURE = {f["id"]: f for f in _load("furniture.json")["furniture"]}
# Daten neuer Teile, die noch in einer anderen Arbeitskopie liegen: BUILD_SHAPES_EXTRA=<json-Liste>. Was in data/ steht, geht vor.
for _e in json.loads(Path(os.environ["BUILD_SHAPES_EXTRA"]).read_text(encoding="utf-8")) if os.environ.get("BUILD_SHAPES_EXTRA") else []:
    (PARTS if "slot" in _e else FURNITURE).setdefault(_e["id"], _e)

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
CLADDINGS = ("Logs", "Shingles", "Metal", "Stone", "Timber")          # Wand mit Oeffnung in der Verkleidung der Nachbarwaende (buildparts.json cladding)
STATES = ("Broken", "Boarded", "Leaf", *CLADDINGS)   # Namenszusatz: SM_Build_<Id>_<Zustand>; Leaf = beweglicher Fluegel, Ursprung = Angel
# Aussenteile (yard) haben eigene Quader (`boxes`); ihre Modelle liefert export_yard.py. So weit darf ein Modell darueber ragen: Id -> (lo, hi, Grund)
YARD_OVER = 0.05
YARD_DEVIATION = {
    "fence_wood": ((0.0, .13, .05), (0.0, .13, .05), "Riegel enden genau auf der Zellkante (Felder stossen aneinander); Gras und Steine am Pfostenfuss"),
    "fence_gate": ((.05, .13, .05), (.05, .13, .13), "Schelle, Gras und Steine an den Pfosten; Mittelbrett des Fluegels hoeher als der Rahmen"),
    "path_stones": ((.05, .05, .05), (.05, .05, .13), "Grasbueschel zwischen den Steinen"),
    "lamp_post": ((.09, .09, .05), (.09, .09, .05), "Laternendach, Seilrolle, Gras am Fundament"),
    "lamp_mast": ((.09, .09, .05), (.09, .09, .05), "Regendach des Schaltkastens, Gras am Fundament"),
    "bench_wood": ((.05, .09, .05), (.05, .09, .05), "Armlehnen, Gras an den Fuessen"),
    "picnic_table": ((.05, .05, .05), (.05, .05, .39), "Blumenkrug auf dem Tisch"),
    "path_gravel": ((.05, .05, .05), (.05, .05, .05), "einzelne Kiesel greifen bis 5 cm in die Nachbarzelle (dort ist der Platz frei): keine Naht"),
    # assets_garden.py: Deko ohne Kollision ausserhalb der Quader
    "raised_bed": ((.13, .13, .05), (.13, .13, .26), "Gras, Blumen und Steine am Fuss; Giesskanne steht auf dem Eckbrett"),
    "wood_stack": ((.10, .12, .05), (.14, .12, .05), "Gras, Blumen und Steine am Fuss; Axt haengt an der rechten Seite"),
    "signpost": ((.05, .22, .05), (.05, .22, .05), "Gras, Blumen und Steine am Fuss"), "flagpole": ((.20, .20, .05), (.20, .20, .05), "Gras, Blumen und Steine am Fuss"),
    "sun_sail": ((.18, .20, .05), (.18, .18, .05), "Fusssteine, Gras und Seilrollen an den Pfosten"),
    "birdhouse": ((.13, .13, .05), (.13, .13, .05), "Gras, Blumen und Steine am Fuss"), "mailbox": ((.20, .23, .05), (.18, .10, .05), "Gras, Blumen und Steine am Fuss; die Klappe steht nach vorn offen"),
    "chicken_coop": ((.10, .10, .05), (.10, .10, .06), "Gras, Blumen und Steine am Fuss; Schindeln und Firstbretter ueber dem Dachquader, Deckel des Legekastens"),
    "planter": ((.14, .13, .05), (.15, .13, .10), "Gras, Blumen und Steine am Fuss; Zweige haengen ueber den Rand, Windraedchen"),
    "grill_stone": ((.14, .15, .05), (.15, .15, .10), "Gras, Blumen und Steine am Fuss; Tuch, Zange und oberste Mauersteine"),
}


def placeable_parts():
    """Ids aus buildparts.json, die das Bausystem setzen kann oder nach dem Freischalten setzen wird (Reihenfolge der Datei)."""
    out = []
    for p in PARTS.values():
        if p.get("core") or p["slot"] not in SLOTS or p.get("boxes") or p.get("shape") == "pitched": continue   # boxes: Aussenteile, export_yard.py; pitched: export_roof.py
        if p["slot"] == "stair" and p["id"] not in STAIR_PARTS: continue
        out.append(p["id"])
    return out


def menu_furniture():
    """Moebel, die im Baumenue ohne Sperre stehen (BuildCatalog: nicht gefunden / aus Ausruestung / reparierbar,
    keine unlock-Bedingung, nicht an der Wand, ohne Strom)."""
    out = []
    for f in FURNITURE.values():
        if f.get("found") or f.get("from_equipment") or f.get("repair_from"): continue
        if f.get("yard") or f.get("unlock") or f.get("wall_mounted") or f.get("requires_power"): continue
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


# Quader der Teile, die das Spiel noch nicht setzt: Id oder Slot -> (min, max) in Blender-Koordinaten. Modell liegt innerhalb.
PLANNED_BOX = {
    "stair_ladder": ((-0.45, -0.7, 0.0), (0.45, 0.0, 4.0)), "stair_switch": ((-0.5, 0.0, 0.0), (1.5, 2.0, 4.15)),
    "stair_spiral": ((-0.5, 0.0, 0.0), (1.5, 2.0, 4.1)),
    "roof_pyramid": ((-2.05, -2.05, -0.12), (2.05, 2.05, 2.35)), "roof_gable": ((-2.05, -2.05, -0.12), (2.05, 2.05, 1.75)),
    "roof_corrugated": ((-2.05, -2.05, -0.12), (2.05, 2.05, 1.1)), "roof_deck": ((-1.75, -1.9, -0.3), (1.75, 1.75, 0.02)),
    "roof_pitched": ((-0.78, -1.02, -0.22), (0.78, 1.02, 0.55)),
    "roof_cell_flat": ((-0.5, -0.55, -0.1), (0.5, 0.5, 0.45)), "roof_patch": ((-0.51, -0.41, 0.0), (0.51, 0.41, 0.08)),
    "util_balcony_cell": ((-0.5, -0.5, -0.85), (0.5, 0.5, 0.0)),
}


# Rahmen eines Satteldachfelds (assets_roof.py): Traufe mit Rinne nach -Y, First am oberen Rand +Y, Giebelueberstand nach +-X, Giebelwand bis zwei Stufen tiefer;
# in der Innenecke zum Anbau reicht das Kehlblech so weit zur Seite wie die Traufe des Anbaus
_R = TUNING.get("roof", {}); _RX = .5 + max(_R.get("verge_m", .22), _R.get("overhang_m", .35)) + .08
ROOF_CELL = ((-_RX, -.5 - _R.get("overhang_m", .35) - .16, -.12 - 2 * _R.get("pitched_rise_m", .5)),
             (_RX, .5 + .15, _R.get("pitched_base_m", .12) + _R.get("pitched_rise_m", .5) + .15))


def _yard(e, leaf=False):
    """Soll eines Aussenteils: Huelle seiner Quader (Godot -> Blender: y = -z, z = y), beim Fluegel ab der Angel."""
    hx, hy, hz = e.get("hinge_m", (0, 0, 0)) if leaf else (0, 0, 0); lo, hi = [9.0] * 3, [-9.0] * 3
    for b in e["boxes"]:
        if bool(b.get("leaf")) != leaf: continue
        (x, y, z), (sx, sy, sz) = b["at"], b["size"]; c = (x - hx, hz - z, y - hy); s = (sx / 2, sz / 2, sy / 2)
        for i in range(3): lo[i] = min(lo[i], c[i] - s[i]); hi[i] = max(hi[i], c[i] + s[i])
    a, b, why = YARD_DEVIATION.get(e["id"], ((YARD_OVER,) * 3, (YARD_OVER,) * 3, "Aussenteil: Huelle der boxes, Deko ragt hoechstens 5 cm darueber"))
    return dict(box=(tuple(lo), tuple(hi)), lo=a, hi=b, loose="", why=why)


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
        if f.get("yard") and f.get("boxes"): return _yard(f)
        w, d = f["footprint"]; h = f.get("height_m") or PLACE["furniture_height_m"]
        return dict(box=((-w / 2, -d / 2, 0.0), (w / 2, d / 2, h)), lo=z0, hi=z0, loose="", why="")
    p = PARTS.get(pid)
    if p is None: return None
    slot = p["slot"]; c = CELL / 2; t = WALL_T / 2
    if p.get("boxes"): return _yard(p, state == "Leaf")
    if state == "Leaf":
        if pid != "door_trap": return None
        w = CELL - TUNING.get("door", {}).get("trap_rim_m", 0.08)                # Rahmen beidseits zusammen, BuildShapes.Trapdoor
        return dict(box=((-w / 2, -w, -FLOOR_T), (w / 2, 0.0, 0.0)), lo=z0, hi=(0.0, 0.03, 0.012), loose="xyz",
                    why="Klappe ohne Rahmen, Ursprung = Angel (Oberkante hinten); rundum 3 mm Luft, Baender und Zugring stehen 1 cm vor")
    if pid in PLANNED_BOX:
        return dict(box=PLANNED_BOX[pid], lo=z0, hi=z0, loose="xyz", why="auf Vorrat: das Spiel setzt dieses Bauteil noch nicht (eigener Rahmen, siehe oben)")
    if slot == "floor" or pid == "door_trap":
        e = dict(box=((-c, -c, -FLOOR_T), (c, c, 0.0)), lo=z0, hi=z0, loose="", why="")
        if pid == "door_trap": e.update(hi=(0.0, 0.0, 0.012), why="Zugring und Baender stehen 1 cm ueber dem Boden")
    elif slot == "wall":
        h = wall_height(p)
        e = dict(box=((-c, -t, 0.0), (c, t, h)), lo=z0, hi=z0, loose="y",
                 why="Bretter 5 cm stark wie am Turm (mittig im 10-cm-Quader): die Kabinenpfosten stehen 2.5 cm hinter der Wandachse")
        if p.get("opening") in ("window_small", "window_large"):
            e["lo"] = (0.0, 0.07, 0.0); e["hi"] = (0.0, 0.01, 0.0); e["why"] += "; Fensterbank ragt aussen (-Y) 7 cm ueber den Quader"
        elif pid == "wall_stone": e["lo"] = (0.0, 0.04, 0.0); e["hi"] = (0.0, 0.01, 0.0); e["why"] = "Bruchsteine stehen aussen (-Y) bis 4 cm vor dem Quader"
        elif pid == "wall_logs": e["lo"] = (0.0, 0.07, 0.0); e["why"] = "Rundstaemme stehen aussen (-Y) 6.5 cm vor dem Quader, innen buendig"
    elif slot == "railing":
        h = wall_height(p)
        e = dict(box=((-c, -t, 0.0), (c, t, h)), lo=(0.05, 0.0, 0.0), hi=z0, loose="xy",
                 why="Pfosten sitzt mittig auf dem Zellen-Eckpunkt am -X-Ende (wie SM_Bld_RailingWood): ragt dort 4.5 cm ueber die "
                     "Zelle, das +X-Ende endet 4.5 cm vor dem Eckpunkt am Pfosten des Nachbarn. So stossen Gelaender in Reihe und "
                     "ueber Eck ohne Durchdringung")
    elif slot == "insert":
        ow, oh, sill = OPENINGS[p["fits"]]
        if p["fits"] == "door":
            e = dict(box=((-ow / 2, 0.0, 0.0), (-ow / 2 + LEAF, ow, oh)), lo=(0.06, 0.03, 0.0), hi=(0.05, 0.0, 0.0), loose="xy", why="Baender, Falle und Griffe stehen vor dem Blatt")
        else:
            e = dict(box=((-ow / 2, -LEAF / 2, sill), (ow / 2, LEAF / 2, sill + oh)), lo=(0.04, 0.03, 0.0), hi=(0.0, 0.05, 0.0), loose="xy", why="Beschlaege stehen vor dem Fluegel, Baender greifen auf den Rahmen")
            if "boards" in pid:
                e.update(lo=(0.06, 0.08, 0.0), hi=(0.06, 0.0, 0.0), loose="xyz",
                         why="Bretter sind aussen auf den Rahmen genagelt: liegen vor der Wand (-Y) und greifen seitlich auf die Pfosten")
    elif slot == "stair":
        run = stair_run(p)
        e = dict(box=((-STAIR_W / 2, 0.0, 0.0), (STAIR_W / 2, run, p.get("height_m") or LEVEL_H)), lo=z0, hi=(0.0, 0.0, 1.2), loose="",
                 why="Handlauf steht ueber dem Lauf (der Quader des Spiels kennt nur die Stufen)")
    else:
        return None
    if state in CLADDINGS:
        if slot != "wall" or not p.get("opening"): return None
        out = {"Logs": 0.145, "Stone": 0.115}.get(state, 0.07); inner = 0.03 if state in ("Logs", "Stone") else 0.01
        e.update(lo=(0.0, out, 0.0), hi=(0.0, inner, 0.0), why=f"Verkleidung {state}: Rahmen, Wasserschenkel und Bank stehen aussen bis {out * 100:.0f} cm vor dem Quader")
    if state == "Broken":
        e["loose"] = "xyz"; e["why"] = (e["why"] + "; " if e["why"] else "") + "beschaedigt: Teile fehlen oder haengen"
        if slot == "railing": e["lo"] = (0.05, 0.0, 0.65); e["hi"] = (0.4, 0.0, 0.0)
        if slot == "wall": e["lo"] = (0.0, 0.07, 0.006)
    if state == "Boarded":
        e.update(lo=(0.06, 0.08, 0.0), hi=(0.06, 0.0, 0.0), loose="xyz", why="Bretter aussen auf den Rahmen genagelt")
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
