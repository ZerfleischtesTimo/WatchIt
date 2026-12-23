using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer Bestellungen (<see cref="OrderService"/>): die Liste am Anschlagbrett als Tafel in der Bildmitte
/// (Zeilen «1 Axt · 50 CR», Gesperrtes grau mit Grund). Was bestellt ist, steht klein unter dem Auftrag (<c>DebugHud.Status.cs</c>).
/// </summary>
public partial class DebugHud
{
    private static Color OrderLocked => new(HudTheme.InkDim, 0.7f);

    private PanelContainer _orders = null!;
    private VBoxContainer _orderRows = null!;

    /// <summary>Tafel in der Bildmitte fuer eine Liste (Anschlagbrett, Kochstelle): unsichtbar angelegt, Zeilen kommen in <paramref name="rows"/>.</summary>
    private static PanelContainer MenuPanel(Control root, out VBoxContainer rows)
    {
        var panel = new PanelContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        panel.SetAnchorsPreset(Control.LayoutPreset.Center);
        panel.GrowHorizontal = Control.GrowDirection.Both;
        panel.GrowVertical = Control.GrowDirection.Both;
        panel.AddThemeStyleboxOverride("panel", HudTheme.Panel(HudTheme.MenuPad));
        root.AddChild(panel);
        rows = HudTheme.MakeColumn(panel, HudTheme.Gap / 2);
        return panel;
    }

    private void SetupOrders(Control root)
    {
        _orders = MenuPanel(root, out _orderRows);

        if (OrderService.Current is not { } orders) return;
        orders.Changed += RefreshOrders;
        RefreshOrders();
    }

    private string EquipmentName(string id) => Tr($"EQUIPMENT_{id}".ToUpperInvariant());

    private void RefreshOrders()
    {
        RefreshStatus();
        RefreshActiveTab();
        if (OrderService.Current is not { MenuOpen: true } orders)
        {
            _orders.Visible = false;
            return;
        }

        foreach (var child in _orderRows.GetChildren())
        {
            _orderRows.RemoveChild(child);
            child.QueueFree();
        }
        var title = HudTheme.MakeRow(_orderRows, HudTheme.Gap / 2);
        var heading = HudTheme.MakeLabel(title, HudTheme.FontTitlePx, HudTheme.Accent);
        heading.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        heading.Text = string.Format(Tr("ORDER_TITLE"), _economy.Credits);
        var rows = orders.Rows();
        for (var i = 0; i < rows.Count; i++)
        {
            var (entry, block) = rows[i];
            OrderRow(entry, block, i, i == orders.Cursor);
        }
        var hint = HudTheme.MakeLabel(_orderRows, HudTheme.FontSmallPx, HudTheme.InkDim);
        hint.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        hint.Text = string.Format(Tr("ORDER_HINT"), KeyName(InputSetup.Interact), KeyName(InputSetup.Pause));
        _orders.Visible = true;
    }

    /// <summary>Eine Zeile als Feld wie an der Kochstelle: Tastenkappe, Icon, Name, Preis mit Muenze, bei Sperre der Grund.</summary>
    private void OrderRow(OrderService.Entry entry, OrderService.Block block, int index, bool selected)
    {
        var free = block == OrderService.Block.None;
        var field = HudTheme.MakePanel(_orderRows, HudTheme.Slot(selected));
        var row = HudTheme.MakeRow(field, HudTheme.Gap / 2);
        HudTheme.MakeKeyCap(row, index < InputSetup.HotbarKeys ? (index + 1).ToString() : "·");
        var name = EquipmentName(entry.Id);
        var icon = HudIcons.For(entry.Id, name, GameData.Tuning.I("build.menu.cost_icon_px"));
        icon.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        icon.Modulate = free ? Colors.White : OrderLocked;
        row.AddChild(icon);
        var label = HudTheme.MakeLabel(row, HudTheme.FontPx, free ? HudTheme.Ink : OrderLocked);
        label.HorizontalAlignment = HorizontalAlignment.Left;
        label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        label.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        label.Text = name;
        var price = HudTheme.MakeRow(row, HudTheme.Gap / 4);
        HudGlyph.Make(price, HudGlyph.Kind.Coin, block == OrderService.Block.Credits ? HudTheme.Warn : HudTheme.Accent, HudTheme.GlyphPx * 2 / 3);
        var amount = HudTheme.MakeLabel(price, HudTheme.FontSmallPx, block == OrderService.Block.Credits ? HudTheme.Warn : free ? HudTheme.Ink : HudTheme.InkDim);
        amount.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        amount.Text = entry.Price.ToString();
        if (free) return;
        var reason = HudTheme.MakeLabel(row, HudTheme.FontSmallPx, HudTheme.InkDim);
        reason.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        reason.Text = BlockText(entry, block);
    }

    /// <summary>Grund einer gesperrten Zeile: beim Rang mit dessen Namen («ab Feuerwaechter»).</summary>
    private string BlockText(OrderService.Entry entry, OrderService.Block block)
    {
        if (block != OrderService.Block.Rank) return Tr(OrderService.BlockKey(block));
        var rank = GameData.Db.Progression.Ranks.FirstOrDefault(r => r.Rank == entry.MinRank);
        return string.Format(Tr("ORDER_BLOCK_RANK"), rank is null ? entry.MinRank.ToString() : Tr($"PROGRESSION_{rank.Id}".ToUpperInvariant()));
    }
}
