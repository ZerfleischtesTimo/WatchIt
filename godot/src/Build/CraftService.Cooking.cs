using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;

namespace SmokeSpotters.Build;

/// <summary>
/// Kochzeit an der Kochstelle (<c>tuning.cook.time_s</c>, je Rezept <see cref="CraftingDef.TimeS"/>). Host-autoritativ:
/// Die Anfrage laeuft wie jedes Rezept ueber <c>CraftRequest</c>; der Host prueft, zieht die Zutaten ab, loggt
/// <c>[Kochen] Peer N kocht …</c> und laesst die Zeit laufen (Echtsekunden). Erst danach kommt das Ergebnis in den Rucksack
/// des Kochs (<c>[Kochen] Peer N fertig: &lt;rezept&gt;</c>). Solange gekocht wird oder etwas Fertiges wartet, nimmt die Kochstelle
/// keine zweite Anfrage an. Der Zustand geht an alle und an Nachzuegler; die Station zeigt ihn beim Anschauen.
/// <b>Nichts verfaellt stillschweigend:</b> Ist der Koch beim Abschluss nicht mehr im Spiel oder sein Rucksack voll, bleibt
/// das Ergebnis an der Kochstelle (<see cref="CookPhase.Ready"/>), bis es irgendein Spieler dort nimmt.
/// <b>Spielstand</b> (<see cref="Save.StorageSave.Cooking"/>): Was kocht oder wartet, wird gespeichert. Beim Laden gilt ein Gericht,
/// das noch kochte, als fertig und wartet an der Kochstelle (der Koch hat dann evtl. eine andere Peer-ID); jeder kann es nehmen.
/// Test (nur Debug, nur Host): <c>--cook-ready=&lt;rezept|nahrung&gt;[:stueck]</c> laesst ein Gericht warten,
/// <c>--cook-busy=&lt;rezept|nahrung&gt;[:sekunden]</c> laesst eines ohne Koch kochen.
/// <para><b>Holzofen</b> (gesetztes Moebel mit <see cref="FurnitureUse.Cook"/>, z. B. <c>stove_wood</c>): ein weiterer Zugang zur selben
/// Kochstelle. Liste, Rezepte, Kochzeit und Zustand sind dieselben wie am Lagerfeuer; es gibt <b>einen</b> Kochvorgang fuer die Gruppe,
/// egal wo er gestartet wurde, und was fertig wartet, laesst sich an jedem Zugang nehmen. Darum braucht der Ofen keinen eigenen Zustand
/// in Netz und Spielstand, und nichts geht verloren, wenn man ihn abbaut oder in den Turm traegt. Anfragen tragen die Kennung des Ofens
/// (<c>site</c>, 0 = Lagerfeuer); der Host prueft dort die Reichweite (<see cref="BuildService.CanUse"/>). Log: zusaetzlich
/// <c>[Kochen] Peer N steht am Ofen &lt;id&gt; (Teil &lt;uid&gt;)</c>. Das Lagerfeuer lodert nur auf, wenn dort gekocht wird.</para>
/// </summary>
public partial class CraftService
{
    /// <summary>Zustand der Kochstelle.</summary>
    public enum CookPhase { Idle, Cooking, Ready }

    /// <summary>Zustand der Kochstelle, wie ihn der Host zuletzt gemeldet hat.</summary>
    public CookPhase CookState { get; private set; } = CookPhase.Idle;
    /// <summary>Rezept, das kocht oder fertig wartet (leer = keines).</summary>
    public string CookRecipeId { get; private set; } = "";
    /// <summary>Restliche Kochzeit in Sekunden (Clients zaehlen zwischen den Meldungen selbst herunter).</summary>
    public float CookLeftS { get; private set; }

    // nur Host: wer kocht und wie viele Stueck des Ergebnisses noch an der Kochstelle warten
    private long _cookPeer;
    private int _cookWaiting;

    // ------------------------------------------------------------------ Reine Regeln (im Selbsttest geprueft)

    /// <summary>Eine neue Kochanfrage geht nur, wenn nichts kocht und nichts Fertiges wartet.</summary>
    public static bool CanStartCooking(CookPhase phase) => phase == CookPhase.Idle;

    /// <summary>Restzeit nach <paramref name="dt"/> Sekunden, nie unter 0. Bei 0 ist das Gericht fertig.</summary>
    public static float CookTick(float left, float dt) => Mathf.Max(0f, left - Mathf.Max(dt, 0f));

    /// <summary>Fortschritt 0..1 (ohne Dauer sofort 1).</summary>
    public static float CookProgress(float left, float total) => total > 0f ? Mathf.Clamp(1f - left / total, 0f, 1f) : 1f;

