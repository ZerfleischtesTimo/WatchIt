using System;
using Godot;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.Core;

/// <summary>
/// Tagesrahmen (GDD Kap. 02 und 04): zaehlt pro Spieltag Gesammeltes, Meldungen und Waldbraende, schreibt beim
/// Tageswechsel den Tagesdienst gut (<c>economy.daily_duty_*</c>, nur ohne Waldbrand) und schickt allen die Tagesbilanz.
/// Morgenmeldung am Funkgeraet im Fenster ab <c>time.radio_checkin_hour</c>, einmal pro Tag.
/// Host-autoritativ: Clients fragen an und bekommen den Stand. Die Ansagen zur Uhrzeit rechnet jeder Peer selbst;
/// sie laufen wie «Irgendwo steigt Rauch auf» als Funk-Einblendung der Zentrale (<see cref="UI.RadioCaption"/>).
/// </summary>
public partial class DutyService : Node
{
    private const float HoursPerDay = 24f;
    private const float MinutesPerHour = 60f;

    public static DutyService? Current { get; private set; }

    /// <summary>Bilanz eines abgeschlossenen Tages. Vertrauen und Gutschriften sind die Differenz ueber den Tag, Tagesdienst eingerechnet.</summary>
    public readonly record struct Summary(int Day, int Reports, int Wildfires, int Collected, int Trust, int Credits, bool DutyPaid, bool Checkin);

    [Export] public NodePath EconomyPath = "../Economy";
    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath PlayersPath = "../Players";

    /// <summary>Morgenmeldung heute schon gemacht.</summary>
    public bool CheckinDone { get; private set; }
    public int Reports { get; private set; }
    public int Wildfires { get; private set; }

    public event Action? Changed;
    /// <summary>Ein Tag ist abgeschlossen (alle Peers). Fuer die Tafel im HUD.</summary>
    public event Action<Summary>? SummaryReady;
    /// <summary>Host: Die Morgenmeldung wurde gemacht (fuer Auftraege).</summary>
    public event Action? CheckinMade;

