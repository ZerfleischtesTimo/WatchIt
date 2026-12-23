using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Was ein gesetztes Moebel kann. Folgt allein aus <c>furniture.json</c>, es gibt dafuer keinen eigenen Zustand.</summary>
public enum FurnitureUse
{
    None,
    /// <summary><c>storage_slots</c>: zaehlt zu den Plaetzen des gemeinsamen Lagers und ist ein Punkt zum Einlagern.</summary>
    Storage,
    /// <summary><c>function: sleep</c>: Schlafplatz wie das Start-Feldbett.</summary>
    Sleep,
    /// <summary><c>function: cook</c>: Kochstelle wie das Lagerfeuer.</summary>
    Cook,
    /// <summary>Tag <c>build.function.light.tag</c> ohne Strom: leuchtet nachts von selbst, keine Bedienung.</summary>
    Light,
    /// <summary>Tag <c>build.function.sit.tag</c>: E setzt sich hin (rein lokal, die Haltung geht ueber den Spieler-Sync).</summary>
    Sit,
    /// <summary><c>function: map</c>: E oeffnet die Karte im Inventar (Reiter <see cref="UI.MapTab"/>), mit Peilungen.</summary>
    Map,
    /// <summary><c>function: forecast</c>: E zeigt Wetter und Gefahrenstufe fuer heute und morgen (<see cref="World.WorldWeather"/>).</summary>
    Forecast,
    /// <summary><c>function: clock</c>: tickt leise (<c>audio.sources.clock</c>), der Hinweis zeigt die Uhrzeit. E hebt sie wie Deko auf.</summary>
    Clock,
    /// <summary>Tuer, Gartentor, Falltuer: E oeffnet und schliesst (<see cref="Placed.Flag"/>).</summary>
    Door,
    /// <summary>Alarmglocke: E laeutet, alle hoeren es.</summary>
    Bell,
    /// <summary><c>function: radio</c>: E schaltet weiter (<see cref="Placed.Flag"/> = Sender, 0 = aus), alle hoeren dasselbe.</summary>
    Radio,
    /// <summary>Bilderrahmen: zeigt ein eigenes Foto (Photo/PhotoService.cs).</summary>
    Photo,
    /// <summary><c>function: display_finds</c>: Fundstueck-Regal, E liest den Hinweis auf das naechste Stueck (World/Curios.cs).</summary>
    Finds,
    /// <summary><c>function: mail</c>: Briefkasten (<see cref="Placed.Flag"/> = gelesene Briefe), E oeffnet den naechsten Brief.</summary>
    Mail,
    /// <summary><c>function: garden</c>: waechst ueber Tage (<see cref="Placed.Flag"/> = Tag der Pflanzung), E erntet.</summary>
    Garden,
    /// <summary><c>function: coop</c>: Huehnerstall, legt jeden Tag Eier (<see cref="Placed.Flag"/> = Tag, an dem das Nest leer war), E nimmt sie.</summary>
    Coop,
}

/// <summary>Reine Regeln fuer Moebel mit Funktion (im Selbsttest geprueft).</summary>
public static class FurnitureRules
{
    public const string FunctionSleep = "sleep", FunctionCook = "cook", FunctionMap = "map", FunctionForecast = "forecast", FunctionClock = "clock", FunctionGarden = "garden", FunctionRadio = "radio",
        FunctionStringLights = "string_lights", FunctionFlag = "flag", FunctionBirdhouse = "birdhouse", FunctionCoop = "coop", FunctionPhoto = "show_photo", FunctionFinds = "display_finds", FunctionMail = "mail", FunctionRain = "rain_barrel",
        FunctionCat = "cat"; // Korb: kein Bedienen, die Katze selbst ist das Ziel (World/Cats.cs)

    public static FurnitureUse UseOf(Tuning t, FurnitureDef def) =>
        (def.StorageSlots ?? 0) > 0 ? FurnitureUse.Storage
        : def.Function == FunctionSleep ? FurnitureUse.Sleep
        : def.Function == FunctionCook ? FurnitureUse.Cook
        : def.Function == FunctionMap ? FurnitureUse.Map
        : def.Function == FunctionForecast ? FurnitureUse.Forecast
        : def.Function == FunctionClock ? FurnitureUse.Clock
        : def.Function == FunctionGarden ? FurnitureUse.Garden
        : def.Function == FunctionCoop ? FurnitureUse.Coop
        : def.Function == FunctionRadio ? FurnitureUse.Radio
        : def.Function == FunctionPhoto ? FurnitureUse.Photo
        : def.Function == FunctionFinds ? FurnitureUse.Finds
        : def.Function == FunctionMail ? FurnitureUse.Mail
        : !def.RequiresPower && def.Tags.Contains(t.S("build.function.light.tag")) ? FurnitureUse.Light
        : def.Tags.Contains(t.S("build.function.sit.tag")) ? FurnitureUse.Sit
        : FurnitureUse.None;

    public static FurnitureUse UseOf(GameDb db, Tuning t, string id) =>
        db.FurnitureById.TryGetValue(id, out var def) ? UseOf(t, def) : db.PartById.TryGetValue(id, out var part) ? UseOf(part) : FurnitureUse.None;

