using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.Debug;

/// <summary>
/// Selbsttest fuers Freischalten im Baumenue (<see cref="UnlockService"/>, <see cref="UnlockRules"/>, <see cref="BuildCatalog"/>):
/// Jede Sperre hat einen Weg, das Startset ist frei, Musterbuecher und Fundstuecke passen zu den Teilen, Texte, Liste «Neu», Spielstand.
/// </summary>
public partial class SelfTest
{
    private void TestUnlock()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        var cfg = db.Progression.Unlocks;
        var entries = BuildCatalog.Entries(db, t);
        BuildCatalog.ResetUnlocks();
        var start = new UnlockContext(0, 0, _ => false, _ => false);

        // Werte der Kurve
        Check(cfg.AnnounceNamesMax >= 1 && cfg.RecentMax >= 1, "unlocks: announce_names_max und recent_max mindestens 1");
        Check(cfg.Finds.Chance is > 0f and <= 1f && cfg.Finds.Pity >= 1, "unlocks.finds: chance in (0, 1], pity mindestens 1");
        Check(cfg.Finds.List.Count is >= 3 and <= 5, "unlocks.finds: 3 bis 5 Fundstuecke");

        // Startset: die Grundteile sind da, setzbar und ohne Bedingung
        var open = BuildCatalog.Open(db, entries, start);
        Check(cfg.Start.Length > 0 && cfg.Start.Distinct().Count() == cfg.Start.Length, "unlocks.start: nicht leer, keine Doppelten");
        foreach (var id in cfg.Start)
            Check(BuildCatalog.Find(entries, id) is { Later: false, Unlock: null } && open.Contains(id), $"Startset: '{id}' ist von Anfang an baubar");
        Check(db.TowerParts.Ruin.Select(p => p.Part).Distinct().All(open.Contains), "Alle Startteile des Turms kann man nach dem Abbauen wieder setzen");

        // Jede Sperre hat einen Weg, den es heute gibt
        var maxStage = UnlockRules.MaxStage(db, t);
        var orders = OrderService.Catalog(db);
        var orderable = orders.Select(e => e.Id).ToHashSet();
        Check(maxStage >= 1, "Mindestens Turmstufe 1 ist erreichbar");
        foreach (var e in entries)
            Check(UnlockRules.Problem(db, e, maxStage, orderable) is { Length: 0 }, $"Sperre '{e.Id}': {UnlockRules.Problem(db, e, maxStage, orderable)}");
        var problem = entries.First(e => e.Kind == BuildKind.Part && !e.Later);
        Check(UnlockRules.Problem(db, problem with { Unlock = new UnlockDef { TowerStage = maxStage + 1 } }, maxStage, orderable).Length > 0 &&
              UnlockRules.Problem(db, problem with { Unlock = new UnlockDef { Tape = "tape_06" } }, maxStage, orderable).Length > 0 &&
              UnlockRules.Problem(db, problem with { Unlock = new UnlockDef { Catalog = "parts_box" } }, maxStage, orderable).Length > 0 &&
              UnlockRules.Problem(db, problem with { Unlock = new UnlockDef { Find = "gibt_es_nicht" } }, maxStage, orderable).Length > 0 &&
              UnlockRules.Problem(db, problem with { Unlock = new UnlockDef { Rank = 99 } }, maxStage, orderable).Length > 0 &&
              UnlockRules.Problem(db, problem with { Later = true, Unlock = new UnlockDef { Rank = 99 } }, maxStage, orderable).Length == 0,
            "Unerreichbare Stufe, Tonband, falscher Katalogposten, unbekanntes Fundstueck und unbekannter Rang fallen auf; «kommt spaeter» darf");

        // Kurve: jeder Rang und jede erreichbare Turmstufe oeffnet etwas Setzbares
        foreach (var rank in db.Progression.Ranks.Where(r => r.Rank > 0))
            Check(entries.Any(e => !e.Later && e.Unlock?.Rank == rank.Rank), $"Rang {rank.Id} oeffnet mindestens ein setzbares Teil");
        for (var stage = 1; stage <= maxStage; stage++)
            Check(entries.Any(e => !e.Later && e.Unlock?.TowerStage == stage), $"Turmstufe {stage} oeffnet mindestens ein setzbares Teil");
        var all = new UnlockContext(99, 99, _ => true, _ => true, _ => true);
        Check(BuildCatalog.Open(db, entries, all).Count == entries.Count(e => e.Kind != BuildKind.Recipe && !e.Later), "Mit allem erfuellt ist alles Setzbare offen");

