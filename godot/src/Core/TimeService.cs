using System;
using Godot;
using SmokeSpotters.Net;

namespace SmokeSpotters.Core;

/// <summary>
/// Autoload. Spielzeit der Sitzung (GDD Kap. 02). Der Host zaehlt, Clients bekommen Tag, Uhrzeit und Tempo
/// regelmaessig geschickt und rechnen dazwischen selbst weiter. Ein Spieltag laeuft von
/// <c>time.sleep_wake_hour</c> bis zur selben Uhrzeit am naechsten Morgen.
/// </summary>
public partial class TimeService : Node
{
    private const float HoursPerDay = 24f;
    private const float MinutesPerHour = 60f;

    public static TimeService Instance { get; private set; } = null!;

    public bool Running { get; private set; }
    public int Day { get; private set; }
    /// <summary>Uhrzeit 0..24.</summary>
    public float Hour { get; private set; }
    /// <summary>Zeitraffer (1 = normal). Schlafen setzt <c>time.sleep_time_scale</c>.</summary>
    public float TimeScale { get; private set; } = 1f;
    public string Phase { get; private set; } = "";

    public event Action<string>? PhaseChanged;
    public event Action<int>? DayChanged;

    private double _syncTimer;

    public override void _EnterTree() => Instance = this;

    public override void _Ready()
    {
        NetSession.Instance.SessionStarted += OnSessionStarted;
        NetSession.Instance.SessionEnded += _ => Running = false;
        NetSession.Instance.PlayerJoined += id => RpcId(id, MethodName.SyncTime, Day, Hour, TimeScale);
    }

    /// <summary>Spielminuten, die in <paramref name="delta"/> Echtsekunden vergehen (0, solange die Uhr steht).</summary>
    public float GameMinutesFor(double delta) =>
        Running ? (float)delta / GameData.Tuning.F("time.real_s_per_game_min") * TimeScale : 0f;

    public string ClockText => $"{(int)Hour:00}:{(int)(Hour % 1f * MinutesPerHour):00}";

    /// <summary>Host: Uhrzeit setzen (Dev-Konsole, spaeter Schlafen). Geht die Zeit dabei ueber den Tageswechsel, zaehlt der Tag hoch.</summary>
    public void SetHour(float hour)
    {
        if (!NetSession.Instance.IsHost) return;
        var wake = GameData.Tuning.F("time.sleep_wake_hour");
        var before = DayHour(Hour, wake);
        var after = DayHour(Mathf.PosMod(hour, HoursPerDay), wake);
        if (after < before) Day++;
        Hour = Mathf.PosMod(hour, HoursPerDay);
        Refresh(dayChanged: after < before);
        Broadcast();
    }

    /// <summary>Kulisse ohne Sitzung (Hauptmenue): feste Uhrzeit am ersten Tag, die Uhr steht. Eine Sitzung setzt beides neu.</summary>
    public void ShowHour(float hour)
    {
        if (Running) return;
        Day = 1;
        Hour = Mathf.PosMod(hour, HoursPerDay);
    }

    /// <summary>Host: Tag und Uhrzeit aus einem Spielstand uebernehmen.</summary>
    public void Restore(int day, float hour)
    {
        if (!NetSession.Instance.IsHost) return;
        Day = day;
        Hour = Mathf.PosMod(hour, HoursPerDay);
        Refresh(dayChanged: true);
        Broadcast();
    }

    /// <summary>Host: Zeitraffer setzen.</summary>
    public void SetTimeScale(float scale)
    {
        if (!NetSession.Instance.IsHost) return;
        TimeScale = Mathf.Max(scale, 0f);
        Broadcast();
    }

    public override void _Process(double delta)
    {
        if (!Running) return;
        var t = GameData.Tuning;
        var wake = t.F("time.sleep_wake_hour");
        var hours = (float)delta / t.F("time.real_s_per_game_min") / MinutesPerHour * TimeScale;

        var before = DayHour(Hour, wake);
        Hour = Mathf.PosMod(Hour + hours, HoursPerDay);
        var newDay = DayHour(Hour, wake) < before;
        // Den Tag zaehlt nur der Host hoch, Clients uebernehmen ihn aus dem Sync.
        if (newDay && NetSession.Instance.IsHost) Day++;
        Refresh(newDay && NetSession.Instance.IsHost);

        if (!NetSession.Instance.IsHost || NetSession.Instance.IsSolo) return;
        _syncTimer -= delta;
        if (_syncTimer > 0) return;
        _syncTimer = t.F("net.time_sync_interval_s");
        Broadcast();
    }

    private void OnSessionStarted()
    {
        if (!NetSession.Instance.IsHost) return; // Clients starten mit dem ersten Sync
        var t = GameData.Tuning;
        Day = t.I("time.start_day");
        Hour = CmdArgs.Has("hour") ? CmdArgs.GetFloat("hour", 0f) : t.F("time.start_hour");
        TimeScale = OS.IsDebugBuild() && CmdArgs.Has("time-scale") ? CmdArgs.GetFloat("time-scale", 1f) : 1f;
        Running = true;
        Phase = "";
        Refresh(dayChanged: true);
    }

    private void Broadcast()
    {
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.SyncTime, Day, Hour, TimeScale);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.UnreliableOrdered)]
    private void SyncTime(int day, float hour, float scale)
    {
        var dayChanged = day != Day || !Running;
        Day = day;
        Hour = hour;
        TimeScale = scale;
        Running = true;
        Refresh(dayChanged);
    }

    private void Refresh(bool dayChanged)
    {
        if (dayChanged) DayChanged?.Invoke(Day);
        var phase = PhaseAt(Hour);
        if (phase == Phase) return;
        Phase = phase;
        PhaseChanged?.Invoke(phase);
    }

    /// <summary>Phase zur Uhrzeit. Die Phasen in tuning.json zaehlen ab dem Aufwachen durch (06 bis 30 Uhr).</summary>
    public static string PhaseAt(float hour)
    {
        var t = GameData.Tuning;
        var h = DayHour(hour, t.F("time.phases.0.from_hour"));
        var count = t.Count("time.phases");
        for (var i = 0; i < count; i++)
            if (h >= t.F($"time.phases.{i}.from_hour") && h < t.F($"time.phases.{i}.to_hour"))
                return t.S($"time.phases.{i}.id");
        return t.S($"time.phases.{count - 1}.id");
    }

    /// <summary>Uhrzeit als Stunden seit Tagesbeginn-Mitternacht: Stunden vor <paramref name="dayStart"/> zaehlen als 24+.</summary>
    private static float DayHour(float hour, float dayStart) => hour < dayStart ? hour + HoursPerDay : hour;
}
