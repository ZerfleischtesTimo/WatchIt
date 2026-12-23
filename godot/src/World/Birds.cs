using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>
/// Voegel als reine Deko (<c>tuning.json</c> → <c>birds</c>, GDD Kap. 06): kleine Schwaerme Singvoegel in Wipfelhoehe um Turm und
/// Spieler, die ab und zu auf dem Turm, einer Tannenspitze oder einem Felsen landen, und hoch kreisende Greifvoegel.
/// <b>Nur lokal:</b> nichts davon ist synchronisiert, es gibt keine Kollision, keine RPCs und keinen Einfluss aufs Spiel;
/// jeder Peer sieht seine eigenen Voegel. Eigener Zufallsgenerator, damit der Spielzufall unberuehrt bleibt.
/// Haengt sich per Code an (<see cref="GameWorld"/>). Modelle: <c>tools/blender/assets_birds.py</c>; Front der Modelle ist +Z,
/// +X ist die linke Seite des Vogels. Der Fluegelschlag ist eine Drehung der Fluegelknoten um die Laengsachse (keine Armature);
/// der rechte Fluegel ist dasselbe Modell, um 180 Grad um die Laengsachse gedreht (das Modell ist oben und unten gleich).
/// Tests: <c>--birds-debug</c> (Schwarm, Sitzvogel und Greifvogel direkt vor der Kamera), <c>--no-birds</c>.
/// </summary>
public partial class Birds : Node3D
{
    private const uint WorldLayer = 1;
    private const int FloatsPerInstance = 12; // Transform3D als 3x4, zeilenweise (wie ForestCollision)

    public static Birds? Current { get; private set; }

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath TowerPath = "../World/Tower";
    [Export] public NodePath PlayersPath = "../Players";

    // ------------------------------------------------------------------ Einstellungen
    /// <summary>Alle Werte aus <c>birds.*</c>. <see cref="Load"/> liest jeden Pfad, den der Code braucht (ein fehlender Pfad wirft):
    /// der Selbsttest ruft es auf und prueft damit dieselbe Liste wie das Spiel.</summary>
    public sealed class Config
    {
        public bool Enabled;
        public float PopulationCheck;
        public Dictionary<string, float> Activity = new();

        public string ModelBody = "", ModelWing = "", ModelPerch = "";
        public float Scale;
        public Vector3 WingMount;
        public int MaxCount, FlockMin, FlockMax;
        public float RoamMin, RoamMax, HeightMin, HeightMax, PlayerShare, WaypointReach, WaypointTimeout, LeaderTurn;
        public float SpawnRadius, DespawnRadius, LeaveTimeout;
        public float SpeedMin, SpeedMax, Accel, Cohesion, SpreadSide, SpreadUp, Wander, SeparationDist, SeparationGain, MinClearance;
        public float BankGain, BankMax, BankSmooth;
        public float FlapHz, FlapAngle, FlapOffset, FlapMin, FlapMax, GlideMin, GlideMax, GlideAngle, GlideBlend;
        public float AvoidRadius, AvoidTop, AvoidGain;
        public float LandIntervalMin, LandIntervalMax, LandSearch, TowerWeight, ApproachOut, ApproachUp, ApproachReach;
        public float LandSpeed, LandReach, LandTimeout, BrakePitch;
        public float SitMin, SitMax, IdleMin, IdleMax, LookMin, LookMax, LookS, HopHeight, HopS, PeckAngle, PeckS;
        public int PeckMin, PeckMax;
        public float FleeRadius, FleeChain, FleeDelay;
        public float TakeoffS, TakeoffSpeed, TakeoffClimb, TakeoffFlap;

        public float PerchCheck, SnapUp, SnapDown, NatureRadius;
        public int NatureMax;
        public Vector3[] TowerPerches = System.Array.Empty<Vector3>();
        public (string Prefix, string Model, float Sink)[] Nature = System.Array.Empty<(string, string, float)>();

        public string HawkModel = "";
        public int HawkCount;
        public float HawkScale, HawkJitter, HawkDrift, HawkRadiusMin, HawkRadiusMax, HawkAltMin, HawkAltMax, HawkSpeedMin, HawkSpeedMax;
        public float HawkBank, HawkBob, HawkBobPeriod, HawkRadial, HawkDespawn;

        public int DebugFlockCount;
        public float DebugFlockDistance, DebugFlockHeight, DebugFlockRadius, DebugPerchRange, DebugGroundDistance, DebugHawkHeight, DebugHawkRadius;

