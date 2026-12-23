using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;

namespace SmokeSpotters.Build;

/// <summary>
/// Beispiel-Station fuer Bilder und Tests: <c>--base-demo[=x,z]</c> bzw. Konsole <c>base [x] [z]</c> (Zelle der Mitte). Jedes Teil geht
/// durch dieselben Regeln wie beim Spieler; was abgelehnt wird, steht mit Grund im Log und in der Schlusszeile.
/// </summary>
public partial class BuildService
{
    private const int DemoX = 2, DemoZ = -13;

    private void StartDemo()
    {
        if (!NetSession.Instance.IsHost || !OS.IsDebugBuild()) return;
        if (CmdArgs.Has("base-demo")) Callable.From(() => { BaseDemo(CmdArgs.Get("base-demo").Split(',')); }).CallDeferred();
        if (CmdArgs.GetFloat("base-doors", 0f) is > 0f and var after) GetTree().CreateTimer(after).Timeout += () => GD.Print($"[Beispiel] offen: {BaseDemo(new[] { "open" })}"); // Test: --base-doors=<Sekunden>
    }

    private int _rowIndex;
    private float _rowTime;
    private bool _botHolds;

    /// <summary>
    /// Test-Bot <c>--bot-row=id@von,bis,neigung;…</c>: nimmt das Teil in die Hand, klickt beim Blick <c>von</c> (Gier in Grad) und schwenkt mit
    /// gehaltener Maustaste nach <c>bis</c>: derselbe Weg ueber Vorschau und Reihe wie beim Spieler. <c>neigung</c> in Grad (minus = hinunter).
    /// </summary>
    private void BotRowTick(Player.PlayerController me, float dt)
    {
        var rows = CmdArgs.Get("bot-row").Split(';', System.StringSplitOptions.RemoveEmptyEntries);
        if (_botTime < 2f || _rowIndex >= rows.Length) return;
        var row = rows[_rowIndex].Split('@');
        var look = row[^1].Split(',');
        if (row.Length != 2 || look.Length != 3) return;
        const float settle = 0.4f, sweep = 3f;
        if (_rowTime == 0f) BeginPlace(row[0]);
        var before = _rowTime;
        _rowTime += dt;
        var share = Mathf.Clamp((_rowTime - settle) / sweep, 0f, 1f);
        me.LookTo(Mathf.Lerp(look[0].ToFloat(), look[1].ToFloat(), share), look[2].ToFloat());
        if (before < settle && _rowTime >= settle)
        {
            _botHolds = true;
            Confirm();
        }
        if (_rowTime < settle + sweep + 0.5f) return;
        _botHolds = false;
        CancelPlace();
        GD.Print($"[Bot] Reihe {row[0]} fertig: {_pieces.Values.Count(p => p.Id == row[0] && p.Tag.Length == 0)} gesetzt");
        _rowTime = 0f;
        _rowIndex++;
    }

