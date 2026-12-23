using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Audio;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>
/// Huettenkatzen der gebauten Katzenkoerbe (<c>tuning.json</c> → <c>cats</c>, Moebel mit <c>function: cat</c>): schlafen im Korb, vor dem Ofen oder
/// auf dem Bett, sitzen auf dem Teppich, streifen ums Haus und lassen sich streicheln. Wo eine Katze gerade ist, folgt aus Spielzeit und Korb
/// (<see cref="Roll"/>): jeder Peer rechnet dasselbe, synchronisiert wird nur das Streicheln (Anfrage an den Host). Keine Kollision.
/// Modelle: <c>tools/blender/assets_cat.py</c>, vorn = +Z. Aus mit <c>--no-wildlife</c>. Tests: <c>--bot-pet</c>.
/// </summary>
public partial class Cats : Node3D
{
    private const string P = "cats";
    private const uint Solid = 1;

    public enum Pose { Walk, Sit, Sleep }

    /// <summary>Ein Platz: Lage, Haltung und der Punkt am Boden, von dem aus die Katze hinaufspringt (gleich wie At = kein Sprung).</summary>
    private sealed record Place(int Uid, string Id, Vector3 At, Vector3 Foot, float Yaw, Pose Pose);

    /// <summary>Eine Haltung = ein Modell mit starren Teilen.</summary>
    private sealed class Figure
    {
        public Node3D Root = null!;
        public readonly Dictionary<string, (Node3D Node, Basis Still)> Parts = new();
        public void Turn(string part, Vector3 euler)
        {
            if (Parts.TryGetValue(part, out var p)) p.Node.Basis = p.Still * Basis.FromEuler(euler);
        }
    }

    private sealed class Cat
    {
        public int Uid, Slot = int.MinValue;
        public string Name = "";
        public CatBody Body = null!;
        public readonly Dictionary<Pose, Figure> Figures = new();
        public Vector3 Home, Out, Pos, HopFrom;
        public Place Goal = null!;
        public readonly Queue<(Vector3 To, bool Hop)> Way = new();
        public float Heading, Speed, Phase, Hop = -1f, Pet, HeadYaw, Time, Voice, Wait;
        /// <summary>Sitzt vor einer geschlossenen Tuer.</summary>
        public bool Waiting;
    }

    private readonly Dictionary<int, Cat> _cats = new();
    private readonly RandomNumberGenerator _rng = new();
    private TerrainSampler? _ground;
    private float _check, _botPet;

    public override void _Ready()
    {
        if (CmdArgs.Has("no-wildlife") || (_ground = TerrainSampler.Find(GetParent())) is null) SetProcess(false);
        _rng.Randomize();
        _botPet = CmdArgs.GetFloat("bot-pet", 0f);
    }

    // ------------------------------------------------------------------ Regeln (Selbsttest)

    /// <summary>Zeitabschnitt, in dem eine Katze an einem Platz bleibt; jede Katze wechselt zu einem anderen Zeitpunkt.</summary>
    public static int SlotAt(Tuning t, int day, float hour, int uid) => Mathf.FloorToInt((day * 24f + hour) / t.F($"{P}.slot_h") + uid * 0.37f);

    /// <summary>Nacht: die Katze schlaeft und streift nicht herum.</summary>
    public static bool Night(Tuning t, float hour) => hour >= t.FArr($"{P}.night_h")[0] || hour < t.FArr($"{P}.night_h")[1];

    /// <summary>Wuerfel 0 bis unter 1, bei allen Peers gleich fuer denselben Korb, Abschnitt und Zweck.</summary>
    public static float Roll(int uid, int slot, int salt)
    {
        unchecked
        {
            var h = (uint)(uid * 73856093) ^ (uint)(slot * 19349663) ^ (uint)(salt * 83492791);
            h = (h ^ (h >> 15)) * 2246822519u;
            h = (h ^ (h >> 13)) * 3266489917u;
            return ((h ^ (h >> 16)) & 0xFFFFFF) / (float)0x1000000;
        }
    }

    // ------------------------------------------------------------------ Bestand

