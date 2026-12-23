using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>
/// Konsolenbefehle fuers Testen im laufenden Spiel (Konsole F1; das <see cref="AdminPanel"/> auf F2 ruft dieselben
/// Befehle ueber Knoepfe auf): Teleport, Material, Werkzeuge, Turm, Braende, Gefahrenstufe, Vertrauen, Gutschriften, Rang,
/// naechster Tag, Auftraege, Anzeigen an/aus. Alles, was den Spielzustand aendert, darf nur der Host.
/// Die Befehle rufen nur oeffentliche Methoden der Dienste auf. Ausnahme <see cref="FireSystem"/>: Brand setzen, Braende
/// loeschen und die Gefahrenstufe haben dort keine oeffentliche Methode; sie laufen ueber dessen eigene (RPC-)Methoden
/// per Namen (<see cref="FireSpawn"/> …). Fehlt eine davon, sagt der Befehl das, statt zu scheitern.
/// </summary>
public static class AdminCommands
{
    /// <summary>Methoden des <see cref="FireSystem"/>, die per Namen gerufen werden (im Selbsttest auf Vorhandensein geprueft, sobald eine Spielszene laeuft).</summary>
    public const string FireSpawn = "Spawn", FireGone = "FireGone", FireDanger = "DangerState";
    /// <summary>Anzeigen, die <c>show</c> schaltet.</summary>
    public const string ViewHud = "hud", ViewDebug = "debug", ViewBirds = "birds", ViewGrass = "grass", ViewLeaves = "leaves";
    public static readonly string[] Views = { ViewHud, ViewDebug, ViewBirds, ViewGrass, ViewLeaves };
    /// <summary>Tuning-Pfade des Blocks <c>debug.admin</c>, die Befehle und Panel lesen (Selbsttest).</summary>
    public static readonly string[] TuningPaths =
    {
        "debug.admin.admin_key", "debug.admin.window_px", "debug.admin.columns", "debug.admin.button_height_px", "debug.admin.hours",
        "debug.admin.time_scales", "debug.admin.give_count", "debug.admin.amounts", "debug.admin.trust_step", "debug.admin.credits_step",
        "debug.admin.fire_distance_m", "debug.admin.tp_foot_offset_m", "debug.admin.tp_cabin_offset_m",
    };

    private const string HostOnly = "Nur der Host kann das.";
    private const string NoGame = "Nur im laufenden Spiel.";
    private const float HalfDayHours = 12f;

    // ------------------------------------------------------------------ Zugriff auf die Spielszene

    public static bool InGame => TimeService.Instance.Running && FireSystem.Current is not null;
    public static bool IsHost => NetSession.Instance.IsHost;

    public static EconomyService? Economy => FireSystem.Current is { } f ? f.GetNodeOrNull<EconomyService>(f.EconomyPath) : null;

    public static PlayerController? LocalPlayer =>
        FireSystem.Current is { } f ? f.GetNodeOrNull(f.PlayersPath)?.GetChildren().OfType<PlayerController>().FirstOrDefault(p => p.IsLocal) : null;

    private static long Me => DevConsole.Instance.Multiplayer.GetUniqueId();

    private static TerrainSampler? Terrain => FireSystem.Current is { } f && f.GetNodeOrNull(f.WorldPath) is { } world ? TerrainSampler.Find(world) : null;

    /// <summary>Turmfuss: <c>world.tower_position</c> auf Gelaendehoehe.</summary>
    public static Vector3 TowerFoot()
    {
        var p = GameData.Db.World.TowerPosition;
        return new Vector3(p[0], Terrain?.HeightAt(p[0], p[2]) ?? p[1], p[2]);
    }

    /// <summary>Teleportziel relativ zum Turmfuss (im Selbsttest geprueft).</summary>
    public static Vector3 Offset(Vector3 foot, float[] offset) => foot + new Vector3(offset[0], offset[1], offset[2]);

    private static T? Find<T>(Node? root) where T : class
    {
        if (root is null) return null;
        if (root is T hit) return hit;
        foreach (var child in root.GetChildren())
            if (Find<T>(child) is { } found) return found;
        return null;
    }