    /// <summary>Beispiel-Station bauen; Rueckgabe = Meldung fuer die Konsole.</summary>
    public string BaseDemo(string[] at)
    {
        if (at.Length == 1 && (at[0] is "open" or "close"))
        {
            var doors = _nodes.Values.Where(n => n.Function == FurnitureUse.Door).Select(n => n.Data.Uid).ToList();
            foreach (var uid in doors) PublishFlag(uid, at[0] == "open" ? PartFlag.Open : PartFlag.Closed);
            return $"{doors.Count} Tueren";
        }
        var (cx, cz) = at.Length > 1 && int.TryParse(at[0], out var x) && int.TryParse(at[1], out var z) ? (x, z) : (DemoX, DemoZ);
        var (placed, refused) = (0, 0);
        float GroundMax(int fx, int fz, int nx, int nz)
        {
            var best = float.MinValue;
            for (var i = -nx - 1; i <= nx + 1; i++)
            for (var k = -nz - 1; k <= nz + 1; k++)
            {
                var p = Grid.World(2 * (cx + fx) + i, 2 * (cz + fz) + k, 0);
                best = Mathf.Max(best, GroundY(p.X, p.Z));
            }
            return best;
        }
        // Lage in Zellen relativ zur Mitte (halbe = Kante), Hoehe in Metern ueber der Stufe h
        void Put(string id, float px, float pz, float yaw = 0f, int h = 0, float up = 0f)
        {
            if (BuildCatalog.Find(_entries, id) is not { } entry) return;
            var pos = Grid.World(Mathf.RoundToInt(2 * (cx + px)), Mathf.RoundToInt(2 * (cz + pz)), h) + Vector3.Up * up;
            if (entry.Kind == BuildKind.Furniture && h != 0) pos = Grid.World(2 * cx, 2 * cz, h) + new Vector3(px, 0, pz) * Grid.Cell; // im Raum frei gestellt
            if (entry.Kind == BuildKind.Furniture) pos.Y = ProbeDown(new Vector3(pos.X, Mathf.Max(pos.Y, GroundY(pos.X, pos.Z)) + 1f, pos.Z), 6f) ?? pos.Y;
            var (at2, yaw2) = Normalize(entry, pos, yaw);
            foreach (var tree in TreesInWay(entry, at2, yaw2).ToList()) World.TreeFelling.Current?.HostClear(tree.Key);
            if (Problem(entry, at2, yaw2, 0) is { Length: > 0 } why)
            {
                refused++;
                GD.Print($"[Beispiel] {id} bei {px},{pz} abgelehnt: {why} (Grund {GroundY(pos.X, pos.Z) - pos.Y:0.00})");
                return;
            }
            var piece = new Placed(_nextUid++, id, at2, yaw2, Flag: StartFlag(entry));
            Publish(0, piece);
            placed++;
        }
        var ceiling = GameData.Tuning.F("build.wall_height_m") + GameData.Tuning.F("build.place.floor_thickness_m");

        // Raum aus 3 x 3 Zellen, Tuer nach +Z
        int Room(int fx, int fz, string wall, string roof, float roofYaw = 0f)
        {
            var h = Grid.HeightIndexAbove(GroundMax(fx, fz, 3, 3), 0.1f);
            for (var i = -1; i <= 1; i++) for (var k = -1; k <= 1; k++) Put("floor_planks", fx + i, fz + k, 0f, h);
            for (var i = -1; i <= 1; i++)
            {
                Put(i == 0 ? "wall_window_large" : wall, fx + i, fz - 1.5f, 0f, h);
                Put(i == 0 ? "wall_door_frame" : i == -1 ? "wall_window_small" : wall, fx + i, fz + 1.5f, 180f, h);
                Put(i == 0 ? "wall_window_small" : wall, fx - 1.5f, fz + i, 90f, h);
                Put(wall, fx + 1.5f, fz + i, 270f, h);
            }
            Put("window_cross", fx, fz - 1.5f, 0f, h);
            Put("window_single", fx - 1.5f, fz, 90f, h);
            Put("window_single", fx - 1, fz + 1.5f, 180f, h);
            Put("door_plank", fx, fz + 1.5f, 180f, h);
            Put(roof, fx, fz, roofYaw, h, ceiling);
            // Nichts vor der Haustuer
            var porch = Grid.World(2 * (cx + fx), 2 * (cz + fz) + 5, h);
            foreach (var tree in (World.TreeFelling.Current?.InWay(new Vector3(-1f, -1f, -1f), new Vector3(1f, 2f, 1f), porch, 0f, 0.2f, 1f) ?? System.Array.Empty<World.ForestCollision.Tree>()).ToList())
                World.TreeFelling.Current?.HostClear(tree.Key);
            return h;
        }

        // Alles seit dem Teil first streichen (leer = roh): aussen, Rahmen, innen, Dach, Haustuer
        void Coat(int first, string face, string trim, string inside = "", string roof = "", string door = "")
        {
            var db = GameData.Db;
            int Color(string name) => PaintRules.Find(db, $"PAINT_{name}")?.Index ?? 0;
            var pieces = _pieces.Values.Where(p => p.Uid >= first && db.PartById.ContainsKey(p.Id)).ToList();
            var paints = pieces.Select(p =>
            {
                var part = db.PartById[p.Id];
                var paint = PaintRules.With(0, PaintSlot.Trim, Color(trim));
                if (part.Slot == BuildCatalog.SlotWall) paint = PaintRules.With(PaintRules.With(paint, PaintSlot.Face, Color(face)), PaintSlot.Inside, Color(inside));
                else if (BuildCatalog.RoofLike(part.Slot)) paint = PaintRules.With(paint, PaintSlot.Face, Color(roof));
                else if (part.Slot == BuildCatalog.SlotInsert) paint = PaintRules.With(paint, PaintSlot.Face, Color(door));
                else if (BuildCatalog.FloorLike(part.Slot)) paint = 0;
                return paint;
            }).ToArray();
            var uids = pieces.Select(p => p.Uid).ToArray();
            ApplyPaint(uids, paints, 0, _paintOpen);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyPaint, uids, paints, 0, _paintOpen);
        }