        // Musterbuecher und Sets: bestellbar, jedes Teil nennt seinen Posten, Texte da
        var books = orders.Where(e => e.Unlocks is not null).ToList();
        Check(books.Count >= 2, "Mindestens zwei Musterbuecher oder Sets sind bestellbar");
        foreach (var book in books)
        {
            Check(book.Once && book.Price > 0, $"Katalog '{book.Id}': einmalig, mit Preis");
            foreach (var id in book.Unlocks!)
                Check(BuildCatalog.Find(entries, id) is { Unlock.Catalog: var item } && item == book.Id, $"Katalog '{book.Id}': '{id}' nennt den Posten in unlock.catalog");
        }
        Check(books.Any(b => b.MinRank == 0 && b.Price <= t.I("economy.credits_start")), "Ein Musterbuch ist am ersten Tag bezahlbar");
        if (books.FirstOrDefault() is { } first)
        {
            var max = t.I("orders.max_pending");
            Check(OrderService.Check(first, first.MinRank, 999, true, false, 0, max) == OrderService.Block.Owned &&
                  OrderService.Check(first, first.MinRank, 999, false, true, 0, max) == OrderService.Block.Ordered, "Ein Musterbuch bestellt man nur einmal");
        }

        // Fundstuecke: Fundstelle, Garantie, Reihenfolge, Teile, Texte
        var source = db.World.ResourceNodes.FirstOrDefault(n => n.Id == cfg.Finds.SourceNode);
        Check(source is { Hits: 1, Tool: null } && db.World.ResourceNodes.Count(n => n.Material == source.Material) == 1,
            "Fundstelle: von Hand zu leeren, ihr Material kommt nur von ihr");
        Check(source is not null && cfg.Finds.List.Count * cfg.Finds.Pity <= source.DensityNear + source.DensityMid, "Es gibt genug Fundstellen fuer alle Fundstuecke");
        Check(UnlockRules.SourceMaterial(db) == (source?.Material ?? "-"), "Der Host erkennt die Fundstelle an ihrem Material");
        Check(cfg.Finds.List.Select(f => f.Id).Distinct().Count() == cfg.Finds.List.Count && cfg.Finds.List.All(f => UnlockRules.CatalogItem(db, f.Id) is null && orderable.All(o => o != f.Id)),
            "Fundstuecke haben eigene Kennungen");
        foreach (var find in cfg.Finds.List)
        {
            var key = $"PROGRESSION_{find.Id}".ToUpperInvariant();
            Check(Tr(key) != key, $"Fundstueck '{find.Id}': Name uebersetzt");
            Check(find.Unlocks.Length > 0, $"Fundstueck '{find.Id}' oeffnet etwas");
            foreach (var id in find.Unlocks)
                Check(BuildCatalog.Find(entries, id) is { Later: false, Unlock.Find: var f } && f == find.Id, $"Fundstueck '{find.Id}': '{id}' ist setzbar und nennt es in unlock.find");
        }
        Check(UnlockRules.FindNow(1, 4, 0.25f, 0.2f) && !UnlockRules.FindNow(1, 4, 0.25f, 0.3f) && UnlockRules.FindNow(4, 4, 0.25f, 0.99f) && !UnlockRules.FindNow(3, 4, 0f, 0f),
            "Fund: mit der Chance, sicher bei der pity-ten Stelle");
        var found = new HashSet<string>();
        var order = new List<string>();
        while (UnlockRules.NextFind(db, found.Contains) is { } next && order.Count <= cfg.Finds.List.Count) { found.Add(next.Id); order.Add(next.Id); }
        Check(order.SequenceEqual(cfg.Finds.List.Select(f => f.Id)), "Fundstuecke kommen in der Reihenfolge der Daten, danach keines mehr");