    private static Node3D? AmbienceNode(string view) => view switch
    {
        ViewBirds => Birds.Current,
        ViewGrass => GrassField.Current,
        ViewLeaves => Find<LeafFall>(DevConsole.Instance.GetTree().CurrentScene),
        _ => null,
    };

    /// <summary>Ist die Anzeige an? Ohne passenden Knoten (Voegel abgeschaltet, kein Spiel) falsch.</summary>
    public static bool IsShown(string view) => view switch
    {
        ViewHud => UI.Hud.Shown,
        ViewDebug => UI.Hud.DebugLine,
        _ => AmbienceNode(view)?.Visible == true,
    };

    /// <summary>
    /// Stellen, die erledigt sein muessen, damit der Turm allein durch Reparaturen die naechste Stufe erreicht: der Reihe nach jede
    /// Stelle dazu, deren Voraussetzungen stehen, bis die Stufe steigt (oder nichts mehr geht). Im Selbsttest geprueft. Reicht bis
    /// Stufe 1; ab Stufe 2 zaehlen die gesetzten Teile, dafuer setzt <c>repair stage</c> den Beispiel-Turm (<see cref="TowerRepair.Demo"/>).
    /// </summary>
    public static HashSet<string> NextStage(GameDb db, IReadOnlyList<RepairSpotDef> spots, IEnumerable<string> doneIds)
    {
        var done = doneIds.ToHashSet();
        var start = TowerRules.Stage(db, spots, done);
        while (TowerRules.Stage(db, spots, done) <= start)
        {
            var next = spots.FirstOrDefault(s => !done.Contains(s.Id) && TowerRules.RequiresMet(s, done));
            if (next is null) break;
            done.Add(next.Id);
        }
        return done;
    }

    // ------------------------------------------------------------------ Befehle

    public static void Register(DevConsole console)
    {
        console.Register("tp", "tp foot|cabin|<x y z [gier [neigung]]>", "Versetzt den eigenen Spieler (Turmfuss, Kabine oder Koordinaten; Blick in Grad)", Teleport);
        console.Register("giveall", "giveall [menge]", "Von jedem Material und jeder Nahrung so viele in den Rucksack (Host)", GiveAll);
        console.Register("clearinv", "clearinv", "Leert den eigenen Rucksack (Host)", _ => Host(() =>
        {
            if (InventoryService.Current is not { } inv) return NoGame;
            foreach (var (id, count) in inv.Of(Me).Items.ToList()) inv.Take(Me, id, count);
            return "Rucksack geleert";
        }));
        console.Register("tools", "tools", "Gibt dem eigenen Spieler alle Werkzeuge (Host)", _ => Host(() =>
        {
            if (ToolService.Current is not { } tools) return NoGame;
            var got = GameData.Db.Equipment.Tools.Count(t => ToolService.IsCarried(GameData.Db, t.Id) && tools.Grant(Me, t.Id, notify: false));
            return $"{got} Werkzeuge erhalten";
        }));
        console.Register("base", "base [x z]|open|close", "Beispiel-Station neben dem Lager bauen (Zelle der Mitte); open/close = alle gebauten Tueren, Tore und Falltueren (Host)", a => Host(() => Build.BuildService.Current?.BaseDemo(a) ?? "Kein Baudienst"));
        console.Register("repair", "repair all|stage [n]", "Turm: alle Stellen reparieren, oder Beispiel-Turm fuer die naechste Stufe bzw. Stufe n setzen (ersetzt alle gesetzten Teile; Host)", Repair);
        console.Register("fire", "fire [peilung distanz]", "Setzt einen Brand; ohne Angabe in Blickrichtung (Host)", Fire);
        console.Register("nofires", "nofires", "Loescht alle Braende (Host)", _ => Host(NoFires));
        console.Register("weather", "weather <id>|off", "Legt das Wetter fuer alle Tage fest (nur Anzeige, dieser Rechner); off = nach Kalender", args =>
        {
            if (args.Length != 1 || (args[0] != "off" && !GameData.Tuning.Has($"weather_look.types.{args[0]}"))) return "Aufruf: weather clear|haze|rain|fog|storm|off";
            WorldWeather.Forced = args[0] == "off" ? "" : args[0];
            return $"Wetter: {args[0]}";
        });
        console.Register("danger", "danger <stufe>", "Setzt die Gefahrenstufe fuer heute (Host)", Danger);
        console.Register("trust", "trust <+/-n>", "Aendert das Vertrauen (Host)", args => Eco(args, trust: true));
        console.Register("credits", "credits <+/-n>", "Aendert die Gutschriften (Host)", args => Eco(args, trust: false));
        console.Register("rank", "rank <id>|+1|-1", "Setzt das Vertrauen auf die Schwelle eines Rangs (Host)", Rank);
        console.Register("nextday", "nextday", "Springt zum naechsten Morgen (Host)", _ => Host(() =>
        {
            var time = TimeService.Instance;
            var day = time.Day;
            time.SetHour(GameData.Tuning.F("time.sleep_wake_hour"));
            // Stand die Uhr schon genau auf der Weckzeit, zaehlt SetHour nicht weiter: einmal rundherum.
            if (time.Day == day)
            {
                time.SetHour(time.Hour + HalfDayHours);
                time.SetHour(GameData.Tuning.F("time.sleep_wake_hour"));
            }
            return $"Tag {time.Day}, {time.ClockText}";
        }));
        console.Register("quest", "quest done|skip", "Aktuellen Auftrag erledigen (mit Belohnung) oder die Einfuehrung ueberspringen (Host)", Quest);
        console.Register("show", "show <hud|debug|birds|grass|leaves> [on|off]", "Anzeige an/aus (ohne on/off: umschalten)", Show);
    }