        // An die Innenseite einer Wandkante haengen (yaw = wohin die Front schaut)
        void Hang(string id, float px, float pz, float yaw, int h, float up)
        {
            if (BuildCatalog.Find(_entries, id) is not { } entry) return;
            var edge = Grid.World(Mathf.RoundToInt(2 * (cx + px)), Mathf.RoundToInt(2 * (cz + pz)), h);
            var front = new Basis(Vector3.Up, Mathf.DegToRad(yaw)).Z;
            var bulge = _pieces.Values.Where(p => new Vector2(p.Pos.X - edge.X, p.Pos.Z - edge.Z).Length() < 1.1f && Mathf.Abs(p.Pos.Y - edge.Y) < 0.1f).Select(p => Bulge(p, front)).DefaultIfEmpty(0f).Max();
            var pos = edge + Vector3.Up * up + front * ((GameData.Tuning.F("build.place.wall_thickness_m") + SizeOf(GameData.Db.FurnitureById[id]).Z) / 2f + GameData.Tuning.F("build.wall_items.gap_m") + bulge);
            if (Problem(entry, pos, yaw, 0) is { Length: > 0 } why)
            {
                refused++;
                GD.Print($"[Beispiel] {id} bei {px},{pz} abgelehnt: {why}");
                return;
            }
            Publish(0, new Placed(_nextUid++, id, pos, yaw, Flag: StartFlag(entry)));
            placed++;
        }

        var first = _nextUid;
        var a = Room(0, 0, "wall_logs", "roof_gable");
        Coat(first, "", "RANGER_GREEN", door: "RANGER_GREEN");
        Hang("curtains", 0, -1.5f, 0f, a, 1.4f); Hang("curtains", -1.5f, 0, 90f, a, 1.4f);
        Hang("shelf_wall", 1.5f, -0.5f, 270f, a, 1.2f); Hang("wall_clock", 1.5f, 1, 270f, a, 1.3f);
        Hang("photo_frame", -1, -1.5f, 0f, a, 1.2f);
        Hang("lamp_string", -1, 1.5f, 180f, a, 1.5f); Hang("lamp_string", 1, 1.5f, 180f, a, 1.5f);
        Put("util_bell", 1, 1.5f, 0f, a);
        Put("util_flower_box", -1, 1.5f, 0f, a);

        first = _nextUid;
        var b = Room(6, 0, "wall_planks", "roof_deck");
        Hang("trophy_shelf", 7.5f, 0, 270f, b, 1.5f); Hang("photo_large", 4.5f, 0.95f, 90f, b, 1.2f); Hang("curtains", 6, -1.5f, 0f, b, 1.4f); Hang("curtains", 4.5f, 0, 90f, b, 1.4f);
        for (var i = -1; i <= 1; i++)
        {
            Put("railing_wood", 6 + i, -1.5f, 0f, b, ceiling);
            Put("railing_wood", 7.5f, i, 270f, b, ceiling);
            if (i != 1) Put("railing_wood", 6 + i, 1.5f, 180f, b, ceiling);
        }
        Put("stair_ladder", 7, 1.5f, 0f, b);
        Put("util_flower_box", 5, 1.5f, 0f, b, ceiling);
        Put("util_solar_mount", 7, -1, 0f, b, ceiling); Put("util_lightning_rod", 5, -1, 0f, b, ceiling);
        Put("util_balcony_cell", 4, 0, 0f, b, ceiling);
        Put("util_pulley", 6, 1.5f, 0f, b, ceiling);

        Coat(first, "BARN_RED", "CREAM", "CREAM", door: "TEAL");
        first = _nextUid;
        var c = Room(0, -6, "wall_shingles", "roof_pyramid");
        Coat(first, "LAKE_BLUE", "WHITE", "CREAM", door: "MUSTARD");
        first = _nextUid;
        var d = Room(6, -6, "wall_metal", "roof_corrugated");
        Coat(first, "OCHRE", "CHARCOAL", "SAGE", door: "CHARCOAL");

