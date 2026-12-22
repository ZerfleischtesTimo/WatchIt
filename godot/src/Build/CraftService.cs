using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Werkplatz am Turm (GDD Kap. 05, Paket 2 in docs/plan_kernloop.md): feste Stationen aus <c>tuning.craft</c>, bis das freie
/// Bausystem steht. Die erste ist der Saegebock (Felder direkt in <c>craft</c>), weitere stehen in <c>craft.stations</c>
/// (Werkbank). Jede muss zuerst fuer die Kosten ihres Moebels (<c>furniture.json</c>) aufgestellt werden; danach laufen dort
/// die Rezepte aus <c>materials.crafting</c>, deren Station das Moebel ist. Eine Station mit einem Rezept stellt es beim
/// Halten der Interaktionstaste her (Saegebock); eine mit mehreren oeffnet eine Liste (HUD), die Auswahl stellt sofort her.
/// Host-autoritativ: Clients fragen an, der Host prueft Reichweite, nimmt die Zutaten erst aus dem Rucksack, dann aus dem
/// Lager (<see cref="Stockpile.TakeCombined"/>) und gibt Material in den Rucksack, sonst ins Lager; Werkzeuge
/// (Rezept mit <c>tool</c>) gehen ueber <see cref="ToolService.Grant"/> an den Hersteller. «Aufgestellt» geht an alle und an Nachzuegler.
/// <b>Kochstelle:</b> Das Lagerfeuer (<c>tuning.cook</c>, Lage <c>camp.fire_position_xz</c>) ist eine weitere Station, die immer steht
/// (keine Kosten, kein Hinweis, nicht im Spielstand). Ihre Rezepte stehen nicht in <c>materials.crafting</c>, sondern folgen aus der
/// Nahrung (<see cref="CookRecipes"/>: <c>cook_to</c> und <c>recipe</c>). Log <c>[Kochen]</c> statt <c>[Werkplatz]</c>.
    /// Gekocht wird nicht sofort, sondern ueber die Kochzeit (<c>CraftService.Cooking.cs</c>).
/// <b>Stand 21.12.2026:</b> <c>craft.stations_enabled = false</c>. Saegebock und Werkbank stehen nicht mehr in der Welt, ihre Rezepte
/// stellt man im Baumenue her (<see cref="BuildService"/>, <c>BuildService.Make.cs</c>). Dieser Dienst fuehrt dann nur noch die
/// Kochstelle; der Stationscode bleibt fuer den Schalter und alte Spielstaende. Er haengt auch den <see cref="BuildService"/>
/// als Kind <c>Build</c> ein (<c>Game.tscn</c> bleibt unveraendert).
/// </summary>
public partial class CraftService : Node3D
{
    public static CraftService? Current { get; private set; }

    /// <summary>Warum eine Zeile der Liste gesperrt ist.</summary>
    public enum Block { None, Missing, NoRoom, Owned }

    /// <summary>Eine feste Station: Daten, Zustand und ihre zwei Koerper in der Welt.</summary>
    public sealed class Bench
    {
        public required int Index { get; init; }
        /// <summary>Moebel-Id der Station.</summary>
        public required string Id { get; init; }
        /// <summary>Tuning-Pfad der Station (<c>craft</c> oder <c>craft.stations.N</c>).</summary>
        public required string Prefix { get; init; }
        public required IReadOnlyDictionary<string, int> SetupCost { get; init; }
        public required IReadOnlyList<CraftingDef> Recipes { get; init; }
        public bool Built { get; internal set; }
        /// <summary>Steht immer und kostet nichts (Kochstelle am Lagerfeuer): kein Hinweis, nicht im Spielstand, nicht in der Testausgabe.</summary>
        public bool Always { get; init; }
        /// <summary>Hinweis «aufstellen» (Latten-Buendel), solange nicht aufgestellt.</summary>
        public CraftStation? Marker { get; internal set; }
        /// <summary>Die Station selbst, sobald aufgestellt.</summary>
        public CraftStation? Station { get; internal set; }
        /// <summary>Mehr als ein Rezept: die Interaktionstaste oeffnet eine Liste.</summary>
        public bool HasMenu => Recipes.Count > 1;
        /// <summary>Was gerade bedienbar ist (Zielpunkt fuer den Test-Bot).</summary>
        public Vector3? BotAim => (Built ? Station : Marker)?.AimPoint;
    }

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath StoragePath = "../Storage";

