using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;

namespace SmokeSpotters.Debug;

/// <summary>
/// Autoload. Mit <c>-- --selftest</c> laufen die Pruefungen headless durch, Ergebnis als Exit-Code
/// (0 = alles gruen). Ersetzt GdUnit4, bis das Addon eingebunden ist. Aufruf: <c>tools/test/run_tests.sh</c>.
/// </summary>
public partial class SelfTest : Node
{
    private readonly List<string> _failures = new();
    private int _checks;

    public override void _Ready()
    {
        if (CmdArgs.Has("selftest")) Callable.From(Run).CallDeferred();
    }

    private void Run()
    {
        Section("Daten", TestData);
        Section("Tuning", TestTuning);
        Section("Einstellungen", TestSettings);
        Section("Konsole", TestConsole);
        Section("Szenen", TestScenes);

        foreach (var f in _failures) GD.PrintErr("SELFTEST FAIL " + f);
        GD.Print(_failures.Count == 0
            ? $"SELFTEST OK {_checks} Pruefungen"
            : $"SELFTEST FAILED {_failures.Count} von {_checks} Pruefungen");
        GetTree().Quit(_failures.Count == 0 ? 0 : 1);
    }

    private void Section(string name, Action body)
    {
        try
        {
            body();
        }
        catch (Exception e)
        {
            _checks++;
            _failures.Add($"{name}: Ausnahme {e.GetType().Name}: {e.Message}");
        }
    }

    private void Check(bool ok, string what)
    {
        _checks++;
        if (!ok) _failures.Add(what);
    }

    private void TestData()
    {
        var db = GameData.Db;
        Check(db.GameCode == "smsp", "meta.game_code ist 'smsp'");
        Check(db.BuildParts.Parts.Count > 0, "Bauteile geladen");
        Check(db.FurnitureData.Furniture.Count > 0, "Moebel geladen");
        Check(db.Equipment.Tools.Count > 0, "Werkzeuge geladen");
        Check(db.Progression.Quests.Count > 0, "Auftraege geladen");
        Check(db.World.Pois.Count > 0, "POIs geladen");
        Check(db.Tower.Stages.Count > 0, "Turmstufen geladen");

        var known = db.Materials.Materials.Select(m => m.Id).Concat(db.Materials.Food.Select(f => f.Id)).ToHashSet();
        foreach (var p in db.BuildParts.Parts)
            Check(p.Cost.Keys.All(known.Contains), $"Bauteil {p.Id}: alle Kosten-Materialien bekannt");
        foreach (var f in db.FurnitureData.Furniture)
            Check(f.Cost.Keys.All(known.Contains), $"Moebel {f.Id}: alle Kosten-Materialien bekannt");

        var categories = db.BuildParts.Categories.Select(c => c.Id).ToHashSet();
        Check(db.BuildParts.Parts.All(p => categories.Contains(p.Category)), "Jedes Bauteil hat eine bekannte Kategorie");

        var stages = db.Fires.Stages;
        Check(stages.Select(s => s.Stage).SequenceEqual(Enumerable.Range(0, stages.Count)), "Brandstufen laufen lueckenlos ab 0");
        Check(stages.All(s => s.DurationS > 0), "Brandstufen haben eine Dauer > 0");

        var ranks = db.Progression.Ranks;
        Check(ranks.Zip(ranks.Skip(1)).All(p => p.First.TrustMin < p.Second.TrustMin), "Rang-Schwellen steigen");

        var ringSum = db.World.RingFireWeight.Values.Sum();
        Check(Mathf.IsEqualApprox(ringSum, 1f, 0.001f), $"ring_fire_weight summiert auf 1 (ist {ringSum})");
        Check(db.PartById.Count == db.BuildParts.Parts.Count, "Bauteil-Ids sind eindeutig");
    }

