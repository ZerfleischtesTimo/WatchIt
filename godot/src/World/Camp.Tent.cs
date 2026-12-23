using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>Wandzelt ueber dem Feldbett (<c>tuning.camp.tent</c>): Bild, Kollision, Laterne; abends leuchtet das Tuch von innen.</summary>
public partial class Camp
{
    private const uint WorldLayer = 1;
    private readonly List<(OmniLight3D Light, float Energy)> _lanterns = new();
    private readonly List<(Node3D Visual, float[] Bob)> _bobbing = new();
    private readonly List<StandardMaterial3D> _tentCloth = new();
    private float _tentGlow, _lit = -1f;

    private void SetupTent(Tuning t, Func<float, float, Vector3> ground)
    {
        const string p = "camp.tent";
        var xz = t.FArr($"{p}.position_xz");
        var (tent, visual) = Place(t, p, "Tent", ground(xz[0], xz[1]));
        RenderLayers.MarkShelter(tent);

        // Tuch mit eigener Kopie des Materials: nur dieses Zelt leuchtet
        var cloth = Enumerable.Range(0, t.Count($"{p}.glow.cloth")).Select(i => t.S($"{p}.glow.cloth.{i}")).ToArray();
        var glow = t.FArr($"{p}.glow.color");
        _tentGlow = t.F($"{p}.glow.energy");
        foreach (var mesh in visual.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>().Append(visual as MeshInstance3D).OfType<MeshInstance3D>())
            for (var i = 0; i < (mesh.Mesh?.GetSurfaceCount() ?? 0); i++)
            {
                if (mesh.GetActiveMaterial(i) is not StandardMaterial3D own || !cloth.Any(c => own.ResourcePath.EndsWith($"/{c}.tres") || own.ResourceName == c)) continue;
                var copy = (StandardMaterial3D)own.Duplicate();
                (copy.EmissionEnabled, copy.Emission, copy.EmissionTexture, copy.EmissionOperator) = (true, new Color(glow[0], glow[1], glow[2]), own.AlbedoTexture, BaseMaterial3D.EmissionOperatorEnum.Multiply);
                copy.EmissionEnergyMultiplier = 0f;
                mesh.SetSurfaceOverrideMaterial(i, copy);
                _tentCloth.Add(copy);
            }
    }

    /// <summary>Einzelstueck am Lager: Bild, Kollision (<c>solid</c>: Mitte x, y, z, Breite, Hoehe, Tiefe, Neigung um Z) und Laterne (<c>light</c>).</summary>
    private (StaticBody3D Body, Node3D Visual) Place(Tuning t, string p, string name, Vector3 at)
    {
        // Mit stock true ist es der Schuppen des Lagers: bedienbar und mit den Stapeln des Bestands
        var shed = t.Has($"{p}.stock") && t.B($"{p}.stock");
        var body = shed ? new Items.StoreShed() : new StaticBody3D();
        (body.Name, body.Position, body.Rotation) = (name, at, new Vector3(0, Mathf.DegToRad(t.F($"{p}.yaw_deg")), 0));
        (body.CollisionLayer, body.CollisionMask) = (shed ? WorldLayer | Player.Interactor.InteractLayer : WorldLayer, 0);
        if (shed)
        {
            body.AddChild(new Items.StockPiles { Name = "Piles" });
            body.AddChild(Items.StoreShed.Front(t));
        }
        for (var i = 0; i < t.Count($"{p}.solid"); i++)
        {
            var s = t.FArr($"{p}.solid.{i}");
            body.AddChild(new CollisionShape3D
            {
                Name = $"Solid{i}", Shape = new BoxShape3D { Size = new Vector3(s[3], s[4], s[5]) },
                Position = new Vector3(s[0], s[1], s[2]), Rotation = new Vector3(0, 0, s.Length > 6 ? Mathf.DegToRad(s[6]) : 0f),
            });
        }
        var visual = ModelLib.Visual(t.S($"{p}.model"), Vector3.One, new Color(0.6f, 0.5f, 0.4f));
        body.AddChild(visual);
        AddChild(body);
        if (!t.Has($"{p}.light")) return (body, visual);
        var (pos, rgb, energy) = (t.FArr($"{p}.light.at"), t.FArr($"{p}.light.color"), t.F($"{p}.light.energy"));
        var light = new OmniLight3D
        {
            Name = "Lantern", Position = new Vector3(pos[0], pos[1], pos[2]), LightColor = new Color(rgb[0], rgb[1], rgb[2]), OmniRange = t.F($"{p}.light.range_m"),
            OmniAttenuation = t.F($"{p}.light.attenuation"), ShadowEnabled = false, Visible = false,
        };
        body.AddChild(light);
        _lanterns.Add((light, energy));
        return (body, visual);
    }