        public static Config Load(Tuning t)
        {
            const string s = "birds.small", f = "birds.small.flock", l = "birds.small.land", i = "birds.small.sit", o = "birds.small.takeoff";
            const string p = "birds.perches", h = "birds.hawk", d = "birds.debug";
            (float, float) Range(string path) { var v = t.FArr(path); return (v[0], v[1]); }
            float Deg(string path) => Mathf.DegToRad(t.F(path));
            Vector3 Vec(string path) { var v = t.FArr(path); return new Vector3(v[0], v[1], v[2]); }

            var c = new Config
            {
                Enabled = t.B("birds.enabled"), PopulationCheck = t.F("birds.population_check_s"),
                ModelBody = t.S($"{s}.model_body"), ModelWing = t.S($"{s}.model_wing"), ModelPerch = t.S($"{s}.model_perch"),
                Scale = t.F($"{s}.scale"), WingMount = Vec($"{s}.wing_mount_m"), MaxCount = t.I($"{s}.max_count"),
                PlayerShare = t.F($"{f}.player_share"), WaypointReach = t.F($"{f}.waypoint_reach_m"), WaypointTimeout = t.F($"{f}.waypoint_timeout_s"),
                LeaderTurn = Deg($"{f}.leader_turn_deg_s"), SpawnRadius = t.F($"{f}.spawn_radius_m"), DespawnRadius = t.F($"{f}.despawn_radius_m"),
                LeaveTimeout = t.F($"{f}.leave_timeout_s"),
                Accel = t.F($"{s}.accel_mps2"), Cohesion = t.F($"{s}.cohesion"), Wander = Deg($"{s}.wander_deg_s"),
                SeparationDist = t.F($"{s}.separation_m"), SeparationGain = t.F($"{s}.separation_gain"), MinClearance = t.F($"{s}.min_clearance_m"),
                BankGain = t.F($"{s}.bank_gain"), BankMax = Deg($"{s}.bank_max_deg"), BankSmooth = t.F($"{s}.bank_smooth"),
                FlapHz = t.F($"{s}.flap_hz"), FlapAngle = Deg($"{s}.flap_deg"), FlapOffset = Deg($"{s}.flap_offset_deg"),
                GlideAngle = Deg($"{s}.glide_deg"), GlideBlend = t.F($"{s}.glide_blend"),
                AvoidRadius = t.F($"{s}.avoid_radius_m"), AvoidTop = t.F($"{s}.avoid_top_m"), AvoidGain = t.F($"{s}.avoid_gain"),
                LandSearch = t.F($"{l}.search_radius_m"), TowerWeight = t.F($"{l}.tower_weight"),
                ApproachOut = t.F($"{l}.approach_out_m"), ApproachUp = t.F($"{l}.approach_up_m"), ApproachReach = t.F($"{l}.approach_reach_m"),
                LandSpeed = t.F($"{l}.speed_mps"), LandReach = t.F($"{l}.reach_m"), LandTimeout = t.F($"{l}.timeout_s"), BrakePitch = Deg($"{l}.brake_pitch_deg"),
                LookS = t.F($"{i}.look_s"), HopHeight = t.F($"{i}.hop_height_m"), HopS = t.F($"{i}.hop_s"),
                PeckAngle = Deg($"{i}.peck_deg"), PeckS = t.F($"{i}.peck_s"),
                FleeRadius = t.F($"{i}.flee_radius_m"), FleeChain = t.F($"{i}.flee_chain_m"), FleeDelay = t.F($"{i}.flee_delay_s"),
                TakeoffS = t.F($"{o}.time_s"), TakeoffSpeed = t.F($"{o}.speed_mps"), TakeoffClimb = t.F($"{o}.climb_mps"), TakeoffFlap = t.F($"{o}.flap_factor"),
                PerchCheck = t.F($"{p}.check_s"), SnapUp = t.F($"{p}.snap_up_m"), SnapDown = t.F($"{p}.snap_down_m"),
                NatureRadius = t.F($"{p}.nature_radius_m"), NatureMax = t.I($"{p}.nature_max"),
                HawkModel = t.S($"{h}.model"), HawkCount = t.I($"{h}.count"), HawkScale = t.F($"{h}.scale"),
                HawkJitter = t.F($"{h}.center_jitter_m"), HawkDrift = t.F($"{h}.center_drift_mps"), HawkBank = Deg($"{h}.bank_deg"),
                HawkBob = t.F($"{h}.bob_m"), HawkBobPeriod = t.F($"{h}.bob_period_s"), HawkRadial = t.F($"{h}.radial_mps"), HawkDespawn = t.F($"{h}.despawn_radius_m"),
                DebugFlockCount = t.I($"{d}.flock_count"), DebugFlockDistance = t.F($"{d}.flock_distance_m"), DebugFlockHeight = t.F($"{d}.flock_height_m"),
                DebugFlockRadius = t.F($"{d}.flock_radius_m"), DebugPerchRange = t.F($"{d}.perch_range_m"), DebugGroundDistance = t.F($"{d}.ground_distance_m"),
                DebugHawkHeight = t.F($"{d}.hawk_height_m"), DebugHawkRadius = t.F($"{d}.hawk_radius_m"),
            };
            foreach (var key in t.Keys("birds.activity")) c.Activity[key] = t.F($"birds.activity.{key}");
            var size = t.FArr($"{f}.size");
            (c.FlockMin, c.FlockMax) = ((int)size[0], (int)size[1]);
            (c.RoamMin, c.RoamMax) = Range($"{f}.roam_radius_m");
            (c.HeightMin, c.HeightMax) = Range($"{f}.height_m");
            (c.SpeedMin, c.SpeedMax) = Range($"{s}.speed_mps");
            (c.SpreadSide, c.SpreadUp) = Range($"{s}.spread_m");
            (c.FlapMin, c.FlapMax) = Range($"{s}.flap_s");
            (c.GlideMin, c.GlideMax) = Range($"{s}.glide_s");
            (c.LandIntervalMin, c.LandIntervalMax) = Range($"{l}.interval_s");
            (c.SitMin, c.SitMax) = Range($"{i}.duration_s");
            (c.IdleMin, c.IdleMax) = Range($"{i}.idle_gap_s");
            var look = Range($"{i}.look_deg");
            (c.LookMin, c.LookMax) = (Mathf.DegToRad(look.Item1), Mathf.DegToRad(look.Item2));
            var peck = t.FArr($"{i}.peck_count");
            (c.PeckMin, c.PeckMax) = ((int)peck[0], (int)peck[1]);
            (c.HawkRadiusMin, c.HawkRadiusMax) = Range($"{h}.radius_m");
            (c.HawkAltMin, c.HawkAltMax) = Range($"{h}.altitude_m");
            (c.HawkSpeedMin, c.HawkSpeedMax) = Range($"{h}.speed_mps");
            c.TowerPerches = Enumerable.Range(0, t.Count($"{p}.tower")).Select(k => Vec($"{p}.tower.{k}")).ToArray();
            c.Nature = Enumerable.Range(0, t.Count($"{p}.nature"))
                .Select(k => (t.S($"{p}.nature.{k}.prefix"), t.S($"{p}.nature.{k}.model"), t.F($"{p}.nature.{k}.sink_m"))).ToArray();
            return c;
        }
    }

    // ------------------------------------------------------------------ Reine Funktionen (Selbsttest)
    /// <summary>So viele Singvoegel sollen bei diesem Anteil unterwegs sein.</summary>
    public static int TargetCount(int max, float activity) => Mathf.RoundToInt(max * Mathf.Clamp(activity, 0f, 1f));

    /// <summary>Drehung der beiden Fluegelknoten um die Laengsachse (Z) fuer einen Anstellwinkel (positiv = Spitzen oben).
    /// Der rechte Fluegel ist das um 180 Grad gedrehte linke Modell.</summary>
    public static (float Left, float Right) WingRotations(float angle) => (angle, Mathf.Pi - angle);

    /// <summary>Rollwinkel um die Flugrichtung aus der Querbeschleunigung nach links (m/s²): Linkskurve = negativ = linker Fluegel tief.</summary>
    public static float BankFor(float accelLeft, float gain, float max) => Mathf.Clamp(-gain * accelLeft, -max, max);

    /// <summary>Ausweichen um den Turm: <paramref name="rel"/> = Lage relativ zum Turmfuss. Innerhalb des Zylinders drueckt es nach
    /// aussen und seitlich (in die Richtung, in die der Vogel ohnehin will), sonst null.</summary>
    public static Vector3 TowerAvoid(Vector3 rel, Vector3 desired, float radius, float top, float gain)
    {
        if (rel.Y > top) return Vector3.Zero;
        var flat = new Vector3(rel.X, 0f, rel.Z);
        var dist = flat.Length();
        if (dist >= radius) return Vector3.Zero;
        var outward = dist > 0.01f ? flat / dist : Vector3.Right;
        var tangent = Vector3.Up.Cross(outward);
        if (desired.Dot(tangent) < 0f) tangent = -tangent;
        return (outward + tangent) * ((radius - dist) * gain);
    }

    // ------------------------------------------------------------------ Zustand
    private sealed class Perch
    {
        public Vector3 Pos, Local, Out;
        public bool Tower, House, Valid;
        public Bird? User;
    }

    private enum State { Flying, Approach, Final, Perched }
    private enum Idle { None, Look, Hop, Peck }

