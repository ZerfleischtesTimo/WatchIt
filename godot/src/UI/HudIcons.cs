using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Icons fuer Gegenstaende und Werkzeuge. Liegt <c>res://assets/icons/&lt;id&gt;.png</c> vor, wird die Datei gezeigt;
/// sonst ein gezeichneter Platzhalter: abgerundetes Feld in einer Farbe, die fest aus der Kennung folgt, mit den
/// ersten zwei Buchstaben des Namens. So bleibt jedes Ding wiedererkennbar, bis es richtige Icons gibt.
/// </summary>
public static class HudIcons
{
    public const string IconDir = "res://assets/icons/";
    private const uint FnvOffset = 2166136261, FnvPrime = 16777619;
    private const int HueSteps = 360;

    public static string PathOf(string id) => $"{IconDir}{id}.png";

    /// <summary>Icon als Control in der gewuenschten Kantenlaenge; <paramref name="name"/> liefert die Buchstaben des Platzhalters.</summary>
    public static Control For(string id, string? name = null, int? px = null)
    {
        var size = px ?? HudTheme.SlotPx - HudTheme.IconPad * 2;
        var min = new Vector2(size, size);
        var path = PathOf(id);
        if (ResourceLoader.Exists(path) && Res.Load<Texture2D>(path) is { } texture)
            return new TextureRect
            {
                Texture = texture, ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered,
                CustomMinimumSize = min, MouseFilter = Control.MouseFilterEnum.Ignore,
            };

        var field = new PanelContainer { CustomMinimumSize = min, MouseFilter = Control.MouseFilterEnum.Ignore };
        var color = ColorFor(id, HudTheme.IconSaturation, HudTheme.IconValue);
        var box = HudTheme.Flat(color, Mathf.Max(HudTheme.Corner, size / 5));
        box.BorderColor = color.Lightened(0.25f);
        box.SetBorderWidthAll(HudTheme.Border);
        field.AddThemeStyleboxOverride("panel", box);
        var letters = HudTheme.MakeLabel(field, Mathf.Max(8, Mathf.RoundToInt(size * HudTheme.IconFontScale)), HudTheme.Ink);
        letters.Text = Initials(name ?? NameOf(GameData.Db, id));
        letters.VerticalAlignment = VerticalAlignment.Center;
        letters.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        return field;
    }

    /// <summary>Icon-Datei als Textur (fuer Knoepfe mit Bild); null, wenn es keine gibt.</summary>
    public static Texture2D? TextureOf(string id) =>
        ResourceLoader.Exists(PathOf(id)) ? Res.Load<Texture2D>(PathOf(id)) : null;

    /// <summary>Uebersetzter Name eines Werkzeugs, Materials oder einer Nahrung; Unbekanntes behaelt die Kennung.</summary>
    public static string NameOf(GameDb db, string id)
    {
        if (db.ToolById.ContainsKey(id)) return TranslationServer.Translate($"EQUIPMENT_{id}".ToUpperInvariant());
        return Inventory.IsKnown(db, id) ? TranslationServer.Translate(Inventory.Info(db, id).NameKey) : id;
    }

    /// <summary>Zwei Buchstaben fuer den Platzhalter: «Taschenlampe» → «Ta», «Holz» → «Ho»; ohne Buchstaben «?».</summary>
    public static string Initials(string name)
    {
        var letters = name.Where(char.IsLetterOrDigit).Take(2).ToArray();
        if (letters.Length == 0) return "?";
        return char.ToUpperInvariant(letters[0]) + (letters.Length > 1 ? char.ToLowerInvariant(letters[1]).ToString() : "");
    }

    /// <summary>Farbton 0..1, fest aus der Kennung (FNV-1a; <c>string.GetHashCode</c> wechselt je Programmstart).</summary>
    public static float HueFor(string id)
    {
        var hash = FnvOffset;
        foreach (var c in id) hash = (hash ^ c) * FnvPrime;
        return hash % HueSteps / (float)HueSteps;
    }

    public static Color ColorFor(string id, float saturation, float value) => Color.FromHsv(HueFor(id), saturation, value);
}

