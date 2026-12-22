using System.Collections.Generic;

namespace SmokeSpotters.Save;

/// <summary>Freigeschaltetes der Gruppe (Build.UnlockService) im Spielstand. Rang und Turmstufe stehen an ihrem Ort.</summary>
public sealed class UnlockSave
{
    /// <summary>Gelieferte Katalogposten (Musterbuecher, Sets) und Fundstuecke: Kennungen aus equipment.json bzw. progression.unlocks.finds.</summary>
    public List<string> Owned { get; set; } = new();
    /// <summary>Geleerte Fundstellen seit dem letzten Fundstueck (fuer die Garantie <c>finds.pity</c>).</summary>
    public int SinceFind { get; set; }
}