    private void Sync(Tuning t)
    {
        var now = BuildService.Current?.PointsOf(FurnitureRules.FunctionCat).ToDictionary(p => p.Uid) ?? new();
        foreach (var uid in _cats.Keys.ToList())
        {
            if (now.TryGetValue(uid, out var same) && same.At.IsEqualApprox(_cats[uid].Home) && same.Out.IsEqualApprox(_cats[uid].Out)) continue;
            _cats[uid].Body.QueueFree(); // abgebaut oder versetzt
            _cats.Remove(uid);
        }
        foreach (var (uid, at, forward) in now.Values.OrderBy(p => p.Uid))
            if (!_cats.ContainsKey(uid) && Create(t, uid, at, forward) is { } cat) _cats[uid] = cat;
    }

    private Cat? Create(Tuning t, int uid, Vector3 at, Vector3 forward)
    {
        var coat = t.S($"{P}.models.{uid % t.Count($"{P}.models")}");
        var cat = new Cat { Uid = uid, Home = at, Out = forward, Name = t.S($"{P}.names.{uid % t.Count($"{P}.names")}"), Voice = Gap(t) };
        foreach (var (pose, model) in new[] { (Pose.Walk, coat), (Pose.Sit, coat + "Sit"), (Pose.Sleep, coat + "Sleep") })
        {
            if (!ModelLib.Exists(model)) return null;
            var figure = new Figure { Root = Res.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>() };
            foreach (var part in new[] { "Body", "Head", "Tail", "LegFL", "LegFR", "LegBL", "LegBR" })
                if (figure.Root.FindChild(part, true, false) is Node3D node) figure.Parts[part] = (node, node.Basis);
            cat.Figures[pose] = figure;
        }
        cat.Body = new CatBody();
        cat.Body.Setup(this, uid, cat.Name);
        AddChild(cat.Body);
        foreach (var figure in cat.Figures.Values)
        {
            figure.Root.Scale = Vector3.One * t.F($"{P}.scale");
            cat.Body.AddChild(figure.Root);
        }
        return cat;
    }

    private float Gap(Tuning t, string path = "voice_gap_s")
    {
        var gap = t.FArr($"{P}.{path}");
        return _rng.RandfRange(gap[0], gap[1]);
    }

    // ------------------------------------------------------------------ Wege

    private Godot.Collections.Array<Rid> Ignore(params int[] uids) =>
        new(uids.Select(u => BuildService.Current?.NodeOf(u)).Where(n => n is not null).Select(n => n!.GetRid()));

    /// <summary>Boden unter dem Punkt: Gelaende, Boden oder Weg (Strahl).</summary>
    private Vector3 Grounded(Vector3 p, float up, Godot.Collections.Array<Rid> ignore)
    {
        var land = _ground!.HeightAt(p.X, p.Z);
        var from = new Vector3(p.X, Mathf.Max(p.Y, land) + up, p.Z);
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(PhysicsRayQueryParameters3D.Create(from, from + Vector3.Down * (up + 1.5f), Solid, ignore));
        return new Vector3(p.X, hit.Count > 0 ? Mathf.Max(((Vector3)hit["position"]).Y, land) : land, p.Z);
    }

    /// <summary>Wie <paramref name="ignore"/>, dazu die Tuerstufen: ueber die steigt sie, sie sind kein Hindernis.</summary>
    private static Godot.Collections.Array<Rid> Past(Godot.Collections.Array<Rid> ignore)
    {
        if (BuildService.Current?.DoorStepBody is not { } steps) return ignore;
        return new Godot.Collections.Array<Rid>(ignore) { steps };
    }

    /// <summary>Kommt die Katze geradeaus von a nach b? Dem Boden nach nirgends eine hohe Stufe oder ein Loch und nichts im Weg (zwei Hoehen, links und rechts).</summary>
    private bool Clear(Tuning t, Vector3 a, Vector3 b, Godot.Collections.Array<Rid> ignore)
    {
        var flat = new Vector3(b.X - a.X, 0f, b.Z - a.Z);
        if (flat.Length() < 0.05f) return true;
        var side = flat.Normalized().Cross(Vector3.Up) * t.F($"{P}.half_width_m");
        var space = GetWorld3D().DirectSpaceState;
        var (chest, past) = (t.FArr($"{P}.chest_m"), Past(ignore));
        var steps = Mathf.CeilToInt(flat.Length() / t.F($"{P}.probe_m"));
        var last = a.Y;
        for (var i = 1; i <= steps; i++)
        {
            var (p, q) = (a + flat * ((i - 1) / (float)steps), a + flat * (i / (float)steps));
            var y = Grounded(q with { Y = last }, t.F($"{P}.step_m"), ignore).Y;
            if (Mathf.Abs(y - last) > t.F($"{P}.step_m")) return false;
            var high = Mathf.Max(y, last); // die Stufe selbst steht nicht im Weg
            foreach (var h in chest)
                foreach (var s in new[] { -1f, 1f })
                    if (space.IntersectRay(PhysicsRayQueryParameters3D.Create(p with { Y = high + h } + side * s, q with { Y = high + h } + side * s, Solid, past)).Count > 0) return false;
            last = y;
        }
        return Mathf.Abs(last - b.Y) <= t.F($"{P}.step_m");
    }

