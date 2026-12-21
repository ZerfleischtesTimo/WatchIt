using System.Collections.Generic;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer den Tagesrahmen (GDD Kap. 02): Uhr mit Tag und Phase (auch im Release-Build) und die Tafel
/// mit der Tagesbilanz nach dem Aufwachen. Die Tafel verschwindet nach <c>interact.summary_s</c> oder per Interaktionstaste.
/// </summary>
public partial class DebugHud
{
    private Label _clock = null!;
    private PanelContainer _summary = null!;
    private Label _summaryText = null!;
    private float _summaryLeft;

    private void SetupDuty(Control root)
    {
        // Uhr oben in der Mitte, unter der Zielzeile
        _clock = Text(root, 18);
        _clock.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.CenterTop, Control.LayoutPresetMode.Minsize);
        _clock.GrowHorizontal = Control.GrowDirection.Both;
        _clock.OffsetTop = 38;

        _summary = new PanelContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _summary.SetAnchorsPreset(Control.LayoutPreset.Center);
        _summary.GrowHorizontal = Control.GrowDirection.Both;
        _summary.GrowVertical = Control.GrowDirection.Both;
        var style = new StyleBoxFlat
        {
            BgColor = new Color(0.1f, 0.07f, 0.05f, 0.92f), BorderColor = new Color(0.97f, 0.93f, 0.85f, 0.6f),
            ContentMarginLeft = 28, ContentMarginRight = 28, ContentMarginTop = 18, ContentMarginBottom = 18,
        };
        style.SetBorderWidthAll(2);
        _summary.AddThemeStyleboxOverride("panel", style);
        root.AddChild(_summary);
        _summaryText = Text(_summary, 20);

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
        var time = TimeService.Instance;
        _clock.Text = time.Running
            ? string.Format(Tr("HUD_CLOCK"), string.Format(Tr("HUD_DAY"), time.Day), time.ClockText, Tr("PHASE_" + time.Phase.ToUpperInvariant())) + DangerSuffix()
            : "";
        if (!_summary.Visible) return;
        _summaryLeft -= (float)delta;
        if (_summaryLeft <= 0f || Input.IsActionJustPressed(InputSetup.Interact)) _summary.Visible = false;
    }
}