    private sealed class Bird
    {
        public Node3D Root = null!, FlyRoot = null!, PerchRoot = null!, WingL = null!, WingR = null!;
        public Flock Flock = null!;
        public State State;
        public Vector3 Pos, Vel;
        public Basis Facing = Basis.Identity;
        public float Roll, StateTime, LandIn;
        public float OffsetAngle, OffsetRadius, OffsetHeight, WanderSign;
        public float FlapPhase, FlapTimer, GlideMix;
        public bool Gliding;
        public float Burst, BurstSpeed;
        public Vector3 BurstDir;
        public Perch? Perch;
        // Sitzen
        public float SitLeft, IdleIn, Yaw, YawFrom, YawTo, ActionT, FleeIn = -1f;
        public Idle Action;
        public int PecksLeft;
        public bool Frozen;
        public Vector3 FleeFrom;
    }

    private sealed class Flock
    {
        public readonly List<Bird> Birds = new();
        public Vector3 Center, Vel, Waypoint, PinPoint;
        public float Speed, WaypointTime, LeaveTime;
        public bool Leaving, Pinned;
    }

    private sealed class Hawk
    {
        public Node3D Root = null!;
        public Vector3 Center, Drift, Last;
        public float Radius, TargetRadius, Altitude, Angle, Dir, Speed, BobPhase, BaseY;
        public bool Leaving, Pinned, Placed;
    }

    private Config _c = null!;
    private readonly RandomNumberGenerator _rng = new();
    private readonly List<Perch> _perches = new();
    private readonly List<Flock> _flocks = new();
    private readonly List<Hawk> _hawks = new();
    private readonly List<Vector3> _playerHeads = new();
    private PackedScene? _body, _wing, _perchModel, _hawkModel;
    private Node3D? _tower;
    private Node? _players;
    private TerrainSampler? _terrain;
    private float _perchCheckIn, _populationIn;
    private bool _natureDone, _perchesReady, _initialDone, _debug, _debugDone;

    public override void _Ready()
    {
        Current = this;
        _c = Config.Load(GameData.Tuning);
        if (!_c.Enabled || CmdArgs.Has("no-birds"))
        {
            SetProcess(false);
            SetPhysicsProcess(false);
            GD.Print("[Voegel] abgeschaltet");
            return;
        }
        _rng.Randomize();
        _tower = GetNodeOrNull<Node3D>(TowerPath);
        _players = GetNodeOrNull(PlayersPath);
        if (GetNodeOrNull(WorldPath) is { } world) _terrain = TerrainSampler.Find(world);
        _debug = OS.IsDebugBuild() && CmdArgs.Has("birds-debug");

        if (ModelLib.Exists(_c.ModelBody) && ModelLib.Exists(_c.ModelWing) && ModelLib.Exists(_c.ModelPerch))
        {
            _body = Res.Load<PackedScene>(ModelLib.Path(_c.ModelBody));
            _wing = Res.Load<PackedScene>(ModelLib.Path(_c.ModelWing));
            _perchModel = Res.Load<PackedScene>(ModelLib.Path(_c.ModelPerch));
        }
        if (ModelLib.Exists(_c.HawkModel)) _hawkModel = Res.Load<PackedScene>(ModelLib.Path(_c.HawkModel));
        if (_body is null || _hawkModel is null)
            GD.Print($"[Voegel] Modelle fehlen (Singvogel {(_body is null ? "nein" : "ja")}, Greifvogel {(_hawkModel is null ? "nein" : "ja")}): diese Art entfaellt");

        foreach (var local in _c.TowerPerches)
        {
            var flat = new Vector3(local.X, 0f, local.Z);
            _perches.Add(new Perch { Tower = true, Local = local, Out = flat.Length() > _c.ApproachReach ? flat.Normalized() : Vector3.Zero });
        }
    }

    public override void _ExitTree()
    {
        if (Current == this) Current = null;
    }

    /// <summary>Kurzfassung fuer Logs und Tests.</summary>
    public string Describe() =>
        $"flocks={_flocks.Count} birds={_flocks.Sum(f => f.Birds.Count)} perched={_flocks.Sum(f => f.Birds.Count(b => b.State == State.Perched))} " +
        $"hawks={_hawks.Count} perches={_perches.Count(p => p.Valid)}/{_perches.Count}";

    // Klang ist nur vorbereitet (nichts wird abgespielt): Hier dockt der AudioService spaeter an, analog zum Eulenruf
    // (audio.ambience.owl): ein Ruf an einem sitzenden Vogel bzw. ein Flattern beim Aufscheuchen.
    /// <summary>Orte der gerade sitzenden Singvoegel (fuer spaetere Vogelrufe als 3D-Quelle).</summary>
    public IEnumerable<Vector3> PerchedPositions() => _flocks.SelectMany(f => f.Birds).Where(b => b.State == State.Perched).Select(b => b.Pos);

    /// <summary>Ein sitzender Vogel wurde von einem Spieler aufgescheucht (Ort des Vogels); fuer ein spaeteres Flattergeraeusch.</summary>
    public event System.Action<Vector3>? Flushed;

    // ------------------------------------------------------------------ Landeplaetze
    public override void _PhysicsProcess(double delta)
    {
        if (!_natureDone)
        {
            _natureDone = true;
            CollectNature();
        }
        _perchCheckIn -= (float)delta;
        if (_perchCheckIn > 0f) return;
        _perchCheckIn = _c.PerchCheck;
        CheckTowerPerches();
        CheckHouses();
        if (_perchesReady) return;
        _perchesReady = true;
        GD.Print($"[Voegel] Landeplaetze: Turm {_perches.Count(p => p.Tower && p.Valid)}/{_perches.Count(p => p.Tower)} gueltig, Natur {_perches.Count(p => !p.Tower)}");
    }

    /// <summary>Turm-Landeplaetze gegen die Kollision pruefen: steht dort ein Bauteil (Gelaender, Dach, Antenne), sitzt der Vogel auf
    /// dessen Oberflaeche; fehlt es (Ruine, abgebaut), gilt der Platz nicht. Strahlen nur hier im Physikschritt.</summary>
    private void CheckTowerPerches()
    {
        if (_tower is null || !IsInstanceValid(_tower)) { foreach (var p in _perches.Where(p => p.Tower)) p.Valid = false; return; }
        var space = GetWorld3D().DirectSpaceState;
        var xf = _tower.GlobalTransform;
        var up = xf.Basis.Y.Normalized();
        foreach (var p in _perches)
        {
            if (!p.Tower) continue;
            var at = xf * p.Local;
            var hit = space.IntersectRay(PhysicsRayQueryParameters3D.Create(at + up * _c.SnapUp, at - up * _c.SnapDown, WorldLayer));
            p.Valid = hit.Count > 0;
            if (!p.Valid) continue;
            p.Pos = hit["position"].AsVector3();
            p.Out = (xf.Basis * new Vector3(p.Local.X, 0f, p.Local.Z)) is var o && o.Length() > _c.ApproachReach ? o.Normalized() : Vector3.Zero;
        }
    }

