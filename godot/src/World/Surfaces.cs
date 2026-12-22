using Godot;

namespace SmokeSpotters.World;

/// <summary>
/// Oberflaechen-Materialien (erzeugt von <c>tools/textures/gen_materials.py</c>): Die Textur ist ein Farbfaktor unter 1, darum hebt das
/// Material seine Albedofarbe um den Faktor <c>gain</c> (Metadaten) an. Wer einem solchen Material eine neue Farbe gibt, nimmt <see cref="SetColor"/>.
/// </summary>
public static class Surfaces
{
    private const string GainMeta = "gain";

    /// <summary>Faktor je Farbkanal (linear) eines Oberflaechen-Materials, sonst 1.</summary>
    public static Color GainOf(Material material) => material.HasMeta(GainMeta) ? material.GetMeta(GainMeta).AsColor() : Colors.White;

    /// <summary>Setzt die sichtbare Farbe; der Texturfaktor wird herausgerechnet.</summary>
    public static void SetColor(BaseMaterial3D material, Color color)
    {
        var (g, c) = (GainOf(material), color.SrgbToLinear());
        material.AlbedoColor = new Color(c.R * g.R, c.G * g.G, c.B * g.B, color.A).LinearToSrgb();
    }

    /// <summary>
    /// Kopie fuer einfache Koerper ohne eigene UVs und Vertexfarben (Eckleisten): Textur dreiseitig in Metern projiziert.
    /// </summary>
    public static Material ForPlainBody(Material source)
    {
        if (source is not BaseMaterial3D { AlbedoTexture: not null } textured) return source;
        var copy = (BaseMaterial3D)textured.Duplicate();
        copy.Uv1Triplanar = true;
        copy.Uv1WorldTriplanar = true;
        copy.VertexColorUseAsAlbedo = false;
        return copy;
    }
}
