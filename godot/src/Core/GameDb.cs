using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;

namespace SmokeSpotters.Core;

/// <summary>
/// Alle Spieldaten, einmal geladen und danach unveraenderlich. Ohne Godot-Abhaengigkeit,
/// damit Tests und Werkzeuge denselben Lader benutzen koennen.
/// </summary>
public sealed class GameDb
{
    public static readonly string[] FileNames =
    {
        "tuning", "buildparts", "equipment", "fires", "furniture",
        "materials", "palette", "progression", "tower", "world", "daylight", "quests", "tower_parts",
    };

    private static readonly JsonSerializerOptions Options = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        ReadCommentHandling = JsonCommentHandling.Skip,
    };

    public required Tuning Tuning { get; init; }
    public required JsonNode Palette { get; init; }
    public required BuildPartsFile BuildParts { get; init; }
    public required EquipmentFile Equipment { get; init; }
    public required FiresFile Fires { get; init; }
    public required FurnitureFile FurnitureData { get; init; }
    public required MaterialsFile Materials { get; init; }
    public required ProgressionFile Progression { get; init; }
    public required TowerFile Tower { get; init; }
    /// <summary>Huelle des Turms als Bauteile (<c>tower_parts.json</c>): Startteile des Bausystems.</summary>
    public required TowerPartsFile TowerParts { get; init; }
    public required WorldFile World { get; init; }
    public required DaylightFile Daylight { get; init; }
    /// <summary>Feste Auftragsreihe aus <c>quests.json</c> (QuestService).</summary>
    public required QuestsFile QuestLine { get; init; }

    // Nachschlagen per Id
    public required IReadOnlyDictionary<string, BuildPartDef> PartById { get; init; }
    public required IReadOnlyDictionary<string, FurnitureDef> FurnitureById { get; init; }
    public required IReadOnlyDictionary<string, MaterialDef> MaterialById { get; init; }
    public required IReadOnlyDictionary<string, ToolDef> ToolById { get; init; }

    public string GameCode => Tuning.S("meta.game_code");
    public string Version => Tuning.S("meta.version");

    /// <summary>Laedt alle Dateien ueber <paramref name="readText"/> (Dateiname ohne Endung -> JSON-Text).</summary>
    public static GameDb Load(Func<string, string> readText)
    {
        T Parse<T>(string name)
        {
            try
            {
                return JsonSerializer.Deserialize<T>(readText(name), Options)
                       ?? throw new InvalidDataException("Datei ist leer");
            }
            catch (Exception e) when (e is JsonException or InvalidDataException)
            {
                throw new InvalidDataException($"data/{name}.json: {e.Message}", e);
            }
        }

        var parts = Parse<BuildPartsFile>("buildparts");
        var equipment = Parse<EquipmentFile>("equipment");
        var furniture = Parse<FurnitureFile>("furniture");
        var materials = Parse<MaterialsFile>("materials");

        return new GameDb
        {
            Tuning = new Tuning(Parse<JsonNode>("tuning")),
            Palette = Parse<JsonNode>("palette"),
            BuildParts = parts,
            Equipment = equipment,
            Fires = Parse<FiresFile>("fires"),
            FurnitureData = furniture,
            Materials = materials,
            Progression = Parse<ProgressionFile>("progression"),
            Tower = Parse<TowerFile>("tower"),
            TowerParts = Parse<TowerPartsFile>("tower_parts"),
            World = Parse<WorldFile>("world"),
            Daylight = Parse<DaylightFile>("daylight"),
            QuestLine = Parse<QuestsFile>("quests"),
            PartById = parts.Parts.ToDictionary(p => p.Id),
            FurnitureById = furniture.Furniture.ToDictionary(f => f.Id),
            MaterialById = materials.Materials.ToDictionary(m => m.Id),
            ToolById = equipment.Tools.ToDictionary(t => t.Id),
        };
    }

    public static GameDb LoadFromDirectory(string dir) =>
        Load(name => File.ReadAllText(Path.Combine(dir, name + ".json")));
}