    /// <summary>Tannenspitzen, Felsen und Findlinge im Umkreis des Turms: der hoechste Punkt des Modells je Instanz.</summary>
    private void CollectNature()
    {
        var t = GameData.Tuning;
        var center = _tower?.GlobalPosition ?? Vector3.Zero;
        var found = new List<(float Dist, Vector3 Pos)>();
        var tops = new Dictionary<string, Vector3?>();
        foreach (var node in GetParent().FindChildren("*", nameof(MultiMeshInstance3D), true, false).OfType<MultiMeshInstance3D>())
        {
            if (node.Multimesh is not { } mm) continue;
            var name = node.Name.ToString();
            var k = System.Array.FindIndex(_c.Nature, n => name.StartsWith(n.Prefix));
            if (k < 0) continue;
            var (_, model, sink) = _c.Nature[k];
            if (!tops.TryGetValue(model, out var top))
                tops[model] = top = TopVertex(model.Length > 0 ? Scatter.LoadMesh(model).Mesh ?? mm.Mesh : mm.Mesh);
            if (top is not { } apex) continue;
            foreach (var xf in Instances(node, mm))
            {
                var scale = xf.Basis.Y.Length();
                if (scale < 0.01f || Pond.InClear(t, xf.Origin.X, xf.Origin.Z)) continue;   // im Weiher entfernte Baeume
                var dist = new Vector2(xf.Origin.X - center.X, xf.Origin.Z - center.Z).Length();
                if (dist < _c.NatureRadius) found.Add((dist, xf * apex - Vector3.Up * (sink * scale)));
            }
        }
        // Gleichmaessig ueber den Umkreis ausduennen statt nur die naechsten zu nehmen.
        found.Sort((a, b) => a.Dist.CompareTo(b.Dist));
        var step = Mathf.Max(1, Mathf.CeilToInt(found.Count / (float)Mathf.Max(1, _c.NatureMax)));
        for (var i = 0; i < found.Count; i += step) _perches.Add(new Perch { Pos = found[i].Pos, Valid = true });
    }

    private static Vector3? TopVertex(Mesh? mesh)
    {
        if (mesh is null) return null;
        Vector3? top = null;
        for (var s = 0; s < mesh.GetSurfaceCount(); s++)
        {
            var arrays = mesh.SurfaceGetArrays(s);
            if (arrays.Count <= (int)Mesh.ArrayType.Vertex) continue;   // ohne Renderer koennen die Daten fehlen
            foreach (var v in arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array())
                if (top is not { } best || v.Y > best.Y) top = v;
        }
        return top;
    }

    /// <summary>Welt-Transformationen aller Instanzen aus dem Rohpuffer des MultiMesh.</summary>
    private static IEnumerable<Transform3D> Instances(MultiMeshInstance3D node, MultiMesh mm)
    {
        if (mm.TransformFormat != MultiMesh.TransformFormatEnum.Transform3D) yield break;
        var buffer = mm.Buffer;
        var stride = FloatsPerInstance + (mm.UseColors ? 4 : 0) + (mm.UseCustomData ? 4 : 0);
        var parent = node.GlobalTransform;
        for (var o = 0; o + FloatsPerInstance <= buffer.Length; o += stride)
        {
            var basis = new Basis(
                new Vector3(buffer[o], buffer[o + 4], buffer[o + 8]),
                new Vector3(buffer[o + 1], buffer[o + 5], buffer[o + 9]),
                new Vector3(buffer[o + 2], buffer[o + 6], buffer[o + 10]));
            yield return parent * new Transform3D(basis, new Vector3(buffer[o + 3], buffer[o + 7], buffer[o + 11]));
        }
    }

    // ------------------------------------------------------------------ Ablauf
    public override void _Process(double delta)
    {
        var dt = (float)delta;
        if (dt <= 0f || GetViewport()?.GetCamera3D() is not { } cam) return;
        var camPos = cam.GlobalPosition;
        var towerPos = _tower is not null && IsInstanceValid(_tower) ? _tower.GlobalPosition : camPos;

        _playerHeads.Clear();
        if (_players is not null)
            foreach (var p in _players.GetChildren().OfType<PlayerController>())
                _playerHeads.Add(p.Camera?.GlobalPosition ?? p.GlobalPosition);

        _populationIn -= dt;
        if (_populationIn <= 0f)
        {
            _populationIn = _c.PopulationCheck;
            Populate(camPos, towerPos);
        }
        if (_debug && !_debugDone && _perchesReady) SetupDebug(cam, towerPos);

        for (var i = _flocks.Count - 1; i >= 0; i--)
        {
            var flock = _flocks[i];
            UpdateFlock(flock, dt, camPos, towerPos);
            if (flock.Leaving && (flock.Center.DistanceTo(camPos) > _c.DespawnRadius || flock.LeaveTime > _c.LeaveTimeout))
            {
                foreach (var b in flock.Birds) Remove(b);
                _flocks.RemoveAt(i);
                continue;
            }
            foreach (var b in flock.Birds) UpdateBird(b, dt, towerPos);
        }
        for (var i = _hawks.Count - 1; i >= 0; i--)
        {
            var hawk = _hawks[i];
            UpdateHawk(hawk, dt, towerPos);
            if (!hawk.Leaving || hawk.Radius < _c.HawkDespawn - 1f) continue;
            hawk.Root.QueueFree();
            _hawks.RemoveAt(i);
        }
    }

    /// <summary>Anteil der Hoechstzahl jetzt: nach Tagesphase, bei Regen weniger (<c>birds.rain_cut</c>, die Schwaerme ziehen nach und nach ab).</summary>
    private float Activity() => TimeService.Instance is { } time
        ? _c.Activity.GetValueOrDefault(time.Phase, 0f) * (1f - Mathf.Clamp(DayLight.WeatherLookNow().Rain, 0f, 1f) * GameData.Tuning.F("birds.rain_cut"))
        : 0f;

    /// <summary>Bestand an die Tagesphase anpassen: je Pruefung hoechstens ein Schwarm dazu oder weg (ausser beim Start).</summary>
    private void Populate(Vector3 camPos, Vector3 towerPos)
    {
        var activity = Activity();
        if (_body is not null)
        {
            var target = TargetCount(Mathf.RoundToInt(_c.MaxCount * (CozyService.Current?.BirdsFactor ?? 1f)), activity);
            int Count() => _flocks.Where(f => !f.Leaving && !f.Pinned).Sum(f => f.Birds.Count);
            do
            {
                var current = Count();
                if (current + _c.FlockMin > target) break;
                SpawnFlock(Mathf.Max(1, Mathf.Min(_rng.RandiRange(_c.FlockMin, _c.FlockMax), target - current)), !_initialDone, camPos, towerPos);
            } while (!_initialDone);
            if (_flocks.LastOrDefault(f => !f.Leaving && !f.Pinned) is { } extra && (target == 0 || Count() - extra.Birds.Count >= target))
            {
                extra.Leaving = true;
                extra.Waypoint = Waypoint(extra, camPos, towerPos);
            }
        }
        if (_hawkModel is not null)
        {
            var target = activity > 0f ? _c.HawkCount : 0;
            var current = _hawks.Count(h => !h.Leaving && !h.Pinned);
            if (current < target) SpawnHawk(towerPos, !_initialDone);
            else if (current > target && _hawks.LastOrDefault(h => !h.Leaving && !h.Pinned) is { } extra)
            {
                extra.Leaving = true;
                extra.TargetRadius = _c.HawkDespawn;
            }
            while (!_initialDone && _hawks.Count(h => !h.Pinned) < target) SpawnHawk(towerPos, true);
        }
        _initialDone = true;
    }

