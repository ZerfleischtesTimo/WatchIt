using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Steam;

namespace SmokeSpotters.Net.Lobby;

/// <summary>
/// Autoload. Lobby-Browser fuer das Menue: Liste, Erstellen, Beitreten. Waehlt das Backend
/// (Steam, wenn verfuegbar, sonst LAN; <c>--lan</c> erzwingt LAN) und reicht den fertigen Peer an
/// <see cref="NetSession"/> weiter.
/// Testlauf: <c>--lobby-host=Name</c> oeffnet eine Lobby, <c>--lobby-join</c> betritt die erste gefundene.
/// </summary>
public partial class LobbyService : Node
{
    public static LobbyService Instance { get; private set; } = null!;

    public ILobbyBackend Backend { get; private set; } = null!;
    public IReadOnlyList<LobbyInfo> Lobbies { get; private set; } = Array.Empty<LobbyInfo>();
    public bool Busy { get; private set; }

    public event Action? ListChanged;

    private bool _autoJoin;

    public override void _EnterTree() => Instance = this;

    public override void _Ready()
    {
        Backend = SteamService.Instance.IsReady && !CmdArgs.Has("lan")
            ? new SteamLobbyBackend(SteamService.Instance)
            : new LanLobbyBackend();
        Backend.ListUpdated += OnListUpdated;
        GD.Print($"[Lobby] Backend: {Backend.Label}");

        var session = NetSession.Instance;
        session.PlayerJoined += _ => Backend.SetPlayerCount(session.Players.Count);
        session.PlayerLeft += _ => Backend.SetPlayerCount(session.Players.Count);
        session.SessionEnded += _ => Backend.Leave();

        if (CmdArgs.Has("lobby-host"))
            Callable.From(() => Create(CmdArgs.Get("lobby-host"), LobbyVisibility.Public)).CallDeferred();
        else if (CmdArgs.Has("lobby-join"))
        {
            _autoJoin = true;
            SetBrowsing(true);
        }
    }

    public override void _Process(double delta) => Backend.Process(delta);

    /// <summary>Menue offen: Liste beobachten. Menue zu oder im Spiel: aus.</summary>
    public void SetBrowsing(bool on)
    {
        Backend.SetBrowsing(on);
        if (!on) OnListUpdated(Array.Empty<LobbyInfo>());
    }

    public void Refresh() => Backend.Refresh();

    public void Create(string name, LobbyVisibility visibility)
    {
        if (Busy || NetSession.Instance.InSession) return;
        Busy = true;
        var t = GameData.Tuning;
        name = name.StripEdges().StripEscapes();
        if (name.Length == 0) name = DefaultLobbyName();
        var max = t.I("net.lobby_name_max_chars");
        if (name.Length > max) name = name[..max];

        Backend.Create(name, t.I("coop.max_players"), visibility, (peer, error) =>
        {
            Busy = false;
            if (peer is null)
            {
                NetSession.Instance.ReportFailure(error);
                return;
            }
            Backend.SetBrowsing(false);
            GD.Print($"[Lobby] '{name}' geoeffnet ({Backend.Label})");
            NetSession.Instance.HostWithPeer(peer, $"{Backend.Label}-Lobby '{name}'");
        });
    }

    public void Join(LobbyInfo lobby)
    {
        if (Busy || NetSession.Instance.InSession) return;
        if (lobby.Players >= lobby.MaxPlayers)
        {
            NetSession.Instance.ReportFailure(Tr("LOBBY_FULL"));
            return;
        }
        Busy = true;
        Backend.Join(lobby, (peer, error) =>
        {
            Busy = false;
            if (peer is null)
            {
                Backend.Leave();
                NetSession.Instance.ReportFailure(error);
                return;
            }
            Backend.SetBrowsing(false);
            NetSession.Instance.JoinWithPeer(peer, $"{Backend.Label}-Lobby '{lobby.Name}'");
        });
    }

    /// <summary>Vorschlag fuer den Lobby-Namen, z. B. "Turm von Timo".</summary>
    public string DefaultLobbyName() => string.Format(Tr("LOBBY_DEFAULT_NAME"), NetSession.LocalName);

    private void OnListUpdated(IReadOnlyList<LobbyInfo> list)
    {
        Lobbies = list;
        ListChanged?.Invoke();
        if (!_autoJoin || list.Count == 0) return;
        _autoJoin = false;
        Join(list.First());
    }
}