/// <summary>
/// Ein Platz in Hotbar oder Rucksack: Rahmen, Icon, kleine Nummer oben links, Anzahl unten rechts (groesser, mit Kontur,
/// damit sie auf jedem Icon lesbar ist). Leere Plaetze bleiben als leerer Rahmen sichtbar. Mit <c>hover</c> hebt sich der
/// Platz unter der Maus ab und meldet seine Kennung an <c>onHover</c> (leer beim Verlassen) fuer die Detailzeile.
/// </summary>
public sealed class HudSlot
{
    public PanelContainer Root { get; }

    private readonly MarginContainer _iconBox;
    private readonly Label _count;
    private readonly int _px;
    private string? _id;
    private bool _selected, _hovered;

    /// <summary>Kennung des Inhalts (leer = leerer Platz).</summary>
    public string Id => _id ?? "";

    public HudSlot(Control parent, int px, string number = "", bool hover = false, System.Action<string>? onHover = null)
    {
        _px = px;
        Root = new PanelContainer
        {
            CustomMinimumSize = new Vector2(px, px),
            MouseFilter = hover ? Control.MouseFilterEnum.Stop : Control.MouseFilterEnum.Ignore,
        };
        Root.AddThemeStyleboxOverride("panel", HudTheme.Slot(false));
        parent.AddChild(Root);
        if (hover)
        {
            Root.MouseEntered += () =>
            {
                _hovered = true;
                Restyle();
                onHover?.Invoke(Id);
            };
            Root.MouseExited += () =>
            {
                _hovered = false;
                Restyle();
                onHover?.Invoke("");
            };
        }

        _iconBox = new MarginContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        foreach (var side in new[] { "margin_left", "margin_right", "margin_top", "margin_bottom" })
            _iconBox.AddThemeConstantOverride(side, HudTheme.IconPad);
        Root.AddChild(_iconBox);

        // Nummer und Anzahl liegen ueber dem Icon in den Ecken, mit etwas Abstand zum Rahmen
        var corners = new MarginContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        corners.AddThemeConstantOverride("margin_left", HudTheme.Gap / 2);
        corners.AddThemeConstantOverride("margin_right", HudTheme.Gap / 2);
        Root.AddChild(corners);
        if (number.Length > 0)
        {
            var label = HudTheme.MakeLabel(corners, HudTheme.FontSmallPx, HudTheme.InkDim);
            label.Text = number;
            label.HorizontalAlignment = HorizontalAlignment.Left;
            label.VerticalAlignment = VerticalAlignment.Top;
            label.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
            label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        }
        _count = HudTheme.MakeLabel(corners, HudTheme.CountFontPx);
        _count.AddThemeColorOverride("font_outline_color", new Color(HudTheme.Shadow, 1f));
        _count.AddThemeConstantOverride("outline_size", HudTheme.CountOutline);
        _count.HorizontalAlignment = HorizontalAlignment.Right;
        _count.VerticalAlignment = VerticalAlignment.Bottom;
        _count.SizeFlagsVertical = Control.SizeFlags.ShrinkEnd;
        _count.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
    }

    /// <summary>Inhalt setzen; leere Kennung = leerer Platz. <paramref name="count"/> 0 zeigt keine Zahl (Werkzeuge).</summary>
    public void Set(string id, int count, string name, bool selected)
    {
        if (id != _id)
        {
            _id = id;
            foreach (var child in _iconBox.GetChildren())
            {
                _iconBox.RemoveChild(child);
                child.QueueFree();
            }
            if (id.Length > 0) _iconBox.AddChild(HudIcons.For(id, name, _px - HudTheme.IconPad * 2));
            Root.TooltipText = name;
            Restyle();
        }
        _count.Text = count > 0 ? count.ToString() : "";
        if (selected == _selected) return;
        _selected = selected;
        Restyle();
    }

    private void Restyle() =>
        Root.AddThemeStyleboxOverride("panel", _selected ? HudTheme.Slot(true) : _hovered && Id.Length > 0 ? HudTheme.SlotHover() : HudTheme.Slot(false));
}