    // ------------------------------------------------------------------ Schwarm
    private Flock SpawnFlock(int size, bool near, Vector3 camPos, Vector3 towerPos, Vector3? pin = null)
    {
        var flock = new Flock { Speed = _rng.RandfRange(_c.SpeedMin, (_c.SpeedMin + _c.SpeedMax) / 2f), Pinned = pin is not null, PinPoint = pin ?? Vector3.Zero };
        if (pin is { } at) flock.Center = at;
        else if (near) flock.Center = Waypoint(flock, camPos, towerPos);
        else
        {
            var a = _rng.RandfRange(0f, Mathf.Tau);
            var p = camPos + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * _c.SpawnRadius;
            flock.Center = new Vector3(p.X, Ground(p.X, p.Z, camPos.Y) + _c.HeightMax, p.Z);
        }
        flock.Waypoint = Waypoint(flock, camPos, towerPos);
        var dir = flock.Waypoint - flock.Center;
        flock.Vel = (dir.LengthSquared() > 0.01f ? dir.Normalized() : Vector3.Forward) * flock.Speed;
        for (var i = 0; i < size; i++)
        {
            var b = NewBird(flock);
            b.Pos = flock.Center + Offset(b);
            b.Vel = flock.Vel;
            b.LandIn = _rng.RandfRange(_c.LandIntervalMin, _c.LandIntervalMax) * (near ? _rng.Randf() : 1f);
            Pose(b, 0f);
        }
        _flocks.Add(flock);
        return flock;
    }

    private Bird NewBird(Flock flock)
    {
        var b = new Bird
        {
            Flock = flock, Root = new Node3D { Name = "Bird" }, FlyRoot = new Node3D { Name = "Fly", Scale = Vector3.One * _c.Scale },
            WingL = new Node3D { Name = "WingL", Position = _c.WingMount },
            WingR = new Node3D { Name = "WingR", Position = new Vector3(-_c.WingMount.X, _c.WingMount.Y, _c.WingMount.Z) },
            OffsetAngle = _rng.RandfRange(0f, Mathf.Tau), OffsetRadius = _rng.RandfRange(0.3f, 1f), OffsetHeight = _rng.RandfRange(-1f, 1f),
            WanderSign = _rng.Randf() < 0.5f ? -1f : 1f, FlapPhase = _rng.RandfRange(0f, Mathf.Tau), FlapTimer = _rng.RandfRange(_c.FlapMin, _c.FlapMax),
        };
        b.PerchRoot = _perchModel!.Instantiate<Node3D>();
        b.PerchRoot.Scale = Vector3.One * _c.Scale;
        b.PerchRoot.Visible = false;
        b.FlyRoot.AddChild(_body!.Instantiate<Node3D>());
        b.WingL.AddChild(_wing!.Instantiate<Node3D>());
        b.WingR.AddChild(_wing.Instantiate<Node3D>());
        b.FlyRoot.AddChild(b.WingL);
        b.FlyRoot.AddChild(b.WingR);
        b.Root.AddChild(b.FlyRoot);
        b.Root.AddChild(b.PerchRoot);
        AddChild(b.Root);
        flock.Birds.Add(b);
        return b;
    }

    private void Remove(Bird b)
    {
        if (b.Perch is { } perch && perch.User == b) perch.User = null;
        b.Root.QueueFree();
    }

    private float Ground(float x, float z, float fallback) => _terrain?.HeightAt(x, z) ?? fallback;

    /// <summary>Platz des Vogels relativ zur Schwarmmitte (wandert langsam im Kreis).</summary>
    private Vector3 Offset(Bird b) => new(
        Mathf.Cos(b.OffsetAngle) * _c.SpreadSide * b.OffsetRadius, b.OffsetHeight * _c.SpreadUp, Mathf.Sin(b.OffsetAngle) * _c.SpreadSide * b.OffsetRadius);

    private Vector3 Waypoint(Flock flock, Vector3 camPos, Vector3 towerPos)
    {
        var a = _rng.RandfRange(0f, Mathf.Tau);
        var dir = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
        if (flock.Pinned)
            return flock.PinPoint + dir * _rng.RandfRange(0f, _c.DebugFlockRadius) + Vector3.Up * (_rng.RandfRange(-1f, 1f) * _c.DebugFlockHeight);
        if (flock.Leaving)
        {
            var away = new Vector3(flock.Center.X - camPos.X, 0f, flock.Center.Z - camPos.Z);
            var p = camPos + (away.LengthSquared() > 1f ? away.Normalized() : dir) * (_c.DespawnRadius + _c.SpawnRadius);
            return new Vector3(p.X, Ground(p.X, p.Z, camPos.Y) + _c.HeightMax, p.Z);
        }
        var anchor = _rng.Randf() < _c.PlayerShare ? camPos : towerPos;
        var q = anchor + dir * _rng.RandfRange(_c.RoamMin, _c.RoamMax);
        return new Vector3(q.X, Ground(q.X, q.Z, anchor.Y) + _rng.RandfRange(_c.HeightMin, _c.HeightMax), q.Z);
    }

    private void UpdateFlock(Flock flock, float dt, Vector3 camPos, Vector3 towerPos)
    {
        flock.WaypointTime += dt;
        if (flock.Leaving) flock.LeaveTime += dt;
        var to = flock.Waypoint - flock.Center;
        if (!flock.Leaving && (to.Length() < (flock.Pinned ? _c.ApproachReach : _c.WaypointReach) || flock.WaypointTime > _c.WaypointTimeout))
        {
            flock.Waypoint = Waypoint(flock, camPos, towerPos);
            flock.WaypointTime = 0f;
            to = flock.Waypoint - flock.Center;
        }
        var cur = flock.Vel.Normalized();
        if (to.LengthSquared() > 0.0001f)
        {
            var want = to.Normalized();
            var angle = cur.AngleTo(want);
            if (angle > 0.0001f)
            {
                var axis = cur.Cross(want);
                axis = axis.LengthSquared() > 0.000001f ? axis.Normalized() : Vector3.Up;
                // Angepinnt (Test) dreht der Schwarm enger, damit er im kleinen Umkreis bleibt.
                var turn = flock.Pinned ? flock.Speed / Mathf.Max(_c.DebugFlockRadius / 2f, 0.5f) : _c.LeaderTurn;
                cur = cur.Rotated(axis, Mathf.Min(angle, turn * dt)).Normalized();
            }
        }
        flock.Vel = cur * flock.Speed;
        flock.Center += flock.Vel * dt;
        if (_terrain is not null && !flock.Pinned)
            flock.Center.Y = Mathf.Max(flock.Center.Y, _terrain.HeightAt(flock.Center.X, flock.Center.Z) + _c.MinClearance);
    }

