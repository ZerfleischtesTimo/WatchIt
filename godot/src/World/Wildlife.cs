using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Rehe und Hasen als reine Deko (<c>tuning.json</c> → <c>wildlife</c>, GDD Kap. 06): kleine Gruppen, die auf Abstand aesen, ab und zu
/// aufschauen, ein paar Schritte ziehen und fluechten, wenn jemand zu nahe kommt. <b>Nur lokal</b> wie die Voegel (<see cref="Birds"/>):
/// nichts ist synchronisiert, keine Kollision, kein Einfluss aufs Spiel. Modelle: <c>tools/blender/assets_wildlife.py</c>, starre Teile mit dem
/// Pivot am Gelenk; vorn = +Z, Drehung um X: positiv = nach unten/hinten fuer haengende Teile. Tests: <c>--wildlife-debug</c> (Tiere direkt
/// vor dem Spieler, zahm; <c>=shy</c> = scheu), <c>--no-wildlife</c>.
/// </summary>
public partial class Wildlife : Node3D
{
    public enum Mood { Graze, Look, Walk, Flee }

    /// <summary>Werte einer Tierart; liest jeden Pfad, den der Code braucht (der Selbsttest ruft dasselbe auf).</summary>
    public sealed class Kind
    {
        public string Path = "", Model = "";
        public int Groups, SizeMin, SizeMax;
        public float SpawnMin, SpawnMax, Despawn, Spread, Notice, Flee, FleeRunMin, FleeRunMax, Walk, Run, Turn, RunTurn, Accel, RainCut, MaleShare;
        public float StepMin, StepMax, GrazeMin, GrazeMax, LookMin, LookMax, WalkChance, StrideWalk, StrideRun, SwingWalk, SwingRun, KneeWalk, KneeRun, Hop, Rock;
        public float NeckGraze, HeadGraze, NeckRun, Size, Clearance;

        public static Kind Load(Tuning t, string path)
        {
            (float, float) Range(string key) { var v = t.FArr($"{path}.{key}"); return (v[0], v[1]); }
            float F(string key) => t.F($"{path}.{key}");
            float Deg(string key) => Mathf.DegToRad(F(key));
            var k = new Kind
            {
                Path = path, Model = t.S($"{path}.model"), Groups = t.I($"{path}.groups"), Despawn = F("despawn_m"), Spread = F("spread_m"), Notice = F("notice_m"), Flee = F("flee_m"),
                Walk = F("walk_mps"), Run = F("run_mps"), Turn = Deg("turn_deg_s"), RunTurn = Deg("run_turn_deg_s"), Accel = F("accel_mps2"), RainCut = F("rain_cut"), MaleShare = F("male_share"),
                WalkChance = F("walk_chance"), StrideWalk = F("stride_walk_m"), StrideRun = F("stride_run_m"), SwingWalk = Deg("swing_walk_deg"), SwingRun = Deg("swing_run_deg"),
                KneeWalk = Deg("knee_walk_deg"), KneeRun = Deg("knee_run_deg"), Hop = F("hop_m"), Rock = Deg("rock_deg"), NeckGraze = Deg("neck_graze_deg"), HeadGraze = Deg("head_graze_deg"),
                NeckRun = Deg("neck_run_deg"), Size = F("scale"), Clearance = F("clearance_m"),
            };
            var size = t.FArr($"{path}.size");
            (k.SizeMin, k.SizeMax) = ((int)size[0], (int)size[1]);
            (k.SpawnMin, k.SpawnMax) = Range("spawn_m");
            (k.FleeRunMin, k.FleeRunMax) = Range("flee_run_m");
            (k.StepMin, k.StepMax) = Range("step_m");
            (k.GrazeMin, k.GrazeMax) = Range("graze_s");
            (k.LookMin, k.LookMax) = Range("look_s");
            return k;
        }
    }

    private sealed class Leg
    {
        public Node3D Upper = null!;
        public Node3D? Lower;
        public float WalkPhase, RunPhase, KneeSign = 1f;
    }

    private sealed class Animal
    {
        public Kind Kind = null!;
        public Node3D Root = null!, Body = null!;
        public Node3D? Neck, Head;
        public Vector3 BodyRest;
        public Leg[] Legs = Array.Empty<Leg>();
        public Mood Mood;
        public float Left, Heading, Speed, Phase, NeckAngle, HeadAngle, LookYaw, LookAt, Pitch, Stuck;
        public Vector3 Pos, Target;
        public List<Animal> Group = null!;
    }

