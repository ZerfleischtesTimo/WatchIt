using System.Collections.Generic;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Wind in der Vegetation (<c>tuning.json</c> → <c>wind</c>): Modelle aus <c>wind.models</c> (Modellname → Auslenkung der Spitze in Metern)
/// bekommen statt des Palettenmaterials den Shader <c>vegetation_wind.gdshader</c> mit gleicher Farbe. Reine Darstellung;
/// ohne Renderer (Tests) oder mit <c>wind.enabled</c> false bleibt das Mesh, wie es ist.
/// </summary>
public static class Wind
{
    private static readonly Dictionary<string, Mesh> Cache = new();
    private static Shader? _back, _both;

    /// <summary>Auslenkung an der Spitze fuer ein Modell (0 = steht still).</summary>
    public static float SwayFor(Tuning t, string model) =>
        t.Has("wind.enabled") && t.B("wind.enabled") && t.Has($"wind.models.{model}") ? t.F($"wind.models.{model}") : 0f;

    /// <summary>Mesh des Modells mit Wind-Material; unveraendert, wenn fuer das Modell kein Wind gilt.</summary>
    public static Mesh For(string model, Mesh mesh)
    {
        var t = GameData.Tuning;
        var sway = SwayFor(t, model);
        if (sway <= 0f || DisplayServer.GetName() == "headless") return mesh;
        if (Cache.TryGetValue(model, out var done) && GodotObject.IsInstanceValid(done)) return done;

        _back ??= Res.Load<Shader>(t.S("wind.shader"));
        // Blaetter und Halme sind oft beidseitig sichtbar: gleiche Shader-Quelle, nur ohne Rueckseiten-Culling.
        _both ??= new Shader { Code = _back.Code.Replace("cull_back", "cull_disabled").Replace("//CARDS ", "") };
        var dir = Vector2.FromAngle(Mathf.DegToRad(t.F("wind.dir_deg")));
        var copy = (Mesh)mesh.Duplicate();
        var height = Mathf.Max(copy.GetAabb().End.Y, 0.1f);
        for (var s = 0; s < copy.GetSurfaceCount(); s++)
        {
            if (copy.SurfaceGetMaterial(s) is not BaseMaterial3D source) continue;
            var mat = new ShaderMaterial { Shader = source.CullMode == BaseMaterial3D.CullModeEnum.Disabled ? _both : _back };
            mat.SetShaderParameter("albedo", source.AlbedoColor);
            mat.SetShaderParameter("roughness", source.Roughness);
            if (source.AlbedoTexture is { } albedo) mat.SetShaderParameter("albedo_tex", albedo);
            if (source.NormalTexture is { } normal) mat.SetShaderParameter("normal_tex", normal);
            // Zweig-Karten (gen_foliage.py) haben Alpha: ausschneiden, und das Laub laesst Licht durch.
            var cards = source.Transparency == BaseMaterial3D.TransparencyEnum.AlphaScissor;
            mat.SetShaderParameter("cutout", cards ? source.AlphaScissorThreshold : 0f);
            mat.SetShaderParameter("backlight", cards ? source.Backlight : Colors.Black);
            mat.SetShaderParameter("sway_m", sway);
            mat.SetShaderParameter("height_m", height);
            mat.SetShaderParameter("wind_dir", dir);
            foreach (var key in new[] { "speed", "gust_len_m", "gust_speed", "flutter" }) mat.SetShaderParameter(key, t.F($"wind.{key}"));
            copy.SurfaceSetMaterial(s, mat);
        }
        return Cache[model] = copy;
    }

    /// <summary>Alle Meshes unter einem instanzierten Modell auf Wind umstellen (Einzelstuecke wie das Schilf am Weiher).</summary>
    public static void Apply(string model, Node root)
    {
        if (SwayFor(GameData.Tuning, model) <= 0f) return;
        foreach (var node in root.FindChildren("*", nameof(MeshInstance3D), true, false))
            if (node is MeshInstance3D { Mesh: { } mesh } mi) mi.Mesh = For(model, mesh);
        if (root is MeshInstance3D { Mesh: { } own } self) self.Mesh = For(model, own);
    }
}
