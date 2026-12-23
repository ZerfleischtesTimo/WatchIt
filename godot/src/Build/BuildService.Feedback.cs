using System;
using System.Collections.Generic;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>Was gerade mit einem Teil geschah (fuer Klang und Staub). <see cref="Moved"/> = Tuer, Tor oder Falltuer bewegt, <see cref="Painted"/> = Pinselstrich.</summary>
public enum BuildAct { Placed, Removed, Moved, Painted }

/// <summary>Rueckmeldung beim Bauen: Das Teil faellt das letzte Stueck an seinen Platz, am Fuss staubt es kurz. Nur Darstellung.</summary>
public partial class BuildService
{
    /// <summary>Ein Teil wurde gesetzt, abgebaut oder bewegt (auf jedem Peer; nicht beim Laden des ganzen Stands): Id, Lage.</summary>
    public event Action<BuildAct, string, Vector3>? Acted;

    private static StandardMaterial3D? _dustMaterial;

    private void Act(BuildAct act, string id, int uid, Vector3 at)
    {
        Acted?.Invoke(act, id, at);
        if (act == BuildAct.Moved || DisplayServer.GetName() == "headless") return;
        _nodes.TryGetValue(uid, out var node);
        if (act == BuildAct.Placed) node?.Settle();
        var t = GameData.Tuning;
        if (GetViewport().GetCamera3D() is not { } cam || cam.GlobalPosition.DistanceTo(at) > t.F("build.feedback.range_m")) return;
        AddChild(Dust(t, at, act == BuildAct.Placed ? node?.Reach ?? 0f : 0f));
    }

    /// <summary>Staubwolke an einer Stelle (gefaellter Baum).</summary>
    public void Puff(Vector3 at, float reach)
    {
        var t = GameData.Tuning;
        if (DisplayServer.GetName() == "headless" || GetViewport().GetCamera3D() is not { } cam || cam.GlobalPosition.DistanceTo(at) > t.F("build.feedback.range_m")) return;
        AddChild(Dust(t, at, reach));
    }

    /// <summary>Baeume, die diesem Teil im Weg stehen. Wege und Zaeune duerfen nah an den Stamm, Haeuser brauchen Platz fuer die Aeste.</summary>
    private IEnumerable<World.ForestCollision.Tree> TreesInWay(BuildEntry entry, Vector3 pos, float yawDeg, float rockShare = 1f)
    {
        if (World.TreeFelling.Current is not { } trees) return Array.Empty<World.ForestCollision.Tree>();
        var (db, t) = (GameData.Db, GameData.Tuning);
        var part = entry.Kind == BuildKind.Part ? db.PartById[entry.Id] : null;
        var (min, max) = BuildShapes.Outline(part is null ? BuildShapes.Furniture(t, db.FurnitureById[entry.Id]) : BuildShapes.Part(t, part));
        var clear = t.F(part is null ? "felling.clear.furniture_m" : BuildCatalog.GroundLike(part.Slot) ? "felling.clear.ground_m" : "felling.clear.part_m");
        return trees.InWay(min, max, pos, yawDeg, clear, rockShare);
    }

    /// <param name="p">Pfad der Werte: Staub <c>build.feedback</c>, Farbspritzer <c>build.paint.splash</c>.</param>
    private static CpuParticles3D Dust(Tuning t, Vector3 at, float reach, string p = "build.feedback", Color? tint = null)
    {
        _dustMaterial ??= new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.PerVertex, VertexColorUseAsAlbedo = true, Roughness = 1f, SpecularMode = BaseMaterial3D.SpecularModeEnum.Disabled,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles, Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            AlbedoTexture = new GradientTexture2D
            {
                Width = 32, Height = 32, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new Vector2(0.5f, 0.5f), FillTo = new Vector2(1f, 0.5f),
                Gradient = new Gradient { Offsets = new[] { 0f, 1f }, Colors = new[] { Colors.White, new Color(1, 1, 1, 0) } },
            },
        };
        var color = tint ?? BuildShapes.Rgb(t.FArr($"{p}.color"));
        var side = Mathf.Max(reach, t.F($"{p}.min_reach_m"));
        var size = t.F($"{p}.size_m");
        var speed = t.F($"{p}.speed_mps");
        var dust = new CpuParticles3D
        {
            Name = "BuildDust", Position = at, OneShot = true, Explosiveness = 0.9f, Amount = t.I($"{p}.amount"), Lifetime = t.F($"{p}.lifetime_s"), Randomness = 0.5f,
            EmissionShape = CpuParticles3D.EmissionShapeEnum.Box, EmissionBoxExtents = new Vector3(side, 0.03f, side) * 0.7f,
            Direction = Vector3.Up, Spread = 80f, InitialVelocityMin = speed * 0.4f, InitialVelocityMax = speed, Gravity = Vector3.Zero, DampingMin = speed, DampingMax = speed * 1.5f,
            ScaleAmountMin = 0.6f, ScaleAmountMax = 1.4f,
            ColorRamp = new Gradient { Offsets = new[] { 0f, 0.15f, 1f }, Colors = new[] { new Color(color, 0f), new Color(color, t.F($"{p}.alpha")), new Color(color, 0f) } },
            Mesh = new QuadMesh { Size = Vector2.One * size, Material = _dustMaterial }, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, Emitting = true,
        };
        dust.Finished += dust.QueueFree;
        return dust;
    }
}