        // Sperren: Grund mit Text, faellt mit dem Besitz (Kontext oder Stand vom Dienst), Dev-Freigaben
        var byFind = entries.FirstOrDefault(e => !e.Later && e.Unlock?.Find is not null);
        var byBook = entries.FirstOrDefault(e => !e.Later && e.Unlock?.Catalog is not null);
        Check(byFind is not null && byBook is not null, "Es gibt setzbare Teile hinter Fundstueck und Musterbuch");
        if (byFind is not null && byBook is not null)
        {
            var findLock = BuildCatalog.LockOf(db, byFind, start);
            var bookLock = BuildCatalog.LockOf(db, byBook, start);
            Check(findLock is { Key: BuildCatalog.LockFind, ArgIsKey: true } && Tr(findLock.Arg) != findLock.Arg, "Fund-Sperre nennt die Fundstelle");
            Check(bookLock is { Key: BuildCatalog.LockCatalog, ArgIsKey: true } && Tr(bookLock.Arg) != bookLock.Arg, "Katalog-Sperre nennt den Posten");
            Check(!BuildCatalog.LockOf(db, byFind, start with { HasFind = id => id == byFind.Unlock!.Find }).Locked &&
                  !BuildCatalog.LockOf(db, byBook, start with { HasCatalog = id => id == byBook.Unlock!.Catalog }).Locked, "Sperren fallen mit dem Besitz im Kontext");

            var changed = 0;
            var fresh = new List<string>();
            void OnChanged() => changed++;
            BuildCatalog.UnlocksChanged += OnChanged;
            BuildCatalog.Unlocked += fresh.Add;
            BuildCatalog.SetUnlockState(new[] { byFind.Unlock!.Find!, byBook.Unlock!.Catalog! }, Array.Empty<string>(), false);
            Check(!BuildCatalog.LockOf(db, byFind, start).Locked && !BuildCatalog.LockOf(db, byBook, start).Locked && BuildCatalog.Has(byFind.Unlock.Find!) && changed == 1,
                "Sperren fallen mit dem Stand vom Dienst (geliefert, gefunden)");
            var ranked = entries.First(e => !e.Later && e.Unlock?.Rank is not null);
            Check(BuildCatalog.LockOf(db, ranked, start).Locked, "Besitz oeffnet keine Rang-Sperre");
            BuildCatalog.SetUnlockState(Array.Empty<string>(), new[] { ranked.Id }, false);
            Check(!BuildCatalog.LockOf(db, ranked, start).Locked && BuildCatalog.LockOf(db, byFind, start).Locked, "Dev-Freigabe oeffnet genau einen Eintrag");
            BuildCatalog.SetUnlockState(Array.Empty<string>(), Array.Empty<string>(), true);
            Check(entries.All(e => BuildCatalog.LockOf(db, e, start).Locked == e.Later), "--unlock-all oeffnet alles ausser «kommt spaeter»");

            // Liste «Neu»: Neustes hinten, gedeckelt, gesehen faellt weg
            BuildCatalog.NoteUnlocked(new[] { "a", "b", "c" }, 2);
            Check(BuildCatalog.RecentUnlocks.SequenceEqual(new[] { "b", "c" }) && fresh.SequenceEqual(new[] { "a", "b", "c" }), "Liste «Neu» behaelt die neusten, das Ereignis nennt jeden");
            BuildCatalog.NoteUnlocked(new[] { "b" }, 2);
            BuildCatalog.MarkSeen("c");
            Check(BuildCatalog.RecentUnlocks.SequenceEqual(new[] { "b" }), "Erneut Freigeschaltetes rueckt nach hinten, Gesehenes faellt weg");
            BuildCatalog.UnlocksChanged -= OnChanged;
            BuildCatalog.Unlocked -= fresh.Add;
            BuildCatalog.ResetUnlocks();
            Check(BuildCatalog.RecentUnlocks.Count == 0 && !BuildCatalog.UnlockAll && BuildCatalog.Owned.Count == 0 && BuildCatalog.LockOf(db, byFind, start).Locked, "Zuruecksetzen vergisst alles");

            // Grund einer Freischaltung
            var none = new HashSet<string>();
            Check(UnlockRules.Cause(byFind, new HashSet<string> { byFind.Unlock.Find! }, 0, 0, 0, 0) == (UnlockRules.CauseFind, byFind.Unlock.Find!) &&
                  UnlockRules.Cause(byBook, new HashSet<string> { byBook.Unlock.Catalog! }, 0, 0, 0, 0) == (UnlockRules.CauseCatalog, byBook.Unlock.Catalog!) &&
                  UnlockRules.Cause(ranked, none, 0, ranked.Unlock!.Rank!.Value, 0, 0) == (UnlockRules.CauseRank, ranked.Unlock.Rank.Value.ToString()) &&
                  UnlockRules.Cause(ranked, none, ranked.Unlock.Rank.Value, ranked.Unlock.Rank.Value, 0, 0).Cause == UnlockRules.CauseDev,
                "Grund: Fundstueck, Katalogposten, Rang, sonst Dev");
            if (entries.FirstOrDefault(e => !e.Later && e.Unlock?.TowerStage is not null) is { } staged)
                Check(UnlockRules.Cause(staged, none, 0, 0, 0, staged.Unlock!.TowerStage!.Value) == (UnlockRules.CauseStage, staged.Unlock.TowerStage.Value.ToString()), "Grund: Turmstufe");
        }

