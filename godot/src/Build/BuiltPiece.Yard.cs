using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Bewegliches und Wachsendes an Teilen fuer den Platz: Hochbeet, Eier im Huehnerstall, Fahne, Birne der Lampen, Sitzplaetze.</summary>
public partial class BuiltPiece
{
    private FurnitureDef? _def;
    private Node3D? _crop;
    private StandardMaterial3D? _bulb;
    private float _grown = -1f;

    private void AddYard(BuildShape shape)
    {
        if (_def is null) return;
        if (Function == FurnitureUse.Garden) AddCrop();
        if (Function == FurnitureUse.Coop) AddEggs();
        if (Function == FurnitureUse.Mail) AddMail();
        AddPatio(_def);
        if (DisplayServer.GetName() == "headless") return; // nur Bild
        if (_def.BareM is { } bare) AddBareGround(bare);
        if (_def.LightM is { } at && _def.Model is null && !ModelLib.Exists($"SM_Furn_{Data.Id}")) AddBulb(new Vector3(at[0], at[1], at[2]));
        if (_def.Function == FurnitureRules.FunctionFlag && _def.PointM is { } top) AddFlag(new Vector3(top[0], top[1], top[2]));
    }

    /// <summary>Festgetretene Erde (<c>bare_m</c>) als Aufkleber, der nur das Gelaende trifft, wie am Lagerfeuer (<c>camp.ground</c>).</summary>
    private void AddBareGround(float[] bare)
    {
        var t = GameData.Tuning;
        var tint = t.FArr("camp.ground.tint");
        AddChild(new Decal
        {
            Name = "Bare", Position = new Vector3(bare[0], 0f, bare[1]), Size = new Vector3(bare[2], t.F("camp.ground.height_m"), bare[3]), TextureAlbedo = Res.Load<Texture2D>(t.S("camp.ground.texture")),
            Modulate = new Color(tint[0], tint[1], tint[2], t.F("build.bare.alpha")), CullMask = RenderLayers.Ground, UpperFade = 0f, LowerFade = 0f,
        });
    }

    // ------------------------------------------------------------------ Sitzen

    /// <summary>
    /// Freier Sitzplatz, der dem Spieler am naechsten liegt: X und Z = Lage im Moebel, Y = Blickrichtung in Grad (0 = vorn, +Z).
    /// Moebel ohne <c>seats</c> haben einen Platz in der Mitte.
    /// </summary>
    public Vector3 SeatFor(PlayerController player)
    {
        if (_def?.Seats is not { Count: > 0 } seats) return Vector3.Zero;
        var others = player.GetParent().GetChildren().OfType<PlayerController>().Where(p => p != player && p.NetSeated).Select(p => p.GlobalPosition).ToList();
        var basis = new Basis(Vector3.Up, Mathf.DegToRad(Data.YawDeg));
        var world = seats.Select(s => (Seat: new Vector3(s[0], s[3], s[2]), At: Data.Pos + basis * new Vector3(s[0], 0, s[2]))).ToList();
        var free = world.Where(s => others.All(o => o.DistanceTo(s.At) > 0.3f)).DefaultIfEmpty(world[0]);
        return free.MinBy(s => player.GlobalPosition.DistanceTo(s.At)).Seat;
    }

    // ------------------------------------------------------------------ Hochbeet

    /// <summary>Reife des Hochbeets jetzt (0 bis 1).</summary>
    public float Growth => FurnitureRules.Growth(Data.Flag, TimeService.Instance.Day, _owner.GrowDays(Data.Pos));

    private string GardenPrompt()
    {
        var left = Data.Flag + _owner.GrowDays(Data.Pos) - TimeService.Instance.Day;
        return $"{Tr(_nameKey)}: {(left <= 0 ? Tr("GARDEN_PICK") : string.Format(Tr(left == 1 ? "GARDEN_WAIT_ONE" : "GARDEN_WAIT"), left))}";
    }

    /// <summary>
    /// Pflanzen auf der Erde (<c>point_m</c>): ein Modell je Stufe (<c>SM_Prop_GardenStage1</c> bis 3, die letzte ist reif). Fehlt eines,
    /// wachsen Straeucher aus Quadern ueber die Groesse.
    /// </summary>
    private void AddCrop()
    {
        var at = _def?.PointM is { } p ? new Vector3(p[0], p[1], p[2]) : Vector3.Zero;
        _crop = new Node3D { Name = "Crop", Position = at };
        var models = Enumerable.Range(1, CropStages).Select(i => $"SM_Prop_GardenStage{i}").ToList();
        if (_cropModels = models.All(ModelLib.Exists))
            foreach (var model in models) _crop.AddChild(Res.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>());
        else
        {
            var t = GameData.Tuning;
            var leaf = new StandardMaterial3D { AlbedoColor = BuildShapes.BoxColor(t, "leaf", Colors.Green), Roughness = 1f };
            var berry = new StandardMaterial3D { AlbedoColor = BuildShapes.BoxColor(t, "paint", Colors.Red), Roughness = 0.8f };
            for (var i = 0; i < 4; i++)
            {
                var x = (i - 1.5f) * 0.36f;
                _crop.AddChild(new MeshInstance3D { Mesh = new BoxMesh { Size = new Vector3(0.26f, 0.34f, 0.3f) }, Position = new Vector3(x, 0.17f, (i % 2 - 0.5f) * 0.14f), MaterialOverride = leaf });
                _crop.AddChild(new MeshInstance3D { Name = $"Fruit{i}", Mesh = new BoxMesh { Size = Vector3.One * 0.06f }, Position = new Vector3(x + 0.09f, 0.26f, (i % 2 - 0.5f) * 0.14f + 0.15f), MaterialOverride = berry });
            }
        }
        AddChild(_crop);
        UpdateCrop();
    }

