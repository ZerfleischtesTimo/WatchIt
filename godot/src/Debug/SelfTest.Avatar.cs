using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer die Spielfigur (<see cref="PlayerAvatar"/>): Tuning-Pfade, Spielerfarben, Gang als reine Funktionen.</summary>
public partial class SelfTest
{
    private void TestHens(Tuning t)
    {
        foreach (var path in new[] { "count", "scale", "check_s", "far_m", "shift_h", "rain_in", "climb_share", "roam_m", "tries", "step_m", "apart_m", "shy_m", "dodge_m", "give_up_s", "walk_mps", "run_mps",
                     "accel_mps2", "turn_deg_s", "walk_chance", "swing_deg", "stride_m", "peck_deg" })
            Check(t.F($"hens.{path}") > 0f, $"tuning 'hens.{path}' positiv");
        foreach (var path in new[] { "out_h", "ramp_m", "chest_m", "peck_s", "look_s", "voice_gap_s" }) Check(t.FArr($"hens.{path}").Length == 2, $"tuning 'hens.{path}' hat zwei Werte");
        for (var i = 0; i < t.Count("hens.models"); i++) Check(ModelLib.Exists(t.S($"hens.models.{i}")), $"Modell {t.S($"hens.models.{i}")} vorhanden");
        Check(Hens.Outside(t, 12f, 0f, 0f) && !Hens.Outside(t, 23f, 0f, 0f) && !Hens.Outside(t, 3f, 0f, 0f) && !Hens.Outside(t, 12f, 1f, 0f), "Hennen: am Tag draussen, nachts und bei Regen im Stall");
        var first = t.FArr("hens.out_h")[0] + 0.01f;
        Check(Hens.Outside(t, first, 0f, 0f) && !Hens.Outside(t, first, 0f, t.F("hens.shift_h")), "Hennen: eine nach der anderen");
    }

    private void TestCats(GameDb db, Tuning t)
    {
        foreach (var path in new[] { "scale", "check_s", "far_m", "slot_h", "door_side_m", "stroll_share", "stroll_min_m", "basket_share", "roam_m", "tries", "basket_front_m", "half_width_m", "probe_m", "step_m", "door_stop_m", "door_wait_s", "walk_mps", "turn_deg_s", "stride_m", "swing_deg",
                     "hop_s", "hop_m", "hop_leg_deg", "look_m", "look_deg", "breath", "breath_s", "pet_s" })
            Check(t.F($"cats.{path}") > 0f, $"tuning 'cats.{path}' positiv");
        Check(t.FArr("cats.night_h").Length == 2 && t.FArr("cats.chest_m").Length == 2 && t.FArr("cats.voice_gap_s").Length == 2 && t.FArr("cats.door_voice_s").Length == 2 && t.FArr("cats.box_m").Length == 3, "tuning 'cats': Listen haben die richtige Laenge");
        Check(t.Count("cats.names") > 0 && Enumerable.Range(0, t.Count("cats.names")).All(i => t.S($"cats.names.{i}").Length > 0), "Katzen haben Namen");
        for (var i = 0; i < t.Count("cats.models"); i++)
            foreach (var pose in new[] { "", "Sit", "Sleep" }) Check(ModelLib.Exists(t.S($"cats.models.{i}") + pose), $"Modell {t.S($"cats.models.{i}")}{pose} vorhanden");
        for (var i = 0; i < t.Count("cats.places"); i++)
        {
            var p = $"cats.places.{i}";
            Check(db.FurnitureById.ContainsKey(t.S($"{p}.id")) && t.FArr($"{p}.at").Length == 3 && t.FArr($"{p}.from").Length == 2 && t.F($"{p}.yaw_deg") >= 0f && t.S($"{p}.pose") is "sit" or "sleep", $"Katzenplatz {t.S($"{p}.id")}: Moebel, Lage und Haltung stimmen");
        }
        Check(db.FurnitureById["cat_basket"] is { PointM.Length: 3 } basket && basket.Function == Build.FurnitureRules.FunctionCat && Build.FurnitureRules.UseOf(t, basket) == Build.FurnitureUse.None, "Katzenkorb: Schlafplatz da, E bewegt den Korb");
        Check(Cats.Night(t, 23f) && Cats.Night(t, 3f) && !Cats.Night(t, 12f), "Katze: nachts schlaeft sie");
        Check(Cats.SlotAt(t, 2, 10f, 5) == Cats.SlotAt(t, 2, 10f, 5) && Cats.SlotAt(t, 2, 10f + t.F("cats.slot_h"), 5) == Cats.SlotAt(t, 2, 10f, 5) + 1, "Katze: wechselt nach slot_h den Platz");
        var rolls = Enumerable.Range(0, 400).Select(i => Cats.Roll(7, i, 1)).ToList();
        Check(rolls.All(r => r is >= 0f and < 1f) && rolls.Average() is > 0.42f and < 0.58f && rolls.Distinct().Count() > 380 && Cats.Roll(7, 3, 1) == rolls[3], "Katze: Wuerfel gleichmaessig und bei allen gleich");
    }

