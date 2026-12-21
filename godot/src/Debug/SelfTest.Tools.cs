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
        Check(start.Contains("hammer") && !start.Contains(ToolService.Hands), "Hammer ist Startwerkzeug, die leere Hand kein Hotbar-Platz");
        Check(start.Count <= db.Equipment.HotbarSlots, "Startwerkzeuge passen in die Hotbar");
        Check(db.Equipment.HotbarSlots <= InputSetup.HotbarKeys, "Jeder Hotbar-Platz hat eine Zifferntaste");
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
        foreach (var key in new[] { "HUD_TOOL_GAINED", "HUD_NEEDS_TOOL" }) Check(Tr(key) != key, $"Text '{key}' vorhanden");
    }
}