    // ------------------------------------------------------------------ Singvogel
    private void UpdateBird(Bird b, float dt, Vector3 towerPos)
    {
        b.StateTime += dt;
        switch (b.State)
        {
            case State.Flying: Fly(b, dt, towerPos); break;
            case State.Approach: Approach(b, dt, towerPos); break;
            case State.Final: Final(b, dt); break;
            case State.Perched: Sit(b, dt); break;
        }
    }

    private void Fly(Bird b, float dt, Vector3 towerPos)
    {
        var flock = b.Flock;
        Vector3 desired;
        var flap = 1f;
        if (b.Burst > 0f)
        {
            b.Burst -= dt;
            desired = b.BurstDir * b.BurstSpeed + Vector3.Up * _c.TakeoffClimb;
            flap = _c.TakeoffFlap;
        }
        else
        {
            b.OffsetAngle += _c.Wander * b.WanderSign * dt;
            desired = flock.Vel + (flock.Center + Offset(b) - b.Pos) * _c.Cohesion;
            foreach (var o in flock.Birds)
            {
                if (o == b || o.State == State.Perched) continue;
                var d = b.Pos - o.Pos;
                var len = d.Length();
                if (len < _c.SeparationDist && len > 0.001f) desired += d / len * ((_c.SeparationDist - len) * _c.SeparationGain);
            }
            if (!flock.Pinned) desired += TowerAvoid(b.Pos - towerPos, desired, _c.AvoidRadius, _c.AvoidTop, _c.AvoidGain);
            var speed = desired.Length();
            desired = speed > 0.001f ? desired / speed * Mathf.Clamp(speed, _c.SpeedMin, _c.SpeedMax) : b.Facing.Z * _c.SpeedMin;

            if (!flock.Leaving && !flock.Pinned && _perchesReady && (b.LandIn -= dt) <= 0f)
                b.LandIn = _rng.RandfRange(_c.LandIntervalMin, _c.LandIntervalMax) * (TryLand(b) ? 1f : _rng.Randf());
        }
        Steer(b, desired, dt, flap, b.Burst <= 0f);
    }

    /// <summary>Geschwindigkeit mit begrenzter Beschleunigung zum Wunsch fuehren, Lage und Fluegel nachziehen.</summary>
    private void Steer(Bird b, Vector3 desired, float dt, float flap, bool mayGlide)
    {
        var dv = desired - b.Vel;
        var max = _c.Accel * dt;
        if (dv.Length() > max) dv = dv.Normalized() * max;
        b.Vel += dv;
        b.Pos += b.Vel * dt;
        if (_terrain is not null && !b.Flock.Pinned)
        {
            var floor = _terrain.HeightAt(b.Pos.X, b.Pos.Z) + _c.MinClearance;
            if (b.Pos.Y < floor && b.State == State.Flying) { b.Pos.Y = floor; b.Vel.Y = Mathf.Max(b.Vel.Y, 0f); }
        }

        var speed = b.Vel.Length();
        if (speed > 0.05f && Mathf.Abs(b.Vel.Y) < speed * 0.99f)
        {
            var fwd = b.Vel / speed;
            var left = Vector3.Up.Cross(fwd).Normalized();
            b.Roll = Mathf.Lerp(b.Roll, BankFor(dv.Dot(left) / dt, _c.BankGain, _c.BankMax), Mathf.Min(1f, _c.BankSmooth * dt));
            b.Facing = Basis.LookingAt(fwd, Vector3.Up, true) * new Basis(Vector3.Back, b.Roll);
        }

        if (!mayGlide || b.Vel.Y > _c.TakeoffClimb / 2f) b.Gliding = false;
        else if ((b.FlapTimer -= dt) <= 0f)
        {
            b.Gliding = !b.Gliding;
            b.FlapTimer = b.Gliding ? _rng.RandfRange(_c.GlideMin, _c.GlideMax) : _rng.RandfRange(_c.FlapMin, _c.FlapMax);
        }
        Pose(b, dt, flap);
    }

    /// <summary>Knoten setzen: Lage, Fluegelschlag (oder Gleitstellung), sichtbares Modell.</summary>
    private void Pose(Bird b, float dt, float flap = 1f)
    {
        b.FlapPhase = Mathf.PosMod(b.FlapPhase + _c.FlapHz * flap * Mathf.Tau * dt, Mathf.Tau);
        b.GlideMix = Mathf.MoveToward(b.GlideMix, b.Gliding ? 1f : 0f, _c.GlideBlend * dt);
        var (l, r) = WingRotations(Mathf.Lerp(_c.FlapOffset + Mathf.Sin(b.FlapPhase) * _c.FlapAngle, _c.GlideAngle, b.GlideMix));
        b.WingL.Rotation = new Vector3(0f, 0f, l);
        b.WingR.Rotation = new Vector3(0f, 0f, r);
        b.Root.Transform = new Transform3D(b.Facing, b.Pos);
    }

    private bool TryLand(Bird b)
    {
        Perch? pick = null;
        var total = 0f;
        foreach (var p in _perches)
        {
            if (!p.Valid || p.User is not null || p.Pos.DistanceTo(b.Pos) > _c.LandSearch) continue;
            if (_playerHeads.Any(h => h.DistanceTo(p.Pos) < _c.FleeRadius + _c.FleeChain)) continue;   // nicht vor die Nase des Spielers
            var w = p.House ? GameData.Tuning.F("birds.house_weight") : p.Tower ? _c.TowerWeight : 1f;
            total += w;
            if (_rng.Randf() * total < w) pick = p;   // gewichtete Auswahl in einem Durchgang
        }
        if (pick is null) return false;
        pick.User = b;
        b.Perch = pick;
        b.State = State.Approach;
        b.StateTime = 0f;
        return true;
    }

    private void AbortLanding(Bird b)
    {
        if (b.Perch is { } perch && perch.User == b) perch.User = null;
        b.Perch = null;
        b.State = State.Flying;
        b.LandIn = _rng.RandfRange(_c.LandIntervalMin, _c.LandIntervalMax);
    }

    /// <summary>Zum Anflugpunkt vor und ueber dem Platz; je naeher, desto langsamer (sonst kreist der Vogel um den Punkt).</summary>
    private void Approach(Bird b, float dt, Vector3 towerPos)
    {
        var perch = b.Perch!;
        if (!perch.Valid || b.StateTime > _c.LandTimeout || b.Flock.Leaving) { AbortLanding(b); return; }
        var to = perch.Pos + perch.Out * _c.ApproachOut + Vector3.Up * _c.ApproachUp - b.Pos;
        var dist = to.Length();
        if (dist < _c.ApproachReach) { b.State = State.Final; return; }
        var desired = to / dist * Mathf.Clamp(dist, _c.LandSpeed, _c.SpeedMax);
        desired += TowerAvoid(b.Pos - towerPos, desired, _c.AvoidRadius, _c.AvoidTop, _c.AvoidGain) * Mathf.Clamp(dist / _c.AvoidRadius, 0f, 1f);
        Steer(b, desired, dt, 1f, false);
    }

