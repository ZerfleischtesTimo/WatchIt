using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer den Hunger (<see cref="SurvivalService"/>): Tuning-Pfade, Verbrauch, Stufen, Nahrung, Texte, Spielstand.</summary>
public partial class SelfTest
{
    private void TestSurvival()
    {
        var t = GameData.Tuning;
        var db = GameData.Db;
        foreach (var path in new[]
                 {
                     "survival.satiety_max", "survival.satiety_start", "survival.satiety_decay_per_game_hour_awake",
                     "survival.satiety_decay_per_game_hour_sleep", "survival.sleep_satiety_floor", "survival.hungry_threshold",
                     "survival.hungry_stamina_regen_mult", "survival.weak_threshold", "survival.weak_move_mult",
                     "survival.weak_stamina_regen_mult", "survival.starving_stamina_regen_mult",
                 })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        var (max, start) = (t.F("survival.satiety_max"), t.F("survival.satiety_start"));
        var (awake, asleep, floor) = (t.F("survival.satiety_decay_per_game_hour_awake"), t.F("survival.satiety_decay_per_game_hour_sleep"), t.F("survival.sleep_satiety_floor"));
        var (hungry, weak) = (t.F("survival.hungry_threshold"), t.F("survival.weak_threshold"));
        Check(start <= max && start >= hungry, "Man startet satt und nicht ueber dem Maximum");
        Check(weak < hungry && hungry < max && floor < hungry, "Schwellen liegen in der Reihenfolge schwach < hungrig < Maximum, Schlafdeckel unter hungrig");
        Check(asleep < awake, "Im Schlaf sinkt die Saettigung langsamer");

        // Verbrauch als reine Funktion
        Check(Mathf.IsEqualApprox(SurvivalService.Decayed(80f, 2f, 4f, 0f), 72f), "Zwei Stunden wach kosten zweimal den Stundenwert");
        Check(Mathf.IsEqualApprox(SurvivalService.Decayed(3f, 2f, 4f, 0f), 0f), "Die Saettigung faellt nicht unter 0");
        Check(Mathf.IsEqualApprox(SurvivalService.Decayed(12f, 9f, 1.5f, 10f), 10f), "Im Schlaf haelt der Deckel");
        Check(Mathf.IsEqualApprox(SurvivalService.Decayed(6f, 9f, 1.5f, 10f), 6f), "Wer unter dem Deckel einschlaeft, wacht nicht satter und nicht hungriger auf");
        Check(Mathf.IsEqualApprox(SurvivalService.Decayed(50f, -1f, 4f, 0f), 50f), "Negative Zeit aendert nichts");
        Check(SurvivalService.Decayed(start, 24f, asleep, floor) > 0f, "Eine durchgeschlafene Nacht endet nie bei 0");
        Check(SurvivalService.Decayed(max, 15f, awake, 0f) > weak, "Ein wacher Tag (15 h) macht aus satt nicht schwach");

        // Essen
        Check(Mathf.IsEqualApprox(SurvivalService.Eaten(40f, 6, 100f), 46f) && Mathf.IsEqualApprox(SurvivalService.Eaten(98f, 6, 100f), 100f), "Essen saettigt bis zum Maximum");
        Check(SurvivalService.IsFull(99.6f, 100f) && !SurvivalService.IsFull(99.4f, 100f), "Satt ist, wer in der Anzeige beim Maximum steht");

        // Stufen
        Check(SurvivalService.StageOf(t, max) == SurvivalService.Stage.Fed && SurvivalService.StageOf(t, hungry) == SurvivalService.Stage.Fed, "Ab der Hunger-Schwelle ist man satt");
        Check(SurvivalService.StageOf(t, hungry - 0.1f) == SurvivalService.Stage.Hungry && SurvivalService.StageOf(t, weak) == SurvivalService.Stage.Hungry, "Unter der Hunger-Schwelle ist man hungrig");
        Check(SurvivalService.StageOf(t, weak - 0.1f) == SurvivalService.Stage.Weak && SurvivalService.StageOf(t, 0.1f) == SurvivalService.Stage.Weak, "Unter der Schwach-Schwelle ist man schwach");
        Check(SurvivalService.StageOf(t, 0f) == SurvivalService.Stage.Starving, "Bei 0 gilt die staerkste Stufe");
        var stages = new[] { SurvivalService.Stage.Fed, SurvivalService.Stage.Hungry, SurvivalService.Stage.Weak, SurvivalService.Stage.Starving };
        var regen = stages.Select(s => SurvivalService.RegenFactor(t, s)).ToArray();
        Check(Mathf.IsEqualApprox(regen[0], 1f) && regen.Zip(regen.Skip(1), (a, b) => a > b).All(ok => ok) && regen[^1] > 0f,
            "Die Ausdauer erholt sich mit jeder Stufe langsamer, aber immer");
        Check(Mathf.IsEqualApprox(SurvivalService.MoveFactor(t, SurvivalService.Stage.Hungry), 1f) &&
              SurvivalService.MoveFactor(t, SurvivalService.Stage.Weak) is > 0f and < 1f &&
              Mathf.IsEqualApprox(SurvivalService.MoveFactor(t, SurvivalService.Stage.Starving), SurvivalService.MoveFactor(t, SurvivalService.Stage.Weak)),
            "Erst wer schwach ist, geht langsamer");
        Check(SurvivalService.StageKey(SurvivalService.Stage.Fed).Length == 0, "Satt meldet nichts");
        foreach (var stage in stages.Skip(1))
            Check(Tr(SurvivalService.StageKey(stage)) != SurvivalService.StageKey(stage), $"Text {SurvivalService.StageKey(stage)} vorhanden");

        // Nahrung: Naehrwert, Text, essbar oder roh
        Check(db.Materials.Food.Count > 0, "Nahrung geladen");
        foreach (var food in db.Materials.Food)
        {
            Check(food.Satiety > 0 && food.Satiety <= max, $"Nahrung {food.Id} hat einen Naehrwert bis zum Maximum");
            Check(Tr(food.NameKey) != food.NameKey, $"Text {food.NameKey} vorhanden");
            Check(SurvivalService.FoodOf(db, food.Id) == food && Inventory.IsKnown(db, food.Id), $"Nahrung {food.Id} ist im Rucksack bekannt");
            if (food.CookTo is { } cooked)
                Check(SurvivalService.FoodOf(db, cooked) is { } meal && SurvivalService.IsEdible(db, cooked) && meal.Satiety > food.Satiety,
                    $"Aus {food.Id} wird gekocht etwas Essbares, das mehr saettigt");
        }
        Check(SurvivalService.IsEdible(db, "berries") && SurvivalService.IsEdible(db, "ration"), "Beeren und Ration sind essbar");
        Check(!SurvivalService.IsEdible(db, "fish_raw") && SurvivalService.FoodOf(db, "fish_raw") is { } raw && SurvivalService.NeedsCooking(raw), "Roher Fisch muss gekocht werden");
        Check(SurvivalService.IsEdible(db, "fish_cooked"), "Gebratener Fisch ist essbar");
        Check(db.Materials.Food.Any(f => SurvivalService.IsEdible(db, f.Id) && f.Recipe is null), "Mindestens eine Nahrung ist ohne Kochen essbar");
        Check(SurvivalService.FoodOf(db, "wood") is null && !SurvivalService.IsEdible(db, "wood") && !SurvivalService.IsEdible(db, "gibt_es_nicht"), "Material ist keine Nahrung");
        Check(ToolService.HotbarEntries(db, new[] { "axe" }, new[] { "berries" }, db.Equipment.HotbarSlots).Contains("berries"), "Nahrung aus dem Rucksack liegt in der Hotbar");

        Check(InputMap.HasAction(InputSetup.Use) && InputMap.ActionGetEvents(InputSetup.Use).OfType<InputEventMouseButton>().Any(m => m.ButtonIndex == MouseButton.Left),
            "Benutzen liegt auf der linken Maustaste");
        foreach (var key in new[] { "HUD_SATIETY", "HUD_EAT_HINT", "HUD_EAT_RAW", "HUD_EAT_FULL", "HUD_ATE", "HUD_MOUSE_LEFT" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        var save = new Save.SaveData { Players = { ["Abe"] = new Save.PlayerSave { Satiety = 41.5f }, ["Alt"] = new Save.PlayerSave() } };
        var back = Save.SaveService.RoundTrip(save);
        Check(back is not null && back.Players["Abe"].Satiety is { } kept && Mathf.IsEqualApprox(kept, 41.5f), "Die Saettigung bleibt im Spielstand erhalten");
        Check(back is not null && back.Players["Alt"].Satiety is null, "Ein Stand ohne Saettigung bleibt ohne (Startwert gilt)");
    }
}
