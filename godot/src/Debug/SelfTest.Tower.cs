using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>
/// Selbsttest fuer «Turm = Kern + Startteile» (docs/plan_bausystem.md, Umbauplan Schritte 3 bis 6): <c>tower_parts.json</c> geladen,
/// jede Teil-Id bekannt, Modelle vorhanden, Zuordnung Reparaturstelle → Startteil eindeutig, Zustand und Rueckgabe, Andocken,
/// Statik als reine Funktionen, Kollision der Treppe, Spielstand.
/// </summary>
public partial class SelfTest
{
    private void TestTowerParts()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;

        // Tuning: alles, was der Code neu liest
        foreach (var path in new[] { "build.place.stair_rail_height_m", "build.place.stair_rail_thickness_m", "build.place.stair_rail_start_m", "build.statics.core_tolerance_m", "repair.hold_time_s" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(t.Has("build.place.stair_top_extra_m") && t.F("build.place.stair_top_extra_m") >= 0f, "tuning 'build.place.stair_top_extra_m' vorhanden");
        foreach (var path in new[] { "build.place.dock_cells", "build.statics.cantilever_cells" })
            Check(t.Has(path) && t.I(path) > 0, $"tuning '{path}' vorhanden und positiv");
        foreach (var path in new[] { "build.place.start_paint.wall_a", "build.place.start_paint.wall_b", "build.place.start_paint.floor_a" })
            Check(t.Has(path) && t.FArr(path) is { Length: 3 } rgb && rgb.All(v => v is >= 0f and <= 1f), $"tuning '{path}' ist eine Farbe");
        Check(t.Has("build.statics.core_floors") && t.Count("build.statics.core_floors") > 0, "tuning 'build.statics.core_floors' nennt tragende Felder des Kerns");
        for (var i = 0; i < t.Count("build.statics.core_floors"); i++)
            Check(t.F($"build.statics.core_floors.{i}.y_m") > 0f && t.I($"build.statics.core_floors.{i}.half_cells") >= 0, $"Kernfeld {i}: Hoehe und Ausdehnung gueltig");
        Check(t.FArr("build.place.window_large_m") is [0.9f, 1.2f, 0.95f], "Grosse Fensteroeffnung wie am Turm (0.9 x 1.2 m, Bruestung 0.95 m)");
        Check(Tr(BuildRules.BadCarries) != BuildRules.BadCarries, $"Text {BuildRules.BadCarries} vorhanden");

        // Daten: jede Zeile hat ein bekanntes, setzbares Bauteil, einen gueltigen Zustand und einen eindeutigen Knotennamen
        var entries = BuildCatalog.Entries(db, t);
        var ruin = db.TowerParts.Ruin;
        Check(ruin.Count > 0 && db.TowerParts.Restored.Count == ruin.Count, $"tower_parts.json geladen: {ruin.Count} Eintraege, gleich viele im Zielbild");
        foreach (var (list, name) in new[] { (ruin, "ruin"), (db.TowerParts.Restored, "restored") })
        {
            Check(list.Select(p => p.Node).Distinct().Count() == list.Count, $"tower_parts.{name}: Knotennamen eindeutig");
            foreach (var p in list)
            {
                var known = BuildCatalog.Find(entries, p.Part) is { Kind: BuildKind.Part, Later: false };
                if (!known || p.Pos.Length != 3 || !(PartState.Placeable(p.State) || p.State == PartState.Missing))
                    Check(false, $"tower_parts.{name} {p.Node}: Teil '{p.Part}' setzbar, Lage und Zustand '{p.State}' gueltig");
            }
        }

        // Modelle: jedes Bauteil in jedem Zustand, der vorkommt; dazu der Kern
        foreach (var (part, state) in ruin.Concat(db.TowerParts.Restored).Where(p => PartState.Placeable(p.State)).Select(p => (p.Part, p.State)).Distinct())
        {
            var model = $"SM_Build_{part}{PartState.ModelSuffix(state)}";
            Check(ModelLib.Exists(model), $"Modell {model} vorhanden");
            if (BuildCatalog.Find(entries, part) is { } entry) Check(BuildVisual.ModelName(db, entry, state) == model, $"Bauteil {part} im Zustand {state} zeigt {model}");
        }
        foreach (var e in entries.Where(e => e.Kind == BuildKind.Part && !e.Later))
            Check(ModelPending.Contains(e.Id) || BuildVisual.ModelName(db, e) == $"SM_Build_{e.Id}", $"Setzbares Bauteil {e.Id}: Modell SM_Build_{e.Id} vorhanden (Quader nur als Rueckfall)");
        GD.Print($"[Selbsttest] Bauteile noch ohne Modell (Rueckfall): {string.Join(", ", ModelPending.Where(id => !ModelLib.Exists($"SM_Build_{id}")))}");
        Check(BuildCatalog.Find(entries, "stove_wood") is { } stove && BuildVisual.ModelName(db, stove) == "SM_Furn_stove_wood", "Moebel zeigen SM_Furn_<id>, wenn es das Modell gibt");
        Check(ModelLib.Exists("Tower_Core_Ruin") && ModelLib.Exists(t.S("repair.restored_model")) && t.S("repair.restored_model").Contains("Core"), "Kernmodelle vorhanden, repariert wird aus dem ausgebauten Kern");
        var scene = Res.Load<PackedScene>("res://scenes/tower/Tower_Ruin.tscn").Instantiate();
        Check(scene is TowerCollision && scene.FindChild("TowerFrame", true, false) is Node3D && scene.FindChild("Roof", true, false) is Node3D,
            "Die Turmszene zeigt den Kern (Geruest, Dach) mit Kern-Kollision");
        Check(ruin.All(p => scene.FindChild(p.Node, true, false) is null), "Kein Teil der Huelle steckt noch im Kernmodell (sonst stuende es doppelt)");
        var kern = (TowerCollision)scene;
        kern.Rebuild();
        var allShapes = kern.GetNode("Collision").GetChildCount();
        kern.StairWell = false;
        Check(kern.FindChild(TowerCollision.StairWellNode, true, false) is Node3D { Visible: false } && kern.GetNode("Collision").GetChildCount() < allShapes,
            "Einfassung am Treppenloch laesst sich samt Kollision wegraeumen");
        kern.StairWell = true;
        Check(kern.GetNode("Collision").GetChildCount() == allShapes, "Einfassung am Treppenloch kommt zurueck");
        scene.Free();

        // Startteile: alles ausser den Luecken, an der Lage der Tabelle, mit Zustand und Knotennamen
        var start = BuildService.StartPieces(db, entries, Transform3D.Identity, 1);
        Check(start.Count == ruin.Count(p => p.State != PartState.Missing) && start.Select(p => p.Uid).SequenceEqual(Enumerable.Range(1, start.Count)),
            $"Startteile: {start.Count} gesetzt, Luecken ausgelassen, Kennungen fortlaufend");
        Check(start.Count < t.I("build.place.max_pieces") / 2, "Die Startteile lassen mehr als die Haelfte der Obergrenze frei");
        Check(start.All(p => ruin.First(d => d.Node == p.Tag) is var d && p.Id == d.Part && p.State == d.State && p.Pos.IsEqualApprox(new Vector3(d.Pos[0], d.Pos[1], d.Pos[2])) &&
                             Mathf.IsEqualApprox(p.YawDeg, Mathf.PosMod(d.YawDeg, 360f))), "Startteile uebernehmen Teil, Zustand, Lage und Drehung");
        var moved = BuildService.StartPieces(db, entries, new Transform3D(new Basis(Vector3.Up, Mathf.Pi / 2f), new Vector3(10f, 32f, -5f)), 7);
        var second = start.First(p => p.Tag == "Flight2");
        Check(moved[0].Uid == 7 && moved.First(p => p.Tag == "Flight2") is var m && m.Pos.IsEqualApprox(new Vector3(10f + second.Pos.Z, 32f + second.Pos.Y, -5f - second.Pos.X)) &&
              Mathf.Abs(m.YawDeg - (second.YawDeg + 90f)) < 0.01f, "Startteile folgen Lage und Drehung des Turms");
        var grid = BuildGrid.From(t, Vector3.Zero);
        var stairs = start.Where(p => db.PartById[p.Id].Slot == BuildCatalog.SlotStair).ToList();
        Check(stairs.Count == 3 && stairs.Count(p => p.State == PartState.Ok) == 1 && stairs.Count(p => p.State == PartState.Broken) == 2, "Drei Treppenlaeufe: der unterste heil, zwei kaputt");
        // Treppenloch der Kabine: ueber dem dritten Lauf liegt nie ein Boden (Zellen x −1..1, z 0..1).
        var cabinY = t.F("build.statics.core_floors.0.y_m");
        bool InHole(float[] pos) => Mathf.Abs(pos[1] - cabinY) < 0.01f && Mathf.Abs(pos[0]) < 1.4f && pos[2] > -0.4f && pos[2] < 1.4f;
        Check(!ruin.Concat(db.TowerParts.Restored).Any(p => db.PartById.TryGetValue(p.Part, out var f) && f.Slot == BuildCatalog.SlotFloor && InHole(p.Pos)),
            "Treppenloch im Kabinenboden: sechs Zellen ueber dem dritten Lauf bleiben frei");
        var flight3 = stairs.First(p => p.Tag == "Flight3");
        Check(InHole(new[] { flight3.Pos.X + 1.5f, cabinY, flight3.Pos.Z }), "Der dritte Lauf endet unter dem Treppenloch");
        Check(start.Where(p => db.PartById[p.Id].Slot == BuildCatalog.SlotFloor).All(p => BuildGrid.IsCell(grid.Key(p.Pos).X2, grid.Key(p.Pos).Z2)) &&
              start.Where(p => db.PartById[p.Id].Slot is BuildCatalog.SlotWall or BuildCatalog.SlotRailing or BuildCatalog.SlotInsert).All(p => BuildGrid.IsEdge(grid.Key(p.Pos).X2, grid.Key(p.Pos).Z2)),
            "Boeden der Huelle liegen auf Zellmitten, Waende, Gelaender und Fenster auf Zellkanten");
        Check(start.Where(p => db.PartById[p.Id].Slot == BuildCatalog.SlotInsert).All(w => BuildRules.FrameFor(db, grid, db.PartById[w.Id], w.Pos, start) is not null),
            "Jedes Fenster der Huelle sitzt in einer Wand mit passender Oeffnung");

        var overHole = new Placed(9999, "floor_planks", new Vector3(0f, db.Tower.Cabin.YM, 1f), 0f);
        Check(!TowerRules.HatchCovered(db, t, Transform3D.Identity, start) && TowerRules.HatchCovered(db, t, Transform3D.Identity, start.Append(overHole)),
            "Treppenloch: offen beim Start, mit einem Boden darin gilt es als zugebaut");

        // Reparaturstellen: Kern oder Huelle, Zuordnung eindeutig, Zustand passt zur Art der Stelle
        var spots = TowerRules.Spots(t);
        var hull = spots.Select(s => (Spot: s, Part: TowerRules.ShellPart(ruin, s))).Where(x => x.Part is not null).ToList();
        Check(hull.Count >= 8 && hull.Select(x => x.Part!.Node).Distinct().Count() == hull.Count, $"Reparaturstellen der Huelle: {hull.Count}, jede an einem eigenen Startteil");
        foreach (var (spot, part) in hull)
        {
            Check(spot.Nodes.Length == 1, $"Stelle {spot.Id}: genau ein Knoten der Huelle");
            Check(spot.Mode == TowerRules.ModeRepair ? part!.State == PartState.Broken : part!.State == PartState.Missing,
                $"Stelle {spot.Id}: {(spot.Mode == TowerRules.ModeRepair ? "flickt ein kaputtes" : "setzt ein fehlendes")} Startteil ({part.Node} ist {part.State})");
            Check(db.PartById[part.Part].Slot == (spot.Id.StartsWith("stair") ? BuildCatalog.SlotStair : spot.Id.StartsWith("floor") ? BuildCatalog.SlotFloor : BuildCatalog.SlotWall),
                $"Stelle {spot.Id}: das Startteil {part.Node} ist ein {db.PartById[part.Part].Slot}");
        }
        Check(ruin.Where(p => db.PartById.TryGetValue(p.Part, out var f) && f.Slot == BuildCatalog.SlotStair && p.State == PartState.Broken).All(p => hull.Any(x => x.Part!.Node == p.Node)),
            "Jeder kaputte Treppenlauf hat eine Reparaturstelle");
        var core = spots.Where(s => TowerRules.ShellPart(ruin, s) is null).ToList();
        Check(core.Select(s => s.Id).OrderBy(i => i).SequenceEqual(new[] { "brace_1", "radio_station", "roof" }), "Kern-Stellen bleiben: Strebe, Dach, Funkstation");
        Check(spots.First(s => s.Id == "radio_station") is var radio && TowerRules.AnchorPart(ruin, radio) is not null && TowerRules.ShellPart(ruin, radio) is null,
            "Die Funkstation steht auf einer Diele der Huelle, ist aber keine Stelle der Huelle");
        var restored = Res.Load<PackedScene>(ModelLib.Path(t.S("repair.restored_model"))).Instantiate();
        Check(core.Where(s => s.Mode != TowerRules.ModePlace).All(s => s.Nodes.All(n => restored.FindChild(n, true, false) is Node3D)), "Knoten der Kern-Stellen stehen im ausgebauten Kern");
        restored.Free();

        // Anker der Stellen: Koordinatensystem der alten Turmknoten (Treppenlauf nach +X)
        var flight2 = ruin.First(p => p.Node == "Flight2");
        var anchor = TowerRules.Anchor(db, flight2);
        var run = new Basis(Vector3.Up, Mathf.DegToRad(flight2.YawDeg)) * Vector3.Forward;
        Check((anchor.Basis * Vector3.Right).IsEqualApprox(run) && anchor.Origin.IsEqualApprox(new Vector3(flight2.Pos[0], flight2.Pos[1], flight2.Pos[2])),
            "Anker eines Treppenlaufs: +X zeigt den Lauf hinauf (wie der alte Turmknoten)");
        var wall3 = ruin.First(p => p.Node == "Wall3");
        Check(TowerRules.Anchor(db, wall3).Basis.IsEqualApprox(new Basis(Vector3.Up, Mathf.DegToRad(wall3.YawDeg))), "Anker einer Wand: Drehung des Startteils");

        // Regel «erledigt» fuer Stellen der Huelle
        var stairSpot = spots.First(s => s.Id == "stair_2");
        var floorSpot = spots.First(s => s.Id == "floor_1");
        var broken = new Placed(1, "stair_straight", Vector3.Zero, 0f, PartState.Broken, "Flight2");
        Check(!TowerRules.ShellDone(stairSpot, broken, false) && TowerRules.ShellDone(stairSpot, broken with { State = PartState.Ok }, false) && TowerRules.ShellDone(stairSpot, null, false),
            "Kaputter Lauf: offen, solange er kaputt dasteht; erledigt nach dem Flicken oder wenn er abgebaut ist");
        Check(!TowerRules.ShellDone(floorSpot, null, false) && TowerRules.ShellDone(floorSpot, null, true) && TowerRules.ShellDone(floorSpot, new Placed(2, "floor_planks", Vector3.Zero, 0f, PartState.Ok, "Deck_-2_1"), false),
            "Fehlende Diele: erledigt, sobald dort ein Boden liegt (ueber die Stelle oder frei gebaut)");

        // Zustand: Reparaturkosten und Rueckgabe
        Check(PartState.Repairable(PartState.Broken) && !PartState.Repairable(PartState.Ok) && !PartState.Repairable(PartState.Boarded) && !PartState.Placeable(PartState.Missing) && !PartState.Placeable(""),
            "Zustaende: nur Kaputtes wird repariert, eine Luecke ist kein Teil");
        var cost = new Dictionary<string, int> { ["wood"] = 10, ["scrap"] = 3 };
        var share = TowerRules.RepairShare(db);
        var repair = TowerRules.Cost(cost, TowerRules.ModeRepair, share);
        var back = BuildCatalog.Refund(cost, 1f, PartState.Broken, share);
        Check(cost.All(kv => repair.GetValueOrDefault(kv.Key) + back.GetValueOrDefault(kv.Key) == kv.Value), "Kaputtes abbauen gibt zurueck, was die Reparatur nicht gekostet haette");
        Check(BuildCatalog.Refund(cost, 1f, PartState.Ok, share).OrderBy(kv => kv.Key).SequenceEqual(cost.OrderBy(kv => kv.Key)), "Heiles abbauen gibt alles zurueck");
        Check(BuildCatalog.Refund(cost, 1f, PartState.Broken, 0f).Values.Sum() == cost.Values.Sum(), "Moebel (ohne Reparatur-Anteil) geben immer alles zurueck");

        // Andocken: Hoehe des Nachbarn auf derselben Hoehenstufe
        var cabin = new Placed(1, "floor_planks", new Vector3(0f, cabinY, -1f), 90f);
        var dock = t.I("build.place.dock_cells");
        var snapped = grid.Snap(new Vector3(1f, cabinY, -1f));
        Check(!Mathf.IsEqualApprox(snapped.Y, cabinY), "Der Kabinenboden liegt neben der Hoehenstufe (sonst braeuchte es kein Andocken)");
        Check(Mathf.IsEqualApprox(BuildRules.Dock(db, grid, snapped, new[] { cabin }, dock).Y, cabinY), "Neues Teil neben einem Startteil uebernimmt dessen Hoehe");
        Check(Mathf.IsEqualApprox(BuildRules.Dock(db, grid, grid.Snap(new Vector3(dock + 1f, cabinY, -1f)), new[] { cabin }, dock).Y, snapped.Y) &&
              Mathf.IsEqualApprox(BuildRules.Dock(db, grid, grid.Snap(new Vector3(1f, cabinY + 3f, -1f)), new[] { cabin }, dock).Y, snapped.Y + 3f),
            "Zu weit weg oder andere Hoehenstufe: das Raster gilt");
        Check(BuildRules.Dock(db, grid, snapped, new[] { cabin }, dock) is var docked && grid.Key(docked) == grid.Key(snapped) && BuildRules.Dock(db, grid, grid.Snap(docked), new[] { cabin }, dock).IsEqualApprox(docked),
            "Andocken aendert den Rasterschluessel nicht und ist wiederholbar (Vorschau und Host kommen zum selben Ergebnis)");
        // Fehlende Diele in der Kabine: Die Traeger des Kerns liegen 4.5 cm unter der Oberkante. Angedockt gilt das als Auflage, auf der Hoehenstufe als belegt.
        var beamY = snapped.Y;
        BuildRules.Probe beam = (from, length) => from.Y >= beamY && from.Y - length <= beamY ? beamY : null;
        Check(BuildRules.PartProblem(db, t, grid, db.PartById["floor_planks"], docked, 0f, new[] { cabin }, beam) == "", "Diele auf den Kabinentraegern liegt auf (angedockt)");
        Check(BuildRules.PartProblem(db, t, grid, db.PartById["floor_planks"], snapped, 0f, new[] { cabin }, beam) == BuildRules.BadOccupied, "Boden buendig in den Traegern: belegt");
        Check(BuildRules.PartProblem(db, t, grid, db.PartById["floor_planks"], cabin.Pos, 0f, new[] { cabin }, beam) == BuildRules.BadOccupied, "Zelle mit Startteil: belegt");

        // Statik als reine Funktion: Kette von Boeden, nur der erste liegt auf
        Placed Put(int uid, string id, int x2, int z2, int h, float yaw = 0f) => new(uid, id, grid.World(x2, z2, h), yaw);
        var a = Put(1, "floor_planks", 0, 0, 1);
        var b = Put(2, "floor_planks", 2, 0, 1);
        var c = Put(3, "floor_planks", 4, 0, 1);
        var d = Put(4, "floor_planks", 6, 0, 1);
        var wallC = Put(5, "wall_window_large", 4, 1, 1);
        var window = Put(6, "window_cross", 4, 1, 1);
        var rail = Put(7, "railing_wood", 5, 0, 1, 270f);
        var chair = new Placed(8, "chair_wood", grid.World(4, 0, 1), 0f);
        var world = new[] { a, b, c, d, wallC, window, rail, chair };
        bool OnGround(Placed p) => p.Uid == a.Uid;
        var reach = t.I("build.statics.cantilever_cells");
        Check(reach == 2, "Auskragung: zwei Zellen (GDD Kap. 05)");
        var ok = BuildRules.Supported(db, t, grid, world, OnGround);
        Check(ok.Contains(a.Uid) && ok.Contains(b.Uid) && ok.Contains(c.Uid) && !ok.Contains(d.Uid), "Boden haengt hoechstens zwei Zellen an einem aufliegenden Boden");
        Check(ok.Contains(wallC.Uid) && ok.Contains(window.Uid) && ok.Contains(rail.Uid) && ok.Contains(chair.Uid), "Wand, Fenster und Gelaender stehen auf dem Boden mit Auflage; Moebel zaehlen nicht mit");
        Check(BuildRules.SupportProblem(db, t, grid, b, world, OnGround) == BuildRules.BadCarries, "Boden in der Kette abbauen: verweigert (der naechste verlaere die Auflage)");
        Check(BuildRules.SupportProblem(db, t, grid, c, world, OnGround) == BuildRules.BadCarries, "Boden unter Wand und Gelaender abbauen: verweigert");
        Check(BuildRules.SupportProblem(db, t, grid, d, world, OnGround) == "" && BuildRules.SupportProblem(db, t, grid, rail, world, OnGround) == "" &&
              BuildRules.SupportProblem(db, t, grid, window, world, OnGround) == "" && BuildRules.SupportProblem(db, t, grid, chair, world, OnGround) == "",
            "Aeusserster Boden, Gelaender, Fenster und Moebel lassen sich abbauen");
        Check(BuildRules.SupportProblem(db, t, grid, wallC, world, OnGround) == BuildRules.BadCarries && BuildRules.DismantleProblem(db, grid, wallC, world) == BuildRules.BadHasInsert,
            "Wand mit Fenster: erst das Fenster");
        var alone = new[] { a, b, c };
        Check(BuildRules.SupportProblem(db, t, grid, c, alone, OnGround) == "" && BuildRules.SupportProblem(db, t, grid, a, alone, OnGround) == BuildRules.BadCarries,
            "Von aussen nach innen abbauen geht; der aufliegende Boden zuletzt");
        // Decke auf einer Wand: Die Wand traegt sie, also bleibt die Wand, bis die Decke weg ist.
        var ceilingH = grid.HeightIndex(a.Pos.Y + t.F("build.wall_height_m") + t.F("build.place.floor_thickness_m"));
        var wallA = Put(10, "wall_planks", 1, 0, 1, 270f);
        var roof = Put(11, "floor_planks", 0, 0, ceilingH);
        var house = new[] { a, wallA, roof };
        Check(BuildRules.Supported(db, t, grid, house, OnGround).Contains(roof.Uid) && BuildRules.SupportProblem(db, t, grid, wallA, house, OnGround) == BuildRules.BadCarries &&
              BuildRules.SupportProblem(db, t, grid, roof, house, OnGround) == "", "Decke liegt auf der Wand: die Wand bleibt, bis die Decke weg ist");
        // Kern: die Kabine zwischen den Pfosten traegt, der Balkon haengt an ihr
        Check(BuildRules.CoreBears(t, grid, new Vector3(2f, cabinY, -2f)) && BuildRules.CoreBears(t, grid, new Vector3(3f, cabinY, 0f)) && !BuildRules.CoreBears(t, grid, new Vector3(4f, cabinY, 0f)) &&
              !BuildRules.CoreBears(t, grid, new Vector3(0f, cabinY - 3f, 0f)), "Der Kern traegt Kabine und Umgang, nichts ausserhalb und keine andere Hoehe");
        Check(BuildRules.CoreBears(t, grid, new Vector3(2.5f, cabinY, 2f)) && BuildRules.CoreBears(t, grid, new Vector3(3.5f, cabinY, 2f)) && !BuildRules.CoreBears(t, grid, new Vector3(4.5f, cabinY, 2f)),
            "Kabinenwaende und Gelaender des Umgangs stehen auf dem Rahmen des Kerns");
        Check(BuildRules.CoreHeight(t, grid, new Vector3(1f, snapped.Y, -1f)) is { } coreY && Mathf.IsEqualApprox(coreY, cabinY) && BuildRules.CoreHeight(t, grid, new Vector3(5f, snapped.Y, 0f)) is null,
            "Neue Teile im Kernfeld uebernehmen dessen Hoehe, auch ohne Nachbarteil");
        Check(BuildRules.PartProblem(db, t, grid, db.PartById["floor_planks"], new Vector3(3f, cabinY, 3f), 0f, System.Array.Empty<Placed>(), (_, _) => null) == "" &&
              BuildRules.PartProblem(db, t, grid, db.PartById["railing_wood"], new Vector3(3.5f, cabinY, 3f), 270f, System.Array.Empty<Placed>(), (_, _) => null) == "" &&
              BuildRules.PartProblem(db, t, grid, db.PartById["floor_planks"], new Vector3(4f, cabinY, 3f), 0f, System.Array.Empty<Placed>(), (_, _) => null) == BuildRules.BadFloor,
            "Im Kernfeld laesst sich auch nach vollstaendigem Abbau wieder bauen, daneben nur mit Auflage");
        var all = BuildRules.Supported(db, t, grid, start, p => db.PartById[p.Id].Slot == BuildCatalog.SlotStair || BuildRules.CoreBears(t, grid, p.Pos));
        Check(start.All(p => all.Contains(p.Uid)), "Am Start hat jedes Teil der Huelle Auflage (Kabine auf dem Kern, Balkon haengt an der Kabine)");
        // Die Traeger des Kerns reichen unter Kabine und Umgang: Jede Diele darf weg, Waende und Gelaender bleiben auf dem Rahmen stehen.
        Check(start.Where(p => db.PartById[p.Id].Slot is BuildCatalog.SlotFloor or BuildCatalog.SlotRailing).All(p => BuildRules.SupportProblem(db, t, grid, p, start, q => BuildRules.CoreBears(t, grid, q.Pos)) == ""),
            "Jede Diele und jedes Gelaender der Huelle laesst sich abbauen (der Kern traegt den Rest)");
        Check(start.Where(p => db.PartById[p.Id].Slot == BuildCatalog.SlotWall).All(w =>
                  (BuildRules.SupportProblem(db, t, grid, w, start, q => BuildRules.CoreBears(t, grid, q.Pos)) == BuildRules.BadCarries) == (BuildRules.DismantleProblem(db, grid, w, start) == BuildRules.BadHasInsert)),
            "Kabinenwand: bleibt genau dann, wenn noch ein Fenster in ihr sitzt");
        Check(stairs.All(s => BuildRules.SupportProblem(db, t, grid, s, start, p => db.PartById[p.Id].Slot == BuildCatalog.SlotStair || BuildRules.CoreBears(t, grid, p.Pos)) == ""),
            "Jeder Treppenlauf laesst sich abbauen (die Treppe kann woanders hin)");

        // Kollision der Treppe: Rampe plus zwei Gelaender, wie frueher am Turmmodell
        var ramp = BuildShapes.Ramp(t, db.PartById["stair_straight"]);
        var shapes = BuildVisual.StairShapes(ramp).ToList();
        Check(shapes.Count == 3 && shapes.Count(s => s.Name.ToString() == "StairRail") == 2 && shapes[0].Shape is BoxShape3D slab && Mathf.IsEqualApprox(slab.Size.X, ramp.Width) && Mathf.IsEqualApprox(slab.Size.Y, ramp.Thickness),
            "Heile Treppe: Rampe und beidseits ein Gelaender");
        var top = shapes[0].Transform * new Vector3(0f, ramp.Thickness / 2f, -((BoxShape3D)shapes[0].Shape).Size.Z / 2f);
        var foot = shapes[0].Transform * new Vector3(0f, ramp.Thickness / 2f, ((BoxShape3D)shapes[0].Shape).Size.Z / 2f);
        Check(top.IsEqualApprox(new Vector3(0f, ramp.Rise + ramp.TopExtra, -ramp.Run)) && foot.IsEqualApprox(new Vector3(0f, 0f, ramp.LeadIn)),
            "Rampe: Oberseite vom Vorlauf am Antritt bis knapp ueber die naechste Ebene");
        Check(ramp.RailStart > 0f && ramp.RailStart < ramp.Run && shapes.Skip(1).All(s => s.Shape is BoxShape3D rail3 && rail3.Size.Z < ((BoxShape3D)shapes[0].Shape).Size.Z) &&
              Mathf.IsEqualApprox(Mathf.Abs(shapes[1].Transform.Origin.X), (ramp.Width + ramp.RailThickness) / 2f),
            "Gelaender: beginnt nach dem Antritt, steht aussen an der Rampe");
        foreach (var s in shapes) s.Free();
        Check(ramp.TopExtra < t.F("player.step_height_m") && cabinY - Mathf.Floor(cabinY) < t.F("player.step_height_m"), "Absatz am Treppenende und am Podest ist kleiner als die Stufe, die der Spieler von selbst steigt");

        // Spielstand: Zustand und Knotenname bleiben; alte Staende kennen die Startteile nicht
        var save = new Save.SaveData { Tower = { Parts = true, Repaired = { "brace_1" } }, Built = { new Save.BuiltSave { Id = "stair_straight", Pos = new[] { 1.5f, 3.045f, -0.5f }, YawDeg = 90f, State = PartState.Broken, Node = "Flight2" } } };
        var loaded = Save.SaveService.RoundTrip(save);
        Check(loaded is { Tower.Parts: true, Built.Count: 1 } && loaded.Built[0] is { State: PartState.Broken, Node: "Flight2" }, "Spielstand: Zustand und Knotenname der Teile bleiben erhalten");
        Check(Save.SaveService.FromJson("{\"tower\":{\"repaired\":[\"stair_2\"]},\"built\":[{\"id\":\"chair_wood\",\"pos\":[1,2,3],\"yaw_deg\":0}]}") is { Tower.Parts: false, Built.Count: 1 } old &&
              old.Built[0] is { State: PartState.Ok, Node: "" } && old.Tower.Repaired.SequenceEqual(new[] { "stair_2" }),
            "Alter Spielstand: ohne Startteile (tower.parts fehlt), gebaute Teile heil; das Laden setzt die Huelle neu und uebernimmt die Reparaturen");
    }
}