    private readonly List<Kind> _kinds = new();
    private readonly List<Animal> _animals = new();
    private readonly RandomNumberGenerator _rng = new();
    private TerrainSampler? _ground;
    private ForestCollision? _forest;
    private float _check;
    private bool _debug, _tame;

    public override void _Ready()
    {
        var t = GameData.Tuning;
        if (!t.B("wildlife.enabled") || CmdArgs.Has("no-wildlife") || DisplayServer.GetName() == "headless" || (_ground = TerrainSampler.Find(GetParent())) is null)
        {
            SetProcess(false);
            return;
        }
        _forest = GetNodeOrNull<ForestCollision>("../ForestCollision");
        _rng.Randomize();
        _debug = CmdArgs.Has("wildlife-debug");
        _tame = _debug && CmdArgs.Get("wildlife-debug") != "shy";
        for (var i = 0; i < t.Count("wildlife.kinds"); i++) _kinds.Add(Kind.Load(t, $"wildlife.kinds.{i}"));
        _check = t.F(_debug ? "wildlife.debug_wait_s" : "wildlife.check_s");
    }

    // ------------------------------------------------------------------ Reine Funktionen (Selbsttest)
    /// <summary>So viele Gruppen einer Art sollen unterwegs sein: Tageszeit mal Wetter.</summary>
    public static int TargetGroups(int groups, float hour, float rain, float rainCut) => Mathf.RoundToInt(groups * Mathf.Clamp(hour * (1f - rainCut * rain), 0f, 1f));

    /// <summary>Lauf im Schrittzyklus: Ausschlag (positiv = nach vorn) und Beugung, solange er nach vorn schwingt.</summary>
    public static (float Swing, float Bend) Step(float phase, float swing, float knee) => (swing * Mathf.Sin(phase), knee * Mathf.Max(0f, Mathf.Cos(phase)));

    /// <summary>Was ein Tier tut, wenn der naechste Mensch so weit weg ist.</summary>
    public static Mood React(Mood now, float distance, float notice, float flee) =>
        distance < flee ? Mood.Flee : now == Mood.Flee ? now : distance < notice ? Mood.Look : now;

    // ------------------------------------------------------------------ Bestand
    private IEnumerable<Vector3> People() => GetNodeOrNull("../Players") is { } players ? players.GetChildren().OfType<Node3D>().Select(p => p.GlobalPosition) : Enumerable.Empty<Vector3>();

    private void Populate(Tuning t, Vector3 eye, Camera3D camera)
    {
        var (hour, rain) = (TimeService.Instance.Hour, Mathf.Clamp(DayLight.WeatherLookNow().Rain, 0f, 1f));
        foreach (var kind in _kinds)
        {
            var groups = _animals.Where(a => a.Kind == kind).Select(a => a.Group).Distinct().ToList();
            foreach (var group in groups.ToList())
            {
                var near = group.Min(a => a.Pos.DistanceTo(eye));
                var surplus = groups.Count > TargetGroups(kind.Groups, Ambience.Curve(t, $"{kind.Path}.hours", hour), rain, kind.RainCut);
                if (_debug || (near < kind.Despawn && !(surplus && near > kind.SpawnMin && !group.Any(a => camera.IsPositionInFrustum(a.Pos + Vector3.Up * 0.5f))))) continue;
                foreach (var a in group)
                {
                    _animals.Remove(a);
                    a.Root.QueueFree();
                }
                groups.Remove(group);
            }
            if (_debug ? groups.Count == 0 : groups.Count < TargetGroups(kind.Groups, Ambience.Curve(t, $"{kind.Path}.hours", hour), rain, kind.RainCut)) SpawnGroup(t, kind, eye, camera);
        }
    }

