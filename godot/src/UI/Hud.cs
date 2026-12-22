using System.Collections.Generic;
using Godot;

namespace SmokeSpotters.UI;

/// <summary>
/// Ein Reiter im Inventar-Fenster. <see cref="Build"/> wird einmal gerufen und liefert den Inhalt (er erbt das
/// HUD-Thema: Schrift, Tafeln, Knoepfe, Balken); <see cref="Refresh"/> beim Oeffnen, beim Wechsel auf den Reiter
/// und wenn sich Rucksack, Werkzeuge, Auftraege oder Kasse aendern (sonst <see cref="Hud.RefreshTabs"/> rufen).
/// </summary>
public interface IHudTab
{
    /// <summary>Schluessel des Titels in <c>locale/strings_manual.csv</c>; dient auch als Kennung fuer <see cref="Hud.OpenTab"/>.</summary>
    string TitleKey { get; }
    Control Build();
    void Refresh();
}

/// <summary>
/// Zugang zum Spiel-HUD fuer andere Systeme: Reiter im Inventar-Fenster anmelden, das Fenster oeffnen und schliessen.
/// Das HUD selbst ist der Knoten <c>Hud</c> der Spielszene (<see cref="DebugHud"/>). Reiter, die vor dessen
/// <c>_Ready</c> angemeldet werden, warten hier und kommen hinter die eingebauten (Rucksack, Aufträge).
/// Anmeldungen gelten fuer die laufende Spielszene: nach einem Szenenwechsel meldet sich jeder Dienst neu an.
/// </summary>
public static class Hud
{
    private static readonly List<IHudTab> Pending = new();
    private static DebugHud? _active;

    /// <summary>Wahr, solange das Inventar-Fenster offen ist (Maus sichtbar, Spielereingabe aus).</summary>
    public static bool InventoryOpen => _active?.InventoryVisible == true;

    /// <summary>Reiter anmelden; ein Reiter mit demselben <see cref="IHudTab.TitleKey"/> wird ersetzt.</summary>
    public static void RegisterTab(IHudTab tab)
    {
        if (_active is { } hud) hud.AddTab(tab);
        else
        {
            Pending.RemoveAll(t => t.TitleKey == tab.TitleKey);
            Pending.Add(tab);
        }
    }

    /// <summary>Fenster oeffnen und den Reiter mit diesem Titel-Schluessel zeigen (unbekannt = zuletzt gezeigter).</summary>
    /// <summary>Titel-Schluessel des offenen Reiters (leer, wenn das Inventar zu ist).</summary>
    public static string ActiveTab => _active?.ActiveTabKey ?? "";

    public static void OpenTab(string titleKey) => _active?.OpenInventory(titleKey);

    public static void CloseInventory() => _active?.CloseInventory();

    /// <summary>Den sichtbaren Reiter neu fuellen (fuer Reiter, deren Daten sich ausserhalb der HUD-Ereignisse aendern).</summary>
    public static void RefreshTabs() => _active?.RefreshActiveTab();

    /// <summary>Ganzes HUD zeigen oder verstecken (Admin-Panel, saubere Bilder). Ohne Spielszene wahr.</summary>
    public static bool Shown
    {
        get => _active?.Visible ?? true;
        set
        {
            if (_active is not { } hud) return;
            if (!value) hud.CloseInventory();
            hud.Visible = value;
        }
    }

    /// <summary>Debug-Zeile unter der Uhr (Rolle, Build, fps, Position); normal aus.</summary>
    public static bool DebugLine
    {
        get => _active?.DebugLineVisible == true;
        set
        {
            if (_active is { } hud) hud.DebugLineVisible = value;
        }
    }

    /// <summary>Uebersetzung fuer Reiter, die keine Nodes sind.</summary>
    public static string T(string key) => TranslationServer.Translate(key);

    internal static IReadOnlyList<IHudTab> Attach(DebugHud hud)
    {
        _active = hud;
        var waiting = Pending.ToArray();
        Pending.Clear();
        return waiting;
    }

    internal static void Detach(DebugHud hud)
    {
        if (_active == hud) _active = null;
    }
}
