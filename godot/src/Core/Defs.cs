using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace SmokeSpotters.Core;

// Typisierte Abbilder von data/*.json. JSON-Namen sind snake_case (Naming-Policy in GameDb).
// Unbekannte Felder sind ein Ladefehler: Wer ein Feld in den Daten ergaenzt, ergaenzt es auch hier.

public sealed record UnlockDef
{
    public int? TowerStage { get; init; }
    public int? Rank { get; init; }
    public string? Catalog { get; init; }
    public string? Tape { get; init; }
    /// <summary>Fundstueck aus <c>progression.unlocks.finds</c> (alter Bauplan), siehe <c>Build/UnlockService.cs</c>.</summary>
    public string? Find { get; init; }
}

// ---------- buildparts.json ----------
public sealed record CategoryDef
{
    public required string Id { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
}

public sealed record MenuGroupDef
{
    public required string Id { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    /// <summary>Kennung, Slot, «yard», Tag, Kategorie oder «furniture».</summary>
    public required List<string> Takes { get; init; }
}

public sealed record BuildPartDef
{
    public required string Id { get; init; }
    public required string Category { get; init; }
    public required string Slot { get; init; }
    public bool Core { get; init; }
    public required Dictionary<string, int> Cost { get; init; }
    public required float PaintM2 { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public Dictionary<string, JsonElement>? Effects { get; init; }
    public UnlockDef? Unlock { get; init; }
    public string? Opening { get; init; }
    public string? Fits { get; init; }
    public int[]? Footprint { get; init; }
    public string? Requires { get; init; }
    /// <summary>Hoehe eines Wandteils im Bausystem, wenn es nicht <c>build.wall_height_m</c> hoch ist (halbhohe Wand).</summary>
    public float? HeightM { get; init; }
    /// <summary>Im Baumenue sichtbar, aber «kommt spaeter» (das System oder der Weg zur Freischaltung fehlt noch).</summary>
    public bool Later { get; init; }
    /// <summary>Gestalt: Dach <c>flat</c>, <c>deck</c>, <c>gable</c>, <c>pyramid</c>, <c>shed</c>; Treppe <c>ladder</c>, <c>switch</c>, <c>spiral</c> (fehlt = gerade).</summary>
    public string? Shape { get; init; }
    /// <summary>Anbauteile (<c>deco_ext</c>): <c>edge</c> = an Wand oder Gelaender, <c>top</c> = steht frei unter offenem Himmel.</summary>
    public string? Mount { get; init; }
    /// <summary>Bedienung: <c>door</c> (auf/zu), <c>deposit</c> (einlagern), <c>bell</c> (laeuten).</summary>
    public string? Function { get; init; }
    /// <summary>So weit woelbt sich das Wandmodell auf seiner Vorderseite ueber die Wandstaerke hinaus (Blockbohlen, Fensterfutter): Wandmoebel haengen davor.</summary>
    public float? BulgeM { get; init; }
    /// <summary>Verkleidung einer Wand; Waende mit Oeffnung uebernehmen sie von der naechsten Nachbarwand (<see cref="Build.WallCladding"/>).</summary>
    public string? Cladding { get; init; }
    /// <summary>Gemuetlichkeit eines Stuecks (fehlt = Wert der Kategorie aus <c>cozy.part_points</c>).</summary>
    public int? Comfort { get; init; }
    /// <summary>Quader des Teils (Rueckfall, Kollision, Vorgabe fuers Modell).</summary>
    public List<ShapeBoxDef>? Boxes { get; init; }
    /// <summary>Angel des beweglichen Fluegels (Quader mit <c>leaf</c>), Drehachse senkrecht.</summary>
    public float[]? HingeM { get; init; }
}

/// <summary>Quader in der Gestalt eines Teils: Mitte und Groesse in Metern (Y oben), Farbe aus <c>build.place.colors</c>.</summary>
public sealed record ShapeBoxDef
{
    public required float[] At { get; init; }
    public required float[] Size { get; init; }
    public string? Mat { get; init; }
    /// <summary>Steht im Weg (falsch = nur Bild).</summary>
    public bool Solid { get; init; } = true;
    /// <summary>Gehoert zum beweglichen Fluegel.</summary>
    public bool Leaf { get; init; }
}

public sealed record BuildPartsFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required List<CategoryDef> Categories { get; init; }
    public required List<BuildPartDef> Parts { get; init; }
    /// <summary>Gruppen des Baumenues in der Reihenfolge der Anzeige.</summary>
    public required List<MenuGroupDef> Menu { get; init; }
}

// ---------- equipment.json ----------
public sealed record ToolDef
{
    public required string Id { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public float? OpticMult { get; init; }
    public int? Zoom { get; init; }
    public bool Start { get; init; }
    public bool Found { get; init; }
    public int? Price { get; init; }
    public int? MinRank { get; init; }
    public Dictionary<string, JsonElement>? Effects { get; init; }
    public bool Placeable { get; init; }
    /// <summary>Handgeraet: liegt in der Hotbar und wird bewusst in die Hand genommen (Fernglas, Taschenlampe …).</summary>
    public bool Hand { get; init; }
    public Dictionary<string, float>? GatherMult { get; init; }
    public string? FoundAlt { get; init; }
}

public sealed record UpgradeDef
{
    public required string Id { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public required int Price { get; init; }
    public required int MinRank { get; init; }
    public required Dictionary<string, JsonElement> Effects { get; init; }
}

public sealed record TechDef
{
    public required string Id { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public required int Price { get; init; }
    public required int MinRank { get; init; }
    public Dictionary<string, JsonElement>? Effects { get; init; }
    public int? PowerW { get; init; }
    public string? RequiresPart { get; init; }
    public int? CapacityWh { get; init; }
    public string? Covers { get; init; }
    public bool PostEnding { get; init; }
}

public sealed record CatalogItemDef
{
    public required string Id { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public required int Price { get; init; }
    public Dictionary<string, int>? Gives { get; init; }
    public int? MinRank { get; init; }
    public string[]? Unlocks { get; init; }
    public string? UnlocksPalette { get; init; }
    /// <summary>Fruehere Posten, die in aelteren Spielstaenden als dieser gelten.</summary>
    public string[]? Replaces { get; init; }
}

public sealed record EquipmentFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required List<ToolDef> Tools { get; init; }
    public required List<UpgradeDef> Upgrades { get; init; }
    public required List<TechDef> Tech { get; init; }
    public required List<CatalogItemDef> ConsumablesCatalog { get; init; }
    public required int HotbarSlots { get; init; }
    public required JsonElement Vehicle { get; init; }
}

// ---------- fires.json ----------
public sealed record FireStageDef
{
    public required int Stage { get; init; }
    public required string Id { get; init; }
    public required string NameKey { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public required float DurationS { get; init; }
    public required float SmokeHeightM { get; init; }
    public required Dictionary<string, float> Vis { get; init; }
}

public sealed record FireCauseDef
{
    public required string Id { get; init; }
    public required float Weight { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public Dictionary<string, float>? WeatherBonus { get; init; }
    public Dictionary<string, float>? HourBonus { get; init; }
}

public sealed record FiresFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required List<FireStageDef> Stages { get; init; }
    public required List<FireCauseDef> Causes { get; init; }
    public required JsonElement FalseSmoke { get; init; }
}

// ---------- furniture.json ----------
public sealed record FurnitureDef
{
    public required string Id { get; init; }
    public required string[] Tags { get; init; }
    public required float[] Footprint { get; init; }
    public required Dictionary<string, int> Cost { get; init; }
    public required int Comfort { get; init; }
    public required float PaintM2 { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public string? Function { get; init; }
    public UnlockDef? Unlock { get; init; }
    public string? RepairFrom { get; init; }
    public bool Unique { get; init; }
    public bool OutdoorOk { get; init; }
    public int? StorageSlots { get; init; }
    public bool WallMounted { get; init; }
    public bool Fireproof { get; init; }
    public bool RequiresPower { get; init; }
    public bool Found { get; init; }
    public string? FromEquipment { get; init; }
    /// <summary>Modell aus <c>assets/models</c> fuers Bausystem (fehlt = Platzhalter-Quader).</summary>
    public string? Model { get; init; }
    /// <summary>Hoehe von Platzhalter und Kollision im Bausystem (fehlt = <c>build.place.furniture_height_m</c>).</summary>
    public float? HeightM { get; init; }
    /// <summary>Im Baumenue sichtbar, aber «kommt spaeter» (das System oder der Weg zur Freischaltung fehlt noch).</summary>
    public bool Later { get; init; }
    /// <summary>Quader des Moebels (Rueckfall, Kollision, Vorgabe fuers Modell); fehlt = einer aus Grundflaeche und Hoehe.</summary>
    public List<ShapeBoxDef>? Boxes { get; init; }
    /// <summary>Fuer den Platz ums Lager: steht im Baumenue bei «Platz und Wege» und zaehlt nicht zur Wohnlichkeit der Turmstufen.</summary>
    public bool Yard { get; init; }
    /// <summary>Freie Platte: Hier darf anderes darauf stehen. Auf Moebeln ohne steht schon etwas, oder sie sind oben nicht flach.</summary>
    public bool TopFree { get; init; }
    /// <summary>So uneben darf der Grund sein (m), statt <c>build.place.furniture_overhang_m</c>.</summary>
    public float? GroundSlackM { get; init; }
    /// <summary>Lampe oder Laterne am Moebel: Lage des Lichts und Reichweite (fehlt = <c>build.function.light</c>).</summary>
    public float[]? LightM { get; init; }
    public float? LightRangeM { get; init; }
    /// <summary>Palettenmaterial des Lampenschirms im Modell: es scheint durch, solange die Lampe brennt.</summary>
    public string? ShadeMat { get; init; }
    /// <summary>Ofen: oberes Ende seines Rohrs. Von hier geht es durchs Dach (<c>build.hearth</c>).</summary>
    public float[]? FlueM { get; init; }
    /// <summary>Offenes Feuer: Fuss der Flammen [x, y, z] und ihre Groesse gegen das Lagerfeuer. Das Licht dazu steht in <c>light_m</c>.</summary>
    public float[]? FireM { get; init; }
    public float? FireScale { get; init; }
    /// <summary>Sitzplaetze: je [x, y, z, Blickrichtung in Grad] (0 = vorn, +Z); y = Sitzhoehe.</summary>
    public List<float[]>? Seats { get; init; }
    /// <summary>Lagerplaetze nur fuer dieses Material (Holzstapel).</summary>
    public string? StorageOnly { get; init; }
    /// <summary>Besonderer Punkt der Funktion: Aufhaengung der Lichterkette, Sitzstange fuer Voegel, Fahne.</summary>
    public float[]? PointM { get; init; }
    /// <summary>Festgetretene Erde darum herum: [Mitte x, z, Breite, Tiefe]; dort waechst kein Gras (<c>build.bare</c>).</summary>
    public float[]? BareM { get; init; }
    /// <summary>Bilderrahmen: Bildflaeche im Modell [Mitte x, y, z, Breite, Hoehe, Drehung in Grad]; dort haengt das eigene Foto.</summary>
    public float[]? PhotoM { get; init; }
    /// <summary>Stoff, der sich umfaerben laesst: Palettenmaterial des Modells (Teppich, Polster, Decke). Farbplatz <c>PaintSlot.Inside</c>.</summary>
    public string? Fabric { get; init; }
    /// <summary>Haengendes Teil: Modell mit Ursprung an der Aufhaengung, deren Lage im Moebel und Art der Bewegung (<c>build.sway</c>).</summary>
    public string? SwayModel { get; init; }
    public float[]? SwayM { get; init; }
    public string? Sway { get; init; }
    /// <summary>Wasserspiegel im Gefaess: Scheibe [x, y, z, Radius]; <c>steam</c> = warm, es dampft (<c>build.water</c>).</summary>
    public float[]? WaterM { get; init; }
    public bool Steam { get; init; }
    /// <summary>Hierhin steht man auf [x, z] (Badezuber: vor dem Tritt); fehlt = vor dem Sitzplatz.</summary>
    public float[]? StandM { get; init; }
}

public sealed record FurnitureFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required List<FurnitureDef> Furniture { get; init; }
}

// ---------- materials.json ----------
public sealed record MaterialDef
{
    public required string Id { get; init; }
    public required string NameKey { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public required float Weight { get; init; }
    public required int Stack { get; init; }
    public required string[] Source { get; init; }
}

public sealed record FoodDef
{
    public required string Id { get; init; }
    public required string NameKey { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public required float Weight { get; init; }
    public required int Stack { get; init; }
    public required int Satiety { get; init; }
    public required int SpoilDays { get; init; }
    public string? CookTo { get; init; }
    public Dictionary<string, int>? Recipe { get; init; }
    public string? Unlock { get; init; }
}

/// <summary>Material aelterer Spielstaende: ein Stueck <see cref="Id"/> wird beim Laden zu <see cref="Per"/> Stueck <see cref="To"/> (Save/SaveMigration.cs).</summary>
public sealed record LegacyMaterialDef
{
    public required string Id { get; init; }
    public required string To { get; init; }
    public required float Per { get; init; }
}

public sealed record MaterialsFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required List<MaterialDef> Materials { get; init; }
    public required List<FoodDef> Food { get; init; }
    public required List<LegacyMaterialDef> Legacy { get; init; }
}

// ---------- progression.json ----------
public sealed record RankDef
{
    public required int Rank { get; init; }
    public required string Id { get; init; }
    public required int TrustMin { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
}

public sealed record QuestDef
{
    public required string Id { get; init; }
    public required string Giver { get; init; }
    public required string Trigger { get; init; }
    public required Dictionary<string, JsonElement> Goal { get; init; }
    public required Dictionary<string, int> Reward { get; init; }
    public required string LabelDe { get; init; }
    public int? RepeatableEveryDays { get; init; }
}

public sealed record DailyEventDef
{
    public required string Id { get; init; }
    public required float Chance { get; init; }
    public string? RequiresWeather { get; init; }
    public required string LabelDe { get; init; }
    public int? MinRank { get; init; }
}

public sealed record EndingDef
{
    public required string Id { get; init; }
    public required int Order { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public required Dictionary<string, JsonElement> Conditions { get; init; }
    public required string Trigger { get; init; }
    public required float TargetHours { get; init; }
    public bool Secret { get; init; }
}

/// <summary>Ein Fundstueck (alter Bauplan): schaltet <see cref="Unlocks"/> im Baumenue frei.</summary>
public sealed record FindDef
{
    public required string Id { get; init; }
    public required string[] Unlocks { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
}

/// <summary>Wo und wie oft Fundstuecke auftauchen: beim Leeren einer Sammelstelle der Art <see cref="SourceNode"/>.</summary>
public sealed record FindsDef
{
    public required string SourceNode { get; init; }
    /// <summary>Chance je geleerter Stelle.</summary>
    public required float Chance { get; init; }
    /// <summary>Spaetestens jede so vielte Stelle seit dem letzten Fund liefert das naechste Stueck.</summary>
    public required int Pity { get; init; }
    public required List<FindDef> List { get; init; }
}

/// <summary>Freischalt-Kurve des Baumenues (<c>progression.unlocks</c>, <c>Build/UnlockService.cs</c>).</summary>
public sealed record UnlocksDef
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    /// <summary>Grundteile, die von Anfang an frei sein muessen (Lint und Selbsttest pruefen das).</summary>
    public required string[] Start { get; init; }
    /// <summary>So viele Namen nennt die Einblendung, der Rest wird gezaehlt.</summary>
    public required int AnnounceNamesMax { get; init; }
    /// <summary>Laenge der Liste <c>BuildCatalog.RecentUnlocks</c> («Neu» im Baumenue).</summary>
    public required int RecentMax { get; init; }
    public required FindsDef Finds { get; init; }
}

public sealed record ProgressionFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required List<RankDef> Ranks { get; init; }
    public required List<QuestDef> Quests { get; init; }
    public required List<DailyEventDef> DailyEvents { get; init; }
    public required JsonElement Tapes { get; init; }
    public required List<EndingDef> Endings { get; init; }
    public required JsonElement PostEnding { get; init; }
    public required UnlocksDef Unlocks { get; init; }
}

// ---------- tower.json ----------
public sealed record TowerLevelDef
{
    public required int Level { get; init; }
    public required float HeightM { get; init; }
    public required int[] Grid { get; init; }
    public required int BuildableCells { get; init; }
    public required string LabelDe { get; init; }
    public int[]? ExpandableTo { get; init; }
    public string? RequiresPart { get; init; }
}

public sealed record TowerStageDef
{
    public required int Stage { get; init; }
    public required string Id { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    public required List<JsonElement> Requirements { get; init; }
    public required Dictionary<string, JsonElement> Effects { get; init; }
}

/// <summary>Kabinenebene fuer die Turmstufen (<c>tower.cabin</c>, gelesen von <c>Build/TowerRules.cs</c>); Zellen relativ zum Turmfuss.</summary>
public sealed record TowerCabinDef
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    /// <summary>Oberkante des Kabinenbodens ueber dem Turmfuss.</summary>
    [JsonPropertyName("y_m")] public required float YM { get; init; }
    /// <summary>Halbe Kantenlaenge des Felds, das der Kern traegt (Kabine samt Umgang).</summary>
    public required int DeckHalfCells { get; init; }
    /// <summary>So weit darf die Ebene wachsen; dahinter ist draussen.</summary>
    public required int LimitHalfCells { get; init; }
    /// <summary>Treppenloch: Zellen (x, z), in denen nie ein Boden liegt; der Raum um sie ist die Kabine.</summary>
    public required int[][] HatchCells { get; init; }
    public required string GlassMaterial { get; init; }
    public required float HeightSlackM { get; init; }
    public required int ComfortMaxPerKind { get; init; }
}

public sealed record TowerFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required List<TowerLevelDef> Levels { get; init; }
    public required JsonElement RuinStart { get; init; }
    public required TowerCabinDef Cabin { get; init; }
    public required List<TowerStageDef> Stages { get; init; }
}

// ---------- tower_parts.json ----------
/// <summary>Ein Teil der Turmhuelle (erzeugt von <c>tools/blender/export_build.py</c>): Bauteil, Lage relativ zum Turmfuss, Zustand.</summary>
public sealed record TowerPartDef
{
    /// <summary>Id aus <c>buildparts.json</c>.</summary>
    public required string Part { get; init; }
    /// <summary>Godot-Koordinaten relativ zum Turmfuss.</summary>
    public required float[] Pos { get; init; }
    public required float YawDeg { get; init; }
    /// <summary><c>ok | broken | boarded | missing</c> (missing = Luecke, freier Bauplatz).</summary>
    public required string State { get; init; }
    /// <summary>Knotenname des Teils im ganzen Turmmodell; Kennung des Startteils (Reparaturstellen, Tests).</summary>
    public required string Node { get; init; }
}

public sealed record TowerPartsFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    /// <summary>Zustand bei Spielstart.</summary>
    public required List<TowerPartDef> Ruin { get; init; }
    /// <summary>Zielbild (ausgebauter Turm).</summary>
    public required List<TowerPartDef> Restored { get; init; }
}

// ---------- world.json ----------
public sealed record RingDef
{
    public required string Id { get; init; }
    public required float FromM { get; init; }
    public required float ToM { get; init; }
    public required bool Walkable { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
}

public sealed record SectorDef
{
    public required string Id { get; init; }
    public required float BearingFrom { get; init; }
    public required float BearingTo { get; init; }
    public required string Biome { get; init; }
    public required float FireWeight { get; init; }
    public required string LabelDe { get; init; }
}

/// <summary>Fundstueck (World/Curios.cs): wo es im Wald liegt und welches Fach im Regal ihm gehoert.</summary>
public sealed record CurioDef
{
    public required string Id { get; init; }
    public required string Model { get; init; }
    public required float[] AtXz { get; init; }
    public required float YawDeg { get; init; }
    /// <summary>x, y, z im Regal, Drehung in Grad.</summary>
    public required float[] ShelfM { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
}

public sealed record PoiDef
{
    public required string Id { get; init; }
    public required string Ring { get; init; }
    public required string Sector { get; init; }
    public required string LabelDe { get; init; }
    public float? DistanceM { get; init; }
    public string? HiddenUntil { get; init; }
}

public sealed record LootDef
{
    public required string Material { get; init; }
    public required float Chance { get; init; }
    public required int[] Yield { get; init; }
}

public sealed record ResourceNodeDef
{
    public required string Id { get; init; }
    public required string Material { get; init; }
    public required int[] Yield { get; init; }
    /// <summary>Gemischte Beute (alte Kiste): je Eintrag ausgewuerfelt; trifft keiner, gelten <see cref="Material"/> und <see cref="Yield"/>.</summary>
    public List<LootDef> Loot { get; init; } = new();
    public required float TimeS { get; init; }
    /// <summary>Schlaege bis die Stelle leer ist (fehlt = 1: ein Tastendruck bzw. einmal halten). Mehr als 1 = Schlagen statt Halten.</summary>
    public int Hits { get; init; } = 1;
    public string? Tool { get; init; }
    public required int RespawnDays { get; init; }
    public required int DensityNear { get; init; }
    public required int DensityMid { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
}

public sealed record WorldFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required float[] TowerPosition { get; init; }
    public required float TowerGroundElevationM { get; init; }
    public required List<RingDef> Rings { get; init; }
    public required List<SectorDef> Sectors { get; init; }
    public required Dictionary<string, float> RingFireWeight { get; init; }
    public required List<PoiDef> Pois { get; init; }
    public required List<CurioDef> Curios { get; init; }
    /// <summary>Briefe in der Reihenfolge, in der sie im Briefkasten ankommen (Texte LETTER_*, Absender LETTER_FROM_*).</summary>
    public required List<string> Letters { get; init; }
    public required List<ResourceNodeDef> ResourceNodes { get; init; }
    public required JsonElement Weather { get; init; }
    public required JsonElement Terrain { get; init; }
    public required JsonElement SeedScope { get; init; }
}

// ---------- daylight.json ----------
public sealed record DaylightKey
{
    public required float Hour { get; init; }
    public required float SunEnergy { get; init; }
    public required float[] SunColor { get; init; }
    public required float AmbientEnergy { get; init; }
    public required float[] SkyTop { get; init; }
    public required float[] SkyHorizon { get; init; }
    public required float[] FogColor { get; init; }
    public required float FogDensity { get; init; }
    public required float[] GlowColor { get; init; }
    public required float Glow { get; init; }
    public required float Mist { get; init; }
    public required float[] CloudColor { get; init; }
    public required float[] RidgeColor { get; init; }
    public required float Stars { get; init; }
}

public sealed record DaylightFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required float SunriseHour { get; init; }
    public required float SunsetHour { get; init; }
    public required float SunMaxElevationDeg { get; init; }
    public required float SunMinElevationDeg { get; init; }
    public required float MoonElevationDeg { get; init; }
    public required float MoonAzimuthDeg { get; init; }
    public required float UpdateIntervalS { get; init; }
    /// <summary>Anteil des Himmels am Umgebungslicht (0..1); der Rest hat die Farbe von Sonne bzw. Mond.</summary>
    public required float AmbientSkyContribution { get; init; }
    public required float AmbientCool { get; init; }
    public required List<DaylightKey> Keys { get; init; }
    public required CloudsDef Clouds { get; init; }
    public required BackdropDef Backdrop { get; init; }
    public required InteriorDef Interior { get; init; }
    public required LampDef Lamp { get; init; }
    public required FirefliesDef Fireflies { get; init; }
    public required float[] UnlitNightTint { get; init; }
}

public sealed record FirefliesDef
{
    public required int Amount { get; init; }
    public required float[] Center { get; init; }
    public required float[] BoxHalfM { get; init; }
    public required float LifetimeS { get; init; }
    public required float Speed { get; init; }
    public required float SizeM { get; init; }
    public required float[] Color { get; init; }
    public required float Glow { get; init; }
}

public sealed record CloudsDef
{
    public required float Cover { get; init; }
    public required float Scale { get; init; }
    public required float[] DriftPerHour { get; init; }
}

public sealed record BackdropLayerDef
{
    public required float Radius { get; init; }
    /// <summary>Tiefe des Hangs vom Fuss bis zum Grat (m).</summary>
    public required float Depth { get; init; }
    public required float Height { get; init; }
    public required float Haze { get; init; }
}

public sealed record BackdropDef
{
    public required int Seed { get; init; }
    public required int Segments { get; init; }
    public required float BaseY { get; init; }
    public required float FootHaze { get; init; }
    public required float DefaultHour { get; init; }
    public required float BroadFreq { get; init; }
    public required float PeakFreq { get; init; }
    public required float PeakShare { get; init; }
    public required float MinHeightFactor { get; init; }
    public required int Rows { get; init; }
    public required float RibFreq { get; init; }
    public required float RibShare { get; init; }
    public required float Relief { get; init; }
    public required float TreeLine { get; init; }
    public required float SnowLine { get; init; }
    public required List<BackdropLayerDef> Layers { get; init; }
}

/// <summary>Kabineninneres: warmes Umgebungslicht statt Himmelsblau (Holz wirft das Licht zurueck).</summary>
public sealed record InteriorDef
{
    public required float[] Position { get; init; }
    public required float[] SizeM { get; init; }
    public required float BlendM { get; init; }
    public required float[] Color { get; init; }
    /// <summary>Anteil der warmen Farbe am Umgebungslicht (0 = wie draussen).</summary>
    public required float WarmShare { get; init; }
    public required float Gain { get; init; }
    public required float Reflection { get; init; }
    public required float RefreshHours { get; init; }
}

public sealed record LampDef
{
    public required float[] Position { get; init; }
    public required float[] Color { get; init; }
    public required float Energy { get; init; }
    public required float RangeM { get; init; }
    public required float Attenuation { get; init; }
    public required string Model { get; init; }
    public required string GlassMaterial { get; init; }
    public required float GlassOffsetM { get; init; }
    public required float FadeInFromHour { get; init; }
    public required float FadeInToHour { get; init; }
    public required float FadeOutFromHour { get; init; }
    public required float FadeOutToHour { get; init; }
}

// ---------- quests.json ----------
/// <summary>Ziel eines Auftrags. Die Arten stehen in <c>QuestRules</c>; <see cref="Target"/> je nach Art Material, Stelle, Moebel oder Werkzeug.</summary>
public sealed record QuestGoalDef
{
    public required string Type { get; init; }
    public string? Target { get; init; }
    public int Count { get; init; } = 1;
}

public sealed record QuestRewardDef
{
    public int Trust { get; init; }
    public int Credits { get; init; }
    /// <summary>Werkzeug (<c>equipment.tools</c>), das jeder im Team bekommt, auch wer spaeter beitritt.</summary>
    public string? Tool { get; init; }
    /// <summary>Material, das die Zentrale mitschickt: ins gemeinsame Lager, was nicht passt in den Rucksack des Hosts.</summary>
    public Dictionary<string, int> Items { get; init; } = new();
}

/// <summary>Ein Auftrag der festen Reihe aus <c>quests.json</c> (nicht zu verwechseln mit <see cref="QuestDef"/> aus progression.json).</summary>
public sealed record QuestStepDef
{
    public required string Id { get; init; }
    public required QuestGoalDef Goal { get; init; }
    public required QuestRewardDef Reward { get; init; }
    public required string LabelDe { get; init; }
    public required string LabelEn { get; init; }
    /// <summary>Gehoert zur Einfuehrung (zusammenhaengend am Anfang der Reihe); «Einfuehrung ueberspringen» beginnt dahinter.</summary>
    public bool Tutorial { get; init; }
    /// <summary>Textschluessel: Satz der Zentrale, wenn der Auftrag aktiv wird (Funk-Einblendung).</summary>
    public required string Radio { get; init; }
    /// <summary>Textschluessel: Satz der Zentrale beim Abschluss (optional).</summary>
    public string? RadioDone { get; init; }
    /// <summary>Textschluessel eines Bedienhinweises, einmal beim Aktivieren; {0}, {1} ... = Tasten der <see cref="HintActions"/>.</summary>
    public string? Hint { get; init; }
    public List<string> HintActions { get; init; } = new();
}

/// <summary>Ort fuer Auftraege der Art <c>reach</c>: waagrechter Kreis um <see cref="CenterXz"/>, optional erst ab einer Hoehe ueber dem Gelaende dort.</summary>
public sealed record QuestPlaceDef
{
    public required string Id { get; init; }
    public required float[] CenterXz { get; init; }
    public required float RadiusM { get; init; }
    public float? MinHeightM { get; init; }
}

public sealed record QuestsFile
{
    [JsonPropertyName("_doc")] public string? Doc { get; init; }
    public required float DoneNoticeS { get; init; }
    /// <summary>So oft prueft der Host, ob jemand an einem Ort steht (Zielart <c>reach</c>).</summary>
    public required float ReachCheckS { get; init; }
    public required List<QuestPlaceDef> Places { get; init; }
    public required List<QuestStepDef> Quests { get; init; }
}