        // Texte
        foreach (var key in UnlockRules.HintKeys.Concat(new[] { BuildCatalog.LockRank, BuildCatalog.LockStage, BuildCatalog.LockCatalog, BuildCatalog.LockFind, BuildCatalog.LockLater, "HUD_BUILD_NEW" }))
            Check(Tr(key) != key, $"Text {key} vorhanden");
        foreach (var cause in new[] { UnlockRules.CauseRank, UnlockRules.CauseStage, UnlockRules.CauseCatalog, UnlockRules.CauseFind })
            Check(Tr(UnlockRules.HintKey(cause)).Contains("{0}") && Tr(UnlockRules.HintKey(cause)).Contains("{1}"), $"Einblendung '{cause}' nennt Quelle und Teile");
        Check(Tr(UnlockRules.HintKey(UnlockRules.CauseDev)).Contains("{0}") && Tr(UnlockRules.MoreKey).Contains("{1}"), "Einblendung ohne Quelle und «und n weitere» haben Platzhalter");

        // Rang: der erste Aufstieg ist am zweiten Spieltag drin (Einfuehrung ohne Turmstufe, zwei Tagesdienste, eine Morgenmeldung, zwei Meldungen)
        var report = Math.Max(1, Mathf.RoundToInt(t.F("report.trust_base") * t.F("report.stage_factor.0") * t.F("report.accuracy_without_firefinder")));
        var early = db.QuestLine.Quests.Where(q => q.Goal.Type != QuestRules.TowerStage).Sum(q => q.Reward.Trust)
                    + 2 * t.I("economy.daily_duty_trust") + t.I("economy.checkin_trust") + 2 * report;
        var firstRank = db.Progression.Ranks.OrderBy(r => r.Rank).ElementAtOrDefault(1);
        Check(firstRank is not null && firstRank.TrustMin <= early, $"Rang 1 ist am zweiten Spieltag erreichbar ({firstRank?.TrustMin} V bei {early} V aus Einfuehrung, Dienst und zwei Meldungen)");
        Check(firstRank is not null && firstRank.TrustMin > db.QuestLine.Quests.Sum(q => q.Reward.Trust) + t.I("economy.daily_duty_trust"), "Rang 1 gibt es nicht schon fuer die Einfuehrung allein");

        // Spielstand
        var save = new Save.SaveData { Unlocks = new Save.UnlockSave { Owned = { "pattern_book_1", "plan_rug_round" }, SinceFind = 3 } };
        Check(Save.SaveService.RoundTrip(save) is { Unlocks: { Owned: ["pattern_book_1", "plan_rug_round"], SinceFind: 3 } }, "Musterbuecher, Fundstuecke und Zaehler bleiben im Spielstand erhalten");
        Check(Save.SaveService.FromJson("{}") is { Unlocks: { Owned.Count: 0, SinceFind: 0 } }, "Alter Stand ohne Freischaltungen: nichts geliefert, nichts gefunden");
    }
}
