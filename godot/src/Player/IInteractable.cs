namespace SmokeSpotters.Player;

/// <summary>Alles, was der Spieler mit dem Blickstrahl und der Interaktionstaste bedienen kann (GDD Kap. 08).</summary>
public interface IInteractable
{
    /// <summary>Uebersetzter Name fuer den Hinweis neben dem Fadenkreuz.</summary>
    string PromptText { get; }
    /// <summary>Haltedauer in Sekunden, 0 = sofort.</summary>
    float HoldTimeS { get; }
    bool Available { get; }
    /// <summary>Loest die Aktion aus. Der Aufrufer ist immer der lokale Spieler; die Wirkung entscheidet der Host.</summary>
    void Interact();
}
