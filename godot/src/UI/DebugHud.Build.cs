using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuers Bausystem (<see cref="BuildService"/>, nur lesend): Solange man in der Bauplanphase ist, steht ueber
/// der Hotbar eine kleine Hilfe-Tafel mit dem Namen des Teils und den drei Tasten als Kappen («Linksklick setzen ·
/// R drehen · Rechtsklick abbrechen»); ist die Vorschau rot, steht der Grund darunter. Beim Abbauen (Taste halten)
/// fuellt sich ein Ring ums Fadenkreuz.
/// </summary>
public partial class DebugHud
{
    private PanelContainer _buildHelp = null!;
    private Label _buildName = null!;
    private Label _buildSet = null!;
    private Label _buildRotateKey = null!;
    private Label _buildProblem = null!;
    private HBoxContainer _buildMore = null!;
    private HudGlyph _dismantleRing = null!;
    private string _hudPlace = "";

    private void SetupBuildHelp(Control root)
    {
        _buildHelp = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore, Visible = false, SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter };
        // In der Spalte ueber der Hotbar, unter den Meldungen (die Spalte waechst nach oben)
        var column = _noticePill.GetParent<Control>();
        column.AddChild(_buildHelp);
        column.MoveChild(_buildHelp, _noticePill.GetIndex() + 1);
        var col = HudTheme.MakeColumn(_buildHelp, HudTheme.Gap / 2);
        _buildName = HudTheme.MakeLabel(col, HudTheme.FontSmallPx, HudTheme.Accent);
        _buildName.AutoTranslateMode = AutoTranslateModeEnum.Disabled;

        var row = HudTheme.MakeRow(col);
        row.Alignment = BoxContainer.AlignmentMode.Center;
        HudTheme.MakeKeyCap(row, Tr("HUD_MOUSE_LEFT"));
        _buildSet = Word(row, "HUD_PLACE_SET");
        Dot(row);
        _buildRotateKey = HudTheme.MakeKeyCap(row, "");
        Word(row, "HUD_PLACE_ROTATE");
        Dot(row);
        HudTheme.MakeKeyCap(row, Tr("HUD_MOUSE_RIGHT"));
        Word(row, "HUD_PLACE_CANCEL");

        _buildMore = HudTheme.MakeRow(col);
        _buildMore.Alignment = BoxContainer.AlignmentMode.Center;
        HudTheme.MakeKeyCap(_buildMore, KeyName(InputSetup.BuildAgain));
        Word(_buildMore, "HUD_PLACE_AGAIN");
        Dot(_buildMore);
        HudTheme.MakeKeyCap(_buildMore, KeyName(InputSetup.BuildUndo));
        Word(_buildMore, "HUD_PLACE_UNDO");

        _buildProblem = HudTheme.MakeLabel(col, HudTheme.FontSmallPx, HudTheme.Warn);
        _buildProblem.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _buildProblem.Visible = false;

        SetupPaintHelp();

        _dismantleRing = HudGlyph.Make(root, HudGlyph.Kind.Ring, HudTheme.Accent, HudTheme.RingPx);
        _dismantleRing.RingWidth = HudTheme.RingWidth;
        // Erst die Groesse, dann mittig verankern (sonst waechst der Ring vom Mittelpunkt nach rechts unten)
        _dismantleRing.Size = new Vector2(HudTheme.RingPx, HudTheme.RingPx);
        _dismantleRing.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center, Control.LayoutPresetMode.KeepSize);
        _dismantleRing.GrowHorizontal = Control.GrowDirection.Both;
        _dismantleRing.GrowVertical = Control.GrowDirection.Both;
        _dismantleRing.Visible = false;

        // Dev/Test: --hud-place=<id> beginnt die Bauplanphase, sobald der eigene Spieler da ist (Bild der Hilfe-Tafel).
        if (OS.IsDebugBuild()) _hudPlace = CmdArgs.Get("hud-place");
    }

    private static Label Word(Control row, string key)
    {
        var label = HudTheme.MakeLabel(row, HudTheme.FontSmallPx, HudTheme.Ink);
        label.Text = key;
        return label;
    }

    private static void Dot(Control row)
    {
        var dot = HudTheme.MakeLabel(row, HudTheme.FontSmallPx, HudTheme.InkDim);
        dot.Text = "·";
        dot.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
    }

    private void RefreshBuildHelp()
    {
        var build = BuildService.Current;
        if (_hudPlace.Length > 0 && build is not null && _me is not null)
        {
            if (!build.BeginPlace(_hudPlace)) GD.PushWarning($"[HUD] --hud-place: '{_hudPlace}' laesst sich nicht setzen");
            _hudPlace = "";
        }

        var placing = build?.Placing == true;
        _buildHelp.Visible = placing;
        if (placing)
        {
            _buildName.Text = build!.PlacingEntry is { } entry ? build.UpgradeText.Length > 0 ? $"{Tr(entry.NameKey)} · {build.UpgradeText}" : build.PlacingPaint is > 0 and var paint ? $"{Tr(entry.NameKey)} · {BuildTab.PaintName(paint)}" : Tr(entry.NameKey) : "";
            _buildMore.Visible = !build.Carrying;
            _buildSet.Text = build.PlacingRow ? "HUD_PLACE_ROW" : "HUD_PLACE_SET";
            _buildRotateKey.Text = KeyName(InputSetup.Rotate);
            var problem = build.PlacingProblem;
            if (_buildProblem.Text != problem) _buildProblem.Text = problem;
            _buildProblem.Visible = problem.Length > 0;
        }

        RefreshPaintHelp();

        var progress = build is { DismantleTarget: not null } ? build.DismantleProgress : 0f;
        _dismantleRing.Visible = progress > 0f;
        _dismantleRing.Value = progress;
    }
}
