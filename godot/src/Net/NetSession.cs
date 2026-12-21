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
    public event Action? SessionStarted;
    public event Action<string>? SessionEnded;

    private readonly Dictionary<long, string> _players = new();
    private bool _busy;

    public override void _EnterTree() => Instance = this;

    public override void _Ready()
    {
        Multiplayer.PeerDisconnected += OnPeerDisconnected;
        Multiplayer.ConnectedToServer += OnConnectedToServer;
        Multiplayer.ConnectionFailed += () => End("Verbindung fehlgeschlagen");
        Multiplayer.ServerDisconnected += () => End("Der Host hat die Sitzung beendet");
        Callable.From(AutoStartFromArgs).CallDeferred();
    }

    public static INetworkTransport DevTransport() => new EnetTransport(GameData.Tuning.I("net.enet_port"));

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

    public async void HostGame(INetworkTransport transport)
    {
        if (!TryBegin()) return;
        var peer = transport.CreateHost(GameData.Tuning.I("coop.max_players"), out var error);
        if (peer is null)
        {
            Fail(error);
            return;
        }
        Role = NetRole.Host;
        _players[HostId] = LocalName;
        Multiplayer.MultiplayerPeer = peer;
        await EnterGameScene();
        GD.Print($"[Net] Host laeuft ({transport.Id}), Build {BuildInfo.Build}");
        Finish();
    }

    public async void JoinGame(INetworkTransport transport, string address)
    {
        if (!TryBegin()) return;
        var peer = transport.CreateClient(address, out var error);
        if (peer is null)
        {
            Fail(error);
            return;
        }
        Role = NetRole.Client;
        // Erst die Spielszene laden, dann verbinden: Der Spawner des Hosts braucht die Knoten auf dem Client.
        await EnterGameScene();
        Multiplayer.MultiplayerPeer = peer;
        GD.Print($"[Net] Verbinde zu {address} ({transport.Id})");
        Finish();

        var timeout = GetTree().CreateTimer(GameData.Tuning.F("net.connect_timeout_s"));
        timeout.Timeout += () =>
        {
            if (Role == NetRole.Client && !Welcomed) End("Zeitueberschreitung beim Verbinden");
        };
    }

    /// <summary>Beendet die laufende Sitzung und kehrt ins Menue zurueck.</summary>
    public void Leave() => End("");

    // ---------- Handshake ----------

    private void OnConnectedToServer() =>
        RpcId(HostId, MethodName.Hello, BuildInfo.Build, LocalName);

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
        if (!IsHost || !_players.Remove(id)) return;
        GD.Print($"[Net] Peer {id} getrennt, {_players.Count} Spieler");
        PlayerLeft?.Invoke(id);
    }

    // ---------- Beenden ----------

    private void End(string reason)
    {
        if (!InSession && !_busy) return;
        if (reason.Length > 0) GD.Print($"[Net] Sitzung beendet: {reason}");
        var wasInSession = InSession;
        Multiplayer.MultiplayerPeer?.Close();
        Multiplayer.MultiplayerPeer = new OfflineMultiplayerPeer();
        Role = NetRole.Offline;
        IsSolo = false;
        Welcomed = false;
        _busy = false;
        _players.Clear();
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
        if (CmdArgs.Has("quit-after")) GetTree().Quit(1);
    }

    private async Task EnterGameScene()
    {
        var tree = GetTree();
        var err = tree.ChangeSceneToFile(GameScene);
        if (err != Error.Ok) throw new InvalidOperationException($"{GameScene} nicht ladbar: {err}");
        await ToSignal(tree, SceneTree.SignalName.SceneChanged);
    }

    private static string LocalName => SanitizeName(Settings.Instance.GetString(Settings.PlayerName));

    private static string SanitizeName(string name)
    {
        const int maxLength = 24;
        name = name.StripEdges().StripEscapes();
        if (name.Length == 0) name = "Ranger";
        return name.Length > maxLength ? name[..maxLength] : name;
    }

    private void AutoStartFromArgs()
    {
        if (CmdArgs.Has("host")) HostGame(DevTransport());
        else if (CmdArgs.Has("join")) JoinGame(DevTransport(), CmdArgs.Get("join") is { Length: > 0 } a ? a : "127.0.0.1");
        else if (CmdArgs.Has("solo")) StartSolo();
    }
}