    private Place Basket(Tuning t, Cat cat)
    {
        var foot = cat.Home + cat.Out * t.F($"{P}.basket_front_m");
        return new Place(cat.Uid, "basket", cat.Home, Grounded(foot, t.F($"{P}.step_m"), Ignore(cat.Uid)), Mathf.Atan2(cat.Out.X, cat.Out.Z) + 0.5f, Pose.Sleep);
    }

    /// <summary>Alle Moebel im Umkreis, die Katzen moegen (<c>cats.places</c>) und die vom Korb aus erreichbar sind.</summary>
    private IEnumerable<Place> Places(Tuning t, Cat cat, Place basket)
    {
        var likes = Enumerable.Range(0, t.Count($"{P}.places")).ToDictionary(i => t.S($"{P}.places.{i}.id"));
        foreach (var piece in BuildService.Current!.Pieces.OrderBy(p => p.Uid))
        {
            if (!likes.TryGetValue(piece.Id, out var i) || piece.Pos.DistanceTo(cat.Home) > t.F($"{P}.roam_m") || Mathf.Abs(piece.Pos.Y - basket.Foot.Y) > t.F($"{P}.step_m")) continue;
            var (at, from, turn) = (t.FArr($"{P}.places.{i}.at"), t.FArr($"{P}.places.{i}.from"), new Basis(Vector3.Up, Mathf.DegToRad(piece.YawDeg)));
            var ignore = Ignore(cat.Uid, piece.Uid);
            var foot = Grounded(piece.Pos + turn * new Vector3(from[0], 0f, from[1]), t.F($"{P}.step_m"), ignore);
            if (!Clear(t, basket.Foot, foot, ignore)) continue;
            var spot = piece.Pos + turn * new Vector3(at[0], at[1], at[2]);
            yield return new Place(piece.Uid, piece.Id, at[1] < 0.1f ? spot with { Y = foot.Y + at[1] } : spot, foot, Mathf.DegToRad(piece.YawDeg + t.F($"{P}.places.{i}.yaw_deg")),
                t.S($"{P}.places.{i}.pose") == "sit" ? Pose.Sit : Pose.Sleep);
        }
    }

    private Place Choose(Tuning t, Cat cat, int slot)
    {
        var basket = Basket(t, cat);
        var night = Night(t, TimeService.Instance.Hour);
        if (!night && Roll(cat.Uid, slot, 0) < t.F($"{P}.stroll_share"))
            for (var i = 0; i < t.I($"{P}.tries"); i++)
            {
                var angle = Roll(cat.Uid, slot, 10 + 2 * i) * Mathf.Tau;
                var reach = Mathf.Lerp(t.F($"{P}.stroll_min_m"), t.F($"{P}.roam_m"), Mathf.Pow(Roll(cat.Uid, slot, 11 + 2 * i), 1.6f));
                var ignore = Ignore(cat.Uid);
                var to = basket.Foot + new Vector3(Mathf.Sin(angle), 0f, Mathf.Cos(angle)) * reach;
                if (!Clear(t, basket.Foot, to with { Y = basket.Foot.Y }, ignore)) continue;
                var at = Grounded(to, t.F($"{P}.step_m"), ignore);
                return new Place(0, "stroll", at, at, angle, Pose.Sit);
            }
        var free = Places(t, cat, basket).Where(p => _cats.Values.All(c => c == cat || c.Goal is null || c.Goal.Uid != p.Uid)).ToList();
        if (night) free.RemoveAll(p => p.Pose != Pose.Sleep);
        if (free.Count == 0 || Roll(cat.Uid, slot, 2) < t.F($"{P}.basket_share")) return basket;
        return free[Mathf.Min((int)(Roll(cat.Uid, slot, 1) * free.Count), free.Count - 1)];
    }

