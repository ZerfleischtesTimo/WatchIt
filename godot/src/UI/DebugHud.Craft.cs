using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer die Kochstelle (<see cref="CraftService"/>): die Kochliste als Tafel in der Bildmitte,
/// gleich gebaut wie am Anschlagbrett (Zeilen «1 Pilze braten · 3/3 → 1», Gesperrtes grau mit Grund).
/// </summary>
public partial class DebugHud
{
    private PanelContainer _craft = null!;
    private VBoxContainer _craftRows = null!;

    private void SetupCraft(Control root)
    {
        _craft = MenuPanel(root, out _craftRows);
        if (CraftService.Current is not { } craft) return;
        craft.Changed += RefreshCraft;
        RefreshCraft();
    }

    private void RefreshCraft()
    {
        if (CraftService.Current is not { MenuOpen: true, MenuId: var id } craft)
        {
            _craft.Visible = false;
            return;
        }

        foreach (var child in _craftRows.GetChildren())
        {
            _craftRows.RemoveChild(child);
            child.QueueFree();
        }
        var db = GameData.Db;
        var title = HudTheme.MakeRow(_craftRows, HudTheme.Gap / 2);
        // Icon der Kochstelle nur, wenn es eines gibt (das Lagerfeuer hat keines, Buchstaben waeren hier nur Laerm)
        if (HudIcons.TextureOf(id) is not null)
        {
            var stationIcon = HudIcons.For(id, Tr($"FURNITURE_{id}".ToUpperInvariant()), GameData.Tuning.I("build.menu.cost_icon_px"));
            stationIcon.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
            title.AddChild(stationIcon);
        }
        HudTheme.MakeLabel(title, HudTheme.FontTitlePx, HudTheme.Accent).Text = Tr($"FURNITURE_{id}".ToUpperInvariant());

        var rows = craft.Rows();
        for (var i = 0; i < rows.Count; i++)
        {
            var (recipe, block) = rows[i];
            CraftRow(db, recipe, block, i, i == craft.Cursor);
        }

        var hint = HudTheme.MakeLabel(_craftRows, HudTheme.FontSmallPx, HudTheme.InkDim);
        hint.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        hint.Text = string.Format(Tr("CRAFT_HINT"), InputSetup.HotbarKeys, KeyName(InputSetup.Interact), KeyName(InputSetup.Pause));
        _craft.Visible = true;
    }

    /// <summary>
    /// Eine Zeile der Liste als Feld: Tastenkappe, Icon des Ergebnisses und Name, die Zutaten als Icon mit «hab/brauch»
    /// (fehlend in Warnfarbe), dahinter das Ergebnis; gesperrte Zeilen gedimmt mit Grund. Die gewaehlte
    /// Zeile (Mausrad) traegt den Rahmen der gewaehlten Hotbar-Kachel.
    /// </summary>
    private void CraftRow(GameDb db, CookRecipe recipe, CraftService.Block block, int index, bool selected)
    {
        var free = block == CraftService.Block.None;
        var field = HudTheme.MakePanel(_craftRows, HudTheme.Slot(selected));
        var row = HudTheme.MakeRow(field, HudTheme.Gap / 2);
        HudTheme.MakeKeyCap(row, index < InputSetup.HotbarKeys ? (index + 1).ToString() : "·");

        var outId = recipe.Outputs.Keys.First();
        var name = Tr($"CRAFT_{recipe.Id}".ToUpperInvariant());
        var icon = HudIcons.For(outId, name, GameData.Tuning.I("build.menu.cost_icon_px"));
        icon.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        icon.Modulate = free ? Colors.White : OrderLocked;
        row.AddChild(icon);
        var label = HudTheme.MakeLabel(row, HudTheme.FontPx, free ? HudTheme.Ink : OrderLocked);
        label.HorizontalAlignment = HorizontalAlignment.Left;
        label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        label.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        label.Text = name;

        foreach (var (id, need) in recipe.Inputs)
        {
            var have = _inventory.Local.Count(id);
            CraftPair(row, db, id, BuildTab.CostText(have, need), have < need ? HudTheme.Warn : free ? HudTheme.Ink : HudTheme.InkDim);
        }
        HudTheme.MakeLabel(row, HudTheme.FontSmallPx, HudTheme.InkDim).Text = "→";
        foreach (var (id, count) in recipe.Outputs) CraftPair(row, db, id, count.ToString(), HudTheme.Ink);
        if (!free)
        {
            var reason = HudTheme.MakeLabel(row, HudTheme.FontSmallPx, block == CraftService.Block.Missing ? HudTheme.Warn : HudTheme.InkDim);
            reason.Text = Tr(CraftService.BlockKey(block));
        }
    }

    /// <summary>Kleines Icon mit Zahl dahinter (wie im Baumenue).</summary>
    private static void CraftPair(Control parent, GameDb db, string id, string text, Color color)
    {
        var px = GameData.Tuning.I("build.menu.cost_icon_px");
        var pair = HudTheme.MakeRow(parent, HudTheme.Gap / 4);
        var icon = HudIcons.For(id, HudIcons.NameOf(db, id), px);
        icon.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        pair.AddChild(icon);
        var label = HudTheme.MakeLabel(pair, HudTheme.FontSmallPx, color);
        label.Text = text;
        label.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
    }
}
