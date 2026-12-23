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
    /// <summary>Lager am Turm und Kochstelle. Fehlt in aelteren Staenden: dann leer.</summary>
    public StorageSave Storage { get; set; } = new();
    /// <summary>Auftraege (QuestService). Fehlt in aelteren Staenden: die Reihe beginnt dann vorne.</summary>
    public QuestSave Quests { get; set; } = new();
    /// <summary>Zaehler des laufenden Tages (DutyService). Fehlt in aelteren Staenden: der Tag beginnt dann frisch.</summary>
    public DutySave Duty { get; set; } = new();
    /// <summary>Warteliste und Abwurfkiste (OrderService). Fehlt in aelteren Staenden: dann leer.</summary>
    public OrdersSave Orders { get; set; } = new();
    /// <summary>Frei gesetzte Moebel und Bauteile (BuildService). Fehlt in aelteren Staenden: dann steht nichts.</summary>
    public List<BuiltSave> Built { get; set; } = new();
    /// <summary>Gelieferte Musterbuecher und Fundstuecke (Build.UnlockService). Fehlt in aelteren Staenden: dann nichts davon.</summary>
    public UnlockSave Unlocks { get; set; } = new();
    /// <summary>Abgelegte Haufen in der Welt (Items/GroundItems.cs). Kam spaeter dazu: fehlt es, liegt nichts herum.</summary>
    public List<GroundSave> Ground { get; set; } = new();
    /// <summary>Gefaellte Baeume (World/TreeFelling.cs): Lage in Dezimetern [x, z]. Fehlt es, steht der ganze Wald.</summary>
    public List<int[]> Felled { get; set; } = new();
    /// <summary>Fotoalbum (Photo/PhotoService.cs), Bilder im Ordner <c>photos/</c> daneben. Fehlt es, ist das Album leer.</summary>
    public List<PhotoSave> Photos { get; set; } = new();
    /// <summary>Gefundene Fundstuecke (world.json → curios), in der Reihenfolge des Findens.</summary>
    public List<string> Curios { get; set; } = new();
    /// <summary>Je Spielername (bis zur eigenen Steam-AppID gibt es keine feste Kennung).</summary>
    public Dictionary<string, PlayerSave> Players { get; set; } = new();
}

public sealed class PhotoSave
{
    public int Id { get; set; }
    public string File { get; set; } = "";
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
    /// <summary>Angeschlagene Stellen (Baum, Fels): Index -> Zustand aus <c>ResourceNodes.HitStates</c>.</summary>
    public Dictionary<int, int[]> Hits { get; set; } = new();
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
    /// <summary>
    /// Die Huelle des Turms steht als Startteile in <c>built</c> (seit dem Umbau «Turm = Kern + Startteile»). Fehlt in aelteren
    /// Staenden (falsch): Dann setzt das Laden die Startteile neu und uebernimmt <see cref="Repaired"/> auf sie.
    /// </summary>
    public bool Parts { get; set; }
    /// <summary>Hoechste je erreichte Turmstufe (sinkt nie, haelt Freischaltungen). Fehlt in aelteren Staenden: 0 = aktuelle Stufe.</summary>
    public int BestStage { get; set; }
}

public sealed class DutySave
{
    /// <summary>Tag, zu dem die Zaehler gehoeren (0 = keine gespeichert).</summary>
    public int Day { get; set; }
    public int Collected { get; set; }
    public int Reports { get; set; }
    public int Wildfires { get; set; }
    public bool Checkin { get; set; }
    /// <summary>Vertrauen und Gutschriften am Tagesbeginn, fuer die Differenz in der Tagesbilanz.</summary>
    public int TrustStart { get; set; }
    public int CreditsStart { get; set; }
}

public sealed class StorageSave
{
    /// <summary>Gemeinsamer Lagerbestand: Material -> Menge.</summary>
    public Dictionary<string, int> Items { get; set; } = new();
    /// <summary>Kochstelle: was kocht oder fertig wartet. Fehlt in aelteren Staenden: dann ist sie frei.</summary>
    public CookSave Cooking { get; set; } = new();
}

/// <summary>Zustand der Kochstelle (CraftService.Cooking.cs). Leeres Rezept = frei.</summary>
public sealed class CookSave
{
    /// <summary>Kochrezept, das kocht oder dessen Ergebnis wartet (leer = nichts).</summary>
    public string Recipe { get; set; } = "";
    /// <summary>Stueck des Ergebnisses, die noch niemand genommen hat (beim Kochen: das ganze Ergebnis).</summary>
    public int Waiting { get; set; }
    /// <summary>Restliche Kochzeit beim Speichern (0 = war fertig). Beim Laden gilt das Gericht in jedem Fall als fertig.</summary>
    public float LeftS { get; set; }
}

/// <summary>Ein frei gesetztes Teil (BuildService): Moebel aus furniture.json oder Bauteil aus buildparts.json.</summary>
public sealed class BuiltSave
{
    public string Id { get; set; } = "";
    public float[] Pos { get; set; } = new float[3];
    /// <summary>Drehung um die Hochachse in Grad.</summary>
    public float YawDeg { get; set; }
    /// <summary>Zustand: <c>ok</c>, <c>broken</c> oder <c>boarded</c> (Build.PartState). Fehlt in aelteren Staenden: dann heil.</summary>
    public string State { get; set; } = "ok";
    /// <summary>Startteil des Turms: Knotenname aus <c>tower_parts.json</c> (Zuordnung zu den Reparaturstellen). Sonst leer.</summary>
    public string Node { get; set; } = "";
    /// <summary>Eigener Stand (Build.Placed.Flag): Tuer zu = 1, Hochbeet = Tag der Pflanzung. Fehlt in aelteren Staenden: 0 (Tuer offen).</summary>
    public int Flag { get; set; }
    /// <summary>Anstrich: Farbnamen aus <c>palette.json → paint_sets</c> fuer Flaeche, Rahmen, Innenseite (Build.PaintRules). Fehlt = ungestrichen.</summary>
    public string[]? Paint { get; set; }
}

public sealed class PlayerSave
{
    public float[] Pos { get; set; } = new float[3];
    public float YawDeg { get; set; }
    public Dictionary<string, int> Inventory { get; set; } = new();
    public List<string> Tools { get; set; } = new();
    public string Equipped { get; set; } = "";
    /// <summary>Saettigung (SurvivalService). Fehlt in aelteren Staenden: dann gilt der Startwert.</summary>
    public float? Satiety { get; set; }
}

/// <summary>Ein abgelegter Haufen: Sache, Anzahl, Lage (Weltkoordinaten, Boden).</summary>
public sealed class GroundSave
{
    public string Id { get; set; } = "";
    public int Count { get; set; }
    public float[] Pos { get; set; } = new float[3];
}
