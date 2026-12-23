#!/usr/bin/env python3
"""Balancing-Simulation Smoke Spotters.
Liest dieselben data/*.json wie das Spiel. Monte-Carlo ueber Saisons mit verschiedenen Spielerstrategien.
Aufruf: python3 tools/balancing/sim.py [--runs 300] [--seed 1] [--out docs/balancing/sim_report.md] [--stages old|now]
  --stages=old (Standard): Referenz-Bauweg STAGE_BUNDLES, daran haengt die Zielpruefung.
  --stages=now: heutige Stufen-Bedingungen (STAGE_BUNDLES_NOW), Report ohne --out nach docs/balancing/sim_report_now.md.
  Der Report enthaelt immer den Abschnitt «Heutige Stufen-Bedingungen» (beide Bauwege im Vergleich, doppelte Laufzeit).
Exit-Code: 0 wenn alle Ziele der Zielpruefung erreicht sind, 1 wenn mindestens eines verfehlt ist (Report wird trotzdem geschrieben).
Modell (vereinfacht, siehe docs/gdd/04_economy.md):
  * Zeitschritt DT = 5 gmin. Wach: 1 gmin = 1 s Echtzeit, Schlaf: tuning.time.sleep_time_scale.
  * Sammeln liefert 'Sammel-Einheiten' (SE) mit Rate abhaengig von Ausruestung; Kosten werden ueber Gewichte in SE umgerechnet.
  * Bestellware (Glas, Farbe, Stoff, Elektronik, Kits) kostet Gutschriften.
  * Braende: Poisson pro Phase, Entdeckung als Rate pro Sekunde (tuning.detection), Patrouille, Melden, Waldbrand-Strafe.
"""
import argparse, json, math, os, random, sys, statistics as st
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
def load(n): return json.loads((ROOT / "data" / n).read_text(encoding="utf-8"))
T = load("tuning.json"); F = load("fires.json"); W = load("world.json"); M = load("materials.json")
P = {p["id"]: p for p in load("buildparts.json")["parts"]}; TW = load("tower.json")
FU = {f["id"]: f for f in load("furniture.json")["furniture"]}; EQ = load("equipment.json"); PR = load("progression.json")
EQP = {e["id"]: e for e in EQ["tools"] + EQ["upgrades"] + EQ["tech"]}
CAT = {c["id"]: c for c in EQ["consumables_catalog"]}
QUESTS = load("quests.json")["quests"]

DT = 5  # gmin pro Schritt
# --- Umrechnung Kosten -> Sammel-Einheiten (SE) bzw. Gutschriften (CR) -------------------
SE_W = {"wood": 1.0, "stone": 1.5, "scrap": 2.0}
CR_W = {"glass": CAT["glass_crate"]["price"] / 4, "paint": CAT["paint_can"]["price"] / 10,
        "cloth": CAT["cloth_bale"]["price"] / 6, "electronics": CAT["electronics_kit"]["price"] / 3}

def cost_of(cost, n=1):
    se = sum(SE_W.get(k, 0) * v for k, v in cost.items()) * n
    cr = sum(CR_W.get(k, 0) * v for k, v in cost.items()) * n
    return se, cr

def bundle(items):
    """items: list of (kind, id, count). kind: part|furn|buy"""
    se = cr = 0.0
    for kind, iid, n in items:
        if kind == "part": a, b = cost_of(P[iid]["cost"], n)
        elif kind == "furn": a, b = cost_of(FU[iid]["cost"], n)
        elif kind == "buy": a, b = 0.0, (EQP[iid]["price"] if iid in EQP else CAT[iid]["price"]) * n
        se += a; cr += b
    return se, cr

RS = TW["ruin_start"]; REP = RS["repair_cost_share"]
DMG = {d["id"]: d for d in RS["damage"]}
CORE = {c["part"]: c for c in RS["core"]}
def rep(part, n): return ("part", part, n * REP)          # Reparatur = Anteil der Neukosten
def missing(part): return CORE[part]["total"] - CORE[part]["intact"] - CORE[part]["damaged"]
# Referenz-Bauweg ab heruntergekommenem Turm (reparieren zuerst, ausbauen spaeter)
STAGE_BUNDLES = {
    1: bundle([rep("core_stair_flight", CORE["core_stair_flight"]["damaged"]), ("part", "core_leg_brace", missing("core_leg_brace")),
               ("part", "floor_planks", DMG["rotten_floor"]["count"] - 3), ("furn", "radio_station", 1)]),
    2: bundle([rep("core_platform_beam", CORE["core_platform_beam"]["damaged"]), ("part", "roof_patch", DMG["roof_holes"]["count"]),
               rep("wall_window_large", DMG["damaged_walls"]["count"]), ("part", "door_plank", 1),
               ("part", "window_boards_large", DMG["broken_windows"]["count"]), ("part", "floor_planks", 3),
               ("furn", "bed_cot", 1), ("furn", "crate_storage", 2)]),
    3: bundle([rep("core_antenna_mast", 1), ("buy", "firefinder_kit", 1), ("furn", "map_table", 1), ("furn", "firefinder_stand", 1),
               ("part", "window_cross", 10 - (DMG["broken_windows"]["of"] - DMG["broken_windows"]["count"])),
               ("furn", "stove_wood", 1)]),
    4: bundle([("part", "util_balcony_cell", DMG["missing_balcony"]["count"]), ("part", "railing_wood", DMG["missing_railing"]["count"]),
               ("part", "util_pulley", 1), ("part", "window_cross", DMG["broken_windows"]["count"] - 7),
               ("part", "wall_panorama", 4), ("furn", "chair_wood", 1), ("furn", "armchair", 1), ("furn", "rug_round", 1),
               ("furn", "lamp_oil", 2), ("furn", "plant_pot", 2), ("furn", "table_small", 1), ("furn", "curtains", 2),
               ("furn", "hat_rack", 1), ("furn", "shelf_wall", 2)]),
    5: bundle([("part", "roof_deck", 1), ("part", "util_solar_mount", 2), ("buy", "solar_panel", 2), ("buy", "battery_bank", 1),
               ("buy", "camera", 4), ("furn", "monitor_desk", 1), ("furn", "bed_wood", 1), ("furn", "lamp_string", 3)]),
}
# Rang je Turmstufe aus tower.json (Bedingung "rank"). Die STAGE_BUNDLES oben sind der Referenz-Bauweg des vollen Spiels
# (samt Systemen, die noch «kommt spaeter» sind: Seilzug, Dachausguck, Strom, Kameras) und damit teurer als die heutigen
# Bedingungen der Stufen; die Zielpruefung haengt an diesen Kosten.
STAGE_RANK_REQ = {s["stage"]: max(r["min"] for r in s["requirements"] if r["type"] == "rank")
                  for s in TW["stages"] if any(r["type"] == "rank" for r in s["requirements"])}

