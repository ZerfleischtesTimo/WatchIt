using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Net;

public enum NetRole { Offline, Host, Client }

/// <summary>
/// Autoload. Startet und beendet Sitzungen (Solo, Host, Client), prueft beim Beitritt den Build
/// und fuehrt die Liste der angenommenen Spieler. Host-autoritativ (GDD Kap. 09).
/// </summary>
public partial class NetSession : Node
{
    public const string GameScene = "res://scenes/game/Game.tscn";
    public const string MenuScene = "res://scenes/ui/MainMenu.tscn";
    public const long HostId = 1;

    public static NetSession Instance { get; private set; } = null!;

    public NetRole Role { get; private set; } = NetRole.Offline;
    public bool IsHost => Role == NetRole.Host;
    public bool InSession => Role != NetRole.Offline;
    /// <summary>Solo-Spiel: Host ohne offenen Transport.</summary>
    public bool IsSolo { get; private set; }
    /// <summary>Client: Der Host hat den Build bestaetigt.</summary>
    public bool Welcomed { get; private set; }
    /// <summary>Grund fuer das letzte Sitzungsende, fuer die Anzeige im Menue.</summary>
    public string LastEndReason { get; private set; } = "";

    /// <summary>Host: angenommene Spieler (Peer-Id -> Name), inklusive Host selbst.</summary>
    public IReadOnlyDictionary<long, string> Players => _players;

    public event Action<long>? PlayerJoined;
    public event Action<long>? PlayerLeft;
    /// <summary>Host: Ein Spieler geht gleich; er steht noch in <see cref="Players"/> und in der Welt (Speichern).</summary>
    public event Action<long>? PlayerLeaving;
    /// <summary>Host: Die Sitzung endet gleich, die Welt steht noch (Speichern).</summary>
    public event Action? SessionEnding;
    public event Action? SessionStarted;
    public event Action<string>? SessionEnded;

    private readonly Dictionary<long, string> _players = new();
    /// <summary>Host: verbundene Peers ohne angenommenes Hello, mit Zeitpunkt der Verbindung (s seit Start).</summary>
    private readonly Dictionary<long, double> _pending = new();
    private bool _busy;

    public override void _EnterTree() => Instance = this;

    public override void _Ready()
    {
        Multiplayer.PeerDisconnected += OnPeerDisconnected;
        Multiplayer.PeerConnected += id =>
        {
            if (IsHost) _pending[id] = Time.GetTicksMsec() / 1000.0;
        };
        Multiplayer.ConnectedToServer += OnConnectedToServer;
        Multiplayer.ConnectionFailed += () => End("Verbindung fehlgeschlagen");
        Multiplayer.ServerDisconnected += () => End("Der Host hat die Sitzung beendet");
        Callable.From(AutoStartFromArgs).CallDeferred();
    }

    /// <summary>ENet-Weg fuer <c>--host</c>/<c>--join</c>. Dev/Test: <c>--port=N</c> nimmt einen anderen Port (parallele Testlaeufe).</summary>
    public static INetworkTransport DevTransport() =>
        new EnetTransport(OS.IsDebugBuild() && CmdArgs.Has("port") ? (int)CmdArgs.GetFloat("port", 0f) : GameData.Tuning.I("net.enet_port"));

    // ---------- Starten ----------

    public async void StartSolo()
    {
        if (!TryBegin()) return;
        Role = NetRole.Host;
        IsSolo = true;
        _players[HostId] = LocalName;
        await EnterGameScene();
        Finish();
    }

    /// <summary>Dev-Start ueber einen Transport (<c>--host</c>). Lobbys laufen ueber <see cref="LobbyService"/>.</summary>
    public void HostGame(INetworkTransport transport)
    {
        if (InSession || _busy) return;
        var peer = transport.CreateHost(GameData.Tuning.I("coop.max_players"), out var error);
        if (peer is null) ReportFailure(error);
        else HostWithPeer(peer, transport.Id);
    }

    /// <summary>Dev-Beitritt ueber einen Transport (<c>--join=adresse</c>).</summary>
    public void JoinGame(INetworkTransport transport, string address)
    {
        if (InSession || _busy) return;
        var peer = transport.CreateClient(address, out var error);
        if (peer is null) ReportFailure(error);
        else JoinWithPeer(peer, $"{transport.Id} {address}");
    }

