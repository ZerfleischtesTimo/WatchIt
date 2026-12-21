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
/// Werkzeuge und Hotbar (GDD Kap. 04/08, <c>equipment.json</c> → <c>tools</c>). Der Host fuehrt, wer was besitzt,
/// und schickt jedem seine Liste. <b>Arbeitswerkzeuge</b> (Axt, Spitzhacke, Hammer …) belegen keinen Platz:
/// Wer eines besitzt, benutzt es von selbst, sobald er eine Stelle anschaut, die es braucht; der Host rechnet mit
/// dem besten Werkzeug im Besitz. Die <b>Hotbar</b> (Tasten 1–5, Mausrad) zeigt, was man sonst in die Hand nehmen
/// kann: Handgeraete (<c>hand: true</c>, z. B. Taschenlampe) und die Dinge aus dem Rucksack.
/// Was jemand gerade haelt, veroeffentlicht der Spieler selbst (<see cref="PlayerController.NetTool"/>).
/// Startwerkzeuge haben <c>start: true</c>; weitere kommen ueber <see cref="Grant"/> (Werkbank, Lieferung, Konsole).
/// </summary>
public partial class ToolService : Node
{
    /// <summary>Leere Hand: immer vorhanden, braucht keinen Hotbar-Platz.</summary>
    public const string Hands = "hands";

    public static ToolService? Current { get; private set; }

    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";

    /// <summary>Alles, was der lokale Spieler besitzt (Arbeitswerkzeuge und Handgeraete, ohne die leere Hand).</summary>
    public IReadOnlyList<string> Local => _local;
    /// <summary>Hotbar des lokalen Spielers: Handgeraete, dann die Dinge im Rucksack, hoechstens <c>hotbar_slots</c>.</summary>
    public IReadOnlyList<string> Slots => _slots;
    /// <summary>Gewaehlter Hotbar-Eintrag (leer = nichts in der Hand).</summary>
    public string Selected { get; private set; } = "";
    public event Action? Changed;
    /// <summary>Host: Die Werkzeugliste eines Spielers hat sich geaendert (fuer Auftraege).</summary>
    public event Action? OwnedChanged;

