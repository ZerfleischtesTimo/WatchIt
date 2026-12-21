using System;
using Godot;

namespace SmokeSpotters.Core;

/// <summary>
/// Autoload. Laedt alle <c>data/*.json</c> beim Start und haelt sie als <see cref="GameDb"/>.
/// Im Editor/Dev-Lauf direkt aus dem Repo-Ordner <c>data/</c> (Hot-Reload), im Export aus <c>res://data</c>
/// (das Export-Skript kopiert die Dateien vor dem Export dorthin).
/// </summary>
public partial class GameData : Node
{
    public static GameData Instance { get; private set; } = null!;
    public static GameDb Db => Instance._db;
    public static Tuning Tuning => Instance._db.Tuning;

    /// <summary>Feuert nach jedem erfolgreichen (Neu-)Laden. Systeme lesen ihre Werte dann neu ein.</summary>
    public event Action? Reloaded;

    private GameDb _db = null!;

    public override void _EnterTree()
    {
        Instance = this;
        _db = LoadDb();
        GD.Print($"[GameData] geladen aus {DataSource}: {_db.BuildParts.Parts.Count} Bauteile, " +
                 $"{_db.FurnitureData.Furniture.Count} Moebel, {_db.Materials.Materials.Count} Materialien, " +
                 $"Build {BuildInfo.Build}");
    }

    /// <summary>Liest alle Dateien neu. Bei einem Fehler bleiben die alten Daten aktiv.</summary>
    public bool Reload(out string message)
    {
        try
        {
            _db = LoadDb();
        }
        catch (Exception e)
        {
            message = $"Neuladen fehlgeschlagen, alte Daten bleiben aktiv: {e.Message}";
            GD.PushError("[GameData] " + message);
            return false;
        }
        message = $"Daten neu geladen aus {DataSource}";
        GD.Print("[GameData] " + message);
        Reloaded?.Invoke();
        return true;
    }

    /// <summary>Exportierte Builds lesen aus dem Paket, alles andere aus dem Repo.</summary>
    public static bool UsesPackedData => OS.HasFeature("template");

    public static string DataSource =>
        UsesPackedData ? "res://data" : ProjectSettings.GlobalizePath("res://").PathJoin("../data").SimplifyPath();

    private static GameDb LoadDb()
    {
        if (!UsesPackedData) return GameDb.LoadFromDirectory(DataSource);
        return GameDb.Load(name =>
        {
            var path = $"res://data/{name}.json";
            using var f = FileAccess.Open(path, FileAccess.ModeFlags.Read)
                          ?? throw new System.IO.FileNotFoundException($"{path}: {FileAccess.GetOpenError()}");
            return f.GetAsText();
        });
    }
}
