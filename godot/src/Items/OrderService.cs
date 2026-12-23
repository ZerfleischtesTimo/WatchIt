using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Items;

/// <summary>
/// Bestellen und Lieferung (GDD Kap. 02/04, Paket 4 in docs/plan_kernloop.md): Am Anschlagbrett beim Turm bestellen
/// Spieler Werkzeuge (<c>equipment.tools</c> mit Preis) und Verbrauchsgueter (<c>consumables_catalog</c> mit <c>gives</c>)
/// gegen Gutschriften. Beim naechsten Tageswechsel liegt alles in der Abwurfkiste (<c>orders.drop_position_xz</c>).
/// Wer sie oeffnet, bekommt Material in den Rucksack (Rest ins Lager); Werkzeuge gehen an den Besteller, wenn er da ist.
/// Host-autoritativ: Clients fragen an, der Host prueft Reichweite, Rang und Gutschriften und schickt Warteliste und
/// Kisteninhalt an alle (und an Nachzuegler). Die Liste am Brett ist nur lokale Anzeige (HUD).
/// </summary>
public partial class OrderService : Node3D
{
    public static OrderService? Current { get; private set; }

    /// <summary>Warum eine Zeile der Liste gesperrt ist.</summary>
    public enum Block { None, Rank, Credits, Owned, Ordered, Full }

    /// <summary>
    /// Eine Zeile im Katalog. <see cref="Gives"/> ist bei Werkzeugen leer. <see cref="Unlocks"/> = Musterbuch oder Set: schaltet beim
    /// Eintreffen diese Moebel und Bauteile im Baumenue frei (<see cref="Build.UnlockService"/>) und ist nur einmal bestellbar.
    /// </summary>
    public sealed record Entry(string Id, int Price, int MinRank, bool IsTool, IReadOnlyDictionary<string, int> Gives, IReadOnlyList<string>? Unlocks = null)
    {
        /// <summary>Die Gruppe braucht es nur einmal (Werkzeug je Spieler, Musterbuch fuer alle).</summary>
        public bool Once => IsTool || Unlocks is not null;
    }

    /// <summary>Eine bezahlte Bestellung. <see cref="Buyer"/> = Spielername, leer = wer die Kiste oeffnet.</summary>
    public readonly record struct Order(string Id, string Buyer);

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath EconomyPath = "../Economy";

    /// <summary>Warteliste, Kiste, Liste am Brett oder Auswahl haben sich geaendert.</summary>
    public event Action? Changed;

    public NoticeBoard? Board { get; private set; }
    public DropCrate? Crate { get; private set; }
    /// <summary>Bezahlt, kommt beim naechsten Tageswechsel.</summary>
    public IReadOnlyList<Order> Pending => _pending;
    public IReadOnlyList<Order> DropTools => _dropTools;
    public IReadOnlyDictionary<string, int> DropGoods => _dropGoods;
    public bool CrateFilled => _dropTools.Count > 0 || _dropGoods.Count > 0;

    /// <summary>Der lokale Spieler hat die Liste am Brett offen (Zifferntasten und Mausrad gehoeren dann der Liste).</summary>
    public bool MenuOpen { get; private set; }
    /// <summary>Markierte Zeile der offenen Liste.</summary>
    public int Cursor { get; private set; }

    private readonly List<Order> _pending = new();
    private readonly List<Order> _dropTools = new();
    private readonly Dictionary<string, int> _dropGoods = new();
    private IReadOnlyList<Entry> _catalog = Array.Empty<Entry>();
    private InventoryService _inventory = null!;
    private EconomyService _economy = null!;
    private Node _players = null!;
    // nur Host
    private int _day;
    private bool _restored;
    private float _botRetry;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _economy = GetNode<EconomyService>(EconomyPath);
        _players = GetNode(PlayersPath);
        _catalog = Catalog(GameData.Db);
        Place();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        TimeService.Instance.DayChanged += OnDayChanged;
        _economy.Changed += OnOutsideChanged;
        if (ToolService.Current is { } tools) tools.Changed += OnOutsideChanged;