    /// <summary>Endanflug: gerade auf den Platz, aufgerichtet und mit schnellem Fluegelschlag.</summary>
    private void Final(Bird b, float dt)
    {
        var perch = b.Perch!;
        if (!perch.Valid || b.StateTime > _c.LandTimeout) { AbortLanding(b); return; }
        var to = perch.Pos - b.Pos;
        var dist = to.Length();
        if (dist <= Mathf.Max(_c.LandReach, _c.LandSpeed * dt)) { Land(b); return; }
        b.Vel = to / dist * _c.LandSpeed;
        b.Pos += b.Vel * dt;
        var flat = new Vector3(to.X, 0f, to.Z);
        if (flat.LengthSquared() > 0.0004f)
        {
            b.Roll = Mathf.Lerp(b.Roll, 0f, Mathf.Min(1f, _c.BankSmooth * dt));
            b.Facing = Basis.LookingAt(flat.Normalized(), Vector3.Up, true) * new Basis(Vector3.Back, b.Roll) * new Basis(Vector3.Right, -_c.BrakePitch);
        }
        b.Gliding = false;
        Pose(b, dt, _c.TakeoffFlap);
    }

    private void Land(Bird b)
    {
        b.State = State.Perched;
        b.StateTime = 0f;
        b.Yaw = Mathf.Atan2(b.Facing.Z.X, b.Facing.Z.Z);
        b.SitLeft = _rng.RandfRange(_c.SitMin, _c.SitMax);
        b.IdleIn = _rng.RandfRange(_c.IdleMin, _c.IdleMax);
        b.Action = Idle.None;
        b.FleeIn = -1f;
        b.FlyRoot.Visible = false;
        b.PerchRoot.Visible = true;
        Sit(b, 0f);
    }

    /// <summary>Sitzen: Kopf drehen (der ganze Vogel dreht ruckartig), huepfen, picken; auffliegen, wenn ein Spieler zu nah kommt.</summary>
    private void Sit(Bird b, float dt)
    {
        var perch = b.Perch!;
        if (!b.Frozen)
        {
            b.SitLeft -= dt;
            if (b.FleeIn >= 0f && (b.FleeIn -= dt) < 0f) { Flee(b, b.FleeFrom, false); return; }
            foreach (var head in _playerHeads)
            {
                if (head.DistanceTo(perch.Pos) >= _c.FleeRadius) continue;
                Flee(b, head, true);
                return;
            }
            if (!perch.Valid || b.SitLeft <= 0f || b.Flock.Leaving) { TakeOff(b, null, _c.TakeoffSpeed); return; }
        }

        float pitch = 0f, hop = 0f;
        if (b.Action == Idle.None)
        {
            if ((b.IdleIn -= dt) <= 0f)
            {
                var roll = _rng.Randf();
                var sign = _rng.Randf() < 0.5f ? -1f : 1f;
                b.Action = roll < 0.5f ? Idle.Look : roll < 0.75f ? Idle.Hop : Idle.Peck;
                b.ActionT = 0f;
                b.YawFrom = b.Yaw;
                b.YawTo = b.Yaw + (b.Action == Idle.Look ? sign * _rng.RandfRange(_c.LookMin, _c.LookMax) : b.Action == Idle.Hop ? sign * _rng.RandfRange(0f, _c.LookMin) : 0f);
                b.PecksLeft = _rng.RandiRange(_c.PeckMin, _c.PeckMax);
            }
        }
        else
        {
            b.ActionT += dt;
            var k = Mathf.Clamp(b.ActionT / (b.Action == Idle.Look ? _c.LookS : b.Action == Idle.Hop ? _c.HopS : _c.PeckS), 0f, 1f);
            b.Yaw = Mathf.Lerp(b.YawFrom, b.YawTo, Mathf.SmoothStep(0f, 1f, k));
            if (b.Action == Idle.Hop) hop = _c.HopHeight * 4f * k * (1f - k);
            if (b.Action == Idle.Peck) pitch = _c.PeckAngle * Mathf.Sin(Mathf.Pi * k);
            if (k >= 1f)
            {
                if (b.Action == Idle.Peck && --b.PecksLeft > 0) b.ActionT = 0f;
                else
                {
                    b.Action = Idle.None;
                    b.IdleIn = _rng.RandfRange(_c.IdleMin, _c.IdleMax);
                }
            }
        }
        b.Pos = perch.Pos;
        b.Facing = new Basis(Vector3.Up, b.Yaw);
        b.Root.Transform = new Transform3D(b.Facing * new Basis(Vector3.Right, pitch), perch.Pos + Vector3.Up * hop);
    }

    /// <summary>Aufflattern weg vom Spieler; sitzende Nachbarn fliegen kurz danach mit auf.</summary>
    private void Flee(Bird b, Vector3 from, bool chain)
    {
        var at = b.Pos;
        var away = new Vector3(at.X - from.X, 0f, at.Z - from.Z);
        TakeOff(b, away.LengthSquared() > 0.0001f ? away.Normalized() : null, _c.SpeedMax);
        if (!chain) return;
        Flushed?.Invoke(at);
        foreach (var o in _flocks.SelectMany(f => f.Birds))
        {
            if (o.State != State.Perched || o.Frozen || o.FleeIn >= 0f || o.Pos.DistanceTo(at) > _c.FleeChain) continue;
            o.FleeIn = _rng.RandfRange(0f, _c.FleeDelay);
            o.FleeFrom = from;
        }
    }

    private void TakeOff(Bird b, Vector3? dir, float speed)
    {
        var perch = b.Perch;
        if (dir is null)
        {
            var a = _rng.RandfRange(0f, Mathf.Tau);
            dir = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
            // Vom Turm weg nach aussen (hoechstens 60 Grad daneben), nicht durch die Kabine.
            if (perch is { Out: var o } && o != Vector3.Zero) dir = o.Rotated(Vector3.Up, _rng.RandfRange(-Mathf.Pi / 3f, Mathf.Pi / 3f));
        }
        if (perch is not null && perch.User == b) perch.User = null;
        b.Perch = null;
        b.State = State.Flying;
        b.StateTime = 0f;
        b.BurstDir = dir.Value;
        b.BurstSpeed = speed;
        b.Burst = _c.TakeoffS;
        b.Vel = Vector3.Up * _c.TakeoffClimb;
        b.Facing = Basis.LookingAt(dir.Value, Vector3.Up, true);
        b.Roll = 0f;
        b.Gliding = false;
        b.GlideMix = 0f;
        b.FleeIn = -1f;
        b.LandIn = _rng.RandfRange(_c.LandIntervalMin, _c.LandIntervalMax);
        b.FlyRoot.Visible = true;
        b.PerchRoot.Visible = false;
        Pose(b, 0f);
    }

