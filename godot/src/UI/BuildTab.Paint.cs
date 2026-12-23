using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>Kategorie «Farbe» im Reiter «Bauen»: ein Feld je Anstrichfarbe, zuerst «Natur» (Farbe wieder weg). Klick beginnt das Streichen (<see cref="BuildService.BeginPaint"/>).</summary>
public sealed partial class BuildTab
{
    private const string PaintCategory = "paint";

    /// <summary>Holzbrett in der Farbe (0 = rohes Holz), wie sie an der Wand aussieht.</summary>
    public static Control Swatch(int color, Vector2 size)
    {
        var painted = PaintRules.Find(GameData.Db, color);
        return new TextureRect
        {
            Texture = Res.Load<Texture2D>($"res://assets/textures/surf/{(painted is null ? "wood" : "paint")}_albedo.png"),
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCovered, ClipContents = true,
            CustomMinimumSize = size, MouseFilter = Control.MouseFilterEnum.Ignore,
            SelfModulate = painted?.Color ?? new Color(GameData.Db.Palette["world"]!["WoodRaw"]!["hex"]!.GetValue<string>()),
        };
    }

    public static string PaintName(int color) => Hud.T(PaintRules.Find(GameData.Db, color)?.NameKey ?? "COLOR_NATURAL");

    private void RefreshPaint(BuildService build)
    {
        var t = GameData.Tuning;
        _grid.Columns = t.I("build.menu.paint_columns");
        _grid.AddChild(PaintTile(build, 0, default));
        foreach (var color in PaintRules.Colors(GameData.Db).Select(c => (c.Index, Lock: build.PaintLock(c))).OrderBy(c => c.Lock.Locked ? 1 : 0))
            _grid.AddChild(PaintTile(build, color.Index, color.Lock));
        _cozy.Text = string.Format(Hud.T("PAINT_STOCK"), build.LocalHave(PaintRules.Material), build.PaintStrokes)
                     + "\n" + Hud.T(BuildService.HasRoller ? "PAINT_ROLLER_HAVE" : "PAINT_ROLLER_TIP");
        _cozy.TooltipText = "";
        _hint.Text = "PAINT_TAB_HINT";
    }

    private static Control PaintTile(BuildService build, int color, BuildLock block)
    {
        var t = GameData.Tuning;
        var size = t.FArr("build.menu.paint_tile_px");
        var name = PaintName(color);
        var tile = new PanelContainer
        {
            CustomMinimumSize = new Vector2(size[0], size[1]), MouseFilter = Control.MouseFilterEnum.Stop,
            MouseDefaultCursorShape = block.Locked ? Control.CursorShape.Arrow : Control.CursorShape.PointingHand,
            TooltipText = block.Locked ? $"{name}\n{build.LockText(block)}" : name,
        };
        tile.AddThemeStyleboxOverride("panel", HudTheme.Slot(false));
        tile.MouseEntered += () => tile.AddThemeStyleboxOverride("panel", block.Locked ? HudTheme.Slot(false) : HudTheme.SlotHover());
        tile.MouseExited += () => tile.AddThemeStyleboxOverride("panel", HudTheme.Slot(false));
        tile.GuiInput += e =>
        {
            if (e is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) return;
            if (block.Locked) InventoryService.Current?.ShowLocal(build.LockText(block));
            else if (build.BeginPaint(color)) Hud.CloseInventory();
        };
        var margin = new MarginContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        foreach (var side in new[] { "margin_left", "margin_right", "margin_top", "margin_bottom" }) margin.AddThemeConstantOverride(side, HudTheme.Gap / 2);
        tile.AddChild(margin);
        var column = HudTheme.MakeColumn(margin, HudTheme.Gap / 2);
        var swatch = Swatch(color, new Vector2(0f, t.F("build.menu.paint_swatch_px")));
        column.AddChild(swatch);
        if (block.Locked)
        {
            swatch.Modulate = new Color(1f, 1f, 1f, t.F("build.menu.locked_alpha"));
            var center = new CenterContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
            center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            center.AddChild(LockGlyph(t.I("build.menu.lock_px") * 2 / 3, HudTheme.Ink));
            swatch.AddChild(center);
        }
        var label = HudTheme.MakeLabel(column, HudTheme.FontSmallPx, block.Locked ? HudTheme.InkDim : HudTheme.Ink);
        label.Text = name;
        label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        label.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
        return tile;
    }
}