    /// <summary>Bauteile mit Bedienung: jeder Einsatz fuer eine Tueroeffnung, sonst nach <c>function</c>.</summary>
    public static FurnitureUse UseOf(BuildPartDef part) =>
        part.Slot == BuildCatalog.SlotInsert && part.Fits == "door" ? FurnitureUse.Door
        : part.Function switch { "door" => FurnitureUse.Door, "bell" => FurnitureUse.Bell, "deposit" => FurnitureUse.Storage, _ => FurnitureUse.None };

    /// <summary>Die Interaktionstaste benutzt das Moebel (statt es aufzuheben).</summary>
    public static bool Interactive(FurnitureUse use) => use is FurnitureUse.Storage or FurnitureUse.Sleep or FurnitureUse.Cook or FurnitureUse.Sit or FurnitureUse.Map or FurnitureUse.Forecast
        or FurnitureUse.Door or FurnitureUse.Bell or FurnitureUse.Garden or FurnitureUse.Coop or FurnitureUse.Radio or FurnitureUse.Photo or FurnitureUse.Finds or FurnitureUse.Mail;

    /// <summary>Wachszeit des Hochbeets, um <paramref name="saved"/> Tage verkuerzt, mindestens ein Tag.</summary>
    public static int GrowDays(int days, int saved) => Mathf.Max(1, days - saved);

    /// <summary>Naechste Stellung des Kofferradios: aus, Sender 1 bis <paramref name="stations"/>, wieder aus.</summary>
    public static int NextStation(int flag, int stations) => flag < 0 || flag >= stations ? 0 : flag + 1;

    /// <summary>Steht das Moebel auf einer Flaeche dieses anderen (Oberkante eines festen Quaders, hoch genug, dass es kein Teppich ist)?</summary>
    public static bool RestsOn(Tuning t, FurnitureDef table, Placed bearer, Placed rider)
    {
        var local = new Basis(Vector3.Up, Mathf.DegToRad(-bearer.YawDeg)) * (rider.Pos - bearer.Pos);
        return local.Y >= t.F("build.furniture_bearer_min_m") && BuildShapes.Furniture(t, table).Solid.Any(b =>
            Mathf.Abs(local.X - b.Center.X) <= b.Size.X / 2f && Mathf.Abs(local.Z - b.Center.Z) <= b.Size.Z / 2f &&
            Mathf.Abs(local.Y - b.Center.Y - b.Size.Y / 2f) <= t.F("build.place.support_tolerance_m"));
    }

    /// <summary>Neue Lage eines Stuecks, das auf einem versetzten Moebel steht: gleiche Stelle auf der Platte, gleich mitgedreht.</summary>
    public static (Vector3 Pos, float YawDeg) Ride(Placed bearer, Vector3 pos, float yawDeg, Placed rider)
    {
        var turn = yawDeg - bearer.YawDeg;
        return (pos + new Basis(Vector3.Up, Mathf.DegToRad(turn)) * (rider.Pos - bearer.Pos), Mathf.PosMod(rider.YawDeg + turn, 360f));
    }

    /// <summary>Lagerplaetze, die ein gesetztes Teil mitbringt (0 = keine, auch fuer Bauteile und Unbekanntes).</summary>
    public static int StorageSlots(GameDb db, string id) => db.FurnitureById.TryGetValue(id, out var def) && def.StorageOnly is null ? def.StorageSlots ?? 0 : 0;

    /// <summary>Lagerplaetze gesetzter Teile, die nur ein Material fassen (Holzstapel): Material -> Plaetze.</summary>
    public static Dictionary<string, int> StorageOnly(GameDb db, IEnumerable<string> placedIds) =>
        placedIds.Select(id => db.FurnitureById.GetValueOrDefault(id)).Where(f => f is { StorageOnly: not null, StorageSlots: > 0 })
            .GroupBy(f => f!.StorageOnly!).ToDictionary(g => g.Key, g => g.Sum(f => f!.StorageSlots!.Value));

    /// <summary>Hochbeet: Reife 0 bis 1 nach den Tagen seit der Pflanzung.</summary>
    public static float Growth(int plantedDay, int today, int days) => days <= 0 ? 1f : System.Math.Clamp((today - plantedDay) / (float)days, 0f, 1f);

    /// <summary>Huehnerstall: Eier im Nest, <paramref name="perDay"/> je Tag seit dem letzten Leeren, hoechstens <paramref name="max"/>.</summary>
    public static int Eggs(int emptiedDay, int today, int perDay, int max) => System.Math.Clamp((today - emptiedDay) * perDay, 0, max);

    /// <summary>Stand (<see cref="Placed.Flag"/>) des Stalls, wenn <paramref name="left"/> Eier liegen bleiben (Rucksack voll): ganze Tage, der Rest ist verloren.</summary>
    public static int EggDay(int left, int today, int perDay) => today - (perDay > 0 ? left / perDay : 0);

