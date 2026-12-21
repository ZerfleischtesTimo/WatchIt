using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Items;

/// <summary>
/// Lager am Turm (GDD Kap. 05, Paket 2 in docs/plan_kernloop.md): ein gemeinsamer Bestand aller Spieler in einer
/// festen Lagerkiste, bis das freie Bausystem steht. Host-autoritativ: Clients fragen das Einlagern an, der Host
/// prueft Reichweite und Platz und schickt den ganzen Bestand an alle (und an Nachzuegler).
/// Platz: <c>storage.crates</c> x <c>furniture.storage_slots</c> Plaetze, je Platz ein Stapel eines Materials
/// (Stapelgroesse aus <c>materials.json</c>). Nahrung wird nicht eingelagert.
/// Reparaturen und der Werkplatz ziehen ueber <see cref="TakeCombined"/> erst aus dem Rucksack, dann aus dem Lager.
/// </summary>
public partial class Stockpile : Node3D
{
    public static Stockpile? Current { get; private set; }

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";

    public event Action? Changed;

    private readonly Dictionary<string, int> _stock = new();
    private InventoryService _inventory = null!;
    private Node _players = null!;

    /// <summary>Die Lagerkiste in der Welt (null, wenn das Gelaende fehlt).</summary>
    public StorageCrate? Crate { get; private set; }
    public IReadOnlyDictionary<string, int> Stock => _stock;
    public int Slots { get; private set; }
    public int UsedSlots => SlotsUsed(GameData.Db, _stock);
    public bool IsEmpty => _stock.Count == 0;

    /// <summary>Steht der lokale Spieler so nah am Lager, dass das HUD den Bestand zeigt?</summary>
    public bool LocalNear =>
        Crate is not null && _players.GetNodeOrNull<PlayerController>(Multiplayer.GetUniqueId().ToString()) is { } me &&
        Flat(me.GlobalPosition, Crate.GlobalPosition) <= GameData.Tuning.F("storage.hud_radius_m");

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        Slots = SlotCount(GameData.Db, GameData.Tuning);
        Place();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;

