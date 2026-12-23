using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.UI;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Reine Regeln des Freischaltens (ohne Szenenbaum, im Selbsttest geprueft): Gibt es fuer jede Sperre einen Weg, welches
/// Fundstueck ist das naechste, warum ist etwas aufgegangen.
/// </summary>
public static class UnlockRules
{
    /// <summary>Gruende, wie sie im Log stehen (<c>[Freischalten] id (grund)</c>) und ueber das Netz gehen.</summary>
    public const string CauseRank = "rang", CauseStage = "turmstufe", CauseCatalog = "katalog", CauseFind = "fund", CauseDev = "dev";

    /// <summary>
    /// Hoechste Turmstufe, die das Spiel heute erreichen kann (<see cref="TowerRules.MaxStage"/>): alle Reparaturstellen erledigt,
    /// hoechster Rang und ein Beispiel-Turm aus Teilen, die vor der jeweiligen Stufe setzbar sind.
    /// </summary>
    public static int MaxStage(GameDb db, Tuning t) => TowerRules.MaxStage(db, t);

    /// <summary>Katalogposten, der beim Eintreffen etwas freischaltet (<c>consumables_catalog.unlocks</c>), oder null.</summary>
    public static CatalogItemDef? CatalogItem(GameDb db, string id) =>
        db.Equipment.ConsumablesCatalog.FirstOrDefault(c => c.Id == id && c.Unlocks is { Length: > 0 });

    public static FindDef? Find(GameDb db, string id) => db.Progression.Unlocks.Finds.List.FirstOrDefault(f => f.Id == id);

    /// <summary>Das naechste Fundstueck in der festen Reihenfolge der Daten; null = alle gefunden.</summary>
    public static FindDef? NextFind(GameDb db, Func<string, bool> has) => db.Progression.Unlocks.Finds.List.FirstOrDefault(f => !has(f.Id));

    /// <summary>Liegt in dieser Stelle ein Fundstueck? Mit <paramref name="chance"/>, sicher bei der <paramref name="pity"/>-ten seit dem letzten.</summary>
    public static bool FindNow(int sinceLast, int pity, float chance, float roll) => sinceLast >= pity || roll < chance;

    /// <summary>
    /// Warum ein Eintrag nie aufgehen kann; leer = es gibt einen Weg (oder er ist ehrlich «kommt spaeter»).
    /// <paramref name="orderable"/> = Kennungen, die am Anschlagbrett bestellbar sind (<see cref="OrderService.Catalog"/>).
    /// </summary>
    public static string Problem(GameDb db, BuildEntry entry, int maxStage, IReadOnlySet<string> orderable)
    {
        if (entry.Later || entry.Unlock is not { } u) return "";
        if (u.Rank is { } rank && db.Progression.Ranks.All(r => r.Rank != rank)) return $"Rang {rank} gibt es nicht";
        if (u.TowerStage is { } stage && stage > maxStage) return $"Turmstufe {stage} ist heute nicht erreichbar (hoechstens {maxStage})";
        if (u.Catalog is { } item)
        {
            if (CatalogItem(db, item) is not { } def || !def.Unlocks!.Contains(entry.Id)) return $"Katalogposten '{item}' schaltet '{entry.Id}' nicht frei";
            if (!orderable.Contains(item)) return $"Katalogposten '{item}' ist nicht bestellbar";
            if (def.MinRank is { } min && db.Progression.Ranks.All(r => r.Rank != min)) return $"Katalogposten '{item}': Rang {min} gibt es nicht";
        }
        if (u.Find is { } find)
        {
            if (Find(db, find) is not { } def || !def.Unlocks.Contains(entry.Id)) return $"Fundstueck '{find}' schaltet '{entry.Id}' nicht frei";
            if (db.World.ResourceNodes.All(n => n.Id != db.Progression.Unlocks.Finds.SourceNode)) return $"Fundstelle '{db.Progression.Unlocks.Finds.SourceNode}' gibt es nicht";
        }
        if (u.Tape is not null) return "Tonbaender gibt es noch nicht";
        return "";
    }

