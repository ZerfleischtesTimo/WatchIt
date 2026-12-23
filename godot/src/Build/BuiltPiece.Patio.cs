using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Feierabend am Turm: Haengendes (Schaukelbank, Windspiel), Wasser mit Dampf (Badezuber, Regentonne, Vogeltraenke), Knistern offener Feuer.</summary>
public partial class BuiltPiece
{
    private Sway? _sway;

    private void AddPatio(FurnitureDef def)
    {
        _sway = Sway.For(this, def, _visual?.GetNodeOrNull<Node3D>("Hanging"));
        if (_sway is not null) AddChild(_sway);
        if (DisplayServer.GetName() == "headless") return; // nur Bild und Ton
        if (def.WaterM is { } water) AddWater(water, def.Steam);
        if (def.FireM is not null) AddLoop("audio.sources.hearth_fire", GameData.Tuning.S("audio.sources.hearth_fire.path"));
    }

    /// <summary>Verschiebung des Sitzplatzes durch das Schaukeln (Weltkoordinaten), sonst null.</summary>
    public Vector3 SeatSway => _sway?.SeatOffset(GameData.Tuning.F("build.function.sit.seat_height_m")) ?? Vector3.Zero;

    /// <summary>Wohin man aufsteht: <c>stand_m</c> des Moebels, sonst vor dem Platz.</summary>
    public Vector3? StandPoint => _def?.StandM is { } s ? Data.Pos + new Basis(Vector3.Up, Mathf.DegToRad(Data.YawDeg)) * new Vector3(s[0], 0f, s[1]) : null;

    /// <summary>Wasserspiegel als Scheibe [x, y, z, Radius], ueber warmem Wasser Dampf (<c>build.water</c>).</summary>
    private void AddWater(float[] at, bool steam)
    {
        var t = GameData.Tuning;
        const string p = "build.water";
        var material = new ShaderMaterial { Shader = Res.Load<Shader>(t.S($"{p}.shader")) };
        material.SetShaderParameter("color", BuildShapes.Rgb(t.FArr(steam ? $"{p}.warm_color" : $"{p}.color")));
        material.SetShaderParameter("alpha", t.F($"{p}.alpha"));
        material.SetShaderParameter("ripple", t.F(steam ? $"{p}.warm_ripple" : $"{p}.ripple"));
        material.SetShaderParameter("radius", at[3]);
        var pos = new Vector3(at[0], at[1], at[2]);
        AddChild(new MeshInstance3D
        {
            Name = "Water", Position = pos, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            Mesh = new PlaneMesh { Size = Vector2.One * at[3] * 2f, Material = material },
        });
        if (steam) AddChild(BuildService.Puffs(t, $"{p}.steam", BuildService.PuffMaterial(t, $"{p}.steam"), pos));
    }
}
