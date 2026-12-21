using Godot;

namespace SmokeSpotters.Net;

/// <summary>Dev-Transport ueber ENet. Port aus <c>tuning.json</c> (<c>net.enet_port</c>).</summary>
public sealed class EnetTransport : INetworkTransport
{
    private readonly int _port;

    public EnetTransport(int port) => _port = port;

    public string Id => "enet";

    public MultiplayerPeer? CreateHost(int maxPlayers, out string error)
    {
        var peer = new ENetMultiplayerPeer();
        // maxPlayers zaehlt den Host mit, ENet zaehlt nur Clients.
        var err = peer.CreateServer(_port, maxPlayers - 1);
        error = err == Error.Ok ? "" : $"ENet-Server auf Port {_port} nicht moeglich ({err})";
        return err == Error.Ok ? peer : null;
    }

    public MultiplayerPeer? CreateClient(string address, out string error)
    {
        var peer = new ENetMultiplayerPeer();
        var err = peer.CreateClient(address, _port);
        error = err == Error.Ok ? "" : $"Verbindung zu {address}:{_port} nicht moeglich ({err})";
        return err == Error.Ok ? peer : null;
    }
}
