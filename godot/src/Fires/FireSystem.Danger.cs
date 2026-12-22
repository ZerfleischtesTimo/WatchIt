using System;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;

namespace SmokeSpotters.Fires;

/// <summary>
/// Gefahrenstufe des Tages (GDD Kap. 03). Der Host bestimmt sie beim Tageswechsel aus Tag und <c>fire.danger_seed</c>
/// (<see cref="FireRules.DangerOf"/>), schickt sie allen und Nachzueglern und sagt sie am Morgen an.
/// Kein Zustand im Spielstand: der Tag bestimmt die Stufe.
/// </summary>
public partial class FireSystem
{
    /// <summary>Gefahrenstufe heute, 1..<see cref="FireRules.DangerMax"/>; 0, solange noch keine bekannt ist.</summary>
    public int Danger { get; private set; }
    public event Action? DangerChanged;

    // nur Host
    private int _dangerDay;
    private DangerTable? _dangerTable;

    /// <summary>Host: Stufe fuer den Tag festlegen, wenn er gewechselt hat. Der erste Tag der Sitzung wird nicht angesagt.</summary>
    private void UpdateDanger(int day)
    {
        if (day == _dangerDay) return;
        var t = GameData.Tuning;
        _dangerTable ??= DangerTable.From(GameData.Db.World.Weather);
        // Dev/Test: --danger=<stufe> setzt die Stufe fuer alle Tage fest.
        var level = OS.IsDebugBuild() && CmdArgs.Has("danger")
            ? Math.Clamp((int)CmdArgs.GetFloat("danger", FireRules.DangerMin), FireRules.DangerMin, FireRules.DangerMax(t))
            : FireRules.DangerOf(t, _dangerTable, day, t.I("fire.danger_seed"));
        var announce = _dangerDay != 0;
        _dangerDay = day;
        GD.Print($"[Gefahr] Tag {day}: Stufe {level}");
        DangerState(level, announce);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.DangerState, level, announce);
    }

    /// <summary>Host: nach dem Laden gilt der naechste bestimmte Tag als erster (keine Ansage).</summary>
    private void ResetDanger() => _dangerDay = 0;

    private void SendDangerTo(long peer)
    {
        if (Danger > 0) RpcId(peer, MethodName.DangerState, Danger, false);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void DangerState(int level, bool announce)
    {
        Danger = level;
        DangerChanged?.Invoke();
        if (announce) _inventory.ShowLocal(string.Format(Tr("HUD_ANN_DANGER"), Tr(DangerKey(level)),
            Tr(World.WorldWeather.Key(World.WorldWeather.On(TimeService.Instance.Day)))));
    }

    /// <summary>Textschluessel der Stufe (DANGER_1 … DANGER_5).</summary>
    public static string DangerKey(int level) => $"DANGER_{level}";
}