    private const int CropStages = 3;
    private bool _cropModels;

    private void UpdateCrop()
    {
        if (_crop is null || Mathf.IsEqualApprox(Growth, _grown)) return;
        _grown = Growth;
        if (_cropModels)
        {
            var stage = FurnitureRules.CropStage(_grown, CropStages);
            for (var i = 0; i < CropStages; i++) _crop.GetChild<Node3D>(i).Visible = i == stage;
            return;
        }
        _crop.Scale = Vector3.One * Mathf.Lerp(GameData.Tuning.F("build.garden.seedling_scale"), 1f, _grown);
        foreach (var node in _crop.FindChildren("Fruit*", nameof(Node3D), true, false)) ((Node3D)node).Visible = _grown >= 1f; // erst reif
    }

    // ------------------------------------------------------------------ Huehnerstall

    private Node3D? _nest;

    /// <summary>Eier, die jetzt im Legekasten liegen.</summary>
    public int EggsNow => FurnitureRules.Eggs(Data.Flag, TimeService.Instance.Day, GameData.Tuning.I("build.coop.per_day"), GameData.Tuning.I("build.coop.max"));

    private string CoopPrompt() => $"{Tr(_nameKey)}: {EggsNow switch { 0 => Tr("COOP_EMPTY"), 1 => Tr("COOP_TAKE_ONE"), var n => string.Format(Tr("COOP_TAKE"), n) }}";

    /// <summary>Ein Modell je moegliches Ei im offenen Legekasten (<c>build.coop.nest_m</c>); sichtbar sind so viele, wie gelegt sind.</summary>
    private void AddEggs()
    {
        var t = GameData.Tuning;
        if (!ModelLib.Exists(t.S("build.coop.egg_model"))) return;
        _nest = new Node3D { Name = "Nest" };
        for (var i = 0; i < t.I("build.coop.max"); i++)
        {
            var at = t.FArr($"build.coop.nest_m.{i % t.Count("build.coop.nest_m")}");
            var egg = Res.Load<PackedScene>(ModelLib.Path(t.S("build.coop.egg_model"))).Instantiate<Node3D>();
            (egg.Position, egg.Rotation) = (new Vector3(at[0], at[1], at[2]), new Vector3(0f, Mathf.DegToRad(at[3]), 0f));
            _nest.AddChild(egg);
        }
        AddChild(_nest);
        UpdateEggs();
    }

    private void UpdateEggs()
    {
        if (_nest is null) return;
        for (var i = 0; i < _nest.GetChildCount(); i++) _nest.GetChild<Node3D>(i).Visible = i < EggsNow;
    }

    // ------------------------------------------------------------------ Licht, Fahne

    /// <summary>Gluehbirne am Lichtpunkt, solange das Modell fehlt: leuchtet mit der Lampe.</summary>
    private void AddBulb(Vector3 at)
    {
        _bulb = GlowMaterial();
        AddChild(new MeshInstance3D
        {
            Name = "Bulb", Position = at, MaterialOverride = _bulb, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            Mesh = new SphereMesh { Radius = 0.055f, Height = 0.11f, RadialSegments = 10, Rings = 5 },
        });
    }

    public static StandardMaterial3D GlowMaterial()
    {
        var color = BuildShapes.Rgb(GameData.Tuning.FArr("build.function.light.color"));
        return new StandardMaterial3D { AlbedoColor = color.Lerp(Colors.White, 0.4f), EmissionEnabled = true, Emission = color, EmissionEnergyMultiplier = 0f, Roughness = 0.4f };
    }

    /// <summary>Fenster: Scheiben mit <paramref name="glass"/> belegen und auf Licht (+1/-1 = Aussenseite lokal +Z/-Z, 0 = dunkel) stellen. Falsch, wenn es keine Scheibe hat.</summary>
    public bool LightWindow(Material? glass, float lit)
    {
        var found = false;
        foreach (var node in FindChildren("*", nameof(MeshInstance3D), true, false))
        {
            if (node is not MeshInstance3D { Mesh: { } mesh } instance) continue;
            for (var i = 0; i < mesh.GetSurfaceCount(); i++)
            {
                if ((mesh.SurfaceGetMaterial(i)?.ResourceName ?? "") != "PAL_Glass") continue;
                found = true;
                if (glass is null) continue;
                instance.SetSurfaceOverrideMaterial(i, glass);
                instance.SetInstanceShaderParameter("lit", lit);
            }
        }
        return found;
    }

