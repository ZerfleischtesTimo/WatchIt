#!/usr/bin/env python3
"""Balancing-Simulation Smoke Spotters.
Liest dieselben data/*.json wie das Spiel. Monte-Carlo ueber Saisons mit verschiedenen Spielerstrategien.
Aufruf: python3 tools/balancing/sim.py [--runs 300] [--seed 1] [--out docs/balancing/sim_report.md]
Exit-Code: 0 wenn alle Ziele der Zielpruefung erreicht sind, 1 wenn mindestens eines verfehlt ist (Report wird trotzdem geschrieben).
Modell (vereinfacht, siehe docs/gdd/04_economy.md):
  * Zeitschritt DT = 5 gmin. Wach: 1 gmin = 1 s Echtzeit, Schlaf: tuning.time.sleep_time_scale.
  * Sammeln liefert 'Sammel-Einheiten' (SE) mit Rate abhaengig von Ausruestung; Kosten werden ueber Gewichte in SE umgerechnet.
  * Bestellware (Glas, Farbe, Stoff, Elektronik, Kits) kostet Gutschriften.
  * Braende: Poisson pro Phase, Entdeckung als Rate pro Sekunde (tuning.detection), Patrouille, Melden, Waldbrand-Strafe.
"""
import argparse, json, math, random, sys, statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
def load(n): return json.loads((ROOT / "data" / n).read_text(encoding="utf-8"))
T = load("tuning.json"); F = load("fires.json"); W = load("world.json"); M = load("materials.json")
P = {p["id"]: p for p in load("buildparts.json")["parts"]}; TW = load("tower.json")
FU = {f["id"]: f for f in load("furniture.json")["furniture"]}; EQ = load("equipment.json"); PR = load("progression.json")
EQP = {e["id"]: e for e in EQ["tools"] + EQ["upgrades"] + EQ["tech"]}
CAT = {c["id"]: c for c in EQ["consumables_catalog"]}

DT = 5  # gmin pro Schritt
# --- Umrechnung Kosten -> Sammel-Einheiten (SE) bzw. Gutschriften (CR) -------------------
SE_W = {"wood": 1.0, "plank": 2.0, "stone": 1.5, "scrap": 2.0, "small_parts": 2.5, "metal_sheet": 6.0}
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
               ("furn", "stove_wood", 1), ("furn", "workbench", 1), ("furn", "sawhorse", 1)]),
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
# Kaufpriorität (Werkzeuge), Bedingung = Rang
PICKUP = None  # wird unten aus equipment.vehicle berechnet
SHOP = [("axe", 0), ("binoculars_8x", 1), ("backpack_large", 1), ("handheld_radio", 1), ("saw_bow", 1), ("pack_frame", 2), ("alarm_clock", 1)]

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
BASE_GATHER_SE_PER_MIN = 11.0   # SE pro Echtzeit-Minute, Start (Haende, 40er Rucksack)
DECO_SHARE = 0.25               # Anteil gesammelter SE, der in freie Gestaltung fliesst (Farbe, Varianten)
FORAGE_SAT_PER_MIN = 24.0       # Saettigung pro Minute Sammeln von Beeren/Pilzen

def run(strat, rng, days):
    s = STRATS[strat]; n = s["n"]
    tr = T["report"]; td = T["detection"]; tf = T["fire"]; pen = T["penalties"]
    stages = F["stages"]; dur = [x["duration_s"] for x in stages]
    trust = 0.0; rank = 0; credits = float(T["economy"]["credits_start"]); tower_stage = 0
    se_stock = 0.0; se_need = STAGE_BUNDLES[1][0]; cr_need = STAGE_BUNDLES[1][1]
    owned = {"hands", "binoculars_old", "hammer", "paint_brush", "flashlight"}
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
        gear_mult = 1.0
        if "axe" in owned: gear_mult += 0.25
        if "saw_bow" in owned: gear_mult += 0.15
        cap = 40
        if "backpack_large" in owned: cap = 70
        if "pack_frame" in owned: cap = 100
        cap_mult = (cap / 40) ** 0.55
        pulley = tower_stage >= 4
        if "pickup" in owned: gear_mult *= PICKUP_GATHER_MULT; credits -= FUEL_CR_PER_DAY
        rate_pp = BASE_GATHER_SE_PER_MIN * gear_mult * cap_mult * (1.1 if pulley else 1.0) * (1 - 0.06 * (n - 1))
        if zone_pen_days > 0: rate_pp *= 0.9; zone_pen_days -= 1
        optic = max(EQP[t]["optic_mult"] for t in owned if t in EQP and "optic_mult" in EQP[t])
        cams = 4 if tower_stage >= 5 else 0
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
            if weather == "storm" and 21 <= hh or (weather == "storm" and hh < 3): lam *= 1.5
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
                if tower_stage < 5: se_need, cr_need = STAGE_BUNDLES[tower_stage + 1]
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

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", type=int, default=300); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--days", type=int, default=T["time"]["season_days"]); ap.add_argument("--out", default=str(ROOT / "docs/balancing/sim_report.md"))
    a = ap.parse_args()
    lines = ["# Balancing-Report (automatisch erzeugt)", "",
             f"Quelle: `tools/balancing/sim.py`, {a.runs} Runs pro Strategie, {a.days} Spieltage, Seed {a.seed}.", "",
             "## Kosten pro Turmstufe (Referenz-Bauweg)", "", "| Stufe | Sammel-Einheiten (SE) | Gutschriften (CR) |", "|---|---|---|"]
    for k, (se, cr) in STAGE_BUNDLES.items(): lines.append(f"| {k} | {se:.0f} | {cr:.0f} |")
    lines += ["", f"Pickup-Reparatur (Referenz): {PICKUP['se']:.0f} SE + {PICKUP['cr']:.0f} CR, Sammel-Multiplikator x{PICKUP_GATHER_MULT:.2f}, Benzin {FUEL_CR_PER_DAY:.1f} CR/Tag.", ""]
    lines += ["", "## Ergebnisse (Median, Anteil der Runs, die das Ziel erreichen)", "",
              "| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Stufe 5 | Rang 1 | Rang 2 | Rang 3 | Ende 1 Tag | Ende 1 Echtzeit h | Pickup Tag | Waldbraende/Saison | gemeldet | Patrouille | Ohnmachten |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for name in STRATS:
        rng = random.Random(a.seed)
        res = [run(name, rng, a.days) for _ in range(a.runs)]; out[name] = res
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
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text("\n".join(lines), encoding="utf-8")
    print("->", a.out)
    missed = [txt for txt, ok in checks if not ok]
    if missed: print(f"{len(missed)} Ziel(e) verfehlt"); return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