    private void Plan(Tuning t, Cat cat, int slot)
    {
        var first = cat.Goal is null;
        cat.Slot = slot;
        var goal = Choose(t, cat, slot);
        GD.Print($"[Katze] {cat.Name} (Korb {cat.Uid}) Abschnitt {slot}: {goal.Id} {goal.At.X:0.0},{goal.At.Y:0.0},{goal.At.Z:0.0}");
        if (first)
        {
            cat.Goal = goal;
            Arrive(cat);
            if (CmdArgs.Has("bot-cat") && CmdArgs.Get("bot-cat").Split(',').Select(v => float.Parse(v, System.Globalization.CultureInfo.InvariantCulture)).ToArray() is { Length: 4 } way) // Test: --bot-cat=x,z,x2,z2 stellt sie an einen Ort, der zweite Punkt liegt hinter der Tuer
            {
                cat.Pos = Grounded(new Vector3(way[0], cat.Goal.Foot.Y, way[1]), 1f, Ignore(cat.Uid));
                cat.Way.Enqueue((new Vector3(way[2], cat.Goal.Foot.Y, way[3]), false));
                cat.Way.Enqueue((cat.Goal.Foot, false));
            }
            return;
        }
        if (cat.Goal!.Uid == goal.Uid && cat.Goal.At.IsEqualApprox(goal.At)) return;
        cat.Way.Clear();
        cat.Hop = -1f;
        var from = cat.Pos;
        if (!cat.Goal.Foot.IsEqualApprox(cat.Goal.At) && cat.Pos.DistanceTo(cat.Goal.At) < 0.1f)
        {
            cat.Way.Enqueue((cat.Goal.Foot, true));
            from = cat.Goal.Foot;
        }
        var ignore = Ignore(cat.Uid, goal.Uid, cat.Goal.Uid);
        if (!Clear(t, from, goal.Foot, ignore))
        {
            var basket = Basket(t, cat).Foot; // ueber den Korb kommt sie ueberall hin, notfalls durch eine Tuer
            if (!Clear(t, from, basket, ignore)) foreach (var p in ThroughDoor(t, cat, from, basket, ignore)) cat.Way.Enqueue((p, false));
            cat.Way.Enqueue((basket, false));
        }
        cat.Way.Enqueue((goal.Foot, false));
        if (!goal.Foot.IsEqualApprox(goal.At)) cat.Way.Enqueue((goal.At, true));
        cat.Goal = goal;
    }

    /// <summary>
    /// Punkte vor und hinter der Tuer, durch die sie von <paramref name="from"/> nach <paramref name="to"/> kommt (die naechste, bei der beide Seiten frei sind;
    /// ob sie offen steht, zeigt sich unterwegs). Leer: keine solche Tuer.
    /// </summary>
    private IEnumerable<Vector3> ThroughDoor(Tuning t, Cat cat, Vector3 from, Vector3 to, Godot.Collections.Array<Rid> ignore)
    {
        var side = t.F($"{P}.door_side_m");
        foreach (var piece in BuildService.Current!.Pieces.Where(p => p.Pos.DistanceTo(cat.Home) < t.F($"{P}.roam_m") && GameData.Db.PartById.TryGetValue(p.Id, out var part) && part.Opening == "door")
                     .OrderBy(p => p.Pos.DistanceTo(from)).ThenBy(p => p.Uid))
        {
            var normal = new Basis(Vector3.Up, Mathf.DegToRad(piece.YawDeg)).Z * side;
            if ((from - piece.Pos).Dot(normal) < 0f) normal = -normal;
            var near = Grounded(piece.Pos + normal, t.F($"{P}.step_m"), ignore);
            var far = Grounded(piece.Pos - normal, t.F($"{P}.step_m"), ignore);
            if (Clear(t, from, near, ignore) && Clear(t, far, to, ignore)) return new[] { near, far };
        }
        return System.Array.Empty<Vector3>();
    }

    /// <summary>Wo sie wirklich steht: Ihre gezeichnete Hoehe hinkt auf Stufen nach, von dort gemessen kaeme sie unter den naechsten Tritt.</summary>
    private Vector3 Stand(Tuning t, Cat cat, Godot.Collections.Array<Rid> ignore) =>
        cat.Pos with { Y = Mathf.Max(cat.Pos.Y, Grounded(cat.Pos, t.F($"{P}.step_m"), ignore).Y) };

