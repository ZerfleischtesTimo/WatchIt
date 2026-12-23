using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Debug;
using SmokeSpotters.Items;
using SmokeSpotters.Net;

namespace SmokeSpotters.Player;

/// <summary>
/// Hunger (GDD Kap. 04/08, <c>tuning.json</c> → <c>survival</c>). Der Host fuehrt die Saettigung je Spieler: Sie sinkt
/// mit der Spielzeit (wach schneller als im Schlaf, im Schlaf nicht unter <c>sleep_satiety_floor</c>) und steigt durch
/// Essen aus der Hand. Jeder Spieler bekommt nur den eigenen Stand, und nur, wenn er sich um einen ganzen Punkt
/// oder um eine Stufe aendert. Folgen (mild, kein Tod): hungrig = Ausdauer kommt langsamer zurueck, schwach = dazu
/// langsamer gehen, leer = staerkste Stufe und nach <c>zero_to_faint_s</c> die Ohnmacht (<c>SurvivalService.Faint.cs</c>).
/// <b>Essen:</b> Nahrung in der Hotbar waehlen und «benutzen» druecken; der Host prueft Besitz und nimmt ein Stueck.
/// Was laut Daten gekocht wird (<c>cook_to</c>), ist roh nicht essbar; gekocht wird am Lagerfeuer
/// (<see cref="Build.CraftService.CookRecipes"/>), das Ergebnis ist normale Nahrung mit eigenem Naehrwert.
/// </summary>
public partial class SurvivalService : Node
{
    private const float MinutesPerHour = 60f;

    /// <summary>Hungerstufen, von satt bis leer. Hoeher = schlimmer.</summary>
    public enum Stage { Fed, Hungry, Weak, Starving }

    public static SurvivalService? Current { get; private set; }

    [Export] public NodePath InventoryPath = "../Inventory";

    /// <summary>Saettigung des lokalen Spielers, wie sie der Host zuletzt geschickt hat.</summary>
    public float LocalSatiety { get; private set; }
    public Stage LocalStage { get; private set; } = Stage.Fed;
    /// <summary>Faktor auf die Erholung der Ausdauer des lokalen Spielers (1 = satt).</summary>
    public float LocalRegenFactor { get; private set; } = 1f;
    /// <summary>Faktor auf das Tempo des lokalen Spielers (1 = satt).</summary>
    public float LocalMoveFactor { get; private set; } = 1f;
    public event Action? Changed;

