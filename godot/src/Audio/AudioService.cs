using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Audio;

/// <summary>
/// Ton der Spielszene (GDD Kap. 11), rein lokal je Spieler, nichts davon geht uebers Netz.
/// Ambiente: Wind immer, Voegel am Tag, Grillen und ab und zu eine Eule in der Nacht (Ueberblendung nach der
/// Uhrzeit von <see cref="TimeService"/>). 3D-Quellen: Lagerfeuer (solange <see cref="Camp.Burning"/>), Kabinenlampe,
/// Funkknacken am Funkgeraet. Dazu Schritte des lokalen Spielers und kurze Klaenge fuer Sammeln, Markieren, Hinweis
/// und Wecken. Alle Pfade, Pegel und Zeiten: <c>tuning.json</c> → <c>audio</c>. Die Dateien erzeugt
/// <c>tools/audio/gen_audio.py</c>.
/// </summary>
public partial class AudioService : Node3D
{
    private const float HoursPerDay = 24f;
    /// <summary>Kollisionsebene der Welt (Gelaende, Turm, gebaute Teile), wie in BuildService.</summary>
    private const uint RoofLayer = 1;

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath CampPath = "../Camp";

    /// <summary>Schleife, deren Lautstaerke einem Zielwert 0..1 nachlaeuft.</summary>
    private sealed class Layer
    {
        public AudioStreamPlayer Player = null!;
        public float BaseDb;
        public float Level;
    }

    private readonly RandomNumberGenerator _rng = new();
    private readonly Dictionary<int, (bool Marked, bool Reported)> _fireSeen = new();
    private TerrainSampler? _terrain;
    private Node? _players;
    private Camp? _camp;
    private PlayerController? _local;
    private InventoryService? _inventory;
    private FireSystem? _fires;
    private SleepService? _sleep;

    private Layer _wind = null!, _birds = null!, _crickets = null!, _rain = null!;
    private AudioStreamPlayer[] _thunder = Array.Empty<AudioStreamPlayer>();
    private float _wildlifeCut, _thunderDb, _thunderDbJitter, _thunderPitchJitter, _thunderIn = -1f;
    private AudioEffectLowPassFilter? _roofFilter;
    private float _roof, _roofCheck;
    private bool _underRoof;
    private AudioStreamPlayer3D _owl = null!, _campfire = null!, _brook = null!, _lamp = null!, _radio = null!;
    private AudioStreamPlayer[] _stepsGrass = Array.Empty<AudioStreamPlayer>(), _stepsWood = Array.Empty<AudioStreamPlayer>();
    private AudioStreamPlayer _gather = null!, _mark = null!, _notice = null!, _wake = null!;

    // Werte aus tuning.json (bei Hot-Reload neu gelesen)
    private float _fadeS, _silentDb, _windHeightGainDb, _windHeightFullM;
    private float _birdsFrom, _birdsTo, _birdsBlend, _cricketsFrom, _cricketsTo, _cricketsBlend;
    private float _owlMinGap, _owlMaxGap, _owlDistance, _owlMinNight, _owlPitchJitter;
    private float _campfireDb, _lampDb, _brookDb, _brookLift, _brookFollow;
    private bool _brookNear;
    private float _stepDb, _stepDbJitter, _stepPitchJitter, _walkStride, _sprintStride, _sprintFromSpeed, _woodAbove, _teleport;
    private float _noticeDelay, _noticeQuiet, _wakeWindowH;

    private float _owlWait, _walked, _noticeIn = -1f, _quiet;
    private Vector3 _lastPos;
    private bool _hasLastPos, _wasSleeping;
    private int _lastStep = -1;

    public static AudioService? Current { get; private set; }

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _rng.Randomize();
        var t = GameData.Tuning;
        var d = GameData.Db.Daylight;
        _terrain = GetNodeOrNull(WorldPath) is { } world ? TerrainSampler.Find(world) : null;
        _players = GetNodeOrNull(PlayersPath);
        _camp = GetNodeOrNull<Camp>(CampPath);

