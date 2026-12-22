using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer den Werkplatz (<see cref="CraftService"/>): die Liste an der Werkbank als Tafel in der Bildmitte,
/// gleich gebaut wie am Anschlagbrett (Zeilen «1 Axt · 4 Holz, 2 Stein, 1 Kleinteile», Gesperrtes grau mit Grund).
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

    /// <summary>«4 Holz, 2 Stein».</summary>
    private string MaterialList(IReadOnlyDictionary<string, int> items) =>
        string.Join(", ", items.Select(kv => $"{kv.Value} {Tr(Inventory.Info(GameData.Db, kv.Key).NameKey)}"));

    /// <summary>Name und Kosten einer Zeile: Werkzeug «Axt · 4 Holz, 2 Stein», Material «Blech pressen · 3 Altmetall → 1 Blech».</summary>
    private string CraftRowText(CraftingDef recipe) => recipe.Tool is { } tool
        ? CraftRowText(EquipmentName(tool), MaterialList(recipe.Inputs), "")
        : CraftRowText(Tr($"CRAFT_{recipe.Id}".ToUpperInvariant()), MaterialList(recipe.Inputs), MaterialList(recipe.Outputs));

    /// <summary>Reine Zusammensetzung (im Selbsttest geprueft): ohne Ergebnis nur Name und Zutaten.</summary>
    public static string CraftRowText(string name, string inputs, string outputs) =>
        outputs.Length == 0 ? $"{name} · {inputs}" : $"{name} · {inputs} → {outputs}";

    private void RefreshCraft()
    {
        if (CraftService.Current is not { MenuOpen: true, MenuBench: { } bench } craft)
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
        // Icon der Station nur, wenn es eines gibt (das Lagerfeuer hat keines, Buchstaben waeren hier nur Laerm)
        if (HudIcons.TextureOf(bench.Id) is not null)
        {
            var benchIcon = HudIcons.For(bench.Id, Tr($"FURNITURE_{bench.Id}".ToUpperInvariant()), GameData.Tuning.I("build.menu.cost_icon_px"));
            benchIcon.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
            title.AddChild(benchIcon);
        }
        HudTheme.MakeLabel(title, HudTheme.FontTitlePx, HudTheme.Accent).Text = Tr($"FURNITURE_{bench.Id}".ToUpperInvariant());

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
    /// Eine Zeile der Liste als Feld: Tastenkappe, Icon und Name des Ergebnisses, die Zutaten als Icon mit «hab/brauch»
    /// (fehlend in Warnfarbe), bei Material-Rezepten dahinter das Ergebnis; gesperrte Zeilen gedimmt mit Grund. Die gewaehlte
    /// Zeile (Mausrad) traegt den Rahmen der gewaehlten Hotbar-Kachel.
    /// </summary>
    private void CraftRow(GameDb db, CraftingDef recipe, CraftService.Block block, int index, bool selected)
    {
        var free = block == CraftService.Block.None;
        var field = HudTheme.MakePanel(_craftRows, HudTheme.Slot(selected));
        var row = HudTheme.MakeRow(field, HudTheme.Gap / 2);
        HudTheme.MakeKeyCap(row, index < InputSetup.HotbarKeys ? (index + 1).ToString() : "·");

        var outId = recipe.Tool ?? recipe.Outputs.Keys.FirstOrDefault() ?? recipe.Id;
        var name = recipe.Tool is { } tool ? EquipmentName(tool) : Tr($"CRAFT_{recipe.Id}".ToUpperInvariant());
        var icon = HudIcons.For(outId, name, GameData.Tuning.I("build.menu.cost_icon_px"));
        icon.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        icon.Modulate = free ? Colors.White : OrderLocked;
        row.AddChild(icon);
        var label = HudTheme.MakeLabel(row, HudTheme.FontPx, free ? HudTheme.Ink : OrderLocked);
        label.HorizontalAlignment = HorizontalAlignment.Left;
        label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        label.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        label.Text = name;

        var build = BuildService.Current;
        foreach (var (id, need) in recipe.Inputs)
        {
            var have = build?.LocalHave(id) ?? _inventory.Local.Count(id);
            CraftPair(row, db, id, BuildTab.CostText(have, need), have < need ? HudTheme.Warn : free ? HudTheme.Ink : HudTheme.InkDim);
        }
        if (recipe.Tool is null && recipe.Outputs.Count > 0)
        {
            HudTheme.MakeLabel(row, HudTheme.FontSmallPx, HudTheme.InkDim).Text = "→";
            foreach (var (id, count) in recipe.Outputs) CraftPair(row, db, id, count.ToString(), HudTheme.Ink);
        }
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
