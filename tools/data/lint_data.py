#!/usr/bin/env python3
"""Daten-Lint: Pflichtfelder, eindeutige IDs, Referenzen zwischen data/*.json.
Aufruf: python3 tools/data/lint_data.py  (Exit-Code 1 bei Fehlern)"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data"
errors, warnings = [], []

def load(name):
    with open(D / name, encoding="utf-8") as f:
        return json.load(f)

def err(m): errors.append(m)
def warn(m): warnings.append(m)

def unique(items, what):
    seen = set()
    for it in items:
        i = it.get("id")
        if not i: err(f"{what}: Eintrag ohne id: {it}")
        elif i in seen: err(f"{what}: doppelte id '{i}'")
        seen.add(i)
    return seen

tuning = load("tuning.json"); fires = load("fires.json"); world = load("world.json")
mats = load("materials.json"); parts = load("buildparts.json"); tower = load("tower.json")
furn = load("furniture.json"); eq = load("equipment.json"); prog = load("progression.json")
pal = load("palette.json")

mat_ids = unique(mats["materials"], "materials") | unique(mats["food"], "food")
part_ids = unique(parts["parts"], "buildparts")
cat_ids = {c["id"] for c in parts["categories"]}
furn_ids = unique(furn["furniture"], "furniture")
tool_ids = unique(eq["tools"], "tools"); upg_ids = unique(eq["upgrades"], "upgrades")
tech_ids = unique(eq["tech"], "tech"); cons_ids = unique(eq["consumables_catalog"], "catalog")
eq_ids = tool_ids | upg_ids | tech_ids
tape_ids = {t["id"] for t in prog["tapes"]["list"]}
poi_ids = {p["id"] for p in world["pois"]}
ranks = {r["rank"] for r in prog["ranks"]}
find_ids = {f.get("id") for f in prog.get("unlocks", {}).get("finds", {}).get("list", [])}

def check_cost(cost, where):
    for k, v in cost.items():
        if k not in mat_ids: err(f"{where}: unbekanntes Material '{k}'")
        if not isinstance(v, int) or v <= 0: err(f"{where}: Kosten '{k}' muss int > 0 sein")
    if len(cost) > 3: err(f"{where}: Kosten aus {len(cost)} Materialien, hoechstens 3")

def check_unlock(u, where):
    if not u: return
    for k, v in u.items():
        if k == "tower_stage" and not (0 <= v <= 5): err(f"{where}: tower_stage {v} ausserhalb 0..5")
        elif k == "rank" and v not in ranks: err(f"{where}: rank {v} unbekannt")
        elif k == "catalog" and v not in cons_ids: err(f"{where}: catalog '{v}' unbekannt")
        elif k == "tape" and v not in tape_ids: err(f"{where}: tape '{v}' unbekannt")
        elif k == "find" and v not in find_ids: err(f"{where}: find '{v}' unbekannt (progression.unlocks.finds)")
        elif k not in ("tower_stage", "rank", "catalog", "tape", "find"): err(f"{where}: unbekannter unlock-Typ '{k}'")

for p in parts["parts"]:
    w = f"buildparts.{p['id']}"
    for f in ("category", "slot", "cost", "label_de", "label_en", "paint_m2"):
        if f not in p: err(f"{w}: Pflichtfeld '{f}' fehlt")
    if p.get("category") not in cat_ids: err(f"{w}: Kategorie '{p.get('category')}' unbekannt")
    check_cost(p.get("cost", {}), w); check_unlock(p.get("unlock"), w)
    if "requires" in p and p["requires"] not in part_ids: err(f"{w}: requires '{p['requires']}' unbekannt")
    if p.get("slot") == "insert" and "fits" not in p: err(f"{w}: insert ohne 'fits'")
openings = {p["opening"] for p in parts["parts"] if "opening" in p}
for p in parts["parts"]:
    if p.get("fits") and p["fits"] not in openings: err(f"buildparts.{p['id']}: fits '{p['fits']}' hat keine passende Wand")

for f in furn["furniture"]:
    w = f"furniture.{f['id']}"
    for k in ("tags", "footprint", "cost", "comfort", "label_de"):
        if k not in f: err(f"{w}: Pflichtfeld '{k}' fehlt")
    check_cost(f.get("cost", {}), w); check_unlock(f.get("unlock"), w)
    if "from_equipment" in f and f["from_equipment"] not in eq_ids: err(f"{w}: from_equipment unbekannt")

for c in tower["ruin_start"]["core"]:
    if c["part"] not in part_ids: err(f"tower.ruin_start: Teil '{c['part']}' unbekannt")
    if c["intact"] + c.get("damaged", 0) > c["total"]: err(f"tower.ruin_start: {c['part']} intact+damaged > total")
dmg_ids = set()
for d in tower["ruin_start"].get("damage", []):
    dmg_ids.add(d["id"])
    for k in ("fix_part", "alt_fix_part"):
        if k in d and d[k] not in part_ids: err(f"tower.damage.{d['id']}: {k} '{d[k]}' unbekannt")
furn_tags = {t for f in furn["furniture"] for t in f["tags"]}
# Turmstufen: jede Bedingung ist eine Art, die Build/TowerRules.cs auswertet (TowerRules.Types), mit genau ihren Feldern.
STAGE_REQ_FIELDS = {
    "core_complete": {"part"}, "damage_max": {"damage", "max"}, "item_repaired": {"item"},
    "weather_tight_openings": set(), "glass_inserts_or_panorama": {"min"}, "furniture_tag": {"tag", "min"},
    "comfort": {"min"}, "deck_floor": set(), "railing_closed": set(), "rank": {"min"},
}
if [s["stage"] for s in tower["stages"]] != list(range(len(tower["stages"]))): err("tower.stages: Stufen muessen lueckenlos ab 0 laufen")
for s in tower["stages"]:
    for r in s["requirements"]:
        w = f"tower.stage{s['stage']}"
        typ = r.get("type")
        if typ not in STAGE_REQ_FIELDS:
            err(f"{w}: unbekannte Bedingung '{typ}' (bekannt: {', '.join(sorted(STAGE_REQ_FIELDS))})"); continue
        if set(r) - {"type"} != STAGE_REQ_FIELDS[typ]: err(f"{w}: Bedingung '{typ}' braucht genau die Felder {sorted(STAGE_REQ_FIELDS[typ])}")
        for k in ("min", "max"):
            if k in r and not (isinstance(r[k], int) and r[k] >= (1 if k == "min" else 0)): err(f"{w}: {typ}.{k} muss int >= {1 if k == 'min' else 0} sein")
        if typ == "core_complete" and r.get("part") not in part_ids: err(f"{w}: Teil '{r.get('part')}' unbekannt")
        if typ == "damage_max" and r.get("damage") not in dmg_ids: err(f"{w}: Schaden '{r.get('damage')}' unbekannt")
        if typ == "furniture_tag" and r.get("tag") not in furn_tags: err(f"{w}: Moebel-Tag '{r.get('tag')}' existiert nicht")
        if typ == "rank" and r.get("min") not in ranks: err(f"{w}: Rang {r.get('min')} unbekannt")
# Kabinenebene der Turmstufen (tower.cabin): passt zum Kernfeld der Statik, Treppenloch liegt darin und ist im Zielbild ohne Boden.
cabin = tower.get("cabin")
if not isinstance(cabin, dict): err("tower.cabin fehlt")
else:
    for k in cabin:
        if k not in ("_doc", "y_m", "deck_half_cells", "limit_half_cells", "hatch_cells", "glass_material", "height_slack_m", "comfort_max_per_kind"): err(f"tower.cabin: unbekanntes Feld '{k}'")
    if not any(abs(c["y_m"] - cabin.get("y_m", -1)) < 1e-6 and c["half_cells"] == cabin.get("deck_half_cells") for c in tuning["build"]["statics"]["core_floors"]):
        err("tower.cabin: y_m / deck_half_cells entsprechen keinem Feld in tuning.build.statics.core_floors")
    if not (isinstance(cabin.get("limit_half_cells"), int) and cabin["limit_half_cells"] >= cabin.get("deck_half_cells", 0)): err("tower.cabin.limit_half_cells muss int >= deck_half_cells sein")
    if cabin.get("glass_material") not in mat_ids: err(f"tower.cabin.glass_material '{cabin.get('glass_material')}' unbekannt")
    if not (isinstance(cabin.get("comfort_max_per_kind"), int) and cabin["comfort_max_per_kind"] >= 1): err("tower.cabin.comfort_max_per_kind muss int >= 1 sein")
    if not (isinstance(cabin.get("height_slack_m"), (int, float)) and cabin["height_slack_m"] >= 0): err("tower.cabin.height_slack_m muss >= 0 sein")
    hc = cabin.get("hatch_cells") or []
    if not hc or any(not (isinstance(c, list) and len(c) == 2 and all(isinstance(v, int) and abs(v) <= cabin.get("deck_half_cells", 0) for v in c)) for c in hc):
        err("tower.cabin.hatch_cells: mindestens eine Zelle [x, z] innerhalb des Kernfelds")

for c in eq["consumables_catalog"]:
    for k in c.get("gives", {}):
        if k not in mat_ids: err(f"catalog.{c['id']}: gives '{k}' unbekannt")
    for u in c.get("unlocks", []):
        if u not in part_ids | furn_ids: err(f"catalog.{c['id']}: unlocks '{u}' unbekannt")
    for r in c.get("replaces", []):
        if r in cons_ids: err(f"catalog.{c['id']}: replaces '{r}' gibt es noch")
    if "unlocks_palette" in c and c["unlocks_palette"] not in pal["paint_sets"]: err(f"catalog.{c['id']}: Palette unbekannt")
for e in eq["tools"] + eq["upgrades"] + eq["tech"]:
    if "price" in e and (not isinstance(e["price"], int) or e["price"] <= 0): err(f"equipment.{e['id']}: price ungueltig")
    if "requires_part" in e and e["requires_part"] not in part_ids: err(f"equipment.{e['id']}: requires_part unbekannt")

# --- materials.legacy: Materialien aelterer Spielstaende (Save/SaveMigration.cs) ---
only_mat_ids = {m["id"] for m in mats["materials"]}
tool_by_id = {t["id"]: t for t in eq["tools"]}
unique(mats["legacy"], "materials.legacy")
for l in mats["legacy"]:
    w = f"materials.legacy.{l.get('id')}"
    if l.get("id") in mat_ids: err(f"{w}: gibt es noch als Material")
    if l.get("to") not in only_mat_ids: err(f"{w}: to '{l.get('to')}' ist kein Material")
    if not (isinstance(l.get("per"), (int, float)) and l["per"] > 0): err(f"{w}: per muss > 0 sein")

veh = eq.get("vehicle")
if veh:
    for st in veh["repair_steps"]:
        check_cost(st["cost"], f"vehicle.{st['id']}")
        if "requires_catalog" in st and st["requires_catalog"] not in cons_ids: err(f"vehicle.{st['id']}: Katalog unbekannt")
for r in world.get("terrain", {}).get("roads", {}).get("segments", []):
    for k in ("from", "to"):
        if r[k] not in poi_ids: err(f"world.roads.{r['id']}: {k} '{r[k]}' ist kein POI")
for n in world["resource_nodes"]:
    if n["material"] not in mat_ids: err(f"world.node.{n['id']}: Material unbekannt")
    if n.get("tool") and n["tool"] not in tool_ids: err(f"world.node.{n['id']}: Werkzeug '{n['tool']}' unbekannt")
    if "loot" in n and (n.get("tool") or n.get("hits", 1) != 1): err(f"world.node.{n['id']}: loot nur an Stellen, die man von Hand in einem Griff leert")
    for l in n.get("loot", []):
        w = f"world.node.{n['id']}.loot"
        if l.get("material") not in only_mat_ids: err(f"{w}: Material '{l.get('material')}' unbekannt")
        if not (isinstance(l.get("chance"), (int, float)) and 0 < l["chance"] <= 1): err(f"{w}: chance muss in (0, 1] liegen")
        y = l.get("yield")
        if not (isinstance(y, list) and len(y) == 2 and all(isinstance(v, int) for v in y) and 0 < y[0] <= y[1]): err(f"{w}: yield muss [von, bis] mit 0 < von <= bis sein")
for wt, row in world["weather"]["transition"].items():
    if abs(sum(row.values()) - 1.0) > 1e-6: err(f"world.weather.transition.{wt}: Summe != 1")
if abs(sum(world["ring_fire_weight"].values()) - 1.0) > 1e-6: err("world.ring_fire_weight: Summe != 1")

for t in prog["tapes"]["list"]:
    for wh in t["where"]:
        base = wh.split("_day_")[0]
        if not (wh in poi_ids or wh.startswith(("tower_", "firefinder_", "delivery_", "old_grove"))):
            warn(f"tapes.{t['id']}: Fundort '{wh}' ist kein POI (ok, falls Spezialort)")
if len(prog["tapes"]["list"]) != prog["tapes"]["count"]: err("tapes: count stimmt nicht")
for e in prog["endings"]:
    c = e["conditions"]
    if "visit_poi" in c and c["visit_poi"] not in poi_ids: err(f"endings.{e['id']}: POI unbekannt")
tr = [r["trust_min"] for r in prog["ranks"]]
if tr != sorted(tr): err("ranks: trust_min nicht aufsteigend")

hexre = re.compile(r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")
for k, v in pal["world"].items():
    if not hexre.match(v["hex"]): err(f"palette.world.{k}: Hex ungueltig")
for s, lst in pal["paint_sets"].items():
    for c in lst:
        if not hexre.match(c["hex"]): err(f"palette.paint_sets.{s}.{c['key']}: Hex ungueltig")
for k, v in pal["ui"].items():
    if not hexre.match(v): err(f"palette.ui.{k}: Hex ungueltig")

st = fires["stages"]
if [s["stage"] for s in st] != [0, 1, 2, 3]: err("fires: Stufen muessen 0..3 sein")
if len(tuning["report"]["stage_factor"]) != 4: err("tuning.report.stage_factor braucht 4 Werte")
if len(tuning["detection"]["tower_view_factor"]) != len(tower["stages"]): err("tuning.detection.tower_view_factor != Anzahl Turmstufen")

# --- daylight.json ---
day = load("daylight.json")
dkeys = day["keys"]
if [k["hour"] for k in dkeys] != sorted(k["hour"] for k in dkeys): err("daylight.keys: nicht nach hour sortiert")
if not (0 <= day["sunrise_hour"] < day["sunset_hour"] <= 24): err("daylight: sunrise_hour/sunset_hour unplausibel")
for k in dkeys:
    w = f"daylight.keys[{k.get('hour')}]"
    if not (0 <= k["hour"] < 24): err(f"{w}: hour ausserhalb 0..24")
    for c in ("sun_color", "sky_top", "sky_horizon", "fog_color", "cloud_color", "ridge_color"):
        v = k.get(c)
        if not (isinstance(v, list) and len(v) == 3 and all(0 <= x <= 1 for x in v)): err(f"{w}: {c} muss RGB 0..1 sein")
    for n in ("sun_energy", "ambient_energy", "fog_density", "stars"):
        if not (isinstance(k.get(n), (int, float)) and k[n] >= 0): err(f"{w}: {n} muss >= 0 sein")

bd = day["backdrop"]
if not any(k["hour"] == bd["default_hour"] for k in dkeys): err("daylight.backdrop.default_hour: keine Stuetzstelle mit dieser Stunde")
if [l["radius"] for l in bd["layers"]] != sorted(l["radius"] for l in bd["layers"]): err("daylight.backdrop.layers: nicht nach radius sortiert")
for l in bd["layers"]:
    if not (0 <= l["haze"] <= 1): err("daylight.backdrop.layers: haze muss 0..1 sein")
if not (0 < day["clouds"]["cover"] < 1): err("daylight.clouds.cover muss zwischen 0 und 1 liegen")
lamp = day["lamp"]
if not (lamp["fade_in_from_hour"] < lamp["fade_in_to_hour"] and lamp["fade_out_from_hour"] < lamp["fade_out_to_hour"]): err("daylight.lamp: Blendzeiten unplausibel")

if any(k["fog_density"] > 1 for k in dkeys): err("daylight.keys: fog_density ist eine Deckkraft 0..1")

# --- Reparaturstellen (tuning.repair.spots) ---
spot_ids = unique(tuning["repair"]["spots"], "repair.spots")
for s_ in tuning["repair"]["spots"]:
    w = f"repair.spots.{s_.get('id')}"
    for k in ("part", "mode", "nodes", "requires", "count", "label", "box_center_m", "box_size_m"):
        if k not in s_: err(f"{w}: Pflichtfeld '{k}' fehlt")
    if s_.get("mode") not in ("repair", "build", "place"): err(f"{w}: mode '{s_.get('mode')}' unbekannt")
    if s_.get("mode") == "place":
        if s_.get("part") not in furn_ids: err(f"{w}: part '{s_.get('part')}' ist kein Moebel (mode place)")
        if not s_.get("model"): err(f"{w}: mode place braucht 'model'")
    elif s_.get("part") not in part_ids: err(f"{w}: part '{s_.get('part')}' ist kein Bauteil")
    if not s_.get("nodes"): err(f"{w}: nodes ist leer")
    for r in s_.get("requires", []):
        if r not in spot_ids or r == s_.get("id"): err(f"{w}: requires '{r}' unbekannt")
# --- Turm als Bauteile (tower_parts.json): Startteile der Huelle, Build/BuildService.StartPieces ---
tower_parts = load("tower_parts.json")
part_by_id = {p["id"]: p for p in parts["parts"]}
shell_slots = {"floor", "wall", "railing", "insert", "stair"}
shell_nodes = {}
for variant in ("ruin", "restored"):
    seen = set()
    for i, e in enumerate(tower_parts.get(variant, [])):
        w = f"tower_parts.{variant}[{i}] {e.get('node')}"
        for k in ("part", "pos", "yaw_deg", "state", "node"):
            if k not in e: err(f"{w}: Pflichtfeld '{k}' fehlt")
        if e.get("part") not in part_ids: err(f"{w}: part '{e.get('part')}' ist kein Bauteil")
        elif part_by_id[e["part"]].get("slot") not in shell_slots: err(f"{w}: part '{e['part']}' ist nicht setzbar (Slot {part_by_id[e['part']].get('slot')})")
        if e.get("state") not in ("ok", "broken", "boarded", "missing"): err(f"{w}: state '{e.get('state')}' unbekannt")
        if not (isinstance(e.get("pos"), list) and len(e["pos"]) == 3): err(f"{w}: pos braucht 3 Werte")
        if not e.get("node") or e["node"] in seen: err(f"{w}: node fehlt oder ist doppelt")
        seen.add(e.get("node"))
    shell_nodes[variant] = {e.get("node"): e for e in tower_parts.get(variant, [])}
if not tower_parts.get("ruin"): err("tower_parts.ruin ist leer")
# Gleiche Stellen in beiden Zustaenden (die Namen duerfen abweichen: RailHang3 in der Ruine ist Rail3 im Zielbild).
if len(shell_nodes["ruin"]) != len(shell_nodes["restored"]): err("tower_parts: ruin und restored haben nicht gleich viele Eintraege")
# Reparaturstellen der Huelle: genau ein Knoten, und das Startteil steht so da, wie die Stelle es braucht
# (repair = kaputt, build = fehlt). Stellen ohne Eintrag hier sind Kern-Stellen (Knoten im Kernmodell, prueft der Selbsttest).
shell_used = {}
for s_ in tuning["repair"]["spots"]:
    w = f"repair.spots.{s_.get('id')}"
    e = shell_nodes["ruin"].get((s_.get("nodes") or [None])[0])
    if e is None or s_.get("mode") == "place": continue
    if len(s_["nodes"]) != 1: err(f"{w}: eine Stelle der Turmhuelle hat genau einen Knoten")
    want = "broken" if s_["mode"] == "repair" else "missing"
    if e["state"] != want: err(f"{w}: Startteil {e['node']} ist '{e['state']}', die Stelle (mode {s_['mode']}) braucht '{want}'")
    if e["node"] in shell_used: err(f"{w}: Startteil {e['node']} gehoert schon zu {shell_used[e['node']]}")
    shell_used[e["node"]] = s_.get("id")
for e in tower_parts.get("ruin", []):
    if e.get("part") in part_by_id and part_by_id[e["part"]].get("slot") == "stair" and e.get("state") == "broken" and e.get("node") not in shell_used:
        err(f"tower_parts.ruin {e.get('node')}: kaputter Treppenlauf ohne Reparaturstelle")

for s in tower["stages"]:
    for r in s["requirements"]:
        if r["type"] == "item_repaired" and s["stage"] <= 1 and r["item"] not in spot_ids:
            err(f"tower.stage{s['stage']}: item_repaired '{r['item']}' hat keine Reparaturstelle")

# --- Freischalten im Baumenue (progression.unlocks, Build/UnlockService.cs, docs/plan_intro_freischalten.md) ---
# Regel: Keine Sperre ohne Weg. Jedes Teil, das im Baumenue steht und nicht «kommt spaeter» ist, muss mit dem aufgehen,
# was das Spiel heute kann: Rang, erreichbare Turmstufe, bestellbarer Katalogposten oder Fundstueck.
place = tuning["build"]["place"]
def menu_later(e, is_part):
    if e.get("later"): return True
    if is_part: return e.get("slot") not in place["slots"] or (e.get("slot") == "stair" and e["id"] not in place["stair_parts"])
    return bool(e.get("requires_power"))
menu = {}  # id -> (Eintrag, kommt spaeter)
for p in parts["parts"]:
    if not p.get("core"): menu[p["id"]] = (p, menu_later(p, True))
for f in furn["furniture"]:
    if not (f.get("found") or "from_equipment" in f or "repair_from" in f): menu[f["id"]] = (f, menu_later(f, False))
for e in parts["parts"] + furn["furniture"]:
    if "later" in e and not isinstance(e["later"], bool): err(f"{e['id']}: later muss true/false sein")

# Hoechste Turmstufe, die heute erreichbar ist (wie Build/TowerRules.MaxStage): alle Reparaturstellen erledigt, hoechster Rang,
# und fuer die Bedingungen an gesetzten Teilen nur, was im Baumenue setzbar ist und NICHT erst ab dieser Stufe aufgeht
# (kein Zirkel: eine Stufe darf nichts verlangen, das sie selbst oder eine spaetere erst freischaltet). Leer = erfuellbar.
glass_mat = (cabin or {}).get("glass_material")
def stage_req_problem(r, stage):
    done = tuning["repair"]["spots"]
    typ = r.get("type")
    def avail(is_part, pred):
        src = parts["parts"] if is_part else furn["furniture"]
        # Ohne Teile hinter Bestellung, Fund oder Tonband: Die Stufe soll ohne Einkauf und ohne Glueck erreichbar sein.
        return [e for e in src if e["id"] in menu and not menu[e["id"]][1] and (e.get("unlock") or {}).get("tower_stage", 0) < stage
                and not ({"catalog", "find", "tape"} & set(e.get("unlock") or {})) and pred(e)]
    if typ == "core_complete":
        core = next((c for c in tower["ruin_start"]["core"] if c["part"] == r.get("part")), None)
        ok = core is not None and sum(s_["count"] for s_ in done if s_["part"] == r["part"]) >= core["total"] - core["intact"]
        return "" if ok else f"zu wenige Reparaturstellen fuer '{r.get('part')}'"
    if typ == "damage_max":
        d = next((d for d in tower["ruin_start"].get("damage", []) if d["id"] == r.get("damage")), None)
        ok = d is not None and d["count"] - sum(s_["count"] for s_ in done if s_["part"] in (d["fix_part"], d.get("alt_fix_part"))) <= r["max"]
        return "" if ok else f"zu wenige Reparaturstellen fuer Schaden '{r.get('damage')}'"
    if typ == "item_repaired": return "" if r.get("item") in spot_ids else f"'{r.get('item')}' hat keine Reparaturstelle"
    if typ == "weather_tight_openings":
        walls = avail(True, lambda e: e.get("slot") == "wall" and "height_m" not in e)
        ok = any("opening" not in w_ or avail(True, lambda e: e.get("slot") == "insert" and e.get("fits") == w_["opening"]) for w_ in walls)
        return "" if ok else "keine setzbare volle Wand (samt Einsatz)"
    if typ == "glass_inserts_or_panorama":
        glazed = avail(True, lambda e: e.get("slot") == "wall" and "opening" not in e and glass_mat in e.get("cost", {}))
        for w_ in avail(True, lambda e: e.get("slot") == "wall" and "opening" in e):
            glazed += avail(True, lambda e: e.get("slot") == "insert" and e.get("fits") == w_["opening"] and glass_mat in e.get("cost", {}))
        return "" if glazed else "kein setzbares Glasfenster und keine Glaswand"
    if typ == "furniture_tag": return "" if avail(False, lambda e: r.get("tag") in e.get("tags", [])) else f"kein setzbares Moebel mit Tag '{r.get('tag')}'"
    if typ == "comfort":
        best = sum(e.get("comfort", 0) for e in avail(False, lambda e: True)) * (cabin or {}).get("comfort_max_per_kind", 1)
        return "" if best >= r.get("min", 0) else f"Wohnlichkeit {r.get('min')} nicht erreichbar (hoechstens {best})"
    if typ == "deck_floor": return "" if avail(True, lambda e: e.get("slot") == "floor") else "kein setzbarer Boden"
    if typ == "railing_closed": return "" if avail(True, lambda e: e.get("slot") in ("railing", "wall")) else "kein setzbares Gelaender"
    if typ == "rank": return "" if r.get("min") in ranks else f"Rang {r.get('min')} gibt es nicht"
    return f"unbekannte Bedingung '{typ}'"
max_stage = 0
for s in sorted(tower["stages"], key=lambda s: s["stage"]):
    problems = [p_ for p_ in (stage_req_problem(r, s["stage"]) for r in s["requirements"]) if p_]
    for p_ in problems: err(f"tower.stage{s['stage']}: nicht erfuellbar mit Teilen, die vor dieser Stufe setzbar sind: {p_}")
    if problems: break
    max_stage = s["stage"]
# Ende 1 (tuning.endings: Rang + Turmstufe) darf nicht an einer Stufe haengen, die selbst einen hoeheren Rang verlangt.
_rank_need = 0
for s in sorted(tower["stages"], key=lambda s: s["stage"]):
    _rank_need = max([_rank_need] + [r["min"] for r in s["requirements"] if r.get("type") == "rank" and isinstance(r.get("min"), int)])
    if _rank_need > tuning["endings"]["relief_requires_rank"] and s["stage"] <= tuning["endings"]["relief_requires_tower_stage"]:
        err(f"tower.stage{s['stage']}: verlangt Rang {_rank_need}, Ende 1 aber nur Rang {tuning['endings']['relief_requires_rank']}")

# Bestellbar wie Items/OrderService.Catalog: Posten mit unlocks, ohne gives, alle Teile bekannt.
cons_by_id = {c["id"]: c for c in eq["consumables_catalog"]}
def orderable_book(c): return bool(c.get("unlocks")) and not c.get("gives") and all(u in part_ids | furn_ids for u in c["unlocks"])

unl = prog.get("unlocks")
if not isinstance(unl, dict): err("progression.unlocks fehlt")
else:
    for k in unl:
        if k not in ("_doc", "start", "announce_names_max", "recent_max", "finds"): err(f"progression.unlocks: unbekanntes Feld '{k}'")
    for k in ("announce_names_max", "recent_max"):
        if not (isinstance(unl.get(k), int) and unl[k] >= 1): err(f"progression.unlocks.{k} muss int >= 1 sein")
    start_ids = unl.get("start", [])
    if not start_ids or len(set(start_ids)) != len(start_ids): err("progression.unlocks.start: leer oder mit Doppelten")
    for i in start_ids:
        if i not in menu: err(f"progression.unlocks.start: '{i}' steht nicht im Baumenue")
        elif menu[i][1] or menu[i][0].get("unlock"): err(f"progression.unlocks.start: '{i}' ist gesperrt, muss aber von Anfang an baubar sein")
    fd = unl.get("finds", {})
    for k in fd:
        if k not in ("source_node", "chance", "pity", "list"): err(f"progression.unlocks.finds: unbekanntes Feld '{k}'")
    if not (isinstance(fd.get("chance"), (int, float)) and 0 < fd["chance"] <= 1): err("progression.unlocks.finds.chance muss in (0, 1] liegen")
    if not (isinstance(fd.get("pity"), int) and fd["pity"] >= 1): err("progression.unlocks.finds.pity muss int >= 1 sein")
    unique(fd.get("list", []), "progression.unlocks.finds")
    if not (3 <= len(fd.get("list", [])) <= 5): err("progression.unlocks.finds: 3 bis 5 Fundstuecke")
    src = next((n for n in world["resource_nodes"] if n["id"] == fd.get("source_node")), None)
    if src is None: err(f"progression.unlocks.finds.source_node '{fd.get('source_node')}' ist keine Sammelstelle")
    else:
        if src.get("tool") or src.get("hits", 1) != 1: err("progression.unlocks.finds: Fundstelle muss von Hand in einem Griff zu leeren sein")
        if isinstance(fd.get("pity"), int) and len(fd.get("list", [])) * fd["pity"] > src["density_near"] + src["density_mid"]:
            err("progression.unlocks.finds: zu wenige Fundstellen fuer alle Fundstuecke (list x pity > density_near + density_mid)")
    for f in fd.get("list", []):
        w = f"progression.unlocks.finds.{f.get('id')}"
        for k in ("unlocks", "label_de", "label_en"):
            if not f.get(k): err(f"{w}: Pflichtfeld '{k}' fehlt")
        for k in f:
            if k not in ("id", "unlocks", "label_de", "label_en"): err(f"{w}: unbekanntes Feld '{k}'")
        if f.get("id") in cons_ids | eq_ids | part_ids | furn_ids: err(f"{w}: Kennung ist schon vergeben")
        for u in f.get("unlocks", []):
            if u not in menu: err(f"{w}: unlocks '{u}' steht nicht im Baumenue")
            elif (menu[u][0].get("unlock") or {}).get("find") != f.get("id"): err(f"{w}: '{u}' nennt das Fundstueck nicht in unlock.find")
            elif menu[u][1]: err(f"{w}: '{u}' ist «kommt spaeter», das Fundstueck oeffnet nichts")
for c in eq["consumables_catalog"]:
    for u in c.get("unlocks", []):
        if u in menu and (menu[u][0].get("unlock") or {}).get("catalog") != c["id"]: err(f"catalog.{c['id']}: '{u}' nennt den Posten nicht in unlock.catalog")
    if c.get("unlocks") and c.get("gives"): err(f"catalog.{c['id']}: unlocks und gives zusammen kennt der Bestellkatalog nicht")
for i, (e, later) in menu.items():
    u = e.get("unlock") or {}
    if later or not u: continue
    w = f"unlock {i}"
    if "tower_stage" in u and u["tower_stage"] > max_stage:
        err(f"{w}: Turmstufe {u['tower_stage']} ist heute nicht erreichbar (hoechstens {max_stage}); anderen Weg waehlen oder later: true")
    if "catalog" in u:
        c = cons_by_id.get(u["catalog"])
        if c is None or i not in c.get("unlocks", []): err(f"{w}: Katalogposten '{u['catalog']}' schaltet es nicht frei (unlocks)")
        elif not orderable_book(c): err(f"{w}: Katalogposten '{u['catalog']}' ist nicht bestellbar")
        elif c.get("min_rank", 0) not in ranks: err(f"{w}: Katalogposten '{u['catalog']}': min_rank unbekannt")
    if "find" in u:
        f = next((f for f in (unl or {}).get("finds", {}).get("list", []) if f.get("id") == u["find"]), None)
        if f is None or i not in f.get("unlocks", []): err(f"{w}: Fundstueck '{u['find']}' schaltet es nicht frei (unlocks)")
    if "tape" in u: err(f"{w}: Tonbaender gibt es noch nicht im Spiel; anderen Weg waehlen oder later: true")
# Startteile des Turms kann man abbauen und neu setzen: sie duerfen nie gesperrt sein.
for pid in sorted({e.get("part") for e in tower_parts.get("ruin", [])}):
    if pid in menu and (menu[pid][1] or menu[pid][0].get("unlock")): err(f"tower_parts: Startteil '{pid}' ist im Baumenue gesperrt")
# Kurve: jede erreichbare Turmstufe und jeder Rang oeffnet etwas Setzbares.
for st_ in range(1, max_stage + 1):
    if not any(not later and (e.get("unlock") or {}).get("tower_stage") == st_ for e, later in menu.values()): err(f"Turmstufe {st_} oeffnet kein setzbares Teil im Baumenue")
for r in sorted(ranks - {0}):
    if not any(not later and (e.get("unlock") or {}).get("rank") == r for e, later in menu.values()): warn(f"Rang {r} oeffnet kein setzbares Teil im Baumenue")

# --- quests.json ---
quests = load("quests.json")
if not (isinstance(quests.get("done_notice_s"), (int, float)) and quests["done_notice_s"] > 0): err("quests.done_notice_s muss > 0 sein")
QUEST_TARGETS = {  # goal.type -> erlaubte Ziele (None = kein target)
    "gathered": {m["id"] for m in mats["materials"]} | {f["id"] for f in mats["food"]},
    "stored": {m["id"] for m in mats["materials"]},
    "repaired": spot_ids, "owns_tool": tool_ids,
    "built": furn_ids | part_ids,  # frei gesetztes Moebel oder Bauteil (Build/BuildService.cs)
    "reported": None, "checkin": None, "slept": None, "tower_stage": None, "painted": None, "rooms": None, "cozy": None,
    "reach": {p.get("id") for p in quests.get("places", [])},  # Ort aus quests.places (Core/QuestService.cs)
}
if not (isinstance(quests.get("reach_check_s"), (int, float)) and quests["reach_check_s"] > 0): err("quests.reach_check_s muss > 0 sein")
unique(quests.get("places", []), "quests.places")
for p in quests.get("places", []):
    w = f"quests.places.{p.get('id')}"
    c = p.get("center_xz")
    if not (isinstance(c, list) and len(c) == 2 and all(isinstance(v, (int, float)) for v in c)): err(f"{w}: center_xz muss [x, z] sein")
    if not (isinstance(p.get("radius_m"), (int, float)) and p["radius_m"] > 0): err(f"{w}: radius_m muss > 0 sein")
    if "min_height_m" in p and not isinstance(p["min_height_m"], (int, float)): err(f"{w}: min_height_m muss eine Zahl sein")
    for k in p:
        if k not in ("id", "center_xz", "radius_m", "min_height_m"): err(f"{w}: unbekanntes Feld '{k}'")
# Funksaetze und Hinweise sind Textschluessel aus locale/strings_manual.csv (erste Spalte)
with open(ROOT / "locale" / "strings_manual.csv", encoding="utf-8") as fh:
    text_keys = {line.split(",", 1)[0] for line in fh}
tutorial_open = True
unique(quests["quests"], "quests")
if not quests["quests"]: err("quests: keine Auftraege")
node_mats = {m for n in world["resource_nodes"] for m in [n["material"]] + [l.get("material") for l in n.get("loot", [])]}
quest_tools = set()
q_trust = q_credits = 0
for q in quests["quests"]:
    w = f"quests.{q.get('id')}"
    for k in ("goal", "reward", "label_de", "label_en", "radio"):
        if k not in q: err(f"{w}: Pflichtfeld '{k}' fehlt")
    for k in q:
        if k not in ("id", "goal", "reward", "label_de", "label_en", "tutorial", "radio", "radio_done", "hint", "hint_actions"): err(f"{w}: unbekanntes Feld '{k}'")
    for k in ("radio", "radio_done", "hint"):
        if k in q and q[k] not in text_keys: err(f"{w}: {k} '{q[k]}' steht nicht in locale/strings_manual.csv")
    if not isinstance(q.get("tutorial", False), bool): err(f"{w}: tutorial muss true/false sein")
    if q.get("tutorial") and not tutorial_open: err(f"{w}: tutorial-Auftraege muessen zusammenhaengend am Anfang stehen")
    tutorial_open = tutorial_open and bool(q.get("tutorial"))
    if "hint_actions" in q and "hint" not in q: err(f"{w}: hint_actions ohne hint")
    g = q.get("goal", {}); typ = g.get("type")
    if typ not in QUEST_TARGETS: err(f"{w}: goal.type '{typ}' unbekannt"); continue
    allowed = QUEST_TARGETS[typ]
    if allowed is None:
        if "target" in g: err(f"{w}: goal.type '{typ}' hat kein target")
    elif g.get("target") not in allowed: err(f"{w}: goal.target '{g.get('target')}' unbekannt fuer '{typ}'")
    n = g.get("count", 1)
    if not isinstance(n, int) or n < 1: err(f"{w}: goal.count muss int >= 1 sein")
    if typ in ("repaired", "owns_tool") and n != 1: err(f"{w}: goal.count muss bei '{typ}' 1 sein")
    if typ == "tower_stage" and not any(s["stage"] == n for s in tower["stages"]): err(f"{w}: Turmstufe {n} gibt es nicht")
    if typ == "cozy" and n > len(tuning["cozy"]["stages"]): err(f"{w}: Gemuetlichkeit {n} gibt es nicht")
    if typ == "gathered" and g.get("target") not in node_mats: err(f"{w}: '{g.get('target')}' liegt an keiner Sammelstelle")
    for k in g:
        if k not in ("type", "target", "count"): err(f"{w}: goal: unbekanntes Feld '{k}'")
    rw = q.get("reward", {})
    for k, v in rw.items():
        if k == "tool":
            tl = tool_by_id.get(v)
            if tl is None or v == "hands" or tl.get("placeable"): err(f"{w}: reward.tool '{v}' ist kein tragbares Werkzeug")
            elif tl.get("start") or "price" in tl: err(f"{w}: reward.tool '{v}' ist Startwerkzeug oder bestellbar")
            if v in quest_tools: err(f"{w}: reward.tool '{v}' gibt schon ein anderer Auftrag")
            quest_tools.add(v)
        elif k == "items":
            for mid, cnt in v.items():
                if mid not in {m["id"] for m in mats["materials"]}: err(f"{w}: reward.items: Material '{mid}' unbekannt")
                if not isinstance(cnt, int) or cnt < 1: err(f"{w}: reward.items.{mid} muss int >= 1 sein")
        elif k not in ("trust", "credits"): err(f"{w}: reward: unbekanntes Feld '{k}'")
        elif not isinstance(v, int) or v < 0: err(f"{w}: reward.{k} muss int >= 0 sein")
    q_trust += rw.get("trust", 0); q_credits += rw.get("credits", 0)
# Kein Sammelwerkzeug ohne Weg: Start, Katalog oder Auftrag.
for tl in eq["tools"]:
    if tl.get("gather_mult") and tl["id"] != "hands" and not (tl.get("start") or "price" in tl or tl.get("placeable") or tl["id"] in quest_tools): err(f"equipment.{tl['id']}: weder Startwerkzeug noch bestellbar noch Belohnung eines Auftrags")
eco = tuning["economy"]
if q_trust > 2 * eco["daily_duty_trust"] or q_credits > 2 * eco["daily_duty_credits"]:
    err(f"quests: Belohnungssumme {q_trust} V / {q_credits} CR ist mehr als zwei Tagesdienste")

# --- Tagesphasen decken den ganzen Tag ab (06 bis 30 Uhr) ---
ph = tuning["time"]["phases"]
for a_, b_ in zip(ph, ph[1:]):
    if a_["to_hour"] != b_["from_hour"]: err(f"time.phases: Luecke zwischen {a_['id']} und {b_['id']}")
if ph[-1]["to_hour"] - ph[0]["from_hour"] != 24: err("time.phases: decken nicht genau 24 h ab")

# --- Jedes Modell haengt an den Oberflaechen des Spiels (sonst erscheint es einfarbig: Import, gen_materials.py, Import) ---
from pathlib import Path as _P
for f in sorted((_P(__file__).resolve().parents[2] / "godot/assets/models").glob("*.glb")):
    imp = f.with_name(f.name + ".import")
    if not imp.exists() or 'import_script/path="res://tools/surface_import.gd"' not in imp.read_text(encoding="utf-8"):
        err(f"Modell {f.stem}: Oberflaechen nicht zugewiesen, python tools/textures/gen_materials.py und Godot --import laufen lassen")

for w in warnings: print("WARN ", w)
for e in errors: print("ERROR", e)
print(f"Lint: {len(errors)} Fehler, {len(warnings)} Warnungen")
sys.exit(1 if errors else 0)
