using Godot;

namespace SmokeSpotters.Core;

/// <summary>
/// Build-Kennung <c>&lt;version&gt;+&lt;hash&gt;</c>. Nur exakt gleiche Builds duerfen zusammen spielen (GDD Kap. 09).
/// Der Hash steht in <c>res://data/build_hash.txt</c>, geschrieben von <c>tools/build/export_build.sh</c>.
/// Ohne diese Datei (Editor, Dev-Lauf) ist der Hash "dev".
/// </summary>
public static class BuildInfo
{
    private const string HashFile = "res://data/build_hash.txt";
    private const string DevHash = "dev";

    private static string? _hash;

    public static string Hash => _hash ??= ReadHash();
    public static string Version => GameData.Db.Version;
    public static string Build => $"{Version}+{Hash}";

    private static string ReadHash()
    {
        // Nur fuer den Netztest: einen fremden Build vortaeuschen, um die Ablehnung zu pruefen.
        if (OS.IsDebugBuild() && CmdArgs.Has("build-hash")) return CmdArgs.Get("build-hash");
        if (!GameData.UsesPackedData || !FileAccess.FileExists(HashFile)) return DevHash;
        using var f = FileAccess.Open(HashFile, FileAccess.ModeFlags.Read);
        var text = f?.GetAsText().StripEdges();
        return string.IsNullOrEmpty(text) ? DevHash : text;
    }
}
