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
/// Nicht im Spielstand: Beendet der Host das Spiel waehrend der Kochzeit oder solange etwas wartet, ist es weg.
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

    /// <summary>Interaktion mit der belegten Kochstelle: Fertiges nehmen, sonst nur der Hinweis, dass schon gekocht wird.</summary>
    public void InteractCooking()
    {
        if (CookState == CookPhase.Cooking) _inventory.ShowLocal(Tr("HUD_COOK_BUSY"));
        else if (CookState != CookPhase.Ready) return;
        else if (NetSession.Instance.IsHost) TakeCooked(Multiplayer.GetUniqueId());
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.TakeCookedRequest);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void TakeCookedRequest()
    {
        if (NetSession.Instance.IsHost) TakeCooked(Multiplayer.GetRemoteSenderId());
    }

    // ------------------------------------------------------------------ Host

    /// <summary>Host: Kochanfrage. Zutaten gehen jetzt weg, das Ergebnis kommt nach der Kochzeit.</summary>
    private void StartCooking(long peer, CraftingDef recipe, CraftStation body)
    {
        if (!CanStartCooking(CookState))
        {
            _inventory.Tell(peer, "HUD_COOK_BUSY");
            return;
        }
        var at = body.GlobalPosition;
        var block = Check(GameData.Db, recipe, _inventory.Of(peer), _inventory.Capacity, _storage.Stock, _storage.Slots, _storage.InPullRange(at), false);
        if (block != Block.None || !_storage.TakeCombined(peer, recipe.Inputs, at))
        {
            _inventory.Tell(peer, block == Block.NoRoom ? "HUD_CRAFT_NO_ROOM" : "HUD_REPAIR_MISSING");
            return;
        }
        GD.Print($"[Kochen] Peer {peer} kocht {recipe.Id}: {Stockpile.Describe(recipe.Inputs)} -> {Stockpile.Describe(recipe.Outputs)}");
        _cookPeer = peer;
        _cookWaiting = 0;
        PublishCooking(CookPhase.Cooking, recipe.Id, recipe.TimeS);
        _inventory.Tell(peer, "HUD_COOK_STARTED");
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
    private void TakeCooked(long peer)
    {
        if (CookState != CookPhase.Ready || FindRecipe(CookRecipeId) is not { } recipe) return;
        if (CookBench?.Station is not { } body || !InReach(peer, body)) return;
        var id = recipe.Outputs.Keys.First();
        var got = _inventory.Give(peer, id, _cookWaiting);
        if (got <= 0)
        {
            _inventory.Tell(peer, "HUD_CRAFT_NO_ROOM");
            return;
        }
        _cookWaiting -= got;
        GD.Print($"[Kochen] Peer {peer} nimmt {id}={got} von der Kochstelle");
        PublishCooking(AfterDelivery(_cookWaiting), _cookWaiting > 0 ? recipe.Id : "", 0f);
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
