namespace SmokeSpotters.Player;

/// <summary>Alles, was der Spieler mit dem Blickstrahl und der Interaktionstaste bedienen kann (GDD Kap. 08).</summary>
public interface IInteractable
{
    /// <summary>Uebersetzter Name fuer den Hinweis neben dem Fadenkreuz.</summary>
    string PromptText { get; }
    /// <summary>Haltedauer in Sekunden, 0 = sofort.</summary>
    float HoldTimeS { get; }
    bool Available { get; }
    /// <summary>
    /// Schlagen statt Halten (Baum mit der Axt, Fels mit der Spitzhacke): Jeder Druck auf Interagieren oder die linke
    /// Maustaste loest <see cref="Interact"/> aus, gehalten im Takt <c>interact.hit_cooldown_s</c>. Standard: nein.
    /// </summary>
    bool Repeat => false;
    /// <summary>Loest die Aktion aus. Der Aufrufer ist immer der lokale Spieler; die Wirkung entscheidet der Host.</summary>
    void Interact();
}