    private void TestWildlife(Tuning t)
    {
        foreach (var path in new[] { "check_s", "spawn_tries", "seen_spawn_m", "max_slope", "probe_m", "avoid_m", "give_up_s", "debug_wait_s", "debug_distance_m" })
            Check(t.F($"wildlife.{path}") > 0f, $"tuning 'wildlife.{path}' positiv");
        for (var i = 0; i < t.Count("wildlife.kinds"); i++)
        {
            var kind = World.Wildlife.Kind.Load(t, $"wildlife.kinds.{i}");
            Check(World.ModelLib.Exists(kind.Model) && kind.Flee < kind.Notice && kind.Notice < kind.SpawnMin && kind.SpawnMax < kind.Despawn && kind.Walk < kind.Run,
                $"Wildtier {kind.Model}: Modell da, Abstaende und Tempo in der richtigen Reihenfolge");
            Check(World.Ambience.Curve(t, $"{kind.Path}.hours", 12f) is >= 0f and <= 1f, $"Wildtier {kind.Model}: Tageskurve 0..1");
        }
        Check(World.Wildlife.TargetGroups(2, 1f, 0f, 0.5f) == 2 && World.Wildlife.TargetGroups(2, 1f, 1f, 0.5f) == 1 && World.Wildlife.TargetGroups(2, 0f, 0f, 0.5f) == 0, "Wildtiere: weniger bei Regen und zur falschen Stunde");
        Check(World.Wildlife.React(World.Wildlife.Mood.Graze, 30f, 26f, 15f) == World.Wildlife.Mood.Graze && World.Wildlife.React(World.Wildlife.Mood.Graze, 20f, 26f, 15f) == World.Wildlife.Mood.Look
              && World.Wildlife.React(World.Wildlife.Mood.Look, 10f, 26f, 15f) == World.Wildlife.Mood.Flee && World.Wildlife.React(World.Wildlife.Mood.Flee, 20f, 26f, 15f) == World.Wildlife.Mood.Flee, "Wildtiere: aesen, sichern, fluechten");
        Check(World.Wildlife.Step(0f, 0.5f, 1f) is (0f, 1f) && World.Wildlife.Step(Mathf.Pi, 0.5f, 1f).Bend == 0f, "Wildtiere: Lauf beugt nur beim Vorschwingen");
    }