        // Test: Startbestand vorgeben, z. B. --stock=wood:6,plank:4
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("stock"))
            Restore(ParseList(CmdArgs.Get("stock")));
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (Current == this) Current = null;
    }

    private void Place()
    {
        var t = GameData.Tuning;
        if (TerrainSampler.Find(GetNode(WorldPath)) is not { } terrain) return;
        var xz = t.FArr("storage.position_xz");
        var size = t.FArr("storage.size_m");
        var rgb = t.FArr("storage.color");
        Crate = new StorageCrate();
        Crate.Setup(this, t.S("storage.furniture"), new Vector3(size[0], size[1], size[2]), new Color(rgb[0], rgb[1], rgb[2]),
            t.S("storage.model"), t.S("storage.model_full"));
        Crate.Position = new Vector3(xz[0], terrain.HeightAt(xz[0], xz[1]), xz[1]);
        Crate.Rotation = new Vector3(0, Mathf.DegToRad(t.F("storage.yaw_deg")), 0);
        AddChild(Crate);
    }

    // ------------------------------------------------------------------ Reine Regeln (im Selbsttest geprueft)

    /// <summary>Plaetze des festen Lagers: Anzahl Kisten mal Plaetze je Kiste.</summary>
    public static int SlotCount(GameDb db, Tuning t) =>
        t.I("storage.crates") * (db.FurnitureById[t.S("storage.furniture")].StorageSlots ?? 0);

    /// <summary>Nur Material wird eingelagert, Nahrung bleibt im Rucksack.</summary>
    public static bool IsStorable(GameDb db, string id) => db.MaterialById.ContainsKey(id);

    /// <summary>Belegte Plaetze: je Material so viele, wie es angebrochene Stapel braucht.</summary>
    public static int SlotsUsed(GameDb db, IReadOnlyDictionary<string, int> stock) =>
        stock.Sum(kv => StacksFor(kv.Value, db.MaterialById[kv.Key].Stack));

    private static int StacksFor(int count, int stack) => count <= 0 ? 0 : (count + stack - 1) / stack;

    /// <summary>Wie viel von einem Material noch passt: Rest im angebrochenen Stapel plus die freien Plaetze.</summary>
    public static int RoomFor(GameDb db, IReadOnlyDictionary<string, int> stock, int slots, string id)
    {
        if (!IsStorable(db, id)) return 0;
        var stack = db.MaterialById[id].Stack;
        var have = stock.GetValueOrDefault(id);
        var free = Math.Max(0, slots - SlotsUsed(db, stock));
        return StacksFor(have, stack) * stack - have + free * stack;
    }

    /// <summary>Legt so viel wie moeglich in den Bestand und gibt die angenommene Menge zurueck.</summary>
    public static int AddTo(GameDb db, Dictionary<string, int> stock, int slots, string id, int count)
    {
        var accepted = Math.Max(0, Math.Min(count, RoomFor(db, stock, slots, id)));
        if (accepted > 0) stock[id] = stock.GetValueOrDefault(id) + accepted;
        return accepted;
    }

    /// <summary>
    /// Teilt Kosten auf Rucksack und Lager auf: zuerst der Rucksack, der Rest aus dem Lager.
    /// Null, wenn beides zusammen nicht reicht (dann wird nichts genommen).
    /// </summary>
    public static (Dictionary<string, int> FromBag, Dictionary<string, int> FromStock)? Split(
        IReadOnlyDictionary<string, int> cost, Func<string, int> inBag, Func<string, int> inStock)
    {
        var fromBag = new Dictionary<string, int>();
        var fromStock = new Dictionary<string, int>();
        foreach (var (id, need) in cost)
        {
            if (need <= 0) continue;
            var bag = Math.Min(need, Math.Max(0, inBag(id)));
            var rest = need - bag;
            if (rest > Math.Max(0, inStock(id))) return null;
            if (bag > 0) fromBag[id] = bag;
            if (rest > 0) fromStock[id] = rest;
        }
        return (fromBag, fromStock);
    }

    /// <summary>Liste <c>material:menge,...</c> (Startargumente) als Bestand.</summary>
    public static Dictionary<string, int> ParseList(string list)
    {
        var result = new Dictionary<string, int>();
        foreach (var entry in list.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            var parts = entry.Split(':');
            result[parts[0]] = result.GetValueOrDefault(parts[0]) + (parts.Length > 1 ? parts[1].ToInt() : 1);
        }
        return result;
    }

    private static float Flat(Vector3 a, Vector3 b) => new Vector2(a.X - b.X, a.Z - b.Z).Length();

    // ------------------------------------------------------------------ Einlagern

    /// <summary>Lokaler Spieler will den Rucksack leeren: direkt pruefen (Host) oder beim Host anfragen (Client).</summary>
    public void RequestDeposit()
    {
        if (NetSession.Instance.IsHost) Deposit(Multiplayer.GetUniqueId());
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.DepositRequest);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void DepositRequest()
    {
        if (NetSession.Instance.IsHost) Deposit(Multiplayer.GetRemoteSenderId());
    }

    private void Deposit(long peer)
    {
        if (Crate is null || _players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;
        var t = GameData.Tuning;
        if (player.EyePosition.DistanceTo(Crate.AimPoint) > t.F("interact.range_m") + t.F("interact.host_range_slack_m") + Crate.Reach)
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }

        var db = GameData.Db;
        var storable = _inventory.Of(peer).Items.Where(kv => IsStorable(db, kv.Key)).OrderBy(kv => kv.Key).ToList();
        if (storable.Count == 0)
        {
            _inventory.Tell(peer, "HUD_STORE_NOTHING");
            return;
        }
        var moved = new List<string>();
        foreach (var (id, have) in storable)
        {
            var fits = Math.Min(have, RoomFor(db, _stock, Slots, id));
            if (fits <= 0 || !_inventory.Take(peer, id, fits)) continue;
            AddTo(db, _stock, Slots, id, fits);
            moved.Add($"{id}={fits}");
        }
        if (moved.Count == 0)
        {
            _inventory.Tell(peer, "HUD_STORAGE_FULL");
            GD.Print($"[Lager] Peer {peer} lagert nichts ein: voll ({UsedSlots}/{Slots} Plaetze)");
            return;
        }
        Publish();
        _inventory.Tell(peer, "HUD_STORED");
        GD.Print($"[Lager] Peer {peer} lagert ein: {string.Join(",", moved)}, Bestand {Describe()}");
    }

    // ------------------------------------------------------------------ Fuer andere Dienste (nur Host)

    /// <summary>Liegt ein Punkt waagrecht so nah am Lager, dass von dort aus dem Lager gebaut werden darf?</summary>
    public bool InPullRange(Vector3 at) =>
        Crate is not null && Flat(at, Crate.GlobalPosition) <= GameData.Tuning.F("build.storage_pull_radius_m");

    /// <summary>Was ein Spieler an der Stelle <paramref name="at"/> ausgeben kann: Rucksack plus Lager, wenn es in Reichweite liegt.</summary>
    public int Available(long peer, string id, Vector3 at) =>
        _inventory.Of(peer).Count(id) + (InPullRange(at) ? _stock.GetValueOrDefault(id) : 0);

    /// <summary>
    /// Host: nimmt Kosten atomar weg, zuerst aus dem Rucksack des Spielers, den Rest aus dem Lager, wenn
    /// <paramref name="at"/> (Reparaturstelle, Werkplatz) in <c>build.storage_pull_radius_m</c> des Lagers liegt.
    /// Reicht es nicht, wird nichts genommen.
    /// </summary>
    public bool TakeCombined(long peer, IReadOnlyDictionary<string, int> cost, Vector3 at)
    {
        if (!NetSession.Instance.IsHost) return false;
        var bag = _inventory.Of(peer);
        var pull = InPullRange(at);
        var split = Split(cost, bag.Count, id => pull ? _stock.GetValueOrDefault(id) : 0);
        if (split is null) return false;
        var (fromBag, fromStock) = split.Value;
        if (fromBag.Count > 0 && !_inventory.TakeAll(peer, fromBag)) return false;
        foreach (var (id, count) in fromStock) Remove(id, count);
        if (fromStock.Count > 0)
        {
            Publish();
            GD.Print($"[Lager] Peer {peer} nimmt aus dem Lager: {Describe(fromStock)}, Bestand {Describe()}");
        }
        return true;
    }

    /// <summary>Host: legt Material ins Lager. Rueckgabe = angenommene Menge.</summary>
    public int Give(string id, int count)
    {
        if (!NetSession.Instance.IsHost) return 0;
        var accepted = AddTo(GameData.Db, _stock, Slots, id, count);
        if (accepted > 0) Publish();
        return accepted;
    }

    private void Remove(string id, int count)
    {
        var left = _stock.GetValueOrDefault(id) - count;
        if (left > 0) _stock[id] = left;
        else _stock.Remove(id);
    }

    /// <summary>Bestand fuer den Spielstand.</summary>
    public Dictionary<string, int> Snapshot() => new(_stock);

    /// <summary>Host: Bestand setzen (Spielstand laden, Test). Unbekanntes und was nicht passt, faellt weg.</summary>
    public void Restore(IReadOnlyDictionary<string, int> items)
    {
        if (!NetSession.Instance.IsHost) return;
        _stock.Clear();
        foreach (var (id, count) in items.OrderBy(kv => kv.Key))
        {
            var accepted = IsStorable(GameData.Db, id) ? AddTo(GameData.Db, _stock, Slots, id, count) : 0;
            if (accepted < count) GD.PushWarning($"[Lager] {count - accepted} x '{id}' nicht uebernommen");
        }
        Publish();
        GD.Print($"[Lager] Bestand gesetzt: {Describe()}");
    }

    // ------------------------------------------------------------------ Stand verteilen

    private void Publish()
    {
        var dict = ToVariant();
        ApplyStock(dict);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.ApplyStock, dict);
    }

    private Godot.Collections.Dictionary ToVariant()
    {
        var dict = new Godot.Collections.Dictionary();
        foreach (var (id, count) in _stock) dict[id] = count;
        return dict;
    }

    /// <summary>Vollstaendiger Bestand; jeder Peer ersetzt seine Kopie.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyStock(Godot.Collections.Dictionary stock)
    {
        if (!NetSession.Instance.IsHost)
        {
            _stock.Clear();
            foreach (var (id, count) in stock)
                if (IsStorable(GameData.Db, id.AsString()) && count.AsInt32() > 0) _stock[id.AsString()] = count.AsInt32();
        }
        Crate?.SetFilled(!IsEmpty);
        Changed?.Invoke();
    }

    /// <summary>Wer spaeter beitritt, bekommt den Bestand.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.ApplyStock, ToVariant());
    }

    public static string Describe(IReadOnlyDictionary<string, int> stock) =>
        stock.Count == 0 ? "-" : string.Join(",", stock.OrderBy(kv => kv.Key).Select(kv => $"{kv.Key}={kv.Value}"));

    /// <summary>Testausgabe: <c>material=menge,...</c> oder <c>-</c>.</summary>
    public string Describe() => Describe(_stock);
}
