using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.UI;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuers Spiel-HUD (<see cref="HudTheme"/>, <see cref="HudIcons"/>, Inventar-Fenster): Tuning-Pfade, Texte, reine Hilfsfunktionen.</summary>
public partial class SelfTest
{
    private void TestHud()
    {
        var t = GameData.Tuning;
        foreach (var path in HudTheme.ColorPaths)
            Check(t.Has(path) && t.FArr(path) is { Length: 3 or 4 } c && c.All(v => v is >= 0f and <= 1f), $"tuning '{path}' ist eine Farbe");
        foreach (var path in HudTheme.IntPaths)
            Check(t.Has(path) && t.I(path) > 0, $"tuning '{path}' vorhanden und positiv");
        foreach (var path in HudTheme.SizePaths)
            Check(t.Has(path) && t.FArr(path) is { Length: 2 } s && s.All(v => v > 0f), $"tuning '{path}' hat Breite und Hoehe");
        foreach (var path in HudTheme.FloatPaths)
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(t.Has("hud.danger_colors") && t.Count("hud.danger_colors") == FireRules.DangerMax(t), "Jede Gefahrenstufe hat eine HUD-Farbe");
        for (var i = 0; i < t.Count("hud.danger_colors"); i++)
            Check(t.FArr($"hud.danger_colors.{i}").Length is 3 or 4, $"tuning 'hud.danger_colors.{i}' ist eine Farbe");
        Check(t.F("hud.weight_warn") <= 1f && t.F("hud.icon_saturation") <= 1f && t.F("hud.icon_value") <= 1f && t.F("hud.icon_font_scale") < 1f,
            "HUD-Anteile liegen in 0..1");

        // Das Fenster und die Hotbar passen ins Bezugsbild (1920x1080; kleinere Fenster skalieren mit)
        var window = t.FArr("hud.window_px");
        var margin = t.I("hud.margin_px");
        Check(window[0] <= 1920 - margin * 2 && window[1] <= 1080 - margin * 2, "Das Inventar-Fenster passt ins Bild");
        var gridWidth = t.I("hud.grid_columns") * (t.I("hud.grid_slot_px") + t.I("hud.slot_gap_px"));
        Check(gridWidth + t.I("hud.tools_width_px") + t.I("hud.menu_pad_px") * 3 <= window[0], "Raster und Werkzeugliste passen nebeneinander ins Fenster");
        Check(t.I("hud.icon_pad_px") * 2 < t.I("hud.slot_px") && t.I("hud.icon_pad_px") * 2 < t.I("hud.grid_slot_px"), "In jedem Platz bleibt Raum fuers Icon");
        var hotbar = GameData.Db.Equipment.HotbarSlots * (t.I("hud.slot_px") + t.I("hud.slot_gap_px")) + t.FArr("hud.weight_bar_px")[0];
        var side = margin + t.FArr("hud.bar_px")[0] + t.I("hud.glyph_px") + t.I("hud.pad_px") * 2 + t.I("hud.gap_px");
        Check(hotbar / 2f + side < 1920 / 2f, "Hotbar und Saettigung ueberdecken sich nicht");

        // Eingabe
        Check(InputMap.HasAction(InputSetup.Inventory) && InputMap.ActionGetEvents(InputSetup.Inventory).OfType<InputEventKey>().Count() >= 2,
            "Aktion 'inventory' hat zwei Tasten (Tab und I)");
        Check(InputMap.ActionGetEvents(InputSetup.Inventory).OfType<InputEventKey>().All(k =>
                !InputMap.ActionGetEvents(InputSetup.Interact).OfType<InputEventKey>().Any(o => o.PhysicalKeycode == k.PhysicalKeycode)),
            "Die Inventar-Taste ist nicht die Interaktionstaste");

        // Reine Hilfsfunktionen
        Check(HudIcons.Initials("Taschenlampe") == "Ta" && HudIcons.Initials("holz") == "Ho" && HudIcons.Initials("X") == "X" && HudIcons.Initials(" ·") == "?",
            "Platzhalter-Icon: zwei Buchstaben aus dem Namen");
        Check(Mathf.IsEqualApprox(HudIcons.HueFor("wood"), HudIcons.HueFor("wood")) && HudIcons.HueFor("wood") is >= 0f and < 1f
              && !Mathf.IsEqualApprox(HudIcons.HueFor("wood"), HudIcons.HueFor("stone")), "Platzhalter-Farbe folgt fest aus der Kennung");
        Check(HudIcons.PathOf("axe") == "res://assets/icons/axe.png", "Icon-Datei liegt unter assets/icons/<id>.png");
        Check(Mathf.IsEqualApprox(DebugHud.WeightFill(5f, 20f), 0.25f) && DebugHud.WeightFill(30f, 20f) == 1f && DebugHud.WeightFill(1f, 0f) == 1f,
            "Gewichtsbalken: Anteil, begrenzt auf voll");
        Check(DebugHud.NameAlpha(1.5f, 0.5f) == 1f && Mathf.IsEqualApprox(DebugHud.NameAlpha(0.25f, 0.5f), 0.5f) && DebugHud.NameAlpha(0f, 0.5f) == 0f,
            "Name ueber der Hotbar: erst voll, dann auslaufend");
        Check(HudBackpackTab.SlotCount(0, 24, 6) == 24 && HudBackpackTab.SlotCount(25, 24, 6) == 30, "Rucksack-Raster: Mindestzahl, sonst volle Reihen");

        foreach (var key in new[]
                 {
                     "HUD_TAB_BACKPACK", "HUD_TAB_QUESTS", "HUD_INV_TOOLS", "HUD_INV_NO_TOOLS", "HUD_INV_WEIGHT", "HUD_INV_CLOSE", "HUD_INV_QUEST_ACTIVE",
                     "HUD_INV_QUEST_DONE", "HUD_INV_QUEST_ALL_DONE", "HUD_INV_QUEST_NONE_DONE", "HUD_TOWER_SHORT",
                 })
            Check(Tr(key) != key, $"Text {key} vorhanden");
    }
}