    /// <summary>Steht dicht vor ihr etwas Festes, das beim Planen offen war (geschlossene Tuer, neue Wand)?</summary>
    private bool Shut(Tuning t, Cat cat, Vector2 flat)
    {
        var (chest, ignore) = (Vector3.Up * t.FArr($"{P}.chest_m")[1], Ignore(cat.Uid, cat.Goal.Uid));
        var ahead = cat.Pos + new Vector3(flat.X, 0f, flat.Y).Normalized() * Mathf.Min(flat.Length(), t.F($"{P}.door_stop_m"));
        // Auf der Treppe schaut sie den Stufen nach hinauf (auf dieser Laenge liegen hoechstens zwei)
        var ground = Grounded(ahead, 2f * t.F($"{P}.step_m"), ignore);
        return GetWorld3D().DirectSpaceState.IntersectRay(PhysicsRayQueryParameters3D.Create(Stand(t, cat, ignore) + chest, ground + chest, Solid, Past(ignore))).Count > 0;
    }

    private static void Arrive(Cat cat)
    {
        (cat.Waiting, cat.Wait) = (false, 0f);
        cat.Way.Clear();
        (cat.Hop, cat.Speed, cat.Pos, cat.Heading) = (-1f, 0f, cat.Goal.At, cat.Goal.Yaw);
    }

    // ------------------------------------------------------------------ Bewegung

    private void Move(Tuning t, Cat cat, float dt)
    {
        if (cat.Way.Count == 0)
        {
            cat.Speed = 0f;
            cat.Heading = Mathf.RotateToward(cat.Heading, cat.Goal.Yaw, Mathf.DegToRad(t.F($"{P}.turn_deg_s")) * dt);
            return;
        }
        var (to, hop) = cat.Way.Peek();
        var flat = new Vector2(to.X - cat.Pos.X, to.Z - cat.Pos.Z);
        if (cat.Hop < 0f && flat.Length() > 0.02f)
        {
            var want = Mathf.Atan2(flat.X, flat.Y);
            cat.Heading = Mathf.RotateToward(cat.Heading, want, Mathf.DegToRad(t.F($"{P}.turn_deg_s")) * dt);
            if (Mathf.Abs(Mathf.AngleDifference(cat.Heading, want)) > 0.6f)
            {
                cat.Speed = Mathf.MoveToward(cat.Speed, 0f, dt * 2f); // erst umdrehen
                return;
            }
        }
        if (hop)
        {
            if (cat.Hop < 0f) (cat.Hop, cat.HopFrom) = (0f, cat.Pos);
            cat.Hop = Mathf.Min(1f, cat.Hop + dt / t.F($"{P}.hop_s"));
            cat.Pos = cat.HopFrom.Lerp(to, cat.Hop) + Vector3.Up * (4f * t.F($"{P}.hop_m") * cat.Hop * (1f - cat.Hop));
            cat.Speed = 0f;
            if (cat.Hop < 1f) return;
            cat.Hop = -1f;
            cat.Way.Dequeue();
            return;
        }
        var shut = Shut(t, cat, flat);
        cat.Wait = shut ? cat.Wait + dt : 0f;
        shut &= cat.Wait < t.F($"{P}.door_wait_s");
        if (shut != cat.Waiting)
        {
            cat.Waiting = shut;
            if (shut) cat.Voice = Mathf.Min(cat.Voice, 1f);
            GD.Print($"[Katze] {cat.Name} {(shut ? "wartet vor der Tuer" : "geht weiter")} y={cat.Pos.Y:0.00}");
        }
        if (shut)
        {
            cat.Speed = 0f;
            return;
        }
        cat.Speed = Mathf.MoveToward(cat.Speed, t.F($"{P}.walk_mps"), dt * 2f);
        var step = cat.Speed * dt;
        if (flat.Length() <= Mathf.Max(step, 0.03f))
        {
            cat.Pos = to;
            cat.Way.Dequeue();
            return;
        }
        var ahead = cat.Pos + new Vector3(flat.X, 0f, flat.Y).Normalized() * step;
        var ignore = Ignore(cat.Uid, cat.Goal.Uid);
        var y = Grounded(ahead with { Y = Stand(t, cat, ignore).Y }, t.F($"{P}.step_m"), ignore).Y;
        cat.Pos = ahead with { Y = Mathf.Lerp(cat.Pos.Y, y, 1f - Mathf.Exp(-14f * dt)) };
        if (CmdArgs.Has("bot-cat") && Engine.GetProcessFrames() % 30 == 0) GD.Print($"[Katze] Spur {cat.Pos.X:0.00},{cat.Pos.Y:0.00},{cat.Pos.Z:0.00} Boden {y:0.00}");
    }

