using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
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
/// <para><b>Gesetzte Lagermoebel</b> (<see cref="FurnitureUse.Storage"/>, z. B. <c>crate_storage</c>): Jedes erhoeht die Plaetze um sein
/// <c>storage_slots</c> und ist ein weiterer Punkt zum Einlagern und fuer die Reichweite (<see cref="InPullRange"/>, <see cref="LocalNear"/>).
/// Der Bestand bleibt ein einziger, gemeinsamer. Die Plaetze rechnet jeder Peer selbst aus den gesetzten Teilen
/// (<see cref="BuildService.Changed"/>); es gibt dafuer keinen eigenen Zustand in Netz oder Spielstand.</para>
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
    private BuildService? _build;
    private int _baseSlots;
    private readonly List<Vector3> _points = new(); // gesetzte Lagermoebel

    /// <summary>Die Lagerkiste in der Welt (null, wenn das Gelaende fehlt).</summary>
    public StorageCrate? Crate { get; private set; }
    public IReadOnlyDictionary<string, int> Stock => _stock;
    public int Slots { get; private set; }
    public int UsedSlots => SlotsUsed(GameData.Db, _stock);
    public bool IsEmpty => _stock.Count == 0;

    /// <summary>Steht der lokale Spieler so nah am Lager, dass das HUD den Bestand zeigt?</summary>
    public bool LocalNear =>
        _players.GetNodeOrNull<PlayerController>(Multiplayer.GetUniqueId().ToString()) is { } me &&
        NearPoint(me.GlobalPosition, GameData.Tuning.F("storage.hud_radius_m"));

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        Slots = _baseSlots = SlotCount(GameData.Db, GameData.Tuning);
        Place();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        // Das Bausystem haengt unter dem Werkplatz und ist evtl. erst nach diesem Knoten bereit.
        Callable.From(HookBuild).CallDeferred();

        // Test: Startbestand vorgeben, z. B. --stock=wood:6,plank:4
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("stock"))
            Restore(ParseList(CmdArgs.Get("stock")));
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (_build is not null && IsInstanceValid(_build)) _build.Changed -= OnBuildChanged;
        if (Current == this) Current = null;
    }

    private void HookBuild()
    {
        if (_build is not null || BuildService.Current is not { } build) return;
        _build = build;
        build.Changed += OnBuildChanged;
        OnBuildChanged();
    }

    /// <summary>Gesetzte Teile haben sich geaendert: Plaetze und Lagerpunkte neu aus den Lagermoebeln lesen (jeder Peer).</summary>
    private void OnBuildChanged()
    {
        if (_build is null) return;
        var crates = _build.PiecesWith(FurnitureUse.Storage).ToList();
        var points = crates.Select(c => c.GlobalPosition).ToList();
        var slots = _baseSlots + ExtraSlots(GameData.Db, crates.Select(c => c.Data.Id));
        if (slots == Slots && points.SequenceEqual(_points)) return;
        _points.Clear();
        _points.AddRange(points);
        if (slots != Slots)
        {
            GD.Print($"[Lager] Plaetze {Slots} -> {slots} ({crates.Count} gesetzte Lagermoebel)");
            Slots = slots;
        }
        Changed?.Invoke();
    }

    /// <summary>Liegt ein Punkt waagrecht hoechstens <paramref name="radius"/> von der festen Kiste oder einem gesetzten Lagermoebel?</summary>
    private bool NearPoint(Vector3 at, float radius) =>
        (Crate is not null && Flat(at, Crate.GlobalPosition) <= radius) || _points.Any(p => Flat(at, p) <= radius);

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

    /// <summary>Plaetze, die gesetzte Teile zum Lager beitragen: Summe der <c>storage_slots</c> ihrer Moebel (Bauteile und Unbekanntes: 0).</summary>
    public static int ExtraSlots(GameDb db, IEnumerable<string> placedIds) => placedIds.Sum(id => FurnitureRules.StorageSlots(db, id));

    /// <summary>Darf ein Lagermoebel mit <paramref name="removed"/> Plaetzen weg? Nur wenn der Bestand danach noch Platz hat.</summary>
    public static bool FitsWithout(GameDb db, IReadOnlyDictionary<string, int> stock, int slots, int removed) =>
        SlotsUsed(db, stock) <= slots - Math.Max(0, removed);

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

    /// <summary>
    /// Lokaler Spieler will den Rucksack leeren: direkt pruefen (Host) oder beim Host anfragen (Client).
    /// <paramref name="pieceUid"/> = gesetztes Lagermoebel, an dem er steht (0 = die feste Lagerkiste).
    /// </summary>
    public void RequestDeposit(int pieceUid = 0)
    {
        if (NetSession.Instance.IsHost) Deposit(Multiplayer.GetUniqueId(), pieceUid);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.DepositRequest, pieceUid);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void DepositRequest(int pieceUid)
    {
        if (NetSession.Instance.IsHost) Deposit(Multiplayer.GetRemoteSenderId(), pieceUid);
    }

    private void Deposit(long peer, int pieceUid)
    {
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;
        var t = GameData.Tuning;
        if (pieceUid != 0)
        {
            // Gesetztes Lagermoebel: Das Bausystem prueft, dass es steht und der Spieler in Reichweite ist (meldet «zu weit weg» selbst).
            if (_build?.CanUse(peer, pieceUid, FurnitureUse.Storage) != true) return;
        }
        else if (Crate is null) return;
        else if (player.EyePosition.DistanceTo(Crate.AimPoint) > t.F("interact.range_m") + t.F("interact.host_range_slack_m") + Crate.Reach)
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
        if (pieceUid != 0) GD.Print($"[Lager] Peer {peer} steht am gesetzten Lagermoebel {_build?.NodeOf(pieceUid)?.Data.Id} (Teil {pieceUid}), {UsedSlots}/{Slots} Plaetze");
        GD.Print($"[Lager] Peer {peer} lagert ein: {string.Join(",", moved)}, Bestand {Describe()}");
    }

    // ------------------------------------------------------------------ Fuer andere Dienste (nur Host)

    /// <summary>Liegt ein Punkt waagrecht so nah am Lager (feste Kiste oder ein gesetztes Lagermoebel), dass von dort aus dem Lager gebaut werden darf?</summary>
    public bool InPullRange(Vector3 at) => NearPoint(at, GameData.Tuning.F("build.storage_pull_radius_m"));

    /// <summary>Was ein Spieler an der Stelle <paramref name="at"/> ausgeben kann: Rucksack plus Lager, wenn es in Reichweite liegt.</summary>
    public int Available(long peer, string id, Vector3 at) =>
        _inventory.Of(peer).Count(id) + (InPullRange(at) ? _stock.GetValueOrDefault(id) : 0);

    /// <summary>Was fuer <paramref name="cost"/> an der Stelle <paramref name="at"/> fehlt (Rucksack plus Lager in Reichweite); leer = reicht.</summary>
    public Dictionary<string, int> Missing(long peer, IReadOnlyDictionary<string, int> cost, Vector3 at) =>
        cost.Select(kv => (kv.Key, Count: kv.Value - Available(peer, kv.Key, at))).Where(x => x.Count > 0).ToDictionary(x => x.Key, x => x.Count);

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

    /// <summary>
    /// Host: Bestand setzen (Spielstand laden, Test). Unbekanntes faellt weg. Die Plaetze begrenzen hier nicht: Der Spielstand setzt
    /// den Bestand, bevor die gesetzten Lagermoebel (und damit ihre Plaetze) wieder stehen. Liegt danach mehr im Lager, als Platz hat
    /// (Daten geaendert), bleibt es liegen; es passt nur nichts Neues dazu.
    /// </summary>
    public void Restore(IReadOnlyDictionary<string, int> items)
    {
        if (!NetSession.Instance.IsHost) return;
        _stock.Clear();
        foreach (var (id, count) in items.OrderBy(kv => kv.Key))
        {
            if (IsStorable(GameData.Db, id) && count > 0) _stock[id] = count;
            else GD.PushWarning($"[Lager] {count} x '{id}' nicht uebernommen");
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
