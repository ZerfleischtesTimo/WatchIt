using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD oben rechts: eine kompakte Tafel mit Rang, Vertrauen (Stern) und Gutschriften (Muenze), darunter
/// eine schmale Tafel mit dem aktuellen Auftrag und kleinen Zusaetzen (Turm-Fortschritt, markierte Raeuche mit
/// Peilung, Bestelltes, wartende Lieferung). Die zweite Tafel verschwindet, wenn sie nichts zu sagen hat.
/// </summary>
public partial class DebugHud
{
    private Label _rank = null!;
    private Label _trust = null!;
    private Label _credits = null!;
    private PanelContainer _questPanel = null!;
    private HBoxContainer _questRow = null!;
    private HudGlyph _questGlyph = null!;
    private Label _quest = null!;
    private Label _extras = null!;

    private void SetupStatus(Control root)
    {
        var col = HudTheme.MakeColumn(root, HudTheme.Gap / 2);
        col.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.TopRight, Control.LayoutPresetMode.Minsize, HudTheme.Margin);
        col.GrowHorizontal = Control.GrowDirection.Begin;

        var panel = HudTheme.MakePanel(col);
        panel.SizeFlagsHorizontal = Control.SizeFlags.ShrinkEnd;
        var row = HudTheme.MakeRow(panel);
        _rank = Text(row, HudTheme.FontPx);
        row.AddChild(new Control { CustomMinimumSize = new Vector2(HudTheme.Gap / 2f, 0f), MouseFilter = Control.MouseFilterEnum.Ignore });
        HudGlyph.Make(row, HudGlyph.Kind.Trust, HudTheme.Ink, HudTheme.GlyphPx);
        _trust = Number(row);
        HudGlyph.Make(row, HudGlyph.Kind.Coin, HudTheme.Accent, HudTheme.GlyphPx);
        _credits = Number(row);

        _questPanel = HudTheme.MakePanel(col);
        _questPanel.SizeFlagsHorizontal = Control.SizeFlags.ShrinkEnd;
        var lines = HudTheme.MakeColumn(_questPanel, HudTheme.Gap / 4);
        _questRow = HudTheme.MakeRow(lines);
        _questGlyph = HudGlyph.Make(_questRow, HudGlyph.Kind.Task, HudTheme.Accent, HudTheme.GlyphPx * 2 / 3);
        _questGlyph.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        _quest = WrappedLine(_questRow, HudTheme.FontSmallPx, HudTheme.Ink);
        _extras = WrappedLine(lines, HudTheme.FontSmallPx, HudTheme.InkDim);

        _economy.Changed += RefreshStatus;
        _fires.Changed += RefreshStatus;
        if (Build.TowerRepair.Current is { } repair)
        {
            repair.Changed += RefreshStatus;
            repair.Changed += RefreshActiveTab; // Auftrags-Reiter: Fehlliste zur naechsten Turmstufe
        }
    }

    private static Label Number(Control parent)
    {
        var label = HudTheme.MakeLabel(parent, HudTheme.FontPx);
        label.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        return label;
    }

    /// <summary>Linksbuendige Zeile fester Breite, die bei langen Texten umbricht statt die Tafel zu verbreitern.</summary>
    private static Label WrappedLine(Control parent, int size, Color color)
    {
        var label = HudTheme.MakeLabel(parent, size, color);
        label.HorizontalAlignment = HorizontalAlignment.Left;
        label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        label.CustomMinimumSize = new Vector2(HudTheme.QuestWidth, 0f);
        label.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        return label;
    }

    private void RefreshStatus()
    {
        if (_rank is null || _extras is null) return; // Ereignis vor dem Aufbau
        _rank.Text = Tr($"PROGRESSION_{_economy.Rank.Id}".ToUpperInvariant());
        _trust.Text = _economy.Trust.ToString();
        _credits.Text = _economy.Credits.ToString();

        var lines = new List<string>();
        if (Build.TowerRepair.Current is { Total: > 0 } repair && repair.DoneCount < repair.Total)
            lines.Add(string.Format(Tr("HUD_TOWER_SHORT"), repair.DoneCount, repair.Total));
        lines.AddRange(_fires.MarkedForHud().Select(m => string.Format(Tr("HUD_MARKED"), Tr($"WORLD_{m.Sector}"), m.Bearing)));
        if (OrderService.Current is { } orders)
        {
            if (orders.Pending.Count > 0)
                lines.Add(string.Format(Tr("HUD_ORDERED"), string.Join(", ", orders.Pending.Select(o => EquipmentName(o.Id)))));
            if (orders.CrateFilled) lines.Add(Tr("HUD_DELIVERY_WAITING"));
        }
        SetLine(_extras, string.Join("\n", lines));
        _questRow.Visible = _quest.Text.Length > 0;
        _questPanel.Visible = _questRow.Visible || _extras.Visible;
    }
}
