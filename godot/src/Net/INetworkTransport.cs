using Godot;

namespace SmokeSpotters.Net;

/// <summary>
/// Erzeugt den <see cref="MultiplayerPeer"/> fuer Godots High-Level-Multiplayer.
/// ENet fuer Dev (<c>--host</c> / <c>--join</c>), Steam folgt mit GodotSteam (GDD Kap. 09).
/// </summary>
public interface INetworkTransport
{
    string Id { get; }

    /// <summary>Oeffnet eine Sitzung als Host. Gibt bei Fehler <c>null</c> zurueck und setzt <paramref name="error"/>.</summary>
    MultiplayerPeer? CreateHost(int maxPlayers, out string error);

    /// <summary>Verbindet zu einem Host. Die Bedeutung von <paramref name="address"/> haengt vom Transport ab (IP bzw. Lobby-Id).</summary>
    MultiplayerPeer? CreateClient(string address, out string error);
}
