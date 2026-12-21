using System.Collections.Generic;

namespace SmokeSpotters.Save;

/// <summary>
/// Spielstand auf der Platte (<c>save.json</c>, Schema in GDD Kap. 12). Schluessel in snake_case.
/// Aendert sich die Form, <see cref="SaveData.CurrentVersion"/> erhoehen und eine Migration schreiben.
/// </summary>
public sealed class SaveData
{
    public const int CurrentVersion = 1;

    public int SaveVersion { get; set; } = CurrentVersion;
    public string GameCode { get; set; } = "";
    public string Build { get; set; } = "";
    public string SavedUtc { get; set; } = "";
    public WorldSave World { get; set; } = new();
    public ProgressSave Progress { get; set; } = new();
    public NodesSave Nodes { get; set; } = new();
    public FiresSave Fires { get; set; } = new();
    public TowerSave Tower { get; set; } = new();
    /// <summary>Je Spielername (bis zur eigenen Steam-AppID gibt es keine feste Kennung).</summary>
    public Dictionary<string, PlayerSave> Players { get; set; } = new();
}

public sealed class WorldSave
{
    public int Day { get; set; }
    public float Hour { get; set; }
}

public sealed class ProgressSave
{
    public int Trust { get; set; }
    public int Credits { get; set; }
    public int BestRank { get; set; }
}

public sealed class NodesSave
{
    /// <summary>Anzahl Sammelstellen beim Speichern: passt sie nicht mehr, werden die Stellen nicht uebernommen.</summary>
    public int Count { get; set; }
    /// <summary>Geleerte Stellen: Index -> Tag, an dem sie geleert wurden.</summary>
    public Dictionary<int, int> Depleted { get; set; } = new();
}

public sealed class FiresSave
{
    public int NextId { get; set; } = 1;
    public bool TutorialDone { get; set; }
    public bool FirstReportDone { get; set; }
    public int WildfireDay { get; set; }
    public int WildfiresToday { get; set; }
    public List<FireSave> Active { get; set; } = new();
}

public sealed class FireSave
{
    public int Id { get; set; }
    public float[] Pos { get; set; } = new float[3];
    public float AgeMin { get; set; }
    public int Stage { get; set; }
    public bool Marked { get; set; }
    public bool Reported { get; set; }
    public float OutInMin { get; set; }
    public bool Tutorial { get; set; }
}

public sealed class TowerSave
{
    /// <summary>Erledigte Reparaturstellen (Kennungen aus tuning.json → repair.spots).</summary>
    public List<string> Repaired { get; set; } = new();
}

public sealed class PlayerSave
{
    public float[] Pos { get; set; } = new float[3];
    public float YawDeg { get; set; }
    public Dictionary<string, int> Inventory { get; set; } = new();
}