    private static string Host(Func<string> run) => !InGame ? NoGame : !IsHost ? HostOnly : run();

    private static string Teleport(string[] args)
    {
        if (!InGame || LocalPlayer is not { } me) return NoGame;
        var t = GameData.Tuning;
        Vector3 at;
        if (args.Length == 1 && args[0] == "foot")
        {
            at = Offset(TowerFoot(), t.FArr("debug.admin.tp_foot_offset_m"));
            // Der Zugang liegt neben dem Turm: Hoehe aus dem Gelaende dort, nicht vom Turmfuss.
            if (Terrain is { } terrain) at.Y = terrain.HeightAt(at.X, at.Z) + t.FArr("debug.admin.tp_foot_offset_m")[1];
        }
        else if (args.Length == 1 && args[0] == "cabin") at = Offset(TowerFoot(), t.FArr("debug.admin.tp_cabin_offset_m"));
        else if (args.Length is >= 3 and <= 5 && args.All(a => a.IsValidFloat())) at = new Vector3(args[0].ToFloat(), args[1].ToFloat(), args[2].ToFloat());
        else return "Aufruf: tp foot | tp cabin | tp <x> <y> <z> [gier [neigung]]";
        me.TeleportTo(at);
        if (args.Length > 3) me.LookTo(args[3].ToFloat(), args.Length > 4 ? args[4].ToFloat() : 0f);
        return $"Versetzt nach {at.X:0.0} / {at.Y:0.0} / {at.Z:0.0}";
    }

    private static string GiveAll(string[] args) => Host(() =>
    {
        if (InventoryService.Current is not { } inv) return NoGame;
        var db = GameData.Db;
        var want = args.Length > 0 && args[0].IsValidInt() ? Math.Max(1, args[0].ToInt()) : GameData.Tuning.I("debug.admin.give_count");
        var ids = db.Materials.Materials.Select(m => m.Id).Concat(db.Materials.Food.Select(f => f.Id)).Distinct().ToList();
        var got = ids.Sum(id => inv.Give(Me, id, want));
        var asked = ids.Count * want;
        return got == asked ? $"{got} Stueck erhalten" : $"{got} von {asked} Stueck angenommen (Rucksack voll: {inv.LocalWeight:0.#} / {inv.Capacity:0.#} kg)";
    });

