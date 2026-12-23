using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer das sichtbare Tageswetter (<see cref="WorldWeather"/>, <c>DayLight.Weather.cs</c>): Daten vollstaendig, Wetter folgt dem Tag.</summary>
public partial class SelfTest
{
    private void TestWeather()
    {
        var t = GameData.Tuning;
        var types = GameData.Db.World.Weather.GetProperty("types").EnumerateArray().Select(e => e.GetString() ?? "").ToList();
        Check(types.Count > 0, "world.json: Wettertypen vorhanden");
        foreach (var w in types)
        {
            var look = World.DayLight.Look.Of(t, w);
            Check(look.Sun is > 0f and <= 1.5f && look.Ambient is > 0f and <= 1.5f && look.Grey is >= 0f and <= 1f && look.Sky is > 0f and <= 1.5f
                  && look.FogEndM > 0f && look.FogAdd is >= 0f and < 1f && look.VolFog >= 0f && look.Clouds is >= 0f and <= 1f
                  && look.Rain is >= 0f and <= 1f && look.Flash >= 0f && look.Wind > 0f, $"Wetter '{w}': Aussehen vollstaendig");
            Check(HasText(WorldWeather.Key(w)), $"Wetter '{w}': Text vorhanden");
        }
        Check(t.F("menu_world.hour") is >= 0f and < 24f && t.F("menu_world.cloud_hours_per_s") >= 0f && t.Has($"weather_look.types.{t.S("menu_world.weather")}"),
            "Hauptmenue: Uhrzeit, Wetter und Wolkenzug der Kulisse");
        Check(t.F("weather_look.sat_drop") is >= 0f and <= 1f && t.F("weather_look.blend_h") is >= 0f and < 24f && t.FArr("weather_look.grey").Length == 3, "Wetter: Uebergang und Grau");
        foreach (var path in new[] { "amount", "radius_m", "height_m", "speed_mps", "spread_deg" })
            Check(t.F($"weather_look.rain.{path}") > 0f, $"tuning 'weather_look.rain.{path}' positiv");
        Check(t.FArr("weather_look.rain.wind_mps").Length == 2 && t.FArr("weather_look.rain.drop_m").Length == 2 && t.FArr("weather_look.rain.color").Length == 4,
            "Regen: Wind, Tropfen, Farbe");
        foreach (var type in new[] { "clear", "haze", "rain", "fog", "storm" })
            Check(t.F($"weather_look.types.{type}.sky_fog") is >= 0f and <= 1f, $"Wetter {type}: Dunst im Himmel 0..1");
        foreach (var type in new[] { "clear", "haze", "rain", "fog", "storm" })
            Check(t.F($"weather_look.types.{type}.lamp") is >= 0f and <= 1f && t.F($"weather_look.types.{type}.veil") is >= 0f and <= 1f, $"Wetter {type}: Lampen und Wolkenschleier 0..1");
        Check(t.F("weather_look.types.clear.lamp") == 0f && t.F("weather_look.types.storm.lamp") > 0.5f && t.F("weather_look.types.fog.veil") > 0.5f, "Lampen gehen bei truebem Wetter an, im Nebel sieht man keine Wolken");
        var inside = GameData.Db.Daylight.Interior;
        Check(inside.Position.Length == 3 && inside.SizeM.Length == 3 && inside.SizeM[1] > 2.4f && inside.Color.Length == 3 && inside.Gain > 0f && inside.RefreshHours > 0f
              && inside.WarmShare is >= 0f and <= 1f && inside.Reflection is >= 0f and <= 1f, "Licht im Kabineninneren vollstaendig");
        const string splash = "weather_look.rain.splash";
        Check(new[] { "amount", "life_s", "ring_m" }.All(k => t.F($"{splash}.{k}") > 0f) && t.FArr($"{splash}.crown_m").Length == 2 && t.FArr($"{splash}.color").Length == 4
              && t.FArr($"{splash}.visible_m") is { Length: 2 } seen && seen[0] < seen[1], "Regen: Aufschlag am Boden vollstaendig");
        var near = t.FArr("weather_look.rain.near_fade_m");
        Check(near.Length == 2 && near[0] > 0f && near[1] > near[0], "Regen: Ausblenden vor der Kamera");
        Check(new[] { "from", "dark", "side", "rough" }.All(k => t.F($"weather_look.sheen.{k}") is > 0f and < 1f) && ResourceLoader.Exists("res://assets/shaders/wet_sheen.gdshader"), "Nasser Glanz: Tuning und Shader da");
        // Blitze: Weg laeuft von der Wolke zum Einschlag, Ableiter gibt es als Bauteil
        const string bolt = "weather_look.bolt";
        var way = Lightning.Path(new Vector3(0, 300, 0), new Vector3(40, 0, 10), t.I($"{bolt}.splits"), t.F($"{bolt}.rough"), new RandomNumberGenerator { Seed = 3 });
        Check(way.Length == (1 << t.I($"{bolt}.splits")) + 1 && way[0].Y == 300f && way[^1] == new Vector3(40, 0, 10) && way.All(p => p.Y is > -30f and < 330f), "Blitz laeuft gezackt von der Wolke zum Einschlag");
        Check(t.FArr($"{bolt}.distance_m") is { Length: 2 } reach && reach[0] < reach[1] && t.FArr($"{bolt}.color").Length == 3 && t.F($"{bolt}.rod_chance") is > 0f and <= 1f && t.F($"{bolt}.view_share") is >= 0f and <= 1f
              && new[] { "view_half_deg", "cloud_m", "sink_m", "lean_m", "branches", "width_deg", "life_s", "rod_reach_m", "rod_tip_m", "light_up_m", "light_energy", "light_range_m" }.All(k => t.F($"{bolt}.{k}") > 0f)
              && GameData.Db.PartById.ContainsKey(t.S($"{bolt}.rod_id")) && t.F("audio.ambience.thunder.sound_mps") > 0f, "Blitze: Tuning vollstaendig, Blitzableiter vorhanden");
        var iv = t.FArr("weather_look.flash.interval_s");
        Check(iv.Length == 2 && iv[0] > 0f && iv[1] >= iv[0] && t.F("weather_look.flash.length_s") > 0f && t.F("weather_look.flash.brightness") > 1f
              && t.F("weather_look.flash.double_chance") is >= 0f and <= 1f && t.F("weather_look.flash.repeat_gap_s") > 0f, "Blitze: Tuning vollstaendig");

        // Wetter folgt dem Tag: immer ein bekannter Typ, Tag 1 ist das Startwetter, ueber eine Saison kommt mehr als ein Wetter vor
        var season = Enumerable.Range(1, 60).Select(WorldWeather.On).ToList();
        Check(season.All(types.Contains), "Wetter: jeder Tag hat einen bekannten Typ");
        Check(season[0] == types[0], "Wetter: Tag 1 ist das Startwetter");
        Check(season.Distinct().Count() > 1, "Wetter: es wechselt ueber die Saison");
        Check(Enumerable.Range(1, 60).All(d => WorldWeather.On(d) == WorldWeather.On(d)), "Wetter: gleicher Tag, gleiches Wetter");
        // Uebergang nach Mitternacht: um 0 Uhr ganz der Vortag, ab blend_h ganz der neue Tag
        var day = Enumerable.Range(2, 59).FirstOrDefault(d => WorldWeather.On(d) != WorldWeather.On(d - 1));
        Check(day > 0, "Wetter: es gibt einen Wechsel zum Pruefen");
        if (day > 0)
        {
            var start = WorldWeather.Now(day, 0f);
            var end = WorldWeather.Now(day, t.F("weather_look.blend_h") + 0.01f);
            Check(start.From == WorldWeather.On(day - 1) && start.T < 0.01f && end.From == end.To && end.T >= 1f, "Wetter: Uebergang vom Vortag");
        }
        // Ton unter dem Dach: Grenzfrequenz von offen zu dumpf, Mitte dazwischen
        var openHz = t.F("audio.ambience.rain.open_cutoff_hz");
        var roofHz = t.F("audio.ambience.rain.roof_cutoff_hz");
        Check(roofHz > 0f && openHz > roofHz && t.F("audio.ambience.rain.roof_probe_m") > 2f && t.F("audio.ambience.rain.roof_check_s") > 0f
              && t.F("audio.ambience.rain.roof_blend_s") > 0f && t.F("audio.ambience.rain.wildlife_cut") is >= 0f and <= 1f, "Regen unter dem Dach: Tuning vollstaendig");
        Check(Mathf.IsEqualApprox(Audio.AudioService.RoofCutoff(openHz, roofHz, 0f), openHz) && Mathf.IsEqualApprox(Audio.AudioService.RoofCutoff(openHz, roofHz, 1f), roofHz)
              && Audio.AudioService.RoofCutoff(openHz, roofHz, 0.5f) is var mid && mid < openHz && mid > roofHz, "Regen unter dem Dach: Tiefpass mischt");
        var thunderDelay = t.FArr("audio.ambience.thunder.delay_s");
        Check(thunderDelay.Length == 2 && thunderDelay[0] >= 0f && thunderDelay[1] >= thunderDelay[0], "Donner: Verzoegerung");
        var (plainTrust, plainCredits) = DutyService.CheckinReward(t, false);
        var (wxTrust, wxCredits) = DutyService.CheckinReward(t, true);
        Check(plainTrust == t.I("economy.checkin_trust") && plainCredits == 0 && wxTrust >= plainTrust && wxCredits > 0,
            "Morgenmeldung: mit Wetterstation mehr, ohne wie bisher");
        Check(GameData.Db.FurnitureById.Values.Any(f => f.Function == Build.FurnitureRules.FunctionForecast), "Es gibt ein Moebel mit Wetterbericht");
        // Netz: stumme Peers
        Check(t.F("coop.hello_timeout_s") > t.F("net.connect_timeout_s") && t.F("coop.hello_timeout_s") < 60f && !Net.NetSession.HelloExpired(10.0, 15.0, 8f) && Net.NetSession.HelloExpired(10.0, 18.0, 8f),
            "Netz: Peer ohne Hello wird nach coop.hello_timeout_s getrennt");
        // Wanduhr
        Check(!Build.FurnitureRules.Interactive(Build.FurnitureUse.Clock) && t.F("audio.sources.clock.volume_db") < 0f
              && t.F("audio.sources.clock.unit_size_m") > 0f && t.F("audio.sources.clock.max_distance_m") > 0f,
            "Wanduhr: tickt leise in der Naehe, E hebt sie auf (keine Bedienung)");
        // Kofferradio: aus, Sender der Reihe nach, wieder aus
        var stations = t.Count("audio.sources.table_radio.stations");
        Check(stations > 0 && Build.FurnitureRules.UseOf(GameData.Db, t, "table_radio") == Build.FurnitureUse.Radio && Build.FurnitureRules.Interactive(Build.FurnitureUse.Radio)
              && Enumerable.Range(0, stations + 1).Aggregate(0, (flag, _) => Build.FurnitureRules.NextStation(flag, stations)) == 0
              && Build.FurnitureRules.NextStation(0, stations) == 1 && Build.FurnitureRules.NextStation(stations, stations) == 0 && Build.FurnitureRules.NextStation(99, stations) == 0,
            "Kofferradio: schaltet durch alle Sender und wieder aus");
        Check(t.F("audio.sources.table_radio.volume_db") < 0f && t.F("audio.sources.table_radio.unit_size_m") > 0f && t.F("audio.sources.table_radio.max_distance_m") > 0f
              && Enumerable.Range(0, stations).All(i => Res.Load<AudioStreamWav>(t.S($"audio.sources.table_radio.stations.{i}")) is { LoopMode: AudioStreamWav.LoopModeEnum.Forward } wav && wav.GetLength() > 30.0),
            "Kofferradio: Stuecke sind Schleifen von ueber 30 s");
        // Wind nach Wetter
        Check(Mathf.IsEqualApprox(t.F("weather_look.types.clear.wind"), 1f) && t.F("weather_look.types.storm.wind") > t.F("weather_look.types.rain.wind")
              && t.F("weather_look.types.rain.wind") > 1f && t.F("weather_look.types.fog.wind") < 1f && ProjectSettings.HasSetting("shader_globals/day_wind")
              && t.F("audio.ambience.wind.weather_gain_db") >= 0f,
            "Wind: klar normal, Regen staerker, Gewitter am staerksten, Nebel still; globaler Wert day_wind");
        Check(t.F("birds.rain_cut") is >= 0f and <= 1f, "Voegel: Regen verringert sie (birds.rain_cut 0..1)");
        // Naesse
        Check(t.F("weather_look.types.clear.wet") == 0f && t.F("weather_look.types.rain.wet") >= 0.9f && t.F("weather_look.types.storm.wet") >= 0.9f
              && t.F("weather_look.types.fog.wet") is > 0f and < 1f && t.F("weather_look.dry_h") > t.F("weather_look.blend_h"),
            "Naesse: trocken bei klar, nass bei Regen und Gewitter, Nebel feucht, trocknet laenger als der Wetterwechsel");
        Check(ProjectSettings.HasSetting("shader_globals/day_wet"), "Naesse: globaler Shader-Wert day_wet ist im Projekt eingetragen");
        Check(FileAccess.GetFileAsString("res://assets/shaders/terrain.gdshader").Contains("global uniform float day_wet")
              && FileAccess.GetFileAsString("res://assets/shaders/road.gdshader").Contains("global uniform float day_wet"),
            "Naesse: Gelaende und Weg lesen day_wet");
        var rainDay = System.Linq.Enumerable.FirstOrDefault(System.Linq.Enumerable.Range(2, 120),
            d => t.F($"weather_look.types.{WorldWeather.On(d)}.wet") >= 0.9f && t.F($"weather_look.types.{WorldWeather.On(d + 1)}.wet") == 0f);
        Check(rainDay > 0 && WorldWeather.Wetness(rainDay, 12f) >= 0.9f && WorldWeather.Wetness(rainDay + 1, 1f) > 0.5f
              && WorldWeather.Wetness(rainDay + 1, t.F("weather_look.dry_h") + 1f) == 0f,
            $"Naesse: nach Regentag {rainDay} ist der Morgen noch nass, ab dry_h trocken");

        // Ablegen (Items/GroundItems.cs)
        Check(t.F("ground.drop_ahead_m") > 0f && t.F("ground.merge_m") > 0f && t.FArr("ground.box_m").Length == 3 && t.FArr("ground.box_m").All(v => v > 0f)
              && t.F("ground.model_scale") > 0f && t.F("ground.reach_extra_m") >= 0f, "Ablegen: Tuning vollstaendig");
        Check(Items.GroundItems.Droppable(GameData.Db, "wood") && !Items.GroundItems.Droppable(GameData.Db, "axe")
              && !Items.GroundItems.Droppable(GameData.Db, Items.ToolService.Hands) && !Items.GroundItems.Droppable(GameData.Db, ""),
            "Ablegen: Rucksack-Dinge ja, Werkzeuge und leere Hand nein");
        Check(HasText("GROUND_PICKUP") && HasText("HUD_DROPPED") && HasText("HUD_DETAIL_DROP"), "Ablegen: Texte vorhanden");
        Check(WorldWeather.ForecastText(3).Length > 0 && !WorldWeather.ForecastText(3).Contains("FORECAST_"), "Wetterbericht hat Text");
        Check(Enumerable.Range(1, 60).All(d => WorldWeather.DangerOn(d) is >= Fires.FireRules.DangerMin && WorldWeather.DangerOn(d) <= Fires.FireRules.DangerMax(t)),
            "Wetterbericht: Gefahrenstufe im gueltigen Bereich");
    }

    private static bool HasText(string key) => Godot.TranslationServer.Translate(key) != key;
}
