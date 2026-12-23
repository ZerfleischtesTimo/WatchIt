using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;

namespace SmokeSpotters.Player;

/// <summary>
/// Ohnmacht durch Hunger (GDD Kap. 01 und 04, <c>tuning.json</c> → <c>survival.zero_to_faint_s</c>, <c>penalties.faint</c>).
/// Der Host zaehlt je Spieler, wie lange die Saettigung auf 0 steht (Echtsekunden bei normalem Tempo, mit dem Zeitraffer
/// schneller; wer schlaeft, wird nicht ohnmaechtig, sein Zaehler steht). Nach <c>zero_to_faint_s</c>: Log
/// <c>[Hunger] Peer N ohnmaechtig</c>, Strafe laut <c>penalties.faint</c> (Anteil der getragenen Materialien weg, abgerundet;
/// Nahrung und Werkzeuge bleiben; Vertrauen; Uhr vor; Saettigung auf <c>satiety_after</c>), und der Spieler setzt sich
/// selbst ans Feldbett (Bewegung ist client-autoritativ). Sein HUD blendet kurz schwarz (<see cref="FaintVeil"/>).
/// Noch nicht umgesetzt: Fuettern durch Mitspieler (<c>survival.revive_window_s</c>).
/// </summary>
public partial class SurvivalService
{
    private const float SecondsPerMinute = 60f;

    /// <summary>Der lokale Spieler ist eben ohnmaechtig geworden (HUD: schwarzer Schleier).</summary>
    public event Action? Fainted;

    // nur Host: so lange steht die Saettigung schon auf 0 (Sekunden)
    private readonly Dictionary<long, float> _zeroFor = new();

    // ------------------------------------------------------------------ Reine Regeln (Selbsttest)

    /// <summary>
    /// Zaehler der Ohnmacht einen Schritt weiter: Ueber 0 Saettigung faengt er neu an, im Schlaf steht er, sonst laeuft er
    /// bis <paramref name="limit"/>. Dann <c>Faint</c> = wahr und der Zaehler beginnt wieder bei 0.
    /// </summary>
    public static (float Timer, bool Faint) FaintTick(float timer, float satiety, bool sleeping, float seconds, float limit)
    {
        if (satiety > 0f) return (0f, false);
        if (sleeping) return (timer, false);
        timer += Mathf.Max(seconds, 0f);
        return timer >= limit ? (0f, true) : (timer, false);
    }

    /// <summary>So viele Stueck eines Stapels gehen bei der Ohnmacht verloren (abgerundet).</summary>
    public static int FaintLoss(int count, float share) => Mathf.Clamp(Mathf.FloorToInt(count * share + 0.0001f), 0, Mathf.Max(count, 0));

    /// <summary>Was vom Rucksack verloren geht: nur Material (keine Nahrung), je Stapel <see cref="FaintLoss"/>.</summary>
    public static Dictionary<string, int> FaintLosses(GameDb db, IReadOnlyDictionary<string, int> items, float share) =>
        items.Where(kv => db.MaterialById.ContainsKey(kv.Key))
            .Select(kv => (kv.Key, Lost: FaintLoss(kv.Value, share)))
            .Where(x => x.Lost > 0)
            .ToDictionary(x => x.Key, x => x.Lost);

    /// <summary>Deckkraft des Schleiers (0..1) nach <paramref name="elapsed"/> Sekunden: einblenden, dunkel halten, ausblenden.</summary>
    public static float FaintVeil(float elapsed, float fade, float dark)
    {
        if (elapsed < 0f || elapsed >= fade + dark + fade) return 0f;
        if (elapsed < fade) return fade > 0f ? elapsed / fade : 1f;
        if (elapsed < fade + dark) return 1f;
        return fade > 0f ? 1f - (elapsed - fade - dark) / fade : 0f;
    }

    /// <summary>Dauer des ganzen Schleiers.</summary>
    public static float FaintVeilLength(float fade, float dark) => fade + dark + fade;

    /// <summary>Wo man aufwacht: neben dem Feldbett (rechte Laengsseite, im Zelt der Teppich), <paramref name="side"/> von seiner Mitte, um <paramref name="lift"/> ueber dem Boden.</summary>
    public static Vector3 FaintWakePoint(Transform3D cot, float side, float lift) => cot * new Vector3(side, lift, 0f);

    // ------------------------------------------------------------------ Host

    /// <summary>Host: Zaehler aller Spieler um <paramref name="gameHours"/> weiterfuehren, wer die Grenze erreicht, wird ohnmaechtig.</summary>
    private void TickFaint(float gameHours)
    {
        var t = GameData.Tuning;
        // Ohnmacht ist ein offener User-Entscheid (GDD Kap. 04): gebaut, aber nur mit survival.faint_enabled oder --faint-s aktiv.
        if (!t.B("survival.faint_enabled") && !(OS.IsDebugBuild() && CmdArgs.Has("faint-s"))) return;
        // Dev/Test: --faint-s=<sekunden> verkuerzt die Frist.
        var limit = OS.IsDebugBuild() && CmdArgs.Has("faint-s") ? CmdArgs.GetFloat("faint-s", t.F("survival.zero_to_faint_s")) : t.F("survival.zero_to_faint_s");
        var seconds = gameHours * MinutesPerHour * t.F("time.real_s_per_game_min");
        foreach (var peer in _byPeer.Keys.ToList())
        {
            var sleeping = World.SleepService.Current?.IsSleeping(peer) == true;
            var (timer, faint) = FaintTick(_zeroFor.GetValueOrDefault(peer), _byPeer[peer], sleeping, seconds, limit);
            _zeroFor[peer] = timer;
            if (faint) Faint(peer);
        }
    }

    private void Faint(long peer)
    {
        var t = GameData.Tuning;
        const string p = "penalties.faint";
        var lost = FaintLosses(GameData.Db, _inventory.Of(peer).Items, t.F($"{p}.carried_material_loss"));
        if (lost.Count > 0) _inventory.TakeAll(peer, lost);
        var (trust, hours, satiety) = (t.I($"{p}.trust_loss"), t.F($"{p}.time_skip_game_hours"), t.F($"{p}.satiety_after"));
        GD.Print(FormattableString.Invariant(
            $"[Hunger] Peer {peer} ohnmaechtig: verliert {(lost.Count == 0 ? "-" : string.Join(",", lost.OrderBy(kv => kv.Key).Select(kv => $"{kv.Key}={kv.Value}")))}, Vertrauen -{trust}, Uhr +{hours:0.#} h, Saettigung {satiety:0.#}"));
        GetNodeOrNull<Fires.EconomyService>("../Economy")?.Add(-trust, 0);
        if (hours > 0f) TimeService.Instance.SetHour(TimeService.Instance.Hour + hours);
        Set(peer, satiety, force: true);
        if (peer == Multiplayer.GetUniqueId()) FaintLocal();
        else RpcId(peer, MethodName.FaintLocal);
    }

    /// <summary>Beim Betroffenen: ans Feldbett (ohne Bett an den Startpunkt), Schleier und Hinweis.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void FaintLocal()
    {
        var t = GameData.Tuning;
        if (GetNodeOrNull<PlayerController>($"../Players/{Multiplayer.GetUniqueId()}") is { } me)
            me.TeleportTo(World.SleepService.Current?.StartCot is { } cot
                ? FaintWakePoint(cot.GlobalTransform, t.F("survival.faint_wake_side_m"), t.F("survival.faint_wake_lift_m"))
                : me.SpawnPoint);
        Fainted?.Invoke();
        _inventory.ShowLocal(Tr("HUD_FAINTED"));
    }
}