# --- Heutiger Bauweg: der guenstigste plausible Weg, der genau tower.json stages[].requirements erfuellt -------------
# Regeln wie Build/TowerRules.cs, Ausgangslage = Ruine aus tower_parts.json + Reparaturstellen aus tuning.repair.spots.
# Annahmen (plausibler Spielerweg, alles aus den Daten gerechnet):
#   * Reparaturstellen kosten wie im Spiel (TowerRules.Cost: Anteil repair_cost_share je Stelle, aufgerundet).
#   * Kaputte Startteile (Wand, Einsatz, Gelaender) werden geflickt (Reparaturanteil), Fehlendes wird mit dem guenstigsten
#     setzbaren, freigeschalteten Teil des Slots ergaenzt. Mehr Glas: guenstigster Glas-Einsatz in eine nicht verglaste
#     Oeffnung, die Rueckgabe des alten Einsatzes (build.deconstruct_refund, kaputt/vernagelt nur der Rest) wird abgezogen.
#   * Moebel nur aus dem Baumenue, vor der Stufe freigeschaltet (Turmstufe darunter, Rang der Stufe), ohne Katalog,
#     Fundstueck oder Tonband (wie TowerRules.DemoPieces). Komfort: guenstigste Kombination, je Art hoechstens
#     cabin.comfort_max_per_kind, unique hoechstens einmal.
#   * «Guenstig» = SE + CR / CR_PER_SE; Kurs aus dem Katalog (scrap_bundle: Gutschriften je SE an Altmetall).
#   * Was eine fruehere Stufe schon gebaut hat, zaehlt spaeter nicht noch einmal.
TP = load("tower_parts.json"); CAB = TW["cabin"]
CR_PER_SE = CAT["scrap_bundle"]["price"] / (CAT["scrap_bundle"]["gives"]["scrap"] * SE_W["scrap"])
_PLACE = T["build"]["place"]
_EDGE_SLOTS = ("wall", "railing", "insert")
_SIDES = ((0, -1), (-1, 0), (0, 1), (1, 0))

def _value(cost): se, cr = cost_of(cost); return se + cr / CR_PER_SE

def _ceil_share(cost, share):
    out = {}
    for k, v in cost.items():
        a = math.ceil(v * share - 1e-4)
        if a > 0: out[k] = a
    return out

def _refund(cost, state):
    """BuildCatalog.Refund: Kosten mal deconstruct_refund (abgerundet); kaputt/vernagelt nur der Rest nach Reparaturkosten."""
    if state != "ok":
        r = _ceil_share(cost, REP); cost = {k: max(0, v - r.get(k, 0)) for k, v in cost.items()}
    return {k: n for k, v in cost.items() if (n := math.floor(v * T["build"]["deconstruct_refund"] + 1e-4)) > 0}

def _sub(a, b):
    out = dict(a)
    for k, v in b.items(): out[k] = out.get(k, 0) - v
    return out

def _rank_for(stage): return max([r["min"] for s in TW["stages"] if s["stage"] <= stage for r in s["requirements"] if r["type"] == "rank"] or [0])

def _unlocked(u, stage, rank):
    """Vor der Stufe frei: Turmstufe darunter, Rang reicht, kein Katalog/Fund/Tonband (Einkauf und Glueck zaehlen nicht)."""
    u = u or {}
    return not any(k in u for k in ("catalog", "find", "tape")) and u.get("tower_stage", 0) < stage and u.get("rank", 0) <= rank

def _parts(slot, stage, rank):
    """Setzbare Bauteile eines Slots (BuildCatalog.Entries: kein Kern, Slot setzbar, nicht later), guenstigste zuerst."""
    ok = [p for p in P.values() if p["slot"] == slot and not p.get("core") and not p.get("later") and slot in _PLACE["slots"]
          and (slot != "stair" or p["id"] in _PLACE["stair_parts"]) and _unlocked(p.get("unlock"), stage, rank)]
    return sorted(ok, key=lambda p: (_value(p["cost"]), p["id"]))

def _furniture(stage, rank):
    return sorted((f for f in FU.values() if not (f.get("found") or f.get("from_equipment") or f.get("repair_from")
                   or f.get("later") or f.get("yard") or f.get("wall_mounted") or f.get("requires_power"))
                   and _unlocked(f.get("unlock"), stage, rank)), key=lambda f: (_value(f["cost"]), f["id"]))

def _comfort(furn):
    mx = max(1, CAB["comfort_max_per_kind"])
    return sum(FU[i].get("comfort", 0) * min(furn.count(i), mx) for i in set(furn))

def cheapest_comfort(items, need):
    """Guenstigste Stueckzahlen fuer mindestens `need` Komfort; bei gleichem Preis weniger Stuecke, dann die kleinere Kombination.
    items = (Preis, Komfort, hoechstens). Pro erreichtem Komfort wird nur der beste Anfang behalten, darum auch mit vielen Moebeln schnell."""
    best = {0: (0.0, 0, (), 0.0)}  # gerundeter Preis (Vergleich), Stuecke, Kombination, genauer Preis
    for price, gain, cap in items:
        nxt = {}
        for have, (_, count, combo, cost) in best.items():
            for n in range(cap + 1):
                key = (round(cost + n * price, 6), count + n, combo + (n,), cost + n * price); at = min(need, have + n * gain)
                if at not in nxt or key < nxt[at]: nxt[at] = key
        best = nxt
    return best[need][2] if need in best else None

