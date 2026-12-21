using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Net.Lobby;

/// <summary>
/// LAN-Lobbys ohne Steam: Der Host meldet seine Lobby per UDP-Broadcast, Suchende hoeren auf dem
/// Discovery-Port mit. Verbindung ueber ENet. Dient auch als Testweg auf einem einzelnen Rechner.
/// </summary>
public sealed class LanLobbyBackend : ILobbyBackend
{
    private const string Broadcast = "255.255.255.255";
    private const string Loopback = "127.0.0.1";

    /// <summary>Inhalt eines Broadcast-Pakets. Kurze Namen halten das Paket klein.</summary>
    private sealed record Announce(string G, string B, string I, string N, int P, int M, int Port);

    private sealed class Seen
    {
        public required LobbyInfo Info;
        public required string Address;
        public required int Port;
        public double Age;
    }

    private readonly Dictionary<string, Seen> _seen = new();
    private PacketPeerUdp? _listener;
    private PacketPeerUdp? _announcer;
    private Announce? _own;
    private double _announceTimer;
    private bool _dirty;

    public string Id => "lan";
    public string Label => "LAN";
    public event Action<IReadOnlyList<LobbyInfo>>? ListUpdated;

    private static Tuning T => GameData.Tuning;

    public void SetBrowsing(bool on)
    {
        if (on == (_listener is not null)) return;
        if (!on)
        {
            _listener!.Close();
            _listener = null;
            _seen.Clear();
            return;
        }
        var listener = new PacketPeerUdp();
        var err = listener.Bind(T.I("net.lan_discovery_port"));
        if (err != Error.Ok)
        {
            // Passiert, wenn auf demselben Rechner schon eine Instanz sucht.
            GD.PushWarning($"[Lobby] LAN-Suche: Port {T.I("net.lan_discovery_port")} belegt ({err})");
            return;
        }
        _listener = listener;
        _dirty = true;
    }

    public void Refresh() => _dirty = true;

    public void Create(string name, int maxPlayers, LobbyVisibility visibility, Action<MultiplayerPeer?, string> done)
    {
        var basePort = T.I("net.enet_port");
        var tries = T.I("net.lan_port_tries");
        for (var port = basePort; port < basePort + tries; port++)
        {
            var peer = new EnetTransport(port).CreateHost(maxPlayers, out _);
            if (peer is null) continue;

            _own = new Announce(GameData.Db.GameCode, BuildInfo.Build, Guid.NewGuid().ToString("N"), name, 1, maxPlayers, port);
            _announcer = new PacketPeerUdp();
            _announcer.SetBroadcastEnabled(true);
            _announceTimer = 0;
            done(peer, "");
            return;
        }
        done(null, $"Kein freier Port zwischen {basePort} und {basePort + tries - 1}");
    }

    public void Join(LobbyInfo lobby, Action<MultiplayerPeer?, string> done)
    {
        if (!_seen.TryGetValue(lobby.Id, out var seen))
        {
            done(null, "Die Lobby ist nicht mehr erreichbar");
            return;
        }
        var peer = new EnetTransport(seen.Port).CreateClient(seen.Address, out var error);
        done(peer, error);
    }

    public void SetPlayerCount(int players)
    {
        if (_own is null) return;
        _own = _own with { P = players };
        _announceTimer = 0;
    }

    public void Leave()
    {
        _announcer?.Close();
        _announcer = null;
        _own = null;
    }

    public void Process(double delta)
    {
        if (_own is not null && _announcer is not null)
        {
            _announceTimer -= delta;
            if (_announceTimer <= 0)
            {
                _announceTimer = T.F("net.lan_announce_interval_s");
                SendAnnounce();
            }
        }

        if (_listener is null) return;
        while (_listener.GetAvailablePacketCount() > 0)
        {
            var bytes = _listener.GetPacket();
            Receive(bytes, _listener.GetPacketIP());
        }

        var timeout = T.F("net.lan_lobby_timeout_s");
        foreach (var (id, seen) in _seen.ToList())
        {
            seen.Age += delta;
            if (seen.Age <= timeout) continue;
            _seen.Remove(id);
            _dirty = true;
        }

        if (!_dirty) return;
        _dirty = false;
        ListUpdated?.Invoke(_seen.Values.Select(s => s.Info).OrderBy(i => i.Name).ToList());
    }

    private void SendAnnounce()
    {
        var bytes = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(_own));
        var port = T.I("net.lan_discovery_port");
        // Broadcast fuers LAN, Loopback fuer eine zweite Instanz auf demselben Rechner.
        foreach (var address in new[] { Broadcast, Loopback })
        {
            _announcer!.SetDestAddress(address, port);
            _announcer.PutPacket(bytes);
        }
    }

    private void Receive(byte[] bytes, string address)
    {
        Announce? a;
        try
        {
            a = JsonSerializer.Deserialize<Announce>(bytes);
        }
        catch (JsonException)
        {
            return; // Fremde Pakete auf dem Port ignorieren
        }
        if (a is null || a.G != GameData.Db.GameCode || a.B != BuildInfo.Build) return;
        if (_own is not null && a.I == _own.I) return;

        var max = T.I("net.lobby_name_max_chars");
        var name = a.N.StripEscapes();
        if (name.Length > max) name = name[..max];
        var info = new LobbyInfo(a.I, name, a.P, a.M, a.B, Id);

        // Dieselbe Lobby kommt per Broadcast und per Loopback an: Loopback gewinnt (lokal immer erreichbar).
        if (_seen.TryGetValue(a.I, out var old))
        {
            if (old.Info != info) _dirty = true;
            old.Info = info;
            old.Age = 0;
            if (address == Loopback) old.Address = address;
            return;
        }
        if (_seen.Count >= T.I("net.lobby_list_max")) return;
        _seen[a.I] = new Seen { Info = info, Address = address, Port = a.Port };
        _dirty = true;
    }
}