    private void SpawnGroup(Tuning t, Kind kind, Vector3 eye, Camera3D camera)
    {
        for (var tries = t.I("wildlife.spawn_tries"); tries > 0; tries--)
        {
            var far = _rng.RandfRange(kind.SpawnMin, kind.SpawnMax);
            var dir = Vector2.FromAngle(_rng.RandfRange(0f, Mathf.Tau));
            if (_debug)
            {
                var ahead = -camera.GlobalBasis.Z;
                far = t.F("wildlife.debug_distance_m") * (1f + _kinds.IndexOf(kind) * -0.35f);
                dir = new Vector2(ahead.X, ahead.Z).Normalized().Rotated(_rng.RandfRange(-0.25f, 0.25f));
            }
            var center = Grounded(new Vector3(eye.X + dir.X * far, 0f, eye.Z + dir.Y * far));
            if (!Free(t, kind, center) || (!_debug && camera.IsPositionInFrustum(center + Vector3.Up) && far < t.F("wildlife.seen_spawn_m"))) continue;
            var group = new List<Animal>();
            var count = _rng.RandiRange(kind.SizeMin, kind.SizeMax);
            for (var i = 0; i < count * 4 && group.Count < count; i++)
            {
                var at = Grounded(center + new Vector3(_rng.RandfRange(-1f, 1f), 0f, _rng.RandfRange(-1f, 1f)) * kind.Spread);
                if (!Free(t, kind, at) || group.Any(a => a.Pos.DistanceTo(at) < kind.Clearance * 2f)) continue;
                if (Create(kind, at, group, group.Count == 0 && _rng.Randf() < kind.MaleShare) is { } animal) group.Add(animal);
            }
            if (group.Count == 0) continue;
            _animals.AddRange(group);
            if (_debug) GD.Print($"[Wild] {kind.Model}: {group.Count} bei {center.X:0},{center.Y:0},{center.Z:0}");
            return;
        }
    }

    private Animal? Create(Kind kind, Vector3 at, List<Animal> group, bool male)
    {
        if (!ModelLib.Exists(kind.Model)) return null;
        var root = Res.Load<PackedScene>(ModelLib.Path(kind.Model)).Instantiate<Node3D>();
        Node3D? Part(string name) => root.FindChild(name, true, false) as Node3D;
        if (Part("Body") is not { } body)
        {
            root.QueueFree();
            return null;
        }
        if (Part("Antlers") is { } antlers) antlers.Visible = male;
        var a = new Animal { Kind = kind, Root = root, Body = body, BodyRest = body.Position, Neck = Part("Neck"), Head = Part("Head"), Pos = at, Heading = _rng.RandfRange(0f, Mathf.Tau), Group = group };
        // Schritt: hinten links, vorne links, hinten rechts, vorne rechts; Flucht: beide hinten, dann beide vorne
        a.Legs = new[] { ("LegBL", "ShinBL", 0f, 0f, -0.6f), ("LegFL", "ShinFL", 0.25f, 0.45f, 1f), ("LegBR", "ShinBR", 0.5f, 0.07f, -0.6f), ("LegFR", "ShinFR", 0.75f, 0.52f, 1f), ("Hind", "", 0f, 0f, 0f), ("Front", "", 0.45f, 0.45f, 0f) }
            .Where(l => Part(l.Item1) is not null)
            .Select(l => new Leg { Upper = Part(l.Item1)!, Lower = l.Item2.Length > 0 ? Part(l.Item2) : null, WalkPhase = l.Item3 * Mathf.Tau, RunPhase = l.Item4 * Mathf.Tau, KneeSign = l.Item5 }).ToArray();
        var size = kind.Size * (male ? 1.06f : _rng.RandfRange(0.88f, 1f));
        AddChild(root);
        root.Scale = Vector3.One * size;
        Set(a, Mood.Graze);
        a.NeckAngle = kind.NeckGraze;
        a.HeadAngle = kind.HeadGraze;
        return a;
    }

    private Vector3 Grounded(Vector3 p) => new(p.X, _ground!.HeightAt(p.X, p.Z), p.Z);

    /// <summary>Platz fuer ein Tier: flach genug, nicht im Weiher, kein Stamm oder Fels, nichts Gebautes darueber oder darunter.</summary>
    private bool Free(Tuning t, Kind kind, Vector3 p)
    {
        var d = kind.Clearance;
        var slope = Mathf.Max(Mathf.Abs(_ground!.HeightAt(p.X + d, p.Z) - _ground.HeightAt(p.X - d, p.Z)), Mathf.Abs(_ground.HeightAt(p.X, p.Z + d) - _ground.HeightAt(p.X, p.Z - d))) / (2f * d);
        if (slope > t.F("wildlife.max_slope")) return false;
        var pond = t.FArr("pond.center_xz");
        if (new Vector2(p.X - pond[0], p.Z - pond[1]).Length() < t.F("pond.clear_radius_m")) return false;
        if (Blocked(p, d)) return false;
        var up = Vector3.Up * t.F("wildlife.probe_m");
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(PhysicsRayQueryParameters3D.Create(p + up, p + Vector3.Up * 0.5f, 1));
        return hit.Count == 0;
    }

