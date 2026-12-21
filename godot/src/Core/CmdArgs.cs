using System.Collections.Generic;
using Godot;

namespace SmokeSpotters.Core;

/// <summary>
/// Startargumente nach dem <c>--</c>: <c>--host</c>, <c>--join=127.0.0.1</c>, <c>--selftest</c>, <c>--bot</c>, <c>--quit-after=10</c>.
/// </summary>
public static class CmdArgs
{
    private static Dictionary<string, string>? _args;

    private static Dictionary<string, string> Args
    {
        get
        {
            if (_args is not null) return _args;
            _args = new Dictionary<string, string>();
            foreach (var raw in OS.GetCmdlineUserArgs())
            {
                if (!raw.StartsWith("--")) continue;
                var body = raw[2..];
                var eq = body.IndexOf('=');
                if (eq < 0) _args[body] = "";
                else _args[body[..eq]] = body[(eq + 1)..];
            }
            return _args;
        }
    }

    public static bool Has(string name) => Args.ContainsKey(name);
    public static string Get(string name, string fallback = "") => Args.TryGetValue(name, out var v) ? v : fallback;

    public static float GetFloat(string name, float fallback) =>
        Args.TryGetValue(name, out var v) && v.IsValidFloat() ? v.ToFloat() : fallback;
}
