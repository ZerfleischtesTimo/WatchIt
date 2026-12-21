using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer Bestellungen (<see cref="OrderService"/>): die Liste am Anschlagbrett als Tafel in der Bildmitte
/// (Zeilen «1 Axt · 50 CR», Gesperrtes grau mit Grund) und unter dem Rucksack die Zeile «Bestellt: Axt (morgen frueh)».
/// </summary>
public partial class DebugHud
{
    private static readonly Color OrderLocked = new(0.62f, 0.58f, 0.52f, 0.85f);

    private PanelContainer _orders = null!;
    private VBoxContainer _orderRows = null!;

    /// <summary>Tafel in der Bildmitte fuer eine Liste (Anschlagbrett, Werkbank): unsichtbar angelegt, Zeilen kommen in <paramref name="rows"/>.</summary>
    private static PanelContainer MenuPanel(Control root, out VBoxContainer rows)
    {
        var panel = new PanelContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        panel.SetAnchorsPreset(Control.LayoutPreset.Center);
        panel.GrowHorizontal = Control.GrowDirection.Both;
        panel.GrowVertical = Control.GrowDirection.Both;
        var style = new StyleBoxFlat
        {
            BgColor = new Color(0.1f, 0.07f, 0.05f, 0.92f), BorderColor = new Color(0.97f, 0.93f, 0.85f, 0.6f),
            ContentMarginLeft = 28, ContentMarginRight = 28, ContentMarginTop = 18, ContentMarginBottom = 18,
        };
        style.SetBorderWidthAll(2);
        panel.AddThemeStyleboxOverride("panel", style);
        root.AddChild(panel);
        rows = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        panel.AddChild(rows);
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

    /// <summary>Zeilen unter dem Rucksack: was bestellt ist und ob eine Lieferung wartet.</summary>
    private string OrdersLine()
    {
        if (OrderService.Current is not { } orders) return "";
        var text = "";
        if (orders.Pending.Count > 0)
            text += "\n" + string.Format(Tr("HUD_ORDERED"), string.Join(", ", orders.Pending.Select(o => EquipmentName(o.Id))));
        if (orders.CrateFilled) text += "\n" + Tr("HUD_DELIVERY_WAITING");
        return text;
    }

    private void RefreshOrders()
    {
        RefreshBackpack();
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
