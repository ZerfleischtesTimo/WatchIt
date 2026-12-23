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
        Check(window[0] >= 1920 * 0.55f, "Das Inventar-Fenster nimmt gut die halbe Bildbreite ein (User: wirkte klein und leer)");
        Check(t.I("hud.tool_columns") * (t.I("hud.tool_slot_px") + t.I("hud.slot_gap_px")) <= t.I("hud.tools_width_px"), "Die Werkzeug-Plaetze passen in ihre Spalte");
        var rows = (t.I("hud.grid_slots") + t.I("hud.grid_columns") - 1) / t.I("hud.grid_columns");
        Check(rows * (t.I("hud.grid_slot_px") + t.I("hud.slot_gap_px")) + t.I("hud.detail_height_px") + t.I("hud.menu_pad_px") * 2 + t.I("hud.font_px") * 4 <= window[1],
            "Raster, Gewicht und Detailzeile passen untereinander ins Fenster");
        Check(t.I("hud.font_small_px") >= 18 && t.I("hud.font_px") > t.I("hud.font_small_px") && t.I("hud.count_font_px") >= t.I("hud.font_small_px"),
            "Schrift bleibt bei 1280x720 lesbar (kleine Schrift mindestens 18 px im Bezugsbild)");
        Check(t.Has("hud.debug_line") && !t.B("hud.debug_line"), "Die Debug-Zeile ist im normalen Spiel aus");
        Check(t.I("hud.ring_width_px") * 2 < t.I("hud.ring_px"), "Der Abbau-Ring ist ein Ring");

        // Baumenue: gleich hohe Kacheln, die samt Kategorien ins Fenster passen
        foreach (var path in new[] { "build.menu.tile_height_px", "build.menu.category_icon_px", "build.menu.cost_icon_px", "build.menu.name_lines" })
            Check(t.Has(path) && t.I(path) > 0, $"tuning '{path}' vorhanden und positiv");
        Check(t.I("build.menu.columns") * (t.I("build.menu.tile_width_px") + t.I("hud.gap_px")) + t.I("build.menu.category_width_px") + t.I("hud.menu_pad_px") * 3 <= window[0],
            "Kategorien und Kacheln passen nebeneinander ins Fenster");
        Check(t.I("build.menu.icon_px") + t.I("hud.gap_px") * 2 <= t.I("build.menu.tile_width_px") && t.I("build.menu.icon_px") * 2 < t.I("build.menu.tile_height_px")
              && t.I("build.menu.lock_px") < t.I("build.menu.icon_px") && t.I("build.menu.cost_icon_px") < t.I("build.menu.icon_px"),
            "Kachel: Icon gross, Schloss und Kosten-Icons kleiner");
        Check(BuildTab.CostText(7, 4) == "7/4", "Kosten-Paar: vorhanden/noetig");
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

        // Detailzeile im Rucksack-Reiter
        var db = GameData.Db;
        string Key(string key) => key;
        var wood = HudBackpackTab.DetailParts(db, "wood", 3, Key);
        Check(wood.Count == 3 && wood[0] == "HUD_DETAIL_WEIGHT" && wood[1] == "HUD_DETAIL_TOTAL" && wood[2] == "HUD_DETAIL_DROP",
            "Detailzeile Material: Gewicht je Stueck, bei mehreren auch zusammen, dazu der Ablege-Hinweis");
        Check(HudBackpackTab.DetailParts(db, "wood", 1, Key).SequenceEqual(new[] { "HUD_DETAIL_WEIGHT", "HUD_DETAIL_DROP" }), "Detailzeile: ein Stueck zeigt nur das Einzelgewicht und den Ablege-Hinweis");
        Check(HudBackpackTab.DetailParts(db, "berries", 1, Key).Contains("HUD_DETAIL_SATIETY") && HudBackpackTab.DetailParts(db, "fish_raw", 1, Key).Contains("HUD_DETAIL_RAW"),
            "Detailzeile Nahrung: Saettigung bzw. «muss gekocht werden»");
        Check(HudBackpackTab.DetailParts(db, "axe", 0, Key).SequenceEqual(new[] { "HUD_DETAIL_TOOL_GATHER", "HUD_DETAIL_TOOL_FELL" })
              && HudBackpackTab.DetailParts(db, "flashlight", 0, Key).Contains("HUD_DETAIL_TOOL_HAND") && HudBackpackTab.DetailParts(db, "gibt_es_nicht", 1, Key).Count == 0,
            "Detailzeile Werkzeug: wofuer es taugt; Unbekanntes bleibt leer");

        foreach (var key in new[]
                 {
                     "HUD_TAB_BACKPACK", "HUD_TAB_QUESTS", "HUD_INV_TOOLS", "HUD_INV_NO_TOOLS", "HUD_INV_WEIGHT", "HUD_INV_CLOSE", "HUD_INV_QUEST_ACTIVE",
                     "HUD_INV_QUEST_DONE", "HUD_INV_QUEST_ALL_DONE", "HUD_INV_QUEST_NONE_DONE", "HUD_TOWER_SHORT",
                     "HUD_DETAIL_HINT", "HUD_DETAIL_WEIGHT", "HUD_DETAIL_TOTAL", "HUD_DETAIL_SATIETY", "HUD_DETAIL_RAW", "HUD_DETAIL_TOOL_GATHER", "HUD_DETAIL_TOOL_ZOOM",
                     "HUD_DETAIL_TOOL_HAND", "HUD_DETAIL_TOOL_WORK", "HUD_PLACE_SET", "HUD_PLACE_ROTATE", "HUD_PLACE_CANCEL", "HUD_MOUSE_LEFT", "HUD_MOUSE_RIGHT", "NODE_HIT",
                 })
            Check(Tr(key) != key, $"Text {key} vorhanden");
    }
}