    private void TestTuning()
    {
        var t = GameData.Tuning;
        // Jeder Pfad, den der Code liest, muss existieren (sonst faellt es erst im Spiel auf).
        string[] floats =
        {
            "world_collision.tree_radius_m", "world_collision.tree_refresh_move_m", "world_collision.tree_cell_m",
            "world_collision.tree_trunk_radius_m", "world_collision.tree_trunk_height_m", "world_collision.tree_max_shapes",
            "player.walk_speed_mps", "player.sprint_speed_mps", "player.jump_height_m", "player.eye_height_m",
            "player.capsule_radius_m", "player.capsule_height_m", "player.floor_max_angle_deg", "player.fov_deg",
            "player.fov_min_deg", "player.fov_max_deg", "player.mouse_sens_deg_per_px", "player.mouse_sens_min",
            "player.mouse_sens_max", "player.pitch_limit_deg", "player.accel_ground_mps2", "player.accel_air_mps2",
            "player.spawn_ring_radius_m", "player.spawn_height_m", "player.respawn_below_y_m",
            "survival.stamina_max", "survival.stamina_sprint_drain_per_s", "survival.stamina_regen_per_s",
            "net.sync_hz", "net.interp_ms", "net.connect_timeout_s",
        };
        foreach (var path in floats) Check(t.Has(path) && t.F(path) is var _, $"tuning '{path}' vorhanden");
        Check(t.I("net.enet_port") is > 1024 and < 65536, "net.enet_port ist ein freier Port-Bereich");
        Check(t.I("coop.max_players") == 4, "coop.max_players ist 4");
        Check(t.F("player.sprint_speed_mps") > t.F("player.walk_speed_mps"), "Sprinten ist schneller als Gehen");
        Check(!t.Has("gibt.es.nicht"), "Has() meldet fehlende Pfade");

        var threw = false;
        try { t.F("gibt.es.nicht"); }
        catch (KeyNotFoundException) { threw = true; }
        Check(threw, "Fehlender Pfad wirft KeyNotFoundException");

        Check(OS.FindKeycodeFromString(t.S("debug.console_key")) != Key.None, "debug.console_key ist eine gueltige Taste");
        Check(OS.FindKeycodeFromString(t.S("debug.hot_reload_key")) != Key.None, "debug.hot_reload_key ist eine gueltige Taste");
        Check(GameData.Instance.Reload(out _), "Hot-Reload laeuft durch");

        foreach (var path in new[] { "time.real_s_per_game_min", "time.start_hour", "time.sleep_wake_hour", "net.time_sync_interval_s", "debug.max_time_scale" })
            Check(t.Has(path), $"tuning '{path}' vorhanden");
        Check(TimeService.PhaseAt(6f) == "morning", "06:00 ist Morgen");
        Check(TimeService.PhaseAt(13.5f) == "midday", "13:30 ist Mittag");
        Check(TimeService.PhaseAt(20.9f) == "evening", "20:54 ist Abend");
        Check(TimeService.PhaseAt(21f) == "night", "21:00 ist Nacht");
        Check(TimeService.PhaseAt(2f) == "night", "02:00 ist Nacht");
        Check(TimeService.PhaseAt(5.99f) == "night", "05:59 ist noch Nacht");
        for (var i = 0; i < t.Count("time.phases"); i++)
            Check(Tr("PHASE_" + t.S($"time.phases.{i}.id").ToUpperInvariant()) != "PHASE_" + t.S($"time.phases.{i}.id").ToUpperInvariant(),
                $"Phase {t.S($"time.phases.{i}.id")} hat einen uebersetzten Namen");
        var day = GameData.Db.Daylight;
        Check(day.Keys.Count >= 4, "Tageslicht hat Stuetzstellen");
        Check(day.Keys.All(k => k.SunColor.Length == 3 && k.SkyTop.Length == 3 && k.SkyHorizon.Length == 3 && k.FogColor.Length == 3), "Tageslicht-Farben sind RGB");
    }

    private void TestSettings()
    {
        var s = Settings.Instance;
        var t = GameData.Tuning;
        var before = s.GetFloat(Settings.Fov);
        s.Write(Settings.Fov, 999f);
        Check(Mathf.IsEqualApprox(s.GetFloat(Settings.Fov), t.F("player.fov_max_deg")), "FOV wird auf das Maximum geklemmt");
        s.Write(Settings.Fov, before);
        Check(Mathf.IsEqualApprox(s.GetFloat(Settings.Fov), before), "FOV laesst sich zuruecksetzen");
        Check(s.TrySetFromText(Settings.InvertY, "false"), "Einstellung aus Text setzen");
        Check(!s.TrySetFromText("gibt/es_nicht", "1"), "Unbekannte Einstellung wird abgelehnt");

        var file = new ConfigFile();
        Check(file.Load(CmdArgs.Get("settings", Settings.Path)) == Error.Ok, "settings.cfg wurde geschrieben");
        foreach (var action in new[] { InputSetup.MoveForward, InputSetup.Jump, InputSetup.Console, InputSetup.ReloadTuning })
            Check(InputMap.HasAction(action) && InputMap.ActionGetEvents(action).Count > 0, $"Aktion '{action}' ist belegt");
    }

    private void TestConsole()
    {
        var c = DevConsole.Instance;
        Check(c.Execute("help").Contains("tuning"), "help listet Befehle");
        Check(c.Execute("tuning player.walk_speed_mps").Length > 0, "tuning <pfad> gibt einen Wert");
        Check(c.Execute("tuning player").Contains("walk_speed_mps"), "tuning <abschnitt> listet Schluessel");
        Check(c.Execute("gibtsnicht").StartsWith("Unbekannter"), "Unbekannter Befehl wird gemeldet");
        Check(c.Execute("tuning gibt.es.nicht").StartsWith("Fehler"), "Fehler im Befehl wird abgefangen");
        Check(c.Execute("build").Contains(BuildInfo.Build), "build zeigt die Build-Kennung");
    }

    private void TestScenes()
    {
        foreach (var path in new[] { NetSession.MenuScene, NetSession.GameScene, "res://scenes/player/Player.tscn" })
        {
            var scene = GD.Load<PackedScene>(path);
            Check(scene is not null && scene.CanInstantiate(), $"{path} ist ladbar");
        }
    }
}
