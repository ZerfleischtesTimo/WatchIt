using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Debug;
using SmokeSpotters.Net;

namespace SmokeSpotters.Items;

/// <summary>
/// Rucksaecke aller Spieler. Host-autoritativ (GDD Kap. 09): Nur der Host aendert Bestaende und schickt jedem
/// Spieler seinen eigenen Rucksack. Clients halten nur die Kopie des eigenen (<see cref="Local"/>).
/// </summary>
public partial class InventoryService : Node
{
    public static InventoryService? Current { get; private set; }

    /// <summary>Der Rucksack des lokalen Spielers.</summary>
    public Inventory Local { get; } = new();

    public event Action? Changed;
    /// <summary>Kurze Meldung fuer das HUD (bereits uebersetzt).</summary>
    public event Action<string>? Notice;

    private readonly Dictionary<long, Inventory> _byPeer = new();

    public float Capacity => GameData.Tuning.F("carry.base_capacity");
    public float LocalWeight => Local.Weight(GameData.Db);

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        NetSession.Instance.PlayerLeft += OnPlayerLeft;
        DevConsole.Instance.Register("give", "give <material> [menge]", "Legt Material in den eigenen Rucksack (nur Host)", args =>
        {
            if (Current is null || !NetSession.Instance.IsHost) return "Nur der Host kann Material vergeben.";
            if (args.Length == 0 || !Inventory.IsKnown(GameData.Db, args[0])) return "Unbekanntes Material.";
            var want = args.Length > 1 ? args[1].ToInt() : 1;
            return $"{Current.Give(Current.Multiplayer.GetUniqueId(), args[0], want)} von {want} angenommen";
        });
        DevConsole.Instance.Register("inv", "inv", "Zeigt den eigenen Rucksack", _ =>
            Current is null ? "Kein Spiel aktiv." : $"{Describe(Current.Local)} ({Current.LocalWeight:0.#}/{Current.Capacity:0.#})");
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerLeft -= OnPlayerLeft;
        if (Current == this) Current = null;
    }

    /// <summary>Host: Gibt einem Spieler Material. Rueckgabe = angenommene Menge (Rest passt nicht in den Rucksack).</summary>
    public int Give(long peer, string id, int count)
    {
        if (!NetSession.Instance.IsHost) return 0;
        var accepted = Of(peer).Add(GameData.Db, id, count, Capacity);
        if (accepted > 0)
        {
            Push(peer);
            Send(peer, MethodName.NotifyGain, id, accepted);
        }
        return accepted;
    }

    /// <summary>Host: Nimmt einem Spieler Material weg, wenn er genug hat.</summary>
    public bool Take(long peer, string id, int count)
    {
        if (!NetSession.Instance.IsHost || !Of(peer).Remove(id, count)) return false;
        Push(peer);
        return true;
    }

    /// <summary>Host: Schickt einem Spieler eine HUD-Meldung (Uebersetzungsschluessel).</summary>
    public void Tell(long peer, string key) => Send(peer, MethodName.NotifyKey, key);

    /// <summary>Zeigt dem lokalen Spieler eine fertige Meldung im HUD.</summary>
    public void ShowLocal(string text) => Notice?.Invoke(text);

    /// <summary>Host: Bestand eines Spielers (fuer Pruefungen und Tests).</summary>
    public Inventory Of(long peer)
    {
        if (!_byPeer.TryGetValue(peer, out var inv)) _byPeer[peer] = inv = new Inventory();
        return inv;
    }

    public static string Describe(Inventory inv) =>
        inv.Items.Count == 0 ? "-" : string.Join(",", inv.Items.OrderBy(kv => kv.Key).Select(kv => $"{kv.Key}={kv.Value}"));

    /// <summary>Host: alle Bestaende als Text (Testausgabe).</summary>
    public string DescribeAll() =>
        _byPeer.Count == 0 ? "-" : string.Join(";", _byPeer.OrderBy(kv => kv.Key).Select(kv => $"{kv.Key}:{Describe(kv.Value)}"));

    private void OnPlayerLeft(long peer) => _byPeer.Remove(peer); // Speichern je Spieler folgt mit dem SaveService

    private void Push(long peer)
    {
        var dict = new Godot.Collections.Dictionary();
        foreach (var (id, count) in Of(peer).Items) dict[id] = count;
        Send(peer, MethodName.SyncInventory, dict);
    }

    private void Send(long peer, StringName method, params Variant[] args)
    {
        if (peer == Multiplayer.GetUniqueId()) Call(method, args);
        else RpcId(peer, method, args);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void SyncInventory(Godot.Collections.Dictionary items)
    {
        Local.Replace(items.Select(kv => new KeyValuePair<string, int>(kv.Key.AsString(), kv.Value.AsInt32())));
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void NotifyGain(string id, int count)
    {
        if (!Inventory.IsKnown(GameData.Db, id)) return;
        Notice?.Invoke(string.Format(Tr("HUD_GAINED"), count, Tr(Inventory.Info(GameData.Db, id).NameKey)));
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void NotifyKey(string key) => Notice?.Invoke(Tr(key));
}
