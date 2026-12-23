using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.World;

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
        Section("Rucksack", TestInventory);
        Section("Braende", TestFires);
        Section("Streuung", TestScatter);
        Section("Lager", TestCamp);
        Section("Reparatur", TestRepair);
        Section("Lagerkiste", TestStorage);
        Section("Ton", TestAudio);
        Section("Speichern", TestSave);
        Section("Dienst", TestDuty);
        Section("Hunger", TestSurvival);
        Section("Gefahrenstufe", TestDanger);
        Section("Auftraege", TestQuests);
        Section("Einstieg und Funk", TestIntro);
        Section("Werkzeuge", TestTools);
        Section("Sammeln", TestGather);
        Section("Fernglas", TestBinoculars);
        Section("Fotos", TestPhoto);
        Section("Fundstuecke", TestCurios);
        Section("Post", TestMail);
        Section("Feierabend", TestPatio);
        Section("Bestellen", TestOrders);
        Section("Material", TestMaterials);
        Section("Bausystem", TestBuild);
        Section("Freischalten", TestUnlock);
        Section("Turm als Bauteile", TestTowerParts);
        Section("Turmstufen", TestTowerStages);
        Section("Kochen", TestCook);
        Section("Moebel mit Funktion", TestFurnitureUse);
        Section("Spielfigur", TestAvatar);
        Section("Voegel", TestBirds);
        Section("Gras und Laub", TestGrass);
        Section("Wetter", TestWeather);
        Section("HUD", TestHud);
        Section("Admin-Panel", TestAdmin);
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
            "scatter.node_clear_m", "scatter.rock_clear_share", "scatter.build_reach", "tint.chunks.size_m", "tint.chunks.lod_begin_m", "tint.chunks.mid_begin_m", "tint.chunks.lod_margin_m", "tint.chunks.shadow_m", "tint.chunks.shadow_check_s", "wind.dir_deg", "wind.speed", "wind.gust_len_m", "wind.gust_speed", "wind.flutter", "pond.depth_m", "pond.clear_radius_m", "pond.deep_m", "pond.foam_m", "pond.shore_m", "brook.step_m", "brook.alpha_shallow", "brook.alpha_deep", "brook.flow_mps", "brook.rush_mps", "brook.wave_strength", "brook.foam_bank", "brook.roughness", "brook.specular", "brook.chunk_m", "brook.visibility_m", "audio.sources.brook.volume_db", "audio.sources.brook.height_m", "audio.sources.brook.follow_mps", "pond.depth_cell_m", "far_land.hut.yaw_deg", "far_land.hut.clear_m", "far_land.hut.glow", "far_land.hut.streak", "far_land.hut.lamp_y", "far_land.hut.check_s", "pond.ripple_m", "pond.ripple_speed", "pond.ripple_strength", "pond.alpha_shallow", "pond.alpha_deep", "pond.wave_m", "pond.wave_strength", "pond.fresnel_power", "pond.sky_mix", "pond.roughness", "pond.specular", "world_collision.tree_trunk_radius_m", "world_collision.tree_trunk_height_m", "world_collision.tree_max_shapes",
            "interact.range_m", "interact.host_range_slack_m", "interact.notice_s", "interact.node_area_radius_m",
            "interact.node_tower_clear_m", "interact.node_min_spacing_m", "interact.node_trunk_clear_m", "carry.base_capacity",
            "player.walk_speed_mps", "player.sprint_speed_mps", "player.jump_height_m", "player.eye_height_m",
            "player.capsule_radius_m", "player.capsule_height_m", "player.floor_max_angle_deg", "player.step_height_m", "player.step_min_m", "player.fov_deg",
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
        Check(t.B("debug.console_in_release") || !t.B("debug.console_in_release"), "debug.console_in_release ist ein Wahrheitswert");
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
        Check(day.Keys.All(k => k.CloudColor.Length == 3 && k.GlowColor.Length == 3 && k.Glow is >= 0f and <= 1f && k.Mist > 0f && k.RidgeColor.Length == 3 && k.Stars is >= 0f and <= 1f), "Wolken, Bergketten und Sterne je Stuetzstelle gueltig");
        Check(day.Backdrop.Layers.Count >= 2 && day.Backdrop.Segments >= 16, "Hintergrund hat mindestens zwei Bergketten");
        Check(day.Keys.Any(k => Mathf.IsEqualApprox(k.Hour, day.Backdrop.DefaultHour)), "Hintergrund-Grundfarbe zeigt auf eine Stuetzstelle");
        Check(DayLight.LampFactor(day.Lamp, 23f) == 1f && DayLight.LampFactor(day.Lamp, 12f) == 0f && DayLight.LampFactor(day.Lamp, 3f) == 1f, "Lampe brennt nachts und ist mittags aus");
        Check(day.Lamp.Position.Length == 3 && day.Lamp.Color.Length == 3 && day.Clouds.DriftPerHour.Length == 2, "Lampe und Wolkendrift vollstaendig");
        Check(day.Fireflies.Amount > 0 && day.Fireflies.Center.Length == 3 && day.Fireflies.BoxHalfM.Length == 3 && day.Fireflies.Color.Length == 3, "Gluehwuermchen vollstaendig");
        Check(day.UnlitNightTint.Length == 3, "Nachtfaerbung fuer Rauch vorhanden");
    }

    private void TestCamp()
    {
        var t = GameData.Tuning;
        Check(t.FArr("camp.fire_position_xz").Length == 2 && t.FArr("camp.light_color").Length == 3, "Lagerfeuer hat Lage und Lichtfarbe");
        Check(ModelLib.Exists(t.S("camp.fire_model")) && ModelLib.Exists(t.S("camp.seat_model")), "Lagerfeuer und Sitzstamm haben Modelle");
        Check(Enumerable.Range(0, t.Count("camp.props")).All(i => ModelLib.Exists(t.S($"camp.props.{i}.model")) && t.FArr($"camp.props.{i}.offset_xz").Length == 2 && t.F($"camp.props.{i}.yaw_deg") >= 0f), "Kochstelle: jedes Teil hat Modell, Versatz und Drehung");
        Check(ModelLib.Exists(t.S("camp.tent.model")) && t.FArr("camp.tent.position_xz").Length == 2 && t.F("camp.tent.yaw_deg") >= 0f && t.Count("camp.tent.solid") > 3 && Enumerable.Range(0, t.Count("camp.tent.solid")).All(i => t.FArr($"camp.tent.solid.{i}").Length == 7),
            "Zelt hat Modell, Lage und Kollision");
        Check(t.FArr("camp.tent.light.at").Length == 3 && t.FArr("camp.tent.light.color").Length == 3 && t.F("camp.tent.light.energy") > 0f && t.F("camp.tent.light.range_m") > 0f && t.F("camp.tent.light.attenuation") > 0f &&
              t.Count("camp.tent.glow.cloth") > 0 && t.FArr("camp.tent.glow.color").Length == 3 && t.F("camp.tent.glow.energy") >= 0f, "Laterne und Glut des Zelttuchs plausibel");
        Check(t.Count("camp.gear") > 0 && Enumerable.Range(0, t.Count("camp.gear")).All(i => ModelLib.Exists(t.S($"camp.gear.{i}.model")) && t.FArr($"camp.gear.{i}.position_xz").Length == 2 && t.F($"camp.gear.{i}.yaw_deg") >= 0f &&
              Enumerable.Range(0, t.Count($"camp.gear.{i}.solid")).All(k => t.FArr($"camp.gear.{i}.solid.{k}").Length is 6 or 7) &&
              (!t.Has($"camp.gear.{i}.light") || t.FArr($"camp.gear.{i}.light.at").Length == 3 && t.FArr($"camp.gear.{i}.light.color").Length == 3 && t.F($"camp.gear.{i}.light.energy") > 0f && t.F($"camp.gear.{i}.light.range_m") > 0f && t.F($"camp.gear.{i}.light.attenuation") > 0f)),
            "Lagerstuecke haben Modell, Lage, Kollision und Licht");
        Check(ResourceLoader.Exists(t.S("camp.ground.texture")) && t.FArr("camp.ground.tint").Length == 3 && t.F("camp.ground.alpha") is > 0f and <= 1f && t.F("camp.ground.height_m") > 0f && Enumerable.Range(0, t.Count("camp.ground.spots")).All(i => t.FArr($"camp.ground.spots.{i}").Length == 5), "Erdflecken am Lager plausibel");
        Check(t.I("render.ground_layer") is > 1 and <= 20 && t.I("render.ground_layer") != t.I("render.bulk_layer") && t.I("render.ground_layer") != t.I("render.shelter_layer"), "Render-Ebene fuers Gelaende gueltig");
        Check(t.Count("tint.low_growth") > 0 && t.S("tint.low_growth.0") != "", "Niedriger Bewuchs weicht den Freiflaechen");
        var cot = new Vector2(t.FArr("sleep.start_cot_position_xz")[0] - t.FArr("camp.tent.position_xz")[0], t.FArr("sleep.start_cot_position_xz")[1] - t.FArr("camp.tent.position_xz")[1]);
        Check(cot.Length() < 1f && Mathf.IsEqualApprox(t.F("sleep.start_cot_yaw_deg"), t.F("camp.tent.yaw_deg")), "Feldbett steht im Zelt");
        Check(t.Count("camp.seats") > 0 && Enumerable.Range(0, t.Count("camp.seats")).All(i => t.FArr($"camp.seats.{i}").Length == 3), "Sitzstaemme haben Lage und Drehung");
        Check(t.I("render.shelter_layer") is > 1 and <= 20 && t.I("render.shelter_layer") != t.I("render.bulk_layer"), "Render-Ebene fuer Gebautes gueltig");
        Check(t.I("render.bulk_layer") is > 1 and <= 20, "Render-Ebene fuer Wald und Streuung gueltig (nicht die Standard-Ebene 1)");
        Check(t.F("camp.light_energy") > 0f && t.F("camp.light_range_m") > 0f && t.F("camp.light_attenuation") > 0f && t.F("camp.light_height_m") > 0f && t.F("camp.flicker_share") is >= 0f and < 1f && t.F("camp.flicker_speed") > 0f, "Lagerfeuer-Licht plausibel");
        Check(t.Count("camp.flame_tongues") > 0 && Enumerable.Range(0, t.Count("camp.flame_tongues")).All(i => t.FArr($"camp.flame_tongues.{i}") is { Length: 5 } f && f[2] > 0f && f[3] > 0f) && t.I("camp.flame_sides") >= 3, "Flammenzungen haben Lage, Hoehe, Radius, Phase");
        Check(t.FArr("camp.flame_color_core").Length == 3 && t.FArr("camp.flame_color_mid").Length == 3 && t.FArr("camp.flame_color_tip").Length == 3 && t.F("camp.flame_energy") > 0f && t.F("camp.flame_sway_m") >= 0f && t.F("camp.flame_speed") > 0f && t.F("camp.flame_stretch") is >= 0f and < 1f && t.F("camp.flame_height_m") >= 0f, "Flammen plausibel");
        Check(t.I("camp.spark_amount") > 0 && t.F("camp.spark_lifetime_s") > 0f && t.F("camp.spark_size_m") > 0f && t.F("camp.spark_speed") > 0f && t.F("camp.spark_near_m") > 0f, "Funken plausibel");
    }

    private void TestSave()
    {
        var t = GameData.Tuning;
        Check(t.S("save.slot").Length > 0 && t.F("save.autosave_interval_s") >= 30f, "Spielstand-Platz und Autosave-Abstand gesetzt");
        var data = new Save.SaveData
        {
            GameCode = GameData.Db.GameCode, Build = BuildInfo.Build,
            World = new Save.WorldSave { Day = 3, Hour = 14.5f },
            Progress = new Save.ProgressSave { Trust = 12, Credits = 84, BestRank = 1 },
            Nodes = new Save.NodesSave { Count = 78, Depleted = { [5] = 2, [70] = 3 } },
        };
        data.Fires.Active.Add(new Save.FireSave { Id = 4, Pos = new[] { 100f, 20f, -300f }, AgeMin = 95f, Stage = 1, Marked = true });
        data.Players["Ranger"] = new Save.PlayerSave { Pos = new[] { 1f, 32f, 2f }, YawDeg = 90f, Inventory = { ["wood"] = 7 } };
        data.Tower.Repaired.Add("stair_2");
        var back = Save.SaveService.RoundTrip(data);
        Check(back is not null && Save.SaveService.Check(back).Length == 0, "Spielstand uebersteht Schreiben und Lesen");
        Check(back!.World.Day == 3 && Mathf.IsEqualApprox(back.World.Hour, 14.5f) && back.Progress.Credits == 84 && back.Progress.BestRank == 1, "Zeit und Fortschritt bleiben erhalten");
        Check(back.Nodes.Depleted.Count == 2 && back.Nodes.Depleted[70] == 3 && back.Fires.Active.Single().Marked && back.Fires.Active[0].Pos[2] == -300f, "Sammelstellen und Braende bleiben erhalten");
        Check(back.Players["Ranger"].Inventory["wood"] == 7 && back.Tower.Repaired.Single() == "stair_2", "Spieler und Turm bleiben erhalten");
        data.GameCode = "anderes";
        Check(Save.SaveService.Check(data).Length > 0, "Fremder Spielstand wird abgelehnt");
        data.GameCode = GameData.Db.GameCode;
        data.SaveVersion = Save.SaveData.CurrentVersion + 1;
        Check(Save.SaveService.Check(data).Length > 0, "Spielstand mit anderer Version wird abgelehnt");
    }

    private void TestAudio()
    {
        var t = GameData.Tuning;
        var d = GameData.Db.Daylight;
        string[] floats =
        {
            "audio.ambience.fade_s", "audio.ambience.silent_db",
            "audio.ambience.wind.volume_db", "audio.ambience.wind.height_gain_db", "audio.ambience.wind.height_full_m",
            "audio.ambience.birds.volume_db", "audio.ambience.birds.from_sunrise_offset_h", "audio.ambience.birds.to_sunset_offset_h", "audio.ambience.birds.blend_h",
            "audio.ambience.crickets.volume_db", "audio.ambience.crickets.from_sunset_offset_h", "audio.ambience.crickets.to_sunrise_offset_h", "audio.ambience.crickets.blend_h",
            "audio.ambience.owl.volume_db", "audio.ambience.owl.min_gap_s", "audio.ambience.owl.max_gap_s", "audio.ambience.owl.distance_m",
            "audio.ambience.owl.min_night", "audio.ambience.owl.pitch_jitter",
            "audio.sources.campfire.volume_db", "audio.sources.campfire.unit_size_m", "audio.sources.campfire.max_distance_m", "audio.sources.campfire.height_m",
            "audio.sources.lamp.volume_db", "audio.sources.lamp.unit_size_m", "audio.sources.lamp.max_distance_m",
            "audio.sources.radio.volume_db", "audio.sources.radio.unit_size_m", "audio.sources.radio.max_distance_m", "audio.sources.radio.height_m",
            "audio.steps.volume_db", "audio.steps.volume_jitter_db", "audio.steps.pitch_jitter", "audio.steps.walk_distance_m",
            "audio.steps.sprint_distance_m", "audio.steps.sprint_speed_share", "audio.steps.wood_above_ground_m", "audio.steps.teleport_m",
            "audio.ui.notice_delay_s", "audio.ui.notice_quiet_s", "audio.ui.wake_window_h",
            "audio.ui.gather.volume_db", "audio.ui.mark.volume_db", "audio.ui.notice.volume_db", "audio.ui.wake.volume_db",
        };
        foreach (var path in floats) Check(t.Has(path) && t.F(path) is var _, $"tuning '{path}' vorhanden");

        var buses = Enumerable.Range(0, t.Count("audio.buses")).Select(i => t.S($"audio.buses.{i}.name")).ToList();
        Check(buses.Count > 0 && Enumerable.Range(0, buses.Count).All(i => t.F($"audio.buses.{i}.volume_db") <= 6f), "Audio-Busse haben Namen und Pegel");
        foreach (var path in new[] { "audio.ambience.bus", "audio.sources.bus", "audio.steps.bus", "audio.ui.bus" })
            Check(buses.Contains(t.S(path)), $"tuning '{path}' nennt einen Bus aus audio.buses");
        Audio.AudioService.EnsureBuses();
        Check(buses.All(b => AudioServer.GetBusIndex(b) > 0), "Audio-Busse sind angelegt");
        Audio.AudioService.EnsureBuses();
        Check(AudioServer.BusCount == buses.Count + 1, "Audio-Busse werden nicht doppelt angelegt");

        foreach (var file in Audio.AudioService.AllPaths(t)) Check(ResourceLoader.Exists(file), $"Audiodatei vorhanden: {file}");
        Check(t.Count("audio.steps.grass") > 1 && t.Count("audio.steps.wood") > 1, "Schritte haben je Boden mehrere Varianten");
        Check(t.F("audio.steps.walk_distance_m") > 0f && t.F("audio.steps.sprint_distance_m") >= t.F("audio.steps.walk_distance_m")
              && t.F("audio.steps.teleport_m") > t.F("audio.steps.sprint_distance_m"), "Schrittabstaende plausibel");
        Check(t.F("audio.ambience.fade_s") > 0f && t.F("audio.ambience.silent_db") < 0f
              && t.F("audio.ambience.owl.min_gap_s") > 0f && t.F("audio.ambience.owl.max_gap_s") >= t.F("audio.ambience.owl.min_gap_s"), "Ambiente: Blendzeit und Eulen-Abstand plausibel");
        foreach (var src in new[] { "campfire", "lamp", "radio", "brook" })
            Check(t.F($"audio.sources.{src}.unit_size_m") > 0f && t.F($"audio.sources.{src}.max_distance_m") > t.F($"audio.sources.{src}.unit_size_m"), $"3D-Quelle {src}: Reichweite plausibel");

        float Birds(float h) => Audio.AudioService.Window(h, d.SunriseHour + t.F("audio.ambience.birds.from_sunrise_offset_h"),
            d.SunsetHour + t.F("audio.ambience.birds.to_sunset_offset_h"), t.F("audio.ambience.birds.blend_h"));
        float Crickets(float h) => Audio.AudioService.Window(h, d.SunsetHour + t.F("audio.ambience.crickets.from_sunset_offset_h"),
            d.SunriseHour + t.F("audio.ambience.crickets.to_sunrise_offset_h"), t.F("audio.ambience.crickets.blend_h"));
        Check(Birds(12f) == 1f && Birds(0f) == 0f && Birds(23.9f) == 0f, "Voegel: mittags voll, nachts still");
        Check(Crickets(0f) == 1f && Crickets(23.9f) == 1f && Crickets(12f) == 0f, "Grillen: nachts voll (auch ueber Mitternacht), mittags still");
        Check(Enumerable.Range(0, 240).All(i => Birds(i / 10f) is >= 0f and <= 1f && Crickets(i / 10f) is >= 0f and <= 1f), "Tag/Nacht-Fenster bleiben in 0..1");
        Check(Enumerable.Range(0, 240).All(i => Mathf.Abs(Birds(i / 10f) - Birds((i + 1) / 10f)) < 0.2f), "Voegel blenden ohne Sprung");
        Check(Mathf.IsEqualApprox(Audio.AudioService.Window(6f, 6f, 20f, 2f), 0.5f) && Mathf.IsEqualApprox(Audio.AudioService.Window(20f, 6f, 20f, 2f), 0.5f), "Fenster: an der Grenze halb");
    }

    private void TestScatter()
    {
        TestLand();
        var t = GameData.Tuning;
        Check(t.I("scatter.seed") > 0 && t.I("scatter.attempts_per_item") > 0 && t.F("scatter.core_half_m") > t.F("scatter.far_inset_m"), "Streuung hat Startwert und Kerngroesse");
        Check(ResourceLoader.Exists(t.S("scatter.splat")), "Splat-Karte der Streuung vorhanden");
        var clearings = Enumerable.Range(0, t.Count("scatter.clearings")).Select(i => t.FArr($"scatter.clearings.{i}")).ToArray();
        Check(clearings.All(c => c.Length == 3 && c[2] > 0f), "Freigehaltene Kreise haben x, z, Radius");
        var campXz = t.FArr("camp.fire_position_xz");
        Check(Scatter.InClearing(clearings, campXz[0], campXz[1]) && !Scatter.InClearing(clearings, 200f, 200f), "Lagerfeuer liegt in einem freigehaltenen Kreis");
        Check(t.F("scatter.road_max") < 1f && t.F("scatter.rock_max") < 1f && t.F("scatter.tower_clear_m") > 0f && t.F("scatter.sink_m") >= 0f && t.F("scatter.rock_clear_share") is > 0.5f and <= 1.2f && t.F("scatter.visibility_margin_m") > 0f, "Streuung: Grenzwerte plausibel");
        for (var i = 0; i < t.Count("scatter.layers"); i++)
        {
            var p = $"scatter.layers.{i}";
            var id = t.S($"{p}.id");
            Check(t.Count($"{p}.models") > 0 && t.I($"{p}.count") > 0, $"Streuschicht {id} hat Modelle und Anzahl");
            Check(t.F($"{p}.inner_m") < t.F($"{p}.outer_m") && t.F($"{p}.min_scale") <= t.F($"{p}.max_scale") && t.F($"{p}.chunk_m") > 0f && t.F($"{p}.inward_bias") > 0f, $"Streuschicht {id}: Bereich und Massstab plausibel");
            Check(new[] { "meadow", "forest", "edge", "any", "far" }.Contains(t.S($"{p}.ground")), $"Streuschicht {id}: Bodenart bekannt");
            Check(t.F($"{p}.trunk_clear_m") >= 0f && t.F($"{p}.visibility_m") >= 0f && (t.B($"{p}.cast_shadow") || true), $"Streuschicht {id}: Abstaende gelesen");
            if (t.Has($"{p}.foot_m")) Check(t.F($"{p}.foot_m") is > 0f and < 2f, $"Streuschicht {id}: Grundflaeche plausibel");
            for (var m = 0; m < t.Count($"{p}.models"); m++)
                Check(ResourceLoader.Exists($"res://assets/models/{t.S($"{p}.models.{m}")}.glb"), $"Streuschicht {id}: Modell {t.S($"{p}.models.{m}")} vorhanden");
        }
        Check(Scatter.GroundFits("meadow", new Color(1, 0, 0, 0), 0.2f, 0.4f) && !Scatter.GroundFits("meadow", new Color(1, 0.5f, 0, 0), 0.2f, 0.4f), "Streuung meidet den Weg");
        Check(Scatter.GroundFits("forest", new Color(0, 0, 1, 0), 0.2f, 0.4f) && !Scatter.GroundFits("forest", new Color(1, 0, 0, 0), 0.2f, 0.4f), "Streuung trennt Wald und Wiese");
    }

    private void TestInventory()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        Check(t.I("interact.node_seed") > 0 && t.I("interact.node_place_attempts") > 0, "Sammelstellen haben Startwert und Versuche");
        var placed = ResourceNodes.PlacedTypes(db).ToList();
        Check(placed.Count >= 3, $"Mindestens 3 Sammelstellen-Typen ohne Werkzeug ({placed.Count})");
        foreach (var def in placed)
        {
            Check(t.Has($"interact.node_placeholder.{def.Id}.size") && t.FArr($"interact.node_placeholder.{def.Id}.size").Length == 3 &&
                  t.FArr($"interact.node_placeholder.{def.Id}.color").Length == 3, $"Sammelstelle {def.Id} hat einen Platzhalter");
            Check(ModelLib.Exists(t.S($"interact.node_placeholder.{def.Id}.model")), $"Sammelstelle {def.Id} hat ein Modell");
            var key = $"WORLD_{def.Id}".ToUpperInvariant();
            Check(Tr(key) != key, $"Sammelstelle {def.Id} hat einen uebersetzten Namen");
            Check(def.Yield.Length == 2 && def.Yield[0] >= 1 && def.Yield[0] <= def.Yield[1], $"Sammelstelle {def.Id}: Ertrag ist ein Bereich");
            Check(Tr(Inventory.Info(db, def.Material).NameKey) != Inventory.Info(db, def.Material).NameKey, $"Material {def.Material} hat einen uebersetzten Namen");
        }
        foreach (var key in new[] { "HUD_PROMPT", "HUD_BACKPACK", "HUD_GAINED", "HUD_INV_FULL", "HUD_TOO_FAR" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        foreach (var key in new[] { "BED_SLEEP", "BED_WAKE", "HUD_SLEEP_TOO_EARLY", "HUD_SLEEPERS", "HUD_SLEEPING", "FURNITURE_BED_COT" })
            Check(Tr(key) != key, $"Text {key} vorhanden");
        float from = t.F("time.sleep_allowed_from_hour"), wake = t.F("time.sleep_wake_hour");
        Check(t.F("time.sleep_time_scale") > 1f && t.F("sleep.start_cot_height_m") > 0f && t.F("sleep.start_cot_yaw_deg") is var _, "Schlaf-Werte vorhanden");
        Check(t.FArr("sleep.start_cot_position_xz").Length == 2 && t.FArr("sleep.start_cot_color").Length == 3, "Feldbett hat Lage und Farbe");
        Check(ModelLib.Exists(t.S("sleep.start_cot_model")), "Feldbett hat ein Modell");
        Check(db.FurnitureById.ContainsKey("bed_cot"), "Moebel bed_cot vorhanden");
        Check(SleepService.CanSleepAt(from, from, wake) && SleepService.CanSleepAt(23.5f, from, wake) && SleepService.CanSleepAt(wake - 0.5f, from, wake),
            "Schlafen geht abends und nachts");
        Check(!SleepService.CanSleepAt(wake, from, wake) && !SleepService.CanSleepAt(12f, from, wake) && !SleepService.CanSleepAt(from - 0.1f, from, wake),
            "Schlafen geht tagsueber nicht");

        var inv = new Inventory();
        var wood = db.MaterialById["wood"];
        var stone = db.MaterialById["stone"];
        var capacity = 10f;
        Check(inv.Add(db, "wood", 4, capacity) == 4 && inv.Count("wood") == 4, "Rucksack nimmt Material an");
        Check(Mathf.IsEqualApprox(inv.Weight(db), 4 * wood.Weight), "Rucksack rechnet das Gewicht");
        var room = (int)((capacity - inv.Weight(db)) / stone.Weight);
        Check(inv.Add(db, "stone", 99, capacity) == room, $"Rucksack nimmt nur an, was das Traggewicht zulaesst ({room})");
        Check(inv.Weight(db) <= capacity, "Rucksack bleibt unter dem Traggewicht");
        Check(new Inventory().Add(db, "wood", wood.Stack + 5, float.MaxValue) == wood.Stack, "Stapelgroesse begrenzt");
        Check(!inv.Remove("wood", 5) && inv.Remove("wood", 4) && inv.Count("wood") == 0, "Entnehmen nur mit genug Bestand");
        Check(inv.Add(db, "berries", 2, capacity + 2) == 2, "Nahrung passt auch in den Rucksack");
        Check(!Inventory.IsKnown(db, "gibtsnicht"), "Unbekannter Gegenstand wird erkannt");
    }

    private void TestFires()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        foreach (var path in new[]
                 {
                     "fire.min_distance_m", "fire.min_tower_distance_m", "fire.mark_cone_deg", "fire.extinguish_after_report_s",
                     "fire.min_spawn_gap_s", "fire.night_growth_mult", "fire.tutorial_fire_hour", "fire.coop_rate_per_extra_player",
                     "patrol.full_from_hour", "patrol.full_to_hour", "patrol.fade_to_hour", "patrol.detect_delay_s",
                     "report.reward_base_credits", "report.trust_base", "report.accuracy_without_firefinder",
                     "report.far_accuracy_without_firefinder", "report.report_time_s_without_firefinder",
                     "coop.fire_rate_bonus_per_extra_player",
                 })
            Check(t.Has(path) && t.F(path) is var _, $"tuning '{path}' vorhanden");
        foreach (var path in new[]
                 {
                     "fire.risk_default", "fire.max_concurrent", "fire.no_fire_before_day", "fire.tutorial_fire_day", "economy.credits_start",
                     "penalties.wildfire.trust_loss", "penalties.wildfire.extra_fire_trust_loss", "penalties.wildfire.max_per_day",
                     "penalties.guardrails.min_trust",
                 })
            Check(t.Has(path) && t.I(path) is var _, $"tuning '{path}' vorhanden");
        Check(t.FArr("report.field_radio_position_xz").Length == 2 && t.FArr("report.field_radio_size_m").Length == 3 &&
              t.FArr("report.field_radio_color").Length == 3, "Feldfunkgeraet hat Lage, Groesse und Farbe");
        Check(ModelLib.Exists(t.S("report.field_radio_model")), "Feldfunkgeraet hat ein Modell");
        Check(t.FArr("fire.risk_mult").Length == 5 && t.FArr("report.stage_factor").Length == db.Fires.Stages.Count, "Gefahrenstufen und Meldewerte vollstaendig");
        foreach (var key in new[] { "HUD_STATUS", "HUD_MARKED", "HUD_MARK_NONE", "HUD_REPORT_NONE", "HUD_REPORT_DONE", "HUD_WILDFIRE", "HUD_PATROL", "HUD_FIRE_OUT", "HUD_REPORT_FIRE", "HUD_REPORT_FIRE_FINDER" })
            Check(Tr(key) != key, $"Text {key} vorhanden");
        foreach (var s in db.World.Sectors) Check(Tr($"WORLD_{s.Id}") != $"WORLD_{s.Id}", $"Sektor {s.Id} hat einen Namen");
        foreach (var r in db.Progression.Ranks)
            Check(Tr($"PROGRESSION_{r.Id}".ToUpperInvariant()) != $"PROGRESSION_{r.Id}".ToUpperInvariant(), $"Rang {r.Id} hat einen Namen");
        foreach (var phase in new[] { "morning", "midday", "afternoon", "evening", "night" })
            Check(FireRules.SpawnRatePerHour(t, phase, 3, 1) > 0f, $"Brandrate fuer Phase {phase}");

        var solo = FireRules.SpawnRatePerHour(t, "afternoon", 3, 1);
        Check(Mathf.IsEqualApprox(FireRules.SpawnRatePerHour(t, "afternoon", 3, 3), solo * (1f + 2f * t.F("fire.coop_rate_per_extra_player"))), "Brandrate steigt pro Zusatzspieler");
        Check(FireRules.SpawnRatePerHour(t, "afternoon", 5, 1) > solo && FireRules.SpawnRatePerHour(t, "afternoon", 1, 1) < solo, "Gefahrenstufe skaliert die Brandrate");
        Check(FireRules.PatrolCoverage(t, 8f) == 1f && FireRules.PatrolCoverage(t, 15f) == 0f && FireRules.PatrolCoverage(t, 3f) == 0f, "Patrouille deckt nur den Morgen");
        Check(FireRules.PatrolCoverage(t, 13f) is > 0f and < 1f, "Patrouille laeuft am Mittag aus");

        var stages = db.Fires.Stages;
        var total = stages.Sum(s => s.DurationS);
        Check(FireRules.StageAt(stages, 0f) == 0 && FireRules.StageAt(stages, stages[0].DurationS + 1f) == 1, "Brand waechst nach Alter");
        Check(FireRules.StageAt(stages, total - 1f) == stages.Count - 1 && FireRules.StageAt(stages, total) == FireRules.BurnedOut, "Nach der letzten Stufe ist es ein Waldbrand");
        Check(Mathf.IsEqualApprox(FireRules.StageEnd(stages, stages.Count - 1), total), "Stufen-Ende summiert die Dauern");

        Check(FireRules.RingAt(db, 100f) == "near" && FireRules.RingAt(db, 900f) == "mid" && FireRules.RingAt(db, 2000f) == "far" && FireRules.RingAt(db, 99999f) == "far", "Ring nach Distanz");
        Check(FireRules.SectorAt(db, 0f).Id == "N" && FireRules.SectorAt(db, 350f).Id == "N" && FireRules.SectorAt(db, 45f).Id == "NE" && FireRules.SectorAt(db, 180f).Id == "S", "Sektor nach Peilung");
        Check(Mathf.IsEqualApprox(FireRules.BearingDeg(Vector3.Zero, new Vector3(0, 0, -10)), 0f) &&
              Mathf.IsEqualApprox(FireRules.BearingDeg(Vector3.Zero, new Vector3(10, 0, 0)), 90f) &&
              Mathf.IsEqualApprox(FireRules.BearingDeg(Vector3.Zero, new Vector3(0, 0, 10)), 180f), "Peilung: Nord ist -Z, Ost ist +X");
        Check(FireRules.Direction(90f).IsEqualApprox(Vector3.Right) && Mathf.IsEqualApprox(FireRules.AngleDiffDeg(350f, 10f), 20f), "Richtung und Winkeldifferenz");

        var (cr, v) = FireRules.Reward(t, 0, "near", 1);
        Check(cr == 24 && v == 2, $"Meldung Stufe 0 solo: 24 CR, 2 V (ist {cr}/{v})");
        Check(FireRules.Reward(t, 0, "near", 2).Trust < v && FireRules.Reward(t, 0, "near", 2).Credits == cr, "Coop: weniger Vertrauen, gleiche Gutschriften");
        Check(FireRules.Reward(t, 3, "near", 1).Credits < cr && FireRules.Reward(t, 0, "far", 1).Credits < cr, "Spaete und ferne Meldungen sind weniger wert");
        Check(FireRules.Reward(t, 3, "far", 4).Trust >= 1, "Jede Meldung gibt mindestens 1 Vertrauen");
        Check(FireRules.Reward(t, 0, "near", 1, true).Credits > cr && FireRules.Reward(t, 0, "far", 1, true).Credits > FireRules.Reward(t, 0, "far", 1).Credits,
            "Feuerpeiler: genaue Peilung bringt mehr, auch fuer ferne Braende");
        Check(FireRules.ReportHoldS(t, true) < FireRules.ReportHoldS(t, false), "Feuerpeiler: Meldung geht schneller");
        Check(GameData.Db.FurnitureById.Values.Any(f => f.Tags.Contains(t.S("report.firefinder_tag"))), "Es gibt ein Moebel mit dem Feuerpeiler-Tag");

        Check(EconomyService.RankFor(db, 0).Rank == 0 && EconomyService.RankFor(db, db.Progression.Ranks[1].TrustMin).Rank == 1, "Rang folgt dem Vertrauen");
        Check(EconomyService.RankFor(db, 0, bestRank: 2).Rank == 2, "Rang sinkt nie");
    }

    private void TestRepair()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        Check(t.Has("repair.hold_time_s") && t.F("repair.hold_time_s") >= 0f, "tuning 'repair.hold_time_s' vorhanden");
        Check(ModelLib.Exists(t.S("repair.restored_model")), "Ausgebautes Turmmodell fuer die Reparatur vorhanden");
        foreach (var key in new[] { "HUD_REPAIR_PROMPT", "HUD_REPAIR_MISSING", "HUD_REPAIR_LOCKED", "HUD_REPAIR_DONE", "HUD_TOWER_GOAL", "HUD_TOWER_STAGE" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        // Kosten: Bauteilkosten, beim Flicken mal Anteil und aufgerundet
        var share = Build.TowerRules.RepairShare(db);
        Check(share is > 0f and <= 1f, $"tower.ruin_start.repair_cost_share liegt in (0, 1] (ist {share})");
        var stair = Build.TowerRules.Cost(db.PartById["core_stair_flight"].Cost, Build.TowerRules.ModeRepair, share);
        Check(stair.Count == 1 && stair.GetValueOrDefault("wood") == 4, "Treppenlauf reparieren kostet 4 Holz");
        var odd = new Dictionary<string, int> { ["wood"] = 3, ["scrap"] = 1 };
        var half = Build.TowerRules.Cost(odd, Build.TowerRules.ModeRepair, 0.5f);
        Check(half["wood"] == 2 && half["scrap"] == 1, "Reparaturkosten werden aufgerundet (1.5 -> 2, 0.5 -> 1)");
        var full = Build.TowerRules.Cost(odd, Build.TowerRules.ModeBuild, 0.5f, 2);
        Check(full["wood"] == 6 && full["scrap"] == 2, "Neu setzen kostet voll, mal Stueckzahl");
        Check(Build.TowerRules.Cost(new Dictionary<string, int> { ["wood"] = 10 }, Build.TowerRules.ModeRepair, 0.3f)["wood"] == 3,
            "Rundungsreste zaehlen nicht als angebrochenes Stueck");
        Check(Build.TowerRules.CanAfford(odd, id => id == "wood" ? 3 : 1) && !Build.TowerRules.CanAfford(odd, id => id == "wood" ? 3 : 0),
            "Bezahlbar nur mit jedem Material in voller Menge");

        // Jede Stelle: gueltiges Bauteil, Knoten in den Modellen, Voraussetzungen, Text, Quader
        var spots = Build.TowerRules.Spots(t);
        var ids = spots.Select(s => s.Id).ToHashSet();
        Check(spots.Count >= 2 && ids.Count == spots.Count, "Reparaturstellen vorhanden, Ids eindeutig");
        Check(ids.Contains("stair_2") && ids.Contains("stair_3"), "Beide kaputten Treppenlaeufe sind Reparaturstellen");
        var restored = Res.Load<PackedScene>(ModelLib.Path(t.S("repair.restored_model"))).Instantiate();
        var ruin = Res.Load<PackedScene>("res://scenes/tower/Tower_Ruin.tscn").Instantiate();
        foreach (var s in spots)
        {
            var known = Build.TowerRules.PartCost(db, s) is not null;
            Check(known, $"Reparaturstelle {s.Id}: Bauteil bzw. Moebel {s.Part} bekannt");
            Check(s.Mode is Build.TowerRules.ModeRepair or Build.TowerRules.ModeBuild or Build.TowerRules.ModePlace, $"Reparaturstelle {s.Id}: mode ist repair, build oder place");
            Check(s.Mode != Build.TowerRules.ModePlace || ModelLib.Exists(s.Model), $"Reparaturstelle {s.Id}: Modell '{s.Model}' zum Aufstellen vorhanden");
            // Seit «Turm = Kern + Startteile»: Knoten der Huelle stehen in tower_parts.json, Knoten des Kerns in den Kernmodellen (SelfTest.Tower.cs prueft die Zuordnung).
            var hull = Build.TowerRules.AnchorPart(db.TowerParts.Ruin, s);
            Check(s.Nodes.Length > 0 && (hull is not null || s.Nodes.All(n => restored.FindChild(n, true, false) is Node3D)), $"Reparaturstelle {s.Id}: Knoten im ausgebauten Kern oder in tower_parts.json vorhanden");
            Check(s.Mode != Build.TowerRules.ModeRepair || (hull is not null ? hull.State == Build.PartState.Broken : s.Nodes.All(n => ruin.FindChild(n, true, false) is Node3D)),
                $"Reparaturstelle {s.Id}: zu flickende Knoten stehen in der Ruine (Kern) bzw. kaputt in tower_parts.json");
            Check(s.Requires.All(r => r != s.Id && ids.Contains(r)), $"Reparaturstelle {s.Id}: Voraussetzungen sind andere bekannte Stellen");
            Check(s.Count >= 1 && s.BoxSize.X > 0f && s.BoxSize.Y > 0f && s.BoxSize.Z > 0f, $"Reparaturstelle {s.Id}: Stueckzahl und Quader gueltig");
            Check(Tr(s.Label) != s.Label, $"Reparaturstelle {s.Id}: Text {s.Label} vorhanden");
            if (!known) continue;
            var cost = Build.TowerRules.Cost(db, s);
            Check(cost.Count > 0 && cost.Keys.All(m => Inventory.IsKnown(db, m)), $"Reparaturstelle {s.Id}: Kosten aus bekannten Materialien");
            Check(cost.Sum(kv => Inventory.Info(db, kv.Key).Weight * kv.Value) <= t.F("carry.base_capacity"), $"Reparaturstelle {s.Id}: Kosten passen in einen Rucksack");
        }
        restored.Free();
        ruin.Free();

        // Voraussetzungen und Turmstufe
        var none = new HashSet<string>();
        var stair3 = spots.First(s => s.Id == "stair_3");
        Check(!Build.TowerRules.RequiresMet(stair3, none) && Build.TowerRules.RequiresMet(stair3, new HashSet<string> { "stair_2" }), "Lauf 3 erst nach Lauf 2");
        Check(Build.TowerRules.Stage(db, spots, none) == 0, "Ohne Reparatur ist der Turm auf Stufe 0");
        // Die Funkstation ist eine echte Stelle (mode place); sie verlangt alles andere, was Stufe 1 braucht.
        var withRadio = spots;
        var all = ids;
        var radio = spots.FirstOrDefault(s => s.Id == "radio_station");
        Check(radio is { Mode: Build.TowerRules.ModePlace }, "Die Funkstation ist eine Reparaturstelle zum Aufstellen");
        Check(radio is not null && Build.TowerRules.Cost(db, radio).OrderBy(kv => kv.Key).SequenceEqual(db.FurnitureById["radio_station"].Cost.OrderBy(kv => kv.Key)),
            "Die Funkstation kostet, was das Moebel kostet");
        Check(radio is not null && Build.TowerRules.Stage(db, spots, radio.Requires.ToHashSet()) == 0 &&
              Build.TowerRules.Stage(db, spots, radio.Requires.Append(radio.Id).ToHashSet()) == 1,
            "Die Voraussetzungen der Funkstation und sie selbst ergeben genau Stufe 1");
        Check(Build.TowerRules.Stage(db, spots, ids.Where(i => i != "radio_station").ToHashSet()) == 0, "Ohne Funkstation bleibt es bei Stufe 0 (item_repaired)");
        Check(Build.TowerRules.Stage(db, withRadio, all) >= 1, "Treppen, Strebe, Dielen und Funkstation ergeben Stufe 1");
        Check(Tr(Build.TowerRules.StageKey(db, 1)) != Build.TowerRules.StageKey(db, 1) && Build.TowerRules.StageKey(db, 1).Length > 0, "Name der Turmstufe 1 vorhanden");
        Check(Build.TowerRules.Stage(db, withRadio, all.Where(i => i != "stair_3").ToHashSet()) == 0, "Ein offener Treppenlauf haelt Stufe 0 (core_complete)");
        Check(Build.TowerRules.Stage(db, withRadio, all.Where(i => i != "floor_1").ToHashSet()) == 0, "Zu viele morsche Dielen halten Stufe 0 (damage_max)");
        using var unknown = System.Text.Json.JsonDocument.Parse("{\"type\":\"gibt_es_nicht\",\"min\":0}");
        Check(!Build.TowerRules.Met(unknown.RootElement, db.Tower.RuinStart, withRadio, all), "Unbekannte Bedingung gilt als nicht erfuellt");
    }

    private void TestStorage()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        foreach (var path in new[] { "storage.yaw_deg", "storage.hud_radius_m", "build.station_radius_m", "build.station_reach_m", "build.station_max_m" })
            Check(t.Has(path) && t.F(path) is var _, $"tuning '{path}' vorhanden");
        foreach (var path in new[] { "storage.size_m", "storage.color" })
            Check(t.Has(path) && t.FArr(path).Length == 3, $"tuning '{path}' hat 3 Werte");
        foreach (var path in new[] { "storage.model", "storage.model_full" })
            Check(t.Has(path) && ModelLib.Exists(t.S(path)), $"Modell aus '{path}' vorhanden");
        foreach (var key in new[] { "STORAGE_DEPOSIT", "HUD_STORAGE", "HUD_STORAGE_EMPTY", "HUD_STORED", "HUD_STORE_NOTHING", "HUD_STORAGE_FULL",
                     "FURNITURE_CRATE_STORAGE" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        // Lage: in einem freigehaltenen Kreis, nicht auf anderen festen Dingen, auf dem Stationsgelaende
        var store = t.FArr("storage.position_xz");
        var clearings = Enumerable.Range(0, t.Count("scatter.clearings")).Select(i => t.FArr($"scatter.clearings.{i}")).ToArray();
        Check(store.Length == 2 && Scatter.InClearing(clearings, store[0], store[1]), "Das Lager liegt in einem freigehaltenen Kreis");
        foreach (var other in new[] { "camp.fire_position_xz", "sleep.start_cot_position_xz" })
            Check(new Vector2(store[0] - t.FArr(other)[0], store[1] - t.FArr(other)[1]).Length() > 2f, $"Das Lager steht nicht auf {other}");

        // Sichtbarer Bestand: jedes Material hat Stapel, und sie wachsen mit der Menge
        var piles = Enumerable.Range(0, t.Count("storage.piles")).Select(i => $"storage.piles.{i}").ToArray();
        Check(piles.Select(p => t.S($"{p}.material")).OrderBy(m => m).SequenceEqual(db.MaterialById.Keys.OrderBy(m => m)), "Jedes Material hat genau einen Stapel im Schuppen");
        Check(piles.All(p => ModelLib.Exists(t.S($"{p}.model")) && t.I($"{p}.per") > 0 && t.Count($"{p}.at") > 0 && Enumerable.Range(0, t.Count($"{p}.at")).All(k => t.FArr($"{p}.at.{k}").Length == 4)), "Stapel haben Modell, Menge und Plaetze");
        Check(StockPiles.ShownCount(0, 12, 5) == 0 && StockPiles.ShownCount(1, 12, 5) == 1 && StockPiles.ShownCount(13, 12, 5) == 2 && StockPiles.ShownCount(999, 12, 5) == 5, "Stapel wachsen mit dem Bestand bis zum letzten Platz");
        Check(t.F("storage.shed_reach_m") > 0f && t.FArr("storage.shed_size_m") is { Length: 3 } shed && shed.All(v => v > 0f), "Reichweite am Schuppen plausibel");
        Check(Enumerable.Range(0, t.Count("camp.gear")).Count(i => t.Has($"camp.gear.{i}.stock") && t.B($"camp.gear.{i}.stock")) == 1, "Genau ein Lagerstueck zeigt den Bestand");

        // Stationsgelaende: waagrechter Kreis um den Turm, dort zaehlt das Lager ueberall mit, egal wie weit die Kiste weg ist
        var tower = db.World.TowerPosition;
        var radius = t.F("build.station_radius_m");
        Vector3 Off(float dx, float dy) => new(tower[0] + dx, tower[1] + dy, tower[2]);
        Check(Stockpile.OnStation(Off(0f, 0f)) && Stockpile.OnStation(Off(radius - 0.1f, 0f)) && Stockpile.OnStation(Off(-radius + 0.1f, 30f)) && !Stockpile.OnStation(Off(radius + 0.1f, 0f)),
            "Stationsgelaende: Kreis um den Turm, die Hoehe zaehlt nicht");
        Check(Stockpile.OnStation(new Vector3(store[0], 0f, store[1])), "Die Lagerkiste steht auf dem Stationsgelaende");
        Check(radius > t.F("interact.node_tower_clear_m"), "Das Stationsgelaende ist groesser als der freie Platz um den Turm");

        // Plaetze x Stapelgroesse
        Check(db.FurnitureById.TryGetValue(t.S("storage.furniture"), out var crate) && crate.StorageSlots > 0, "Lager-Moebel hat storage_slots");
        var slots = Stockpile.SlotCount(db, t);
        Check(slots == t.I("storage.crates") * (crate?.StorageSlots ?? 0) && slots >= 4, $"Lager hat Kisten x Plaetze ({slots})");
        var stack = db.MaterialById["wood"].Stack;
        var stock = new Dictionary<string, int>();
        Check(Stockpile.RoomFor(db, stock, 2, "wood") == 2 * stack, "Leeres Lager fasst Plaetze x Stapelgroesse");
        Check(Stockpile.AddTo(db, stock, 2, "wood", stack + 1) == stack + 1 && Stockpile.SlotsUsed(db, stock) == 2, "Ein angebrochener zweiter Stapel belegt einen zweiten Platz");
        Check(Stockpile.AddTo(db, stock, 2, "stone", 1) == 0 && !stock.ContainsKey("stone"), "Ohne freien Platz kein neues Material");
        Check(Stockpile.AddTo(db, stock, 2, "wood", stack) == stack - 1 && stock["wood"] == 2 * stack, "Der angebrochene Stapel wird aufgefuellt, mehr nicht");
        Check(!Stockpile.IsStorable(db, db.Materials.Food[0].Id) && Stockpile.RoomFor(db, new Dictionary<string, int>(), 8, db.Materials.Food[0].Id) == 0, "Nahrung wird nicht eingelagert");
        var parsed = Stockpile.ParseList("wood:6, scrap:4,wood:1");
        Check(parsed.Count == 2 && parsed["wood"] == 7 && parsed["scrap"] == 4, "--stock-Liste wird gelesen");

        // Reihenfolge: Rucksack vor Lager, alles oder nichts
        var cost = new Dictionary<string, int> { ["wood"] = 6 };
        var mixed = Stockpile.Split(cost, _ => 4, _ => 6);
        Check(mixed is { } m && m.FromBag["wood"] == 4 && m.FromStock["wood"] == 2, "Kosten: erst der Rucksack, der Rest aus dem Lager");
        Check(Stockpile.Split(cost, _ => 9, _ => 6) is { } bagOnly && bagOnly.FromBag["wood"] == 6 && bagOnly.FromStock.Count == 0, "Reicht der Rucksack, bleibt das Lager unberuehrt");
        Check(Stockpile.Split(cost, _ => 1, _ => 4) is null && Stockpile.Split(cost, _ => 4, _ => 0) is null, "Reicht beides zusammen nicht, wird nichts genommen");

        // Spielstand
        var save = Save.SaveService.RoundTrip(new Save.SaveData { Storage = new Save.StorageSave { Items = new Dictionary<string, int> { ["wood"] = 5 } } });
        Check(save?.Storage.Items.GetValueOrDefault("wood") == 5, "Spielstand traegt den Lagerbestand");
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
            var scene = Res.Load<PackedScene>(path);
            Check(scene is not null && scene.CanInstantiate(), $"{path} ist ladbar");
        }
    }
}
