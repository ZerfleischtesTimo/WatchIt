using System.Collections.Generic;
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
        TestFaint();
    }

    /// <summary>Ohnmacht durch Hunger (<c>SurvivalService.Faint.cs</c>): Tuning-Pfade, Zaehler, Verlust, Schleier, Text.</summary>
    private void TestFaint()
    {
        var t = GameData.Tuning;
        var db = GameData.Db;
        foreach (var path in new[]
                 {
                     "survival.zero_to_faint_s", "survival.faint_fade_s", "survival.faint_dark_s", "survival.faint_wake_lift_m", "survival.faint_wake_side_m",
                     "penalties.faint.satiety_after", "sleep.start_cot_height_m", "time.real_s_per_game_min",
                 })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        foreach (var path in new[] { "penalties.faint.carried_material_loss", "penalties.faint.time_skip_game_hours", "penalties.faint.trust_loss" })
            Check(t.Has(path) && t.F(path) >= 0f, $"tuning '{path}' vorhanden und nicht negativ");
        Check(t.F("penalties.faint.carried_material_loss") <= 1f, "Bei der Ohnmacht geht hoechstens alles Material verloren");
        Check(t.I("penalties.faint.trust_loss") >= 0, "Der Vertrauensverlust der Ohnmacht ist eine ganze Zahl");
        var after = t.F("penalties.faint.satiety_after");
        Check(after <= t.F("survival.satiety_max") && SurvivalService.StageOf(t, after) != SurvivalService.Stage.Starving,
            "Nach der Ohnmacht ist der Magen nicht mehr leer");
        Check(t.F("penalties.faint.time_skip_game_hours") < 24f, "Die Ohnmacht kostet weniger als einen Tag");

        // Zaehler als reine Funktion
        var limit = t.F("survival.zero_to_faint_s");
        Check(SurvivalService.FaintTick(limit - 1f, 0.5f, false, 5f, limit) == (0f, false), "Ueber 0 Saettigung faengt der Zaehler neu an");
        Check(SurvivalService.FaintTick(10f, 0f, false, 5f, 60f) == (15f, false), "Bei 0 Saettigung laeuft der Zaehler");
        Check(SurvivalService.FaintTick(10f, 0f, true, 5f, 60f) == (10f, false), "Im Schlaf steht der Zaehler: Wer schlaeft, wird nicht ohnmaechtig");
        Check(SurvivalService.FaintTick(58f, 0f, false, 5f, 60f) == (0f, true), "Nach der Frist kommt die Ohnmacht, der Zaehler beginnt neu");
        Check(SurvivalService.FaintTick(10f, 0f, false, -3f, 60f) == (10f, false), "Negative Zeit zaehlt nicht");
        var (timer, faints) = (0f, 0);
        for (var i = 0; i < 100; i++)
        {
            (timer, var faint) = SurvivalService.FaintTick(timer, 0f, false, limit / 40f, limit);
            if (faint) faints++;
        }
        Check(faints == 2, "Wer bei 0 bleibt, wird je Frist einmal ohnmaechtig");

        // Verlust: nur Material, abgerundet, Nahrung bleibt
        Check(SurvivalService.FaintLoss(5, 0.5f) == 2 && SurvivalService.FaintLoss(1, 0.5f) == 0 && SurvivalService.FaintLoss(4, 0.5f) == 2,
            "Der Verlust je Stapel wird abgerundet");
        Check(SurvivalService.FaintLoss(3, 1f) == 3 && SurvivalService.FaintLoss(3, 2f) == 3 && SurvivalService.FaintLoss(3, 0f) == 0, "Der Verlust bleibt zwischen nichts und allem");
        var lost = SurvivalService.FaintLosses(db, new Dictionary<string, int> { ["wood"] = 5, ["stone"] = 1, ["berries"] = 4 }, 0.5f);
        Check(lost.Count == 1 && lost.GetValueOrDefault("wood") == 2, "Verloren geht nur Material: Nahrung bleibt, ein einzelnes Stueck auch");

        // Schleier: ein, dunkel, aus
        var (fade, dark) = (t.F("survival.faint_fade_s"), t.F("survival.faint_dark_s"));
        var length = SurvivalService.FaintVeilLength(fade, dark);
        Check(Mathf.IsZeroApprox(SurvivalService.FaintVeil(0f, fade, dark)) && Mathf.IsEqualApprox(SurvivalService.FaintVeil(fade / 2f, fade, dark), 0.5f), "Der Schleier blendet ein");
        Check(Mathf.IsEqualApprox(SurvivalService.FaintVeil(fade + dark / 2f, fade, dark), 1f), "Der Schleier ist in der Mitte ganz dunkel");
        Check(Mathf.IsEqualApprox(SurvivalService.FaintVeil(length - fade / 2f, fade, dark), 0.5f) && Mathf.IsZeroApprox(SurvivalService.FaintVeil(length, fade, dark)) &&
              Mathf.IsZeroApprox(SurvivalService.FaintVeil(-1f, fade, dark)), "Der Schleier blendet wieder aus und bleibt danach weg");
        Check(length < t.F("survival.zero_to_faint_s"), "Der Schleier ist kuerzer als die Frist bis zur naechsten Ohnmacht");
        Check(SurvivalService.FaintWakePoint(new Transform3D(new Basis(Vector3.Up, Mathf.Pi), new Vector3(1f, 2f, 3f)), 0.8f, 0.1f).IsEqualApprox(new Vector3(0.2f, 2.1f, 3f)), "Man wacht neben dem Feldbett auf, auch wenn es gedreht steht");
        Check(Tr("HUD_FAINTED") != "HUD_FAINTED", "Text HUD_FAINTED vorhanden");
    }
}