        var ambBus = t.S("audio.ambience.bus");
        _wind = Loop("Wind", "audio.ambience.wind", ambBus);
        _birds = Loop("Birds", "audio.ambience.birds", ambBus);
        _crickets = Loop("Crickets", "audio.ambience.crickets", ambBus);
        var weatherBus = t.S("audio.ambience.rain.bus");
        _rain = Loop("Rain", "audio.ambience.rain", weatherBus);
        _thunder = Enumerable.Range(0, t.Count("audio.ambience.thunder.paths"))
            .Select(i => OneShot($"Thunder{i}", t.S($"audio.ambience.thunder.paths.{i}"), weatherBus)).ToArray();
        _roofFilter = WeatherFilter(weatherBus);
        // Die Eule hat nur eine Richtung, keine Entfernungsdaempfung.
        _owl = Source("Owl", "audio.ambience.owl", ambBus, loop: false);
        _owl.AttenuationModel = AudioStreamPlayer3D.AttenuationModelEnum.Disabled;
        _owl.VolumeDb = t.F("audio.ambience.owl.volume_db");

        var srcBus = t.S("audio.sources.bus");
        var fireXz = t.FArr("camp.fire_position_xz");
        _campfire = Source("Campfire", "audio.sources.campfire", srcBus, loop: true);
        _campfire.Position = new Vector3(fireXz[0], Ground(fireXz[0], fireXz[1]) + t.F("audio.sources.campfire.height_m"), fireXz[1]);
        _brook = Source("Brook", "audio.sources.brook", srcBus, loop: true);
        _brookDb = t.F("audio.sources.brook.volume_db");
        _brookLift = t.F("audio.sources.brook.height_m");
        _brookFollow = t.F("audio.sources.brook.follow_mps");
        _lamp = Source("Lamp", "audio.sources.lamp", srcBus, loop: true);
        _lamp.Position = new Vector3(d.Lamp.Position[0], d.Lamp.Position[1], d.Lamp.Position[2]);
        _radio = Source("Radio", "audio.sources.radio", srcBus, loop: false);
        _radio.VolumeDb = t.F("audio.sources.radio.volume_db");
        var radioXz = t.FArr("report.field_radio_position_xz");
        _radio.Position = new Vector3(radioXz[0], Ground(radioXz[0], radioXz[1]) + t.F("audio.sources.radio.height_m"), radioXz[1]);

        var stepBus = t.S("audio.steps.bus");
        _stepsGrass = Enumerable.Range(0, t.Count("audio.steps.grass")).Select(i => OneShot($"StepGrass{i}", t.S($"audio.steps.grass.{i}"), stepBus)).ToArray();
        _stepsWood = Enumerable.Range(0, t.Count("audio.steps.wood")).Select(i => OneShot($"StepWood{i}", t.S($"audio.steps.wood.{i}"), stepBus)).ToArray();

        var uiBus = t.S("audio.ui.bus");
        _gather = OneShot("Gather", t.S("audio.ui.gather.path"), uiBus);
        _mark = OneShot("Mark", t.S("audio.ui.mark.path"), uiBus);
        _notice = OneShot("Notice", t.S("audio.ui.notice.path"), uiBus);
        _wake = OneShot("Wake", t.S("audio.ui.wake.path"), uiBus);

        SetupBuild();
        ReadTuning();
        _owlWait = _rng.RandfRange(_owlMinGap, _owlMaxGap);
        GameData.Instance.Reloaded += ReadTuning;

        // Ohne Tonausgabe (Headless-Laeufe: Treiber "Dummy") nichts abspielen. Der Dummy-Treiber gibt laufende
        // Schleifen beim Beenden nicht rechtzeitig frei, Godot meldet dann «resources still in use» und der Test schlaegt an.
        if (AudioServer.GetDriverName() == "Dummy")
        {
            SetProcess(false);
            return;
        }

