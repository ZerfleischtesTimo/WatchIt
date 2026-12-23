using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Audio;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Hennen der gebauten Huehnerstaelle (<c>tuning.json</c> → <c>hens</c>, Moebel mit <c>function: coop</c>): kommen am Morgen ueber die Leiter
/// heraus, scharren und picken rund um den Stall, weichen Spielern aus und gehen am Abend oder bei Regen wieder hinein. <b>Nur lokal</b> wie
/// Voegel und Wild (<see cref="Birds"/>, <see cref="Wildlife"/>): nichts ist synchronisiert, keine Kollision. Die Eier zaehlt der Host
/// (<see cref="FurnitureRules.Eggs"/>). Modelle: <c>tools/blender/assets_wildlife.py</c>, vorn = +Z. Aus mit <c>--no-wildlife</c>.
/// </summary>
public partial class Hens : Node3D
{
    private const string P = "hens";

    /// <summary>Was eine Henne gerade tut. Climb = auf der Leiter (hinauf oder hinab), Return = auf dem Weg zum Fuss der Leiter.</summary>
    public enum Mood { Inside, Climb, Walk, Peck, Look, Run, Return }

    private sealed class Hen
    {
        public Node3D Root = null!, Body = null!, Head = null!;
        public Node3D[] Legs = Array.Empty<Node3D>();
        public Vector3 BodyRest, HeadRest, Pos, Target;
        public Mood Mood = Mood.Inside;
        public float Shift, Left, Heading, Speed, Phase, Climb, Tilt, HeadTilt, HeadYaw, LookAt, Voice, Stuck;
        public bool Up;
    }

    private sealed class Coop
    {
        public Vector3 Door, Foot, Out;
        public readonly List<Hen> Hens = new();
    }

    private readonly Dictionary<int, Coop> _coops = new();
    private readonly RandomNumberGenerator _rng = new();
    private TerrainSampler? _ground;
    private float _check;

    public override void _Ready()
    {
        if (CmdArgs.Has("no-wildlife") || DisplayServer.GetName() == "headless" || (_ground = TerrainSampler.Find(GetParent())) is null) SetProcess(false);
        else _rng.Randomize();
    }

    // ------------------------------------------------------------------ Regeln (Selbsttest)

    /// <summary>Sind die Hennen um diese Zeit und bei diesem Regen (0 bis 1) draussen? <paramref name="shift"/> = Stunden, die diese Henne spaeter dran ist.</summary>
    public static bool Outside(Tuning t, float hour, float rain, float shift) =>
        hour >= t.FArr($"{P}.out_h")[0] + shift && hour < t.FArr($"{P}.out_h")[1] + shift && rain < t.F($"{P}.rain_in");

    // ------------------------------------------------------------------ Bestand

    private void Sync(Tuning t)
    {
        var now = BuildService.Current?.PointsOf(FurnitureRules.FunctionCoop).ToDictionary(p => p.Uid) ?? new();
        foreach (var uid in _coops.Keys.ToList())
        {
            if (now.TryGetValue(uid, out var same) && same.At.IsEqualApprox(_coops[uid].Door) && same.Out.IsEqualApprox(_coops[uid].Out)) continue;
            foreach (var hen in _coops[uid].Hens) hen.Root.QueueFree(); // abgebaut oder versetzt
            _coops.Remove(uid);
        }
        foreach (var (uid, at, forward) in now.Values)
        {
            if (_coops.ContainsKey(uid)) continue;
            var ramp = t.FArr($"{P}.ramp_m");
            var coop = new Coop { Door = at, Out = forward };
            coop.Foot = Grounded(at + forward * ramp[0] + Vector3.Down * ramp[1], ramp[1]);
            var outside = Outside(t, TimeService.Instance.Hour, Rain(), 0f);
            for (var i = 0; i < t.I($"{P}.count"); i++)
                if (Create(t, t.S($"{P}.models.{i % t.Count($"{P}.models")}")) is { } hen)
                {
                    hen.Shift = i * t.F($"{P}.shift_h");
                    if (outside && Spot(t, coop, null) is { } spot) (hen.Pos, hen.Mood) = (spot, Mood.Peck); // Stall steht schon: gleich draussen
                    hen.Root.Visible = hen.Mood != Mood.Inside;
                    coop.Hens.Add(hen);
                }
            _coops[uid] = coop;
            GD.Print($"[Hennen] Stall {uid}: {coop.Hens.Count} Hennen, {coop.Hens.Count(h => h.Mood != Mood.Inside)} draussen");
        }
    }

