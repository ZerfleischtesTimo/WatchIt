using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;

namespace SmokeSpotters.Build;

/// <summary>Reine Regeln der Gemuetlichkeit (docs/plan_basebuilding.md, Abschnitt 5; <c>tuning.json</c> → <c>cozy</c>), im Selbsttest geprueft.</summary>
public static class CozyRules
{
    /// <summary>Punkte eines Stuecks: bei Moebeln <c>comfort</c>, bei Bauteilen <c>comfort</c> oder der Wert ihrer Kategorie.</summary>
    public static int Points(GameDb db, Tuning t, string id)
    {
        if (db.FurnitureById.TryGetValue(id, out var furniture)) return furniture.Comfort;
        if (!db.PartById.TryGetValue(id, out var part) || part.Core) return 0;
        return part.Comfort ?? (t.Has($"cozy.part_points.{part.Category}") ? t.I($"cozy.part_points.{part.Category}") : 0);
    }

    /// <summary>So viele gleiche Stuecke zaehlen hoechstens.</summary>
    public static int Cap(GameDb db, Tuning t, string id) => t.I(db.FurnitureById.ContainsKey(id) ? "cozy.furniture_per_kind" : "cozy.parts_per_kind");

    /// <summary>
    /// Was zaehlt: Selbstgebautes in Ordnung. Die Startteile des Turms (mit <c>Tag</c>) und Kaputtes zaehlen nicht, sonst waere die
    /// Station schon am ersten Tag gemuetlich.
    /// </summary>
    public static Dictionary<string, int> Counts(IEnumerable<Placed> pieces) =>
        pieces.Where(p => p.Tag.Length == 0 && p.State == PartState.Ok).GroupBy(p => p.Id).ToDictionary(g => g.Key, g => g.Count());

    public static int Score(GameDb db, Tuning t, IReadOnlyDictionary<string, int> counts) =>
        counts.Sum(kv => Points(db, t, kv.Key) * Math.Min(kv.Value, Cap(db, t, kv.Key)));

    public static int Stages(Tuning t) => t.Count("cozy.stages");

    /// <summary>Stufe 0 (keine) bis <see cref="Stages"/>.</summary>
    public static int Stage(Tuning t, int score) => Enumerable.Range(0, Stages(t)).Count(i => score >= t.I($"cozy.stages.{i}"));

    /// <summary>Punkte bis zur naechsten Stufe (0 = hoechste erreicht).</summary>
    public static int Missing(Tuning t, int score) => Stage(t, score) is var s && s < Stages(t) ? t.I($"cozy.stages.{s}") - score : 0;

    public static string NameKey(int stage) => $"COZY_STAGE_{stage}";

    /// <summary>Wert einer Wirkung (<c>hunger_mult</c>, <c>sleep_hunger_mult</c>, <c>rested_regen_mult</c>, <c>duty_trust</c>, <c>birds_mult</c>) auf einer Stufe.</summary>
    public static float Effect(Tuning t, string name, int stage) => t.F($"cozy.{name}.{Math.Clamp(stage, 0, Stages(t))}");

    /// <summary>Was am meisten bringt: Kennungen mit den Punkten, die ein weiteres Stueck gibt, das Beste zuerst.</summary>
    public static List<(string Id, int Gain)> Suggest(GameDb db, Tuning t, IEnumerable<string> open, IReadOnlyDictionary<string, int> counts, int max) =>
        open.Select(id => (Id: id, Gain: Gain(db, t, id, counts))).Where(x => x.Gain > 0).OrderByDescending(x => x.Gain).ThenBy(x => x.Id, StringComparer.Ordinal).Take(max).ToList();

    /// <summary>Punkte, die ein weiteres Stueck bringt (0 = davon steht schon genug).</summary>
    public static int Gain(GameDb db, Tuning t, string id, IReadOnlyDictionary<string, int> counts) =>
        counts.GetValueOrDefault(id) < Cap(db, t, id) ? Points(db, t, id) : 0;
}

/// <summary>
/// Gemuetlichkeit der ganzen Station (Turm und Platz). Jeder Peer rechnet sie aus den gesetzten Teilen, also ueberall gleich und ohne
/// eigenen Spielstand. Wirkung: weniger Hunger (Host, <see cref="Player.SurvivalService"/>), mehr Ausdauer am Tag nach einer Nacht im Bett,
/// etwas Vertrauen zum Tagesdienst (<see cref="DutyService"/>), mehr Voegel. Haengt als Kind am <see cref="BuildService"/>.
/// </summary>
public partial class CozyService : Node
{
    public static CozyService? Current { get; private set; }

    public int Score { get; private set; }
    public int Stage { get; private set; }
    public IReadOnlyDictionary<string, int> Counts { get; private set; } = new Dictionary<string, int>();

    /// <summary>Die Stufe hat sich geaendert (jeder Peer).</summary>
    public event Action? StageChanged;

