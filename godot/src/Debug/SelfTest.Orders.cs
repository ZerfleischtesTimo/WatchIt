using System.Collections.Generic;
using System.Linq;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer Bestellen und Lieferung (<see cref="OrderService"/>): Tuning-Pfade, Katalogregeln, Kiste, Texte, Modelle, Spielstand.</summary>
public partial class SelfTest
{
    private void TestOrders()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        foreach (var path in new[] { "orders.max_pending" })
            Check(t.Has(path) && t.I(path) > 0, $"tuning '{path}' vorhanden und positiv");
        Check(t.Has("orders.preview_ranks") && t.I("orders.preview_ranks") >= 0, "tuning 'orders.preview_ranks' vorhanden");
        foreach (var path in new[] { "orders.board_yaw_deg", "orders.drop_yaw_deg", "orders.menu_radius_m", "orders.drop_hold_time_s" })
            Check(t.Has(path) && t.F(path) is var _, $"tuning '{path}' vorhanden");
        foreach (var path in new[] { "orders.board_size_m", "orders.board_color", "orders.drop_size_m", "orders.drop_color" })
            Check(t.Has(path) && t.FArr(path).Length == 3, $"tuning '{path}' hat 3 Werte");
        foreach (var path in new[] { "orders.board_model", "orders.drop_model" })
            Check(t.Has(path) && ModelLib.Exists(t.S(path)), $"Modell aus '{path}' vorhanden");
        Check(t.F("orders.drop_hold_time_s") > 0f && t.F("orders.menu_radius_m") > t.F("interact.range_m"),
            "Haltezeit positiv, die Liste bleibt in Reichweite des Bretts offen");

        // Lage: Brett und Abwurfstelle je in einem freigehaltenen Kreis, nicht ineinander und nicht auf Lager, Bett, Funk, Feuer
        float[] board = t.FArr("orders.board_position_xz"), drop = t.FArr("orders.drop_position_xz");
        var clearings = Enumerable.Range(0, t.Count("scatter.clearings")).Select(i => t.FArr($"scatter.clearings.{i}")).ToArray();
        Check(board.Length == 2 && drop.Length == 2 && Scatter.InClearing(clearings, board[0], board[1]) && Scatter.InClearing(clearings, drop[0], drop[1]),
            "Brett und Abwurfstelle liegen in freigehaltenen Kreisen");
        var spots = new[] { board, drop }.Concat(new[] { "storage.position_xz", "sleep.start_cot_position_xz", "report.field_radio_position_xz", "camp.fire_position_xz" }
            .Select(t.FArr)).ToArray();
        var apart = true;
        for (var i = 0; i < 2; i++)
            for (var k = i + 1; k < spots.Length; k++)
                apart &= new Godot.Vector2(spots[i][0] - spots[k][0], spots[i][1] - spots[k][1]).Length() > 2f;
        Check(apart, "Brett und Abwurfstelle stehen frei (mehr als 2 m zu den anderen festen Dingen)");

        // Katalog: tragbare Werkzeuge mit Preis und Verbrauchsgueter mit bekanntem Inhalt
        var catalog = OrderService.Catalog(db);
        var camera = OrderService.Find(catalog, "camera_photo");
        var parts = OrderService.Find(catalog, "scrap_bundle");
        Check(camera is { IsTool: true, MinRank: 0 } && camera.Price == db.ToolById["camera_photo"].Price, "Fotokamera steht mit ihrem Preis im Katalog");
        Check(OrderService.Find(catalog, "axe") is null, "Die Axt kommt aus einem Auftrag, sie steht nicht im Katalog");
        Check(parts is { IsTool: false } && parts.Gives.GetValueOrDefault("scrap") > 0, "Altmetallbuendel liefert Altmetall");
        Check(OrderService.Find(catalog, "hammer") is null && OrderService.Find(catalog, ToolService.Hands) is null,
            "Werkzeuge ohne Preis stehen nicht im Katalog");
        foreach (var id in new[] { "saw_bow", "rod", "paint_roller" })
            Check(OrderService.Find(catalog, id) is { IsTool: true }, $"Werkzeug '{id}' ist bestellbar");
        Check(OrderService.Find(catalog, "spotting_scope") is null, "Fest Aufgestelltes steht nicht im Katalog");
        Check(OrderService.Find(catalog, "pattern_book_1") is { IsTool: false, Once: true, Unlocks.Count: > 0, Gives.Count: 0 }, "Musterbuch steht im Katalog und schaltet Teile frei");
        Check(OrderService.Find(catalog, "palette_pack_1") is { IsTool: false, Once: true, Unlocks.Count: 0 }, "Farbmuster stehen im Katalog");
        Check(catalog.Select(e => e.Id).Distinct().Count() == catalog.Count, "Kennungen im Katalog sind eindeutig");
        foreach (var entry in catalog)
        {
            var key = $"EQUIPMENT_{entry.Id}".ToUpperInvariant();
            Check(entry.Price > 0 && entry.MinRank >= 0, $"Katalog '{entry.Id}': Preis positiv, Rang gesetzt");
            Check(Tr(key) != key, $"Katalog '{entry.Id}': Name uebersetzt");
            if (entry.IsTool) Check(ModelLib.Exists(ToolService.ModelName(entry.Id)), $"Katalog '{entry.Id}': Werkzeug-Modell vorhanden");
            else Check(entry.Gives.All(kv => kv.Value > 0 && Inventory.IsKnown(db, kv.Key)), $"Katalog '{entry.Id}': Inhalt bekannt");
        }
        Check(catalog.Any(e => e.MinRank == 0 && e.Price <= t.I("economy.credits_start")), "Am ersten Tag ist etwas bezahlbar");

