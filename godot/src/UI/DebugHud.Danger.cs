using SmokeSpotters.Fires;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD: Gefahrenstufe des Tages, angehaengt an die Uhrzeile («Tag 3 · 14:20 · Nachmittag · Gefahr: mässig»).
/// Die Spalte oben in der Mitte ist mit Ziel, Uhr, Auftrag und Schlafzeile voll, darum keine eigene Zeile.
/// </summary>
public partial class DebugHud
{
    /// <summary>Anhang fuer die Uhrzeile; leer, solange keine Stufe bekannt ist (Client vor dem ersten Stand).</summary>
    private string DangerSuffix() =>
        _fires.Danger > 0 ? " · " + string.Format(Tr("HUD_DANGER"), Tr(FireSystem.DangerKey(_fires.Danger))) : "";
}
