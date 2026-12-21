using System.Collections.Generic;

namespace SmokeSpotters.Save;

/// <summary>Bestellungen und Abwurfkiste (OrderService) im Spielstand.</summary>
public sealed class OrdersSave
{
    /// <summary>Bezahlt, noch nicht geliefert (kommt beim naechsten Tageswechsel).</summary>
    public List<OrderSave> Pending { get; set; } = new();
    /// <summary>Werkzeuge in der ungeoeffneten Abwurfkiste.</summary>
    public List<OrderSave> DropTools { get; set; } = new();
    /// <summary>Material und Nahrung in der Abwurfkiste: Kennung -> Menge.</summary>
    public Dictionary<string, int> DropGoods { get; set; } = new();
}

public sealed class OrderSave
{
    /// <summary>Kennung aus equipment.json (tools oder consumables_catalog).</summary>
    public string Id { get; set; } = "";
    /// <summary>Spielername des Bestellers (leer = wer die Kiste oeffnet).</summary>
    public string Buyer { get; set; } = "";
}