    private bool Blocked(Vector3 p, float radius) => _forest is { } forest && (forest.TrunkNear(p, radius, true) || forest.RockNear(p, 1f, radius * 0.5f));

    // ------------------------------------------------------------------ Verhalten
    private void Set(Animal a, Mood mood)
    {
        var k = a.Kind;
        a.Mood = mood;
        a.Stuck = 0f;
        a.Left = mood switch { Mood.Graze => _rng.RandfRange(k.GrazeMin, k.GrazeMax), Mood.Look => _rng.RandfRange(k.LookMin, k.LookMax), _ => 0f };
        a.LookAt = mood == Mood.Look ? _rng.RandfRange(-0.7f, 0.7f) : 0f;
    }

    private void Think(Tuning t, Animal a, float dt, Vector3 person, float distance)
    {
        var k = a.Kind;
        var mood = _tame ? a.Mood : React(a.Mood, distance, k.Notice, k.Flee);
        if (mood == Mood.Flee && a.Mood != Mood.Flee)
        {
            // Eines flieht, die ganze Gruppe folgt in dieselbe Richtung
            var away = new Vector2(a.Pos.X - person.X, a.Pos.Z - person.Z).Normalized().Rotated(_rng.RandfRange(-0.4f, 0.4f)) * _rng.RandfRange(k.FleeRunMin, k.FleeRunMax);
            foreach (var other in a.Group)
            {
                Set(other, Mood.Flee);
                other.Target = other.Pos + new Vector3(away.X + _rng.RandfRange(-3f, 3f), 0f, away.Y + _rng.RandfRange(-3f, 3f));
            }
            return;
        }
        if (mood == Mood.Look && a.Mood is Mood.Graze or Mood.Walk && distance < k.Notice) Set(a, Mood.Look);
        if (a.Mood == Mood.Look && !_tame && distance < k.Notice)
        {
            a.LookAt = Mathf.Clamp(Mathf.AngleDifference(a.Heading, Mathf.Atan2(person.X - a.Pos.X, person.Z - a.Pos.Z)), -1.2f, 1.2f);
            a.Left = Mathf.Max(a.Left, 0.5f); // sichert, solange jemand in der Naehe ist
        }
        if (a.Mood is Mood.Walk or Mood.Flee)
        {
            a.Stuck += dt;
            var left = new Vector2(a.Target.X - a.Pos.X, a.Target.Z - a.Pos.Z).Length();
            if (left < 1f || a.Stuck > t.F("wildlife.give_up_s")) Set(a, a.Mood == Mood.Flee ? Mood.Look : Mood.Graze);
            return;
        }
        if ((a.Left -= dt) > 0f) return;
        if (a.Mood == Mood.Graze) Set(a, Mood.Look);
        else if (_rng.Randf() < k.WalkChance)
        {
            var center = a.Group.Aggregate(Vector3.Zero, (sum, o) => sum + o.Pos) / a.Group.Count;
            var to = Grounded(center + (a.Pos - center) * 0.5f + new Vector3(_rng.RandfRange(-1f, 1f), 0f, _rng.RandfRange(-1f, 1f)).Normalized() * _rng.RandfRange(k.StepMin, k.StepMax));
            if (!Free(t, k, to)) return;
            Set(a, Mood.Walk);
            a.Target = to;
        }
        else Set(a, Mood.Graze);
    }

