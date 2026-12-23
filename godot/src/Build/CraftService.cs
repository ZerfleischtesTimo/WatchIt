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

/// <summary>Ein Kochrezept, aus der Nahrung abgeleitet (<see cref="CraftService.CookRecipes"/>).</summary>
public sealed record CookRecipe(string Id, IReadOnlyDictionary<string, int> Inputs, IReadOnlyDictionary<string, int> Outputs, float TimeS);

/// <summary>
/// Kochstelle am Lagerfeuer (<c>tuning.cook</c>, Lage <c>camp.fire_position_xz</c>): steht immer, kostet nichts. Ihre Rezepte folgen aus
/// der Nahrung (<see cref="CookRecipes"/>: <c>cook_to</c> und <c>recipe</c>). Die Interaktionstaste oeffnet eine Liste (HUD), die Auswahl
/// startet die Kochzeit (<c>CraftService.Cooking.cs</c>); ein gesetzter Ofen ist ein zweiter Zugang zur selben Kochstelle.
/// Host-autoritativ: Clients fragen an, der Host prueft Reichweite und Zutaten.
/// <para>Herstellen gibt es nicht mehr (docs/plan_basebuilding.md): Material verbaut man direkt, Werkzeuge kommen aus Auftraegen und
/// dem Bestellkatalog. Name und Knoten <c>Craft</c> bleiben, weil <c>Game.tscn</c> sie nennt; der Dienst haengt ausserdem den
/// <see cref="BuildService"/> (<c>Craft/Build</c>) und den <see cref="UnlockService"/> (<c>Craft/Unlocks</c>) ein.</para>
/// </summary>
public partial class CraftService : Node3D
{
    public static CraftService? Current { get; private set; }

    /// <summary>Warum eine Zeile der Liste gesperrt ist.</summary>
    public enum Block { None, Missing, NoRoom }

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";

    /// <summary>Kochstelle, Liste oder Auswahl haben sich geaendert.</summary>
    public event Action? Changed;

    private IReadOnlyList<CookRecipe> _recipes = Array.Empty<CookRecipe>();
    private InventoryService _inventory = null!;
    private Node _players = null!;
    private int _menuSite; // gesetzter Ofen, an dem die Liste offen ist (0 = das Lagerfeuer)
    private float _botRetry;

    /// <summary>Interaktionskoerper am Lagerfeuer (null, wenn das Gelaende fehlt).</summary>
    public CookSpot? Fire { get; private set; }

