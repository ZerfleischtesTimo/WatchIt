using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;

namespace SmokeSpotters.Core;

/// <summary>
/// Zugriff auf data/tuning.json ueber Punkt-Pfade, z. B. <c>F("player.walk_speed_mps")</c>.
/// Ein fehlender Pfad ist ein Fehler (keine stillen Defaults, keine Magic Numbers im Code).
/// </summary>
public sealed class Tuning
{
    private readonly JsonNode _root;

    public Tuning(JsonNode root) => _root = root;

    public float F(string path) => Node(path).GetValue<float>();
    public int I(string path) => Node(path).GetValue<int>();
    public bool B(string path) => Node(path).GetValue<bool>();
    public string S(string path) => Node(path).GetValue<string>();
    public float[] FArr(string path) => Node(path).AsArray().Select(n => n!.GetValue<float>()).ToArray();
    /// <summary>Anzahl der Eintraege einer Liste, z. B. <c>Count("time.phases")</c>; Zugriff dann per <c>time.phases.0.id</c>.</summary>
    public int Count(string path) => Node(path).AsArray().Count;
    public bool Has(string path) => Find(path) is not null;

    /// <summary>Rohwert als JSON-Text, fuer die Dev-Konsole.</summary>
    public string Raw(string path) => Node(path).ToJsonString();

    /// <summary>Alle Schluessel unterhalb eines Pfads (leer = Wurzel), fuer die Dev-Konsole.</summary>
    public IEnumerable<string> Keys(string path)
    {
        var n = path.Length == 0 ? _root : Node(path);
        return n is JsonObject o ? o.Select(kv => kv.Key) : Array.Empty<string>();
    }

    private JsonNode Node(string path) =>
        Find(path) ?? throw new KeyNotFoundException($"tuning.json: Pfad '{path}' fehlt");

    private JsonNode? Find(string path)
    {
        JsonNode? n = _root;
        foreach (var part in path.Split('.'))
        {
            n = n switch
            {
                JsonObject o => o[part],
                JsonArray a when int.TryParse(part, out var i) && i >= 0 && i < a.Count => a[i],
                _ => null,
            };
            if (n is null) return null;
        }
        return n;
    }
}
