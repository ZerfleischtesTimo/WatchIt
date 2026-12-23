using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>Hilfe-Tafel beim Streichen: Farbfelder (gewaehlte gross in der Mitte), Name, was gestrichen wird, wie weit die Farbe reicht, Tasten.</summary>
public partial class DebugHud
{
    private PanelContainer _paintHelp = null!;
    private HBoxContainer _paintSwatches = null!, _paintRoller = null!, _paintSlotRow = null!;
    private Label _paintName = null!, _paintStock = null!, _paintSlotKey = null!, _paintPickKey = null!, _paintSlotWord = null!;
    private string _paintShown = "";

    private void SetupPaintHelp()
    {
        _paintHelp = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore, Visible = false, SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter };
        var column = _buildHelp.GetParent<Control>();
        column.AddChild(_paintHelp);
        column.MoveChild(_paintHelp, _buildHelp.GetIndex() + 1);
        var col = HudTheme.MakeColumn(_paintHelp, HudTheme.Gap / 2);
        _paintSwatches = HudTheme.MakeRow(col, HudTheme.Gap / 2);
        _paintSwatches.Alignment = BoxContainer.AlignmentMode.Center;
        _paintSwatches.CustomMinimumSize = new Vector2(0f, GameData.Tuning.F("build.paint.swatch_big_px"));
        _paintName = HudTheme.MakeLabel(col, HudTheme.FontSmallPx, HudTheme.Accent);
        _paintName.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _paintStock = HudTheme.MakeLabel(col, HudTheme.FontSmallPx, HudTheme.InkDim);
        _paintStock.AutoTranslateMode = AutoTranslateModeEnum.Disabled;

        var row = HudTheme.MakeRow(col);
        row.Alignment = BoxContainer.AlignmentMode.Center;
        HudTheme.MakeKeyCap(row, Tr("HUD_MOUSE_LEFT"));
        Word(row, "HUD_PAINT_STROKE");
        Dot(row);
        HudTheme.MakeKeyCap(row, Tr("HUD_MOUSE_WHEEL"));
        Word(row, "HUD_PAINT_COLOR");
        Dot(row);
        HudTheme.MakeKeyCap(row, Tr("HUD_MOUSE_RIGHT"));
        Word(row, "HUD_PAINT_DONE");
        var more = HudTheme.MakeRow(col);
        more.Alignment = BoxContainer.AlignmentMode.Center;
        _paintSlotRow = HudTheme.MakeRow(more);
        _paintSlotKey = HudTheme.MakeKeyCap(_paintSlotRow, "");
        _paintSlotWord = Word(_paintSlotRow, "HUD_PAINT_TRIM");
        Dot(_paintSlotRow);
        _paintPickKey = HudTheme.MakeKeyCap(more, "");
        Word(more, "HUD_PAINT_PICK");
        _paintRoller = HudTheme.MakeRow(more);
        Dot(_paintRoller);
        HudTheme.MakeKeyCap(_paintRoller, KeyName(InputSetup.Sprint));
        Word(_paintRoller, "HUD_PAINT_WHOLE");
    }

    private void RefreshPaintHelp()
    {
        var build = BuildService.Current;
        _paintHelp.Visible = build?.Painting == true;
        if (build is null || !_paintHelp.Visible) return;
        _paintSlotKey.Text = KeyName(InputSetup.Rotate);
        _paintPickKey.Text = KeyName(InputSetup.ToolNext);
        _paintSlotRow.Visible = build.NextPaintPart != build.PaintPart; // Fenster, Teppich: nur ein Farbplatz
        _paintSlotWord.Text = build.NextPaintPart switch { PaintSlot.Trim => "HUD_PAINT_TRIM", PaintSlot.Inside => "HUD_PAINT_FABRIC", _ => "HUD_PAINT_FACE" };
        _paintRoller.Visible = BuildService.HasRoller;
        var slot = build.PaintTarget?.Slot ?? build.PaintPart;
        var where = build.PaintTarget is { Slot: PaintSlot.Face, Piece.IsWall: true } ? "PAINT_SLOT_OUTSIDE" : slot == PaintSlot.Inside && build.PaintTarget is not { Piece.IsWall: true } ? "PAINT_SLOT_FABRIC" : $"PAINT_SLOT_{slot}".ToUpperInvariant();
        _paintName.Text = $"{BuildTab.PaintName(build.PaintColorIndex)} · {Tr(where)}";
        var strokes = build.PaintStrokes;
        _paintStock.Text = build.PaintColorIndex == 0 ? Tr("PAINT_REMOVE_FREE") : string.Format(Tr("PAINT_LEFT"), strokes);
        _paintStock.AddThemeColorOverride("font_color", build.PaintColorIndex != 0 && strokes == 0 ? HudTheme.Warn : HudTheme.InkDim);

        var open = build.OpenColors();
        var state = $"{build.PaintColorIndex}/{open.Count}";
        if (_paintShown == state) return;
        _paintShown = state;
        foreach (var child in _paintSwatches.GetChildren())
        {
            _paintSwatches.RemoveChild(child);
            child.QueueFree();
        }
        var t = GameData.Tuning;
        var count = Mathf.Min(t.I("build.paint.swatches"), open.Count | 1);
        var at = open.IndexOf(build.PaintColorIndex);
        foreach (var i in Enumerable.Range(0, count))
        {
            var chosen = i == count / 2;
            var px = t.F(chosen ? "build.paint.swatch_big_px" : "build.paint.swatch_px");
            var frame = HudTheme.MakePanel(_paintSwatches, HudTheme.Flat(chosen ? HudTheme.Accent : new Color(0f, 0f, 0f, 0.35f), HudTheme.Corner / 2, 2, 2));
            frame.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
            frame.AddChild(BuildTab.Swatch(open[Mathf.PosMod(at + i - count / 2, open.Count)], new Vector2(px, px)));
        }
    }
}
