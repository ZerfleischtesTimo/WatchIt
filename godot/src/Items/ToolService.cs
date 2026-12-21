using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Debug;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.Items;

/// <summary>
/// Werkzeuge der Spieler (GDD Kap. 04/08, <c>equipment.json</c> → <c>tools</c>). Der Host fuehrt, wer was besitzt,
/// und schickt jedem seine Liste. Welches Werkzeug jemand in der Hand hat, veroeffentlicht der Spieler selbst
/// (<see cref="PlayerController.NetTool"/>, wie die Bewegung); der Host prueft beim Benutzen nur den Besitz.
/// Startwerkzeuge haben <c>start: true</c>; weitere kommen ueber <see cref="Grant"/> (Lieferung, Fund, Konsole).
/// </summary>
public partial class ToolService : Node
{
    /// <summary>Leere Hand: immer vorhanden, braucht keinen Hotbar-Platz.</summary>
    public const string Hands = "hands";

    public static ToolService? Current { get; private set; }

    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";

    /// <summary>Werkzeuge des lokalen Spielers in Hotbar-Reihenfolge (ohne die leere Hand).</summary>
    public IReadOnlyList<string> Local => _local;
    public event Action? Changed;

    private readonly Dictionary<long, List<string>> _byPeer = new();
    private readonly List<string> _local = new();
    private Node _players = null!;
    private InventoryService _inventory = null!;
    private Label _hotbar = null!;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _players = GetNode(PlayersPath);
        _inventory = GetNode<InventoryService>(InventoryPath);
        BuildHotbar();
        Changed += RefreshHotbar;
        var session = NetSession.Instance;
        session.PlayerJoined += OnPlayerJoined;
        session.PlayerLeft += OnPlayerLeft;
        if (session.IsHost)
            foreach (var peer in session.Players.Keys) OnPlayerJoined(peer);
        DevConsole.Instance.Register("tool", "tool <id>", "Gibt dem eigenen Spieler ein Werkzeug (nur Host)", args =>
        {
            if (Current is null || !NetSession.Instance.IsHost) return "Nur der Host kann Werkzeuge vergeben.";
            if (args.Length == 0 || !IsCarried(GameData.Db, args[0])) return "Unbekanntes Werkzeug.";
            return Current.Grant(Current.Multiplayer.GetUniqueId(), args[0]) ? "Erhalten." : "Schon vorhanden oder Hotbar voll.";
        });
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        NetSession.Instance.PlayerLeft -= OnPlayerLeft;
        if (Current == this) Current = null;
    }

    // ------------------------------------------------------------------ Regeln (ohne Engine pruefbar)

    /// <summary>Werkzeuge, die man in die Hand nimmt: alles ausser der leeren Hand und fest aufgestellten Geraeten.</summary>
    public static bool IsCarried(GameDb db, string id) =>
        id != Hands && db.ToolById.TryGetValue(id, out var def) && def.Placeable != true;

    public static IEnumerable<string> StartTools(GameDb db) =>
        db.Equipment.Tools.Where(t => t.Start == true && IsCarried(db, t.Id)).Select(t => t.Id);

    /// <summary>Ertragsfaktor eines Werkzeugs fuer ein Material; 0 = das Werkzeug taugt dafuer nicht.</summary>
    public static float GatherMult(GameDb db, string tool, string material) =>
        db.ToolById.TryGetValue(tool, out var def) && def.GatherMult is { } m && m.TryGetValue(material, out var f) ? f : 0f;

    /// <summary>Modellname eines Werkzeugs: <c>saw_bow</c> → <c>SM_Tool_SawBow</c>.</summary>
    public static string ModelName(string id) =>
        "SM_Tool_" + string.Concat(id.Split('_', StringSplitOptions.RemoveEmptyEntries).Select(p => char.ToUpperInvariant(p[0]) + p[1..]));

    // ------------------------------------------------------------------ Host

    /// <summary>Host: Werkzeuge eines Spielers.</summary>
    public IReadOnlyList<string> Of(long peer) => List(peer);

    public bool Owns(long peer, string id) => id == Hands || List(peer).Contains(id);

    /// <summary>Host: Was der Spieler in der Hand hat; nicht Besessenes zaehlt als leere Hand.</summary>
    public string EquippedOf(long peer) =>
        _players.GetNodeOrNull<PlayerController>(peer.ToString()) is { } p && Owns(peer, p.NetTool) && p.NetTool.Length > 0 ? p.NetTool : Hands;

    /// <summary>Host: gibt einem Spieler ein Werkzeug. Falsch, wenn er es schon hat oder die Hotbar voll ist.</summary>
    public bool Grant(long peer, string id, bool notify = true)
    {
        if (!NetSession.Instance.IsHost || !IsCarried(GameData.Db, id)) return false;
        var list = List(peer);
        if (list.Contains(id) || list.Count >= GameData.Db.Equipment.HotbarSlots) return false;
        list.Add(id);
        Push(peer);
        if (notify) Send(peer, MethodName.NotifyTool, id);
        GD.Print($"[Werkzeug] Peer {peer} erhaelt {id}");
        return true;
    }

    /// <summary>Host: Liste aus einem Spielstand uebernehmen (Unbekanntes faellt weg, Startwerkzeuge bleiben).</summary>
    public void Restore(long peer, IEnumerable<string> ids)
    {
        if (!NetSession.Instance.IsHost) return;
        var list = List(peer);
        foreach (var id in ids)
            if (IsCarried(GameData.Db, id) && !list.Contains(id) && list.Count < GameData.Db.Equipment.HotbarSlots) list.Add(id);
        Push(peer);
    }

    private List<string> List(long peer)
    {
        if (!_byPeer.TryGetValue(peer, out var list)) _byPeer[peer] = list = new List<string>();
        return list;
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost) return;
        var list = List(peer);
        foreach (var id in StartTools(GameData.Db))
            if (!list.Contains(id)) list.Add(id);
        // Dev/Test: --tools=axe,pickaxe gibt jedem Spieler diese Werkzeuge dazu.
        if (OS.IsDebugBuild() && CmdArgs.Has("tools"))
            foreach (var id in CmdArgs.Get("tools").Split(',', StringSplitOptions.RemoveEmptyEntries))
                if (IsCarried(GameData.Db, id) && !list.Contains(id)) list.Add(id);
        Push(peer);
    }

    private void OnPlayerLeft(long peer) => _byPeer.Remove(peer);

    private void Push(long peer) => Send(peer, MethodName.SyncTools, List(peer).ToArray());

    private void Send(long peer, StringName method, params Variant[] args)
    {
        if (peer == Multiplayer.GetUniqueId()) Call(method, args);
        else RpcId(peer, method, args);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void SyncTools(string[] ids)
    {
        _local.Clear();
        _local.AddRange(ids.Where(id => IsCarried(GameData.Db, id)));
        // Was man nicht mehr hat, legt man weg.
        if (LocalPlayer is { } me && me.NetTool != Hands && !_local.Contains(me.NetTool)) me.NetTool = Hands;
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void NotifyTool(string id) =>
        _inventory.ShowLocal(string.Format(Tr("HUD_TOOL_GAINED"), Tr($"EQUIPMENT_{id}".ToUpperInvariant())));

    // ------------------------------------------------------------------ Lokaler Spieler

    private PlayerController? LocalPlayer => _players.GetNodeOrNull<PlayerController>(Multiplayer.GetUniqueId().ToString());

    /// <summary>Werkzeug in der Hand des lokalen Spielers.</summary>
    public string LocalEquipped => LocalPlayer is { NetTool.Length: > 0 } p ? p.NetTool : Hands;

    /// <summary>Hotbar-Platz waehlen: 0 = leere Hand, 1.. = Werkzeug. Derselbe Platz noch einmal legt das Werkzeug weg.</summary>
    public void EquipSlot(int slot)
    {
        if (LocalPlayer is not { } me) return;
        var id = slot >= 1 && slot <= _local.Count ? _local[slot - 1] : Hands;
        me.NetTool = id == me.NetTool ? Hands : id;
        Changed?.Invoke();
    }

    /// <summary>Zum naechsten oder vorherigen Werkzeug wechseln (die leere Hand ist Platz 0).</summary>
    public void Cycle(int dir)
    {
        if (LocalPlayer is not { } me) return;
        var slots = _local.Count + 1;
        var now = _local.IndexOf(me.NetTool) + 1;
        var next = Mathf.PosMod(now + dir, slots);
        me.NetTool = next == 0 ? Hands : _local[next - 1];
        Changed?.Invoke();
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (Input.MouseMode != Input.MouseModeEnum.Captured || World.SleepService.Current?.LocalSleeping == true) return;
        if (e.IsActionPressed(InputSetup.ToolNext)) Cycle(1);
        else if (e.IsActionPressed(InputSetup.ToolPrev)) Cycle(-1);
        else
            for (var i = 0; i < InputSetup.HotbarKeys; i++)
                if (e.IsActionPressed(InputSetup.Hotbar(i))) { EquipSlot(i + 1); break; }
    }

    public override void _Process(double delta)
    {
        // Test-Bot: --bot-tool=axe nimmt das Werkzeug in die Hand, sobald er es hat.
        if (!CmdArgs.Has("bot-tool") || LocalPlayer is not { } me) return;
        var want = CmdArgs.Get("bot-tool");
        if (me.NetTool != want && _local.Contains(want)) { me.NetTool = want; Changed?.Invoke(); }
    }

    // ------------------------------------------------------------------ Anzeige

    /// <summary>Kleine Hotbar unten rechts: Platznummer und Name, das Werkzeug in der Hand in eckigen Klammern.</summary>
    private void BuildHotbar()
    {
        var t = GameData.Tuning;
        var layer = new CanvasLayer { Name = "Hotbar" };
        AddChild(layer);
        var rgb = t.FArr("tools.hud_color");
        _hotbar = new Label { HorizontalAlignment = HorizontalAlignment.Right, AutoTranslateMode = AutoTranslateModeEnum.Disabled };
        _hotbar.AddThemeFontSizeOverride("font_size", t.I("tools.hud_font_size"));
        _hotbar.AddThemeColorOverride("font_color", new Color(rgb[0], rgb[1], rgb[2]));
        _hotbar.AddThemeColorOverride("font_outline_color", new Color(0f, 0f, 0f, 0.6f));
        _hotbar.AddThemeConstantOverride("outline_size", 4);
        _hotbar.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.BottomRight, Control.LayoutPresetMode.Minsize, t.I("tools.hud_margin_px"));
        _hotbar.GrowHorizontal = Control.GrowDirection.Begin;
        _hotbar.GrowVertical = Control.GrowDirection.Begin;
        layer.AddChild(_hotbar);
    }

    private void RefreshHotbar()
    {
        var held = LocalEquipped;
        _hotbar.Text = string.Join("   ", _local.Select((id, i) =>
        {
            var name = Tr($"EQUIPMENT_{id}".ToUpperInvariant());
            return id == held ? $"[{i + 1} {name}]" : $"{i + 1} {name}";
        }));
    }

    public string Describe() => $"{LocalEquipped}:{(_local.Count == 0 ? "-" : string.Join(",", _local))}";
}