    /// <summary>Anzeige der Restzeit in ganzen Sekunden, aufgerundet (nie «0 s», solange es noch kocht).</summary>
    public static int CookSecondsLeft(float left) => Mathf.Max(0, Mathf.CeilToInt(left));

    /// <summary>Zustand nach dem Abschluss oder dem Nehmen: Was nicht in einen Rucksack ging, wartet an der Kochstelle.</summary>
    public static CookPhase AfterDelivery(int waiting) => waiting > 0 ? CookPhase.Ready : CookPhase.Idle;

    /// <summary>Speicherform der Kochstelle. Frei = leer; kochend = das ganze Ergebnis des Rezepts steht noch aus; wartend = der Rest.</summary>
    public static Save.CookSave CookToSave(CookPhase phase, CraftingDef? recipe, int waiting, float left)
    {
        if (recipe is null || phase == CookPhase.Idle) return new Save.CookSave();
        if (phase == CookPhase.Cooking)
            return new Save.CookSave { Recipe = recipe.Id, Waiting = recipe.Outputs.Values.FirstOrDefault(), LeftS = Mathf.Max(left, 0f) };
        return waiting > 0 ? new Save.CookSave { Recipe = recipe.Id, Waiting = waiting } : new Save.CookSave();
    }

    /// <summary>
    /// Zustand nach dem Laden: Was kochte oder wartete, wartet fertig an der Kochstelle (<see cref="CookPhase.Ready"/>, die Restzeit
    /// verfaellt). Fehlt der Block (alter Stand), ist das Rezept unbekannt oder nichts uebrig, ist die Kochstelle frei.
    /// </summary>
    public static (CookPhase Phase, string Recipe, int Waiting) CookFromSave(Save.CookSave? save, IReadOnlyList<CraftingDef> recipes) =>
        save is { Recipe.Length: > 0, Waiting: > 0 } && recipes.Any(r => r.Id == save.Recipe)
            ? (CookPhase.Ready, save.Recipe, save.Waiting)
            : (CookPhase.Idle, "", 0);

    /// <summary>Kochrezept zu einer Angabe aus dem Test: Rezept-Id, Nahrung des Rezepts (<see cref="CookId"/>) oder das Ergebnis.</summary>
    public static CraftingDef? FindCookRecipe(IReadOnlyList<CraftingDef> recipes, string key) =>
        recipes.FirstOrDefault(r => r.Id == key) ?? recipes.FirstOrDefault(r => r.Id == CookId(key)) ?? recipes.FirstOrDefault(r => r.Outputs.ContainsKey(key));

    /// <summary>Testangabe <c>name[:zahl]</c> zerlegen; ohne oder mit unlesbarer Zahl gilt <paramref name="fallback"/>.</summary>
    public static (string Key, float Number) ParseCookArg(string arg, float fallback)
    {
        var parts = arg.Split(':', 2, System.StringSplitOptions.TrimEntries);
        return (parts[0], parts.Length > 1 && float.TryParse(parts[1], System.Globalization.NumberStyles.Float,
            System.Globalization.CultureInfo.InvariantCulture, out var n) ? n : fallback);
    }

    // ------------------------------------------------------------------ Anzeige und Bedienung (lokaler Spieler)

    private Bench? CookBench => _benches.FirstOrDefault(b => b.Always);

    /// <summary>Hinweis der Kochstelle, solange sie belegt ist (leer = frei, dann gilt «Kochen»).</summary>
    public string CookPrompt()
    {
        if (CookState == CookPhase.Idle || FindRecipe(CookRecipeId) is not { } recipe) return "";
        var name = Tr(Inventory.Info(GameData.Db, recipe.Outputs.Keys.First()).NameKey);
        return CookState == CookPhase.Cooking
            ? string.Format(Tr("COOK_PROGRESS"), name, CookSecondsLeft(CookLeftS))
            : string.Format(Tr("COOK_TAKE"), name);
    }

    /// <summary>
    /// Interaktion mit der belegten Kochstelle: Fertiges nehmen, sonst nur der Hinweis, dass schon gekocht wird.
    /// <paramref name="site"/> = gesetzter Ofen, an dem der Spieler steht (0 = Lagerfeuer).
    /// </summary>
    public void InteractCooking(int site = 0)
    {
        if (CookState == CookPhase.Cooking) _inventory.ShowLocal(Tr("HUD_COOK_BUSY"));
        else if (CookState != CookPhase.Ready) return;
        else if (NetSession.Instance.IsHost) TakeCooked(Multiplayer.GetUniqueId(), site);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.TakeCookedRequest, site);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void TakeCookedRequest(int site)
    {
        if (NetSession.Instance.IsHost) TakeCooked(Multiplayer.GetRemoteSenderId(), site);
    }

