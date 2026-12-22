using System.Linq;
using System.Reflection;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuers Admin-Panel (<see cref="AdminPanel"/>, <see cref="AdminCommands"/>): Tuning, Taste, Befehle, reine Regeln, Texte.</summary>
public partial class SelfTest
{
    private void TestAdmin()
    {
        var t = GameData.Tuning;
        var db = GameData.Db;
        foreach (var path in AdminCommands.TuningPaths) Check(t.Has(path), $"tuning '{path}' vorhanden");
        var window = t.FArr("debug.admin.window_px");
        Check(window.Length == 2 && window[0] <= 1920 - t.I("hud.margin_px") * 2 && window[1] <= 1080 - t.I("hud.margin_px") * 2, "Das Admin-Fenster passt ins Bild");
        Check(t.I("debug.admin.columns") > 0 && t.I("debug.admin.button_height_px") > 0 && t.I("debug.admin.give_count") > 0
              && t.I("debug.admin.trust_step") > 0 && t.I("debug.admin.credits_step") > 0, "Admin: Spalten, Knopfhoehe und Schritte positiv");
        Check(t.FArr("debug.admin.hours") is { Length: 4 } hours && hours.All(h => h is >= 0f and < 24f), "Admin: vier Uhrzeiten (Morgen, Mittag, Abend, Nacht)");
        Check(t.FArr("debug.admin.time_scales") is { Length: > 0 } scales && scales.All(s => s > 0f && s <= t.F("debug.max_time_scale")), "Admin: Zeitraffer innerhalb debug.max_time_scale");
        Check(t.FArr("debug.admin.amounts") is { Length: > 0 } amounts && amounts.All(a => a >= 1f), "Admin: Mengen positiv");
        Check(t.F("debug.admin.fire_distance_m") >= t.F("fire.min_tower_distance_m"), "Admin: Brand entsteht ausserhalb des Mindestabstands");
        Check(t.FArr("debug.admin.tp_foot_offset_m").Length == 3 && t.FArr("debug.admin.tp_cabin_offset_m").Length == 3, "Admin: Teleportziele haben drei Werte");
        Check(t.FArr("debug.admin.tp_cabin_offset_m")[1] > t.FArr("debug.admin.tp_foot_offset_m")[1], "Admin: die Kabine liegt ueber dem Turmfuss");
        var foot = new Vector3(10f, 30f, -5f);
        Check(AdminCommands.Offset(foot, new[] { 1f, 9f, 2f }).IsEqualApprox(new Vector3(11f, 39f, -3f)), "Admin: Teleportziel = Turmfuss + Versatz");

        // Taste: eigene Aktion, nicht die Konsolentaste
        Check(InputMap.HasAction(InputSetup.Admin) && InputMap.ActionGetEvents(InputSetup.Admin).OfType<InputEventKey>().Any(), "Aktion 'admin' hat eine Taste");
        Check(!InputMap.ActionGetEvents(InputSetup.Admin).OfType<InputEventKey>().Any(k =>
                new[] { InputSetup.Console, InputSetup.ReloadTuning, InputSetup.Pause, InputSetup.Inventory }.Any(other =>
                    InputMap.ActionGetEvents(other).OfType<InputEventKey>().Any(o => o.PhysicalKeycode == k.PhysicalKeycode))),
            "Die Admin-Taste ist nicht schon belegt");
        Check(DevConsole.KeysLine().Contains("Konsole") && DevConsole.KeysLine().Contains("Admin") && DevConsole.Instance.Execute("help").StartsWith(DevConsole.KeysLine()),
            "help beginnt mit der Tasten-Zeile");

        // Befehle: angemeldet, ohne Spiel sagen sie das (statt zu scheitern)
        var c = DevConsole.Instance;
        foreach (var name in new[] { "tp", "giveall", "clearinv", "tools", "repair", "fire", "nofires", "danger", "trust", "credits", "rank", "nextday", "quest", "show", "time", "timescale" })
            Check(c.Has(name), $"Konsolenbefehl '{name}' angemeldet");
        foreach (var line in new[] { "tp foot", "giveall", "repair all", "fire", "nofires", "danger 3", "trust 5", "rank +1", "nextday", "quest done", "show hud off" })
            Check(!AdminCommands.InGame && c.Execute(line) is { Length: > 0 } answer && !answer.StartsWith("Fehler"), $"'{line}' ohne Spiel: Hinweis statt Fehler");
        Check(c.Execute("show gibtsnicht").StartsWith("Aufruf"), "show mit unbekannter Anzeige nennt den Aufruf");

        // Methoden des FireSystem, die die Befehle per Namen rufen
        foreach (var name in new[] { AdminCommands.FireSpawn, AdminCommands.FireGone, AdminCommands.FireDanger })
            Check(typeof(FireSystem).GetMethod(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic) is not null, $"FireSystem.{name} gibt es noch (Admin-Befehle)");

        // Reine Regeln
        var spots = TowerRules.Spots(t);
        var none = new System.Collections.Generic.HashSet<string>();
        var next = AdminCommands.NextStage(db, spots, none);
        Check(next.Count > 0 && next.All(id => spots.Any(s => s.Id == id)) && TowerRules.Stage(db, spots, next) >= TowerRules.Stage(db, spots, none),
            "Admin: «Turmstufe +1» waehlt bekannte Stellen und senkt die Stufe nie");
        Check(spots.All(s => !next.Contains(s.Id) || TowerRules.RequiresMet(s, next)), "Admin: «Turmstufe +1» haelt die Voraussetzungen ein");
        var all = spots.Select(s => s.Id).ToHashSet();
        Check(AdminCommands.NextStage(db, spots, all).SetEquals(all), "Admin: ist alles repariert, kommt nichts dazu");
        var ranks = db.Progression.Ranks.OrderBy(r => r.Rank).ToList();
        Check(AdminCommands.RankDefFor(ranks, ranks[0].TrustMin).Id == ranks[0].Id && AdminCommands.RankDefFor(ranks, ranks[^1].TrustMin + 1).Id == ranks[^1].Id
              && AdminCommands.RankDefFor(ranks, int.MinValue).Id == ranks[0].Id, "Admin: Rang folgt der Vertrauens-Schwelle");

        foreach (var key in new[]
                 {
                     "PAUSE_ADMIN", "ADMIN_TITLE", "ADMIN_KEYS", "ADMIN_HOST_ONLY", "ADMIN_CLOSE", "ADMIN_G_TIME", "ADMIN_G_ITEMS", "ADMIN_G_TOWER", "ADMIN_G_WORLD",
                     "ADMIN_G_VIEW", "ADMIN_G_QUESTS", "ADMIN_TIME_STATE", "ADMIN_MORNING", "ADMIN_NOON", "ADMIN_EVENING", "ADMIN_NIGHT", "ADMIN_NEXT_DAY",
                     "ADMIN_GIVE_ALL", "ADMIN_CLEAR_INV", "ADMIN_GIVE", "ADMIN_ALL_TOOLS", "ADMIN_TOWER_STATE", "ADMIN_REPAIR_ALL", "ADMIN_STAGE_UP", "ADMIN_TP_FOOT",
                     "ADMIN_TP_CABIN", "ADMIN_WORLD_STATE", "ADMIN_FIRE", "ADMIN_NO_FIRES", "ADMIN_FIRE_OUT", "ADMIN_DANGER", "ADMIN_TRUST", "ADMIN_CREDITS", "ADMIN_RANK",
                     "ADMIN_V_BIRDS", "ADMIN_V_GRASS", "ADMIN_V_LEAVES", "ADMIN_V_DEBUG", "ADMIN_QUEST_DONE", "ADMIN_QUEST_SKIP", "ADMIN_QUEST_NONE",
                 })
            Check(Tr(key) != key, $"Text {key} vorhanden");
    }
}