    /// <summary>Sichtbare Stufe (0 bis <paramref name="stages"/> - 1); die letzte zeigt sich erst, wenn geerntet werden kann.</summary>
    public static int CropStage(float growth, int stages) => growth >= 1f ? stages - 1 : System.Math.Clamp((int)(growth * (stages - 1)), 0, stages - 2);
}

/// <summary>
/// Moebel mit Funktion: gesetzte Lagermoebel, Betten, Oefen und Lampen (<see cref="FurnitureUse"/>). Der Dienst selbst haelt dafuer
/// keinen Zustand; er beantwortet den anderen Diensten (<see cref="Stockpile"/>, <see cref="SleepService"/>, <see cref="CraftService"/>),
/// ob ein Spieler an einem solchen Moebel steht.
/// </summary>
public partial class BuildService
{
    /// <summary>Steht ein heiles Moebel mit dem Tag <paramref name="tag"/> (z. B. Feuerpeiler)? Jeder Peer kennt alle gesetzten Teile.</summary>
    public bool HasFurnitureTag(string tag) =>
        _pieces.Values.Any(p => p.State == PartState.Ok && GameData.Db.FurnitureById.TryGetValue(p.Id, out var def) && def.Tags.Contains(tag));

    /// <summary>Steht ein heiles Moebel mit der Funktion <paramref name="function"/> (z. B. Wetterstation)?</summary>
    public bool HasFurnitureFunction(string function) =>
        _pieces.Values.Any(p => p.State == PartState.Ok && GameData.Db.FurnitureById.TryGetValue(p.Id, out var def) && def.Function == function);

    /// <summary>Der Knoten eines gesetzten Teils (null = abgebaut).</summary>
    public BuiltPiece? NodeOf(int uid) => _nodes.GetValueOrDefault(uid);

    /// <summary>Alle gesetzten Moebel mit dieser Funktion.</summary>
    public IEnumerable<BuiltPiece> PiecesWith(FurnitureUse use) => _nodes.Values.Where(n => n.Function == use);

    /// <summary>
    /// Host: Steht dort ein Moebel mit dieser Funktion und der Spieler in Reichweite (wie an den festen Start-Objekten:
    /// <c>interact.range_m</c> plus Zugabe plus halbe Diagonale des Moebels)? Zu weit weg = Meldung an ihn.
    /// </summary>
    public bool CanUse(long peer, int uid, FurnitureUse use)
    {
        if (NodeOf(uid) is not { } node || node.Function != use || PlayerOf(peer) is not { } player) return false;
        var t = GameData.Tuning;
        if (player.EyePosition.DistanceTo(node.AimPoint) <= t.F("interact.range_m") + t.F("interact.host_range_slack_m") + node.Reach) return true;
        _inventory.Tell(peer, "HUD_TOO_FAR");
        return false;
    }

    // ------------------------------------------------------------------ Test-Bot

    private int _botUseTries, _botCookTries;
    private bool _botCookSeen;

    /// <summary>
    /// Test-Bot: <c>--bot-use=&lt;moebel-id&gt;</c> benutzt das zuletzt gesetzte Moebel dieser Id wie die Interaktionstaste (Lagermoebel:
    /// einlagern, solange Material im Rucksack liegt; Bett: hinlegen, bis er schlaeft), <c>--bot-cook=&lt;rezept&gt;</c> kocht am zuletzt
    /// gesetzten Ofen. Je hoechstens drei Versuche im Abstand des Bot-Takts. Laeuft erst, wenn <c>--bot-build</c> durch ist.
    /// </summary>
    private void BotUseTick()
    {
        if (CmdArgs.Has("bot-use") && _botUseTries < 3)
        {
            var id = CmdArgs.Get("bot-use");
            var node = _nodes.Values.Where(n => n.Data.Id == id && n.Data.Tag.Length == 0).OrderBy(n => n.Data.Uid).LastOrDefault();
            if (node is null || !FurnitureRules.Interactive(node.Function))
            {
                if (++_botUseTries == 3) GD.PushWarning($"[Bau] --bot-use: kein gesetztes Moebel '{id}' mit Funktion");
            }
            else if (node.Function == FurnitureUse.Storage
                         ? _inventory.Local.Items.Keys.Any(k => Stockpile.IsStorable(GameData.Db, k))
                         : node.Function switch
                         {
                             FurnitureUse.Sleep => SleepService.Current?.LocalSleeping != true,
                             FurnitureUse.Photo => !node.PhotoVisible, // blaettert nur, bis ein eigenes Foto haengt
                             _ => true,
                         })
            {
                _botUseTries++;
                node.Interact();
            }
        }
        if (CmdArgs.Has("bot-cook") && _botCookTries < 3 && CraftService.Current is { } craft)
        {
            _botCookSeen |= craft.CookState != CraftService.CookPhase.Idle;
            if (!_botCookSeen && PiecesWith(FurnitureUse.Cook).OrderBy(n => n.Data.Uid).LastOrDefault() is { } stove)
            {
                _botCookTries++;
                craft.RequestCook(CmdArgs.Get("bot-cook"), stove.Data.Uid);
            }
        }
    }
}
