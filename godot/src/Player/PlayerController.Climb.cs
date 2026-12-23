using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Player;

/// <summary>Klettern an gebauten Leitern (<c>stair_ladder</c>): vorwaerts hoch, rueckwaerts hinunter, loslassen haelt, Springen laesst los.</summary>
public partial class PlayerController
{
    /// <summary>Lokaler Spieler haengt gerade an einer Leiter.</summary>
    public bool Climbing { get; private set; }

    private void ClimbLadder(ref Vector3 velocity, Vector3 wish, bool jump)
    {
        var was = Climbing;
        Climbing = false;
        if (jump || Build.BuildService.Current?.LadderAt(GlobalPosition) is not { } ladder) return;
        // Von oben: Wer ueber der Leiter steht, laeuft normal weiter; erst neben der Kante haelt sie ihn.
        if (Build.LadderRules.Speed(wish, ladder.Toward, IsOnFloor(), GameData.Tuning.F("build.ladder.climb_mps")) is not { } speed) return;
        Climbing = true;
        velocity.Y = speed;
        if (speed <= 0f)
        {
            velocity.X = 0f;
            velocity.Z = 0f;
        }
        if (!was) GD.Print($"[Leiter] Peer {PeerId} klettert bei y={GlobalPosition.Y:0.0}");
    }
}