        first = _nextUid;
        var e = Room(0, -13, "wall_stone", "roof_gable");
        Coat(first, "", "RANGER_GREEN", door: "BARN_RED");
        Put("fireplace", 1.1f, -13f, 270f, e); Put("lamp_oil", -1.1f, -14.1f, 0f, e);
        first = _nextUid;
        var f = Room(6, -13, "wall_timber", "roof_gable", 90f);
        Coat(first, "", "", door: "TEAL");
        Put("lamp_oil", 5.0f, -12f, 0f, f); Put("bed_wood", 6.9f, -13f, 0f, f);

        // Bewohnt: Ofen, Bett, Tisch und Lampen
        Put("stove_wood", 0.9f, -0.95f, 0f, a); Put("bed_wood", -0.85f, -0.35f, 0f, a); Put("lamp_oil", 1.2f, 1.2f, 0f, a);
        // Kueche: Tisch am Fenster, Zeile neben dem Ofen
        Put("stove_wood", 6.9f, -0.95f, 0f, b); Put("lamp_oil", 5.0f, 1.2f, 0f, b);
        Put("kitchen_counter", 7.1f, 0.4f, 270f, b); Put("table_long", 5.03f, 0f, 90f, b);
        Put("stool", 5.75f, -0.45f, 270f, b); Put("stool", 5.78f, 0.25f, 255f, b); Put("chair_wood", 5.03f, -1.16f, 0f, b);
        Put("vase_flowers", 5.03f, 0.02f, 0f, b); Put("bread_board", 5.02f, -0.42f, 100f, b); Put("fruit_bowl", 5.0f, 0.40f, 0f, b);
        Put("place_setting", 5.28f, 0.22f, 90f, b); Put("place_setting", 4.73f, 0.0f, 270f, b); Put("coffee_set", 5.0f, 0.70f, 60f, b);
        // Stube: Kamin, Schaukelstuhl, Buecher
        Put("fireplace", 1.1f, -6f, 270f, c); Put("rug_long", 0f, -6.1f, 90f, c); Put("rocking_chair", -0.45f, -6.5f, 70f, c);
        Put("bookshelf", -1.23f, -6.95f, 90f, c); Put("dresser", -1.18f, -5.05f, 90f, c); Put("floor_lamp", 0.85f, -7.15f, 0f, c); Put("stool", -0.4f, -5.55f, 100f, c); Put("wash_set", -1.16f, -5.05f, 90f, c);
        Put("cat_basket", 1.12f, -4.94f, 270f, c);
        // Kammer: Bett, Schrank, Schreibtisch am Fenster
        Put("lamp_oil", 6.95f, -7.15f, 0f, d); Put("writing_desk", 6f, -7.1f, 0f, d); Put("chair_wood", 6f, -6.5f, 180f, d);
        Put("wardrobe", 7.1f, -5.9f, 270f, d); Put("bed_wood", 5.05f, -5.65f, 0f, d);

        // Treppenprobe: Podest- und Wendeltreppe von einem Podest auf eine kleine Dachterrasse,
        // daneben eine Falltuer
        void Stairs(string id, int x0, int exit)
        {
            var s = Grid.HeightIndexAbove(GroundMax(x0, 1, exit, 1), 0.1f);
            Put("floor_planks", x0, 1, 0f, s);
            for (var i = 1; i < exit; i++) Put("floor_planks", x0 + i, 1, 0f, s);
            var x1 = x0 + exit;
            Put("floor_planks", x1, 1, 0f, s);
            Put("floor_planks", x1, 2, 0f, s);
            Put("wall_logs", x1 + 0.5f, 2, 270f, s);
            Put("wall_logs", x1 - 0.5f, 2, 90f, s);
            Put("wall_logs", x1, 2.5f, 180f, s);
            Put("roof_cell_flat", x1, 2, 0f, s, ceiling);
            Put("roof_cell_flat", x1, 1, 0f, s, ceiling);
            Put(id, x0, 0.5f, 0f, s);
            if (id == "stair_switch") { Put("door_trap", x1 + 1, 2, 0f, s, ceiling); GD.Print($"[Beispiel] Falltuer bei {Grid.World(2 * (cx + x1 + 1), 2 * (cz + 2), s) + Vector3.Up * ceiling}"); }
        }
        Stairs("stair_switch", 11, 1);
        Stairs("stair_spiral", 15, 2);

