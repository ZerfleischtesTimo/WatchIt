using System;
using System.Collections.Generic;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Steam;

namespace SmokeSpotters.Net.Lobby;

/// <summary>
/// Steam-Lobbys ueber GodotSteam. Lobby-Daten <c>game</c> und <c>build</c> werden gesetzt und bei der Suche
/// gefiltert (Equal, weltweit), damit bei AppID 480 nur unsere Lobbys mit exakt gleichem Build erscheinen.
/// Transport: <c>SteamMultiplayerPeer</c> (<c>host_with_lobby</c> / <c>connect_to_lobby</c>).
/// </summary>
public sealed class SteamLobbyBackend : ILobbyBackend
{
    // Konstanten aus der GodotSteam-API (per Introspektion gegen v4.24 geprueft)
    private const long ComparisonEqual = 0;      // LOBBY_COMPARISON_EQUAL
    private const long DistanceWorldwide = 3;    // LOBBY_DISTANCE_FILTER_WORLDWIDE
    private const long ResultOk = 1;             // lobby_created.connect == 1
    private const long EnterSuccess = 1;         // CHAT_ROOM_ENTER_RESPONSE_SUCCESS
    private const string KeyGame = "game";
    private const string KeyBuild = "build";
    private const string KeyName = "name";
    private const string PeerClass = "SteamMultiplayerPeer";

    private readonly GodotObject _api;
    private Action<MultiplayerPeer?, string>? _pendingCreate;
    private Action<MultiplayerPeer?, string>? _pendingJoin;
    private string _pendingName = "";
    private long _lobbyId;
    private bool _browsing;
    private double _refreshTimer;

    public string Id => "steam";
    public string Label => "Steam";
    public event Action<IReadOnlyList<LobbyInfo>>? ListUpdated;

    public SteamLobbyBackend(SteamService steam)
    {
        _api = steam.Api;
        _api.Connect("lobby_created", Callable.From<long, long>(OnLobbyCreated));
        _api.Connect("lobby_match_list", Callable.From<Godot.Collections.Array>(OnLobbyList));
        _api.Connect("lobby_joined", Callable.From<long, long, bool, long>(OnLobbyJoined));
    }

    public void SetBrowsing(bool on)
    {
        _browsing = on;
        _refreshTimer = 0;
    }

    public void Refresh()
    {
        _api.Call("addRequestLobbyListStringFilter", KeyGame, GameData.Db.GameCode, ComparisonEqual);
        _api.Call("addRequestLobbyListStringFilter", KeyBuild, BuildInfo.Build, ComparisonEqual);
        _api.Call("addRequestLobbyListDistanceFilter", DistanceWorldwide);
        _api.Call("addRequestLobbyListResultCountFilter", GameData.Tuning.I("net.lobby_list_max"));
        _api.Call("requestLobbyList");
    }

    public void Create(string name, int maxPlayers, LobbyVisibility visibility, Action<MultiplayerPeer?, string> done)
    {
        _pendingCreate = done;
        _pendingName = name;
        // LOBBY_TYPE_PRIVATE = 0, FRIENDS_ONLY = 1, PUBLIC = 2
        long type = visibility switch
        {
            LobbyVisibility.Private => 0,
            LobbyVisibility.Friends => 1,
            _ => 2,
        };
        _api.Call("createLobby", type, maxPlayers);
    }

    public void Join(LobbyInfo lobby, Action<MultiplayerPeer?, string> done)
    {
        _pendingJoin = done;
        _api.Call("joinLobby", long.Parse(lobby.Id));
    }

    public void SetPlayerCount(int players)
    {
        // Steam zaehlt die Lobby-Mitglieder selbst.
    }

    public void Leave()
    {
        if (_lobbyId == 0) return;
        _api.Call("leaveLobby", _lobbyId);
        _lobbyId = 0;
    }

    public void Process(double delta)
    {
        if (!_browsing) return;
        _refreshTimer -= delta;
        if (_refreshTimer > 0) return;
        _refreshTimer = GameData.Tuning.F("net.lobby_refresh_interval_s");
        Refresh();
    }

    private void OnLobbyCreated(long connect, long lobbyId)
    {
        var done = _pendingCreate;
        _pendingCreate = null;
        if (done is null) return;
        if (connect != ResultOk)
        {
            done(null, $"Steam konnte keine Lobby anlegen (Code {connect})");
            return;
        }
        _lobbyId = lobbyId;
        _api.Call("setLobbyData", lobbyId, KeyGame, GameData.Db.GameCode);
        _api.Call("setLobbyData", lobbyId, KeyBuild, BuildInfo.Build);
        _api.Call("setLobbyData", lobbyId, KeyName, _pendingName);
        _api.Call("setLobbyJoinable", lobbyId, true);

        var peer = NewPeer();
        var err = peer.Call("host_with_lobby", lobbyId).As<Error>();
        if (err != Error.Ok)
        {
            Leave();
            done(null, $"Steam-Transport konnte nicht hosten ({err})");
            return;
        }
        done(peer, "");
    }

    private void OnLobbyJoined(long lobbyId, long permissions, bool locked, long response)
    {
        // Feuert auch fuer den Ersteller der Lobby: dann wartet niemand auf den Beitritt.
        var done = _pendingJoin;
        _pendingJoin = null;
        if (done is null) return;
        if (response != EnterSuccess)
        {
            done(null, $"Beitritt zur Lobby abgelehnt (Code {response})");
            return;
        }
        _lobbyId = lobbyId;
        var peer = NewPeer();
        var err = peer.Call("connect_to_lobby", lobbyId).As<Error>();
        if (err != Error.Ok)
        {
            Leave();
            done(null, $"Steam-Transport konnte nicht verbinden ({err})");
            return;
        }
        done(peer, "");
    }

    private void OnLobbyList(Godot.Collections.Array lobbies)
    {
        var list = new List<LobbyInfo>();
        var maxChars = GameData.Tuning.I("net.lobby_name_max_chars");
        foreach (var entry in lobbies)
        {
            var id = entry.AsInt64();
            if (id == _lobbyId) continue;
            var name = _api.Call("getLobbyData", id, KeyName).AsString().StripEscapes();
            if (name.Length > maxChars) name = name[..maxChars];
            list.Add(new LobbyInfo(
                id.ToString(), name,
                _api.Call("getNumLobbyMembers", id).AsInt32(),
                _api.Call("getLobbyMemberLimit", id).AsInt32(),
                _api.Call("getLobbyData", id, KeyBuild).AsString(),
                Id));
        }
        ListUpdated?.Invoke(list);
    }

    private static MultiplayerPeer NewPeer() => ClassDB.Instantiate(PeerClass).As<MultiplayerPeer>();
}
