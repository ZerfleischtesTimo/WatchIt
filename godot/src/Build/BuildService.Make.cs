using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;

namespace SmokeSpotters.Build;

/// <summary>
/// Herstellen ohne Station (User-Entscheid 21.12.2026): Jedes Rezept aus <c>materials.crafting</c> ist im Baumenue sofort
/// herstellbar, ohne Ladebalken. Fehlendes Material sieht man vorher (rot); der Host prueft trotzdem noch einmal.
/// Zutaten erst aus dem Rucksack, dann aus dem Lager (wenn der Spieler in <c>build.storage_pull_radius_m</c> steht);
/// Material geht in den Rucksack, sonst ins Lager, Werkzeuge direkt an den Hersteller. Das Feld <c>station</c> der Rezepte
/// zaehlt nicht mehr. Gekocht wird weiter am Lagerfeuer (<c>CraftService.Cooking.cs</c>).
/// </summary>
public partial class BuildService
{
    /// <summary>Rezept aus <c>materials.crafting</c> (Kochrezepte gehoeren der Kochstelle).</summary>
    public static CraftingDef? FindRecipe(GameDb db, string id) => db.Materials.Crafting.FirstOrDefault(r => r.Id == id);

    /// <summary>Warum der lokale Spieler ein Rezept jetzt nicht herstellen kann (Material fehlt, kein Platz, Werkzeug schon vorhanden).</summary>
    public CraftService.Block LocalMakeBlock(CraftingDef recipe)
    {
        var storage = Stockpile.Current;
        var pull = storage is not null && LocalPlayer is { } me && storage.InPullRange(me.GlobalPosition);
        var owned = recipe.Tool is { } tool && ToolService.Current?.Local.Contains(tool) == true;
        return CraftService.Check(GameData.Db, recipe, _inventory.Local, _inventory.Capacity,
            storage?.Stock ?? new System.Collections.Generic.Dictionary<string, int>(), storage?.Slots ?? 0, pull, owned);
    }

    /// <summary>Lokaler Spieler will ein Rezept herstellen (Klick im Baumenue): sofort, ohne Haltezeit.</summary>
    public void RequestMake(string recipe)
    {
        if (NetSession.Instance.IsHost) Make(Multiplayer.GetUniqueId(), recipe);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.MakeRequest, recipe);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void MakeRequest(string recipe)
    {
        if (NetSession.Instance.IsHost) Make(Multiplayer.GetRemoteSenderId(), recipe);
    }

    private void Make(long peer, string recipeId)
    {
        if (FindRecipe(GameData.Db, recipeId) is not { } recipe || PlayerOf(peer) is not { } player || Stockpile.Current is not { } storage) return;
        var at = player.GlobalPosition;
        var pull = storage.InPullRange(at);
        var owned = recipe.Tool is { } wanted && ToolService.Current?.Owns(peer, wanted) != false; // ohne Werkzeugdienst kein Werkzeug
        var block = CraftService.Check(GameData.Db, recipe, _inventory.Of(peer), _inventory.Capacity, storage.Stock, storage.Slots, pull, owned);
        if (block != CraftService.Block.None || !storage.TakeCombined(peer, recipe.Inputs, at))
        {
            _inventory.Tell(peer, block switch
            {
                CraftService.Block.Owned => CraftService.BlockKey(block), CraftService.Block.NoRoom => "HUD_CRAFT_NO_ROOM", _ => "HUD_REPAIR_MISSING",
            });
            return;
        }
        if (recipe.Tool is { } tool)
        {
            // Der Werkzeugdienst meldet dem Hersteller selbst «Neues Werkzeug».
            ToolService.Current?.Grant(peer, tool);
            GD.Print($"[Bau] Peer {peer} stellt her {recipe.Id}: {Stockpile.Describe(recipe.Inputs)} -> {tool}");
            Crafted?.Invoke(recipe.Id);
            return;
        }
        var stored = 0;
        foreach (var (id, count) in recipe.Outputs)
        {
            var rest = count - _inventory.Give(peer, id, count);
            if (rest > 0) stored += storage.Give(id, rest);
        }
        if (stored > 0) _inventory.Tell(peer, "HUD_CRAFT_TO_STORAGE");
        GD.Print($"[Bau] Peer {peer} stellt her {recipe.Id}: {Stockpile.Describe(recipe.Inputs)} -> {Stockpile.Describe(recipe.Outputs)}" +
                 (stored > 0 ? $" ({stored} ins Lager)" : ""));
        Crafted?.Invoke(recipe.Id);
    }
}