    private void Move(Tuning t, Animal a, float dt)
    {
        var k = a.Kind;
        var moving = a.Mood is Mood.Walk or Mood.Flee;
        var want = a.Mood == Mood.Flee ? k.Run : moving ? k.Walk : 0f;
        a.Speed = Mathf.MoveToward(a.Speed, want, k.Accel * dt);
        if (moving)
        {
            var heading = Mathf.Atan2(a.Target.X - a.Pos.X, a.Target.Z - a.Pos.Z);
            // Vor einem Stamm oder Felsen zur freien Seite ausweichen
            var reach = t.F("wildlife.avoid_m") * (a.Mood == Mood.Flee ? 2f : 1f);
            foreach (var side in new[] { 0f, 0.5f, -0.5f, 1f, -1f })
            {
                var probe = heading + side;
                if (Blocked(a.Pos + new Vector3(Mathf.Sin(probe), 0f, Mathf.Cos(probe)) * reach, k.Clearance)) continue;
                heading = probe;
                break;
            }
            a.Heading = Mathf.RotateToward(a.Heading, heading, (a.Mood == Mood.Flee ? k.RunTurn : k.Turn) * dt);
        }
        var forward = new Vector3(Mathf.Sin(a.Heading), 0f, Mathf.Cos(a.Heading));
        a.Pos = Grounded(a.Pos + forward * a.Speed * dt);
        var half = k.Clearance * 0.5f;
        var pitch = Mathf.Atan2(_ground!.HeightAt(a.Pos.X - forward.X * half, a.Pos.Z - forward.Z * half) - _ground.HeightAt(a.Pos.X + forward.X * half, a.Pos.Z + forward.Z * half), 2f * half);
        a.Pitch = Mathf.Lerp(a.Pitch, pitch, 1f - Mathf.Exp(-6f * dt));
    }

    private static void Animate(Animal a, float dt)
    {
        var k = a.Kind;
        var run = Mathf.Clamp((a.Speed - k.Walk) / Mathf.Max(k.Run - k.Walk, 0.01f), 0f, 1f);
        var amount = Mathf.Clamp(a.Speed / Mathf.Max(k.Walk, 0.01f), 0f, 1f);
        a.Phase = Mathf.PosMod(a.Phase + Mathf.Tau * a.Speed / Mathf.Lerp(k.StrideWalk, k.StrideRun, run) * dt, Mathf.Tau);
        foreach (var leg in a.Legs)
        {
            var (swing, bend) = Step(a.Phase + Mathf.Lerp(leg.WalkPhase, leg.RunPhase, run), Mathf.Lerp(k.SwingWalk, k.SwingRun, run) * amount, Mathf.Lerp(k.KneeWalk, k.KneeRun, run) * amount);
            leg.Upper.Rotation = new Vector3(-swing, 0f, 0f);
            if (leg.Lower is not null) leg.Lower.Rotation = new Vector3(bend * leg.KneeSign, 0f, 0f);
        }
        // Sprung: Koerper hebt sich und wippt; am Hang neigt sich das ganze Tier
        var wave = Mathf.Sin(a.Phase);
        a.Body.Position = a.BodyRest + Vector3.Up * (k.Hop * run * Mathf.Max(0f, wave) + 0.006f * amount * Mathf.Sin(2f * a.Phase));
        a.Body.Rotation = new Vector3(k.Rock * run * Mathf.Cos(a.Phase), 0f, 0f);
        a.Root.Position = a.Pos;
        a.Root.Rotation = new Vector3(a.Pitch, a.Heading, 0f);
        var graze = a.Mood == Mood.Graze && a.Speed < k.Walk * 0.5f;
        var blend = 1f - Mathf.Exp(-(a.Mood == Mood.Graze ? 2.2f : 6f) * dt);
        a.NeckAngle = Mathf.Lerp(a.NeckAngle, graze ? k.NeckGraze : k.NeckRun * run, blend);
        a.HeadAngle = Mathf.Lerp(a.HeadAngle, graze ? k.HeadGraze + 0.06f * Mathf.Sin(a.Left * 5f) : -k.NeckRun * run, blend);
        a.LookYaw = Mathf.Lerp(a.LookYaw, a.LookAt, blend);
        if (a.Neck is not null) a.Neck.Rotation = new Vector3(a.NeckAngle, a.LookYaw * 0.55f, 0f);
        if (a.Head is not null) a.Head.Rotation = new Vector3(a.HeadAngle, a.LookYaw * (a.Neck is null ? 0.8f : 0.45f), 0f);
    }

    public override void _Process(double delta)
    {
        if (GetViewport().GetCamera3D() is not { } camera) return;
        var (t, dt, eye) = (GameData.Tuning, Mathf.Min((float)delta, 0.1f), camera.GlobalPosition);
        if ((_check -= dt) < 0f)
        {
            _check = t.F("wildlife.check_s");
            Populate(t, eye, camera);
        }
        if (_animals.Count == 0) return;
        var people = People().DefaultIfEmpty(eye).ToArray();
        foreach (var a in _animals)
        {
            var person = people.MinBy(p => p.DistanceSquaredTo(a.Pos));
            Think(t, a, dt, person, person.DistanceTo(a.Pos));
            Move(t, a, dt);
            Animate(a, dt);
        }
    }
}