    /// <summary>Dev (<c>--hud-menu=cook</c>, Bilder): die Kochliste am Lagerfeuer oeffnen, egal wo man steht.</summary>
    public void DevOpenCookMenu()
    {
        if (CookBench is { } bench) OpenMenu(bench.Index);
    }

    /// <summary>Liste der Kochstelle an einem gesetzten Ofen oeffnen (dieselbe Liste wie am Lagerfeuer).</summary>
    public void OpenCookMenu(int site)
    {
        if (CookBench is not { } bench || BuildService.Current?.NodeOf(site) is not { Function: FurnitureUse.Cook } stove) return;
        OpenMenuAt(bench, stove.Data.Id, site);
    }

    /// <summary>Ort eines Zugangs zur Kochstelle: der gesetzte Ofen (<paramref name="site"/>), sonst das Lagerfeuer. Null = gibt es nicht (mehr).</summary>
    private Vector3? CookSiteAt(int site) =>
        site != 0 ? BuildService.Current?.NodeOf(site) is { Function: FurnitureUse.Cook } stove ? stove.GlobalPosition : null
        : CookBench?.Station?.GlobalPosition;

    /// <summary>Host: Steht der Spieler an diesem Zugang zur Kochstelle? Zu weit weg = Meldung an ihn.</summary>
    private bool AtCookSite(long peer, int site) =>
        site != 0 ? BuildService.Current?.CanUse(peer, site, FurnitureUse.Cook) == true
        : CookBench?.Station is { } body && InReach(peer, body);

    // ------------------------------------------------------------------ Host