        if (!NetSession.Instance.IsHost) return;
        if (TimeService.Instance.Running && !LoadPending) _day = TimeService.Instance.Day;
        // Test: --order=rod,scrap_bundle liegt schon in der Warteliste, --delivered=rod schon in der Kiste.
        if (!OS.IsDebugBuild() || !(CmdArgs.Has("order") || CmdArgs.Has("delivered"))) return;
        foreach (var id in ParseIds(CmdArgs.Get("order")))
            if (Find(_catalog, id) is not null) _pending.Add(new Order(id, ""));
            else GD.PushWarning($"[Bestellung] --order: '{id}' steht nicht im Katalog");
        Unpack(_catalog, ParseIds(CmdArgs.Get("delivered")).Select(id => new Order(id, "")), _dropTools, _dropGoods);
        Publish();
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        TimeService.Instance.DayChanged -= OnDayChanged;
        _economy.Changed -= OnOutsideChanged;
        if (ToolService.Current is { } tools) tools.Changed -= OnOutsideChanged;
        if (Current == this) Current = null;
    }

    private void Place()
    {
        var t = GameData.Tuning;
        if (TerrainSampler.Find(GetNode(WorldPath)) is not { } terrain) return;
        Board = new NoticeBoard();
        Board.Setup(this, Vec(t.FArr("orders.board_size_m")), Rgb(t.FArr("orders.board_color")), t.S("orders.board_model"));
        Put(Board, terrain, t.FArr("orders.board_position_xz"), t.F("orders.board_yaw_deg"));
        Crate = new DropCrate();
        Crate.Setup(this, Vec(t.FArr("orders.drop_size_m")), Rgb(t.FArr("orders.drop_color")), t.S("orders.drop_model"));
        Put(Crate, terrain, t.FArr("orders.drop_position_xz"), t.F("orders.drop_yaw_deg"));
    }

    private void Put(Node3D node, TerrainSampler terrain, float[] xz, float yawDeg)
    {
        node.Position = new Vector3(xz[0], terrain.HeightAt(xz[0], xz[1]), xz[1]);
        node.Rotation = new Vector3(0, Mathf.DegToRad(yawDeg), 0);
        AddChild(node);
    }

    private static Vector3 Vec(float[] v) => new(v[0], v[1], v[2]);
    private static Color Rgb(float[] v) => new(v[0], v[1], v[2]);

    // ------------------------------------------------------------------ Reine Regeln (im Selbsttest geprueft)

    /// <summary>
    /// Katalog in fester Reihenfolge: tragbare Werkzeuge mit Preis, dann Verbrauchsgueter, die etwas Bekanntes
    /// liefern (<c>gives</c>), dann Musterbuecher und Sets (<c>unlocks</c>: Moebel und Bauteile fuers Baumenue). Farbmuster
    /// (<c>unlocks_palette</c>) folgen mit dem Farbsystem.
    /// Werkzeuge ohne Preis stehen nicht im Katalog: Startwerkzeuge und die Belohnungen aus Auftraegen (Axt, Spitzhacke).
    /// </summary>
    public static IReadOnlyList<Entry> Catalog(GameDb db)
    {
        var none = new Dictionary<string, int>();
        var tools = db.Equipment.Tools
            .Where(t => t.Price is not null && ToolService.IsCarried(db, t.Id))
            .Select(t => new Entry(t.Id, t.Price!.Value, t.MinRank ?? 0, true, none));
        var goods = db.Equipment.ConsumablesCatalog
            .Where(c => c.Gives is { Count: > 0 } g && g.All(kv => kv.Value > 0 && Inventory.IsKnown(db, kv.Key)))
            .Select(c => new Entry(c.Id, c.Price, c.MinRank ?? 0, false, c.Gives!));
        var books = db.Equipment.ConsumablesCatalog
            .Where(c => c.Gives is not { Count: > 0 } && c.Unlocks is { Length: > 0 } u && u.All(id => db.PartById.ContainsKey(id) || db.FurnitureById.ContainsKey(id)))
            .Select(c => new Entry(c.Id, c.Price, c.MinRank ?? 0, false, none, c.Unlocks!));
        var colors = db.Equipment.ConsumablesCatalog
            .Where(c => c.UnlocksPalette is { } set && Build.PaintRules.Colors(db).Any(p => p.Set == set))
            .Select(c => new Entry(c.Id, c.Price, c.MinRank ?? 0, false, none, System.Array.Empty<string>())); // Farbmuster
        return tools.Concat(goods).Concat(books).Concat(colors).ToList();
    }

    public static Entry? Find(IReadOnlyList<Entry> catalog, string id) => catalog.FirstOrDefault(e => e.Id == id);

    /// <summary>Zeilen, die die Liste zeigt: alles bis <paramref name="previewRanks"/> Raenge ueber dem eigenen.</summary>
    public static bool Listed(Entry entry, int rank, int previewRanks) => entry.MinRank <= rank + previewRanks;

    /// <summary>
    /// Darf bestellt werden? Reihenfolge der Gruende: schon vorhanden, schon bestellt (beides nur Werkzeuge und
    /// Musterbuecher), Rang, Warteliste voll, zu teuer.
    /// </summary>
    public static Block Check(Entry entry, int rank, int credits, bool owned, bool ordered, int pending, int maxPending)
    {
        if (entry.Once && owned) return Block.Owned;
        if (entry.Once && ordered) return Block.Ordered;
        if (entry.MinRank > rank) return Block.Rank;
        if (pending >= maxPending) return Block.Full;
        return credits < entry.Price ? Block.Credits : Block.None;
    }

    /// <summary>Textschluessel fuer die Ablehnung an den Spieler.</summary>
    public static string BlockKey(Block block) => block switch
    {
        Block.Rank => "HUD_ORDER_RANK",
        Block.Credits => "ORDER_BLOCK_CREDITS",
        Block.Owned => "ORDER_BLOCK_OWNED",
        Block.Ordered => "ORDER_BLOCK_ORDERED",
        Block.Full => "ORDER_BLOCK_FULL",
        _ => "",
    };

    /// <summary>Liste <c>rod,scrap_bundle</c> (Startargumente).</summary>
    public static IEnumerable<string> ParseIds(string list) =>
        list.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);

    /// <summary>Packt Bestellungen in die Kiste: Werkzeuge einzeln (mit Besteller), Verbrauchsgueter als loses Material. Unbekanntes faellt weg.</summary>
    public static void Unpack(IReadOnlyList<Entry> catalog, IEnumerable<Order> orders, List<Order> tools, Dictionary<string, int> goods)
    {
        foreach (var order in orders)
        {
            if (Find(catalog, order.Id) is not { } entry) continue;
            if (entry.IsTool) tools.Add(order);
            else foreach (var (id, count) in entry.Gives) goods[id] = goods.GetValueOrDefault(id) + count;
        }
    }

    public static string Describe(IEnumerable<Order> pending, IEnumerable<Order> tools, IReadOnlyDictionary<string, int> goods)
    {
        var waiting = string.Join(",", pending.Select(o => o.Id));
        var crate = string.Join(",", tools.Select(o => o.Id).Concat(goods.OrderBy(kv => kv.Key).Select(kv => $"{kv.Key}={kv.Value}")));
        return $"{(waiting.Length == 0 ? "-" : waiting)}/{(crate.Length == 0 ? "-" : crate)}";
    }

    // ------------------------------------------------------------------ Liste am Brett (lokaler Spieler)

    private PlayerController? LocalPlayer => _players.GetNodeOrNull<PlayerController>(Multiplayer.GetUniqueId().ToString());

    private string LocalName => NetSession.Instance.Players.TryGetValue(Multiplayer.GetUniqueId(), out var name) ? name : "";

    private bool HasOrdered(string buyer, string id) =>
        buyer.Length > 0 && (_pending.Any(o => o.Id == id && o.Buyer == buyer) || _dropTools.Any(o => o.Id == id && o.Buyer == buyer));

    /// <summary>Musterbuecher gehoeren der Gruppe: schon geliefert bzw. von irgendwem bestellt.</summary>
    private bool GroupOwns(Entry entry) => entry.Unlocks is not null && Build.BuildCatalog.Has(entry.Id);
    private bool GroupOrdered(Entry entry) => entry.Unlocks is not null && _pending.Any(o => o.Id == entry.Id);

    /// <summary>Zeilen der Liste fuer den lokalen Spieler, mit dem Grund, falls gesperrt.</summary>
    public IReadOnlyList<(Entry Entry, Block Block)> Rows()
    {
        var t = GameData.Tuning;
        var rank = _economy.Rank.Rank;
        var name = LocalName;
        var mine = ToolService.Current?.Local;
        return _catalog.Where(e => Listed(e, rank, t.I("orders.preview_ranks")))
            .Select(e => (e, Check(e, rank, _economy.Credits, mine?.Contains(e.Id) == true || GroupOwns(e), HasOrdered(name, e.Id) || GroupOrdered(e), _pending.Count, t.I("orders.max_pending"))))
            .ToList();
    }

    public void OpenMenu()
    {
        if (MenuOpen || Build.CraftService.Current?.MenuOpen == true) return; // immer nur eine Liste offen
        MenuOpen = true;
        Cursor = 0;
        Changed?.Invoke();
    }

    public void CloseMenu()
    {
        if (!MenuOpen) return;
        MenuOpen = false;
        Changed?.Invoke();
    }

    private void MoveCursor(int dir)
    {
        var rows = Rows().Count;
        if (rows == 0) return;
        Cursor = Mathf.PosMod(Cursor + dir, rows);
        Changed?.Invoke();
    }

    /// <summary>Zeile der offenen Liste bestellen. Gesperrte Zeilen sagen nur, warum nicht.</summary>
    private void OrderRow(int row)
    {
        var rows = Rows();
        if (row < 0 || row >= rows.Count) return;
        Cursor = row;
        Changed?.Invoke();
        var (entry, block) = rows[row];
        if (block != Block.None) _inventory.ShowLocal(Tr(BlockKey(block)));
        else RequestOrder(entry.Id);
    }

    /// <summary>Solange die Liste offen ist, gehoeren Pause, Zifferntasten, Mausrad und die Interaktionstaste ihr.</summary>
    public override void _Input(InputEvent e)
    {
        if (!MenuOpen) return;
        if (e.IsActionPressed(InputSetup.Pause)) CloseMenu();
        else if (e.IsActionPressed(InputSetup.ToolNext)) MoveCursor(1);
        else if (e.IsActionPressed(InputSetup.ToolPrev)) MoveCursor(-1);
        else if (e.IsActionPressed(InputSetup.Interact)) OrderRow(Cursor);
        else
        {
            var slot = Enumerable.Range(0, InputSetup.HotbarKeys).FirstOrDefault(i => e.IsActionPressed(InputSetup.Hotbar(i)), -1);
            if (slot < 0) return;
            OrderRow(slot);
        }
        GetViewport().SetInputAsHandled();
    }

    public override void _Process(double delta)
    {
        if (!MenuOpen) return;
        // Weggehen oder Einschlafen schliesst die Liste.
        if (Board is null || LocalPlayer is not { } me || SleepService.Current?.LocalSleeping == true ||
            Flat(me.GlobalPosition, Board.GlobalPosition) > GameData.Tuning.F("orders.menu_radius_m"))
        {
            CloseMenu();
            return;
        }
        // Test-Bot: --bot-order=axe bestellt genau dieses Teil, sobald die Liste offen ist.
        // Er fragt alle 2 s erneut (als Client kann die erste Anfrage zu frueh kommen); der Host lehnt Doppeltes ab.
        if (!CmdArgs.Has("bot-order")) return;
        _botRetry -= (float)delta;
        if (_botRetry > 0f) return;
        _botRetry = 2f;
        RequestOrder(CmdArgs.Get("bot-order"));
    }

    private static float Flat(Vector3 a, Vector3 b) => new Vector2(a.X - b.X, a.Z - b.Z).Length();

    private void OnOutsideChanged()
    {
        if (MenuOpen) Changed?.Invoke();
    }

    // ------------------------------------------------------------------ Bestellen

    /// <summary>Lokaler Spieler bestellt: direkt pruefen (Host) oder beim Host anfragen (Client).</summary>
    public void RequestOrder(string id)
    {
        if (NetSession.Instance.IsHost) PlaceOrder(Multiplayer.GetUniqueId(), id);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.OrderRequest, id);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void OrderRequest(string id)
    {
        if (NetSession.Instance.IsHost) PlaceOrder(Multiplayer.GetRemoteSenderId(), id);
    }

    private bool InRange(PlayerController player, Vector3 aim, float reach)
    {
        var t = GameData.Tuning;
        return player.EyePosition.DistanceTo(aim) <= t.F("interact.range_m") + t.F("interact.host_range_slack_m") + reach;
    }

    private void PlaceOrder(long peer, string id)
    {
        if (Board is null || _players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;
        if (!NetSession.Instance.Players.TryGetValue(peer, out var buyer) || Find(_catalog, id) is not { } entry) return;
        if (!InRange(player, Board.AimPoint, Board.Reach))
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }
        var owned = ToolService.Current?.Owns(peer, id) == true || GroupOwns(entry);
        var block = Check(entry, _economy.Rank.Rank, _economy.Credits, owned, HasOrdered(buyer, id) || GroupOrdered(entry), _pending.Count, GameData.Tuning.I("orders.max_pending"));
        if (block == Block.None && !_economy.TrySpend(entry.Price)) block = Block.Credits;
        if (block != Block.None)
        {
            _inventory.Tell(peer, BlockKey(block));
            return;
        }
        _pending.Add(new Order(id, buyer));
        GD.Print($"[Bestellung] Peer {peer} bestellt {id} fuer {entry.Price} CR");
        Publish();
        _inventory.Tell(peer, "HUD_ORDER_PLACED");
    }

    // ------------------------------------------------------------------ Host: Lieferung beim Tageswechsel

    /// <summary>Ein Spielstand wird geladen, <see cref="Restore"/> kommt noch: bis dahin sind Tageswechsel keine echten.</summary>
    private bool LoadPending => Save.SaveService.Loaded is not null && !_restored;

    private void OnDayChanged(int day)
    {
        if (!NetSession.Instance.IsHost || LoadPending) return;
        // Sitzungsstart meldet den ersten Tag: nur merken, nichts liefern.
        if (_day != 0 && day > _day) Deliver(day);
        _day = day;
    }

    private void Deliver(int day)
    {
        if (_pending.Count == 0) return;
        GD.Print($"[Lieferung] Tag {day}: {string.Join(",", _pending.Select(o => o.Id))}");
        Unpack(_catalog, _pending, _dropTools, _dropGoods);
        // Musterbuecher und Sets liegen nicht in der Kiste: Sie gelten mit der Lieferung und oeffnen ihre Teile im Baumenue.
        foreach (var order in _pending.Where(o => Find(_catalog, o.Id) is { Unlocks: not null }).ToList())
            Build.UnlockService.Current?.GrantCatalog(order.Id);
        var boxed = _pending.Any(o => Find(_catalog, o.Id) is { Unlocks: null });
        _pending.Clear();
        Publish();
        if (!boxed) return; // nur Musterbuecher: die Einblendung vom Freischalten sagt es, die Kiste bleibt leer
        Arrived();
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Arrived);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Arrived() => _inventory.ShowLocal(Tr("HUD_DELIVERY_ARRIVED"));

    // ------------------------------------------------------------------ Kiste oeffnen

    /// <summary>Lokaler Spieler oeffnet die Abwurfkiste.</summary>
    public void RequestOpen()
    {
        if (NetSession.Instance.IsHost) Open(Multiplayer.GetUniqueId());
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.OpenRequest);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void OpenRequest()
    {
        if (NetSession.Instance.IsHost) Open(Multiplayer.GetRemoteSenderId());
    }

    /// <summary>Peer des Bestellers, wenn er gerade da ist.</summary>
    private static long? PeerOf(string buyer)
    {
        if (buyer.Length == 0) return null;
        foreach (var (peer, name) in NetSession.Instance.Players)
            if (name == buyer) return peer;
        return null;
    }

    private void Open(long peer)
    {
        if (Crate is null || !CrateFilled || _players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;
        if (!InRange(player, Crate.AimPoint, Crate.Reach))
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }

        var got = new List<string>();
        var refunded = false;
        // Werkzeuge: an den Besteller, wenn er da ist, sonst an den, der oeffnet. Kann es keiner brauchen, gibt es das Geld zurueck.
        foreach (var order in _dropTools)
        {
            var target = PeerOf(order.Buyer) ?? peer;
            var tools = ToolService.Current;
            if (tools is not null && (tools.Grant(target, order.Id) || (target != peer && tools.Grant(peer, order.Id))))
            {
                got.Add(order.Id);
                continue;
            }
            var price = Find(_catalog, order.Id)?.Price ?? 0;
            _economy.Add(0, price);
            refunded = true;
            got.Add($"{order.Id}:zurueck={price}");
        }
        _dropTools.Clear();

        // Material: erst in den Rucksack, der Rest ins Lager; was nirgends passt, bleibt in der Kiste.
        foreach (var (id, count) in _dropGoods.OrderBy(kv => kv.Key).ToList())
        {
            var bag = _inventory.Give(peer, id, count);
            var store = count > bag ? Stockpile.Current?.Give(id, count - bag) ?? 0 : 0;
            var left = count - bag - store;
            if (left > 0) _dropGoods[id] = left;
            else _dropGoods.Remove(id);
            got.Add($"{id}={bag}+{store}");
        }

        GD.Print($"[Lieferung] Peer {peer} oeffnet: {string.Join(",", got)}{(_dropGoods.Count > 0 ? $", Rest {Stockpile.Describe(_dropGoods)}" : "")}");
        Publish();
        _inventory.Tell(peer, _dropGoods.Count > 0 ? "HUD_DROP_REST" : refunded ? "HUD_DROP_REFUND" : "HUD_DROP_OPENED");
    }

    // ------------------------------------------------------------------ Stand verteilen

    private void Publish()
    {
        Crate?.SetActive(CrateFilled);
        Changed?.Invoke();
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.Apply, StateArgs());
    }

    private Variant[] StateArgs()
    {
        var goods = new Godot.Collections.Dictionary();
        foreach (var (id, count) in _dropGoods) goods[id] = count;
        return new Variant[]
        {
            _pending.Select(o => o.Id).ToArray(), _pending.Select(o => o.Buyer).ToArray(),
            _dropTools.Select(o => o.Id).ToArray(), _dropTools.Select(o => o.Buyer).ToArray(), goods,
        };
    }

    /// <summary>Vollstaendiger Stand; jeder Peer ersetzt seine Kopie.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Apply(string[] pendingIds, string[] pendingBuyers, string[] toolIds, string[] toolBuyers, Godot.Collections.Dictionary goods)
    {
        _pending.Clear();
        _pending.AddRange(pendingIds.Zip(pendingBuyers, (id, buyer) => new Order(id, buyer)).Where(o => Find(_catalog, o.Id) is not null));
        _dropTools.Clear();
        _dropTools.AddRange(toolIds.Zip(toolBuyers, (id, buyer) => new Order(id, buyer)).Where(o => ToolService.IsCarried(GameData.Db, o.Id)));
        _dropGoods.Clear();
        foreach (var (id, count) in goods)
            if (Inventory.IsKnown(GameData.Db, id.AsString()) && count.AsInt32() > 0) _dropGoods[id.AsString()] = count.AsInt32();
        Crate?.SetActive(CrateFilled);
        Changed?.Invoke();
    }

    /// <summary>Wer spaeter beitritt, bekommt Warteliste und Kiste.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.Apply, StateArgs());
    }

    // ------------------------------------------------------------------ Spielstand

    /// <summary>Host: Warteliste und ungeoeffnete Kiste fuer den Spielstand.</summary>
    public Save.OrdersSave Snapshot() => new()
    {
        Pending = _pending.Select(o => new Save.OrderSave { Id = o.Id, Buyer = o.Buyer }).ToList(),
        DropTools = _dropTools.Select(o => new Save.OrderSave { Id = o.Id, Buyer = o.Buyer }).ToList(),
        DropGoods = new Dictionary<string, int>(_dropGoods),
    };

    /// <summary>Host: Stand aus einem Spielstand uebernehmen (nach der Zeit). Unbekanntes faellt weg; geliefert wird erst beim naechsten echten Tageswechsel.</summary>
    public void Restore(Save.OrdersSave save)
    {
        if (!NetSession.Instance.IsHost) return;
        _restored = true;
        _day = TimeService.Instance.Day;
        _pending.Clear();
        _pending.AddRange(save.Pending.Where(o => Find(_catalog, o.Id) is not null).Select(o => new Order(o.Id, o.Buyer)));
        _dropTools.Clear();
        _dropTools.AddRange(save.DropTools.Where(o => ToolService.IsCarried(GameData.Db, o.Id)).Select(o => new Order(o.Id, o.Buyer)));
        _dropGoods.Clear();
        foreach (var (id, count) in save.DropGoods)
            if (Inventory.IsKnown(GameData.Db, id) && count > 0) _dropGoods[id] = count;
        Publish();
    }

    /// <summary>Testausgabe: <c>wartend/geliefert</c>, je eine Liste oder <c>-</c>.</summary>
    public string Describe() => Describe(_pending, _dropTools, _dropGoods);
}
