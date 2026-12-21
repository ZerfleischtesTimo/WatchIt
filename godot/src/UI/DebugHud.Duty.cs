using System.Collections.Generic;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer den Tagesrahmen (GDD Kap. 02): die Tafel mit der Tagesbilanz nach dem Aufwachen
/// (die Uhr steht oben links, <c>DebugHud.Danger.cs</c>). Die Tafel verschwindet nach <c>interact.summary_s</c> oder per Interaktionstaste.
/// </summary>
public partial class DebugHud
{
    private PanelContainer _summary = null!;
    private Label _summaryText = null!;
    private float _summaryLeft;

    private void SetupDuty(Control root)
    {
        _summary = MenuPanel(root, out var rows);
        _summaryText = Text(rows, HudTheme.FontPx);

        if (DutyService.Current is { } duty) duty.SummaryReady += ShowSummary;
    }

    private void ShowSummary(DutyService.Summary s)
    {
        var t = GameData.Tuning;
        var lines = new List<string>
        {
            string.Format(Tr("SUMMARY_TITLE"), s.Day),
            "",
            string.Format(Tr("SUMMARY_REPORTS"), s.Reports),
            string.Format(Tr("SUMMARY_WILDFIRES"), s.Wildfires),
            string.Format(Tr("SUMMARY_COLLECTED"), s.Collected),
            Tr(s.Checkin ? "SUMMARY_CHECKIN_DONE" : "SUMMARY_CHECKIN_MISSED"),
            s.DutyPaid
                ? string.Format(Tr("SUMMARY_DUTY_PAID"), t.I("economy.daily_duty_trust"), t.I("economy.daily_duty_credits"))
                : Tr("SUMMARY_DUTY_NONE"),
            "",
            string.Format(Tr("SUMMARY_TRUST"), Signed(s.Trust)),
            string.Format(Tr("SUMMARY_CREDITS"), Signed(s.Credits)),
            "",
            string.Format(Tr("SUMMARY_CLOSE"), KeyName(InputSetup.Interact)),
        };
        _summaryText.Text = string.Join("\n", lines);
        _summaryLeft = t.F("interact.summary_s");
        _summary.Visible = true;
    }

    private static string Signed(int value) => value.ToString("+0;−0;0");

    private void RefreshDuty(double delta)
    {
        if (!_summary.Visible) return;
        _summaryLeft -= (float)delta;
        if (_summaryLeft <= 0f || Input.IsActionJustPressed(InputSetup.Interact)) _summary.Visible = false;
    }
}
