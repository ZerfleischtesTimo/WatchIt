using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer die Spielfigur (<see cref="PlayerAvatar"/>): Tuning-Pfade, Spielerfarben, Gang als reine Funktionen.</summary>
public partial class SelfTest
{
    private void TestAvatar()
    {
        var t = GameData.Tuning;
        Check(t.Has("avatar.model") && t.S("avatar.model").Length > 0, "tuning 'avatar.model' vorhanden");
        foreach (var path in new[]
                 {
                     "avatar.stride_m", "avatar.full_swing_mps", "avatar.leg_swing_deg", "avatar.arm_swing_deg", "avatar.speed_smooth_s",
                     "avatar.speed_max_mps", "avatar.idle_breath_hz", "avatar.head_pitch_limit_deg", "avatar.tool_scale", "avatar.tool_item_scale",
                     "avatar.preview_distance_m", "avatar.preview_speed_mps", "avatar.preview_snap_s",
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
        Check(Mathf.IsZeroApprox(PlayerAvatar.HipDrop(0.75f, 0f)) && PlayerAvatar.HipDrop(0.75f, Mathf.DegToRad(t.F("avatar.leg_swing_deg"))) is > 0f and < 0.2f,
            "Die Huefte senkt sich im Schritt um einige Zentimeter");
        var limit = Mathf.DegToRad(t.F("avatar.head_pitch_limit_deg"));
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