    /// <summary>
    /// Grund, aus dem ein Eintrag eben aufgegangen ist, mit seinem Wert (Rang, Stufe, Kennung): zuerst das Fundstueck oder der
    /// Katalogposten, der gerade dazukam (<paramref name="granted"/>), dann die gestiegene Turmstufe, dann der gestiegene Rang.
    /// </summary>
    public static (string Cause, string Arg) Cause(BuildEntry entry, IReadOnlySet<string> granted, int rankBefore, int rankNow, int stageBefore, int stageNow)
    {
        var u = entry.Unlock;
        if (u?.Find is { } find && granted.Contains(find)) return (CauseFind, find);
        if (u?.Catalog is { } item && granted.Contains(item)) return (CauseCatalog, item);
        if (u?.TowerStage is { } stage && stage > stageBefore && stage <= stageNow) return (CauseStage, stageNow.ToString());
        if (u?.Rank is { } rank && rank > rankBefore && rank <= rankNow) return (CauseRank, rankNow.ToString());
        return (CauseDev, "");
    }

    /// <summary>Textschluessel der Einblendung je Grund.</summary>
    public static string HintKey(string cause) => cause switch
    {
        CauseRank => "UNLOCK_HINT_RANK",
        CauseStage => "UNLOCK_HINT_STAGE",
        CauseCatalog => "UNLOCK_HINT_CATALOG",
        CauseFind => "UNLOCK_HINT_FIND",
        _ => "UNLOCK_HINT_NEW",
    };

    public const string MoreKey = "UNLOCK_HINT_MORE";
    public static readonly string[] HintKeys = { "UNLOCK_HINT_RANK", "UNLOCK_HINT_STAGE", "UNLOCK_HINT_CATALOG", "UNLOCK_HINT_FIND", "UNLOCK_HINT_NEW", MoreKey };
}

/// <summary>
/// Freischalten im Baumenue (docs/plan_intro_freischalten.md, GDD Kap. 04/05). Vier Wege, alle aus den Daten:
/// <list type="bullet">
/// <item><b>Rang</b> und <b>Turmstufe</b> (<c>unlock.rank</c>, <c>unlock.tower_stage</c>): stehen bei <see cref="EconomyService"/> und
/// <see cref="TowerRepair"/>, dieser Dienst merkt nur, wenn dadurch etwas aufgeht.</item>
/// <item><b>Bestellung</b> (<c>unlock.catalog</c>): Musterbuecher und Sets aus <c>equipment.consumables_catalog</c> mit <c>unlocks</c>.
/// <see cref="OrderService"/> meldet sie beim Eintreffen der Lieferung (<see cref="GrantCatalog"/>).</item>
/// <item><b>Fundstuecke</b> (<c>unlock.find</c>, <c>progression.unlocks.finds</c>): alte Bauplaene in alten Kisten. Wer eine leert,
/// findet mit <c>chance</c> das naechste Stueck, spaetestens bei der <c>pity</c>-ten Kiste seit dem letzten.</item>
/// </list>
/// Host-autoritativ: Der Host fuehrt Besitz (Katalogposten, Fundstuecke), Dev-Freigaben und den Zaehler, schickt den Stand an alle
/// und an Nachzuegler und legt ihn in <see cref="BuildCatalog"/> ab, wo <see cref="BuildCatalog.LockOf"/> ihn liest. Geht etwas auf,
/// meldet er es allen: Log <c>[Freischalten] id (grund)</c>, Eintrag in <see cref="BuildCatalog.RecentUnlocks"/> («Neu» im Baumenue)
/// und eine Hinweis-Einblendung. Nach dem Laden und fuer Nachzuegler bleibt es still. Im Spielstand: <see cref="Save.UnlockSave"/>.
/// Der Dienst haengt wie <see cref="BuildService"/> unter <see cref="CraftService"/> (Knoten <c>Craft/Unlocks</c>).
/// </summary>
public partial class UnlockService : Node
{
    public const string NodeName = "Unlocks";
    /// <summary>So viele Bilder nach Start und Laden gilt jeder Stand als Ausgangslage (Dienste setzen ihren Zustand verzoegert).</summary>
    private const int SettleFrames = 3;

    public static UnlockService? Current { get; private set; }

    [Export] public NodePath EconomyPath = "../../Economy";
    [Export] public NodePath NodesPath = "../../ResourceNodes";