    private void TestAvatar()
    {
        var t = GameData.Tuning;
        Check(t.Has("avatar.model") && t.S("avatar.model").Length > 0, "tuning 'avatar.model' vorhanden");
        foreach (var path in new[]
                 {
                     "avatar.stride_m", "avatar.full_swing_mps", "avatar.leg_swing_deg", "avatar.arm_swing_deg", "avatar.speed_smooth_s",
                     "avatar.speed_max_mps", "avatar.idle_breath_hz", "avatar.head_pitch_limit_deg", "avatar.tool_scale", "avatar.tool_item_scale",
                     "avatar.preview_distance_m", "avatar.preview_speed_mps", "avatar.preview_snap_s", "avatar.knee_rest_deg", "avatar.knee_swing_deg", "avatar.elbow_rest_deg",
                     "avatar.elbow_swing_deg", "avatar.hold_elbow_deg", "avatar.strike_elbow_deg", "avatar.seat_knee_deg", "avatar.seat_arm_deg", "avatar.seat_elbow_deg",
                 })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        foreach (var path in new[]
                 {
                     "avatar.model_yaw_deg", "avatar.torso_twist_deg", "avatar.torso_lean_deg", "avatar.backpack_sway_deg", "avatar.idle_breath_m",
                     "avatar.idle_arm_deg", "avatar.hold_arm_deg", "avatar.hold_swing_factor", "avatar.preview_yaw_deg",
                 })
            Check(t.Has(path) && t.F(path) is var _, $"tuning '{path}' vorhanden");
        Check(t.Has("avatar.tool_rotation_deg") && t.FArr("avatar.tool_rotation_deg").Length == 3, "tuning 'avatar.tool_rotation_deg' hat 3 Werte");
        Check(t.Has("avatar.preview_ray_m") && t.FArr("avatar.preview_ray_m") is { Length: 2 } ray && ray.All(v => v > 0f), "tuning 'avatar.preview_ray_m' hat 2 positive Werte");
        Check(t.F("avatar.leg_swing_deg") < 45f && t.F("avatar.arm_swing_deg") < 60f, "Beine und Arme schwingen nicht ueber die Waagrechte");
        Check(t.F("avatar.head_pitch_limit_deg") <= t.F("player.pitch_limit_deg"), "Der Kopf nickt nicht weiter, als man schauen kann");
        Check(t.F("avatar.speed_max_mps") > t.F("player.sprint_speed_mps"), "Die Tempo-Kappe liegt ueber dem Sprint");
        Check(t.F("avatar.full_swing_mps") <= t.F("player.sprint_speed_mps"), "Beim Sprint ist der Ausschlag voll");

        // Farben: eine je moeglichem Spieler, je 3 Werte 0..1, alle verschieden
        var colors = t.Has("player.avatar_colors") ? t.Count("player.avatar_colors") : 0;
        Check(colors >= t.I("coop.max_players"), "player.avatar_colors hat eine Farbe je Spieler");
        Check(t.I("avatar.preview_color") >= 0 && t.I("avatar.preview_color") < colors, "avatar.preview_color zeigt auf eine Farbe");
        var shirts = Enumerable.Range(0, colors).Select(i => t.FArr($"player.avatar_colors.{i}.shirt")).ToArray();
        for (var i = 0; i < colors; i++)
            Check(shirts[i].Length == 3 && t.FArr($"player.avatar_colors.{i}.accent").Length == 3 &&
                  shirts[i].Concat(t.FArr($"player.avatar_colors.{i}.accent")).All(v => v is >= 0f and <= 1f), $"player.avatar_colors.{i}: Hemd und Halstuch je 3 Werte 0..1");
        Check(shirts.Select(s => string.Join(",", s)).Distinct().Count() == colors, "Jeder Spieler hat eine eigene Hemdfarbe");

        // Reihenfolge der Peer-Ids: der Host (Id 1) ist immer der erste, alle Peers rechnen gleich
        long[] peers = { 1, 904_112_233, 51_234_567, 1_700_000_001 };
        Check(PlayerAvatar.Rank(1, peers) == 0 && PlayerAvatar.Rank(51_234_567, peers) == 1 && PlayerAvatar.Rank(1_700_000_001, peers) == 3, "Farb-Reihenfolge folgt den Peer-Ids");
        Check(peers.Select(p => PlayerAvatar.ColorIndex(PlayerAvatar.Rank(p, peers), 4)).Distinct().Count() == 4, "Vier Spieler bekommen vier Farben");
        Check(PlayerAvatar.ColorIndex(5, 4) == 1 && PlayerAvatar.ColorIndex(0, 0) == 0 && PlayerAvatar.ColorIndex(-1, 4) == 3, "Farbindex laeuft um und bleibt gueltig");

        // Gang als reine Funktion
        var stride = t.F("avatar.stride_m");
        var walk = t.F("player.walk_speed_mps");
        Check(Mathf.IsEqualApprox(PlayerAvatar.AdvancePhase(0f, walk, stride, stride / walk / 2f), Mathf.Pi, 0.001f), "Ein halber Schrittzyklus nach einem halben Schrittweg");
        Check(Mathf.IsZeroApprox(PlayerAvatar.AdvancePhase(1f, 0f, stride, 1f) - 1f), "Im Stehen laeuft der Schritt nicht weiter");
        Check(PlayerAvatar.AdvancePhase(6f, walk, stride, 1f) is >= 0f and < Mathf.Tau, "Die Phase bleibt im Kreis");
        Check(PlayerAvatar.SwingAmount(0f, walk) == 0f && PlayerAvatar.SwingAmount(walk * 3f, walk) == 1f &&
              PlayerAvatar.SwingAmount(walk / 2f, walk) is > 0.4f and < 0.6f, "Der Ausschlag waechst mit dem Tempo von 0 bis 1");
        var (thigh, shin, swing) = (0.3f, 0.45f, Mathf.DegToRad(t.F("avatar.leg_swing_deg")));
        Check(Mathf.IsEqualApprox(PlayerAvatar.LegReach(thigh, shin, 0f, 0f), thigh + shin) && PlayerAvatar.LegReach(thigh, shin, swing, 0f) is > 0.55f and < 0.75f
              && PlayerAvatar.LegReach(thigh, shin, 0f, Mathf.DegToRad(t.F("avatar.knee_swing_deg"))) < thigh + shin, "Bein: gestreckt am laengsten, Schritt und Knie verkuerzen");
        Check(PlayerAvatar.KneeBend(0f, 0.1f, 1f) > 1f && Mathf.IsEqualApprox(PlayerAvatar.KneeBend(Mathf.Pi, 0.1f, 1f), 0.1f), "Knie beugt nur beim Vorschwingen");
        var limit = Mathf.DegToRad(t.F("avatar.head_pitch_limit_deg"));
        TestWildlife(t);
        Check(Mathf.IsEqualApprox(PlayerAvatar.HeadPitch(0.2f, limit), -0.2f) && Mathf.IsEqualApprox(PlayerAvatar.HeadPitch(3f, limit), -limit) &&
              Mathf.IsEqualApprox(PlayerAvatar.HeadPitch(-3f, limit), limit), "Der Kopf folgt dem Blick bis zur Grenze");

        // Modell: sobald es importiert ist, muss es die Gelenk-Knoten und den Griffpunkt haben
        var model = t.S("avatar.model");
        if (!ModelLib.Exists(model))
        {
            GD.Print($"[SelfTest] Avatar: Modell '{model}' noch nicht importiert, Knoten nicht geprueft");
            return;
        }
        var scene = Res.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>();
        foreach (var part in new[] { "Hips", "Torso", "Head", "Hat", "ArmL", "ArmR", "LegL", "LegR", "Backpack", "HandR" })
            Check(scene.FindChild(part, true, false) is Node3D, $"Modell '{model}' hat den Knoten {part}");
        var paints = scene.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
            .SelectMany(m => Enumerable.Range(0, m.Mesh.GetSurfaceCount()).Select(s => m.Mesh.SurfaceGetMaterial(s)?.ResourceName ?? "")).ToHashSet();
        Check(paints.Contains("PAINT_A") && paints.Contains("PAINT_B"), $"Modell '{model}' hat die Anmal-Slots PAINT_A und PAINT_B");
        scene.Free();
    }
}