    /// <summary>Tisch, Holzplatz, Laternenpfosten (<c>tuning.camp.gear</c>).</summary>
    private void SetupGear(Tuning t, TerrainSampler terrain, Func<float, float, Vector3> ground)
    {
        for (var i = 0; i < t.Count("camp.gear"); i++)
        {
            var xz = t.FArr($"camp.gear.{i}.position_xz");
            var at = ground(xz[0], xz[1]);
            if (t.Has($"camp.gear.{i}.water") && t.B($"camp.gear.{i}.water")) at.Y = Pond.Level(t, terrain);
            if (t.Has($"camp.gear.{i}.brook") && t.B($"camp.gear.{i}.brook")) at.Y = Brook.LevelAt(xz[0], xz[1]);
            var (_, visual) = Place(t, $"camp.gear.{i}", $"Gear{i}", at);
            if (t.Has($"camp.gear.{i}.bob")) _bobbing.Add((visual, t.FArr($"camp.gear.{i}.bob")));
        }
    }

    /// <summary>Festgetretene Erde ums Feuer (<c>tuning.camp.ground</c>): Aufkleber, die nur das Gelaende treffen.</summary>
    private void SetupGround(Tuning t, Func<float, float, Vector3> ground)
    {
        if (GetNode(WorldPath).GetNodeOrNull<GeometryInstance3D>(t.S("grass.terrain_node")) is not { } core) return;
        core.Layers |= RenderLayers.Ground;
        const string p = "camp.ground";
        var (texture, tint, height) = (Res.Load<Texture2D>(t.S($"{p}.texture")), t.FArr($"{p}.tint"), t.F($"{p}.height_m"));
        for (var i = 0; i < t.Count($"{p}.spots"); i++)
        {
            var s = t.FArr($"{p}.spots.{i}");
            AddChild(new Decal
            {
                Name = $"Ground{i}", Position = ground(s[0], s[1]), Rotation = new Vector3(0, Mathf.DegToRad(s[4]), 0), Size = new Vector3(s[2], height, s[3]),
                TextureAlbedo = texture, Modulate = new Color(tint[0], tint[1], tint[2], t.F($"{p}.alpha")), CullMask = RenderLayers.Ground, UpperFade = 0f, LowerFade = 0f,
            });
        }
    }

    /// <summary>Boote schaukeln: heben sich, rollen und nicken leicht versetzt. Nur das Bild, die Kollision ruht.</summary>
    private void Bob()
    {
        var s = Time.GetTicksMsec() / 1000f;
        foreach (var (visual, b) in _bobbing)
        {
            var w = Mathf.Tau / b[2];
            visual.Position = new Vector3(0f, Mathf.Sin(s * w) * b[0], 0f);
            visual.Rotation = new Vector3(Mathf.Sin(s * w * 0.83f + 1.3f), 0f, Mathf.Sin(s * w * 0.61f) * 0.5f) * Mathf.DegToRad(b[1]);
        }
    }

    private void UpdateLanterns()
    {
        var lit = DayLight.LampNow();
        if (_lanterns.Count == 0 || Mathf.IsEqualApprox(lit, _lit)) return;
        _lit = lit;
        foreach (var (light, energy) in _lanterns) (light.Visible, light.LightEnergy) = (lit > 0f, energy * lit);
        foreach (var m in _tentCloth) m.EmissionEnergyMultiplier = _tentGlow * lit;
    }
}
