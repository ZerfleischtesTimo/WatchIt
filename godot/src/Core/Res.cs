using System.Collections.Generic;
using Godot;

namespace SmokeSpotters.Core;

/// <summary>
/// Laedt Szenen, Bilder, Klaenge und Shader und behaelt sie. Statt <c>GD.Load</c> verwenden: Wird eine Ressource immer wieder geladen und
/// gleich losgelassen, raeumt der Speicherbereiniger von .NET ihre C#-Huelle weg, waehrend Godot sie gerade wieder anfasst
/// («Handle is not initialized», gesehen in Godot 4.8 am 23.12.2026 beim Setzen der Turmteile und am Weiher). Nur vom Hauptthread aufrufen.
/// </summary>
public static class Res
{
    private static readonly Dictionary<string, Resource> Kept = new();

    public static T Load<T>(string path) where T : Resource
    {
        if (Kept.TryGetValue(path, out var kept) && kept is T known) return known;
        var loaded = GD.Load<T>(path);
        if (loaded is not null) Kept[path] = loaded;
        return loaded!;
    }
}