        // Haustreppe: vom Podest geradeaus auf die Decke einer kleinen Kammer (2.5 m, begehbar ohne Absatz)
        {
            const int hx = 20;
            var s = Mathf.Max(Grid.HeightIndexAbove(GroundMax(hx, 1, 1, 1), 0.1f), Grid.HeightIndexAbove(GroundMax(hx, -3, 1, 1), 0.1f));
            Put("floor_planks", hx, 1, 0f, s);
            for (var k = -4; k <= -3; k++)
            {
                Put("floor_planks", hx, k, 0f, s);
                Put("wall_planks", hx + 0.5f, k, 270f, s);
                Put("wall_planks", hx - 0.5f, k, 90f, s);
            }
            Put("wall_planks", hx, -4.5f, 0f, s);
            for (var k = -4; k <= -3; k++) Put("roof_cell_flat", hx, k, 0f, s, ceiling);
            Put("stair_house", hx, 0.5f, 0f, s);
            var foot = Grid.World(2 * (cx + hx), 2 * (cz + 1), s);
            GD.Print($"[Beispiel] Haustreppe Antritt {foot.X:0.0},{foot.Y:0.00},{foot.Z:0.0} Decke {foot.Y + ceiling:0.00}");
        }

        // Langhaus mit Anbau: Satteldach Feld fuer Feld, First und Kehlen ergeben sich
        {
            first = _nextUid;
            var plan = new HashSet<(int X, int Z)>();
            for (var px = 12; px <= 17; px++) for (var pz = -11; pz <= -8; pz++) plan.Add((px, pz));
            for (var px = 13; px <= 15; px++) for (var pz = -7; pz <= -6; pz++) plan.Add((px, pz));
            var sh = Grid.HeightIndexAbove(plan.Max(p => GroundMax(p.X, p.Z, 1, 1)), 0.1f);
            foreach (var (px, pz) in plan) Put("floor_planks", px, pz, 0f, sh);
            foreach (var (px, pz) in plan)
                foreach (var (dx, dz, yaw) in new[] { (0, -1, 180f), (-1, 0, 270f), (0, 1, 0f), (1, 0, 90f) })
                {
                    if (plan.Contains((px + dx, pz + dz))) continue;
                    var id = (px, pz, dz) == (14, -6, 1) ? "wall_door_frame" : (px + pz) % 2 == 0 ? "wall_window_large" : "wall_planks";
                    Put(id, px + dx / 2f, pz + dz / 2f, yaw, sh);
                    if (id == "wall_window_large") Put("window_cross", px + dx / 2f, pz + dz / 2f, yaw, sh);
                }
            // Veranda vor dem Anbau: Verandafelder tragen das Dach weiter nach vorn
            var porch = new List<(int X, int Z)>();
            for (var px = 13; px <= 15; px++) for (var pz = -5; pz <= -4; pz++) porch.Add((px, pz));
            if (porch.Max(p => GroundMax(p.X, p.Z, 1, 1)) < Grid.World(0, 0, sh).Y + 0.05f)
            {
                foreach (var (px, pz) in porch) Put("floor_planks", px, pz, 0f, sh);
                for (var px = 13; px <= 15; px++) Put(px == 14 ? "wall_porch" : "wall_porch_rail", px, -3.5f, 0f, sh);
                foreach (var pz in new[] { -5, -4 }) { Put("wall_porch_rail", 12.5f, pz, 270f, sh); Put("wall_porch_rail", 15.5f, pz, 90f, sh); }
            }
            else porch.Clear();
            // Vom Rand nach innen, jedes Feld braucht einen Halt
            foreach (var (px, pz) in plan.OrderBy(p => new[] { p.X - 12, 17 - p.X, p.Z + 11, -8 - p.Z }.Min() is var rim && p.Z > -8 ? 0 : rim)) Put("roof_pitched", px, pz, 0f, sh, ceiling);
            foreach (var (px, pz) in porch) Put("roof_pitched", px, pz, 0f, sh, ceiling);
            Put("door_plank", 14, -5.5f, 0f, sh);
            if (porch.Count > 0) { Put("rocking_chair", 13.2f, -4.6f, 20f, sh); Put("bench_wood", 14.95f, -4.4f, 270f, sh); Put("table_radio", 14.95f, -4.1f, 255f, sh); Put("lamp_oil", 14.95f, -5.1f, 0f, sh); }
            Coat(first, "SAGE", "CREAM", "CREAM", "BARN_RED", "BARN_RED");
            var foot = Grid.World(2 * (cx + 14), 2 * (cz - 6), sh);
            GD.Print($"[Beispiel] Langhaus bei {foot.X:0.0},{foot.Y:0.00},{foot.Z:0.0}");
        }

