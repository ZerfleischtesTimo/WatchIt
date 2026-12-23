using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Photo;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer die Fotokamera (<see cref="PhotoService"/>): abgedunkelter Rand mit Ecken um den Ausschnitt, Bildzaehler, kurzer
/// schwarzer Verschluss und das fertige Foto als Polaroid, das unten rechts hereinrutscht. Masse und Farben: <c>photo</c> in tuning.json.
/// </summary>
public partial class DebugHud
{
    private Control _finder = null!;
    private readonly ColorRect[] _finderShade = new ColorRect[4];
    private readonly ColorRect[] _finderCorner = new ColorRect[8];
    private Label _finderCount = null!;
    private ColorRect _shutter = null!;
    private Control _polaroid = null!;
    private TextureRect _polaroidPicture = null!;
    private Tween? _polaroidTween;

    private void SetupCamera(Control root)
    {
        var t = GameData.Tuning;
        _finder = new Control { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _finder.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_finder);
        root.MoveChild(_finder, 0);
        for (var i = 0; i < 4; i++) _finder.AddChild(_finderShade[i] = Rect(HudTheme.ColorOf(t, "photo.shade_color")));
        for (var i = 0; i < 8; i++) _finder.AddChild(_finderCorner[i] = Rect(HudTheme.ColorOf(t, "photo.line_color")));
        _finderCount = HudTheme.MakeLabel(_finder, HudTheme.FontPx);
        _finderCount.AutoTranslateMode = AutoTranslateModeEnum.Disabled;

        // Polaroid: heller Karton mit breitem unterem Rand, leicht schraeg
        var width = t.F("photo.polaroid_px");
        var border = width * 0.06f;
        var height = (width - 2f * border) * t.I("photo.height_px") / t.I("photo.width_px");
        _polaroid = new Control { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore, Size = new Vector2(width, height + border * 4.5f) };
        _polaroid.PivotOffset = _polaroid.Size / 2f;
        root.AddChild(_polaroid);
        var card = new Panel { Size = _polaroid.Size, MouseFilter = Control.MouseFilterEnum.Ignore };
        var paper = HudTheme.Flat(HudTheme.ColorOf(t, "photo.paper_color"), 2);
        paper.ShadowColor = new Color(0f, 0f, 0f, 0.35f);
        paper.ShadowSize = (int)border;
        card.AddThemeStyleboxOverride("panel", paper);
        _polaroid.AddChild(card);
        _polaroidPicture = new TextureRect
        {
            Position = new Vector2(border, border), Size = new Vector2(width - 2f * border, height), MouseFilter = Control.MouseFilterEnum.Ignore,
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.Scale,
        };
        _polaroid.AddChild(_polaroidPicture);

        _shutter = Rect(Colors.Black);
        _shutter.Visible = false;
        _shutter.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_shutter);

        if (PhotoService.Current is not { } photos) return;
        photos.Shutter += ShowShutter;
        photos.Taken += ShowPolaroid;
    }

    private static ColorRect Rect(Color color) => new() { Color = color, MouseFilter = Control.MouseFilterEnum.Ignore };

    private void RefreshCamera()
    {
        var through = PhotoService.AtViewfinder(_me);
        if (_finder.Visible != through) _finder.Visible = through;
        if (PhotoRules.IsCamera(GameData.Db, ToolService.Current?.Selected ?? ""))
            SetLine(_aimHint, through ? string.Format(Tr("HUD_CAMERA_SHOOT"), UseName(), Tr("HUD_MOUSE_WHEEL")) : string.Format(Tr("HUD_CAMERA_HINT"), AimName()));
        if (!through) return;

        var t = GameData.Tuning;
        var screen = GetViewport().GetVisibleRect().Size;
        var cut = PhotoRules.Frame(screen, t.F("photo.frame_share"), t.I("photo.width_px") / (float)t.I("photo.height_px"));
        Place(_finderShade[0], 0f, 0f, screen.X, cut.Position.Y);
        Place(_finderShade[1], 0f, cut.End.Y, screen.X, screen.Y - cut.End.Y);
        Place(_finderShade[2], 0f, cut.Position.Y, cut.Position.X, cut.Size.Y);
        Place(_finderShade[3], cut.End.X, cut.Position.Y, screen.X - cut.End.X, cut.Size.Y);
        var (len, px, pad) = (cut.Size.Y * t.F("photo.corner_len"), t.F("photo.corner_px"), cut.Size.Y * 0.03f);
        for (var i = 0; i < 4; i++)
        {
            var x = i % 2 == 0 ? cut.Position.X + pad : cut.End.X - pad;
            var y = i < 2 ? cut.Position.Y + pad : cut.End.Y - pad;
            Place(_finderCorner[2 * i], i % 2 == 0 ? x : x - len, i < 2 ? y : y - px, len, px);
            Place(_finderCorner[2 * i + 1], i % 2 == 0 ? x : x - px, i < 2 ? y : y - len, px, len);
        }
        _finderCount.Text = $"{PhotoService.Current?.Album.Count ?? 0}/{t.I("photo.album_max")}";
        _finderCount.Position = new Vector2(cut.End.X - pad * 1.6f - _finderCount.Size.X, cut.End.Y - pad * 1.6f - _finderCount.Size.Y);
    }

    private static void Place(Control c, float x, float y, float w, float h) => (c.Position, c.Size) = (new Vector2(x, y), new Vector2(w, h));

    private void ShowShutter()
    {
        _shutter.Visible = true;
        GetTree().CreateTimer(GameData.Tuning.F("photo.shutter_s")).Timeout += () => { if (IsInstanceValid(_shutter)) _shutter.Visible = false; };
    }

    private void ShowPolaroid(Texture2D picture)
    {
        var t = GameData.Tuning;
        var screen = GetViewport().GetVisibleRect().Size;
        var rest = new Vector2(screen.X - _polaroid.Size.X - HudTheme.Margin * 2f, screen.Y - _polaroid.Size.Y - HudTheme.Margin * 2f);
        var below = rest with { Y = screen.Y + _polaroid.Size.Y * 0.2f };
        _polaroidPicture.Texture = picture;
        _polaroid.Visible = true;
        (_polaroid.Position, _polaroid.RotationDegrees) = (below, 9f);
        _polaroidTween?.Kill();
        _polaroidTween = CreateTween();
        _polaroidTween.TweenProperty(_polaroid, "position", rest, 0.45).SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
        _polaroidTween.Parallel().TweenProperty(_polaroid, "rotation_degrees", -3.5f, 0.45).SetTrans(Tween.TransitionType.Sine);
        _polaroidTween.TweenInterval(t.F("photo.polaroid_s"));
        _polaroidTween.TweenProperty(_polaroid, "position", below, 0.35).SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.In);
        _polaroidTween.TweenCallback(Callable.From(() => _polaroid.Visible = false));
    }
}