    private void Animate(Tuning t, Cat cat, float dt, Vector3 person)
    {
        cat.Time += dt;
        var petted = cat.Pet > 0f;
        var pose = cat.Way.Count > 0 ? ((petted || cat.Waiting) && cat.Hop < 0f ? Pose.Sit : Pose.Walk) : cat.Goal.Pose;
        foreach (var (key, figure) in cat.Figures) figure.Root.Visible = key == pose;
        var shown = cat.Figures[pose];
        // Kopf schaut zu dem, der in der Naehe steht
        var to = person - cat.Pos;
        var near = pose != Pose.Sleep && new Vector2(to.X, to.Z).Length() < t.F($"{P}.look_m") && Mathf.Abs(to.Y) < 2f;
        var limit = Mathf.DegToRad(t.F($"{P}.look_deg"));
        var want = near ? Mathf.Clamp(Mathf.AngleDifference(cat.Heading, Mathf.Atan2(to.X, to.Z)), -limit, limit) : 0.35f * Mathf.Sin(cat.Time * 0.35f + cat.Uid) * (pose == Pose.Sit ? 1f : 0f);
        cat.HeadYaw = Mathf.Lerp(cat.HeadYaw, want, 1f - Mathf.Exp(-4f * dt));
        var nuzzle = petted ? 0.16f * Mathf.Sin(cat.Time * 3.2f) : 0f;
        switch (pose)
        {
            case Pose.Walk:
                cat.Phase = Mathf.PosMod(cat.Phase + Mathf.Tau * cat.Speed / t.F($"{P}.stride_m") * dt, Mathf.Tau);
                var amount = Mathf.Clamp(cat.Speed / t.F($"{P}.walk_mps"), 0f, 1f);
                var swing = Mathf.DegToRad(t.F($"{P}.swing_deg")) * amount;
                var jump = cat.Hop >= 0f ? Mathf.DegToRad(t.F($"{P}.hop_leg_deg")) * Mathf.Sin(cat.Hop * Mathf.Pi) : 0f;
                shown.Turn("LegFL", new Vector3(-swing * Mathf.Sin(cat.Phase) - jump, 0f, 0f));
                shown.Turn("LegBR", new Vector3(-swing * Mathf.Sin(cat.Phase + 0.4f) + jump, 0f, 0f));
                shown.Turn("LegFR", new Vector3(swing * Mathf.Sin(cat.Phase) - jump, 0f, 0f));
                shown.Turn("LegBL", new Vector3(swing * Mathf.Sin(cat.Phase + 0.4f) + jump, 0f, 0f));
                shown.Turn("Tail", new Vector3(0.10f * Mathf.Sin(cat.Phase), 0f, 0.16f * Mathf.Sin(cat.Time * 1.7f)));
                shown.Turn("Head", new Vector3(0.04f * Mathf.Sin(2f * cat.Phase) * amount, cat.HeadYaw, 0f));
                break;
            case Pose.Sit:
                shown.Turn("Head", new Vector3(petted ? -0.18f : 0.05f * Mathf.Sin(cat.Time * 0.5f), cat.HeadYaw, nuzzle));
                shown.Turn("Tail", new Vector3(0f, 0.07f * Mathf.Sin(cat.Time * 1.3f) * Mathf.Max(0f, Mathf.Sin(cat.Time * 0.23f)), 0f));
                break;
            default:
                shown.Root.Scale = t.F($"{P}.scale") * new Vector3(1f, 1f + t.F($"{P}.breath") * Mathf.Sin(cat.Time * Mathf.Tau / t.F($"{P}.breath_s")), 1f);
                shown.Turn("Head", new Vector3(0f, nuzzle * 0.5f, 0f));
                break;
        }
        cat.Body.Position = cat.Pos;
        cat.Body.Rotation = new Vector3(0f, cat.Heading, 0f);
    }

