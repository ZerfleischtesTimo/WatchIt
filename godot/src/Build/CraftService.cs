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
/// Werkplatz am Turm (GDD Kap. 05, Paket 2 in docs/plan_kernloop.md): ein fester Saegebock, bis das freie Bausystem steht.
/// Er muss zuerst fuer die Kosten des Moebels (<c>furniture.json</c>) aufgestellt werden; danach laeuft dort das Rezept
/// aus <c>materials.crafting</c>, dessen Station das Moebel ist. Host-autoritativ: Clients fragen an, der Host prueft
/// Reichweite, nimmt die Zutaten erst aus dem Rucksack, dann aus dem Lager (<see cref="Stockpile.TakeCombined"/>) und
/// gibt das Ergebnis in den Rucksack, sonst ins Lager. «Aufgestellt» geht an alle und an Nachzuegler.
/// </summary>
public partial class CraftService : Node3D
{
    public static CraftService? Current { get; private set; }

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath StoragePath = "../Storage";

    public event Action? Changed;
    /// <summary>Host: Ein Rezept wurde einmal hergestellt (Rezept-Id). Fuer Auftraege.</summary>
    public event Action<string>? Crafted;

    private InventoryService _inventory = null!;
    private Stockpile _storage = null!;
    private Node _players = null!;

    /// <summary>Der Saegebock ist aufgestellt.</summary>
    public bool Built { get; private set; }
    /// <summary>Moebel-Id der Station (<c>craft.station_furniture</c>).</summary>
    public string StationId { get; private set; } = "";
    /// <summary>Das Rezept dieser Station (null = Datenfehler, der Selbsttest prueft es).</summary>
    public CraftingDef? Recipe { get; private set; }
    public IReadOnlyDictionary<string, int> SetupCost { get; private set; } = new Dictionary<string, int>();
    /// <summary>Hinweis «aufstellen» (Latten-Buendel), solange nicht aufgestellt.</summary>
    public CraftStation? Marker { get; private set; }
    /// <summary>Der Saegebock selbst, sobald aufgestellt.</summary>
    public CraftStation? Station { get; private set; }

    /// <summary>Zielpunkt fuer den Test-Bot: was gerade bedienbar ist.</summary>
    public Vector3? BotAim => (Built ? Station : Marker)?.AimPoint;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _storage = GetNode<Stockpile>(StoragePath);
        _players = GetNode(PlayersPath);
        var t = GameData.Tuning;
        StationId = t.S("craft.station_furniture");
        Recipe = RecipeFor(GameData.Db, StationId);
        SetupCost = GameData.Db.FurnitureById[StationId].Cost;
        Place();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;