class NowPlan:
    """Stand des Turms auf dem heutigen Bauweg (Kabinenebene als Raster wie TowerRules.Level) und Kosten je Stufe."""
    def __init__(self):
        self.done = set(); self.floors = set(); self.edges = {}; self.inserts = {}; self.node = {}; self.furn = []
        tol = _PLACE["height_snap_m"] / 2
        for e in TP["ruin"]:
            if e["state"] == "missing" or abs(e["pos"][1] - CAB["y_m"]) > tol: continue
            slot = P[e["part"]]["slot"]; x, z = e["pos"][0], e["pos"][2]
            if slot == "floor": key = (round(x), round(z)); self.floors.add(key)
            elif slot in _EDGE_SLOTS:
                key = (round(2 * x), round(2 * z)); (self.inserts if slot == "insert" else self.edges)[key] = [e["part"], e["state"]]
            else: continue
            self.node[e["node"]] = (slot, key)
        for e in TP["ruin"]:  # fehlende Boeden: Zelle fuer Reparaturstellen mit mode build
            if e["state"] == "missing" and P[e["part"]]["slot"] == "floor": self.node[e["node"]] = ("floor", (round(e["pos"][0]), round(e["pos"][2])))
        self.hatch = {tuple(c) for c in CAB["hatch_cells"]}
        self.items = []; self.stock = {}

    def add(self, label, cost, n=1, refund=None):
        """Kosten buchen; Rueckgabe aus dem Abbau kommt ins Lager und wird zuerst verbraucht (auch in spaeteren Stufen)."""
        if n <= 0: return
        for k, v in (refund or {}).items(): self.stock[k] = self.stock.get(k, 0) + v * n
        paid = {}
        for k, v in cost.items():
            use = min(self.stock.get(k, 0), v * n); self.stock[k] = self.stock.get(k, 0) - use
            if v * n - use > 0: paid[k] = v * n - use
        self.items.append((label, paid, n))

    # Reparaturstellen ---------------------------------------------------------------------------------------------
    def spot(self, sid):
        sp = next(s for s in T["repair"]["spots"] if s["id"] == sid)
        if sid in self.done: return
        for r in sp.get("requires", []): self.spot(r)
        base = FU[sp["part"]]["cost"] if sp["mode"] == "place" else P[sp["part"]]["cost"]
        # TowerRules.Cost: je Material Stueck x Anzahl, beim Flicken mal Anteil, aufgerundet
        self.add(f"Stelle {sid}", _ceil_share({k: v * sp.get("count", 1) for k, v in base.items()}, REP if sp["mode"] == "repair" else 1.0))
        self.done.add(sid)
        if sp["nodes"] and sp["nodes"][0] in self.node:
            slot, key = self.node[sp["nodes"][0]]
            if slot == "floor": self.floors.add(key)
            elif key in self.edges and slot != "insert": self.edges[key][1] = "ok"

    def spots_count(self, parts): return sum(s.get("count", 1) for s in T["repair"]["spots"] if s["id"] in self.done and s["part"] in parts)

    # Raster -----------------------------------------------------------------------------------------------------
    def outside(self, c): return abs(c[0]) > CAB["limit_half_cells"] or abs(c[1]) > CAB["limit_half_cells"]

    def room_walls(self):
        seen = set(self.hatch); queue = list(self.hatch); walls = set()
        while queue:
            x, z = queue.pop()
            for dx, dz in _SIDES:
                e = (2 * x + dx, 2 * z + dz)
                if e in self.edges and P[self.edges[e][0]]["slot"] == "wall": walls.add(e); continue
                n = (x + dx, z + dz)
                if self.outside(n): raise ValueError("Kabine offen: heutiger Bauweg modelliert keine neuen Waende ums Treppenloch")
                if n not in seen: seen.add(n); queue.append(n)
        return walls

    def glazed(self, e):
        if e not in self.edges: return False
        part, state = self.edges[e]; p = P[part]
        if p["slot"] != "wall" or state == "broken": return False
        if "opening" not in p: return CAB["glass_material"] in p["cost"]
        ins = self.inserts.get(e)
        return ins is not None and ins[1] == "ok" and CAB["glass_material"] in P[ins[0]]["cost"]

    def repair_edge(self, store, e, label):
        part, state = store[e]
        if state != "broken": return
        node = next((n for n, v in self.node.items() if v[1] == e and (v[0] == "insert") == (store is self.inserts)), None)
        sid = next((s["id"] for s in T["repair"]["spots"] if node and s["nodes"] and s["nodes"][0] == node), None)
        if sid: self.spot(sid); store[e][1] = "ok"; return
        self.add(f"{label} {part} flicken", _ceil_share(P[part]["cost"], REP)); store[e][1] = "ok"

    def fix_insert(self, e, opening, stage, rank):
        """Kaputter Einsatz: flicken oder abbauen (Rueckgabe) und den guenstigsten passenden Einsatz setzen, was weniger kostet."""
        part, state = self.inserts[e]
        if state != "broken": return
        best = (_value(_ceil_share(P[part]["cost"], REP)), None, None)
        for q in _parts("insert", stage, rank):
            if q.get("fits") != opening: continue
            back = _refund(P[part]["cost"], state)
            if (v := _value(_sub(q["cost"], back))) < best[0]: best = (v, q, back)
        if best[1] is None: self.repair_edge(self.inserts, e, "Einsatz"); return
        self.inserts[e] = [best[1]["id"], "ok"]; self.add(f"{best[1]['id']} statt {part} ({state})", best[1]["cost"], refund=best[2])

    # Bedingungen ------------------------------------------------------------------------------------------------
    def need(self, r, stage, rank):
        t = r["type"]
        if t == "core_complete":
            for s in T["repair"]["spots"]:
                if s["part"] == r["part"]: self.spot(s["id"])
        elif t == "damage_max":
            d = DMG[r["damage"]]; parts = {d["fix_part"], d.get("alt_fix_part")}
            for s in T["repair"]["spots"]:
                if self.spots_count(parts) >= d["count"] - r["max"]: break
                if s["part"] in parts: self.spot(s["id"])
        elif t == "item_repaired": self.spot(r["item"])
        elif t == "weather_tight_openings":
            for e in sorted(self.room_walls()):
                p = P[self.edges[e][0]]
                if (p.get("height_m") or T["build"]["wall_height_m"]) < T["build"]["wall_height_m"]:
                    raise ValueError(f"niedrige Wand {p['id']} am Raum: heutiger Bauweg modelliert keinen Wandtausch")
                self.repair_edge(self.edges, e, "Wand")
                if "opening" in p:
                    if e in self.inserts: self.fix_insert(e, p["opening"], stage, rank)
                    else:
                        best = next(q for q in _parts("insert", stage, rank) if q.get("fits") == p["opening"])
                        self.inserts[e] = [best["id"], "ok"]; self.add(best["id"], best["cost"])
        elif t == "glass_inserts_or_panorama":
            glass = [q for q in _parts("insert", stage, rank) if CAB["glass_material"] in q["cost"]]
            while sum(self.glazed(e) for e in self.edges) < r["min"]:
                opts = []
                for e, (part, state) in self.edges.items():
                    p = P[part]
                    if self.glazed(e) or p["slot"] != "wall" or state == "broken" or "opening" not in p: continue
                    old = self.inserts.get(e)
                    for q in glass:
                        if q.get("fits") != p["opening"]: continue
                        back = _refund(P[old[0]]["cost"], old[1]) if old else {}
                        opts.append((_value(_sub(q["cost"], back)), e, q["id"], back, old))
                if not opts: raise ValueError(f"Stufe {stage}: zu wenig Oeffnungen fuer {r['min']} Glasfelder")
                _, e, qid, back, old = min(opts)
                self.inserts[e] = [qid, "ok"]; self.add(f"{qid}" + (f" statt {old[0]} ({old[1]})" if old else ""), P[qid]["cost"], refund=back)
        elif t == "furniture_tag":
            cand = [f for f in _furniture(stage, rank) if r["tag"] in f.get("tags", []) and not (f.get("unique") and f["id"] in self.furn)]
            while sum(r["tag"] in FU[i].get("tags", []) for i in self.furn) < r["min"]:
                f = cand[0]; self.furn.append(f["id"]); self.add(f["id"], f["cost"])
                if f.get("unique"): cand = cand[1:]
        elif t == "comfort":
            self.comfort(r["min"], stage, rank)
        elif t == "deck_floor":
            best = _parts("floor", stage, rank)[0]; h = CAB["deck_half_cells"]
            for x in range(-h, h + 1):
                for z in range(-h, h + 1):
                    if (x, z) not in self.hatch and (x, z) not in self.floors: self.floors.add((x, z)); self.add(best["id"], best["cost"])
        elif t == "railing_closed":
            best = _parts("railing", stage, rank)[0]
            for x, z in sorted(self.floors):
                for dx, dz in _SIDES:
                    n = (x + dx, z + dz)
                    if n in self.floors or n in self.hatch: continue
                    e = (2 * x + dx, 2 * z + dz)
                    if e in self.edges: self.repair_edge(self.edges, e, "Gelaender")
                    else: self.edges[e] = [best["id"], "ok"]; self.add(best["id"], best["cost"])
        elif t == "rank": pass
        else: raise ValueError(f"unbekannte Bedingung {t} (in sim.py nachtragen)")

    def comfort(self, need, stage, rank):
        have = _comfort(self.furn)
        if have >= need: return
        mx = max(1, CAB["comfort_max_per_kind"])
        cand = [f for f in _furniture(stage, rank) if f.get("comfort", 0) > 0]
        caps = [max(0, (1 if f.get("unique") else mx) - self.furn.count(f["id"])) for f in cand]
        best = cheapest_comfort([(_value(f["cost"]), f["comfort"], cap) for f, cap in zip(cand, caps)], need - have)
        if best is None: raise ValueError(f"Stufe {stage}: Komfort {need} mit den freien Moebeln nicht erreichbar")
        for n, f in zip(best, cand):
            self.furn += [f["id"]] * n; self.add(f["id"], f["cost"], n)

    def stage(self, s):
        self.items = []; rank = _rank_for(s["stage"])
        for r in sorted(s["requirements"], key=lambda r: r["type"] == "comfort"):  # Komfort zuletzt: zaehlt die Tag-Moebel mit
            self.need(r, s["stage"], rank)
        se = cr = 0.0; summary = {}
        for label, cost, n in self.items:
            a, b = cost_of(cost); se += a; cr += b; summary[label] = summary.get(label, 0) + n
        return (se, cr), summary