    private static string Repair(string[] args) => Host(() =>
    {
        if (TowerRepair.Current is not { } repair) return NoGame;
        var mode = args.Length > 0 ? args[0] : "";
        if (mode == "all") repair.Restore(repair.Spots.Select(s => s.Def.Id).ToList());
        else if (mode == "stage")
        {
            // Ab Stufe 2 haengt die Stufe an den gesetzten Teilen (Fenster, Bett, Gelaender) und am Rang: Der Beispiel-Turm setzt
            // Huelle, Moebel, Kern-Stellen und Vertrauen so, dass die Stufe gilt. Er ersetzt alles, was schon gebaut ist.
            var want = args.Length > 1 && args[1].IsValidInt() ? args[1].ToInt() : repair.NextStage;
            if (want <= 0) return $"Turmstufe {repair.Stage}: hoeher geht es nicht.";
            if (!repair.Demo(want)) return $"Beispiel-Turm fuer Stufe {want} gesetzt, der Turm steht aber auf Stufe {repair.Stage} (fehlt: {string.Join(", ", repair.Missing().Select(n => $"{n.Type} {n.Have}/{n.Need}"))})";
        }
        else return "Aufruf: repair all | repair stage [n]";
        return $"Turmstufe {repair.Stage}, {repair.DoneCount}/{repair.Total} repariert";
    });

    private static string Fire(string[] args) => Host(() =>
    {
        var fires = FireSystem.Current!;
        if (!fires.HasMethod(FireSpawn)) return "FireSystem hat keine Methode 'Spawn' mehr (AdminCommands anpassen).";
        var t = GameData.Tuning;
        var tower = TowerFoot();
        float bearing;
        var distance = t.F("debug.admin.fire_distance_m");
        if (args.Length >= 2 && args[0].IsValidFloat() && args[1].IsValidFloat()) (bearing, distance) = (args[0].ToFloat(), args[1].ToFloat());
        else if (LocalPlayer is { } me)
        {
            // In Blickrichtung des Spielers, vom Turm aus gepeilt
            var look = -me.Camera.GlobalBasis.Z;
            bearing = FireRules.BearingDeg(tower, tower + new Vector3(look.X, 0f, look.Z));
        }
        else return NoGame;
        distance = Mathf.Max(distance, t.F("fire.min_tower_distance_m"));
        fires.Call(FireSpawn, bearing, distance, false);
        return $"Brand bei Peilung {Mathf.PosMod(bearing, 360f):0}°, {distance:0} m (Sektor {FireRules.SectorAt(GameData.Db, bearing).Id})";
    });

    private static string NoFires()
    {
        var fires = FireSystem.Current!;
        if (!fires.HasMethod(FireGone)) return "FireSystem hat keine Methode 'FireGone' mehr (AdminCommands anpassen).";
        var tower = TowerFoot();
        var all = fires.Fires.ToList();
        foreach (var fire in all)
        {
            var sector = FireRules.SectorAt(GameData.Db, FireRules.BearingDeg(tower, fire.Position)).Id;
            fires.Call(FireGone, fire.Id, "ADMIN_FIRE_OUT", sector, 0);
            if (!NetSession.Instance.IsSolo) fires.Rpc(FireGone, fire.Id, "ADMIN_FIRE_OUT", sector, 0);
        }
        return $"{all.Count} Braende geloescht";
    }

    private static string Danger(string[] args) => Host(() =>
    {
        var fires = FireSystem.Current!;
        var t = GameData.Tuning;
        if (args.Length == 0 || !args[0].IsValidInt()) return $"Gefahrenstufe {fires.Danger} · Aufruf: danger <{FireRules.DangerMin}-{FireRules.DangerMax(t)}>";
        if (!fires.HasMethod(FireDanger)) return "FireSystem hat keine Methode 'DangerState' mehr (AdminCommands anpassen).";
        var level = Math.Clamp(args[0].ToInt(), FireRules.DangerMin, FireRules.DangerMax(t));
        fires.Call(FireDanger, level, true);
        if (!NetSession.Instance.IsSolo) fires.Rpc(FireDanger, level, true);
        return $"Gefahrenstufe {level} (gilt bis zum naechsten Tageswechsel)";
    });

