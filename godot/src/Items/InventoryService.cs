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
    /// <summary>Der lokale Spieler hat Material bekommen (Material-Id, Menge). Fuer Ton und Effekte.</summary>
    public event Action<string, int>? Gained;

    private readonly Dictionary<long, Inventory> _byPeer = new();

    public float Capacity => GameData.Tuning.F("carry.base_capacity");
    public float LocalWeight => Local.Weight(GameData.Db);

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        // Abgelegtes in der Welt: Kind dieses Dienstes, damit es auf allen Peers denselben Pfad hat.
        AddChild(new GroundItems());
        NetSession.Instance.PlayerLeft += OnPlayerLeft;
        // Test: Startmaterial per --give=plank:8,small_parts:4 (Host-Spieler) und --give-all=... (jeder Spieler)
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && (CmdArgs.Has("give") || CmdArgs.Has("give-all")))
        {
            NetSession.Instance.PlayerJoined += GiveTestItems;
            foreach (var id in NetSession.Instance.Players.Keys) GiveTestItems(id);
        }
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
        NetSession.Instance.PlayerJoined -= GiveTestItems;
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

    /// <summary>Host: Rucksack aus einem Spielstand uebernehmen (unbekannte Gegenstaende fallen weg).</summary>
    public void Restore(long peer, IReadOnlyDictionary<string, int> items)
    {
        if (!NetSession.Instance.IsHost) return;
        Of(peer).Replace(items.Where(kv => Inventory.IsKnown(GameData.Db, kv.Key)));
        Push(peer);
    }

    /// <summary>Host: Nimmt einem Spieler mehrere Materialien auf einmal weg, alles oder nichts (Kosten einer Reparatur).</summary>
    public bool TakeAll(long peer, IReadOnlyDictionary<string, int> cost)
    {
        if (!NetSession.Instance.IsHost) return false;
        var inv = Of(peer);
        if (cost.Any(kv => inv.Count(kv.Key) < kv.Value)) return false;
        foreach (var (id, count) in cost) inv.Remove(id, count);
        Push(peer);
        return true;
    }

    /// <summary>Test (<c>--give</c>, <c>--give-all</c>): Liste <c>material:menge,...</c> in den Rucksack legen.</summary>
    private void GiveTestItems(long peer)
    {
        var list = CmdArgs.Get("give-all");
        if (peer == Multiplayer.GetUniqueId()) list += "," + CmdArgs.Get("give");
        foreach (var entry in list.Split(',', StringSplitOptions.RemoveEmptyEntries))
        {
            var parts = entry.Split(':');
            if (Inventory.IsKnown(GameData.Db, parts[0])) Give(peer, parts[0], parts.Length > 1 ? parts[1].ToInt() : 1);
            else GD.PushWarning($"[Rucksack] --give: unbekanntes Material '{parts[0]}'");
        }
    }

    /// <summary>Host: Schickt einem Spieler eine HUD-Meldung (Uebersetzungsschluessel).</summary>
    public void Tell(long peer, string key) => Send(peer, MethodName.NotifyKey, key);

    /// <summary>Host: «Es fehlt: 3 Kleinteile» an einen Spieler; ohne Angabe die allgemeine Meldung «Dafuer fehlt dir Material».</summary>
    public void TellMissing(long peer, IReadOnlyDictionary<string, int>? missing)
    {
        if (missing is null || missing.Count == 0)
        {
            Tell(peer, "HUD_REPAIR_MISSING");
            return;
        }
        var dict = new Godot.Collections.Dictionary();
        foreach (var (id, count) in missing) dict[id] = count;
        Send(peer, MethodName.NotifyMissing, dict);
    }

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
        Gained?.Invoke(id, count);
        Notice?.Invoke(string.Format(Tr("HUD_GAINED"), count, Tr(Inventory.Info(GameData.Db, id).NameKey)));
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void NotifyKey(string key) => Notice?.Invoke(Tr(key));

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void NotifyMissing(Godot.Collections.Dictionary items)
    {
        var list = items.Select(kv => (Id: kv.Key.AsString(), Count: kv.Value.AsInt32())).Where(x => Inventory.IsKnown(GameData.Db, x.Id))
            .Select(x => $"{x.Count} {Tr(Inventory.Info(GameData.Db, x.Id).NameKey)}");
        Notice?.Invoke(string.Format(Tr("HUD_BUILD_MISSING"), string.Join(", ", list)));
    }
}