    private Hen? Create(Tuning t, string model)
    {
        if (!ModelLib.Exists(model)) return null;
        var root = Res.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>();
        Node3D? Part(string name) => root.FindChild(name, true, false) as Node3D;
        if (Part("Body") is not { } body || Part("Head") is not { } head || Part("LegL") is not { } left || Part("LegR") is not { } right)
        {
            root.QueueFree();
            return null;
        }
        AddChild(root);
        root.Scale = Vector3.One * (t.F($"{P}.scale") * _rng.RandfRange(0.94f, 1.04f));
        return new Hen { Root = root, Body = body, Head = head, Legs = new[] { left, right }, BodyRest = body.Position, HeadRest = head.Position, Heading = _rng.RandfRange(0f, Mathf.Tau), Voice = Gap(t) };
    }

    private float Gap(Tuning t)
    {
        var gap = t.FArr($"{P}.voice_gap_s");
        return _rng.RandfRange(gap[0], gap[1]);
    }

    private static float Rain() => Mathf.Clamp(DayLight.WeatherLookNow().Rain, 0f, 1f);

    /// <summary>Boden unter dem Punkt: Gelaende oder ein Weg darauf (Strahl), hoechstens <paramref name="up"/> ueber dem Punkt gesucht.</summary>
    private Vector3 Grounded(Vector3 p, float up)
    {
        var land = _ground!.HeightAt(p.X, p.Z);
        var from = new Vector3(p.X, Mathf.Max(p.Y, land) + up, p.Z);
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(PhysicsRayQueryParameters3D.Create(from, from + Vector3.Down * (up + 1.5f), 1));
        return new Vector3(p.X, hit.Count > 0 ? Mathf.Max(((Vector3)hit["position"]).Y, land) : land, p.Z);
    }

    /// <summary>Freier Weg von a nach b (Brusthoehe der Henne und Riegel eines Zauns)?</summary>
    private bool Clear(Tuning t, Vector3 a, Vector3 b)
    {
        var space = GetWorld3D().DirectSpaceState;
        return t.FArr($"{P}.chest_m").All(h => space.IntersectRay(PhysicsRayQueryParameters3D.Create(a + Vector3.Up * h, b + Vector3.Up * h, 1)).Count == 0);
    }

    /// <summary>Ein Platz zum Scharren rund um den Stall, mit freiem Weg von <paramref name="from"/> (null = irgendwo, vor dem Stall).</summary>
    private Vector3? Spot(Tuning t, Coop coop, Vector3? from)
    {
        var roam = t.F($"{P}.roam_m");
        for (var tries = t.I($"{P}.tries"); tries > 0; tries--)
        {
            var center = from is { } f && _rng.Randf() < 0.7f ? f : coop.Foot + coop.Out * (roam * 0.4f);
            var at = Grounded(center + new Vector3(_rng.RandfRange(-1f, 1f), 0f, _rng.RandfRange(-1f, 1f)) * roam * (from is null ? 0.6f : 0.5f), 0.4f);
            if (new Vector2(at.X - coop.Foot.X, at.Z - coop.Foot.Z).Length() > roam || Mathf.Abs(at.Y - _ground!.HeightAt(at.X, at.Z)) > t.F($"{P}.step_m")) continue;
            if (coop.Hens.Any(h => h.Mood != Mood.Inside && (from is null || h.Pos.DistanceTo(from.Value) > 0.01f) && Mathf.Min(h.Pos.DistanceTo(at), h.Target.DistanceTo(at)) < t.F($"{P}.apart_m"))) continue;
            if (Clear(t, from ?? coop.Foot + coop.Out * 0.2f, at)) return at;
        }
        return null;
    }

    // ------------------------------------------------------------------ Verhalten

    private void Set(Tuning t, Hen hen, Mood mood)
    {
        hen.Mood = mood;
        hen.Stuck = 0f;
        var span = mood switch { Mood.Peck => t.FArr($"{P}.peck_s"), Mood.Look => t.FArr($"{P}.look_s"), _ => null };
        hen.Left = span is null ? 0f : _rng.RandfRange(span[0], span[1]);
        hen.LookAt = mood == Mood.Look ? _rng.RandfRange(-0.8f, 0.8f) : 0f;
    }

