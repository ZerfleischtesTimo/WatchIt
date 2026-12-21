using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer den Tagesrahmen (<see cref="DutyService"/>): Tuning-Pfade, Fenster der Morgenmeldung, Ansagen, Texte.</summary>
public partial class SelfTest
{
    private void TestDuty()
    {
        var t = GameData.Tuning;
        foreach (var path in new[]
                 {
                     "time.radio_checkin_hour", "time.radio_checkin_window_h", "time.handover_warning_hour", "time.sleep_allowed_from_hour",
                     "time.sleep_wake_hour", "patrol.fade_to_hour", "report.checkin_time_s", "interact.summary_s",
                 })
            Check(t.Has(path) && t.F(path) is var _, $"tuning '{path}' vorhanden");
        foreach (var path in new[] { "economy.daily_duty_trust", "economy.daily_duty_credits", "economy.checkin_trust" })
            Check(t.Has(path) && t.I(path) > 0, $"tuning '{path}' vorhanden und positiv");
        Check(t.F("report.checkin_time_s") > 0f && t.F("interact.summary_s") > 0f && t.F("time.radio_checkin_window_h") > 0f,
            "Haltezeit, Anzeigedauer und Meldefenster sind positiv");

        // Fenster der Morgenmeldung als reine Funktion
        Check(!DutyService.CheckinOpen(7.99f, 8f, 2f), "07:59 ist vor der Morgenmeldung");
        Check(DutyService.CheckinOpen(8f, 8f, 2f) && DutyService.CheckinOpen(9.99f, 8f, 2f), "08:00 bis 09:59 ist Morgenmeldung");
        Check(!DutyService.CheckinOpen(10f, 8f, 2f) && !DutyService.CheckinOpen(20f, 8f, 2f), "Ab 10:00 ist das Fenster zu");
        Check(DutyService.CheckinOpen(0.5f, 23f, 2f) && !DutyService.CheckinOpen(1.5f, 23f, 2f), "Fenster ueber Mitternacht rechnet richtig");
        var from = t.F("time.radio_checkin_hour");
        Check(DutyService.CheckinOpen(from, from, t.F("time.radio_checkin_window_h")), "Das Fenster ist zur Meldezeit offen");
        Check(TimeService.PhaseAt(from) == "morning", "Die Morgenmeldung liegt am Morgen");

        // Ansagen: innerhalb des Tages (nach dem Wecken) und in der richtigen Reihenfolge
        var wake = t.F("time.sleep_wake_hour");
        var hours = DutyService.Announcements(t).Select(a => DutyService.DayHour(a.Hour, wake)).ToArray();
        Check(hours.Length == 3 && hours[0] > wake, "Erste Ansage liegt nach dem Wecken");
        Check(hours.Zip(hours.Skip(1), (a, b) => a < b).All(ok => ok), "Ansagen liegen im Tag in der richtigen Reihenfolge");
        Check(hours[0] > DutyService.DayHour(from, wake), "Die Patrouillen-Warnung kommt nach der Morgenmeldung");
        Check(Mathf.IsEqualApprox(DutyService.DayHour(2f, 6f), 26f) && Mathf.IsEqualApprox(DutyService.DayHour(6f, 6f), 6f), "Tagesstunden zaehlen ab der Weckzeit");
        Check(DutyService.Crossed(13.4f, 13.5f, 13.5f) && !DutyService.Crossed(13.5f, 13.6f, 13.5f) && !DutyService.Crossed(13f, 13.4f, 13.5f),
            "Eine Ansage faellt genau einmal");
        Check(FireRules.PatrolCoverage(t, t.F("patrol.fade_to_hour")) <= 0f, "Zur Ansage «Der Wald gehoert euch» ist die Patrouille weg");

        foreach (var key in DutyService.Announcements(t).Select(a => a.Key).Concat(new[]
                 {
                     "HUD_ANN_SMOKE", "HUD_CLOCK", "RADIO_CHECKIN", "HUD_CHECKIN_DONE", "HUD_CHECKIN_ALREADY", "HUD_CHECKIN_CLOSED",
                     "SUMMARY_TITLE", "SUMMARY_REPORTS", "SUMMARY_WILDFIRES", "SUMMARY_COLLECTED", "SUMMARY_CHECKIN_DONE",
                     "SUMMARY_CHECKIN_MISSED", "SUMMARY_DUTY_PAID", "SUMMARY_DUTY_NONE", "SUMMARY_TRUST", "SUMMARY_CREDITS", "SUMMARY_CLOSE",
                 }))
            Check(Tr(key) != key, $"Text {key} vorhanden");

        var save = new Save.SaveData { Duty = new Save.DutySave { Day = 3, Collected = 14, Reports = 2, Wildfires = 1, Checkin = true, TrustStart = 5, CreditsStart = 70 } };
        var back = Save.SaveService.RoundTrip(save);
        Check(back is { Duty: { Day: 3, Collected: 14, Reports: 2, Wildfires: 1, Checkin: true, TrustStart: 5, CreditsStart: 70 } }, "Tageszaehler bleiben im Spielstand erhalten");
    }
}
