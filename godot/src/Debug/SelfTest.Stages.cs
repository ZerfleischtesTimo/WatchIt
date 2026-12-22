using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.Debug;

/// <summary>
/// Selbsttest der Turmstufen (GDD Kap. 05, <c>Build/TowerRules.cs</c>): Daten (<c>tower.cabin</c>, Arten der Bedingungen, Texte),
/// jede Stufe mit dem Beispiel-Turm erreichbar, Stufe sinkt beim Abbau, <see cref="TowerRules.Missing"/> nennt, was fehlt.
/// Alles reine Regeln ueber eine Liste gesetzter Teile, ohne Szenenbaum.
/// </summary>
public partial class SelfTest
{
    private void TestTowerStages()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        var cabin = db.Tower.Cabin;
        var spots = TowerRules.Spots(t);
        var stages = db.Tower.Stages.OrderBy(s => s.Stage).ToList();
        var top = stages[^1].Stage;

        // Daten: Kabinenebene passt zum Kernfeld der Statik, Treppenloch liegt im Feld
        Check(t.Has("build.wall_height_m") && t.F("build.wall_height_m") > 0f && t.Has("build.grid_cell_m"), "tuning 'build.wall_height_m' und 'build.grid_cell_m' vorhanden");
        Check(Enumerable.Range(0, t.Count("build.statics.core_floors")).Any(i =>
                Mathf.IsEqualApprox(t.F($"build.statics.core_floors.{i}.y_m"), cabin.YM) && t.I($"build.statics.core_floors.{i}.half_cells") == cabin.DeckHalfCells),
            "tower.cabin (y_m, deck_half_cells) entspricht einem Kernfeld aus build.statics.core_floors");
        Check(cabin.LimitHalfCells >= cabin.DeckHalfCells && cabin.HeightSlackM >= 0f && cabin.ComfortMaxPerKind >= 1, "tower.cabin: Grenze, Toleranz und Deckel gueltig");
        Check(cabin.HatchCells.Length > 0 && cabin.HatchCells.All(c => c.Length == 2 && Math.Abs(c[0]) <= cabin.DeckHalfCells && Math.Abs(c[1]) <= cabin.DeckHalfCells),
            "tower.cabin.hatch_cells: Treppenloch liegt im Kernfeld");
        Check(db.Materials.Materials.Any(m => m.Id == cabin.GlassMaterial), $"tower.cabin.glass_material '{cabin.GlassMaterial}' ist ein Material");
        var hatch = cabin.HatchCells.Select(c => (c[0], c[1])).ToHashSet();
        Check(db.TowerParts.Restored.Where(p => p.Part == "floor_planks").All(p => !hatch.Contains((Mathf.RoundToInt(p.Pos[0]), Mathf.RoundToInt(p.Pos[2])))),
            "Im Treppenloch liegt auch im Zielbild kein Boden");