def plan_now():
    plan = NowPlan(); bundles = {}; contents = {}
    for s in sorted(TW["stages"], key=lambda s: s["stage"]):
        if s["stage"] < 1: continue
        bundles[s["stage"]], contents[s["stage"]] = plan.stage(s)
    return bundles, contents

STAGE_BUNDLES_NOW, STAGE_CONTENTS_NOW = plan_now()
# Kaufpriorität (Werkzeuge), Bedingung = Rang
PICKUP = None  # wird unten aus equipment.vehicle berechnet
SHOP = [("binoculars_8x", 1), ("backpack_large", 1), ("handheld_radio", 1), ("saw_bow", 1), ("pack_frame", 2), ("alarm_clock", 1)]

_v = EQ["vehicle"]
_pse = _pcr = 0.0
for _st in _v["repair_steps"]:
    a_, b_ = cost_of(_st["cost"]); _pse += a_; _pcr += b_
    if "requires_catalog" in _st: _pcr += CAT[_st["requires_catalog"]]["price"]
_pcr += CAT["fuel_can"]["price"] / 20 * 0  # Fuellung ist in cost.fuel enthalten (s.u.)
CR_W["fuel"] = CAT["fuel_can"]["price"] / 20
_pcr += _v["repair_steps"][-1]["cost"]["fuel"] * CR_W["fuel"]
PICKUP = dict(se=_pse, cr=_pcr, min_rank=_v["min_rank"])
FUEL_CR_PER_DAY = 4.0 * T["vehicle"]["fuel_per_km"] * CR_W["fuel"]   # ~4 km Fahrt pro Tag
PICKUP_GATHER_MULT = 1 + (T["vehicle"]["gather_trip_mult_mid_ring"] - 1) * 0.45  # ~45 % der Sammelzeit im Ring Mittel

