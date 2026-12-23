using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Photo;

/// <summary>Reine Regeln der Fotokamera und des gemeinsamen Albums (im Selbsttest geprueft). Werte: <c>tuning.json</c> → <c>photo</c>.</summary>
public static class PhotoRules
{
    public const string Mode = "photo_mode";

    /// <summary>Handgeraet, mit dem man fotografiert (<c>effects.photo_mode</c>).</summary>
    public static bool IsCamera(GameDb db, string id) =>
        db.ToolById.TryGetValue(id, out var def) && def.Hand && def.Effects?.ContainsKey(Mode) == true;

    /// <summary>Naechstes Bild im Rahmen: erst das neueste Foto, dann rueckwaerts bis zum aeltesten, danach wieder der alte Abzug (0).</summary>
    public static int Next(int shown, IReadOnlyList<int> album)
    {
        if (album.Count == 0) return 0;
        if (shown <= 0) return album[^1];
        var at = album.ToList().IndexOf(shown);
        return at < 0 ? album[^1] : at == 0 ? 0 : album[at - 1];
    }

    /// <summary>
    /// Platz fuer ein neues Foto: null = es passt noch eins hinein, sonst das aelteste, das nirgends haengt; -1 = alle haengen, voll.
    /// </summary>
    public static int? MakeRoom(IReadOnlyList<int> album, ISet<int> hung, int max)
    {
        if (album.Count < max) return null;
        foreach (var id in album)
            if (!hung.Contains(id)) return id;
        return -1;
    }

    /// <summary>Ausschnitt des Suchers im Bild: Hoehe = <paramref name="share"/> der Bildhoehe, Seitenverhaeltnis des Fotos, mittig.</summary>
    public static Rect2 Frame(Vector2 screen, float share, float aspect)
    {
        var h = Mathf.Min(screen.Y * share, screen.X * share / aspect);
        var size = new Vector2(h * aspect, h);
        return new Rect2((screen - size) / 2f, size);
    }

    /// <summary>Sichtfeld nach einem Dreh am Zoom, in den Grenzen <c>photo.fov_deg</c> [nah, weit].</summary>
    public static float Zoom(Tuning t, float fov, int steps)
    {
        var range = t.FArr("photo.fov_deg");
        return Mathf.Clamp(fov - steps * t.F("photo.zoom_step_deg"), range[0], range[1]);
    }
}
