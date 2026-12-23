using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

public partial class BuiltPiece
{
    /// <summary>Frisch gesetzt: Das Bild faellt die letzten Zentimeter an seinen Platz und federt kurz nach. Die Kollision steht sofort.</summary>
    public void Settle()
    {
        if (_visual is null) return;
        var t = GameData.Tuning;
        _visual.Position = Vector3.Up * t.F("build.feedback.drop_m");
        var tween = CreateTween();
        tween.TweenProperty(_visual, "position", Vector3.Zero, t.F("build.feedback.drop_s")).SetTrans(Tween.TransitionType.Bounce).SetEase(Tween.EaseType.Out);
    }
}