    /// <summary>Aufgestellt, Liste oder Auswahl haben sich geaendert.</summary>
    public event Action? Changed;
    /// <summary>Host: Ein Rezept wurde einmal hergestellt (Rezept-Id). Fuer Auftraege.</summary>
    public event Action<string>? Crafted;

    private readonly List<Bench> _benches = new();
    private InventoryService _inventory = null!;
    private Stockpile _storage = null!;
    private Node _players = null!;
    private Bench? _menu;
    private int _menuSite; // gesetzter Ofen, an dem die Kochliste offen ist (0 = die feste Station)
    private float _botRetry;

    /// <summary>Alle festen Stationen, der Saegebock zuerst.</summary>
    public IReadOnlyList<Bench> Stations => _benches;

    // Die erste aufzustellende Station (Saegebock) unter den alten Namen. Ohne feste Stationen (craft.stations_enabled = false) gibt es keine.
    private Bench? First => _benches.FirstOrDefault(b => !b.Always);
    /// <summary>Der Saegebock ist aufgestellt.</summary>
    public bool Built => First?.Built == true;
    /// <summary>Moebel-Id der ersten Station (<c>craft.station_furniture</c>).</summary>
    public string StationId => First?.Id ?? "";
    /// <summary>Das Rezept des Saegebocks (null = keine festen Stationen oder Datenfehler).</summary>
    public CraftingDef? Recipe => First?.Recipes.FirstOrDefault();
    public IReadOnlyDictionary<string, int> SetupCost => First?.SetupCost ?? new Dictionary<string, int>();
    public CraftStation? Marker => First?.Marker;
    public CraftStation? Station => First?.Station;
    /// <summary>Zielpunkt fuer den Test-Bot am Saegebock (<c>--bot-saw</c>); ohne feste Stationen null (der Bot stellt dann ueber das Baumenue her).</summary>
    public Vector3? BotAim => First?.BotAim;

    /// <summary>Der lokale Spieler hat die Liste einer Station offen (Zifferntasten und Mausrad gehoeren dann der Liste).</summary>
    public bool MenuOpen => _menu is not null;
    /// <summary>Station der offenen Liste.</summary>
    public Bench? MenuBench => _menu;
    /// <summary>Markierte Zeile der offenen Liste.</summary>
    public int Cursor { get; private set; }

    /// <summary>Knotenname des Bausystems unter diesem Dienst (Netzpfad <c>Craft/Build</c>, auf allen Peers gleich).</summary>
    public const string BuildNodeName = "Build";

    public override void _EnterTree()
    {
        Current = this;
        // Das freie Bausystem haengt hier mit ein: so ist es vor dem _Ready aller Dienste da (Auftraege, Spielstand) und Game.tscn bleibt, wie sie ist.
        if (GetNodeOrNull(BuildNodeName) is null) AddChild(new BuildService { Name = BuildNodeName });
        // Ebenso das Freischalten (Netzpfad Craft/Unlocks): Bestellungen und Spielstand finden es in ihrem _Ready vor.
        if (GetNodeOrNull(UnlockService.NodeName) is null) AddChild(new UnlockService { Name = UnlockService.NodeName });
    }

