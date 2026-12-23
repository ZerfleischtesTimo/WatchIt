using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>Teil des HUD fuer die Post: ein Brief auf Papier, Absender unten rechts. Weggehen legt ihn zurueck. Masse und Farben: <c>mail</c> in tuning.json.</summary>
public partial class DebugHud
{
    private PanelContainer _letter = null!;
    private Label _letterText = null!, _letterFrom = null!, _letterHint = null!;
    private Vector3 _letterAt;
    private Tween? _letterTween;

    /// <summary>Ist gerade ein Brief offen? (Tests)</summary>
    public bool LetterOpen => _letter.Visible;

    private void SetupMail(Control root)
    {
        var t = GameData.Tuning;
        var paper = HudTheme.Flat(HudTheme.ColorOf(t, "mail.paper_color"), 2);
        var pad = t.F("mail.pad_px");
        (paper.ContentMarginLeft, paper.ContentMarginRight, paper.ContentMarginTop, paper.ContentMarginBottom) = (pad, pad, pad, pad * 0.7f);
        (paper.ShadowColor, paper.ShadowSize) = (new Color(0f, 0f, 0f, 0.4f), (int)(pad / 3f));
        _letter = HudTheme.MakePanel(root, paper);
        _letter.Visible = false;
        _letter.CustomMinimumSize = new Vector2(t.F("mail.width_px"), t.F("mail.height_px"));
        var col = HudTheme.MakeColumn(_letter, (int)(pad / 2f));
        var ink = HudTheme.ColorOf(t, "mail.ink_color");
        _letterText = Line(t.I("mail.font_px"), HorizontalAlignment.Left, ink);
        _letterText.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _letterText.CustomMinimumSize = new Vector2(t.F("mail.width_px") - 2f * pad, 0f);
        _letterText.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
        _letterFrom = Line(t.I("mail.font_px"), HorizontalAlignment.Right, ink);
        _letterHint = Line(HudTheme.FontSmallPx, HorizontalAlignment.Center, ink with { A = 0.6f });
        if (BuildService.Current is { } build) build.LetterOpened += OpenLetter;

        Label Line(int px, HorizontalAlignment align, Color color)
        {
            var label = HudTheme.MakeLabel(col, px, color);
            label.HorizontalAlignment = align;
            label.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
            label.AddThemeFontOverride("font", Res.Load<Font>(t.S("mail.font")));
            foreach (var shadow in new[] { "font_shadow_color", "font_outline_color" }) label.AddThemeColorOverride(shadow, Colors.Transparent);
            return label;
        }
    }

    private void OpenLetter(int index, Vector3 at)
    {
        var letters = GameData.Db.World.Letters;
        if (index < 0 || index >= letters.Count) return;
        _letterAt = at;
        _letterText.Text = Tr(MailRules.TextKey(letters[index]));
        _letterFrom.Text = Tr(MailRules.FromKey(letters[index]));
        _letterHint.Text = string.Format(Tr("MAIL_PAGE"), index + 1, KeyName(InputSetup.Interact));
        _letter.Visible = true;
        _letter.Size = _letter.CustomMinimumSize;
        _letter.Position = new Vector2((GetViewport().GetVisibleRect().Size.X - _letter.Size.X) / 2f, GameData.Tuning.F("mail.top_px")); // ueber dem Hinweis am Fadenkreuz
        _letter.PivotOffset = _letter.Size / 2f;
        _letterTween?.Kill();
        var s = GameData.Tuning.F("mail.open_s");
        (_letter.Modulate, _letter.RotationDegrees) = (new Color(1f, 1f, 1f, 0f), GameData.Tuning.F("mail.tilt_deg") * 4f);
        _letterTween = CreateTween().SetParallel().SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.Out);
        _letterTween.TweenProperty(_letter, "modulate:a", 1f, s);
        _letterTween.TweenProperty(_letter, "rotation_degrees", GameData.Tuning.F("mail.tilt_deg") * (index % 2 == 0 ? 1f : -1f), s);
    }

    private void RefreshMail()
    {
        if (!_letter.Visible || (_me is not null && _me.GlobalPosition.DistanceTo(_letterAt) <= GameData.Tuning.F("mail.read_m") && !Hud.InventoryOpen)) return;
        _letter.Visible = false;
    }
}