        // Die Dienste sind Geschwister in Game.tscn; fehlt einer (Testszene), bleibt nur sein Klang weg.
        _inventory = InventoryService.Current;
        _fires = FireSystem.Current;
        _sleep = SleepService.Current;
        if (_inventory is not null)
        {
            _inventory.Gained += OnGained;
            _inventory.Notice += OnNotice;
        }
        if (_fires is not null) _fires.Changed += OnFiresChanged;
        if (_sleep is not null) _sleep.Changed += OnSleepChanged;
        DayLight.Flashed += OnFlash;
        HookBuild();
    }

    public override void _ExitTree()
    {
        // Laufende Klaenge anhalten und loslassen: sonst meldet Godot beim Beenden «resources still in use».
        foreach (var child in GetChildren())
        {
            if (child is AudioStreamPlayer p) { p.Stop(); p.Stream = null; }
            else if (child is AudioStreamPlayer3D p3) { p3.Stop(); p3.Stream = null; }
        }
        GameData.Instance.Reloaded -= ReadTuning;
        if (_inventory is not null)
        {
            _inventory.Gained -= OnGained;
            _inventory.Notice -= OnNotice;
        }
        if (_fires is not null) _fires.Changed -= OnFiresChanged;
        if (_sleep is not null) _sleep.Changed -= OnSleepChanged;
        DayLight.Flashed -= OnFlash;
        UnhookBuild();
    }

    private void ReadTuning()
    {
        EnsureBuses();
        var t = GameData.Tuning;
        var d = GameData.Db.Daylight;
        _fadeS = t.F("audio.ambience.fade_s");
        _silentDb = t.F("audio.ambience.silent_db");
        _wind.BaseDb = t.F("audio.ambience.wind.volume_db");
        _windHeightGainDb = t.F("audio.ambience.wind.height_gain_db");
        _windHeightFullM = t.F("audio.ambience.wind.height_full_m");
        _birds.BaseDb = t.F("audio.ambience.birds.volume_db");
        _birdsFrom = d.SunriseHour + t.F("audio.ambience.birds.from_sunrise_offset_h");
        _birdsTo = d.SunsetHour + t.F("audio.ambience.birds.to_sunset_offset_h");
        _birdsBlend = t.F("audio.ambience.birds.blend_h");
        _crickets.BaseDb = t.F("audio.ambience.crickets.volume_db");
        _rain.BaseDb = t.F("audio.ambience.rain.volume_db");
        _wildlifeCut = t.F("audio.ambience.rain.wildlife_cut");
        _thunderDb = t.F("audio.ambience.thunder.volume_db");
        _thunderDbJitter = t.F("audio.ambience.thunder.volume_jitter_db");
        _thunderPitchJitter = t.F("audio.ambience.thunder.pitch_jitter");
        _cricketsFrom = d.SunsetHour + t.F("audio.ambience.crickets.from_sunset_offset_h");
        _cricketsTo = d.SunriseHour + t.F("audio.ambience.crickets.to_sunrise_offset_h");
        _cricketsBlend = t.F("audio.ambience.crickets.blend_h");
        _owlMinGap = t.F("audio.ambience.owl.min_gap_s");
        _owlMaxGap = t.F("audio.ambience.owl.max_gap_s");
        _owlDistance = t.F("audio.ambience.owl.distance_m");
        _owlMinNight = t.F("audio.ambience.owl.min_night");
        _owlPitchJitter = t.F("audio.ambience.owl.pitch_jitter");
        _campfireDb = t.F("audio.sources.campfire.volume_db");
        _lampDb = t.F("audio.sources.lamp.volume_db");
        _stepDb = t.F("audio.steps.volume_db");
        _stepDbJitter = t.F("audio.steps.volume_jitter_db");
        _stepPitchJitter = t.F("audio.steps.pitch_jitter");
        _walkStride = t.F("audio.steps.walk_distance_m");
        _sprintStride = t.F("audio.steps.sprint_distance_m");
        var walk = t.F("player.walk_speed_mps");
        _sprintFromSpeed = walk + (t.F("player.sprint_speed_mps") - walk) * t.F("audio.steps.sprint_speed_share");
        _woodAbove = t.F("audio.steps.wood_above_ground_m");
        _teleport = t.F("audio.steps.teleport_m");
        _noticeDelay = t.F("audio.ui.notice_delay_s");
        _noticeQuiet = t.F("audio.ui.notice_quiet_s");
        _wakeWindowH = t.F("audio.ui.wake_window_h");
        _gather.VolumeDb = t.F("audio.ui.gather.volume_db");
        _mark.VolumeDb = t.F("audio.ui.mark.volume_db");
        _notice.VolumeDb = t.F("audio.ui.notice.volume_db");
        _wake.VolumeDb = t.F("audio.ui.wake.volume_db");
    }

    // ------------------------------------------------------------------ Regeln (ohne Szene pruefbar)

    /// <summary>
    /// Fenster ueber die Uhrzeit, zyklisch ueber Mitternacht: 0 ausserhalb, 1 innerhalb von <paramref name="from"/> bis
    /// <paramref name="to"/>, an beiden Grenzen linear ueber <paramref name="blend"/> Stunden (je zur Haelfte davor und danach).
    /// </summary>
    public static float Window(float hour, float from, float to, float blend)
    {
        var span = Mathf.PosMod(to - from, HoursPerDay);
        var into = Mathf.PosMod(hour - from + blend / 2f, HoursPerDay);
        if (blend <= 0f) return into < span ? 1f : 0f;
        if (into < blend) return into / blend;
        if (into < span) return 1f;
        return Mathf.Max(1f - (into - span) / blend, 0f);
    }

    /// <summary>Alle Audiodateien aus <c>tuning.json</c> (Selbsttest: jede muss vorhanden sein).</summary>
    public static IEnumerable<string> AllPaths(Tuning t)
    {
        foreach (var p in new[]
                 {
                     "audio.ambience.wind", "audio.ambience.birds", "audio.ambience.crickets", "audio.ambience.owl", "audio.ambience.rain",
                     "audio.sources.campfire", "audio.sources.lamp", "audio.sources.radio", "audio.sources.clock", "audio.sources.bell",
                     "audio.ui.gather", "audio.ui.mark", "audio.ui.notice", "audio.ui.wake",
                 })
            yield return t.S($"{p}.path");
        foreach (var list in new[] { "audio.steps.grass", "audio.steps.wood", "audio.ambience.thunder.paths", "audio.sources.table_radio.stations" }.Concat(BuildGroups.Select(g => $"audio.build.sounds.{g}")))
            for (var i = 0; i < t.Count(list); i++)
                yield return t.S($"{list}.{i}");
    }

    /// <summary>Legt die Busse aus <c>audio.buses</c> an (alle auf Master) und setzt ihre Lautstaerke.</summary>
    public static void EnsureBuses()
    {
        var t = GameData.Tuning;
        for (var i = 0; i < t.Count("audio.buses"); i++)
        {
            var name = t.S($"audio.buses.{i}.name");
            var index = AudioServer.GetBusIndex(name);
            if (index < 0)
            {
                AudioServer.AddBus();
                index = AudioServer.BusCount - 1;
                AudioServer.SetBusName(index, name);
                AudioServer.SetBusSend(index, "Master");
            }
            AudioServer.SetBusVolumeDb(index, t.F($"audio.buses.{i}.volume_db"));
        }
    }

    // ------------------------------------------------------------------ Laufend

    public override void _Process(double delta)
    {
        var dt = (float)delta;
        var hour = TimeService.Instance.Hour;
        var listener = GetViewport()?.GetCamera3D();
        PlayWaiting(dt);

        // Ambiente
        var night = Window(hour, _cricketsFrom, _cricketsTo, _cricketsBlend);
        var height = listener is not null && _terrain is not null
            ? listener.GlobalPosition.Y - _terrain.HeightAt(listener.GlobalPosition.X, listener.GlobalPosition.Z) : 0f;
        // Wind: lauter mit der Hoehe ueber dem Gelaende und mit der Windstaerke des Wetters.
        var look = DayLight.WeatherLookNow();
        Follow(_wind, 1f, dt, _windHeightGainDb * Mathf.Clamp(height / Mathf.Max(_windHeightFullM, 0.01f), 0f, 1f)
                              + GameData.Tuning.F("audio.ambience.wind.weather_gain_db") * (look.Wind - 1f));
        // Regen: folgt der Regenmenge des Wetters; Voegel und Grillen verstummen dabei weitgehend.
        var rain = Mathf.Clamp(look.Rain, 0f, 1f);
        var wildlife = 1f - rain * _wildlifeCut;
        UpdateRoof(listener, dt);
        Follow(_rain, rain, dt, _roof * GameData.Tuning.F("audio.ambience.rain.roof_gain_db"));
        Follow(_birds, Window(hour, _birdsFrom, _birdsTo, _birdsBlend) * wildlife, dt);
        Follow(_crickets, night * wildlife, dt);
        if (_thunderIn >= 0f)
        {
            _thunderIn -= dt;
            if (_thunderIn < 0f && _thunder.Length > 0)
            {
                var clap = _thunder[_rng.RandiRange(0, _thunder.Length - 1)];
                clap.VolumeDb = _thunderDb + _rng.RandfRange(-_thunderDbJitter, _thunderDbJitter);
                clap.PitchScale = 1f + _rng.RandfRange(-_thunderPitchJitter, _thunderPitchJitter);
                clap.Play();
            }
        }

        if (night >= _owlMinNight && listener is not null)
        {
            _owlWait -= dt;
            if (_owlWait <= 0f)
            {
                _owlWait = _rng.RandfRange(_owlMinGap, _owlMaxGap);
                var bearing = _rng.Randf() * Mathf.Tau;
                _owl.GlobalPosition = listener.GlobalPosition + new Vector3(Mathf.Sin(bearing), 0f, Mathf.Cos(bearing)) * _owlDistance;
                _owl.PitchScale = 1f + _rng.RandfRange(-_owlPitchJitter, _owlPitchJitter);
                _owl.Play();
            }
        }

        // 3D-Quellen
        FollowBrook(dt);
        Burn(_campfire, _campfireDb, _camp is not null && IsInstanceValid(_camp) ? _camp.Burning : 0f);
        Burn(_lamp, _lampDb, DayLight.LampNow());

        Steps();

        // Hinweis-Klang: kurz warten, ob ein treffenderer Klang (Sammeln, Markieren, Melden, Wecken) dazukommt.
        if (_quiet > 0f) _quiet -= dt;
        if (_noticeIn >= 0f)
        {
            _noticeIn -= dt;
            if (_noticeIn < 0f) _notice.Play();
        }
    }

    private void Follow(Layer layer, float target, float dt, float extraDb = 0f)
    {
        layer.Level = Mathf.MoveToward(layer.Level, target, dt / Mathf.Max(_fadeS, 0.01f));
        var levelDb = Mathf.LinearToDb(Mathf.Max(layer.Level, 0.00001f));
        if (levelDb <= _silentDb)
        {
            if (layer.Player.Playing) layer.Player.Stop();
            return;
        }
        layer.Player.VolumeDb = layer.BaseDb + levelDb + extraDb;
        if (!layer.Player.Playing) layer.Player.Play();
    }

    private void Burn(AudioStreamPlayer3D player, float baseDb, float factor)
    {
        if (factor <= 0f)
        {
            if (player.Playing) player.Stop();
            return;
        }
        player.VolumeDb = baseDb + Mathf.LinearToDb(Mathf.Clamp(factor, 0.00001f, 1f));
        if (!player.Playing) player.Play();
    }

    private void Steps()
    {
        if (_local is null || !IsInstanceValid(_local))
        {
            _local = _players?.GetChildren().OfType<PlayerController>().FirstOrDefault(p => p.IsLocal);
            _hasLastPos = false;
            if (_local is null) return;
        }
        var pos = _local.GlobalPosition;
        var moved = _hasLastPos ? new Vector2(pos.X - _lastPos.X, pos.Z - _lastPos.Z).Length() : 0f;
        _lastPos = pos;
        _hasLastPos = true;
        if (moved > _teleport || !_local.IsOnFloor())
        {
            // In der Luft und nach einem Versetzen (Respawn) zaehlt die Strecke nicht.
            if (moved > _teleport) _walked = 0f;
            return;
        }
        _walked += moved;
        var speed = new Vector2(_local.Velocity.X, _local.Velocity.Z).Length();
        if (_walked < (speed >= _sprintFromSpeed ? _sprintStride : _walkStride)) return;
        _walked = 0f;

        var onWood = _terrain is not null && pos.Y - _terrain.HeightAt(pos.X, pos.Z) > _woodAbove;
        var set = onWood ? _stepsWood : _stepsGrass;
        if (set.Length == 0) return;
        // Nie zweimal hintereinander dieselbe Variante.
        var pick = _rng.RandiRange(0, set.Length - 1);
        if (pick == _lastStep && set.Length > 1) pick = (pick + 1) % set.Length;
        _lastStep = pick;
        set[pick].VolumeDb = _stepDb + _rng.RandfRange(-_stepDbJitter, 0f);
        set[pick].PitchScale = 1f + _rng.RandfRange(-_stepPitchJitter, _stepPitchJitter);
        set[pick].Play();
    }

    // ------------------------------------------------------------------ Ereignisse

    private void OnGained(string id, int count) => PlayUi(_gather);

    /// <summary>
    /// Unter dem Dach: ein Strahl nach oben (World-Layer) alle <c>roof_check_s</c>; der Tiefpass auf dem Wetter-Bus folgt weich.
    /// </summary>
    private void UpdateRoof(Camera3D? listener, float dt)
    {
        var t = GameData.Tuning;
        _roofCheck -= dt;
        if (_roofCheck <= 0f && listener is not null)
        {
            _roofCheck = t.F("audio.ambience.rain.roof_check_s");
            var from = listener.GlobalPosition;
            var query = PhysicsRayQueryParameters3D.Create(from, from + Vector3.Up * t.F("audio.ambience.rain.roof_probe_m"), RoofLayer);
            _underRoof = GetWorld3D().DirectSpaceState.IntersectRay(query).Count > 0;
        }
        _roof = Mathf.MoveToward(_roof, _underRoof ? 1f : 0f, dt / Mathf.Max(t.F("audio.ambience.rain.roof_blend_s"), 0.01f));
        if (_roofFilter is not null)
            _roofFilter.CutoffHz = RoofCutoff(t.F("audio.ambience.rain.open_cutoff_hz"), t.F("audio.ambience.rain.roof_cutoff_hz"), _roof);
    }

    /// <summary>Grenzfrequenz zwischen offen und unter dem Dach, logarithmisch gemischt (klingt gleichmaessiger als linear).</summary>
    public static float RoofCutoff(float openHz, float roofHz, float roof) =>
        Mathf.Exp(Mathf.Lerp(Mathf.Log(openHz), Mathf.Log(roofHz), Mathf.Clamp(roof, 0f, 1f)));

    /// <summary>Tiefpass auf dem Wetter-Bus anlegen (einmal je Bus) und zurueckgeben.</summary>
    private static AudioEffectLowPassFilter? WeatherFilter(string bus)
    {
        var index = AudioServer.GetBusIndex(bus);
        if (index < 0) return null;
        for (var i = 0; i < AudioServer.GetBusEffectCount(index); i++)
            if (AudioServer.GetBusEffect(index, i) is AudioEffectLowPassFilter existing) return existing;
        var filter = new AudioEffectLowPassFilter { CutoffHz = GameData.Tuning.F("audio.ambience.rain.open_cutoff_hz") };
        AudioServer.AddBusEffect(index, filter);
        return filter;
    }

    /// <summary>Blitz: Donner nach der Laufzeit des Schalls (ein Donner zur Zeit).</summary>
    private void OnFlash(float distance)
    {
        if (_thunderIn >= 0f) return;
        var range = GameData.Tuning.FArr("audio.ambience.thunder.delay_s");
        _thunderIn = Mathf.Clamp(distance / GameData.Tuning.F("audio.ambience.thunder.sound_mps"), range[0], range[1]);
    }

    private void OnNotice(string text)
    {
        if (_quiet <= 0f && _noticeIn < 0f) _noticeIn = _noticeDelay;
    }

    /// <summary>Vergleicht den Brandstand mit dem zuletzt gesehenen: neu markiert → Markier-Klang, neu gemeldet → Funk.</summary>
    private void OnFiresChanged()
    {
        if (_fires is null) return;
        var alive = new HashSet<int>();
        foreach (var fire in _fires.Fires)
        {
            alive.Add(fire.Id);
            // Ein Brand, den wir zum ersten Mal sehen (auch beim Beitritt), macht keinen Klang.
            if (_fireSeen.TryGetValue(fire.Id, out var old))
            {
                if (fire.Reported && !old.Reported)
                {
                    Quiet();
                    _radio.Play();
                }
                else if (fire.Marked && !old.Marked) PlayUi(_mark);
            }
            _fireSeen[fire.Id] = (fire.Marked, fire.Reported);
        }
        foreach (var id in _fireSeen.Keys.Where(id => !alive.Contains(id)).ToList()) _fireSeen.Remove(id);
    }

    private void OnSleepChanged()
    {
        if (_sleep is null) return;
        var sleeping = _sleep.LocalSleeping;
        var sinceWake = Mathf.PosMod(TimeService.Instance.Hour - GameData.Tuning.F("time.sleep_wake_hour"), HoursPerDay);
        if (_wasSleeping && !sleeping && sinceWake <= _wakeWindowH) PlayUi(_wake);
        _wasSleeping = sleeping;
    }

    private void PlayUi(AudioStreamPlayer player)
    {
        Quiet();
        player.Play();
    }

    /// <summary>Ein eigener Klang ersetzt den allgemeinen Hinweis-Klang derselben Aktion.</summary>
    private void Quiet()
    {
        _quiet = _noticeQuiet;
        _noticeIn = -1f;
    }

    // ------------------------------------------------------------------ Aufbau

    private float Ground(float x, float z) => _terrain?.HeightAt(x, z) ?? 0f;

    private Layer Loop(string name, string path, string bus)
    {
        var player = new AudioStreamPlayer { Name = name, Stream = Load(GameData.Tuning.S($"{path}.path"), loop: true), Bus = bus };
        AddChild(player);
        return new Layer { Player = player };
    }

    private AudioStreamPlayer OneShot(string name, string file, string bus)
    {
        var player = new AudioStreamPlayer { Name = name, Stream = Load(file, loop: false), Bus = bus };
        AddChild(player);
        return player;
    }

    /// <summary>Der Bach klingt von der Stelle her, die dem Zuhoerer am naechsten liegt; die Quelle gleitet mit, statt zu springen.</summary>
    private void FollowBrook(float delta)
    {
        if (GetViewport().GetCamera3D() is not { } camera) { Burn(_brook, _brookDb, 0f); return; }
        var ear = camera.GlobalPosition;
        var hit = Brook.Nearest(ear.X, ear.Z);
        var near = hit.Index >= 0;
        Burn(_brook, _brookDb, near ? 1f : 0f);
        if (near)
        {
            var goal = Brook.Line[hit.Index] + Vector3.Up * _brookLift;
            _brook.Position = _brookNear ? _brook.Position.MoveToward(goal, _brookFollow * delta) : goal;
        }
        _brookNear = near;
    }

    private AudioStreamPlayer3D Source(string name, string path, string bus, bool loop)
    {
        var t = GameData.Tuning;
        var player = new AudioStreamPlayer3D
        {
            Name = name, Stream = Load(t.S($"{path}.path"), loop), Bus = bus,
            AttenuationModel = AudioStreamPlayer3D.AttenuationModelEnum.InverseDistance,
        };
        if (t.Has($"{path}.unit_size_m")) player.UnitSize = t.F($"{path}.unit_size_m");
        if (t.Has($"{path}.max_distance_m")) player.MaxDistance = t.F($"{path}.max_distance_m");
        AddChild(player);
        return player;
    }

    /// <summary>Laedt eine Audiodatei. Fehlt sie, bleibt der Klang weg (Warnung), das Spiel laeuft weiter.</summary>
    private static AudioStream? Load(string file, bool loop)
    {
        if (!ResourceLoader.Exists(file))
        {
            GD.PushWarning($"[Audio] Datei fehlt: {file}");
            return null;
        }
        var stream = Res.Load<AudioStream>(file);
        // Die Loops tragen ihre Schleife in der WAV-Datei (smpl-Block). Hat der Import sie nicht uebernommen, hier nachholen.
        if (loop && stream is AudioStreamWav { LoopMode: AudioStreamWav.LoopModeEnum.Disabled } wav)
        {
            wav.LoopMode = AudioStreamWav.LoopModeEnum.Forward;
            wav.LoopBegin = 0;
            wav.LoopEnd = Mathf.RoundToInt(wav.GetLength() * wav.MixRate);
        }
        return stream;
    }
}