    private EconomyService _economy = null!;
    private InventoryService _inventory = null!;
    private Node _players = null!;
    // nur Host
    private int _day, _collected, _trustStart, _creditsStart;
    private bool _restored;
    // jeder Peer: letzte gesehene Uhrzeit fuer die Ansagen (Stunden seit Tagesbeginn-Mitternacht, -1 = noch keine)
    private float _lastDayHour = -1f;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _economy = GetNode<EconomyService>(EconomyPath);
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        TimeService.Instance.DayChanged += OnDayChanged;
        if (NetSession.Instance.IsHost && TimeService.Instance.Running && !LoadPending) BeginDay(TimeService.Instance.Day);
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        TimeService.Instance.DayChanged -= OnDayChanged;
        if (Current == this) Current = null;
    }

    // ------------------------------------------------------------------ Reine Regeln (Selbsttest)

    /// <summary>Morgenmeldung ist von <paramref name="from"/> an <paramref name="windowH"/> Stunden lang offen.</summary>
    public static bool CheckinOpen(float hour, float from, float windowH) => Mathf.PosMod(hour - from, HoursPerDay) < windowH;

    /// <summary>Uhrzeit als Stunden seit Tagesbeginn-Mitternacht: Stunden vor der Weckzeit zaehlen als 24+.</summary>
    public static float DayHour(float hour, float wake) => hour < wake ? hour + HoursPerDay : hour;

    /// <summary>Die Uhr ist zwischen zwei Bildern ueber <paramref name="at"/> gelaufen (alles in Tagesstunden).</summary>
    public static bool Crossed(float before, float now, float at) => before < at && now >= at;

    /// <summary>Ansagen des Tages in der Reihenfolge des Tages: Patrouille fliegt bald ab, Patrouille weg, Schlafen moeglich.</summary>
    public static (float Hour, string Key)[] Announcements(Tuning t) => new[]
    {
        (t.F("time.handover_warning_hour"), "HUD_ANN_PATROL_SOON"),
        (t.F("patrol.fade_to_hour"), "HUD_ANN_FOREST_YOURS"),
        (t.F("time.sleep_allowed_from_hour"), "HUD_ANN_SLEEP"),
    };

    // ------------------------------------------------------------------ Ansagen (jeder Peer)

    public override void _Process(double delta)
    {
        var time = TimeService.Instance;
        if (!time.Running) return;
        var t = GameData.Tuning;
        var wake = t.F("time.sleep_wake_hour");
        var now = DayHour(time.Hour, wake);
        // Erstes Bild und Tageswechsel sagen nichts an: Wer um 15:00 startet oder laedt, hoert die 14-Uhr-Ansage nicht nach.
        if (_lastDayHour >= 0f && now > _lastDayHour)
        {
            var leadMin = Mathf.RoundToInt((t.F("patrol.fade_to_hour") - t.F("time.handover_warning_hour")) * MinutesPerHour);
            foreach (var (hour, key) in Announcements(t))
                if (Crossed(_lastDayHour, now, DayHour(hour, wake))) UI.RadioCaption.Say(UI.RadioCaption.Dispatch, key, leadMin);
        }
        _lastDayHour = now;
    }

    // ------------------------------------------------------------------ Host: Zaehler

    /// <summary>Host: Ein Brand wurde von einem Spieler gemeldet.</summary>
    public void NoteReport()
    {
        if (!NetSession.Instance.IsHost) return;
        Reports++;
        Publish();
    }

    /// <summary>Host: Ein Brand ist zum Waldbrand geworden.</summary>
    public void NoteWildfire()
    {
        if (!NetSession.Instance.IsHost) return;
        Wildfires++;
        Publish();
    }

    /// <summary>Host: An einer Sammelstelle wurden Einheiten gesammelt (alle Spieler zusammen).</summary>
    public void NoteCollected(int units)
    {
        if (NetSession.Instance.IsHost && units > 0) _collected += units;
    }

    /// <summary>Host: Ein neuer Brand ist entstanden. Ansage an alle, ohne Richtung. Nicht fuer geladene Braende oder Nachzuegler.</summary>
    public void NoteNewFire()
    {
        // Vor _Ready (Startzustand --fire-at) gibt es noch niemanden, dem man etwas ansagen koennte.
        if (!NetSession.Instance.IsHost || !IsNodeReady()) return;
        Announce("HUD_ANN_SMOKE");
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Announce, "HUD_ANN_SMOKE");
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Announce(string key) => UI.RadioCaption.Say(UI.RadioCaption.Dispatch, key);

    // ------------------------------------------------------------------ Host: Tageswechsel

    /// <summary>Ein Spielstand wird geladen, <see cref="Restore"/> kommt noch: bis dahin sind Tageswechsel keine echten.</summary>
    private bool LoadPending => Save.SaveService.Loaded is not null && !_restored;

    private void OnDayChanged(int day)
    {
        if (!NetSession.Instance.IsHost || LoadPending) return;
        // Sitzungsstart meldet den ersten Tag: nur merken, keine Bilanz.
        if (_day == 0 || day < _day) BeginDay(day);
        else if (day > _day) CloseDay(day);
    }

    private void CloseDay(int newDay)
    {
        var t = GameData.Tuning;
        var paid = Wildfires == 0;
        if (paid)
        {
            var (trust, credits) = (t.I("economy.daily_duty_trust"), t.I("economy.daily_duty_credits"));
            trust += Build.CozyService.Current?.DutyTrust ?? 0; // gemuetliche Station
            _economy.Add(trust, credits);
            GD.Print($"[Dienst] Tag {_day} ohne Waldbrand: +{trust} V, +{credits} CR");
        }
        else GD.Print($"[Dienst] Tag {_day} mit Waldbrand: kein Tagesdienst");

        var (dTrust, dCredits) = (_economy.Trust - _trustStart, _economy.Credits - _creditsStart);
        DaySummary(_day, Reports, Wildfires, _collected, dTrust, dCredits, paid, CheckinDone);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.DaySummary, _day, Reports, Wildfires, _collected, dTrust, dCredits, paid, CheckinDone);
        BeginDay(newDay);
    }

    private void BeginDay(int day)
    {
        _day = day;
        _collected = 0;
        Reports = 0;
        Wildfires = 0;
        CheckinDone = false;
        _trustStart = _economy.Trust;
        _creditsStart = _economy.Credits;
        Publish();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void DaySummary(int day, int reports, int wildfires, int collected, int trust, int credits, bool dutyPaid, bool checkin) =>
        SummaryReady?.Invoke(new Summary(day, reports, wildfires, collected, trust, credits, dutyPaid, checkin));

    // ------------------------------------------------------------------ Morgenmeldung

    /// <summary>Lokale Sicht: Morgenmeldung ist jetzt moeglich (Fenster offen, heute noch nicht gemacht).</summary>
    public bool CheckinAvailable
    {
        get
        {
            var t = GameData.Tuning;
            return !CheckinDone && TimeService.Instance.Running &&
                   CheckinOpen(TimeService.Instance.Hour, t.F("time.radio_checkin_hour"), t.F("time.radio_checkin_window_h"));
        }
    }

    /// <summary>Lokaler Spieler macht die Morgenmeldung am Funkgeraet.</summary>
    public void RequestCheckin()
    {
        if (NetSession.Instance.IsHost) Checkin(Multiplayer.GetUniqueId());
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.CheckinRequest);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void CheckinRequest()
    {
        if (NetSession.Instance.IsHost) Checkin(Multiplayer.GetRemoteSenderId());
    }

    private void Checkin(long peer)
    {
        var t = GameData.Tuning;
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;
        if (FireSystem.Current?.RadioNode is not { } radio) return;
        if (player.EyePosition.DistanceTo(radio.GlobalPosition) > t.F("interact.range_m") + t.F("interact.host_range_slack_m"))
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }
        if (CheckinDone)
        {
            _inventory.Tell(peer, "HUD_CHECKIN_ALREADY");
            return;
        }
        if (!CheckinOpen(TimeService.Instance.Hour, t.F("time.radio_checkin_hour"), t.F("time.radio_checkin_window_h")))
        {
            _inventory.Tell(peer, "HUD_CHECKIN_CLOSED");
            return;
        }
        // Mit Wetterstation geht der Wetterbericht mit: etwas mehr Vertrauen und Gutschriften.
        var weather = Build.BuildService.Current?.HasFurnitureFunction(Build.FurnitureRules.FunctionForecast) == true;
        var (trust, credits) = CheckinReward(t, weather);
        CheckinDone = true;
        _economy.Add(trust, credits);
        GD.Print($"[Dienst] Morgenmeldung von Peer {peer}: +{trust} V, +{credits} CR{(weather ? ", mit Wetterbericht" : "")}");
        Publish();
        CheckinMade?.Invoke();
        if (peer == Multiplayer.GetUniqueId()) CheckedIn(trust, credits);
        else RpcId(peer, MethodName.CheckedIn, trust, credits);
    }

    /// <summary>Belohnung der Morgenmeldung; mit Wetterstation kommt der Wetterbericht dazu.</summary>
    public static (int Trust, int Credits) CheckinReward(Tuning t, bool weatherStation) => weatherStation
        ? (t.I("economy.checkin_trust") + t.I("economy.checkin_weather_trust"), t.I("economy.checkin_weather_credits"))
        : (t.I("economy.checkin_trust"), 0);

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void CheckedIn(int trust, int credits) => _inventory.ShowLocal(credits > 0
        ? string.Format(Tr("HUD_CHECKIN_WEATHER_DONE"), trust, credits)
        : string.Format(Tr("HUD_CHECKIN_DONE"), trust));

    // ------------------------------------------------------------------ Verteilen

    private void Publish()
    {
        Changed?.Invoke();
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Apply, CheckinDone, Reports, Wildfires);
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.Apply, CheckinDone, Reports, Wildfires);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Apply(bool checkin, int reports, int wildfires)
    {
        CheckinDone = checkin;
        Reports = reports;
        Wildfires = wildfires;
        Changed?.Invoke();
    }

    // ------------------------------------------------------------------ Spielstand

    /// <summary>Host: Tageszaehler fuer den Spielstand.</summary>
    public Save.DutySave Snapshot() => new()
    {
        Day = _day, Collected = _collected, Reports = Reports, Wildfires = Wildfires, Checkin = CheckinDone,
        TrustStart = _trustStart, CreditsStart = _creditsStart,
    };

    /// <summary>Host: Tageszaehler aus einem Spielstand uebernehmen (nach Zeit und Wirtschaft). Ein Stand ohne Zaehler beginnt den Tag frisch.</summary>
    public void Restore(Save.DutySave save)
    {
        if (!NetSession.Instance.IsHost) return;
        _restored = true;
        BeginDay(TimeService.Instance.Day);
        if (save.Day != _day) return;
        _collected = save.Collected;
        Reports = save.Reports;
        Wildfires = save.Wildfires;
        CheckinDone = save.Checkin;
        _trustStart = save.TrustStart;
        _creditsStart = save.CreditsStart;
        Publish();
    }

    public string Describe() => $"{(CheckinDone ? 1 : 0)}/{Reports}/{Wildfires}";
}