def phase_of(h):
    h = h % 24
    for p in T["time"]["phases"]:
        a, b = p["from_hour"], p["to_hour"]
        if a <= h < b or (b > 24 and (h >= a or h < b - 24)): return p["id"]
    return "night"

def coverage(h, bonus):
    pt = T["patrol"]; h = h % 24
    full_to = pt["full_to_hour"] + bonus; fade = pt["fade_to_hour"] + bonus
    if pt["full_from_hour"] <= h < full_to: return 1.0
    if full_to <= h < fade: return 1.0 - (h - full_to) / (fade - full_to)
    return 0.0

def light(h, stage):
    L = T["detection"]["light_mult"]; h = h % 24
    if 6 <= h < 19: return L["day"]
    if 19 <= h < 21: return L["dusk"]
    return L["night_glow_mult"] if stage >= L["night_glow_stage_min"] else L["night_smoke"]

def risk_for(day, weather):
    base = next(b["base"] for b in W["weather"]["risk_by_day_band"] if b["from_day"] <= day <= b["to_day"])
    return max(1, min(5, base + W["weather"]["risk_mod"][weather]))

STRATS = {
    "solo_careful": dict(n=1, gather_until=14.0, watch_attention=0.72, coop_gather_until=18.0),
    "solo_greedy":  dict(n=1, gather_until=17.0, watch_attention=0.72, coop_gather_until=18.0),
    "solo_idle":    dict(n=1, gather_until=14.0, watch_attention=0.45, coop_gather_until=18.0),
    "coop_2":       dict(n=2, gather_until=14.0, watch_attention=0.72, coop_gather_until=18.0),
    "coop_4":       dict(n=4, gather_until=14.0, watch_attention=0.72, coop_gather_until=18.0),
}
BASE_GATHER_SE_PER_MIN = 9.5    # SE pro Echtzeit-Minute, Start (Haende, 40er Rucksack). 11.0 x 0.86: Eine Stelle gibt im Schnitt 3.9 statt 4.5 SE, seit Holzstapel Holz statt Bretter und Kisten gemischte Beute geben
DECO_SHARE = 0.25               # Anteil gesammelter SE, der in freie Gestaltung fliesst (Farbe, Varianten)
FORAGE_SAT_PER_MIN = 24.0       # Saettigung pro Minute Sammeln von Beeren/Pilzen