        // Jede Bedingung ist eine bekannte Art und hat Text (samt Einsatz)
        foreach (var s in stages)
        {
            foreach (var r in s.Requirements)
            {
                var need = TowerRules.NeedOf(db, t, r, spots, TowerState.SpotsOnly(new HashSet<string>()));
                Check(TowerRules.Types.Contains(need.Type) && need.Key.Length > 0 && need.Need >= 1, $"Turmstufe {s.Stage}: Bedingung '{need.Type}' ist bekannt und auswertbar");
                if (need.Key.Length > 0) Check(Tr(need.Key) != need.Key, $"Text {need.Key} vorhanden");
                if (need.ArgIsKey) Check(Tr(need.Arg) != need.Arg, $"Text {need.Arg} vorhanden");
            }
            Check(Tr(TowerRules.StageKey(db, s.Stage)) != TowerRules.StageKey(db, s.Stage), $"Name der Turmstufe {s.Stage} vorhanden");
        }
        foreach (var key in new[] { TowerRules.NeedClosed, TowerRules.NeedTight, TowerRules.NeedTitle, TowerRules.NeedTop, "HUD_TOWER_STAGE", "HUD_TOWER_STAGE_DOWN" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        // Jede Stufe ist erreichbar: Beispiel-Turm, noetige Stellen, noetiger Rang ergeben genau diese Stufe
        TowerState Demo(int stage, Transform3D tower = default) =>
            new(TowerRules.SpotsFor(db, spots, stage), TowerRules.DemoPieces(db, t, tower == default ? Transform3D.Identity : tower, stage),
                tower == default ? Transform3D.Identity : tower, TowerRules.RankFor(db, stage));
        int StageOf(TowerState s) => TowerRules.Stage(db, t, spots, s);
        Check(TowerRules.MaxStage(db, t) == top, $"Jede Turmstufe ist mit heute setzbaren Teilen erreichbar (hoechste erreichbare: {TowerRules.MaxStage(db, t)} von {top})");
        for (var n = 1; n <= top; n++)
        {
            var demo = Demo(n);
            Check(StageOf(demo) == n, $"Beispiel-Turm fuer Stufe {n} ergibt Stufe {n} (ist {StageOf(demo)})");
            Check(TowerRules.Needs(db, t, spots, demo, n).All(x => x.Met), $"Beispiel-Turm fuer Stufe {n}: alle Bedingungen der Stufe erfuellt");
            if (n < top) Check(TowerRules.Missing(db, t, spots, demo).Count > 0, $"Beispiel-Turm fuer Stufe {n}: fuer Stufe {n + 1} fehlt noch etwas");
            // Kein Zirkel: Der Beispiel-Turm kommt ohne Moebel aus, die erst diese oder eine spaetere Stufe freischaltet.
            Check(demo.Pieces.All(p => !db.FurnitureById.TryGetValue(p.Id, out var f) || (f.Unlock?.TowerStage ?? 0) < n), $"Stufe {n} verlangt nichts, was sie selbst erst freischaltet");
        }
        Check(TowerRules.Missing(db, t, spots, Demo(top)).Count == 0, "Ganz oben fehlt nichts mehr");
        Check(!TowerRules.SpotsFor(db, spots, 1).Contains("roof") && TowerRules.SpotsFor(db, spots, 2).Contains("roof"), "Stellen fuer Stufe 1 ohne Dach, fuer Stufe 2 mit Dach");

        // Lage des Turms: verschoben und um 90 Grad gedreht rechnet gleich
        var moved = new Transform3D(new Basis(Vector3.Up, Mathf.Pi / 2f), new Vector3(120f, 31f, -47f));
        Check(StageOf(Demo(top, moved)) == top && StageOf(Demo(2, moved)) == 2, "Stufen rechnen relativ zum Turm (verschoben, gedreht)");

        // Ruine: geschlossen, aber nicht dicht; Zaehler stimmen mit tower_parts.json
        var ruin = Demo(1);
        var ruinWalls = db.TowerParts.Ruin.Where(p => p.Node.StartsWith("Wall")).ToDictionary(p => p.Node["Wall".Length..]);
        var ruinWins = db.TowerParts.Ruin.Where(p => p.Node.StartsWith("Win")).ToDictionary(p => p.Node["Win".Length..]);
        var tightWant = ruinWalls.Count(w => w.Value.State == PartState.Ok && ruinWins.TryGetValue(w.Key, out var win) && win.State is PartState.Ok or PartState.Boarded);
        var glassWant = ruinWalls.Count(w => w.Value.State == PartState.Ok && ruinWins.TryGetValue(w.Key, out var win) && win.State == PartState.Ok);
        var ruinNeeds = TowerRules.Needs(db, t, spots, ruin, 2);
        Check(ruinNeeds.FirstOrDefault(x => x.Type == TowerRules.TypeTight) is { Key: TowerRules.NeedTight } tightNow && tightNow.Have == tightWant && tightNow.Need == ruinWalls.Count && !tightNow.Met,
            $"Ruine: Kabine geschlossen, {tightWant} von {ruinWalls.Count} Wandfeldern dicht (vernagelt zaehlt, kaputt nicht)");
        var glassNow = TowerRules.Needs(db, t, spots, ruin, 3).FirstOrDefault(x => x.Type == TowerRules.TypeGlass);
        Check(glassNow.Have == glassWant && glassWant < glassNow.Need, $"Ruine: {glassWant} verglaste Fenster (vernagelt zaehlt nicht als Glas)");
        var deckNow = TowerRules.Needs(db, t, spots, ruin, 4).FirstOrDefault(x => x.Type == TowerRules.TypeDeck);
        Check(deckNow.Have == db.TowerParts.Ruin.Count(p => p.Part == "floor_planks" && p.State != PartState.Missing) && deckNow.Need == db.TowerParts.Restored.Count(p => p.Part == "floor_planks"),
            $"Ruine: Boden {deckNow.Have}/{deckNow.Need} wie in tower_parts.json");
        Check(TowerRules.Needs(db, t, spots, ruin, 4).FirstOrDefault(x => x.Type == TowerRules.TypeRailing) is { Met: false, Need: > 1 }, "Ruine: Gelaender nicht rundum");
        var railFull = TowerRules.Needs(db, t, spots, Demo(4), 4).FirstOrDefault(x => x.Type == TowerRules.TypeRailing);
        Check(railFull.Met && railFull.Need == db.TowerParts.Restored.Count(p => p.Part == "railing_wood"), $"Zielbild: Gelaender rundum ({railFull.Have}/{railFull.Need})");

        // Stufe sinkt beim Abbau, Missing nennt genau das Fehlende
        var shelter = Demo(2);
        TowerState Without(TowerState s, Func<Placed, bool> gone) => s with { Pieces = s.Pieces.Where(p => !gone(p)).ToList() };
        TowerState With(TowerState s, Func<Placed, bool> which, string state) => s with { Pieces = s.Pieces.Select(p => which(p) ? p with { State = state } : p).ToList() };
        var noBed = Without(shelter, p => db.FurnitureById.ContainsKey(p.Id));
        var missBed = TowerRules.Missing(db, t, spots, noBed);
        Check(StageOf(noBed) == 1 && missBed.Count == 1 && missBed[0] is { Type: TowerRules.TypeFurniture, Have: 0, Need: 1 }, "Ohne Bett sinkt Stufe 2 auf 1, es fehlt genau das Bett (0/1)");
        var noWindow = Without(shelter, p => p.Tag == "Win3");
        var missWindow = TowerRules.Missing(db, t, spots, noWindow);
        Check(StageOf(noWindow) == 1 && missWindow.Count == 1 && missWindow[0].Key == TowerRules.NeedTight && missWindow[0].Need - missWindow[0].Have == 1,
            "Ein ausgebautes Fenster: Stufe 1, ein Wandfeld ist nicht dicht");
        Check(StageOf(With(shelter, p => p.Tag == "Win3", PartState.Boarded)) == 2 && StageOf(With(shelter, p => p.Tag == "Win3", PartState.Broken)) == 1,
            "Vernageltes Fenster haelt dicht, kaputtes nicht");
        Check(StageOf(With(shelter, p => p.Tag == "Wall3", PartState.Broken)) == 1, "Kaputte Wand ist nicht dicht");
        var holed = Without(shelter, p => p.Tag is "Wall3" or "Win3");
        Check(StageOf(holed) == 1 && TowerRules.Missing(db, t, spots, holed) is [{ Key: TowerRules.NeedClosed, Have: 0, Need: 1 }], "Fehlt eine Wand, ist die Kabine offen (Ja/Nein statt Zaehler)");
        // Umbauen ist erlaubt: die Wand eine Zelle weiter draussen schliesst den Raum wieder (hier als Bretterwand ohne Oeffnung)
        if (shelter.Pieces.FirstOrDefault(p => p.Tag == "Wall3") is { } wall3 && db.PartById.ContainsKey("wall_planks"))
        {
            var cell = t.F("build.grid_cell_m");
            // Das Gelaender auf der neuen Wandkante weicht (im Spiel baut man es zuerst ab).
            var bay = holed.Pieces.Where(p => !p.Pos.IsEqualApprox(wall3.Pos + new Vector3(0, 0, cell))).ToList();
            var uid = bay.Max(p => p.Uid);
            bay.Add(new Placed(++uid, "wall_planks", wall3.Pos + new Vector3(0, 0, cell), 0f));
            bay.Add(new Placed(++uid, "wall_planks", wall3.Pos + new Vector3(-cell / 2f, 0, cell / 2f), 90f));
            bay.Add(new Placed(++uid, "wall_planks", wall3.Pos + new Vector3(cell / 2f, 0, cell / 2f), 90f));
            Check(StageOf(holed with { Pieces = bay }) == 2, "Ein Erker (Wand versetzt, seitlich geschlossen) haelt die Kabine dicht");
        }
        Check(StageOf(shelter with { Done = shelter.Done.Where(id => id != "roof").ToHashSet() }) == 1, "Ohne geflicktes Dach bleibt es bei Stufe 1");

        // Moebel zaehlen nur im Turm; Wohnlichkeit ist je Art gedeckelt
        var bed = shelter.Pieces.First(p => db.FurnitureById.ContainsKey(p.Id));
        Check(StageOf(shelter with { Pieces = shelter.Pieces.Select(p => p.Uid == bed.Uid ? p with { Pos = new Vector3(p.Pos.X, 0f, p.Pos.Z) } : p).ToList() }) == 1,
            "Ein Bett am Turmfuss zaehlt nicht als Bett im Turm");
        var chair = db.FurnitureById.Values.First(f => f.Comfort > 0);
        Check(TowerRules.Comfort(Enumerable.Repeat(chair, cabin.ComfortMaxPerKind + 4), cabin.ComfortMaxPerKind) == chair.Comfort * cabin.ComfortMaxPerKind, "Wohnlichkeit: je Moebelart zaehlen hoechstens comfort_max_per_kind");

        // Glas und Rang
        var station = Demo(3);
        var glassNeed = TowerRules.Needs(db, t, spots, station, 3).First(x => x.Type == TowerRules.TypeGlass).Need;
        var boarded = station.Pieces.Where(p => p.Tag.StartsWith("Win")).OrderBy(p => p.Uid).Skip(glassNeed - 1).Select(p => p.Uid).ToHashSet();
        var dark = With(station, p => boarded.Contains(p.Uid), PartState.Boarded);
        Check(StageOf(dark) == 2 && TowerRules.Missing(db, t, spots, dark) is [{ Key: TowerRules.NeedGlass } g] && g.Have == glassNeed - 1, "Zu viele vernagelte Fenster: dicht (Stufe 2), aber keine Wachstation");
        Check(StageOf(station with { Rank = 0 }) == 2 && TowerRules.Missing(db, t, spots, station with { Rank = 0 }) is [{ Key: TowerRules.NeedRank, ArgIsKey: true }], "Ohne Rang bleibt es bei Stufe 2, es fehlt nur der Rang");
        Check(TowerRules.RankFor(db, 2) == 0 && TowerRules.RankFor(db, top) <= db.Progression.Ranks.Max(r => r.Rank), "Stufe 2 verlangt keinen Rang, die hoechste keinen, den es nicht gibt");

        // Alte Aufrufer: nur Reparaturstellen reichen bis Stufe 1
        var allSpots = spots.Select(s => s.Id).ToHashSet();
        Check(TowerRules.Stage(db, spots, allSpots) == 1, "Alle Reparaturstellen ohne Teile ergeben Stufe 1 (die Huelle zaehlt ab Stufe 2)");
    }
}