    private static string Eco(string[] args, bool trust) => Host(() =>
    {
        if (Economy is not { } eco) return NoGame;
        if (args.Length > 0)
        {
            if (!args[0].IsValidInt()) return trust ? "Aufruf: trust <+/-n>" : "Aufruf: credits <+/-n>";
            eco.Add(trust ? args[0].ToInt() : 0, trust ? 0 : args[0].ToInt());
        }
        return $"Vertrauen {eco.Trust} · Gutschriften {eco.Credits} · Rang {eco.Rank.Id}";
    });

    private static string Rank(string[] args) => Host(() =>
    {
        if (Economy is not { } eco) return NoGame;
        var ranks = GameData.Db.Progression.Ranks.OrderBy(r => r.Rank).ToList();
        if (args.Length == 0) return $"Rang {eco.Rank.Id} · {string.Join(", ", ranks.Select(r => $"{r.Id} ab {r.TrustMin}"))}";
        // Der Rang folgt dem Vertrauen (und faellt nie unter den besten erreichten): das Vertrauen auf die Schwelle setzen.
        var current = RankDefFor(ranks, eco.Trust);
        var target = args[0] switch
        {
            "+1" => ranks.FirstOrDefault(r => r.Rank == current.Rank + 1),
            "-1" => ranks.FirstOrDefault(r => r.Rank == current.Rank - 1),
            _ => ranks.FirstOrDefault(r => r.Id == args[0]),
        };
        if (target is null) return args[0] is "+1" or "-1" ? "Kein weiterer Rang in dieser Richtung." : $"Unbekannter Rang '{args[0]}'.";
        eco.Add(target.TrustMin - eco.Trust, 0);
        return $"Vertrauen {eco.Trust} · Rang {eco.Rank.Id}";
    });

    /// <summary>Rang, der allein aus dem Vertrauen folgt (ohne den besten je erreichten).</summary>
    public static RankDef RankDefFor(IReadOnlyList<RankDef> ranksAscending, int trust) =>
        ranksAscending.LastOrDefault(r => trust >= r.TrustMin) ?? ranksAscending[0];

    private static string Quest(string[] args) => Host(() =>
    {
        if (QuestService.Current is not { } quests) return NoGame;
        var all = GameData.Db.QuestLine.Quests;
        var mode = args.Length > 0 ? args[0] : "";
        if (mode is not ("done" or "skip")) return $"Auftrag {quests.Describe()} · Aufruf: quest done | quest skip";
        if (quests.Active is not { } active) return "Alle Auftraege sind erledigt.";

        // Nur ueber die oeffentliche Spielstand-Schnittstelle: Stand lesen, weiterschieben, zuruecklegen.
        var to = mode == "done" ? quests.Index + 1 : Math.Max(quests.Index + 1, QuestRules.TutorialEnd(all));
        var save = quests.Snapshot();
        save.Done = all.Take(to).Select(q => q.Id).ToList();
        save.Active = to < all.Count ? all[to].Id : "";
        save.Progress = 0;
        quests.Restore(save);
        if (mode == "done") Economy?.Add(active.Reward.Trust, active.Reward.Credits);
        return mode == "done"
            ? $"'{active.Id}' erledigt (+{active.Reward.Trust} Vertrauen, +{active.Reward.Credits} CR), weiter bei {quests.Describe()}"
            : $"Einfuehrung uebersprungen (ohne Belohnungen), weiter bei {quests.Describe()}";
    });

    private static string Show(string[] args)
    {
        if (args.Length == 0 || !Views.Contains(args[0])) return $"Aufruf: show <{string.Join("|", Views)}> [on|off]";
        if (!InGame) return NoGame;
        var view = args[0];
        var on = args.Length > 1 ? args[1] is "on" or "1" or "true" : !IsShown(view);
        switch (view)
        {
            case ViewHud: UI.Hud.Shown = on; break;
            case ViewDebug: UI.Hud.DebugLine = on; break;
            default:
                if (AmbienceNode(view) is not { } node) return $"'{view}' gibt es in dieser Szene nicht (abgeschaltet?).";
                node.Visible = on;
                break;
        }
        return $"{view} {(on ? "an" : "aus")}";
    }
}
