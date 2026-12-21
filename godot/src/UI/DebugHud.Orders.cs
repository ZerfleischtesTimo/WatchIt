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

    /// <summary>Tafel in der Bildmitte fuer eine Liste (Anschlagbrett, Werkbank): unsichtbar angelegt, Zeilen kommen in <paramref name="rows"/>.</summary>
    private static PanelContainer MenuPanel(Control root, out VBoxContainer rows)
    {
        var panel = new PanelContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        panel.SetAnchorsPreset(Control.LayoutPreset.Center);
        panel.GrowHorizontal = Control.GrowDirection.Both;
        panel.GrowVertical = Control.GrowDirection.Both;
        panel.AddThemeStyleboxOverride("panel", HudTheme.Panel(HudTheme.MenuPad));
        root.AddChild(panel);
        rows = HudTheme.MakeColumn(panel, HudTheme.Gap / 4);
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
        var size = GameData.Tuning.I("orders.menu_font_size");
        Text(_orderRows, size).Text = string.Format(Tr("ORDER_TITLE"), _economy.Credits);
        Text(_orderRows, size).Text = "";
        var rows = orders.Rows();
        for (var i = 0; i < rows.Count; i++)
        {
            var (entry, block) = rows[i];
            var number = i < InputSetup.HotbarKeys ? (i + 1).ToString() : "·";
            var line = block == OrderService.Block.None
                ? string.Format(Tr("ORDER_ROW"), number, EquipmentName(entry.Id), entry.Price)
                : string.Format(Tr("ORDER_ROW_LOCKED"), number, EquipmentName(entry.Id), entry.Price, BlockText(entry, block));
            var label = Text(_orderRows, size);
            label.HorizontalAlignment = HorizontalAlignment.Left;
            label.Text = (i == orders.Cursor ? "> " : "   ") + line;
            if (block != OrderService.Block.None) label.AddThemeColorOverride("font_color", OrderLocked);
        }
        Text(_orderRows, size).Text = "";
        Text(_orderRows, size).Text = string.Format(Tr("ORDER_HINT"), KeyName(InputSetup.Interact), KeyName(InputSetup.Pause));
        _orders.Visible = true;
    }

    /// <summary>Grund einer gesperrten Zeile: beim Rang mit dessen Namen («ab Feuerwaechter»).</summary>
    private string BlockText(OrderService.Entry entry, OrderService.Block block)
    {
        if (block != OrderService.Block.Rank) return Tr(OrderService.BlockKey(block));
        var rank = GameData.Db.Progression.Ranks.FirstOrDefault(r => r.Rank == entry.MinRank);
        return string.Format(Tr("ORDER_BLOCK_RANK"), rank is null ? entry.MinRank.ToString() : Tr($"PROGRESSION_{rank.Id}".ToUpperInvariant()));
    }
}