    // nur Host: wahrer Stand und der zuletzt geschickte
    private readonly Dictionary<long, float> _byPeer = new();
    private readonly Dictionary<long, float> _sent = new();
    private InventoryService _inventory = null!;
    private float _botWait;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        LocalSatiety = GameData.Tuning.F("survival.satiety_max");
        var session = NetSession.Instance;
        session.PlayerJoined += OnPlayerJoined;
        session.PlayerLeft += OnPlayerLeft;
        GameData.Instance.Reloaded += RefreshLocal;
        if (session.IsHost)
            foreach (var peer in session.Players.Keys) OnPlayerJoined(peer);
        DevConsole.Instance.Register("hunger", "hunger <wert>", "Setzt die eigene Saettigung (nur Host)", args =>
        {
            if (Current is null || !NetSession.Instance.IsHost) return "Nur der Host kann die Saettigung setzen.";
            if (args.Length == 0 || !args[0].IsValidFloat()) return $"Saettigung {Current.LocalSatiety:0}";
            Current.Set(Current.Multiplayer.GetUniqueId(), args[0].ToFloat());
            return $"Saettigung {Current.LocalSatiety:0}";
        });
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        NetSession.Instance.PlayerLeft -= OnPlayerLeft;
        GameData.Instance.Reloaded -= RefreshLocal;
        if (Current == this) Current = null;
    }

    // ------------------------------------------------------------------ Reine Regeln (Selbsttest)

    /// <summary>Saettigung nach <paramref name="hours"/> Spielstunden. Unter <paramref name="floor"/> sinkt sie nicht (Schlaf); wer schon darunter liegt, bleibt, wo er ist.</summary>
    public static float Decayed(float satiety, float hours, float perHour, float floor) =>
        satiety <= floor ? satiety : Mathf.Max(floor, satiety - Mathf.Max(hours, 0f) * perHour);

    /// <summary>Saettigung nach dem Essen, gedeckelt auf das Maximum.</summary>
    public static float Eaten(float satiety, int gain, float max) => Mathf.Min(max, satiety + gain);

    /// <summary>Satt genug, dass die Anzeige das Maximum zeigt: Essen waere verschwendet.</summary>
    public static bool IsFull(float satiety, float max) => Mathf.RoundToInt(satiety) >= Mathf.RoundToInt(max);

    public static Stage StageOf(Tuning t, float satiety) =>
        satiety <= 0f ? Stage.Starving
        : satiety < t.F("survival.weak_threshold") ? Stage.Weak
        : satiety < t.F("survival.hungry_threshold") ? Stage.Hungry
        : Stage.Fed;

    /// <summary>Faktor auf die Erholung der Ausdauer je Stufe.</summary>
    public static float RegenFactor(Tuning t, Stage stage) => stage switch
    {
        Stage.Hungry => t.F("survival.hungry_stamina_regen_mult"),
        Stage.Weak => t.F("survival.weak_stamina_regen_mult"),
        Stage.Starving => t.F("survival.starving_stamina_regen_mult"),
        _ => 1f,
    };

    /// <summary>Faktor auf das Tempo je Stufe (GDD Kap. 08: schwach × <c>weak_move_mult</c>).</summary>
    public static float MoveFactor(Tuning t, Stage stage) => stage >= Stage.Weak ? t.F("survival.weak_move_mult") : 1f;

    /// <summary>Nahrung zu einer Kennung (null = keine Nahrung).</summary>
    public static FoodDef? FoodOf(GameDb db, string id) => db.Materials.Food.FirstOrDefault(f => f.Id == id);

    /// <summary>Wird laut Daten erst gekocht (<c>cook_to</c>): roh nicht essbar.</summary>
    public static bool NeedsCooking(FoodDef food) => food.CookTo is { Length: > 0 };

    public static bool IsEdible(GameDb db, string id) => FoodOf(db, id) is { } food && !NeedsCooking(food);

    /// <summary>Meldung beim Erreichen einer Stufe (leer = keine).</summary>
    public static string StageKey(Stage stage) => stage == Stage.Fed ? "" : "HUD_HUNGER_" + stage.ToString().ToUpperInvariant();

    // ------------------------------------------------------------------ Host: Verbrauch

    public override void _Process(double delta)
    {
        if (CmdArgs.Has("bot-eat")) BotEat((float)delta);
        if (!NetSession.Instance.IsHost) return;
        var hours = TimeService.Instance.GameMinutesFor(delta) / MinutesPerHour;
        if (hours <= 0f || _byPeer.Count == 0) return;
        var t = GameData.Tuning;
        var (awake, asleep, floor) = (t.F("survival.satiety_decay_per_game_hour_awake"),
            t.F("survival.satiety_decay_per_game_hour_sleep"), t.F("survival.sleep_satiety_floor"));
        foreach (var peer in _byPeer.Keys.ToList())
        {
            var sleeping = World.SleepService.Current?.IsSleeping(peer) == true;
            var cozy = Build.CozyService.Current?.HungerFactor(sleeping) ?? 1f;
            Set(peer, Decayed(_byPeer[peer], hours, (sleeping ? asleep : awake) * cozy, sleeping ? floor : 0f));
        }
        TickFaint(hours);
    }

    /// <summary>Host: Saettigung eines Spielers (null = unbekannter Spieler). Fuer Spielstand und Tests.</summary>
    public float? Of(long peer) => _byPeer.TryGetValue(peer, out var v) ? v : null;

    /// <summary>Host: Saettigung setzen. Geschickt wird nur bei einem neuen ganzen Punkt oder einer neuen Stufe.</summary>
    private void Set(long peer, float value, bool force = false)
    {
        var t = GameData.Tuning;
        value = Mathf.Clamp(value, 0f, t.F("survival.satiety_max"));
        _byPeer[peer] = value;
        if (!force && _sent.TryGetValue(peer, out var sent) &&
            Mathf.FloorToInt(sent) == Mathf.FloorToInt(value) && StageOf(t, sent) == StageOf(t, value)) return;
        _sent[peer] = value;
        if (peer == Multiplayer.GetUniqueId()) Apply(value);
        else RpcId(peer, MethodName.Apply, value);
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost) return;
        var t = GameData.Tuning;
        // Dev/Test: --hunger=<wert> ist der Startwert jedes Spielers.
        var start = OS.IsDebugBuild() && CmdArgs.Has("hunger") ? CmdArgs.GetFloat("hunger", t.F("survival.satiety_start")) : t.F("survival.satiety_start");
        Set(peer, _byPeer.TryGetValue(peer, out var known) ? known : start, force: true);
    }

    private void OnPlayerLeft(long peer)
    {
        _byPeer.Remove(peer);
        _sent.Remove(peer);
        _zeroFor.Remove(peer);
    }

    /// <summary>Host: Saettigung aus einem Spielstand uebernehmen. Staende ohne das Feld behalten den Startwert.</summary>
    public void Restore(long peer, float? satiety)
    {
        if (!NetSession.Instance.IsHost || satiety is not { } value) return;
        Set(peer, value, force: true);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Apply(float satiety)
    {
        var before = LocalStage;
        LocalSatiety = satiety;
        RefreshLocal();
        // Nur wenn es schlimmer wird: Wer isst, braucht keinen Hinweis.
        if (LocalStage > before) _inventory.ShowLocal(Tr(StageKey(LocalStage)));
    }

    private void RefreshLocal()
    {
        var t = GameData.Tuning;
        LocalStage = StageOf(t, LocalSatiety);
        LocalRegenFactor = RegenFactor(t, LocalStage);
        LocalMoveFactor = MoveFactor(t, LocalStage);
        Changed?.Invoke();
    }

    // ------------------------------------------------------------------ Essen

    /// <summary>Nahrung, die der lokale Spieler in der Hotbar gewaehlt hat (leer = keine).</summary>
    public string LocalFood =>
        ToolService.Current?.Selected is { Length: > 0 } id && FoodOf(GameData.Db, id) is not null ? id : "";

    public override void _UnhandledInput(InputEvent e)
    {
        if (!e.IsActionPressed(InputSetup.Use)) return;
        if (OrderService.Current?.MenuOpen == true || Build.CraftService.Current?.MenuOpen == true) return;
        if (Input.MouseMode != Input.MouseModeEnum.Captured || World.SleepService.Current?.LocalSleeping == true) return;
        // Wer gerade auf einen Baum oder Fels schlaegt (linke Maustaste), isst nicht nebenbei.
        if (GetTree().GetNodesInGroup("local_interactor").Count > 0 &&
            GetTree().GetFirstNodeInGroup("local_interactor") is Interactor { Target.Repeat: true }) return;
        EatSelected();
    }

    /// <summary>Lokaler Spieler isst, was er in der Hand hat. Rohes meldet sich gleich hier, den Rest prueft der Host.</summary>
    private void EatSelected()
    {
        var id = LocalFood;
        if (id.Length == 0) return;
        if (!IsEdible(GameData.Db, id)) _inventory.ShowLocal(Tr("HUD_EAT_RAW"));
        else if (NetSession.Instance.IsHost) Eat(Multiplayer.GetUniqueId(), id);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.EatRequest, id);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void EatRequest(string id)
    {
        if (NetSession.Instance.IsHost) Eat(Multiplayer.GetRemoteSenderId(), id);
    }

    private void Eat(long peer, string id)
    {
        if (FoodOf(GameData.Db, id) is not { } food || !_byPeer.TryGetValue(peer, out var before)) return;
        if (NeedsCooking(food))
        {
            _inventory.Tell(peer, "HUD_EAT_RAW");
            return;
        }
        if (_inventory.Of(peer).Count(id) < 1) return;
        var max = GameData.Tuning.F("survival.satiety_max");
        if (IsFull(before, max))
        {
            _inventory.Tell(peer, "HUD_EAT_FULL");
            return;
        }
        if (!_inventory.Take(peer, id, 1)) return;
        var after = Eaten(before, food.Satiety, max);
        GD.Print(FormattableString.Invariant($"[Essen] Peer {peer} isst {id}: +{after - before:0.#}, Saettigung {after:0.#}"));
        Set(peer, after, force: true);
        var gain = Mathf.RoundToInt(after - before);
        if (peer == Multiplayer.GetUniqueId()) Ate(id, gain);
        else RpcId(peer, MethodName.Ate, id, gain);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Ate(string id, int gain)
    {
        if (FoodOf(GameData.Db, id) is { } food) _inventory.ShowLocal(string.Format(Tr("HUD_ATE"), Tr(food.NameKey), gain));
    }

    /// <summary>Test-Bot: <c>--bot-eat=&lt;kennung&gt;</c> waehlt die Nahrung in der Hotbar und isst alle <c>--bot-eat-s</c> (2 s) ein Stueck, solange vorhanden.</summary>
    private void BotEat(float dt)
    {
        _botWait -= dt;
        var id = CmdArgs.Get("bot-eat");
        if (_botWait > 0f || _inventory.Local.Count(id) < 1 || ToolService.Current?.Select(id) != true) return;
        _botWait = CmdArgs.GetFloat("bot-eat-s", 2f);
        EatSelected();
    }

    /// <summary>Saettigung des lokalen Spielers, gerundet (Testausgabe).</summary>
    public string Describe() => Mathf.RoundToInt(LocalSatiety).ToString();
}