    private BuildService _build = null!;
    private World.SleepService? _sleep;
    private bool _dirty = true, _quiet = true;
    private int _best, _restedDay = -1, _restedStage;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _build = GetParent<BuildService>();
        _build.Changed += OnBuildChanged;
        Callable.From(() =>
        {
            if (!IsInsideTree() || World.SleepService.Current is not { } sleep) return;
            _sleep = sleep;
            sleep.NightSlept += OnNightSlept;
        }).CallDeferred();
    }

    public override void _ExitTree()
    {
        _build.Changed -= OnBuildChanged;
        if (_sleep is not null) _sleep.NightSlept -= OnNightSlept;
        if (Current == this) Current = null;
    }

    private void OnBuildChanged() => _dirty = true;

    /// <summary>Etwas ausser den Teilen zaehlt neu (Fundstuecke im Regal).</summary>
    public void Recount() => _dirty = true;

    /// <summary>Ein ganzer Stand kommt (Laden, Beitritt): Was schon erreicht war, wird nicht gemeldet.</summary>
    public void Baseline() => (_quiet, _dirty) = (true, true);

    public override void _Process(double delta)
    {
        if (!_dirty) return;
        Refresh();
    }

    /// <summary>Jetzt rechnen, falls sich seit dem letzten Bild etwas geaendert hat (das Baumenue zeichnet im selben Bild).</summary>
    public void Refresh()
    {
        if (!_dirty) return;
        _dirty = false;
        var t = GameData.Tuning;
        Counts = CozyRules.Counts(_build.Pieces);
        var before = Stage;
        Score = CozyRules.Score(GameData.Db, t, Counts) + World.CurioRules.Comfort(GameData.Db, t, World.Curios.Current?.Found.Count ?? 0, Counts);
        Stage = CozyRules.Stage(t, Score);
        if (Stage != before) GD.Print($"[Gemuetlich] Stufe {Stage} mit {Score} Punkten");
        // Nur eine neue Bestmarke melden, nicht jedes Ab- und Wiederaufbauen.
        if (Stage > _best && !_quiet) Items.InventoryService.Current?.ShowLocal(string.Format(Tr("HUD_COZY_REACHED"), Tr(CozyRules.NameKey(Stage)), EffectText(Stage)));
        _best = _quiet ? Stage : Math.Max(_best, Stage);
        _quiet = false;
        if (Stage != before) StageChanged?.Invoke();
    }

    // ------------------------------------------------------------------ Wirkung

    /// <summary>Faktor auf den Hunger, wach oder im Schlaf.</summary>
    public float HungerFactor(bool sleeping) => CozyRules.Effect(GameData.Tuning, sleeping ? "sleep_hunger_mult" : "hunger_mult", Stage);

    /// <summary>Zusaetzliches Vertrauen zum Tagesdienst.</summary>
    public int DutyTrust => Mathf.RoundToInt(CozyRules.Effect(GameData.Tuning, "duty_trust", Stage));

    /// <summary>Faktor auf die Zahl der Voegel.</summary>
    public float BirdsFactor => CozyRules.Effect(GameData.Tuning, "birds_mult", Stage);

    /// <summary>Ausgeruht: Am Tag nach einer durchgeschlafenen Nacht kommt die Ausdauer schneller zurueck.</summary>
    public float RegenFactor => _restedDay == TimeService.Instance.Day ? CozyRules.Effect(GameData.Tuning, "rested_regen_mult", _restedStage) : 1f;

    private void OnNightSlept(int day)
    {
        if (!NetSession.Instance.IsHost) return;
        Rested(day, Stage);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Rested, day, Stage);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Rested(int day, int stage)
    {
        (_restedDay, _restedStage) = (day, stage);
        if (stage > 0) GD.Print($"[Gemuetlich] Ausgeruht am Tag {day} (Stufe {stage})");
    }

    // ------------------------------------------------------------------ Texte

    /// <summary>Wirkung einer Stufe in Worten («Hunger −10 %, Ausdauer nach dem Schlafen +15 %, Zentrale +1 Vertrauen»).</summary>
    public string EffectText(int stage)
    {
        var t = GameData.Tuning;
        var parts = new List<string>();
        int Percent(string name) => Mathf.RoundToInt((CozyRules.Effect(t, name, stage) - 1f) * 100f);
        if (Percent("hunger_mult") is not 0 and var hunger) parts.Add(string.Format(Tr("COZY_EFFECT_HUNGER"), -hunger));
        if (Percent("rested_regen_mult") is not 0 and var regen) parts.Add(string.Format(Tr("COZY_EFFECT_REST"), regen));
        if (CozyRules.Effect(t, "duty_trust", stage) is > 0f and var trust) parts.Add(string.Format(Tr("COZY_EFFECT_TRUST"), trust));
        return string.Join(", ", parts);
    }

    /// <summary>Zeile im Baumenue: Stufe, Punkte, was zur naechsten fehlt und womit es am schnellsten geht.</summary>
    public string MenuText()
    {
        Refresh();
        var (db, t) = (GameData.Db, GameData.Tuning);
        var text = string.Format(Tr("COZY_NOW"), Tr(CozyRules.NameKey(Stage)), Score);
        if (CozyRules.Missing(t, Score) is not (> 0 and var missing)) return $"{text} · {Tr("COZY_TOP")}";
        text += " · " + string.Format(Tr("COZY_NEXT"), missing, Tr(CozyRules.NameKey(Stage + 1)));
        var open = BuildCatalog.Open(db, _build.Entries, _build.Context());
        var tips = CozyRules.Suggest(db, t, open, Counts, t.I("cozy.tips")).Select(x => $"{Tr(BuildCatalog.Find(_build.Entries, x.Id)!.NameKey)} +{x.Gain}").ToList();
        return tips.Count > 0 ? $"{text}\n{string.Format(Tr("COZY_TIPS"), string.Join(", ", tips))}" : text;
    }

    /// <summary>Zeile im Tooltip einer Kachel (leer = bringt nichts).</summary>
    public string TileText(string id)
    {
        if (CozyRules.Points(GameData.Db, GameData.Tuning, id) <= 0) return "";
        var gain = CozyRules.Gain(GameData.Db, GameData.Tuning, id, Counts);
        return gain > 0 ? string.Format(Tr("COZY_TILE"), gain) : Tr("COZY_TILE_FULL");
    }
}