    private IReadOnlyList<BuildEntry> _entries = Array.Empty<BuildEntry>();
    private EconomyService? _economy;
    private ResourceNodes? _nodes;
    private TowerRepair? _tower;
    // nur Host
    private readonly HashSet<string> _owned = new();
    private readonly HashSet<string> _forced = new();
    private readonly HashSet<string> _granted = new();
    private HashSet<string> _open = new();
    private readonly RandomNumberGenerator _rng = new();
    private bool _all, _dirty, _restored;
    private int _sinceFind, _rank, _stage, _settle;

    /// <summary>Host: geleerte Fundstellen seit dem letzten Fundstueck.</summary>
    public int SinceFind => _sinceFind;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        var db = GameData.Db;
        _entries = BuildCatalog.Entries(db, GameData.Tuning);
        _economy = GetNodeOrNull<EconomyService>(EconomyPath);
        _nodes = GetNodeOrNull<ResourceNodes>(NodesPath);
        BuildCatalog.ResetUnlocks();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        if (_economy is not null) _economy.Changed += MarkDirty;
        if (_nodes is not null) _nodes.Emptied += OnEmptied;
        // Der Turm steht in der Szene nicht sicher vor diesem Knoten bereit: erst nach dem Start anhaengen.
        Callable.From(Subscribe).CallDeferred();
        _rng.Randomize();
        _settle = SettleFrames;
        if (!NetSession.Instance.IsHost) return;
        // Dev: --unlock-all gibt alles ohne Bedingung frei (Tests, Bilder, Bauen ausprobieren).
        if (Debug.AdminPanel.Enabled && CmdArgs.Has("unlock-all"))
        {
            _all = true;
            GD.Print("[Freischalten] alles (dev)");
        }
        // Nur lokal: Mitspieler bekommen den Stand beim Beitritt (OnPlayerJoined), ihr Knoten steht jetzt noch nicht sicher.
        BuildCatalog.SetUnlockState(_owned, _forced, _all);
    }

    private void Subscribe()
    {
        _tower = TowerRepair.Current;
        if (_tower is not null) _tower.Changed += MarkDirty;
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (_economy is not null) _economy.Changed -= MarkDirty;
        if (_nodes is not null) _nodes.Emptied -= OnEmptied;
        if (_tower is not null && IsInstanceValid(_tower)) _tower.Changed -= MarkDirty;
        if (Current != this) return;
        Current = null;
        BuildCatalog.ResetUnlocks();
    }

    private void MarkDirty() => _dirty = true;

    private int Rank => _economy?.Rank.Rank ?? 0;
    /// <summary>Hoechste je erreichte Turmstufe: Freigeschaltetes bleibt, auch wenn die Stufe durch Abbauen wieder sinkt.</summary>
    private int Stage => TowerRepair.Current?.BestStage ?? 0;

    /// <summary>Rang und Turmstufe von jetzt; Besitz und Dev-Freigaben liest <see cref="BuildCatalog.LockOf"/> selbst.</summary>
    public UnlockContext Context() => new(Rank, Stage, _ => false, _ => false);

    /// <summary>Ein Spielstand wird geladen, <see cref="Restore"/> kommt noch: bis dahin ist nichts neu.</summary>
    private bool LoadPending => Save.SaveService.Loaded is not null && !_restored;

    public override void _Process(double delta)
    {
        if (!NetSession.Instance.IsHost) return;
        if (_settle > 0 || LoadPending)
        {
            if (_settle > 0) _settle--;
            Baseline();
            return;
        }
        if (_dirty) Evaluate();
    }

    /// <summary>Host: den Stand von jetzt als Ausgangslage nehmen, ohne etwas zu melden.</summary>
    private void Baseline()
    {
        _open = BuildCatalog.Open(GameData.Db, _entries, Context());
        (_rank, _stage) = (Rank, Stage);
        _granted.Clear();
        _dirty = false;
    }

    /// <summary>Host: Was ist seit der letzten Pruefung aufgegangen? Je Grund eine Meldung an alle.</summary>
    private void Evaluate()
    {
        _dirty = false;
        var open = BuildCatalog.Open(GameData.Db, _entries, Context());
        var fresh = _entries.Where(e => open.Contains(e.Id) && !_open.Contains(e.Id)).ToList();
        var groups = fresh.GroupBy(e => UnlockRules.Cause(e, _granted, _rank, Rank, _stage, Stage)).ToList();
        _open = open;
        (_rank, _stage) = (Rank, Stage);
        _granted.Clear();
        foreach (var group in groups)
        {
            var ids = group.Select(e => e.Id).ToArray();
            Announce(ids, group.Key.Cause, group.Key.Arg);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.Announce, ids, group.Key.Cause, group.Key.Arg);
        }
    }

    // ------------------------------------------------------------------ Wege (Host)

    /// <summary>Host: Ein Katalogposten mit <c>unlocks</c> ist geliefert (ruft <see cref="OrderService"/> beim Tageswechsel). Wahr = neu.</summary>
    public bool GrantCatalog(string id)
    {
        if (UnlockRules.CatalogItem(GameData.Db, id) is not { } item || !Grant(id)) return false;
        if (item.UnlocksPalette is null || _settle > 0 || LoadPending) return true;
        // Farbmuster oeffnet keine Kachel, sondern Farben: eigene Meldung
        Announce(System.Array.Empty<string>(), UnlockRules.CauseCatalog, id);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Announce, System.Array.Empty<string>(), UnlockRules.CauseCatalog, id);
        return true;
    }

    /// <summary>Host: Ein Fundstueck ist gefunden. Wahr = neu.</summary>
    public bool GrantFind(string id) => UnlockRules.Find(GameData.Db, id) is not null && Grant(id);

    private bool Grant(string id)
    {
        if (!NetSession.Instance.IsHost || !_owned.Add(id)) return false;
        _granted.Add(id);
        Sync();
        if (_settle > 0 || LoadPending) Baseline();
        else Evaluate();
        return true;
    }

    /// <summary>Host: Jemand hat eine Sammelstelle geleert (Art der Stelle). Alte Kisten koennen einen Bauplan enthalten.</summary>
    private void OnEmptied(string node)
    {
        if (!NetSession.Instance.IsHost || node != GameData.Db.Progression.Unlocks.Finds.SourceNode) return;
        if (UnlockRules.NextFind(GameData.Db, _owned.Contains) is not { } next) return;
        var finds = GameData.Db.Progression.Unlocks.Finds;
        _sinceFind++;
        if (!UnlockRules.FindNow(_sinceFind, finds.Pity, finds.Chance, _rng.Randf())) return;
        _sinceFind = 0;
        GrantFind(next.Id);
    }

    /// <summary>Host (Dev): einen Eintrag ohne Bedingung freigeben; <c>all</c> = alles. Wahr = etwas geaendert.</summary>
    public bool Force(string id)
    {
        if (!NetSession.Instance.IsHost) return false;
        if (id == "all")
        {
            if (_all) return false;
            _all = true;
        }
        else if (BuildCatalog.Find(_entries, id) is null || !_forced.Add(id)) return false;
        Sync();
        Evaluate();
        return true;
    }

    /// <summary>Konsolenbefehl <c>unlock [id|all]</c>: ohne Angabe die Liste der Sperren, sonst freigeben (nur Host).</summary>
    public static string ConsoleCommand(string[] args)
    {
        if (Current is not { } service) return "Kein Spiel aktiv.";
        var db = GameData.Db;
        if (args.Length == 0)
        {
            var ctx = service.Context();
            var locked = service._entries.Select(e => (e.Id, Lock: BuildCatalog.LockOf(db, e, ctx))).Where(x => x.Lock.Locked)
                .Select(x => $"{x.Id}: {string.Format(service.Tr(x.Lock.Key), x.Lock.ArgIsKey ? service.Tr(x.Lock.Arg) : x.Lock.Arg)}").ToList();
            return $"Besitz: {(BuildCatalog.Owned.Count == 0 ? "-" : string.Join(", ", BuildCatalog.Owned.OrderBy(x => x)))}\n" +
                   $"Gesperrt ({locked.Count}):\n{string.Join("\n", locked)}\nunlock <id>|all gibt frei (id = Moebel, Bauteil, Katalogposten oder Fundstueck).";
        }
        if (!NetSession.Instance.IsHost) return "Nur der Host schaltet frei.";
        var id = args[0].ToLowerInvariant();
        if (UnlockRules.CatalogItem(db, id) is not null) return service.GrantCatalog(id) ? $"Katalogposten {id} geliefert." : $"{id} ist schon da.";
        if (UnlockRules.Find(db, id) is not null) return service.GrantFind(id) ? $"Fundstueck {id} gefunden." : $"{id} ist schon gefunden.";
        if (id != "all" && BuildCatalog.Find(service._entries, id) is null) return $"'{id}' kennt das Baumenue nicht.";
        return service.Force(id) ? $"Freigegeben: {id}" : $"{id} war schon frei.";
    }

    // ------------------------------------------------------------------ Stand verteilen

    private void Sync()
    {
        BuildCatalog.SetUnlockState(_owned, _forced, _all);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.Apply, _owned.ToArray(), _forced.ToArray(), _all);
    }

    /// <summary>Vollstaendiger Stand; jeder Peer ersetzt seine Kopie.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Apply(string[] owned, string[] forced, bool all) => BuildCatalog.SetUnlockState(owned, forced, all);

    /// <summary>Wer spaeter beitritt, bekommt den Stand, aber keine Meldungen.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.Apply, _owned.ToArray(), _forced.ToArray(), _all);
    }

    /// <summary>Alle Peers: Eintraege sind aufgegangen. Log, Liste «Neu», Einblendung.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Announce(string[] ids, string cause, string arg)
    {
        var db = GameData.Db;
        if (ids.Length == 0)
        {
            GD.Print($"[Freischalten] Farben aus {arg}");
            RadioCaption.Say(RadioCaption.Hint, "UNLOCK_HINT_PALETTE", Tr($"EQUIPMENT_{arg}".ToUpperInvariant()));
            return;
        }
        var known = ids.Select(id => BuildCatalog.Find(_entries, id)).OfType<BuildEntry>().ToList();
        if (known.Count == 0) return;
        foreach (var e in known) GD.Print($"[Freischalten] {e.Id} ({(arg.Length > 0 ? $"{cause} {arg}" : cause)})");
        BuildCatalog.NoteUnlocked(known.Select(e => e.Id), db.Progression.Unlocks.RecentMax);

        var max = Math.Max(1, db.Progression.Unlocks.AnnounceNamesMax);
        var names = string.Join(", ", known.Take(max).Select(e => Tr(e.NameKey)));
        if (known.Count > max) names = string.Format(Tr(UnlockRules.MoreKey), names, known.Count - max);
        var source = cause switch
        {
            UnlockRules.CauseRank => db.Progression.Ranks.FirstOrDefault(r => r.Rank.ToString() == arg) is { } rank ? Tr($"PROGRESSION_{rank.Id}".ToUpperInvariant()) : arg,
            UnlockRules.CauseStage => int.TryParse(arg, out var stage) && TowerRules.StageKey(db, stage) is { Length: > 0 } key ? Tr(key) : arg,
            UnlockRules.CauseCatalog => Tr($"EQUIPMENT_{arg}".ToUpperInvariant()),
            UnlockRules.CauseFind => Tr($"PROGRESSION_{arg}".ToUpperInvariant()),
            _ => "",
        };
        if (source.Length > 0) RadioCaption.Say(RadioCaption.Hint, UnlockRules.HintKey(cause), source, names);
        else RadioCaption.Say(RadioCaption.Hint, UnlockRules.HintKey(cause), names);
    }

    // ------------------------------------------------------------------ Spielstand

    /// <summary>Host: Besitz und Zaehler fuer den Spielstand (Dev-Freigaben werden nicht gespeichert).</summary>
    public Save.UnlockSave Snapshot() => new() { Owned = _owned.OrderBy(id => id).ToList(), SinceFind = _sinceFind };

    /// <summary>Host: Stand aus einem Spielstand uebernehmen (nach Rang und Turm). Unbekanntes faellt weg; gemeldet wird nichts.</summary>
    public void Restore(Save.UnlockSave save)
    {
        if (!NetSession.Instance.IsHost) return;
        var db = GameData.Db;
        _restored = true;
        _owned.Clear();
        _owned.UnionWith(save.Owned.Where(id => UnlockRules.CatalogItem(db, id) is not null || UnlockRules.Find(db, id) is not null));
        _sinceFind = Math.Max(0, save.SinceFind);
        Sync();
        _settle = SettleFrames;
        Baseline();
    }

    /// <summary>Testausgabe: <c>offen/besitz</c> (Anzahl baubarer Eintraege, Kennungen oder <c>-</c>).</summary>
    public string Describe() =>
        $"{BuildCatalog.Open(GameData.Db, _entries, Context()).Count}/{(BuildCatalog.Owned.Count == 0 ? "-" : string.Join(",", BuildCatalog.Owned.OrderBy(id => id)))}";
}