    /// <summary>Host: Kochanfrage. Zutaten gehen jetzt weg, das Ergebnis kommt nach der Kochzeit.</summary>
    private void StartCooking(long peer, CraftingDef recipe, Vector3 at, int site)
    {
        if (!CanStartCooking(CookState))
        {
            _inventory.Tell(peer, "HUD_COOK_BUSY");
            return;
        }
        var block = Check(GameData.Db, recipe, _inventory.Of(peer), _inventory.Capacity, _storage.Stock, _storage.Slots, _storage.InPullRange(at), false);
        if (block != Block.None || !_storage.TakeCombined(peer, recipe.Inputs, at))
        {
            _inventory.Tell(peer, block == Block.NoRoom ? "HUD_CRAFT_NO_ROOM" : "HUD_REPAIR_MISSING");
            return;
        }
        if (site != 0) GD.Print($"[Kochen] Peer {peer} steht am Ofen {BuildService.Current?.NodeOf(site)?.Data.Id} (Teil {site})");
        GD.Print($"[Kochen] Peer {peer} kocht {recipe.Id}: {Stockpile.Describe(recipe.Inputs)} -> {Stockpile.Describe(recipe.Outputs)}");
        _cookPeer = peer;
        _cookWaiting = 0;
        PublishCooking(CookPhase.Cooking, recipe.Id, recipe.TimeS);
        _inventory.Tell(peer, "HUD_COOK_STARTED");
        if (site != 0) return; // das Lagerfeuer lodert nur, wenn dort gekocht wird
        Cooked();
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Cooked);
    }

    /// <summary>Jeder: Restzeit herunterzaehlen (Anzeige). Host: bei 0 das Ergebnis ausgeben.</summary>
    private void TickCooking(float dt)
    {
        if (CookState != CookPhase.Cooking) return;
        CookLeftS = CookTick(CookLeftS, dt);
        if (CookLeftS > 0f || !NetSession.Instance.IsHost) return;
        if (FindRecipe(CookRecipeId) is not { } recipe)
        {
            PublishCooking(CookPhase.Idle, "", 0f);
            return;
        }
        var (id, count) = recipe.Outputs.First();
        var present = NetSession.Instance.Players.ContainsKey(_cookPeer);
        _cookWaiting = count - (present ? _inventory.Give(_cookPeer, id, count) : 0);
        GD.Print($"[Kochen] Peer {_cookPeer} fertig: {recipe.Id}" + (_cookWaiting > 0 ? $" ({_cookWaiting} wartet an der Kochstelle)" : ""));
        if (present) _inventory.Tell(_cookPeer, _cookWaiting > 0 ? "HUD_COOK_WAITING" : "HUD_COOK_DONE");
        PublishCooking(AfterDelivery(_cookWaiting), _cookWaiting > 0 ? recipe.Id : "", 0f);
        Crafted?.Invoke(recipe.Id);
    }

    /// <summary>Host: Ein Spieler nimmt, was fertig an der Kochstelle wartet (so viel in seinen Rucksack passt).</summary>
    private void TakeCooked(long peer, int site)
    {
        if (CookState != CookPhase.Ready || FindRecipe(CookRecipeId) is not { } recipe) return;
        if (!AtCookSite(peer, site)) return;
        var id = recipe.Outputs.Keys.First();
        var got = _inventory.Give(peer, id, _cookWaiting);
        if (got <= 0)
        {
            _inventory.Tell(peer, "HUD_CRAFT_NO_ROOM");
            return;
        }
        _cookWaiting -= got;
        GD.Print($"[Kochen] Peer {peer} nimmt {id}={got} von der Kochstelle" + (site != 0 ? $" (Ofen, Teil {site})" : ""));
        PublishCooking(AfterDelivery(_cookWaiting), _cookWaiting > 0 ? recipe.Id : "", 0f);
    }

    // ------------------------------------------------------------------ Stand

    /// <summary>Host: Zustand der Kochstelle fuer den Spielstand.</summary>
    public Save.CookSave SnapshotCooking() => CookToSave(CookState, FindRecipe(CookRecipeId), _cookWaiting, CookLeftS);

    /// <summary>Host: Stand setzen (Spielstand laden). Geht ueber <see cref="PublishCooking"/> an alle; Nachzuegler bekommen ihn in <see cref="SendCooking"/>.</summary>
    public void RestoreCooking(Save.CookSave? save)
    {
        if (!NetSession.Instance.IsHost) return;
        var (phase, recipe, waiting) = CookFromSave(save, CookBench?.Recipes ?? new List<CraftingDef>());
        if (phase == CookPhase.Idle && CookState == CookPhase.Idle) return;
        _cookPeer = 0;
        _cookWaiting = waiting;
        PublishCooking(phase, recipe, 0f);
        GD.Print(phase == CookPhase.Ready
            ? $"[Kochen] Stand gesetzt: {recipe} wartet an der Kochstelle ({waiting})" + (save is { LeftS: > 0f } ? ", kochte beim Speichern noch" : "")
            : "[Kochen] Stand gesetzt: Kochstelle frei");
    }

    /// <summary>Host, nur Debug: <c>--cook-ready=&lt;rezept|nahrung&gt;[:stueck]</c> und <c>--cook-busy=&lt;rezept|nahrung&gt;[:sekunden]</c> geben den Zustand vor.</summary>
    private void ApplyCookArgs()
    {
        var recipes = CookBench?.Recipes ?? new List<CraftingDef>();
        foreach (var name in new[] { "cook-ready", "cook-busy" })
        {
            if (!CmdArgs.Has(name)) continue;
            var (key, number) = ParseCookArg(CmdArgs.Get(name), -1f);
            if (FindCookRecipe(recipes, key) is not { } recipe)
            {
                GD.PushWarning($"[Kochen] --{name}: kein Kochrezept fuer '{key}'");
                continue;
            }
            _cookPeer = 0;
            if (name == "cook-ready")
            {
                _cookWaiting = number >= 1f ? (int)number : recipe.Outputs.Values.First();
                PublishCooking(CookPhase.Ready, recipe.Id, 0f);
                GD.Print($"[Kochen] Stand gesetzt: {recipe.Id} wartet an der Kochstelle ({_cookWaiting})");
            }
            else
            {
                _cookWaiting = 0;
                PublishCooking(CookPhase.Cooking, recipe.Id, number > 0f ? number : recipe.TimeS);
                GD.Print($"[Kochen] Stand gesetzt: {recipe.Id} kocht noch {CookLeftS:0.#} s");
            }
            return;
        }
    }

    private void PublishCooking(CookPhase phase, string recipe, float left)
    {
        ApplyCooking((int)phase, recipe, left);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.ApplyCooking, (int)phase, recipe, left);
    }

    /// <summary>Host: Wer spaeter beitritt, erfaehrt den Zustand der Kochstelle.</summary>
    private void SendCooking(long peer)
    {
        if (CookState != CookPhase.Idle) RpcId(peer, MethodName.ApplyCooking, (int)CookState, CookRecipeId, CookLeftS);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyCooking(int phase, string recipe, float left)
    {
        CookState = (CookPhase)Mathf.Clamp(phase, (int)CookPhase.Idle, (int)CookPhase.Ready);
        CookRecipeId = recipe;
        CookLeftS = Mathf.Max(left, 0f);
        // Solange die Kochstelle belegt ist, gibt es dort nichts auszuwaehlen.
        if (CookState != CookPhase.Idle && _menu is { Always: true }) CloseMenu();
        else Changed?.Invoke();
    }
}