    /// <summary>Startet als Host mit einem fertigen Peer (ENet, LAN-Lobby oder Steam-Lobby).</summary>
    public async void HostWithPeer(MultiplayerPeer peer, string label)
    {
        if (!TryBegin()) return;
        Role = NetRole.Host;
        _players[HostId] = LocalName;
        Multiplayer.MultiplayerPeer = peer;
        await EnterGameScene();
        GD.Print($"[Net] Host laeuft ({label}), Build {BuildInfo.Build}");
        Finish();
    }

    /// <summary>Tritt mit einem fertigen Peer bei. Der Host prueft danach den Build (Hello/Welcome).</summary>
    public async void JoinWithPeer(MultiplayerPeer peer, string label)
    {
        if (!TryBegin()) return;
        Role = NetRole.Client;
        // Erst die Spielszene laden, dann verbinden: Der Spawner des Hosts braucht die Knoten auf dem Client.
        await EnterGameScene();
        Multiplayer.MultiplayerPeer = peer;
        GD.Print($"[Net] Verbinde ({label})");
        Finish();

        var timeout = GetTree().CreateTimer(GameData.Tuning.F("net.connect_timeout_s"));
        timeout.Timeout += () =>
        {
            if (Role == NetRole.Client && !Welcomed && !(OS.IsDebugBuild() && CmdArgs.Has("no-hello"))) End("Zeitueberschreitung beim Verbinden");
        };
    }

    /// <summary>Meldet einen Fehler vor Sitzungsbeginn (z. B. Lobby nicht erreichbar) ans Menue.</summary>
    public void ReportFailure(string error) => Fail(error);

    /// <summary>Beendet die laufende Sitzung und kehrt ins Menue zurueck.</summary>
    public void Leave() => End("");

    // ---------- Handshake ----------

    private void OnConnectedToServer()
    {
        // Test: --no-hello verbindet, meldet sich aber nie an (der Host muss den Peer nach coop.hello_timeout_s trennen).
        if (OS.IsDebugBuild() && CmdArgs.Has("no-hello")) return;
        RpcId(HostId, MethodName.Hello, BuildInfo.Build, LocalName);
    }

    /// <summary>Host: Peers, die nach <c>coop.hello_timeout_s</c> nicht angenommen sind, trennen (stumm oder abgelehnt).</summary>
    public override void _Process(double delta)
    {
        if (_pending.Count == 0 || !IsHost || Multiplayer.MultiplayerPeer is not { } peer) return;
        var now = Time.GetTicksMsec() / 1000.0;
        var timeout = GameData.Tuning.F("coop.hello_timeout_s");
        foreach (var (id, since) in new List<KeyValuePair<long, double>>(_pending))
        {
            if (!HelloExpired(since, now, timeout)) continue;
            _pending.Remove(id);
            GD.Print($"[Net] Peer {id} ohne angenommenes Hello nach {timeout:0} s getrennt");
            // Ueber SceneMultiplayer: der nimmt den Peer sofort aus der Sendeliste. Direkt am ENet-Peer getrennt, gehen bis zur
            // Bestaetigung noch RPCs an ihn («Unable to send packet»). Angemeldet war er nie, das Signal PeerDisconnected fehlt niemandem.
            if (Multiplayer is SceneMultiplayer scene) scene.DisconnectPeer((int)id);
            else peer.DisconnectPeer((int)id);
        }
    }

