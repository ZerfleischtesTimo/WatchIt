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
        var size = GameData.Tuning.I("craft.menu_font_size");
        Text(_craftRows, size).Text = Tr($"FURNITURE_{bench.Id}".ToUpperInvariant());
        Text(_craftRows, size).Text = "";
        var rows = craft.Rows();
        for (var i = 0; i < rows.Count; i++)
        {
            var (recipe, block) = rows[i];
            var number = i < InputSetup.HotbarKeys ? (i + 1).ToString() : "·";
            var line = block == CraftService.Block.None
                ? string.Format(Tr("CRAFT_ROW"), number, CraftRowText(recipe))
                : string.Format(Tr("CRAFT_ROW_LOCKED"), number, CraftRowText(recipe), Tr(CraftService.BlockKey(block)));
            var label = Text(_craftRows, size);
            label.HorizontalAlignment = HorizontalAlignment.Left;
            label.Text = (i == craft.Cursor ? "> " : "   ") + line;
            if (block != CraftService.Block.None) label.AddThemeColorOverride("font_color", OrderLocked);
        }
        Text(_craftRows, size).Text = "";
        Text(_craftRows, size).Text = string.Format(Tr("CRAFT_HINT"), InputSetup.HotbarKeys, KeyName(InputSetup.Interact), KeyName(InputSetup.Pause));
        _craft.Visible = true;
    }
}