    private StandardMaterial3D? _shade;

    /// <summary>Stoffschirm einer Lampe: eigenes Material, dessen Bild mitleuchtet (Licht scheint durch).</summary>
    private void AddShade(string material)
    {
        foreach (var node in FindChildren("*", nameof(MeshInstance3D), true, false))
        {
            if (node is not MeshInstance3D { Mesh: { } mesh } instance) continue;
            for (var i = 0; i < mesh.GetSurfaceCount(); i++)
            {
                if (mesh.SurfaceGetMaterial(i) is not StandardMaterial3D source || source.ResourceName != material) continue;
                _shade ??= (StandardMaterial3D)source.Duplicate();
                _shade.EmissionEnabled = true;
                _shade.Emission = BuildShapes.Rgb(GameData.Tuning.FArr("build.function.light.color"));
                _shade.EmissionEnergyMultiplier = 0f;
                instance.SetSurfaceOverrideMaterial(i, _shade);
            }
        }
    }

    private void UpdateGlow(float factor)
    {
        if (_shade is not null) _shade.EmissionEnergyMultiplier = factor * GameData.Tuning.F("build.function.light.shade_glow");
        if (_bulb is not null) _bulb.EmissionEnergyMultiplier = factor * GameData.Tuning.F("build.function.light.bulb_glow");
    }

    /// <summary>
    /// Fahne in Windrichtung (<c>wind.dir_deg</c>): Tuch <c>SM_Prop_Flag</c> (Ursprung = Mastkante oben, haengt nach +X), sonst ein feines
    /// Netz mit Streifen. Die Wellen macht <c>flag.gdshader</c>.
    /// </summary>
    private void AddFlag(Vector3 at)
    {
        var t = GameData.Tuning;
        var size = t.FArr("build.flag.size_m");
        var (mesh, local) = Scatter.LoadMesh("SM_Prop_Flag");
        var model = mesh is not null;
        if (mesh is null) mesh = FlagMesh(size);
        else mesh = (Mesh)mesh.Duplicate();
        for (var s = 0; s < mesh.GetSurfaceCount(); s++)
        {
            var material = new ShaderMaterial { Shader = Res.Load<Shader>(t.S("build.flag.shader")) };
            material.SetShaderParameter("length_m", size[0]);
            material.SetShaderParameter("height_m", size[1]);
            material.SetShaderParameter("striped", model ? 0f : 1f);
            material.SetShaderParameter("color_a", BuildShapes.Rgb(t.FArr("build.flag.color_a")));
            material.SetShaderParameter("color_b", BuildShapes.Rgb(t.FArr("build.flag.color_b")));
            if (mesh.SurfaceGetMaterial(s) is BaseMaterial3D source)
            {
                material.SetShaderParameter("albedo", source.AlbedoColor);
                material.SetShaderParameter("roughness", source.Roughness);
                material.SetShaderParameter("metallic", source.Metallic);
                material.SetShaderParameter("vertex_tint", source.VertexColorUseAsAlbedo ? 1f : 0f);
                if (source.AlbedoTexture is { } texture) material.SetShaderParameter("albedo_tex", texture);
            }
            mesh.SurfaceSetMaterial(s, material);
        }
        // Lokal +X zeigt in Windrichtung (Grad: 0 = +X, 90 = +Z), unabhaengig von der Drehung des Masts
        var turn = new Basis(Vector3.Up, -Mathf.DegToRad(t.F("wind.dir_deg") + Data.YawDeg));
        AddChild(new MeshInstance3D { Name = "Flag", Mesh = mesh, Transform = new Transform3D(turn, at + turn.X * t.F("build.flag.offset_m")) * local, CustomAabb = mesh.GetAabb().Grow(1f) });
    }

    private static Mesh FlagMesh(float[] size)
    {
        var tool = new SurfaceTool();
        tool.Begin(Mesh.PrimitiveType.Triangles);
        const int nx = 14, ny = 4;
        for (var y = 0; y <= ny; y++)
        for (var x = 0; x <= nx; x++)
        {
            tool.SetNormal(Vector3.Back);
            tool.SetUV(new Vector2(x / (float)nx, y / (float)ny));
            tool.AddVertex(new Vector3(x * size[0] / nx, -y * size[1] / ny, 0));
        }
        for (var y = 0; y < ny; y++)
        for (var x = 0; x < nx; x++)
        {
            var i = y * (nx + 1) + x;
            foreach (var k in new[] { i, i + 1, i + nx + 1, i + 1, i + nx + 2, i + nx + 1 }) tool.AddIndex(k);
        }
        return tool.Commit();
    }
}