    /// <summary>Stehen Saegebock und Werkbank als feste Stationen in der Welt? (<c>craft.stations_enabled</c>, fehlt = ja)</summary>
    public static bool StationsEnabled(Tuning t) => !t.Has("craft.stations_enabled") || t.B("craft.stations_enabled");

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _storage = GetNode<Stockpile>(StoragePath);
        _players = GetNode(PlayersPath);
        var db = GameData.Db;
        foreach (var (prefix, id) in StationsEnabled(GameData.Tuning) ? StationDefs(GameData.Tuning) : Array.Empty<(string, string)>())
            _benches.Add(new Bench { Index = _benches.Count, Id = id, Prefix = prefix, SetupCost = db.FurnitureById[id].Cost, Recipes = RecipesFor(db, id) });
        // Kochstelle am Lagerfeuer: immer da, Rezepte aus der Nahrung. Hinten angefuegt, damit die Netz-Kennungen der anderen bleiben.
        _benches.Add(new Bench
        {
            Index = _benches.Count, Id = GameData.Tuning.S("cook.station"), Prefix = "cook", SetupCost = new Dictionary<string, int>(),
            Recipes = CookRecipes(db, GameData.Tuning), Always = true, Built = true,
        });
        Place();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        _inventory.Changed += OnOutsideChanged;
        _storage.Changed += OnOutsideChanged;
        if (ToolService.Current is { } tools) tools.Changed += OnOutsideChanged;