        // Test: --sawhorse startet mit aufgestelltem Saegebock
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("sawhorse")) Restore(true);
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
        var xz = t.FArr("craft.position_xz");
        var at = new Vector3(xz[0], terrain.HeightAt(xz[0], xz[1]), xz[1]);
        var yaw = new Vector3(0, Mathf.DegToRad(t.F("craft.yaw_deg")), 0);

        Marker = new CraftStation();
        Marker.Setup(this, marker: true, Vec(t.FArr("craft.marker_size_m")), Rgb(t.FArr("craft.marker_color")), t.S("craft.marker_model"));
        Station = new CraftStation();
        Station.Setup(this, marker: false, Vec(t.FArr("craft.size_m")), Rgb(t.FArr("craft.color")), t.S("craft.model"));
        foreach (var body in new[] { Marker, Station })
        {
            body.Position = at;
            body.Rotation = yaw;
            AddChild(body);
        }
        Marker.SetActive(true);
        Station.SetActive(false);
    }

    private static Vector3 Vec(float[] v) => new(v[0], v[1], v[2]);
    private static Color Rgb(float[] c) => new(c[0], c[1], c[2]);

    // ------------------------------------------------------------------ Reine Regeln (im Selbsttest geprueft)

    /// <summary>Erstes Rezept aus <c>materials.crafting</c>, das an dieser Station laeuft.</summary>
    public static CraftingDef? RecipeFor(GameDb db, string station) => db.Materials.Crafting.FirstOrDefault(r => r.Station == station);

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

    // ------------------------------------------------------------------ Anfragen

    /// <summary>Lokaler Spieler will den Saegebock aufstellen.</summary>
    public void RequestSetup()
    {
        if (NetSession.Instance.IsHost) SetUp(Multiplayer.GetUniqueId());
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.SetupRequest);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void SetupRequest()
    {
        if (NetSession.Instance.IsHost) SetUp(Multiplayer.GetRemoteSenderId());
    }

    /// <summary>Lokaler Spieler will ein Rezept herstellen (Id aus <c>materials.crafting</c>).</summary>
    public void RequestCraft(string recipe)
    {
        if (NetSession.Instance.IsHost) Craft(Multiplayer.GetUniqueId(), recipe);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.CraftRequest, recipe);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void CraftRequest(string recipe)
    {
        if (NetSession.Instance.IsHost) Craft(Multiplayer.GetRemoteSenderId(), recipe);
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

    private void SetUp(long peer)
    {
        if (Built || Marker is null || !InReach(peer, Marker)) return; // schon aufgestellt: jemand war schneller
        if (!_storage.TakeCombined(peer, SetupCost, Marker.GlobalPosition))
        {
            _inventory.Tell(peer, "HUD_REPAIR_MISSING");
            return;
        }
        Publish(true);
        _inventory.Tell(peer, "HUD_CRAFT_BUILT");
        GD.Print($"[Werkplatz] Peer {peer} stellt {StationId} auf: {Stockpile.Describe(SetupCost)}");
    }

    private void Craft(long peer, string recipeId)
    {
        if (!Built || Station is null || Recipe is not { } recipe || recipe.Id != recipeId || !InReach(peer, Station)) return;
        var at = Station.GlobalPosition;
        var pull = _storage.InPullRange(at);
        var problem = Problem(GameData.Db, recipe, _inventory.Of(peer), _inventory.Capacity, _storage.Stock, _storage.Slots, pull);
        if (problem.Length > 0 || !_storage.TakeCombined(peer, recipe.Inputs, at))
        {
            _inventory.Tell(peer, problem.Length > 0 ? problem : "HUD_REPAIR_MISSING");
            return;
        }
        var stored = 0;
        foreach (var (id, count) in recipe.Outputs)
        {
            var rest = count - _inventory.Give(peer, id, count);
            if (rest > 0) stored += _storage.Give(id, rest);
        }
        if (stored > 0) _inventory.Tell(peer, "HUD_CRAFT_TO_STORAGE");
        GD.Print($"[Werkplatz] Peer {peer} {recipe.Id}: {Stockpile.Describe(recipe.Inputs)} -> {Stockpile.Describe(recipe.Outputs)}" +
                 (stored > 0 ? $" ({stored} ins Lager)" : ""));
        Crafted?.Invoke(recipe.Id);
    }

    // ------------------------------------------------------------------ Stand

    /// <summary>Host: «aufgestellt» setzen (Spielstand laden, Test).</summary>
    public void Restore(bool built)
    {
        if (!NetSession.Instance.IsHost) return;
        Publish(built);
        GD.Print($"[Werkplatz] Stand gesetzt: {StationId} {(built ? "aufgestellt" : "nicht aufgestellt")}");
    }

    private void Publish(bool built)
    {
        ApplyBuilt(built);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.ApplyBuilt, built);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyBuilt(bool built)
    {
        Built = built;
        Marker?.SetActive(!built);
        Station?.SetActive(built);
        Changed?.Invoke();
    }

    /// <summary>Wer spaeter beitritt, erfaehrt, ob der Saegebock steht.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.ApplyBuilt, Built);
    }

    /// <summary>Testausgabe: <c>1</c> = aufgestellt, <c>0</c> = nicht.</summary>
    public string Describe() => Built ? "1" : "0";
}