        // Regeln als reine Funktionen: Preis, Rang, schon vorhanden, schon bestellt, Warteliste voll
        if (camera is not null && parts is not null)
        {
            var max = t.I("orders.max_pending");
            Check(OrderService.Check(camera, 0, camera.Price, false, false, 0, max) == OrderService.Block.None, "Genau genug Gutschriften reichen");
            Check(OrderService.Check(camera, 0, camera.Price - 1, false, false, 0, max) == OrderService.Block.Credits, "Eine Gutschrift zu wenig: zu teuer");
            Check(OrderService.Check(camera, 0, 999, true, false, 0, max) == OrderService.Block.Owned, "Werkzeug im Besitz: gesperrt");
            Check(OrderService.Check(camera, 0, 999, false, true, 0, max) == OrderService.Block.Ordered, "Werkzeug schon bestellt: gesperrt");
            Check(OrderService.Check(parts, 0, 999, true, true, 0, max) == OrderService.Block.None, "Verbrauchsgueter kann man mehrfach bestellen");
            Check(OrderService.Check(parts, 0, 999, false, false, max, max) == OrderService.Block.Full, "Volle Warteliste sperrt");
            var ranked = camera with { MinRank = 2 };
            Check(OrderService.Check(ranked, 1, 999, false, false, 0, max) == OrderService.Block.Rank && OrderService.Check(ranked, 2, 999, false, false, 0, max) == OrderService.Block.None,
                "Rang schaltet frei");
            Check(OrderService.Listed(ranked, 1, 1) && !OrderService.Listed(ranked, 0, 1) && OrderService.Listed(camera, 0, 0), "Die Liste zeigt nur die naechsten Raenge");

            // Kiste: Werkzeuge einzeln mit Besteller, Verbrauchsgueter als Material; Unbekanntes faellt weg
            var tools = new List<OrderService.Order>();
            var goods = new Dictionary<string, int>();
            OrderService.Unpack(catalog, new[] { new OrderService.Order("camera_photo", "Abe"), new OrderService.Order("scrap_bundle", "Abe"), new OrderService.Order("scrap_bundle", ""), new OrderService.Order("gibt_es_nicht", "") }, tools, goods);
            Check(tools.Count == 1 && tools[0] == new OrderService.Order("camera_photo", "Abe"), "Werkzeug liegt mit Besteller in der Kiste");
            Check(goods.Count == 1 && goods["scrap"] == 2 * parts.Gives["scrap"], "Zwei Buendel liegen als Altmetall in der Kiste");
            Check(OrderService.Describe(new[] { new OrderService.Order("rod", "") }, tools, goods) == $"rod/camera_photo,scrap={goods["scrap"]}", "Testausgabe wartend/geliefert");
            Check(OrderService.Describe(System.Array.Empty<OrderService.Order>(), new List<OrderService.Order>(), new Dictionary<string, int>()) == "-/-", "Leere Testausgabe ist -/-");
        }
        Check(OrderService.ParseIds("axe, scrap_bundle,,").SequenceEqual(new[] { "axe", "scrap_bundle" }), "Startargument-Liste wird gelesen");

        foreach (var block in new[] { OrderService.Block.Rank, OrderService.Block.Credits, OrderService.Block.Owned, OrderService.Block.Ordered, OrderService.Block.Full })
            Check(Tr(OrderService.BlockKey(block)) != OrderService.BlockKey(block), $"Text fuer Sperrgrund {block} vorhanden");
        foreach (var key in new[]
                 {
                     "ORDER_BOARD_PROMPT", "ORDER_DROP_PROMPT", "ORDER_TITLE", "ORDER_ROW", "ORDER_ROW_LOCKED", "ORDER_BLOCK_RANK", "ORDER_HINT",
                     "HUD_ORDER_PLACED", "HUD_ORDERED", "HUD_DELIVERY_WAITING", "HUD_DELIVERY_ARRIVED", "HUD_DROP_OPENED", "HUD_DROP_REST", "HUD_DROP_REFUND", "HUD_TOO_FAR",
                 })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        var save = new Save.SaveData
        {
            Orders = new Save.OrdersSave
            {
                Pending = { new Save.OrderSave { Id = "axe", Buyer = "Abe" } }, DropTools = { new Save.OrderSave { Id = "rod", Buyer = "" } },
                DropGoods = { ["scrap"] = 12 },
            },
        };
        var back = Save.SaveService.RoundTrip(save);
        Check(back is { Orders: { Pending: [{ Id: "axe", Buyer: "Abe" }], DropTools: [{ Id: "rod" }] } } && back.Orders.DropGoods.GetValueOrDefault("scrap") == 12,
            "Warteliste und Abwurfkiste bleiben im Spielstand erhalten");
        Check(Save.SaveService.RoundTrip(new Save.SaveData()) is { Orders: { Pending.Count: 0, DropTools.Count: 0, DropGoods.Count: 0 } }, "Stand ohne Bestellungen ist leer");
    }
}