    // ------------------------------------------------------------------ Greifvogel
    private Hawk SpawnHawk(Vector3 towerPos, bool inPlace, Vector3? pin = null, float pinRadius = 0f)
    {
        var a = _rng.RandfRange(0f, Mathf.Tau);
        var hawk = new Hawk
        {
            Root = _hawkModel!.Instantiate<Node3D>(), Pinned = pin is not null,
            Center = pin ?? towerPos + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * _rng.RandfRange(0f, _c.HawkJitter),
            TargetRadius = pin is not null ? pinRadius : _rng.RandfRange(_c.HawkRadiusMin, _c.HawkRadiusMax),
            Altitude = pin is not null ? 0f : _rng.RandfRange(_c.HawkAltMin, _c.HawkAltMax),
            Angle = _rng.RandfRange(0f, Mathf.Tau), Dir = _rng.Randf() < 0.5f ? -1f : 1f,
            Speed = _rng.RandfRange(_c.HawkSpeedMin, _c.HawkSpeedMax), BobPhase = _rng.RandfRange(0f, Mathf.Tau),
            BaseY = pin?.Y ?? towerPos.Y,
        };
        var d = _rng.RandfRange(0f, Mathf.Tau);
        hawk.Drift = pin is not null ? Vector3.Zero : new Vector3(Mathf.Cos(d), 0f, Mathf.Sin(d)) * _c.HawkDrift;
        hawk.Radius = inPlace ? hawk.TargetRadius : _c.HawkDespawn;
        hawk.Root.Name = "Hawk";
        hawk.Root.Scale = Vector3.One * _c.HawkScale;
        AddChild(hawk.Root);
        _hawks.Add(hawk);
        UpdateHawk(hawk, 0f, towerPos);
        return hawk;
    }

    /// <summary>Langsamer Kreis hoch ueber dem Turm; die Kreismitte wandert, die Hoehe atmet. Kommen und Gehen ueber den Radius.</summary>
    private void UpdateHawk(Hawk h, float dt, Vector3 towerPos)
    {
        if (!h.Pinned)
        {
            h.Center += h.Drift * dt;
            var off = new Vector3(h.Center.X - towerPos.X, 0f, h.Center.Z - towerPos.Z);
            if (off.Length() > _c.HawkJitter) h.Drift = -off.Normalized() * _c.HawkDrift;
        }
        h.Radius = Mathf.MoveToward(h.Radius, h.TargetRadius, _c.HawkRadial * dt);
        h.Angle = Mathf.PosMod(h.Angle + h.Dir * h.Speed / Mathf.Max(h.Radius, 1f) * dt, Mathf.Tau);
        h.BobPhase = Mathf.PosMod(h.BobPhase + Mathf.Tau / _c.HawkBobPeriod * dt, Mathf.Tau);
        var bob = h.Pinned ? 0f : Mathf.Sin(h.BobPhase) * _c.HawkBob;
        var pos = new Vector3(h.Center.X + Mathf.Cos(h.Angle) * h.Radius, h.BaseY + h.Altitude + bob, h.Center.Z + Mathf.Sin(h.Angle) * h.Radius);
        var fwd = h.Placed ? pos - h.Last : Vector3.Zero;
        if (fwd.LengthSquared() < 0.000001f) fwd = new Vector3(-Mathf.Sin(h.Angle), 0f, Mathf.Cos(h.Angle)) * h.Dir;
        fwd = fwd.Normalized();
        h.Last = pos;
        h.Placed = true;
        if (Mathf.Abs(fwd.Y) > 0.99f) return;
        var left = Vector3.Up.Cross(fwd).Normalized();
        var roll = -_c.HawkBank * Mathf.Sign((h.Center - pos).Dot(left));
        var basis = Basis.LookingAt(fwd, Vector3.Up, true) * new Basis(Vector3.Back, roll);
        h.Root.Transform = new Transform3D(basis.Scaled(Vector3.One * _c.HawkScale), pos);
    }

    // ------------------------------------------------------------------ Test
    /// <summary><c>--birds-debug</c>: ein Schwarm kreist direkt vor der Kamera, ein Vogel sitzt auf dem naechsten Landeplatz im Blick
    /// (sonst vor der Kamera am Boden) und fliegt nicht weg, ein Greifvogel kreist tief darueber. Gilt auch nachts.</summary>
    private void SetupDebug(Camera3D cam, Vector3 towerPos)
    {
        _debugDone = true;
        var camPos = cam.GlobalPosition;
        var look = -cam.GlobalBasis.Z;
        var flat = new Vector3(look.X, 0f, look.Z);
        flat = flat.LengthSquared() > 0.0001f ? flat.Normalized() : Vector3.Forward;
        var pin = camPos + flat * _c.DebugFlockDistance + Vector3.Up * _c.DebugFlockHeight;
        var what = "keine Modelle";
        if (_body is not null)
        {
            var flock = SpawnFlock(_c.DebugFlockCount, true, camPos, towerPos, pin);
            var perch = _perches.Where(p => p.Valid && p.User is null && p.Pos.DistanceTo(camPos) < _c.DebugPerchRange &&
                                            p.Pos.DistanceTo(camPos) > _c.ApproachReach && (p.Pos - camPos).Normalized().Dot(look) > 0.7f)
                .OrderBy(p => p.Pos.DistanceTo(camPos)).FirstOrDefault();
            var kind = perch is null ? "Boden" : perch.Tower ? "Turm" : "Natur";
            if (perch is null)
            {
                var g = camPos + flat * _c.DebugGroundDistance;
                perch = new Perch { Pos = new Vector3(g.X, Ground(g.X, g.Z, camPos.Y), g.Z), Valid = true };
            }
            var sitter = NewBird(flock);
            sitter.Perch = perch;
            perch.User = sitter;
            sitter.Pos = perch.Pos;
            sitter.Facing = Basis.LookingAt(flat.Rotated(Vector3.Up, Mathf.Pi / 2f), Vector3.Up, true);   // quer zur Kamera: Seitenansicht
            sitter.Frozen = true;
            Land(sitter);
            what = $"Schwarm {_c.DebugFlockCount} bei {Fmt(pin)}, Sitzvogel bei {Fmt(perch.Pos)} ({kind})";
        }
        if (_hawkModel is not null)
        {
            var center = camPos + flat * (_c.DebugFlockDistance + _c.DebugHawkRadius) + Vector3.Up * _c.DebugHawkHeight;
            SpawnHawk(towerPos, true, center, _c.DebugHawkRadius);
            what += $", Greifvogel kreist um {Fmt(center)}";
        }
        GD.Print($"[Voegel] debug: {what}; Kamera {Fmt(camPos)}; {Describe()}");
    }

    private static string Fmt(Vector3 v) => $"{v.X:0.0}/{v.Y:0.0}/{v.Z:0.0}";
}