    /// <summary>Ist die Frist fuer das Hello abgelaufen? (Selbsttest)</summary>
    public static bool HelloExpired(double since, double now, float timeout) => now - since >= timeout;

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Hello(string build, string name)
    {
        if (!IsHost) return;
        var id = (long)Multiplayer.GetRemoteSenderId();
        if (_players.ContainsKey(id)) return;

        string? refusal = null;
        if (build != BuildInfo.Build) refusal = $"Anderer Build (Host {BuildInfo.Build}, du {build})";
        else if (_players.Count >= GameData.Tuning.I("coop.max_players")) refusal = "Sitzung ist voll";

        if (refusal is not null)
        {
            GD.Print($"[Net] Peer {id} abgelehnt: {refusal}");
            RpcId(id, MethodName.Refused, refusal);
            return;
        }

        _pending.Remove(id);
        _players[id] = SanitizeName(name);
        GD.Print($"[Net] Peer {id} ({_players[id]}) angenommen, {_players.Count} Spieler");
        RpcId(id, MethodName.Welcome);
        PlayerJoined?.Invoke(id);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Welcome()
    {
        Welcomed = true;
        GD.Print("[Net] Vom Host angenommen");
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Refused(string reason) => End(reason);

    private void OnPeerDisconnected(long id)
    {
        _pending.Remove(id);
        if (!IsHost || !_players.ContainsKey(id)) return;
        PlayerLeaving?.Invoke(id);
        _players.Remove(id);
        GD.Print($"[Net] Peer {id} getrennt, {_players.Count} Spieler");
        PlayerLeft?.Invoke(id);
    }

    // ---------- Beenden ----------

    private void End(string reason)
    {
        if (!InSession && !_busy) return;
        if (reason.Length > 0) GD.Print($"[Net] Sitzung beendet: {reason}");
        var wasInSession = InSession;
        if (IsHost) SessionEnding?.Invoke();
        Multiplayer.MultiplayerPeer?.Close();
        Multiplayer.MultiplayerPeer = new OfflineMultiplayerPeer();
        Role = NetRole.Offline;
        IsSolo = false;
        Welcomed = false;
        _busy = false;
        _players.Clear();
        _pending.Clear();
        LastEndReason = reason;
        Input.MouseMode = Input.MouseModeEnum.Visible;
        SessionEnded?.Invoke(reason);

        if (CmdArgs.Has("quit-after"))
        {
            // Automatisierter Lauf: Ein unerwartetes Sitzungsende ist ein Fehlschlag.
            GD.Print("NETSTATE ended reason=" + reason);
            GetTree().Quit(reason.Length > 0 ? 1 : 0);
            return;
        }
        if (wasInSession) GetTree().ChangeSceneToFile(MenuScene);
    }

    // ---------- Hilfen ----------

    private bool TryBegin()
    {
        if (InSession || _busy) return false;
        _busy = true;
        LastEndReason = "";
        return true;
    }

    private void Finish()
    {
        _busy = false;
        SessionStarted?.Invoke();
    }

    private void Fail(string error)
    {
        _busy = false;
        LastEndReason = error;
        GD.PushError("[Net] " + error);
        SessionEnded?.Invoke(error);
        if (CmdArgs.Has("quit-after"))
        {
            GD.Print("NETSTATE failed reason=" + error);
            GetTree().Quit(1);
        }
    }

    private async Task EnterGameScene()
    {
        var tree = GetTree();
        var err = tree.ChangeSceneToFile(GameScene);
        if (err != Error.Ok) throw new InvalidOperationException($"{GameScene} nicht ladbar: {err}");
        await ToSignal(tree, SceneTree.SignalName.SceneChanged);
    }

    /// <summary>Eigener Anzeigename: der eingestellte Name, sonst der Steam-Name.</summary>
    public static string LocalName
    {
        get
        {
            var name = Settings.Instance.GetString(Settings.PlayerName).StripEdges();
            if (name.Length == 0 || name == Settings.DefaultPlayerName)
                name = Steam.SteamService.Instance.IsReady ? Steam.SteamService.Instance.PersonaName : Settings.DefaultPlayerName;
            return SanitizeName(name);
        }
    }

    private static string SanitizeName(string name)
    {
        const int maxLength = 24;
        name = name.StripEdges().StripEscapes();
        if (name.Length == 0) name = Settings.DefaultPlayerName;
        return name.Length > maxLength ? name[..maxLength] : name;
    }

    private void AutoStartFromArgs()
    {
        if (CmdArgs.Has("host")) HostGame(DevTransport());
        else if (CmdArgs.Has("join")) JoinGame(DevTransport(), CmdArgs.Get("join") is { Length: > 0 } a ? a : "127.0.0.1");
        else if (CmdArgs.Has("solo")) StartSolo();
    }
}