    private void Think(Tuning t, Coop coop, Hen hen, float dt, Vector3 person)
    {
        var outside = Outside(t, TimeService.Instance.Hour, Rain(), hen.Shift);
        switch (hen.Mood)
        {
            case Mood.Inside:
                if (!outside) return;
                (hen.Climb, hen.Up) = (1f, false);
                Set(t, hen, Mood.Climb);
                hen.Root.Visible = true;
                return;
            case Mood.Climb:
                hen.Climb = Mathf.MoveToward(hen.Climb, hen.Up ? 1f : 0f, dt * t.F($"{P}.walk_mps") * t.F($"{P}.climb_share") / Mathf.Max(coop.Foot.DistanceTo(coop.Door), 0.1f));
                if (hen.Up && hen.Climb >= 1f)
                {
                    Set(t, hen, Mood.Inside);
                    hen.Root.Visible = false;
                }
                else if (!hen.Up && hen.Climb <= 0f)
                {
                    hen.Pos = coop.Foot;
                    Go(t, coop, hen, Mood.Walk);
                }
                return;
        }
        var away = new Vector2(hen.Pos.X - person.X, hen.Pos.Z - person.Z);
        if (hen.Mood is not (Mood.Run or Mood.Return) && away.Length() < t.F($"{P}.shy_m") && Mathf.Abs(hen.Pos.Y - person.Y) < 2f)
        {
            var to = away.Normalized().Rotated(_rng.RandfRange(-0.8f, 0.8f)) * t.F($"{P}.dodge_m");
            var target = Grounded(hen.Pos + new Vector3(to.X, 0f, to.Y), 0.4f);
            if (Clear(t, hen.Pos, target))
            {
                Set(t, hen, Mood.Run);
                hen.Target = target;
                hen.Voice = Mathf.Min(hen.Voice, 0.1f); // empoert
                return;
            }
        }
        if (!outside && hen.Mood != Mood.Return) Set(t, hen, Mood.Return);
        if (hen.Mood == Mood.Return)
        {
            // Zuerst vor den Stall, dann zur Leiter: von hinten laege er im Weg
            var side = new Vector2(hen.Pos.X - coop.Foot.X, hen.Pos.Z - coop.Foot.Z);
            var front = side.Dot(new Vector2(coop.Out.X, coop.Out.Z));
            var across = new Vector3(coop.Out.Z, 0f, -coop.Out.X);
            var offset = side.Dot(new Vector2(across.X, across.Z));
            hen.Target = front > -0.1f ? coop.Foot : coop.Foot + coop.Out * 0.3f + across * (Mathf.Abs(offset) > 1.2f ? offset : 1.3f * (offset < 0f ? -1f : 1f));
            if (front <= -0.1f && Mathf.Abs(offset) <= 1.2f) hen.Target = hen.Pos + across * (offset < 0f ? -1f : 1f); // erst seitlich unter dem Stall hervor
            hen.Stuck += dt;
            if (side.Length() < 0.12f || hen.Stuck > t.F($"{P}.give_up_s"))
            {
                (hen.Climb, hen.Up) = (0f, true);
                Set(t, hen, Mood.Climb);
            }
            return;
        }
        if (hen.Mood is Mood.Walk or Mood.Run)
        {
            hen.Stuck += dt;
            if (new Vector2(hen.Target.X - hen.Pos.X, hen.Target.Z - hen.Pos.Z).Length() < 0.1f || hen.Stuck > t.F($"{P}.give_up_s") * 0.5f) Set(t, hen, hen.Mood == Mood.Run ? Mood.Look : Mood.Peck);
            return;
        }
        if ((hen.Left -= dt) > 0f) return;
        if (_rng.Randf() < t.F($"{P}.walk_chance")) Go(t, coop, hen, Mood.Walk);
        else Set(t, hen, hen.Mood == Mood.Peck ? Mood.Look : Mood.Peck);
    }

    private void Go(Tuning t, Coop coop, Hen hen, Mood mood)
    {
        if (Spot(t, coop, hen.Pos) is { } spot)
        {
            Set(t, hen, mood);
            hen.Target = spot;
        }
        else Set(t, hen, Mood.Peck);
    }

    private void Move(Tuning t, Coop coop, Hen hen, float dt)
    {
        var tilt = 0f;
        if (hen.Mood == Mood.Climb)
        {
            hen.Pos = coop.Foot.Lerp(coop.Door, hen.Climb);
            hen.Heading = Mathf.RotateToward(hen.Heading, Mathf.Atan2(coop.Out.X, coop.Out.Z) + (hen.Up ? Mathf.Pi : 0f), 8f * dt);
            hen.Speed = t.F($"{P}.walk_mps") * t.F($"{P}.climb_share");
            var run = new Vector2(coop.Door.X - coop.Foot.X, coop.Door.Z - coop.Foot.Z).Length();
            tilt = Mathf.Atan2(coop.Door.Y - coop.Foot.Y, Mathf.Max(run, 0.1f)) * (hen.Up ? -0.6f : 0.6f);
        }
        else
        {
            var going = hen.Mood is Mood.Walk or Mood.Run or Mood.Return;
            hen.Speed = Mathf.MoveToward(hen.Speed, going ? t.F($"{P}.{(hen.Mood == Mood.Run ? "run_mps" : "walk_mps")}") : 0f, t.F($"{P}.accel_mps2") * dt);
            if (going) hen.Heading = Mathf.RotateToward(hen.Heading, Mathf.Atan2(hen.Target.X - hen.Pos.X, hen.Target.Z - hen.Pos.Z), t.F($"{P}.turn_deg_s") * Mathf.Pi / 180f * dt);
            if (hen.Speed > 0.001f) hen.Pos = Grounded(hen.Pos + new Vector3(Mathf.Sin(hen.Heading), 0f, Mathf.Cos(hen.Heading)) * hen.Speed * dt, 0.25f);
        }
        hen.Tilt = Mathf.Lerp(hen.Tilt, tilt, 1f - Mathf.Exp(-8f * dt));
    }

