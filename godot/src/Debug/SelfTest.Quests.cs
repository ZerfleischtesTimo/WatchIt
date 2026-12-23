using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer die Auftraege (<see cref="QuestService"/>): Daten und Verweise, Reihenfolge, Fortschritt als reine Funktion, Texte, Spielstand.</summary>
public partial class SelfTest
{
    private void TestQuests()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        var quests = db.QuestLine.Quests;
        Check(quests.Count is >= 12 and <= 30, $"12 bis 30 Auftraege geladen (sind {quests.Count})");
        Check(quests.Select(q => q.Id).Distinct().Count() == quests.Count, "Auftrags-Ids sind eindeutig");
        Check(db.QuestLine.DoneNoticeS > 0f, "quests.done_notice_s ist positiv");

        // Jede Bedingung verweist auf etwas, das es gibt
        var spots = TowerRules.Spots(t);
        var spotIds = spots.Select(s => s.Id).ToHashSet();
        var nodeMaterials = db.World.ResourceNodes.SelectMany(n => n.Loot.Select(l => l.Material).Append(n.Material)).ToHashSet();
        foreach (var q in quests)
        {
            var g = q.Goal;
            var target = g.Target ?? "";
            Check(QuestRules.Types.Contains(g.Type), $"Auftrag {q.Id}: Zielart '{g.Type}' bekannt");
            Check(g.Count >= 1 && q.Reward.Trust >= 0 && q.Reward.Credits >= 0, $"Auftrag {q.Id}: Ziel und Belohnung gueltig");
            var ok = g.Type switch
            {
                QuestRules.Gathered => db.MaterialById.ContainsKey(target) && nodeMaterials.Contains(target),
                QuestRules.Stored => Stockpile.IsStorable(db, target),
                // Frei gesetztes Teil: steht im Baumenue, ist setzbar und von Anfang an frei (sonst haengt die Reihe an einer Sperre).
                QuestRules.Built => BuildCatalog.Find(BuildCatalog.Entries(db, t), target) is { Later: false, Unlock: null },
                QuestRules.Repaired => spotIds.Contains(target),
                QuestRules.OwnsTool => ToolService.IsCarried(db, target),
                QuestRules.TowerStage => db.Tower.Stages.Any(s => s.Stage == g.Count),
                QuestRules.Cozy => g.Target is null && g.Count <= CozyRules.Stages(t),
                QuestRules.Reach => db.QuestLine.Places.Any(p => p.Id == target) && g.Count == 1,
                _ => g.Target is null,
            };
            Check(ok, $"Auftrag {q.Id}: Ziel '{target}' gibt es fuer '{g.Type}'");
            Check(Tr(QuestRules.LabelKey(q)) != QuestRules.LabelKey(q), $"Text {QuestRules.LabelKey(q)} vorhanden");
        }
        foreach (var key in new[] { "HUD_QUEST", "HUD_QUEST_COUNT", "HUD_QUEST_DONE" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        // Werkzeuge als Belohnung: tragbar, kein Startwerkzeug, nicht im Bestellkatalog, je hoechstens einmal
        var gifts = quests.Select(q => q.Reward.Tool).OfType<string>().ToList();
        Check(gifts.Distinct().Count() == gifts.Count && gifts.All(id => ToolService.IsCarried(db, id) && !ToolService.StartTools(db).Contains(id) && OrderService.Find(OrderService.Catalog(db), id) is null),
            "Werkzeuge aus Auftraegen sind tragbar und weder Startwerkzeug noch bestellbar");
        foreach (var id in new[] { "axe", "pickaxe" })
            Check(gifts.Contains(id) && quests.First(q => q.Reward.Tool == id).Tutorial, $"'{id}' kommt aus einem Auftrag der Einfuehrung");
        Check(gifts.IndexOf("axe") < gifts.IndexOf("pickaxe"), "Die Axt kommt vor der Spitzhacke");
        var axeAt = quests.ToList().FindIndex(q => q.Reward.Tool == "axe");
        Check(QuestRules.RewardTools(quests, axeAt).Count == 0 && QuestRules.RewardTools(quests, axeAt + 1).SequenceEqual(new[] { "axe" }) &&
              QuestRules.RewardTools(quests, quests.Count).SequenceEqual(gifts), "Werkzeuge erledigter Auftraege: erst nach dem Auftrag, am Ende alle (fuer Nachzuegler)");

        // Belohnung vorsichtig: zusammen hoechstens zwei Tagesdienste (die Sim kennt diese Auftraege nicht)
        var (trust, credits) = (quests.Sum(q => q.Reward.Trust), quests.Sum(q => q.Reward.Credits));
        Check(trust <= 2 * t.I("economy.daily_duty_trust") && credits <= 2 * t.I("economy.daily_duty_credits"),
            $"Auftraege geben zusammen hoechstens zwei Tagesdienste (sind {trust} V / {credits} CR)");

        // Reihenfolge erfuellbar: Jeder Auftrag ist offen, solange nur die davor erfuellt sind, und danach erledigt.
        var world = new FakeWorld();
        Check(QuestRules.Advance(quests, 0, world.State()) == 0, "Am Anfang ist der erste Auftrag offen");
        for (var i = 0; i < quests.Count; i++)
        {
            var before = QuestRules.Advance(quests, 0, world.State());
            world.Fulfil(quests[i].Goal, spots, db);
            var after = QuestRules.Advance(quests, 0, world.State());
            Check(before == i && after > i, $"Auftrag {quests[i].Id} ist an der Reihe und erfuellbar (vorher {before}, nachher {after})");
        }
        Check(QuestRules.Advance(quests, 0, world.State()) == quests.Count, "Nach allen Zielen ist die Reihe erledigt");
        Check(QuestRules.Advance(quests, quests.Count, new FakeWorld().State()) == quests.Count, "Hinter dem letzten Auftrag bleibt es dabei");

        // Haus, Hof und Turm wechseln sich ab; was der Lohn an Material verspricht, liegt danach im Lager
        Check(quests.SelectMany(q => q.Reward.Items).All(kv => Stockpile.IsStorable(db, kv.Key) && kv.Value > 0), "Material als Lohn passt ins Lager");
        int At(string type) => quests.ToList().FindIndex(q => q.Goal.Type == type);
        Check(At(QuestRules.Rooms) > QuestRules.TutorialEnd(quests) && At(QuestRules.Rooms) < At(QuestRules.TowerStage) && At(QuestRules.Painted) < At(QuestRules.TowerStage) && At(QuestRules.Cozy) > 0,
            "Eigenes Haus und Farbe kommen vor den Turmstufen");
        var windowAt = quests.ToList().FindIndex(q => q.Goal is { Type: QuestRules.Built, Target: "window_single" });
        Check(windowAt > 0 && db.PartById["window_single"].Cost.All(kv => kv.Key == "wood" || quests.Take(windowAt).Sum(q => q.Reward.Items.GetValueOrDefault(kv.Key)) >= kv.Value), "Glas fuers erste Fenster kommt vorher von der Zentrale");
        var paintAt = At(QuestRules.Painted);
        Check(quests.Take(paintAt).Sum(q => q.Reward.Items.GetValueOrDefault(PaintRules.Material)) * t.I("build.paint.strokes_per_unit") >= quests[paintAt].Goal.Count, "Farbe fuer den ersten Anstrich kommt vorher von der Zentrale");
        foreach (var key in new[] { "HUD_QUEST_HOUSE", "HUD_QUEST_GOODS" }) Check(Tr(key) != key, $"Text {key} vorhanden");

        // Fortschritt als reine Funktion
        var w = new FakeWorld();
        var floor = new QuestGoalDef { Type = QuestRules.Built, Target = "floor_planks", Count = 4 };
        Check(QuestRules.Progress(floor, w.State()) == 0 && !QuestRules.Done(floor, w.State()), "Ohne Ereignis ist der Fortschritt 0");
        w.Counters[QuestRules.CounterKey(QuestRules.Built, "floor_planks")!] = 1;
        Check(QuestRules.Progress(floor, w.State()) == 1, "Eine Diele gesetzt: 1/4");
        w.Counters[QuestRules.CounterKey(QuestRules.Built, "floor_planks")!] = 9;
        Check(QuestRules.Progress(floor, w.State()) == 4 && QuestRules.Done(floor, w.State()), "Mehr als das Ziel zaehlt als Ziel (4/4)");
        var other = new QuestGoalDef { Type = QuestRules.Gathered, Target = "wood", Count = 2 };
        Check(QuestRules.Progress(other, w.State()) == 0, "Zaehler sind je Art und Ziel getrennt");
        var stage = new QuestGoalDef { Type = QuestRules.TowerStage, Count = 2 };
        w.Stage = 1;
        Check(QuestRules.Progress(stage, w.State()) == 0, "Turmstufe 1 ist kein Teilfortschritt fuer Stufe 2");
        w.Stage = 3;
        Check(QuestRules.Done(stage, w.State()), "Eine hoehere Turmstufe erfuellt das Ziel");
        var stored = new QuestGoalDef { Type = QuestRules.Stored, Target = "wood", Count = 6 };
        w.Stock["wood"] = 4;
        Check(QuestRules.Progress(stored, w.State()) == 4, "Eingelagert zaehlt der Bestand jetzt (4/6)");
        Check(QuestRules.Progress(new QuestGoalDef { Type = "gibt_es_nicht" }, w.State()) == 0, "Unbekannte Zielart bleibt offen");
        Check(QuestRules.CounterKey(QuestRules.Repaired, "stair_2") is null && QuestRules.CounterKey(QuestRules.Reported) == "reported",
            "Zustandsziele haben keinen Zaehler, Ereignisziele schon");

        // Schon Erfuelltes zaehlt sofort: Wer die Wand vor den Dielen gebaut hat, ueberspringt ihren Auftrag.
        var wallAt = quests.ToList().FindIndex(q => q.Goal is { Type: QuestRules.Built, Target: "wall_planks" });
        var early = new FakeWorld();
        early.Counters["built:wall_planks"] = 1;
        Check(wallAt > 0 && QuestRules.Advance(quests, wallAt, early.State()) == wallAt + 1, "Eine schon gebaute Wand zaehlt sofort");

        Check(UI.DebugHud.QuestLine("A: {0}", "A: {0} ({1}/{2})", "Dielen", 1, 4) == "A: Dielen (1/4)" &&
              UI.DebugHud.QuestLine("A: {0}", "A: {0} ({1}/{2})", "Wand", 0, 1) == "A: Wand", "HUD-Zeile zeigt den Zaehler nur bei Zaehlzielen");

        // Orte (reach): waagrechter Kreis, die Kabine erst ab ihrer Hoehe; gemerkt wird als Zaehler
        var places = db.QuestLine.Places;
        Check(db.QuestLine.ReachCheckS > 0f, "quests.reach_check_s ist positiv");
        Check(places.Select(p => p.Id).Distinct().Count() == places.Count && places.All(p => p.CenterXz.Length == 2 && p.RadiusM > 0f),
            "Orte haben eindeutige Ids, eine Mitte [x, z] und einen Radius");
        var disc = new QuestPlaceDef { Id = "a", CenterXz = new[] { 10f, -5f }, RadiusM = 4f };
        Check(QuestRules.Inside(disc, new Vector3(13f, 50f, -5f), 0f) && !QuestRules.Inside(disc, new Vector3(14.5f, 0f, -5f), 0f),
            "Ort ohne Hoehe: es zaehlt nur der waagrechte Abstand");
        var high = disc with { MinHeightM = 8f };
        Check(!QuestRules.Inside(high, new Vector3(10f, 37f, -5f), 30f) && QuestRules.Inside(high, new Vector3(10f, 38f, -5f), 30f),
            "Ort mit Mindesthoehe zaehlt erst ab dieser Hoehe ueber dem Gelaende");
        if (places.FirstOrDefault(p => p.Id == "tower") is { } towerPlace && places.FirstOrDefault(p => p.Id == "cabin") is { } cabinPlace)
        {
            // Man startet am Rand des freien Platzes um den Turm: Der Ort ist enger, sonst waere «Geh zum Turm» beim Start erledigt.
            Check(towerPlace.RadiusM > 0f && towerPlace.RadiusM < t.F("interact.node_tower_clear_m"),
                $"Ort 'tower' ist der Turmfuss, enger als der freie Platz darum (Radius {towerPlace.RadiusM})");
            Check(cabinPlace.MinHeightM is { } h && h > 2f * t.F("build.level_height_m") && cabinPlace.RadiusM < towerPlace.RadiusM,
                "Ort 'cabin' liegt ueber dem zweiten Podest und innerhalb des Turm-Orts");
        }
        else Check(false, "Orte 'tower' und 'cabin' vorhanden");
        Check(QuestRules.CounterKey(QuestRules.Reach, "tower") == "reach:tower", "Erreichte Orte haben einen Zaehler");

        // Einfuehrung: zusammenhaengend am Anfang, danach geht es weiter
        var tutorialEnd = QuestRules.TutorialEnd(quests);
        Check(tutorialEnd >= 6 && tutorialEnd < quests.Count, $"Die Einfuehrung endet vor dem letzten Auftrag (nach {tutorialEnd})");
        Check(quests.Skip(tutorialEnd).All(q => !q.Tutorial), "Einfuehrungs-Auftraege stehen zusammenhaengend am Anfang");
        Check(quests[0].Goal is { Type: QuestRules.Reach, Target: "tower" }, "Der erste Auftrag fuehrt zum Turm");
        Check(QuestRules.TutorialEnd(System.Array.Empty<QuestStepDef>()) == 0, "Leere Reihe: Einfuehrung endet bei 0");

        // Kosten: Bis zum Reparatur-Auftrag hat die Reihe genug Holz verlangt, um ihn zu bezahlen, und er kostet nur Holz.
        var stairAt = quests.ToList().FindIndex(q => q.Goal is { Type: QuestRules.Repaired, Target: "stair_2" });
        if (stairAt > 0 && spots.FirstOrDefault(s => s.Id == "stair_2") is { } stairSpot)
        {
            var before = quests.Take(stairAt).ToList();
            var cost = TowerRules.Cost(db, stairSpot);
            Check(cost.Keys.SequenceEqual(new[] { "wood" }) && before.Where(q => q.Goal is { Type: QuestRules.Gathered, Target: "wood" }).Sum(q => q.Goal.Count) >= cost["wood"],
                $"Vor dem Treppen-Auftrag ist genug Holz verlangt (Lauf kostet {Stockpile.Describe(cost)})");
        }
        else Check(false, "Auftrag fuer den zweiten Treppenlauf vorhanden");

        var save = new Save.SaveData
        {
            Quests = new Save.QuestSave { Active = "build_floor", Progress = 2, Done = { "gather_wood" }, Counters = { ["built:floor_planks"] = 2 } },
        };
        var back = Save.SaveService.RoundTrip(save);
        Check(back is { Quests: { Active: "build_floor", Progress: 2 } } && back.Quests.Done.Single() == "gather_wood" &&
              back.Quests.Counters["built:floor_planks"] == 2, "Auftraege bleiben im Spielstand erhalten");
    }

    /// <summary>Gedachte Welt fuer die Auftragsregeln: Zaehler und Zustand von Hand gesetzt.</summary>
    private sealed class FakeWorld
    {
        public readonly Dictionary<string, int> Counters = new();
        public readonly Dictionary<string, int> Stock = new();
        public readonly HashSet<string> Repaired = new(), Tools = new();
        public int Stage, Rooms, Cozy;

        public QuestRules.State State() =>
            new(Counters, id => Stock.GetValueOrDefault(id), Repaired.Contains, Tools.Contains, Stage, Rooms, Cozy);

        /// <summary>Erfuellt genau dieses Ziel, so wie es im Spiel geschaehe (eine Reparatur zieht ihre Voraussetzungen nicht mit).</summary>
        public void Fulfil(QuestGoalDef goal, IReadOnlyList<RepairSpotDef> spots, GameDb db)
        {
            var target = goal.Target ?? "";
            switch (goal.Type)
            {
                case QuestRules.Stored: Stock[target] = goal.Count; break;
                case QuestRules.Repaired: Repaired.Add(target); break;
                case QuestRules.Rooms: Rooms = goal.Count; break;
                case QuestRules.Cozy: Cozy = goal.Count; break;
                case QuestRules.OwnsTool: Tools.Add(target); break;
                case QuestRules.TowerStage:
                    // Der Weg zur Stufe: alle Stellen reparieren, die Stufe folgt aus den Turmregeln. Hoehere Stufen haengen an
                    // gesetzten Teilen und am Rang; dafuer zaehlt, dass der Beispiel-Turm sie erreicht (TowerRules.MaxStage).
                    foreach (var s in spots) Repaired.Add(s.Id);
                    Stage = TowerRules.Stage(db, spots, Repaired);
                    if (goal.Count > Stage && TowerRules.MaxStage(db, GameData.Tuning) >= goal.Count) Stage = goal.Count;
                    break;
                default:
                    if (QuestRules.CounterKey(goal.Type, goal.Target) is { } key) Counters[key] = goal.Count;
                    break;
            }
        }
    }
}