        // Platz davor (+Z): Weg vom Haus, Zaun mit Tor, Moebel
        for (var k = 3; k <= 9; k++) Put(k % 2 == 0 ? "path_stones" : "path_gravel", 0, k);
        for (var i = 1; i <= 7; i++) Put("path_gravel", i, 6);
        for (var i = -4; i <= 9; i++) Put(i == 0 ? "fence_gate" : "fence_wood", i, 9.5f, 180f);
        for (var k = 3; k <= 9; k++) Put("fence_wood", -4.5f, k, 90f);
        for (var k = 3; k <= 9; k++) Put("fence_wood", 9.5f, k, 270f);
        Put("lamp_post", 1, 8, 0f); Put("lamp_mast", 3, 4, 0f); Put("lamp_mast", 8, 4, 0f); Put("lamp_mast", 8, 8, 0f); Put("lamp_mast", 3, 8, 0f);
        Put("sun_sail", 6, 8, 0f); Put("picnic_table", 6, 8, 0f); Put("vase_flowers", 6, 8, 0f); Put("bench_wood", -2, 4, 0f); Put("raised_bed", -3, 6, 90f); Put("raised_bed", -3, 8, 90f); 
        // Huehnerhof neben dem Garten: Stall und ein Zaun, der die Hennen drin haelt
        Put("chicken_coop", -8, 6, 90f);
        for (var i = -9; i <= -5; i++) { Put("fence_wood", i, 9.5f, 180f); Put(i == -6 ? "fence_gate" : "fence_wood", i, 3.5f, 0f); }
        for (var k = 4; k <= 9; k++) Put("fence_wood", -9.5f, k, 90f);
        Put("wood_stack", -3.5f, 1, 90f); Put("signpost", 1, 10.5f, 0f); Put("flagpole", -1.5f, 8.5f, 0f);
        Put("birdhouse", 9, 6, 270f); Put("mailbox", 1, 9.0f, 270f); Put("planter", 1.5f, 2.5f, 0f); Put("grill_stone", 8.5f, 5.5f, 270f);
        // Feierabend: Rosenbogen ueber dem Weg, Feuerschale vor den Baenken, Regentonne am Hochbeet; neben dem Zaun Bad und Schaukel hinter einer Trockenmauer
        Put("rose_arch", 0, 7.5f, 0f); Put("fire_bowl", 5.5f, 4.2f, 0f); Put("rain_barrel", -3.2f, 4.6f, 90f); Put("bird_bath", 1.8f, 4.4f, 0f); Put("wind_chime", 1.3f, 9.1f, 0f);
        Put("hot_tub", 12.5f, 6f, 270f); Put("swing_bench", 12.5f, 9.2f, 225f);
        for (var i = 11; i <= 15; i++) Put("fence_drystone", i, 3.5f, 0f);
        // Lagerstuecke: Holzplatz und Waescheleine hinter dem Huehnerhof, Sitzstuempfe um die Feuerschale, Tisch mit Laterne und Werkbank am Zaun
        Put("chop_place", -7f, 1.4f, 0f); Put("wash_line", -7f, 11.6f, 0f); Put("camp_table", 12.5f, 12f, 200f); Put("tool_bench", -12f, 6f, 90f);
        Put("log_seat", 4.2f, 3.6f, 0f); Put("log_seat", 4.5f, 5.2f, 0f);

        GD.Print($"[Beispiel] Station bei Zelle {cx},{cz}: {placed} Teile gesetzt, {refused} abgelehnt, Boden Haus {Grid.World(0, 0, a).Y:0.00}, Terrasse {Grid.World(0, 0, b).Y:0.00}");
        return $"{placed} Teile gesetzt, {refused} abgelehnt";
    }
}
