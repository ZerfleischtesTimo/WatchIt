using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Player;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuers Fernglas (<c>PlayerController.Binoculars</c>): dunkler Rand mit runder Oeffnung, feines Fadenkreuz
/// und der Hinweis ueber der Hotbar («[Rechtsklick] Durchschauen»), solange ein Fernglas gewaehlt ist.
/// Masse und Farben: <c>tuning.json</c> → <c>binoculars</c>.
/// </summary>
public partial class DebugHud
{
    private const string MaskShader = @"shader_type canvas_item;
uniform float radius = 0.46;
uniform float aspect = 1.78;
uniform vec4 tint : source_color = vec4(0.0, 0.0, 0.0, 1.0);
void fragment() {
    vec2 p = (UV - vec2(0.5)) * vec2(aspect, 1.0);
    COLOR = vec4(tint.rgb, tint.a * step(radius, length(p)));
}";

    private ColorRect _aimMask = null!;
    private ShaderMaterial _aimMaskMaterial = null!;
    private Control _reticle = null!;
    private Label _aimHint = null!;

    private void SetupBinoculars(Control root)
    {
        var t = GameData.Tuning;
        var mask = t.FArr("binoculars.mask_color");
        _aimMaskMaterial = new ShaderMaterial { Shader = new Shader { Code = MaskShader } };
        _aimMaskMaterial.SetShaderParameter("radius", t.F("binoculars.mask_radius"));
        _aimMaskMaterial.SetShaderParameter("tint", new Color(mask[0], mask[1], mask[2]));
        _aimMask = new ColorRect { Material = _aimMaskMaterial, Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _aimMask.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_aimMask);
        root.MoveChild(_aimMask, 0); // unter allen Texten

        // Fadenkreuz: zwei duenne Striche durch die Mitte
        var rgb = t.FArr("binoculars.reticle_color");
        _reticle = new Control { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _reticle.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_reticle);
        root.MoveChild(_reticle, 1);
        for (var i = 0; i < 2; i++)
            _reticle.AddChild(new ColorRect { Color = new Color(rgb[0], rgb[1], rgb[2], 0.85f), MouseFilter = Control.MouseFilterEnum.Ignore });

        // Hinweis an derselben Stelle wie der Ess-Hinweis (Nahrung und Fernglas sind nie zugleich gewaehlt)
        _aimHint = Text(root, t.I("tools.hud_font_size"));
        _aimHint.HorizontalAlignment = HorizontalAlignment.Right;
        _aimHint.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.BottomRight, Control.LayoutPresetMode.Minsize, t.I("tools.hud_margin_px"));
        _aimHint.GrowHorizontal = Control.GrowDirection.Begin;
        _aimHint.GrowVertical = Control.GrowDirection.Begin;
        _aimHint.OffsetBottom = -(t.I("tools.hud_margin_px") + t.I("tools.hud_font_size") * HotbarLines);
    }

    private void RefreshBinoculars()
    {
        var me = GetNode("../Players").GetChildren().OfType<PlayerController>().FirstOrDefault(p => p.IsLocal);
        var through = me is not null && me.AimBlend >= 0.5f;
        var selected = ToolService.Current?.Selected ?? "";
        _aimHint.Text = !through && FireRules.IsBinoculars(GameData.Db, selected) ? string.Format(Tr("HUD_AIM_HINT"), AimName()) : "";
        if (_aimMask.Visible != through)
        {
            _aimMask.Visible = through;
            _reticle.Visible = through;
        }
        if (!through) return;

        var t = GameData.Tuning;
        var size = GetViewport().GetVisibleRect().Size;
        _aimMaskMaterial.SetShaderParameter("aspect", size.X / Mathf.Max(size.Y, 1f));
        var len = size.Y * t.F("binoculars.reticle_len");
        var px = t.F("binoculars.reticle_px");
        var mid = size / 2f;
        var h = _reticle.GetChild<ColorRect>(0);
        h.Position = new Vector2(mid.X - len, mid.Y - px / 2f);
        h.Size = new Vector2(len * 2f, px);
        var v = _reticle.GetChild<ColorRect>(1);
        v.Position = new Vector2(mid.X - px / 2f, mid.Y - len);
        v.Size = new Vector2(px, len * 2f);
    }

    /// <summary>Name der Taste fuers Durchschauen: Tastaturtaste oder die rechte Maustaste.</summary>
    private string AimName()
    {
        var events = InputMap.ActionGetEvents(InputSetup.Aim);
        return events.OfType<InputEventKey>().Any() ? KeyName(InputSetup.Aim)
            : events.OfType<InputEventMouseButton>().Any(m => m.ButtonIndex == MouseButton.Right) ? Tr("HUD_MOUSE_RIGHT")
            : "?";
    }
}