def run(strat, rng, days, bundles=STAGE_BUNDLES, extras=True):
    """bundles = Kosten je Turmstufe; extras = Seilzug (ab Stufe 4) und Kameras (ab Stufe 5) des alten Referenz-Bauwegs wirken."""
    s = STRATS[strat]; n = s["n"]
    tr = T["report"]; td = T["detection"]; tf = T["fire"]; pen = T["penalties"]
    stages = F["stages"]; dur = [x["duration_s"] for x in stages]
    trust = 0.0; rank = 0; credits = float(T["economy"]["credits_start"]); tower_stage = 0
    se_stock = 0.0; se_need = bundles[1][0]; cr_need = bundles[1][1]
    owned = {"hands", "binoculars_old", "hammer", "paint_brush", "flashlight"}
    owned |= {q["reward"]["tool"] for q in QUESTS if "tool" in q["reward"]}  # Axt und Spitzhacke kommen am ersten Tag aus der Einfuehrung
    rations = 4 * n; sat = [T["survival"]["satiety_start"]] * n
    weather = "clear"; fires = []; stats = dict(wildfires=0, reported=0, patrol=0, faints=0, false=0, burned_extra=0)
    stage_day = {}; rank_day = {}; real_s = 0.0; end_day = None; end_real_h = None
    firefinder = False; quests_trust = {1: 5, 2: 6 + 8, 3: 8 + 6, 4: 15}  # Auftraege, gekoppelt an Turmstufe (siehe progression.quests)
    zone_pen_days = 0; pk_se, pk_cr = PICKUP["se"], PICKUP["cr"]
    for day in range(1, days + 1):
        weather = rng.choices(list(W["weather"]["transition"][weather]), list(W["weather"]["transition"][weather].values()))[0] if day > 1 else "clear"
        risk = risk_for(day, weather); wild_today = 0
        # Lieferung (alle 2 Tage, Landeplatz-Raeumung ignoriert -> Zeitverlust 2 min falls Stufe < 1)
        if day % T["time"]["delivery_interval_days"] == 1 or day == 1:
            extra = sum(x["extra"] for x in T["deliveries"]["rations_min_trust_bonus"] if rank >= x["rank"])
            rations += (T["deliveries"]["rations_per_player"] + extra) * n
        trust += T["economy"]["checkin_trust"]; credits += 0
        if "weather_station" in owned:  # Morgenmeldung mit Wetterbericht (DutyService.CheckinReward)
            trust += T["economy"]["checkin_weather_trust"]; credits += T["economy"]["checkin_weather_credits"]
        gear_mult = 1.0
        if "axe" in owned: gear_mult += 0.25
        if "saw_bow" in owned: gear_mult += 0.15
        cap = 40
        if "backpack_large" in owned: cap = 70
        if "pack_frame" in owned: cap = 100
        cap_mult = (cap / 40) ** 0.55
        pulley = extras and tower_stage >= 4
        if "pickup" in owned: gear_mult *= PICKUP_GATHER_MULT; credits -= FUEL_CR_PER_DAY
        rate_pp = BASE_GATHER_SE_PER_MIN * gear_mult * cap_mult * (1.1 if pulley else 1.0) * (1 - 0.06 * (n - 1))
        if zone_pen_days > 0: rate_pp *= 0.9; zone_pen_days -= 1
        optic = max(EQP[t]["optic_mult"] for t in owned if t in EQP and "optic_mult" in EQP[t])
        cams = 4 if extras and tower_stage >= 5 else 0
        bonus_h = T["patrol"]["bonus_hours_per_rank"][rank] + (0.5 if tower_stage >= 4 else 0)
        gmin = 360; asleep = False; woke = False
        while gmin < 360 + 1440:
            h = gmin / 60.0; hh = h % 24
            sleeping = (hh >= 21 or hh < 6)
            scale = T["time"]["sleep_time_scale"] if sleeping and not woke else 1.0
            real_s += DT / scale
            # --- Spieler-Aktivitaet ---
            gatherers = 0; watch_att = []
            for i in range(n):
                if sleeping and not woke: continue
                is_watcher = (i == 0)
                until = s["gather_until"] if (n == 1 or is_watcher) else s["coop_gather_until"]
                if 6 <= hh < until and not (n > 1 and is_watcher and hh >= 14): gatherers += 1
                elif 6 <= hh < 21 or woke:
                    watch_att.append(s["watch_attention"] if se_stock > 5 else 1.0)
            # Saettigung
            for i in range(n):
                dec = T["survival"]["satiety_decay_per_game_hour_sleep" if sleeping and not woke else "satiety_decay_per_game_hour_awake"]
                sat[i] -= dec * DT / 60.0
                if sat[i] < 45 and rations > 0: rations -= 1; sat[i] += 35
                if sat[i] <= 0:
                    stats["faints"] += 1; sat[i] = pen["faint"]["satiety_after"]; trust = max(0, trust - pen["faint"]["trust_loss"])
                    se_stock *= 1 - pen["faint"]["carried_material_loss"] * 0.3
            # Sammeln (+ Futtersuche wenn Rationen knapp)
            if gatherers:
                mins = DT / 60.0 * gatherers
                forage_share = 0.25 if rations < 2 * n else 0.0
                se_stock += rate_pp * mins * (1 - forage_share)
                if forage_share:
                    gain = FORAGE_SAT_PER_MIN * mins * forage_share
                    j = min(range(n), key=lambda k: sat[k]); sat[j] = min(100, sat[j] + gain)
            # --- Braende ---
            ph = phase_of(hh)
            lam = tf["base_rate_per_game_hour"][ph] * tf["risk_mult"][risk - 1] * (1 + tf["coop_rate_per_extra_player"] * (n - 1))
            sn = tf["storm_night"]  # Blitzschlag nachts (FireRules.WeatherRateMult)
            if weather == sn["weather"] and (hh - sn["from_hour"]) % 24 < (sn["to_hour"] - sn["from_hour"]) % 24: lam *= sn["mult"]
            if day >= tf["no_fire_before_day"] and len(fires) < tf["max_concurrent"] and rng.random() < lam * DT / 60.0:
                ring = rng.choices(["near", "mid", "far"], [W["ring_fire_weight"][r] for r in ("near", "mid", "far")])[0]
                fires.append(dict(age=0.0, ring=ring, spotted=None, patrol=False))
                if sleeping and not woke and rng.random() < (td["sleep_wake_chance"] if "alarm_clock" not in owned else 1.0): woke = True
            if day == 1 and abs(gmin - 900) < DT / 2:
                fires.append(dict(age=0.0, ring="near", spotted=None, patrol=False))
            cov = coverage(hh, bonus_h)
            for f in list(fires):
                f["age"] += DT * (tf["night_growth_mult"] if (hh >= 21 or hh < 6) else 1.0)
                stg = 0; acc = 0
                for k, d in enumerate(dur):
                    acc += d
                    if f["age"] < acc: stg = k; break
                else: stg = 4
                if stg == 4:
                    fires.remove(f)
                    if wild_today < pen["wildfire"]["max_per_day"]:
                        wild_today += 1; stats["wildfires"] += 1; trust = max(0, trust - pen["wildfire"]["trust_loss"])
                        dmg_se = 3 * 12 * pen["wildfire"]["repair_cost_share"]
                        se_need += dmg_se
                        out_share = 1.0 if tower_stage < 2 else (0.4 if tower_stage < 3 else 0.15)
                        se_stock -= se_stock * pen["wildfire"]["outdoor_storage_loss"] * out_share
                        zone_pen_days = pen["wildfire"]["zone_recovery_days"]
                    else:
                        stats["burned_extra"] += 1; trust = max(0, trust - pen["wildfire"]["extra_fire_trust_loss"])
                    continue
                if f["spotted"] is None:
                    if cov > 0 and rng.random() < 1 - math.exp(-cov / T["patrol"]["detect_delay_s"] * DT * 60 / 60):
                        fires.remove(f); stats["patrol"] += 1; continue
                    vis = stages[stg]["vis"][f["ring"]]
                    rate = 0.0
                    for k, a in enumerate(sorted(watch_att, reverse=True)):
                        rate += a * (0.8 ** k)
                    rate += cams * td["camera_attention_equiv"] * (0.0 if sleeping and not woke else 1.0)
                    r = td["base_rate_per_s"] * vis * optic * td["tower_view_factor"][tower_stage] * light(hh, stg) * td["weather_mult"][weather] * rate
                    r = min(r, td["max_rate_per_s"])
                    if rng.random() < 1 - math.exp(-r * DT):
                        f["spotted"] = f["age"]; f["stage_at"] = stg
                if f["spotted"] is not None:
                    rt = tr["report_time_s_with_firefinder"] if firefinder else tr["report_time_s_without_firefinder"]
                    if f["age"] - f["spotted"] >= rt:
                        accu = 1.0 if firefinder else (T["report"]["far_accuracy_without_firefinder"] if f["ring"] == "far" else tr["accuracy_without_firefinder"])
                        sf = tr["stage_factor"][min(stg, 3)]
                        credits += tr["reward_base_credits"] * sf * accu
                        trust += max(1, round(tr["trust_base"] * sf * accu / (1 + T["coop"]["fire_rate_bonus_per_extra_player"] * (n - 1))))
                        stats["reported"] += 1; fires.remove(f)
            # Fehlmeldungen (selten)
            if rank >= F["false_smoke"]["min_rank"] and watch_att and rng.random() < F["false_smoke"]["rate_per_game_hour"] * DT / 60 * 0.25:
                trust = max(0, trust + T["report"]["false_report_trust"]); stats["false"] += 1
            if not fires and woke and sleeping: woke = False
            gmin += DT
        # --- Tagesende: Bauen, Einkaufen, Raenge ---
        if wild_today == 0: trust += T["economy"]["daily_duty_trust"]; credits += T["economy"]["daily_duty_credits"]
        if "pickup" not in owned and rank >= PICKUP["min_rank"] and tower_stage >= 2:
            # Pickup-Reparatur hat Vorrang vor dem naechsten Turmausbau (typischer Spielerpfad: Mobilitaet zuerst)
            take = min(se_stock * (1 - DECO_SHARE), pk_se); pk_se -= take; se_stock -= take / (1 - DECO_SHARE)
            pay = min(credits, pk_cr); pk_cr -= pay; credits -= pay
            if pk_se <= 0.01 and pk_cr <= 0.01: owned.add("pickup"); stats["pickup_day"] = day
        usable = se_stock * (1 - DECO_SHARE)
        if tower_stage < 5:
            take = min(usable, se_need); se_need -= take; se_stock -= take / (1 - DECO_SHARE)
            se_stock = max(0.0, se_stock)
            pay = min(credits, cr_need); cr_need -= pay; credits -= pay
            if se_need <= 0.01 and cr_need <= 0.01 and rank >= STAGE_RANK_REQ.get(tower_stage + 1, 0):
                tower_stage += 1; stage_day[tower_stage] = day
                trust += quests_trust.get(tower_stage, 0); credits += 30
                if tower_stage >= 3: firefinder = True
                if tower_stage < 5: se_need, cr_need = bundles[tower_stage + 1]
        for item, rmin in SHOP:
            if item not in owned and rank >= rmin and credits - EQP[item]["price"] >= cr_need * 0.5 + 20:
                credits -= EQP[item]["price"]; owned.add(item)
        if rations < 2 * n and credits > CAT["ration_pack"]["price"] + 10:
            credits -= CAT["ration_pack"]["price"]; rations += 4
        for r in PR["ranks"]:
            if trust >= r["trust_min"] and r["rank"] > rank: rank = r["rank"]; rank_day[rank] = day
        if end_day is None and rank >= T["endings"]["relief_requires_rank"] and tower_stage >= T["endings"]["relief_requires_tower_stage"]:
            end_day = day; end_real_h = real_s / 3600
    return dict(stage_day=stage_day, rank_day=rank_day, end_day=end_day, end_real_h=end_real_h, credits=credits,
                trust=trust, real_h=real_s / 3600, **stats)

