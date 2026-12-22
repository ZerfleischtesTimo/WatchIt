using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Render-Ebenen (<c>tuning.render</c>). Wald und Streuung (MultiMesh-Kacheln von 64 m) liegen auf der Ebene <c>bulk_layer</c>.
/// Punktlichter (Lagerfeuer, Lampen) lassen diese Ebene beim Schattenwurf aus: Godot sortiert eine Kachel nur als Ganzes aus,
/// jede Wuerfelseite des Lichtschattens zeichnete sonst die ganze Kachel mit tausenden Tannen (Messung 22.12.2026: nachts
/// 13.4 statt 10.6 ms GPU, doppelt so viele Draws). Licht bekommen die Kacheln weiterhin; nur ihr Schatten im Lampenlicht fehlt.
/// Die Sonne wirft ihre Schatten unveraendert.
/// </summary>
public static class RenderLayers
{
    /// <summary>Bitmaske der Ebene fuer Wald und Streuung.</summary>
    public static uint Bulk => 1u << (GameData.Tuning.I("render.bulk_layer") - 1);

    /// <summary>Kachel von Wald oder Streuung auf die eigene Ebene legen.</summary>
    public static void MarkBulk(VisualInstance3D node) => node.Layers = Bulk;

    /// <summary>Punktlicht: Wald und Streuung werfen in seinem Licht keine Schatten.</summary>
    public static void SkipBulkShadows(Light3D light) => light.ShadowCasterMask = WithoutBulk;

    /// <summary>Alles ausser Wald und Streuung (Punktlicht-Schatten, Sonde in der Kabine).</summary>
    public static uint WithoutBulk => AllLayers & ~Bulk;

    private const uint AllLayers = 0xFFFFF; // 20 Render-Ebenen
}