    public override void _Process(double delta)
    {
        var (t, dt) = (GameData.Tuning, Mathf.Min((float)delta, 0.1f));
        if ((_check -= dt) < 0f)
        {
            _check = t.F($"{P}.check_s");
            Sync(t);
            foreach (var cat in _cats.Values)
                if (SlotAt(t, TimeService.Instance.Day, TimeService.Instance.Hour, cat.Uid) is var slot && slot != cat.Slot && cat.Pet <= 0f) Plan(t, cat, slot);
        }
        if (_cats.Count == 0) return;
        if (_botPet > 0f && (_botPet -= dt) <= 0f) RequestPet(_cats.Keys.Min());
        var camera = GetViewport().GetCamera3D()?.GlobalPosition;
        var people = GetNodeOrNull("../Players")?.GetChildren().OfType<Node3D>().Select(p => p.GlobalPosition).ToArray() ?? Array.Empty<Vector3>();
        foreach (var cat in _cats.Values)
        {
            cat.Pet = Mathf.Max(0f, cat.Pet - dt);
            if (camera is { } eye && eye.DistanceTo(cat.Pos) > t.F($"{P}.far_m") && cat.Way.Count > 0) Arrive(cat); // niemand sieht hin
            if (cat.Pet <= 0f || cat.Hop >= 0f) Move(t, cat, dt);
            var person = people.Length == 0 ? Vector3.Up * 1000f : people.MinBy(p => p.DistanceSquaredTo(cat.Pos));
            Animate(t, cat, dt, person);
            if (cat.Goal.Pose == Pose.Sleep && cat.Way.Count == 0 || (cat.Voice -= dt) > 0f) continue;
            cat.Voice = cat.Waiting ? Gap(t, "door_voice_s") : Gap(t);
            AudioService.Current?.PlayWorld("meow", cat.Pos + Vector3.Up * 0.3f);
        }
    }

    // ------------------------------------------------------------------ Streicheln

    public bool Pettable(int uid) => _cats.TryGetValue(uid, out var cat) && cat.Pet <= 0f && cat.Hop < 0f;

    public bool Purring(int uid) => _cats.TryGetValue(uid, out var cat) && cat.Pet > 0f;

    public void RequestPet(int uid)
    {
        if (NetSession.Instance.IsHost) Pet(Multiplayer.GetUniqueId(), uid);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.PetRequest, uid);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void PetRequest(int uid)
    {
        if (NetSession.Instance.IsHost) Pet(Multiplayer.GetRemoteSenderId(), uid);
    }

    private void Pet(long peer, int uid)
    {
        if (!Pettable(uid) || GetNodeOrNull<Node3D>($"../Players/{peer}") is not { } player) return;
        if (player.GlobalPosition.DistanceTo(_cats[uid].Pos) > GameData.Tuning.F("interact.range_m") + GameData.Tuning.F("interact.host_range_slack_m")) return;
        ApplyPet(uid, peer);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyPet, uid, peer);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyPet(int uid, long peer)
    {
        if (!_cats.TryGetValue(uid, out var cat)) return;
        cat.Pet = GameData.Tuning.F($"{P}.pet_s");
        AudioService.Current?.PlayWorld("purr", cat.Pos + Vector3.Up * 0.15f);
        GD.Print($"[Katze] Peer {peer} streichelt {cat.Name}");
    }
}

/// <summary>Die Katze als Ziel fuer den Blickstrahl: E streichelt sie. Steht niemandem im Weg.</summary>
public partial class CatBody : StaticBody3D, IInteractable
{
    private Cats _owner = null!;
    private int _uid;
    private string _name = "";

    public string PromptText => string.Format(Tr(_owner.Purring(_uid) ? "CAT_PURRS" : "CAT_PET"), _name);
    public float HoldTimeS => 0f;
    /// <summary>Bleibt auch beim Schnurren das Ziel, sonst traefe der naechste Tastendruck den Teppich darunter.</summary>
    public bool Available => true;
    public void Interact()
    {
        if (_owner.Pettable(_uid)) _owner.RequestPet(_uid);
    }

    public void Setup(Cats owner, int uid, string name)
    {
        (_owner, _uid, _name, Name) = (owner, uid, name, $"Cat{uid}");
        (CollisionLayer, CollisionMask) = (Interactor.InteractLayer, 0);
        var box = GameData.Tuning.FArr("cats.box_m");
        AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new Vector3(box[0], box[1], box[2]) }, Position = Vector3.Up * (box[1] / 2f) });
    }
}
