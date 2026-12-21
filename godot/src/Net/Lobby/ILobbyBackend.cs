using System;
using System.Collections.Generic;
using Godot;

namespace SmokeSpotters.Net.Lobby;

/// <summary>Eine sichtbare Lobby. <see cref="Id"/> ist nur innerhalb des Backends eindeutig.</summary>
public sealed record LobbyInfo(string Id, string Name, int Players, int MaxPlayers, string Build, string Backend);

public enum LobbyVisibility { Public, Friends, Private }

/// <summary>
/// Ein Weg, Lobbys zu finden, zu oeffnen und zu betreten (Steam oder LAN). Das Backend liefert am Ende
/// einen fertigen <see cref="MultiplayerPeer"/>, den Rest uebernimmt <see cref="NetSession"/>.
/// Sichtbar sind nur Lobbys mit gleichem Spiel-Code und exakt gleichem Build (GDD Kap. 09).
/// </summary>
public interface ILobbyBackend
{
    string Id { get; }
    string Label { get; }

    /// <summary>Feuert mit der aktuellen Liste, sobald sie sich aendert oder neu abgefragt wurde.</summary>
    event Action<IReadOnlyList<LobbyInfo>>? ListUpdated;

    /// <summary>Beginnt bzw. beendet das Beobachten der Lobby-Liste (Menue offen/zu).</summary>
    void SetBrowsing(bool on);

    /// <summary>Fordert eine frische Liste an. Das Ergebnis kommt ueber <see cref="ListUpdated"/>.</summary>
    void Refresh();

    /// <summary>Oeffnet eine Lobby. <paramref name="done"/> bekommt den Host-Peer oder <c>null</c> plus Fehlertext.</summary>
    void Create(string name, int maxPlayers, LobbyVisibility visibility, Action<MultiplayerPeer?, string> done);

    /// <summary>Betritt eine Lobby. <paramref name="done"/> bekommt den Client-Peer oder <c>null</c> plus Fehlertext.</summary>
    void Join(LobbyInfo lobby, Action<MultiplayerPeer?, string> done);

    /// <summary>Host: meldet die aktuelle Spielerzahl fuer die Liste der anderen.</summary>
    void SetPlayerCount(int players);

    /// <summary>Verlaesst bzw. schliesst die eigene Lobby.</summary>
    void Leave();

    void Process(double delta);
}
