using System.Linq;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer Werkzeuge (<see cref="ToolService"/>): Startwerkzeuge, Ertragsfaktoren, Modelle, Texte, Tuning.</summary>
public partial class SelfTest
{
    private void TestTools()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        foreach (var path in new[] { "tools.view_offset_m", "tools.view_rotation_deg", "tools.remote_offset_m", "tools.remote_rotation_deg", "tools.placeholder_size_m", "tools.hud_color" })
            Check(t.Has(path) && t.FArr(path).Length == 3, $"tuning '{path}' hat drei Werte");
        Check(t.I("tools.hud_font_size") > 0 && t.I("tools.hud_margin_px") >= 0, "Hotbar-Schrift und Rand gesetzt");

        var start = ToolService.StartTools(db).ToList();
        Check(start.Contains("hammer") && !start.Contains(ToolService.Hands), "Hammer ist Startwerkzeug, die leere Hand kein Werkzeug");
        Check(db.Equipment.HotbarSlots <= InputSetup.HotbarKeys, "Jeder Hotbar-Platz hat eine Zifferntaste");
        foreach (var path in new[] { "tools.view_scale", "tools.view_item_scale", "tools.remote_scale", "tools.remote_item_scale" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' positiv");
        // Arbeitswerkzeuge belegen keinen Platz: Die Hotbar zeigt Handgeraete und den Rucksack.
        Check(ToolService.IsHandheld(db, "flashlight") && !ToolService.IsHandheld(db, "axe") && !ToolService.IsHandheld(db, "hammer"), "Taschenlampe ist Handgeraet, Axt und Hammer nicht");
        var bar = ToolService.HotbarEntries(db, new[] { "hammer", "axe", "flashlight" }, new[] { "wood", "berries" }, 5);
        Check(bar.SequenceEqual(new[] { "flashlight", "berries", "wood" }), "Hotbar: Handgeraete, dann Rucksack nach Kennung, keine Arbeitswerkzeuge");
        Check(ToolService.HotbarEntries(db, new[] { "flashlight" }, new[] { "a", "b", "c", "d", "e", "f" }, 5).Count == 5, "Hotbar ist auf die Platzzahl begrenzt");
        Check(ToolService.BestFor(db, new[] { "hammer", "axe", "saw_bow" }, "wood").Tool == "saw_bow", "Bestes Werkzeug fuer Holz ist die Buegelsaege");
        Check(ToolService.BestFor(db, new[] { "hammer", "axe" }, "stone") is { Tool: "", Mult: 0f }, "Ohne Spitzhacke kein Werkzeug fuer Stein");
        Check(ToolService.HeldModel(db, "axe") == "SM_Tool_Axe" && ToolService.HeldModel(db, "small_parts") == "SM_Item_SmallParts", "Modellname fuer Werkzeug und Gegenstand");
        foreach (var id in db.Materials.Materials.Select(m => m.Id))
            Check(Godot.ResourceLoader.Exists($"res://assets/models/{ToolService.HeldModel(db, id)}.glb"), $"Modell fuer Gegenstand '{id}' vorhanden");
        Check(!ToolService.IsCarried(db, "spotting_scope") && !ToolService.IsCarried(db, "gibt_es_nicht"), "Aufgestelltes und Unbekanntes nimmt man nicht in die Hand");

        Check(ToolService.GatherMult(db, "axe", "wood") > 0f && ToolService.GatherMult(db, "axe", "stone") == 0f, "Axt taugt fuer Holz, nicht fuer Stein");
        Check(ToolService.GatherMult(db, "saw_bow", "wood") > ToolService.GatherMult(db, "axe", "wood"), "Buegelsaege bringt mehr Holz als die Axt");
        Check(ToolService.GatherMult(db, ToolService.Hands, "wood") == 0f, "Leere Hand hat keinen Ertragsfaktor");
        Check(ToolService.ModelName("saw_bow") == "SM_Tool_SawBow" && ToolService.ModelName("axe") == "SM_Tool_Axe", "Modellname aus der Kennung");

        foreach (var tool in db.Equipment.Tools.Where(d => ToolService.IsCarried(db, d.Id)))
        {
            Check(Godot.ResourceLoader.Exists($"res://assets/models/{ToolService.ModelName(tool.Id)}.glb"), $"Modell fuer Werkzeug '{tool.Id}' vorhanden");
            Check(Tr($"EQUIPMENT_{tool.Id}".ToUpperInvariant()) != $"EQUIPMENT_{tool.Id}".ToUpperInvariant(), $"Name fuer Werkzeug '{tool.Id}' uebersetzt");
        }

        var toolTypes = ResourceNodes.ToolTypes(db, t).ToList();
        Check(toolTypes.Any(d => d.Id == "fallen_tree") && toolTypes.Any(d => d.Id == "boulder"), "Umgestuerzter Baum und Felsbrocken stehen in der Welt");
        foreach (var def in toolTypes)
        {
            Check(db.ToolById.ContainsKey(def.Tool!) && ToolService.GatherMult(db, def.Tool!, def.Material) > 0f, $"Werkzeug '{def.Tool}' taugt fuer '{def.Id}'");
            Check(!ResourceNodes.ToolFits(db, def, ToolService.Hands), $"'{def.Id}' geht nicht mit leerer Hand");
            var key = $"HUD_NEED_{def.Tool}".ToUpperInvariant();
            Check(Tr(key) != key, $"Hinweistext '{key}' vorhanden");
        }
        Check(ResourceNodes.PlacedTypes(db).All(d => ResourceNodes.ToolFits(db, d, ToolService.Hands)), "Stellen ohne Werkzeug gehen mit leerer Hand");
        Check(VegetationTint.ChunkOf(10f, -10f, 64f) == (0, -1) && VegetationTint.ChunkOf(64f, 0f, 64f) == (1, 0) && VegetationTint.ChunkOf(-0.1f, 127.9f, 64f) == (-1, 1),
            "Wald-Kacheln: Lage → Kachel-Index (auch negativ)");
        Check(GameData.Tuning.F("tint.chunks.lod_begin_m") > GameData.Tuning.F("tint.chunks.size_m") && Wind.SwayFor(GameData.Tuning, "SM_Env_RockA") == 0f && Wind.SwayFor(GameData.Tuning, "SM_Env_FirA") > 0f,
            "Fernmodell beginnt hinter der ersten Kachel; Felsen stehen still, Tannen wiegen sich");
        Check(ResourceNodes.IsEndless(GameData.Tuning, "fishing_spot") && !ResourceNodes.IsEndless(GameData.Tuning, "lumber_stack"),
            "Die Angelstelle ist unerschoepflich, der Bretterstapel einmalig");
        Check(Enumerable.Range(0, GameData.Tuning.Count("interact.node_endless")).All(i => db.World.ResourceNodes.Any(d => d.Id == GameData.Tuning.S($"interact.node_endless.{i}"))),
            "interact.node_endless nennt nur bekannte Stellen");
        foreach (var key in new[] { "HUD_TOOL_GAINED", "HUD_NEEDS_TOOL" }) Check(Tr(key) != key, $"Text '{key}' vorhanden");
    }
}
