using System.Collections.Generic;

namespace SmokeSpotters.Save;

/// <summary>Stand der Auftraege (QuestService) im Spielstand.</summary>
public sealed class QuestSave
{
    /// <summary>Kennung des aktiven Auftrags aus quests.json (leer = keiner gespeichert oder alle erledigt).</summary>
    public string Active { get; set; } = "";
    /// <summary>Fortschritt des aktiven Auftrags beim Speichern (nur zur Ansicht; beim Laden wird neu gerechnet).</summary>
    public int Progress { get; set; }
    /// <summary>Erledigte Auftraege in der Reihenfolge der Daten.</summary>
    public List<string> Done { get; set; } = new();
    /// <summary>Ereigniszaehler seit Spielbeginn («gathered:wood», «reported» ...).</summary>
    public Dictionary<string, int> Counters { get; set; } = new();
}
