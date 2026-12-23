using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Nasser Glanz auf Gebautem (<c>weather_look.sheen</c>, Shader <c>wet_sheen.gdshader</c>): ein zweiter Durchgang ueber dem Modell, der nur
/// zugeschaltet ist, solange es draussen nass ist. Was im Freien steht, meldet sich mit <see cref="Mark"/> an.
/// </summary>
public static class WetSheen
{
    /// <summary>Wo das Teil nass wird: nur obenauf (Dach), nur an der Vorderseite (Wand), ringsum (Zaun, Weg, Geruest).</summary>
    public enum Face { Top, Front, All }

    private const string Group = "wet_sheen", FaceKey = "wet_face", ShaderPath = "res://assets/shaders/wet_sheen.gdshader";
    private static ShaderMaterial[]? _materials;
    private static bool _on;

    /// <summary>Alle Flaechen unter <paramref name="root"/> anmelden; null = bleibt trocken (Teil steht jetzt drinnen).</summary>
    public static void Mark(Node root, Face? face)
    {
        foreach (var mesh in root.FindChildren("*", nameof(GeometryInstance3D), true, false).OfType<GeometryInstance3D>().Prepend(root as GeometryInstance3D))
        {
            if (mesh is null || mesh is not (MeshInstance3D or MultiMeshInstance3D)) continue;
            if (face is { } f)
            {
                mesh.SetMeta(FaceKey, (int)f);
                if (!mesh.IsInGroup(Group)) mesh.AddToGroup(Group);
                mesh.MaterialOverlay = _on ? Material(f) : null;
            }
            else if (mesh.IsInGroup(Group))
            {
                mesh.RemoveFromGroup(Group);
                mesh.MaterialOverlay = null;
            }
        }
    }

    /// <summary>Jedes Bild mit der Naesse von jetzt: schaltet den Ueberzug an und aus.</summary>
    public static void Update(SceneTree tree, float wet)
    {
        var on = wet > GameData.Tuning.F("weather_look.sheen.from");
        if (on == _on) return;
        _on = on;
        foreach (var mesh in tree.GetNodesInGroup(Group).OfType<GeometryInstance3D>()) mesh.MaterialOverlay = on ? Material((Face)mesh.GetMeta(FaceKey).AsInt32()) : null;
    }

    private static ShaderMaterial Material(Face face)
    {
        _materials ??= System.Enum.GetValues<Face>().Select(f =>
        {
            var t = GameData.Tuning;
            var material = new ShaderMaterial { Shader = Res.Load<Shader>(ShaderPath) };
            material.SetShaderParameter("side", f == Face.Top ? 0f : t.F("weather_look.sheen.side"));
            material.SetShaderParameter("outward", f == Face.Front ? 1f : 0f);
            material.SetShaderParameter("dark", t.F("weather_look.sheen.dark"));
            material.SetShaderParameter("rough", t.F("weather_look.sheen.rough"));
            return material;
        }).ToArray();
        return _materials[(int)face];
    }
}