    private static void Animate(Tuning t, Hen hen, float dt)
    {
        var amount = Mathf.Clamp(hen.Speed / t.F($"{P}.walk_mps"), 0f, 1.6f);
        hen.Phase = Mathf.PosMod(hen.Phase + Mathf.Tau * hen.Speed / t.F($"{P}.stride_m") * dt, Mathf.Tau);
        var swing = Mathf.DegToRad(t.F($"{P}.swing_deg")) * Mathf.Min(amount, 1.3f);
        for (var i = 0; i < hen.Legs.Length; i++) hen.Legs[i].Rotation = new Vector3(-swing * Mathf.Sin(hen.Phase + i * Mathf.Pi), 0f, 0f);
        // Picken: Rumpf kippt vor, der Kopf stoesst in Schueben zum Boden; beim Gehen ruckt er vor und bleibt stehen
        var peck = hen.Mood == Mood.Peck && hen.Speed < 0.05f;
        var stab = peck ? Mathf.Max(0f, Mathf.Sin(hen.Left * 9f)) * Mathf.Clamp(Mathf.Sin(hen.Left * 1.3f) * 2f + 0.8f, 0f, 1f) : 0f;
        var blend = 1f - Mathf.Exp(-14f * dt);
        hen.HeadTilt = Mathf.Lerp(hen.HeadTilt, peck ? Mathf.DegToRad(t.F($"{P}.peck_deg")) * (0.55f + 0.45f * stab) : 0f, blend);
        hen.HeadYaw = Mathf.Lerp(hen.HeadYaw, hen.LookAt, 1f - Mathf.Exp(-9f * dt));
        var lean = hen.HeadTilt * 0.42f;
        hen.Body.Position = hen.BodyRest + Vector3.Up * (0.008f * amount * Mathf.Abs(Mathf.Sin(hen.Phase)));
        hen.Body.Rotation = new Vector3(lean, 0f, 0.05f * amount * Mathf.Sin(hen.Phase));
        for (var i = 0; i < hen.Legs.Length; i++) hen.Legs[i].Rotation += new Vector3(-lean, 0f, 0f); // Staender bleiben senkrecht
        hen.Head.Position = hen.HeadRest + Vector3.Back * (0.018f * amount * Mathf.Sin(2f * hen.Phase));
        hen.Head.Rotation = new Vector3(hen.HeadTilt, hen.HeadYaw, 0f);
        hen.Root.Position = hen.Pos;
        hen.Root.Rotation = new Vector3(hen.Tilt, hen.Heading, 0f);
    }

    public override void _Process(double delta)
    {
        var (t, dt) = (GameData.Tuning, Mathf.Min((float)delta, 0.1f));
        if ((_check -= dt) < 0f)
        {
            _check = t.F($"{P}.check_s");
            Sync(t);
        }
        if (_coops.Count == 0 || GetViewport().GetCamera3D() is not { } camera) return;
        var far = t.F($"{P}.far_m");
        var people = GetNodeOrNull("../Players")?.GetChildren().OfType<Node3D>().Select(p => p.GlobalPosition).ToArray() ?? Array.Empty<Vector3>();
        foreach (var coop in _coops.Values)
        {
            if (coop.Foot.DistanceTo(camera.GlobalPosition) > far) continue; // zu weit weg, um etwas zu sehen: steht still
            foreach (var hen in coop.Hens)
            {
                var person = people.Length == 0 ? Vector3.Up * 1000f : people.MinBy(p => p.DistanceSquaredTo(hen.Pos));
                Think(t, coop, hen, dt, person);
                if (hen.Mood == Mood.Inside) continue;
                Move(t, coop, hen, dt);
                Animate(t, hen, dt);
                if ((hen.Voice -= dt) > 0f) continue;
                hen.Voice = Gap(t);
                AudioService.Current?.PlayWorld("cluck", hen.Pos + Vector3.Up * 0.3f);
            }
        }
    }
}
