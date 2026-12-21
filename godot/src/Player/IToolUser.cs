namespace SmokeSpotters.Player;

/// <summary>
/// Etwas, das man mit einem Arbeitswerkzeug bedient (Baum mit der Axt, Reparatur mit dem Hammer). Wer es anschaut und
/// das Werkzeug besitzt, hat es von selbst in der Hand (<c>Items.ToolService</c>).
/// </summary>
public interface IToolUser
{
    /// <summary>Kennung des Werkzeugs, das der lokale Spieler hier in die Hand nimmt; null oder leer = keines.</summary>
    string? ToolId { get; }
}
