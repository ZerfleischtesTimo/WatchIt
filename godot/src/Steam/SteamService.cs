using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Steam;

/// <summary>
/// Autoload. Initialisiert Steam ueber die GodotSteam-GDExtension und pumpt die Callbacks.
/// Die Erweiterung wird direkt ueber ihr Singleton angesprochen (duenner eigener Wrapper statt der
/// Community-C#-Bindings, GDD Kap. 09). Ohne laufendes Steam bleibt <see cref="IsReady"/> false und
/// das Spiel nutzt LAN-Lobbys.
/// </summary>
public partial class SteamService : Node
{
    /// <summary>Spacewar bis zur eigenen App. Einzige Stelle fuer die AppID.</summary>
    public const uint AppId = 480;

    private const string SingletonName = "Steam";
    private const long InitOk = 0; // Steam.STEAM_API_INIT_RESULT_OK

    public static SteamService Instance { get; private set; } = null!;

    public bool IsReady { get; private set; }
    public string Status { get; private set; } = "nicht initialisiert";
    public string PersonaName { get; private set; } = "";
    public long SteamId { get; private set; }

    /// <summary>Das GodotSteam-Singleton. Nur gueltig, wenn <see cref="IsReady"/>.</summary>
    public GodotObject Api { get; private set; } = null!;

    public override void _EnterTree()
    {
        Instance = this;
        if (CmdArgs.Has("no-steam"))
        {
            Status = "per --no-steam abgeschaltet";
        }
        else if (!Engine.HasSingleton(SingletonName))
        {
            Status = "GodotSteam-Erweiterung fehlt";
        }
        else
        {
            Api = Engine.GetSingleton(SingletonName);
            var result = Api.Call("steamInitEx", AppId, false).AsGodotDictionary();
            IsReady = result["status"].AsInt64() == InitOk;
            Status = IsReady ? "bereit" : result["verbal"].AsString();
        }

        if (IsReady)
        {
            PersonaName = Api.Call("getPersonaName").AsString();
            SteamId = Api.Call("getSteamID").AsInt64();
            GD.Print($"[Steam] bereit, AppID {AppId}, angemeldet als {PersonaName}");
        }
        else GD.Print($"[Steam] nicht verfuegbar ({Status}), LAN-Lobbys aktiv");
    }

    public override void _Process(double delta)
    {
        if (IsReady) Api.Call("run_callbacks");
    }

    public override void _ExitTree()
    {
        if (IsReady) Api.Call("steamShutdown");
    }

    /// <summary>Achievements und Stats werden bei AppID 480 nur geloggt (CLAUDE.md).</summary>
    public void LogAchievement(string id) => GD.Print($"[Steam] Achievement (nur Log): {id}");
}
