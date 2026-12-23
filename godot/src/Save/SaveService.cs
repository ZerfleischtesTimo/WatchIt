using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Debug;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Save;

/// <summary>
/// Speichern und Laden (GDD Kap. 12). Ein Spielstand (<c>save.slot</c>), nur der Host schreibt:
/// beim Aufwachen, alle <c>save.autosave_interval_s</c>, beim Verlassen der Sitzung und beim Schliessen des Fensters.
/// Geladen wird, wenn <see cref="LoadRequested"/> gesetzt ist (Menue «Fortsetzen» oder <c>--load</c>).
/// Automatisierte Laeufe (<c>--quit-after</c>) speichern nur mit <c>--save-dir=</c>, damit Tests nie den echten Stand anfassen.
/// </summary>
public partial class SaveService : Node
{
    private const string FileName = "save.json", TmpName = "save.tmp", BakName = "save.bak", PrevName = "save_prev.json", PhotoDir = "photos";

    private static readonly JsonSerializerOptions Json = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower, WriteIndented = true,
    };

    public static SaveService? Current { get; private set; }

    /// <summary>Die naechste Host-Sitzung laedt den Spielstand (setzt das Menue; <c>--load</c> wirkt gleich).</summary>
    public static bool LoadRequested { get; set; }

    /// <summary>Geladener Stand, der in dieser Sitzung gilt (null = neues Spiel).</summary>
    public static SaveData? Loaded { get; private set; }

    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath NodesPath = "../ResourceNodes";
    [Export] public NodePath EconomyPath = "../Economy";
    [Export] public NodePath FiresPath = "../Fires";
    [Export] public NodePath PlayersPath = "../Players";

    private InventoryService _inventory = null!;
    private ResourceNodes _nodes = null!;
    private EconomyService _economy = null!;
    private FireSystem _fires = null!;
    private Node _players = null!;
    /// <summary>Spieler, die gerade nicht da sind (aus dem geladenen Stand oder in dieser Sitzung gegangen).</summary>
    private readonly Dictionary<string, PlayerSave> _absent = new();
    private bool _started, _applying, _keptPrevious;
    private double _sinceSave;
    private int _lastSavedDay;

    /// <summary>Ordner des Spielstands. <c>--save-dir=</c> lenkt Tests um.</summary>
    public static string Dir =>
        CmdArgs.Has("save-dir") ? CmdArgs.Get("save-dir") : $"user://saves/{GameData.Tuning.S("save.slot")}";

    /// <summary>Darf diese Sitzung schreiben? Automatisierte Laeufe nur in einen eigenen Ordner.</summary>
    public static bool WritingAllowed => !CmdArgs.Has("no-save") && (!CmdArgs.Has("quit-after") || CmdArgs.Has("save-dir"));

    public static bool Exists => File.Exists(PathOf(FileName));

    /// <summary>Liest den Spielstand, ohne ihn anzuwenden (Menue-Anzeige). Null, wenn keiner da oder unlesbar ist.</summary>
    public static SaveData? Peek() => Read(out _);

    public override void _EnterTree()
    {
        Current = this;
        // Frueh laden: GameWorld setzt die Spieler beim Start an die gespeicherte Stelle.
        Loaded = null;
        if (!NetSession.Instance.IsHost || !(LoadRequested || CmdArgs.Has("load"))) return;
        Loaded = Read(out var problem);
        if (Loaded is null) GD.Print($"[Speichern] Kein Spielstand geladen: {problem}");
        else foreach (var (name, p) in Loaded.Players) _absent[name] = p;
    }

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _nodes = GetNode<ResourceNodes>(NodesPath);
        _economy = GetNode<EconomyService>(EconomyPath);
        _fires = GetNode<FireSystem>(FiresPath);
        _players = GetNode(PlayersPath);
        var session = NetSession.Instance;
        session.SessionStarted += OnSessionStarted;
        session.SessionEnding += OnSessionEnding;
        session.PlayerJoined += OnPlayerJoined;
        session.PlayerLeaving += OnPlayerLeaving;
        TimeService.Instance.DayChanged += OnDayChanged;
        DevConsole.Instance.Register("save", "save", "Speichert den Spielstand (nur Host)", _ =>
            Current is null ? "Kein Spiel aktiv." : Current.SaveNow("konsole") ? $"Gespeichert: {PathOf(FileName)}" : "Nicht gespeichert.");
    }

    public override void _ExitTree()
    {
        var session = NetSession.Instance;
        session.SessionStarted -= OnSessionStarted;
        session.SessionEnding -= OnSessionEnding;
        session.PlayerJoined -= OnPlayerJoined;
        session.PlayerLeaving -= OnPlayerLeaving;
        TimeService.Instance.DayChanged -= OnDayChanged;
        if (Current == this) Current = null;
    }

    public override void _Notification(int what)
    {
        if (what == NotificationWMCloseRequest) SaveNow("fenster");
    }

    public override void _Process(double delta)
    {
        if (!_started || !NetSession.Instance.IsHost) return;
        _sinceSave += delta;
        if (_sinceSave >= GameData.Tuning.F("save.autosave_interval_s")) SaveNow("auto");
    }

    /// <summary>Gespeicherte Lage eines Spielers (Host, beim Spawnen).</summary>
    public static (Vector3 Pos, float Yaw)? SavedSpawn(string name) =>
        Current is { } s && s._absent.TryGetValue(name, out var p)
            ? (new Vector3(p.Pos[0], p.Pos[1], p.Pos[2]), Mathf.DegToRad(p.YawDeg))
            : null;

    // ------------------------------------------------------------------ Laden

    private void OnSessionStarted()
    {
        if (!NetSession.Instance.IsHost) return;
        LoadRequested = false;
        if (Loaded is { } data) Apply(data);
        _lastSavedDay = TimeService.Instance.Day;
        _started = true;
    }

    private void Apply(SaveData data)
    {
        _applying = true;
        TimeService.Instance.Restore(data.World.Day, data.World.Hour);
        _economy.Restore(data.Progress.Trust, data.Progress.Credits, data.Progress.BestRank);
        if (data.Nodes.Count == _nodes.Nodes.Count) { _nodes.Restore(data.Nodes.Depleted); _nodes.RestoreHits(data.Nodes.Hits); }
        else GD.Print($"[Speichern] Sammelstellen nicht uebernommen: gespeichert {data.Nodes.Count}, jetzt {_nodes.Nodes.Count}");
        _fires.Restore(data.Fires);
        TreeFelling.Current?.Restore(data.Felled);
        Stockpile.Current?.Restore(data.Storage.Items);
        Build.CraftService.Current?.RestoreCooking(data.Storage.Cooking);
        World.Curios.Current?.Restore(data.Curios);
        Photo.PhotoService.Current?.Restore(data.Photos, PathOf(PhotoDir)); // vor den Teilen: die Bilderrahmen brauchen die Bilder
        // Erst die Teile, dann die Reparaturstellen: Die Stellen der Turmhuelle lesen ihren Stand aus den Teilen.
        // Alter Stand ohne Startteile (tower.parts fehlt): Huelle neu setzen, die gespeicherten Reparaturen darauf uebernehmen.
        Build.BuildService.Current?.Restore(data.Built, data.Tower.Parts);
        if (!data.Tower.Parts) GD.Print($"[Speichern] Alter Stand ohne Turmteile: Startteile neu gesetzt, {data.Tower.Repaired.Count} Reparaturen uebernommen");
        Build.TowerRepair.Current?.Restore(data.Tower.Repaired, shell: !data.Tower.Parts);
        Build.TowerRepair.Current?.RestoreBest(data.Tower.BestStage);
        DutyService.Current?.Restore(data.Duty);
        OrderService.Current?.Restore(data.Orders);
        QuestService.Current?.Restore(data.Quests);
        // Zuletzt: Was Rang und Turmstufe aus dem Stand schon oeffnen, gilt als Ausgangslage und wird nicht gemeldet.
        Build.UnlockService.Current?.Restore(data.Unlocks);
        Items.GroundItems.Current?.Restore(data.Ground);
        foreach (var peer in NetSession.Instance.Players.Keys.ToList()) OnPlayerJoined(peer);
        _applying = false;
        GD.Print($"[Speichern] Geladen: Tag {data.World.Day} {TimeService.Instance.ClockText}, " +
                 $"{data.Players.Count} Spieler, {data.Fires.Active.Count} Braende, Build {data.Build}");
    }

    /// <summary>Wer (wieder) beitritt, bekommt seinen Rucksack zurueck. Die Lage setzt GameWorld beim Spawnen.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || !NetSession.Instance.Players.TryGetValue(peer, out var name)) return;
        if (!_absent.Remove(name, out var saved)) return;
        _inventory.Restore(peer, saved.Inventory);
        ToolService.Current?.Restore(peer, saved.Tools);
        SurvivalService.Current?.Restore(peer, saved.Satiety);
    }

    // ------------------------------------------------------------------ Speichern

    private void OnPlayerLeaving(long peer)
    {
        if (NetSession.Instance.Players.TryGetValue(peer, out var name) && SnapshotPlayer(peer) is { } p) _absent[name] = p;
    }

    private void OnSessionEnding() => SaveNow("verlassen");

    private void OnDayChanged(int day)
    {
        if (!_started || _applying || day == _lastSavedDay) return;
        SaveNow("aufwachen");
    }

    private PlayerSave? SnapshotPlayer(long peer)
    {
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return null;
        var pos = player.GlobalPosition;
        return new PlayerSave
        {
            Pos = new[] { pos.X, pos.Y, pos.Z }, YawDeg = Mathf.RadToDeg(player.Rotation.Y),
            Inventory = _inventory.Of(peer).Items.ToDictionary(kv => kv.Key, kv => kv.Value),
            Tools = ToolService.Current?.Of(peer).ToList() ?? new List<string>(), Equipped = player.NetTool,
            Satiety = SurvivalService.Current?.Of(peer),
        };
    }

    private SaveData Snapshot()
    {
        var time = TimeService.Instance;
        var data = new SaveData
        {
            GameCode = GameData.Db.GameCode, Build = BuildInfo.Build, SavedUtc = DateTime.UtcNow.ToString("o"),
            World = new WorldSave { Day = time.Day, Hour = time.Hour },
            Progress = new ProgressSave { Trust = _economy.Trust, Credits = _economy.Credits, BestRank = _economy.BestRank },
            Nodes = new NodesSave { Count = _nodes.Nodes.Count, Depleted = _nodes.DepletedDays(), Hits = _nodes.HitStates() },
            Fires = _fires.Snapshot(),
            Tower = new TowerSave { Repaired = Build.TowerRepair.Current?.DoneIds.ToList() ?? new List<string>(), Parts = Build.BuildService.Current is not null,
                BestStage = Build.TowerRepair.Current?.BestStage ?? 0 },
            Storage = new StorageSave { Items = Stockpile.Current?.Snapshot() ?? new Dictionary<string, int>(),
                Cooking = Build.CraftService.Current?.SnapshotCooking() ?? new CookSave() },
            Duty = DutyService.Current?.Snapshot() ?? new DutySave(),
            Orders = OrderService.Current?.Snapshot() ?? new OrdersSave(),
            Quests = QuestService.Current?.Snapshot() ?? new QuestSave(),
            Built = Build.BuildService.Current?.Snapshot() ?? new List<BuiltSave>(),
            Unlocks = Build.UnlockService.Current?.Snapshot() ?? new UnlockSave(),
            Ground = Items.GroundItems.Current?.Snapshot() ?? new List<GroundSave>(),
            Felled = TreeFelling.Current?.Snapshot() ?? new List<int[]>(),
            Curios = World.Curios.Current?.Snapshot() ?? new List<string>(),
            Photos = Photo.PhotoService.Current?.Snapshot(PathOf(PhotoDir)) ?? new List<PhotoSave>(),
        };
        foreach (var (name, p) in _absent) data.Players[name] = p;
        foreach (var (peer, name) in NetSession.Instance.Players)
            if (SnapshotPlayer(peer) is { } p) data.Players[name] = p;
        return data;
    }

    /// <summary>Host: schreibt den Spielstand. Rueckgabe = geschrieben.</summary>
    public bool SaveNow(string reason)
    {
        if (!_started || !NetSession.Instance.IsHost || !TimeService.Instance.Running || !WritingAllowed) return false;
        try
        {
            var data = Snapshot();
            Directory.CreateDirectory(PathOf(""));
            var file = PathOf(FileName);
            // Ein neues Spiel ueberschreibt den alten Stand nicht spurlos: einmal als save_prev.json behalten.
            if (Loaded is null && !_keptPrevious && File.Exists(file)) File.Copy(file, PathOf(PrevName), overwrite: true);
            _keptPrevious = true;
            // Atomar: erst daneben schreiben, dann tauschen. save.bak ist der Stand davor.
            File.WriteAllText(PathOf(TmpName), JsonSerializer.Serialize(data, Json));
            if (File.Exists(file)) File.Copy(file, PathOf(BakName), overwrite: true);
            File.Move(PathOf(TmpName), file, overwrite: true);
            _sinceSave = 0;
            _lastSavedDay = data.World.Day;
            _inventory.ShowLocal(Tr("HUD_SAVED"));
            GD.Print($"[Speichern] Tag {data.World.Day} {TimeService.Instance.ClockText} ({reason}): {data.Players.Count} Spieler, " +
                     $"{data.Nodes.Depleted.Count} geleerte Stellen, {data.Fires.Active.Count} Braende, {data.Built.Count} gebaute Teile");
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or JsonException)
        {
            GD.PushError($"[Speichern] Fehlgeschlagen: {e.Message}");
            return false;
        }
    }

    // ------------------------------------------------------------------ Datei

    private static string PathOf(string name) => ProjectSettings.GlobalizePath(Dir.TrimEnd('/') + "/" + name);

    private static SaveData? Read(out string problem)
    {
        problem = "keine Datei";
        var file = PathOf(FileName);
        if (!File.Exists(file)) return null;
        try
        {
            var data = FromJson(File.ReadAllText(file));
            problem = Check(data);
            return problem.Length == 0 ? data : null;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or JsonException)
        {
            problem = e.Message;
            return null;
        }
    }

    /// <summary>Leerer Text = Spielstand ist verwendbar.</summary>
    public static string Check(SaveData? data)
    {
        if (data is null) return "leer";
        if (data.GameCode != GameData.Db.GameCode) return $"fremdes Spiel '{data.GameCode}'";
        if (data.SaveVersion != SaveData.CurrentVersion) return $"Version {data.SaveVersion}, erwartet {SaveData.CurrentVersion}";
        if (data.World.Day < 1 || data.World.Hour is < 0f or >= 24f) return "Tag oder Uhrzeit ungueltig";
        if (data.Players.Values.Any(p => p.Pos.Length != 3)) return "Spielerlage ungueltig";
        if (data.Fires.Active.Any(f => f.Pos.Length != 3)) return "Brandlage ungueltig";
        if (data.Built.Any(b => b.Pos.Length != 3)) return "Lage eines gebauten Teils ungueltig";
        return "";
    }

    /// <summary>Fuer den Selbsttest: einmal schreiben und wieder lesen.</summary>
    public static SaveData? RoundTrip(SaveData data) => JsonSerializer.Deserialize<SaveData>(JsonSerializer.Serialize(data, Json), Json);

    /// <summary>Einen Spielstand aus Text lesen; Materialien aelterer Staende werden dabei umgerechnet (<see cref="SaveMigration"/>).</summary>
    public static SaveData? FromJson(string json)
    {
        var data = JsonSerializer.Deserialize<SaveData>(json, Json);
        if (data is not null) SaveMigration.Apply(data, GameData.Db);
        return data;
    }
}