    /// <summary>Der lokale Spieler hat die Liste offen (Zifferntasten und Mausrad gehoeren dann ihr).</summary>
    public bool MenuOpen => MenuId.Length > 0;
    /// <summary>Wo die Liste offen ist: <c>cook.station</c> oder die Moebel-Id des Ofens (Titel im HUD). Leer = zu.</summary>
    public string MenuId { get; private set; } = "";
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

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        _recipes = CookRecipes(GameData.Db, GameData.Tuning);
        Place();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        _inventory.Changed += OnOutsideChanged;
        if (NetSession.Instance.IsHost && OS.IsDebugBuild()) ApplyCookArgs(); // --cook-ready / --cook-busy (CraftService.Cooking.cs)
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        _inventory.Changed -= OnOutsideChanged;
        if (Current == this) Current = null;
    }

    private void Place()
    {
        var t = GameData.Tuning;
        if (TerrainSampler.Find(GetNode(WorldPath)) is not { } terrain) return;
        var fire = t.FArr("camp.fire_position_xz");
        var size = t.FArr("cook.size_m");
        Fire = new CookSpot();
        Fire.Setup(this, new Vector3(size[0], size[1], size[2]));
        Fire.Position = new Vector3(fire[0], terrain.HeightAt(fire[0], fire[1]), fire[1]);
        AddChild(Fire);
    }

    // ------------------------------------------------------------------ Reine Regeln (im Selbsttest geprueft)

    /// <summary>Kennung des Kochrezepts zu einer Nahrung: bei <c>recipe</c> das Ergebnis, bei <c>cook_to</c> ohne Rezept das Rohe.</summary>
    public static string CookId(string food) => "cook_" + food;

    /// <summary>
    /// Rezepte der Kochstelle, aus <c>materials.food</c> abgeleitet (Reihenfolge der Daten): Nahrung mit <c>recipe</c> = diese Zutaten
    /// ergeben 1 Stueck; Rohes mit <c>cook_to</c>, dessen Ziel kein eigenes <c>recipe</c> hat = 1 zu 1. Was ein <c>unlock</c> traegt
    /// (Tonband), bleibt weg, bis es Freischaltungen gibt. Dauer <c>cook.time_s</c>.
    /// </summary>
    public static IReadOnlyList<CookRecipe> CookRecipes(GameDb db, Tuning t)
    {
        var time = t.F("cook.time_s");
        var food = db.Materials.Food;
        var list = new List<CookRecipe>();
        foreach (var f in food)
        {
            if (f.Recipe is { Count: > 0 } recipe && f.Unlock is null)
                list.Add(new CookRecipe(CookId(f.Id), recipe, new Dictionary<string, int> { [f.Id] = 1 }, time));
            if (f.CookTo is { Length: > 0 } to && food.FirstOrDefault(x => x.Id == to) is { Recipe: null or { Count: 0 }, Unlock: null })
                list.Add(new CookRecipe(CookId(f.Id), new Dictionary<string, int> { [f.Id] = 1 }, new Dictionary<string, int> { [to] = 1 }, time));
        }
        return list;
    }

    /// <summary>
    /// Darf gekocht werden? Spielt das Rezept auf einer Kopie des Rucksacks durch: Zutaten weg, Ergebnis hinein (das Lager zaehlt nicht,
    /// dort liegt nie Nahrung).
    /// </summary>
    public static Block Check(GameDb db, CookRecipe recipe, Inventory bag, float capacity)
    {
        if (recipe.Inputs.Any(kv => bag.Count(kv.Key) < kv.Value)) return Block.Missing;
        var sim = new Inventory();
        sim.Replace(bag.Items);
        foreach (var (id, count) in recipe.Inputs) sim.Remove(id, count);
        return recipe.Outputs.All(kv => sim.Add(db, kv.Key, kv.Value, capacity) == kv.Value) ? Block.None : Block.NoRoom;
    }

    /// <summary>Textschluessel fuer den Grund in der Liste und die Ablehnung an den Spieler.</summary>
    public static string BlockKey(Block block) => block switch
    {
        Block.Missing => "CRAFT_BLOCK_MISSING",
        Block.NoRoom => "CRAFT_BLOCK_ROOM",
        _ => "",
    };

    /// <summary>Kochrezept zu einer Id, null = unbekannt.</summary>
    public CookRecipe? FindRecipe(string id) => _recipes.FirstOrDefault(r => r.Id == id);

    // ------------------------------------------------------------------ Liste (lokaler Spieler)

    private PlayerController? LocalPlayer => _players.GetNodeOrNull<PlayerController>(Multiplayer.GetUniqueId().ToString());

    /// <summary>Zeilen der offenen Liste fuer den lokalen Spieler, mit dem Grund, falls gesperrt.</summary>
    public IReadOnlyList<(CookRecipe Recipe, Block Block)> Rows() =>
        !MenuOpen ? Array.Empty<(CookRecipe, Block)>()
        : _recipes.Select(r => (r, Check(GameData.Db, r, _inventory.Local, _inventory.Capacity))).ToList();

    /// <summary>
    /// Kochliste oeffnen: am Lagerfeuer oder an einem gesetzten Ofen (<paramref name="site"/>), dessen Name dann im Titel steht.
    /// Es ist immer nur eine Liste offen (auch nicht neben dem Anschlagbrett).
    /// </summary>
    private void OpenMenuAt(string id, int site)
    {
        if (MenuOpen || OrderService.Current?.MenuOpen == true) return;
        MenuId = id;
        _menuSite = site;
        Cursor = 0;
        Changed?.Invoke();
    }

    public void CloseMenu()
    {
        if (!MenuOpen) return;
        MenuId = "";
        _menuSite = 0;
        Changed?.Invoke();
    }

    private void MoveCursor(int dir)
    {
        if (_recipes.Count == 0) return;
        Cursor = Mathf.PosMod(Cursor + dir, _recipes.Count);
        Changed?.Invoke();
    }

    /// <summary>Zeile der offenen Liste kochen. Gesperrte Zeilen sagen nur, warum nicht.</summary>
    private void CookRow(int row)
    {
        var rows = Rows();
        if (row < 0 || row >= rows.Count) return;
        Cursor = row;
        Changed?.Invoke();
        var (recipe, block) = rows[row];
        if (block != Block.None) _inventory.ShowLocal(Tr(BlockKey(block)));
        else RequestCook(recipe.Id, _menuSite);
    }

    /// <summary>Solange die Liste offen ist, gehoeren Pause, Zifferntasten, Mausrad und die Interaktionstaste ihr.</summary>
    public override void _Input(InputEvent e)
    {
        if (!MenuOpen) return;
        if (e.IsActionPressed(InputSetup.Pause)) CloseMenu();
        else if (e.IsActionPressed(InputSetup.ToolNext)) MoveCursor(1);
        else if (e.IsActionPressed(InputSetup.ToolPrev)) MoveCursor(-1);
        else if (e.IsActionPressed(InputSetup.Interact)) CookRow(Cursor);
        else
        {
            var slot = Enumerable.Range(0, InputSetup.HotbarKeys).FirstOrDefault(i => e.IsActionPressed(InputSetup.Hotbar(i)), -1);
            if (slot < 0) return;
            CookRow(slot);
        }
        GetViewport().SetInputAsHandled();
    }

    public override void _Process(double delta)
    {
        TickCooking((float)delta);
        if (!MenuOpen) return;
        // Weggehen oder Einschlafen schliesst die Liste (auch wenn der Ofen abgebaut oder weggetragen wird).
        if (CookSiteAt(_menuSite) is not { } anchor || LocalPlayer is not { } me || SleepService.Current?.LocalSleeping == true ||
            (_menuSite != 0 ? me.GlobalPosition.DistanceTo(anchor) : Flat(me.GlobalPosition, anchor)) > GameData.Tuning.F("cook.menu_radius_m"))
        {
            CloseMenu();
            return;
        }
        // Test-Bot: --bot-campfire=cook_fish_raw kocht genau dieses Rezept, sobald die Liste offen ist.
        // Er fragt alle 2 s erneut: Als Client kann die erste Anfrage zu frueh kommen (der Host kennt die Lage noch nicht).
        if (!CmdArgs.Has("bot-campfire")) return;
        _botRetry -= (float)delta;
        if (_botRetry > 0f) return;
        _botRetry = 2f;
        RequestCook(CmdArgs.Get("bot-campfire"), _menuSite);
    }

    private static float Flat(Vector3 a, Vector3 b) => new Vector2(a.X - b.X, a.Z - b.Z).Length();

    private void OnOutsideChanged()
    {
        if (MenuOpen) Changed?.Invoke();
    }

    // ------------------------------------------------------------------ Anfragen

    /// <summary>Lokaler Spieler will kochen. <paramref name="site"/> = gesetzter Ofen, an dem er steht (0 = das Lagerfeuer).</summary>
    public void RequestCook(string recipe, int site = 0)
    {
        if (NetSession.Instance.IsHost) Cook(Multiplayer.GetUniqueId(), recipe, site);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.CookRequest, recipe, site);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void CookRequest(string recipe, int site)
    {
        if (NetSession.Instance.IsHost) Cook(Multiplayer.GetRemoteSenderId(), recipe, site);
    }

    private void Cook(long peer, string recipeId, int site)
    {
        if (FindRecipe(recipeId) is { } recipe && AtCookSite(peer, site)) StartCooking(peer, recipe, site);
    }

    /// <summary>Host: steht der Spieler am Lagerfeuer? Sonst Meldung an ihn.</summary>
    private bool AtFire(long peer)
    {
        if (Fire is null || _players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return false;
        var t = GameData.Tuning;
        if (player.EyePosition.DistanceTo(Fire.AimPoint) <= t.F("interact.range_m") + t.F("interact.host_range_slack_m") + Fire.Reach) return true;
        _inventory.Tell(peer, "HUD_TOO_FAR");
        return false;
    }

    /// <summary>Jemand kocht: das Lagerfeuer lodert bei allen kurz auf (<c>cook.flare_s</c>), auch am Tag.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Cooked() => Camp.Current?.Flare(GameData.Tuning.F("cook.flare_s"));

    /// <summary>Wer spaeter beitritt, erfaehrt den Zustand der Kochstelle.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (NetSession.Instance.IsHost && peer != Multiplayer.GetUniqueId()) SendCooking(peer);
    }
}