def summarize(results, key, sub=None):
    vals = [(r[key].get(sub) if sub is not None else r[key]) for r in results]
    got = [v for v in vals if v is not None]
    if not got: return "-", 0.0
    return f"{st.median(got):.1f}", len(got) / len(vals)

STAGE_SETS = {"old": (STAGE_BUNDLES, True), "now": (STAGE_BUNDLES_NOW, False)}

def _runs(job):
    name, which, runs, days, seed = job
    rng = random.Random(seed)
    return [run(name, rng, days, *STAGE_SETS[which]) for _ in range(runs)]

def all_runs(a):
    """Alle Laeufe je Bauweg und Strategie. Jede Strategie hat ihren eigenen Zufallsstart, darum aendern mehrere Prozesse am Ergebnis nichts."""
    jobs = [(name, which, a.runs, a.days, a.seed) for which in STAGE_SETS for name in STRATS]
    if a.jobs > 1:
        with ProcessPoolExecutor(min(a.jobs, len(jobs))) as pool: results = list(pool.map(_runs, jobs))
    else: results = [_runs(j) for j in jobs]
    out = {which: {} for which in STAGE_SETS}
    for (name, which, *_), res in zip(jobs, results): out[which][name] = res
    return out

def stage_compare(days):
    """Abschnitt «Heutige Stufen-Bedingungen»: Kosten alt/heute und Tag (Median) der Stufen 1-5 mit beiden Bauwegen."""
    old, now = STAGE_BUNDLES, STAGE_BUNDLES_NOW
    L = ["## Heutige Stufen-Bedingungen", "",
         "Alter Weg = `STAGE_BUNDLES` (Referenz-Bauweg mit Seilzug, Balkon, Panorama, Strom und Kameras; daran haengt die Zielpruefung). "
         "Heutiger Weg = `STAGE_BUNDLES_NOW`: guenstigster plausibler Weg, der genau `tower.json` `stages[].requirements` erfuellt, "
         "ab der Ruine aus `tower_parts.json` und den Reparaturstellen (`tuning.repair.spots`); Annahmen bei `NowPlan` in `sim.py`. "
         f"Vergleichskurs fuer «guenstig»: 1 SE = {CR_PER_SE:.2f} CR (Katalog `scrap_bundle`).", "",
         "| Stufe | alt SE | alt CR | heute SE | heute CR | Inhalt heute |", "|---|---|---|---|---|---|"]
    for k in sorted(now):
        what = ", ".join(f"{n}x {lab}" if n > 1 else lab for lab, n in STAGE_CONTENTS_NOW[k].items())
        L.append(f"| {k} | {old[k][0]:.0f} | {old[k][1]:.0f} | {now[k][0]:.0f} | {now[k][1]:.0f} | {what} |")
    L.append(f"| Summe | {sum(v[0] for v in old.values()):.0f} | {sum(v[1] for v in old.values()):.0f} | "
             f"{sum(v[0] for v in now.values()):.0f} | {sum(v[1] for v in now.values()):.0f} | |")
    L += ["", "Tag, an dem die Stufe fertig ist (Median, Anteil der Runs), alt / heute (`--stages=now`). "
          "Mit dem heutigen Weg wirken Seilzug (Sammeln ab Stufe 4) und Kameras (ab Stufe 5) nicht, weil sie nicht dazugehoeren.", "",
          "| Strategie | " + " | ".join(f"Stufe {k}" for k in range(1, 6)) + " |", "|---|" + "---|" * 5]
    for name in STRATS:
        cells = []
        for k in range(1, 6):
            (mo, po), (mn, pn) = summarize(days["old"][name], "stage_day", k), summarize(days["now"][name], "stage_day", k)
            cells.append(f"{mo} ({po:.0%}) / {mn} ({pn:.0%})")
        L.append(f"| {name} | " + " | ".join(cells) + " |")
        print("Stufen alt/heute", name, cells)
    L += ["", "Hinweise: Der heutige Weg baut kaputte Fenster aus (Rueckgabe nach `build.deconstruct_refund`, kaputt nur der Rest "
          "nach Reparaturkosten, hier je 1 Glas) und vernagelt sie; dieses Glas wird in den spaeteren Stufen verbaut. "
          "Die Pickup-Reparatur hat in der Sim ab Stufe 2 Vorrang vor dem naechsten Ausbau, darum kommt Stufe 3 spaeter, als ihre Kosten vermuten lassen."]
    return L + [""]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", type=int, default=300); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--days", type=int, default=T["time"]["season_days"]); ap.add_argument("--out", default=None)
    ap.add_argument("--stages", choices=sorted(STAGE_SETS), default="old",
                    help="old = Referenz-Bauweg (Standard, Zielpruefung), now = heutige Stufen-Bedingungen")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2), help="Prozesse gleichzeitig (1 = nacheinander, gleiches Ergebnis)")
    a = ap.parse_args()
    if a.out is None: a.out = str(ROOT / ("docs/balancing/sim_report.md" if a.stages == "old" else "docs/balancing/sim_report_now.md"))
    bundles, _ = STAGE_SETS[a.stages]
    lines = ["# Balancing-Report (automatisch erzeugt)", "",
             f"Quelle: `tools/balancing/sim.py`, {a.runs} Runs pro Strategie, {a.days} Spieltage, Seed {a.seed}.", ""]
    if a.stages != "old":
        lines += [f"Bauweg: `--stages={a.stages}` (heutige Stufen-Bedingungen). Die Zielpruefung ist auf den Referenz-Bauweg abgestimmt.", ""]
    lines += ["## Kosten pro Turmstufe (" + ("Referenz-Bauweg" if a.stages == "old" else "heutiger Bauweg") + ")", "",
              "| Stufe | Sammel-Einheiten (SE) | Gutschriften (CR) |", "|---|---|---|"]
    for k, (se, cr) in bundles.items(): lines.append(f"| {k} | {se:.0f} | {cr:.0f} |")
    lines += ["", f"Pickup-Reparatur (Referenz): {PICKUP['se']:.0f} SE + {PICKUP['cr']:.0f} CR, Sammel-Multiplikator x{PICKUP_GATHER_MULT:.2f}, Benzin {FUEL_CR_PER_DAY:.1f} CR/Tag.", ""]
    lines += ["", "## Ergebnisse (Median, Anteil der Runs, die das Ziel erreichen)", "",
              "| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Stufe 5 | Rang 1 | Rang 2 | Rang 3 | Ende 1 Tag | Ende 1 Echtzeit h | Pickup Tag | Waldbraende/Saison | gemeldet | Patrouille | Ohnmachten |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    days = all_runs(a); out = days[a.stages]
    for name, res in out.items():
        cells = []
        for k in range(1, 6):
            m, p = summarize(res, "stage_day", k); cells.append(f"{m} ({p:.0%})")
        for k in range(1, 4):
            m, p = summarize(res, "rank_day", k); cells.append(f"{m} ({p:.0%})")
        m, p = summarize(res, "end_day"); cells.append(f"{m} ({p:.0%})")
        m2, _ = summarize(res, "end_real_h"); cells.append(m2)
        pk = [r.get("pickup_day") for r in res if r.get("pickup_day")]
        cells.append(f"{st.median(pk):.0f}" if pk else "-")
        for k in ("wildfires", "reported", "patrol", "faints"):
            cells.append(f"{st.mean(r[k] for r in res):.1f}")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
        print(name, cells)
    def med(name, key, sub=None):
        v = [(r[key].get(sub) if sub is not None else r[key]) for r in out[name]]
        v = [x for x in v if x is not None]
        return st.median(v) if v else float("inf")
    def avg(name, key): return st.mean(r[key] for r in out[name])
    checks = [
        ("Turmstufe 1 (begehbar) solo spaetestens Tag 3", med("solo_careful", "stage_day", 1) <= 3),
        ("Ende 1 solo vorsichtig: Median 8-11 h Echtzeit (ohne Menue-/Erkundungs-Overhead)", 8 <= med("solo_careful", "end_real_h") <= 11),
        ("Ende 1 coop 4: Median 7-11 h", 7 <= med("coop_4", "end_real_h") <= 11),
        ("Waldbraende solo vorsichtig 2-6 pro Saison (tut weh, aber selten)", 2 <= avg("solo_careful", "wildfires") <= 6),
        ("Gierig sammeln oder untaetig wachen erhoeht Waldbraende", avg("solo_greedy", "wildfires") > avg("solo_careful", "wildfires") and avg("solo_idle", "wildfires") > avg("solo_careful", "wildfires")),
        ("Solo erreicht Stufe 5 (Kameras) nicht in Saison 1 -> Lategame braucht neue Systeme", med("solo_careful", "stage_day", 5) == float("inf")),
        ("Coop nicht trivial: coop_4 hat > 1.5 Waldbraende/Saison", avg("coop_4", "wildfires") > 1.5),
    ]
    lines += ["", "## Zielpruefung", "", "| Ziel | Ergebnis |", "|---|---|"]
    for txt, ok in checks: lines.append(f"| {txt} | {'OK' if ok else 'VERFEHLT'} |"); print(('OK   ' if ok else 'FAIL ') + txt)
    lines += ["", "Lesehilfe: 'Stufe k' = Spieltag, an dem Turmstufe k fertig ist. Ende 1 = Abloesung (Rang 3 + Stufe 4).", ""]
    lines += stage_compare(days)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text("\n".join(lines), encoding="utf-8")
    print("->", a.out)
    missed = [txt for txt, ok in checks if not ok]
    if missed: print(f"{len(missed)} Ziel(e) verfehlt"); return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