        // Test: --sawhorse / --workbench startet mit dieser Station aufgestellt
        if (!NetSession.Instance.IsHost || !OS.IsDebugBuild()) return;
        foreach (var bench in _benches.Where(b => CmdArgs.Has(b.Id)))
        {
            Publish(bench.Index, true);
            GD.Print($"[Werkplatz] Stand gesetzt: {bench.Id} aufgestellt");
        }
        ApplyCookArgs(); // --cook-ready / --cook-busy (CraftService.Cooking.cs)
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        _inventory.Changed -= OnOutsideChanged;
        _storage.Changed -= OnOutsideChanged;
        if (ToolService.Current is { } tools) tools.Changed -= OnOutsideChanged;
        if (Current == this) Current = null;
    }

    private void Place()
    {
        var t = GameData.Tuning;
        if (TerrainSampler.Find(GetNode(WorldPath)) is not { } terrain) return;
        foreach (var bench in _benches)
        {
            if (bench.Always)
            {
                // Kochstelle: nur ein Interaktions-Quader ueber dem Lagerfeuer, das Camp.cs zeichnet. Steht nicht im Weg.
                var fire = t.FArr("camp.fire_position_xz");
                bench.Station = new CraftStation();
                bench.Station.Setup(this, bench, marker: false, Vec(t.FArr("cook.size_m")), default, "", solid: false);
                bench.Station.Position = new Vector3(fire[0], terrain.HeightAt(fire[0], fire[1]), fire[1]);
                AddChild(bench.Station);
                bench.Station.SetActive(true);
                continue;
            }
            var p = bench.Prefix;
            var xz = t.FArr($"{p}.position_xz");
            var at = new Vector3(xz[0], terrain.HeightAt(xz[0], xz[1]), xz[1]);
            var yaw = new Vector3(0, Mathf.DegToRad(t.F($"{p}.yaw_deg")), 0);

            bench.Marker = new CraftStation();
            bench.Marker.Setup(this, bench, marker: true, Vec(t.FArr($"{p}.marker_size_m")), Rgb(t.FArr($"{p}.marker_color")), t.S($"{p}.marker_model"));
            bench.Station = new CraftStation();
            bench.Station.Setup(this, bench, marker: false, Vec(t.FArr($"{p}.size_m")), Rgb(t.FArr($"{p}.color")), t.S($"{p}.model"));
            foreach (var body in new[] { bench.Marker, bench.Station })
            {
                body.Position = at;
                body.Rotation = yaw;
                AddChild(body);
            }
            bench.Marker.SetActive(true);
            bench.Station.SetActive(false);
        }
    }

    private static Vector3 Vec(float[] v) => new(v[0], v[1], v[2]);
    private static Color Rgb(float[] c) => new(c[0], c[1], c[2]);

    // ------------------------------------------------------------------ Reine Regeln (im Selbsttest geprueft)

    /// <summary>Stationen aus <c>tuning.craft</c>: Tuning-Pfad und Moebel-Id, der Saegebock zuerst, dann <c>craft.stations</c>.</summary>
    public static IReadOnlyList<(string Prefix, string Id)> StationDefs(Tuning t)
    {
        var list = new List<(string, string)> { ("craft", t.S("craft.station_furniture")) };
        if (!t.Has("craft.stations")) return list;
        for (var i = 0; i < t.Count("craft.stations"); i++)
            list.Add(($"craft.stations.{i}", t.S($"craft.stations.{i}.furniture")));
        return list;
    }

    /// <summary>Erstes Rezept aus <c>materials.crafting</c>, das an dieser Station laeuft.</summary>
    public static CraftingDef? RecipeFor(GameDb db, string station) => db.Materials.Crafting.FirstOrDefault(r => r.Station == station);

    /// <summary>Alle Rezepte einer Station in der Reihenfolge der Liste: erst die Werkzeuge, dann Material, je wie in den Daten.</summary>
    public static IReadOnlyList<CraftingDef> RecipesFor(GameDb db, string station) =>
        db.Materials.Crafting.Where(r => r.Station == station).OrderBy(r => r.Tool is null).ToList();

    /// <summary>Kennung des Kochrezepts zu einer Nahrung: bei <c>recipe</c> das Ergebnis, bei <c>cook_to</c> ohne Rezept das Rohe.</summary>
    public static string CookId(string food) => "cook_" + food;

    /// <summary>
    /// Rezepte der Kochstelle, aus <c>materials.food</c> abgeleitet (Reihenfolge der Daten): Nahrung mit <c>recipe</c> = diese Zutaten
    /// ergeben 1 Stueck; Rohes mit <c>cook_to</c>, dessen Ziel kein eigenes <c>recipe</c> hat = 1 zu 1. Was ein <c>unlock</c> traegt
    /// (Tonband), bleibt weg, bis es Freischaltungen gibt. Station <c>cook.station</c>, Dauer <c>cook.time_s</c>.
    /// </summary>
    public static IReadOnlyList<CraftingDef> CookRecipes(GameDb db, Tuning t)
    {
        var (station, time) = (t.S("cook.station"), t.F("cook.time_s"));
        var food = db.Materials.Food;
        var list = new List<CraftingDef>();
        foreach (var f in food)
        {
            if (f.Recipe is { Count: > 0 } recipe && f.Unlock is null)
                list.Add(new CraftingDef { Id = CookId(f.Id), Station = station, Inputs = new(recipe), Outputs = new() { [f.Id] = 1 }, TimeS = time });
            if (f.CookTo is { Length: > 0 } to && food.FirstOrDefault(x => x.Id == to) is { Recipe: null or { Count: 0 }, Unlock: null })
                list.Add(new CraftingDef { Id = CookId(f.Id), Station = station, Inputs = new() { [f.Id] = 1 }, Outputs = new() { [to] = 1 }, TimeS = time });
        }
        return list;
    }

    /// <summary>Werkzeuge, die es als Rezept gibt (und darum nicht mehr im Bestellkatalog stehen).</summary>
    public static IEnumerable<string> CraftableTools(GameDb db) =>
        db.Materials.Crafting.Where(r => r.Tool is not null).Select(r => r.Tool!);

    /// <summary>
    /// Spielt ein Rezept auf Kopien durch: Zutaten erst aus dem Rucksack, dann aus dem Lager (wenn <paramref name="pull"/>),
    /// Ergebnis in den Rucksack, sonst ins Lager. Rueckgabe = Textschluessel des Hindernisses, leer = geht.
    /// </summary>
    public static string Problem(GameDb db, CraftingDef recipe, Inventory bag, float capacity,
        IReadOnlyDictionary<string, int> stock, int slots, bool pull)
    {
        var split = Stockpile.Split(recipe.Inputs, bag.Count, id => pull ? stock.GetValueOrDefault(id) : 0);
        if (split is null) return "HUD_REPAIR_MISSING";
        var simBag = new Inventory();
        simBag.Replace(bag.Items);
        foreach (var (id, count) in split.Value.FromBag) simBag.Remove(id, count);
        var simStock = stock.ToDictionary(kv => kv.Key, kv => kv.Value);
        foreach (var (id, count) in split.Value.FromStock)
        {
            if (simStock[id] > count) simStock[id] -= count;
            else simStock.Remove(id);
        }
        foreach (var (id, count) in recipe.Outputs)
        {
            var rest = count - simBag.Add(db, id, count, capacity);
            if (rest > 0 && pull) rest -= Stockpile.AddTo(db, simStock, slots, id, rest);
            if (rest > 0) return "HUD_CRAFT_NO_ROOM";
        }
        return "";
    }

    /// <summary>
    /// Darf hergestellt werden? Ein Werkzeug, das der Hersteller schon hat (<paramref name="owned"/>), gibt es kein zweites Mal;
    /// sonst gilt <see cref="Problem"/> (Material fehlt, kein Platz fuers Ergebnis).
    /// </summary>
    public static Block Check(GameDb db, CraftingDef recipe, Inventory bag, float capacity,
        IReadOnlyDictionary<string, int> stock, int slots, bool pull, bool owned)
    {
        if (recipe.Tool is not null && owned) return Block.Owned;
        return Problem(db, recipe, bag, capacity, stock, slots, pull) switch
        {
            "" => Block.None,
            "HUD_CRAFT_NO_ROOM" => Block.NoRoom,
            _ => Block.Missing,
        };
    }

    /// <summary>Textschluessel fuer den Grund in der Liste und die Ablehnung an den Spieler.</summary>
    public static string BlockKey(Block block) => block switch
    {
        Block.Missing => "CRAFT_BLOCK_MISSING",
        Block.NoRoom => "CRAFT_BLOCK_ROOM",
        Block.Owned => "CRAFT_BLOCK_OWNED",
        _ => "",
    };

    /// <summary>Testausgabe: aufgestellte Stationen mit Komma, <c>-</c> wenn keine steht.</summary>
    public static string Describe(IEnumerable<(string Id, bool Built)> stations)
    {
        var built = string.Join(",", stations.Where(s => s.Built).Select(s => s.Id));
        return built.Length == 0 ? "-" : built;
    }

    // ------------------------------------------------------------------ Stationen

    public Bench? BenchById(string id) => _benches.FirstOrDefault(b => b.Id == id);

    public bool IsBuilt(string station) => BenchById(station)?.Built == true;

    /// <summary>Rezept einer Station dieses Dienstes (Werkplatz oder Kochstelle), null = unbekannt.</summary>
    public CraftingDef? FindRecipe(string id) => _benches.SelectMany(b => b.Recipes).FirstOrDefault(r => r.Id == id);

    /// <summary>Zielpunkt fuer den Test-Bot (<c>--bot-craft=&lt;rezept&gt;</c>): die Station dieses Rezepts.</summary>
    public Vector3? BotAimFor(string recipeId) =>
        FindRecipe(recipeId) is { } recipe ? BenchById(recipe.Station)?.BotAim : null;

    // ------------------------------------------------------------------ Liste an der Station (lokaler Spieler)

    private PlayerController? LocalPlayer => _players.GetNodeOrNull<PlayerController>(Multiplayer.GetUniqueId().ToString());

    /// <summary>Zeilen der offenen Liste fuer den lokalen Spieler, mit dem Grund, falls gesperrt.</summary>
    public IReadOnlyList<(CraftingDef Recipe, Block Block)> Rows()
    {
        if (_menu is not { } bench || MenuAnchor() is not { } at) return Array.Empty<(CraftingDef, Block)>();
        var db = GameData.Db;
        var pull = _storage.InPullRange(at);
        var mine = ToolService.Current?.Local;
        return bench.Recipes
            .Select(r => (r, Check(db, r, _inventory.Local, _inventory.Capacity, _storage.Stock, _storage.Slots, pull, r.Tool is { } tool && mine?.Contains(tool) == true)))
            .ToList();
    }

    /// <summary>Liste einer Station oeffnen. Es ist immer nur eine Liste offen (auch nicht neben dem Anschlagbrett).</summary>
    public void OpenMenu(int station)
    {
        if (MenuOpen || OrderService.Current?.MenuOpen == true) return;
        if (station < 0 || station >= _benches.Count || !_benches[station].Built) return;
        _menu = _benches[station];
        _menuSite = 0;
        Cursor = 0;
        Changed?.Invoke();
    }

    /// <summary>Ort der offenen Liste: die feste Station, bei der Kochliste am Ofen der Ofen. Null = gibt es nicht (mehr).</summary>
    private Vector3? MenuAnchor() =>
        _menu is null ? null : _menuSite != 0 ? CookSiteAt(_menuSite) : _menu.Built ? _menu.Station?.GlobalPosition : null;

    /// <summary>
    /// Kochliste an einem gesetzten Ofen: dieselben Rezepte wie am Lagerfeuer, aber unter dem Namen des Ofens (die Liste im HUD
    /// nimmt ihren Titel aus <see cref="Bench.Id"/>) und mit dem Ofen als Ort (<see cref="MenuAnchor"/>).
    /// </summary>
    private void OpenMenuAt(Bench cook, string furnitureId, int site)
    {
        if (MenuOpen || OrderService.Current?.MenuOpen == true) return;
        _menu = new Bench { Index = cook.Index, Id = furnitureId, Prefix = cook.Prefix, SetupCost = cook.SetupCost, Recipes = cook.Recipes, Always = true, Built = true };
        _menuSite = site;
        Cursor = 0;
        Changed?.Invoke();
    }

    public void CloseMenu()
    {
        if (!MenuOpen) return;
        _menu = null;
        _menuSite = 0;
        Changed?.Invoke();
    }

    private void MoveCursor(int dir)
    {
        var rows = Rows().Count;
        if (rows == 0) return;
        Cursor = Mathf.PosMod(Cursor + dir, rows);
        Changed?.Invoke();
    }

    /// <summary>Zeile der offenen Liste herstellen. Gesperrte Zeilen sagen nur, warum nicht.</summary>
    private void CraftRow(int row)
    {
        var rows = Rows();
        if (row < 0 || row >= rows.Count) return;
        Cursor = row;
        Changed?.Invoke();
        var (recipe, block) = rows[row];
        if (block != Block.None) _inventory.ShowLocal(Tr(BlockKey(block)));
        else RequestCraft(recipe.Id, _menuSite);
    }

    /// <summary>Solange die Liste offen ist, gehoeren Pause, Zifferntasten, Mausrad und die Interaktionstaste ihr.</summary>
    public override void _Input(InputEvent e)
    {
        if (!MenuOpen) return;
        if (e.IsActionPressed(InputSetup.Pause)) CloseMenu();
        else if (e.IsActionPressed(InputSetup.ToolNext)) MoveCursor(1);
        else if (e.IsActionPressed(InputSetup.ToolPrev)) MoveCursor(-1);
        else if (e.IsActionPressed(InputSetup.Interact)) CraftRow(Cursor);
        else
        {
            var slot = Enumerable.Range(0, InputSetup.HotbarKeys).FirstOrDefault(i => e.IsActionPressed(InputSetup.Hotbar(i)), -1);
            if (slot < 0) return;
            CraftRow(slot);
        }
        GetViewport().SetInputAsHandled();
    }

    public override void _Process(double delta)
    {
        TickCooking((float)delta);
        if (_menu is null) return;
        // Weggehen oder Einschlafen schliesst die Liste (auch wenn der Ofen abgebaut oder weggetragen wird).
        if (MenuAnchor() is not { } anchor || LocalPlayer is not { } me || SleepService.Current?.LocalSleeping == true ||
            (_menuSite != 0 ? me.GlobalPosition.DistanceTo(anchor) : Flat(me.GlobalPosition, anchor)) > GameData.Tuning.F("craft.menu_radius_m"))
        {
            CloseMenu();
            return;
        }
        // Test-Bot: --bot-craft=make_axe stellt genau dieses Rezept her, sobald die Liste offen ist.
        // Er fragt alle 2 s erneut: Als Client kann die erste Anfrage zu frueh kommen (der Host kennt die Lage noch nicht).
        if (!CmdArgs.Has("bot-craft")) return;
        _botRetry -= (float)delta;
        if (_botRetry > 0f) return;
        _botRetry = 2f;
        RequestCraft(CmdArgs.Get("bot-craft"), _menuSite);
    }

    private static float Flat(Vector3 a, Vector3 b) => new Vector2(a.X - b.X, a.Z - b.Z).Length();

    private void OnOutsideChanged()
    {
        if (MenuOpen) Changed?.Invoke();
    }

    // ------------------------------------------------------------------ Anfragen

    /// <summary>Lokaler Spieler will eine Station aufstellen (Index in <see cref="Stations"/>).</summary>
    public void RequestSetup(int station)
    {
        if (NetSession.Instance.IsHost) SetUp(Multiplayer.GetUniqueId(), station);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.SetupRequest, station);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void SetupRequest(int station)
    {
        if (NetSession.Instance.IsHost) SetUp(Multiplayer.GetRemoteSenderId(), station);
    }

    /// <summary>
    /// Lokaler Spieler will ein Rezept herstellen (Id aus <c>materials.crafting</c>); die Station ergibt sich aus dem Rezept.
    /// <paramref name="site"/> = gesetzter Ofen, an dem ein Kochrezept gekocht wird (0 = die feste Station bzw. das Lagerfeuer).
    /// </summary>
    public void RequestCraft(string recipe, int site = 0)
    {
        if (NetSession.Instance.IsHost) Craft(Multiplayer.GetUniqueId(), recipe, site);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.CraftRequest, recipe, site);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void CraftRequest(string recipe, int site)
    {
        if (NetSession.Instance.IsHost) Craft(Multiplayer.GetRemoteSenderId(), recipe, site);
    }

    /// <summary>Host: steht der Spieler am Werkplatz? Sonst Meldung an ihn.</summary>
    private bool InReach(long peer, CraftStation body)
    {
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return false;
        var t = GameData.Tuning;
        if (player.EyePosition.DistanceTo(body.AimPoint) <= t.F("interact.range_m") + t.F("interact.host_range_slack_m") + body.Reach) return true;
        _inventory.Tell(peer, "HUD_TOO_FAR");
        return false;
    }

    private void SetUp(long peer, int station)
    {
        if (station < 0 || station >= _benches.Count) return;
        var bench = _benches[station];
        if (bench.Built || bench.Marker is null || !InReach(peer, bench.Marker)) return; // schon aufgestellt: jemand war schneller
        if (!_storage.TakeCombined(peer, bench.SetupCost, bench.Marker.GlobalPosition))
        {
            _inventory.Tell(peer, "HUD_REPAIR_MISSING");
            return;
        }
        Publish(station, true);
        _inventory.Tell(peer, "HUD_CRAFT_BUILT");
        GD.Print($"[Werkplatz] Peer {peer} stellt {bench.Id} auf: {Stockpile.Describe(bench.SetupCost)}");
    }

    private void Craft(long peer, string recipeId, int site)
    {
        if (FindRecipe(recipeId) is not { } recipe) return;
        if (BenchById(recipe.Station) is not { Built: true } bench || !bench.Recipes.Contains(recipe)) return;
        if (bench.Always)
        {
            // Kochstelle (Lagerfeuer oder gesetzter Ofen): Das Ergebnis kommt erst nach der Kochzeit (CraftService.Cooking.cs).
            if (AtCookSite(peer, site) && CookSiteAt(site) is { } fire) StartCooking(peer, recipe, fire, site);
            return;
        }
        if (site != 0 || bench.Station is not { } body || !InReach(peer, body)) return;
        var at = body.GlobalPosition;
        var pull = _storage.InPullRange(at);
        var owned = recipe.Tool is { } wanted && ToolService.Current?.Owns(peer, wanted) != false; // ohne Werkzeugdienst kein Werkzeug
        var block = Check(GameData.Db, recipe, _inventory.Of(peer), _inventory.Capacity, _storage.Stock, _storage.Slots, pull, owned);
        if (block != Block.None || !_storage.TakeCombined(peer, recipe.Inputs, at))
        {
            _inventory.Tell(peer, block switch { Block.Owned => BlockKey(block), Block.NoRoom => "HUD_CRAFT_NO_ROOM", _ => "HUD_REPAIR_MISSING" });
            return;
        }
        if (recipe.Tool is { } tool)
        {
            // Der Werkzeugdienst meldet dem Hersteller selbst «Neues Werkzeug».
            ToolService.Current?.Grant(peer, tool);
            GD.Print($"[Werkplatz] Peer {peer} stellt her: {tool} ({Stockpile.Describe(recipe.Inputs)})");
            Crafted?.Invoke(recipe.Id);
            return;
        }
        var stored = 0;
        foreach (var (id, count) in recipe.Outputs)
        {
            var rest = count - _inventory.Give(peer, id, count);
            if (rest > 0) stored += _storage.Give(id, rest);
        }
        if (stored > 0) _inventory.Tell(peer, "HUD_CRAFT_TO_STORAGE");
        else if (bench.HasMenu) _inventory.Tell(peer, "HUD_CRAFT_DONE");
        GD.Print($"[Werkplatz] Peer {peer} {recipe.Id}: {Stockpile.Describe(recipe.Inputs)} -> {Stockpile.Describe(recipe.Outputs)}" +
                 (stored > 0 ? $" ({stored} ins Lager)" : ""));
        Crafted?.Invoke(recipe.Id);
    }

    /// <summary>Jemand kocht: das Lagerfeuer lodert bei allen kurz auf (<c>cook.flare_s</c>), auch am Tag.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Cooked() => Camp.Current?.Flare(GameData.Tuning.F("cook.flare_s"));

    // ------------------------------------------------------------------ Stand

    /// <summary>Host: aufgestellte Stationen fuer den Spielstand (Moebel-Ids).</summary>
    public List<string> Snapshot() => _benches.Where(b => b.Built && !b.Always).Select(b => b.Id).ToList();

    /// <summary>Host: Stand setzen (Spielstand laden): genau diese Stationen stehen, Unbekanntes faellt weg.</summary>
    public void Restore(IEnumerable<string> built)
    {
        if (!NetSession.Instance.IsHost) return;
        var set = built.ToHashSet();
        foreach (var bench in _benches) Publish(bench.Index, set.Contains(bench.Id));
        GD.Print($"[Werkplatz] Stand gesetzt: {Describe()}");
    }

    private void Publish(int station, bool built)
    {
        ApplyBuilt(station, built);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.ApplyBuilt, station, built);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyBuilt(int station, bool built)
    {
        if (station < 0 || station >= _benches.Count) return;
        var bench = _benches[station];
        built |= bench.Always; // die Kochstelle steht immer, auch nach dem Laden eines Stands
        bench.Built = built;
        bench.Marker?.SetActive(!built);
        bench.Station?.SetActive(built);
        Changed?.Invoke();
    }

    /// <summary>Wer spaeter beitritt, erfaehrt, welche Stationen stehen.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        foreach (var bench in _benches) RpcId(peer, MethodName.ApplyBuilt, bench.Index, bench.Built);
        SendCooking(peer);
    }

    /// <summary>Testausgabe: aufgestellte Stationen (<c>sawhorse,workbench</c>), <c>-</c> wenn keine steht.</summary>
    public string Describe() => Describe(_benches.Where(b => !b.Always).Select(b => (b.Id, b.Built)));
}