    private readonly Dictionary<long, List<string>> _byPeer = new();
    private readonly List<string> _local = new();
    private readonly List<string> _slots = new();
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
        _inventory.Changed += OnInventoryChanged;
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
        _inventory.Changed -= OnInventoryChanged;
        if (Current == this) Current = null;
    }

    // ------------------------------------------------------------------ Regeln (ohne Engine pruefbar)

    /// <summary>Werkzeuge, die man in die Hand nimmt: alles ausser der leeren Hand und fest aufgestellten Geraeten.</summary>
    public static bool IsCarried(GameDb db, string id) =>
        id != Hands && db.ToolById.TryGetValue(id, out var def) && def.Placeable != true;

    /// <summary>Handgeraete nimmt man ueber die Hotbar in die Hand; alles andere Tragbare ist Arbeitswerkzeug.</summary>
    public static bool IsHandheld(GameDb db, string id) => IsCarried(db, id) && db.ToolById[id].Hand;

    /// <summary>Bestes Werkzeug aus <paramref name="owned"/> fuer ein Material und sein Ertragsfaktor (leer und 0 = keines taugt).</summary>
    public static (string Tool, float Mult) BestFor(GameDb db, IEnumerable<string> owned, string material)
    {
        var best = (Tool: "", Mult: 0f);
        foreach (var id in owned)
            if (GatherMult(db, id, material) is var m && m > best.Mult) best = (id, m);
        return best;
    }

    /// <summary>Hotbar-Inhalt: erst die Handgeraete in Besitz-Reihenfolge, dann die Dinge im Rucksack nach Kennung.</summary>
    public static List<string> HotbarEntries(GameDb db, IEnumerable<string> owned, IEnumerable<string> carried, int slots) =>
        owned.Where(id => IsHandheld(db, id)).Concat(carried.OrderBy(id => id, StringComparer.Ordinal)).Distinct().Take(slots).ToList();

    /// <summary>Modell fuer das, was jemand haelt: Werkzeug → <c>SM_Tool_…</c>, Gegenstand aus dem Rucksack → <c>SM_Item_…</c>.</summary>
    public static string HeldModel(GameDb db, string id) => (db.ToolById.ContainsKey(id) ? "SM_Tool_" : "SM_Item_") + Pascal(id);

    private static string Pascal(string id) =>
        string.Concat(id.Split('_', StringSplitOptions.RemoveEmptyEntries).Select(p => char.ToUpperInvariant(p[0]) + p[1..]));

    public static IEnumerable<string> StartTools(GameDb db) =>
        db.Equipment.Tools.Where(t => t.Start == true && IsCarried(db, t.Id)).Select(t => t.Id);

    /// <summary>Ertragsfaktor eines Werkzeugs fuer ein Material; 0 = das Werkzeug taugt dafuer nicht.</summary>
    public static float GatherMult(GameDb db, string tool, string material) =>
        db.ToolById.TryGetValue(tool, out var def) && def.GatherMult is { } m && m.TryGetValue(material, out var f) ? f : 0f;

    /// <summary>Modellname eines Werkzeugs: <c>saw_bow</c> → <c>SM_Tool_SawBow</c>.</summary>
    public static string ModelName(string id) => "SM_Tool_" + Pascal(id);

    // ------------------------------------------------------------------ Host

    /// <summary>Host: Werkzeuge eines Spielers.</summary>
    public IReadOnlyList<string> Of(long peer) => List(peer);

    public bool Owns(long peer, string id) => id == Hands || List(peer).Contains(id);

    /// <summary>Host: Ertragsfaktor des besten Werkzeugs, das der Spieler fuer dieses Material besitzt (0 = keines).</summary>
    public float BestMult(long peer, string material) => BestFor(GameData.Db, List(peer), material).Mult;

    /// <summary>Lokal: bestes eigenes Werkzeug fuer ein Material (leer = keines).</summary>
    public string LocalBest(string material) => BestFor(GameData.Db, _local, material).Tool;

    /// <summary>Host: gibt einem Spieler ein Werkzeug. Falsch, wenn er es schon hat.</summary>
    public bool Grant(long peer, string id, bool notify = true)
    {
        if (!NetSession.Instance.IsHost || !IsCarried(GameData.Db, id)) return false;
        var list = List(peer);
        if (list.Contains(id)) return false;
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
            if (IsCarried(GameData.Db, id) && !list.Contains(id)) list.Add(id);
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

    private void Push(long peer)
    {
        Send(peer, MethodName.SyncTools, List(peer).ToArray());
        OwnedChanged?.Invoke();
    }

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
        RebuildSlots();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void NotifyTool(string id) =>
        _inventory.ShowLocal(string.Format(Tr("HUD_TOOL_GAINED"), Tr($"EQUIPMENT_{id}".ToUpperInvariant())));

    // ------------------------------------------------------------------ Lokaler Spieler

    private PlayerController? LocalPlayer => _players.GetNodeOrNull<PlayerController>(Multiplayer.GetUniqueId().ToString());

    /// <summary>Was der lokale Spieler gerade haelt (Werkzeug oder Gegenstand), sonst <see cref="Hands"/>.</summary>
    public string LocalEquipped => LocalPlayer is { NetTool.Length: > 0 } p ? p.NetTool : Hands;

    private void OnInventoryChanged() => RebuildSlots();

    private void RebuildSlots()
    {
        var next = HotbarEntries(GameData.Db, _local, _inventory.Local.Items.Where(kv => kv.Value > 0).Select(kv => kv.Key), GameData.Db.Equipment.HotbarSlots);
        _slots.Clear();
        _slots.AddRange(next);
        // Was man nicht mehr hat, legt man weg.
        if (Selected.Length > 0 && !_slots.Contains(Selected)) Selected = "";
        Changed?.Invoke();
    }

    /// <summary>Hotbar-Platz waehlen (1..). Derselbe Platz noch einmal oder ein leerer Platz legt weg.</summary>
    public void EquipSlot(int slot)
    {
        var id = slot >= 1 && slot <= _slots.Count ? _slots[slot - 1] : "";
        Selected = id == Selected ? "" : id;
        Changed?.Invoke();
    }

    /// <summary>Hotbar-Eintrag direkt waehlen (Test-Bot fuers Essen). Falsch, wenn er nicht in der Hotbar liegt.</summary>
    public bool Select(string id)
    {
        if (!_slots.Contains(id)) return false;
        if (Selected == id) return true;
        Selected = id;
        Changed?.Invoke();
        return true;
    }

    /// <summary>Zum naechsten oder vorherigen Hotbar-Platz wechseln (die leere Hand ist Platz 0).</summary>
    public void Cycle(int dir)
    {
        var next = Mathf.PosMod(_slots.IndexOf(Selected) + 1 + dir, _slots.Count + 1);
        Selected = next == 0 ? "" : _slots[next - 1];
        Changed?.Invoke();
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (OrderService.Current?.MenuOpen == true || Build.CraftService.Current?.MenuOpen == true) return;
        if (Input.MouseMode != Input.MouseModeEnum.Captured || World.SleepService.Current?.LocalSleeping == true) return;
        if (e.IsActionPressed(InputSetup.ToolNext)) Cycle(1);
        else if (e.IsActionPressed(InputSetup.ToolPrev)) Cycle(-1);
        else
            for (var i = 0; i < InputSetup.HotbarKeys; i++)
                if (e.IsActionPressed(InputSetup.Hotbar(i))) { EquipSlot(i + 1); break; }
    }

    public override void _Process(double delta)
    {
        if (LocalPlayer is not { } me) return;
        // Test-Bot: --bot-hold=<kennung> waehlt den Hotbar-Eintrag, sobald er da ist.
        if (CmdArgs.Has("bot-hold") && Selected != CmdArgs.Get("bot-hold") && _slots.Contains(CmdArgs.Get("bot-hold")))
        {
            Selected = CmdArgs.Get("bot-hold");
            Changed?.Invoke();
        }
        // Wer eine Stelle anschaut, die ein Werkzeug braucht, hat es von selbst in der Hand; sonst den Hotbar-Eintrag.
        var work = me.GetNodeOrNull<Interactor>("Interactor")?.Target is IToolUser user ? user.ToolId : null;
        var held = work is { Length: > 0 } && _local.Contains(work) ? work : Selected.Length > 0 ? Selected : Hands;
        if (me.NetTool == held) return;
        me.NetTool = held;
        RefreshHotbar();
    }

    // ------------------------------------------------------------------ Anzeige

    /// <summary>Kleine Hotbar unten rechts: Platznummer, Menge und Name; der gewaehlte Eintrag in eckigen Klammern.</summary>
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
        var db = GameData.Db;
        var line = string.Join("   ", _slots.Select((id, i) =>
        {
            var tool = db.ToolById.ContainsKey(id);
            var name = Tr(tool ? $"EQUIPMENT_{id}".ToUpperInvariant() : Inventory.Info(db, id).NameKey);
            if (!tool) name = $"{_inventory.Local.Items.GetValueOrDefault(id)} {name}";
            return id == Selected ? $"[{i + 1} {name}]" : $"{i + 1} {name}";
        }));
        // Arbeitswerkzeug, das gerade von selbst in der Hand liegt, steht als eigene Zeile darueber.
        _hotbar.Text = held != Hands && held != Selected && db.ToolById.ContainsKey(held)
            ? Tr($"EQUIPMENT_{held}".ToUpperInvariant()) + "\n" + line : line;
    }

    public string Describe() => $"{LocalEquipped}:{(_local.Count == 0 ? "-" : string.Join(",", _local))}";
}
