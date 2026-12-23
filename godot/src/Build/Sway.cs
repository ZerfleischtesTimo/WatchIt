using System.Linq;
using Godot;
using SmokeSpotters.Audio;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Reine Regeln fuer Haengendes (im Selbsttest geprueft).</summary>
public static class SwayRules
{
    /// <summary>
    /// Wohin ein Punkt <paramref name="depth"/> Meter unter der Aufhaengung wandert, wenn das Teil um <paramref name="angle"/> (rad) um seine
    /// X-Achse kippt; im Koordinatensystem des Moebels, gemessen ab der Ruhelage.
    /// </summary>
    public static Vector3 Offset(float angle, float depth) => new(0f, depth * (1f - Mathf.Cos(angle)), -depth * Mathf.Sin(angle));
}

/// <summary>
/// Haengendes Teil eines Moebels (<c>sway_model</c> an <c>sway_m</c>): die Schaukelbank schwingt, solange jemand darauf sitzt, das Windspiel
/// pendelt und klingt nach dem Wind. Werte je Art in <c>build.sway</c>. Reines Bild, jeder Peer rechnet selbst.
/// </summary>
public partial class Sway : Node3D
{
    private BuiltPiece _piece = null!;
    private string _path = "";
    private float _hz, _rest, _busy, _ramp, _side, _amount, _angle, _phase, _ringWait;
    private bool _wind;
    private Node3D? _model;

    /// <summary>Auslenkung jetzt (rad).</summary>
    public float Angle => _angle;

    public static Sway? For(BuiltPiece piece, FurnitureDef def, Node3D? model)
    {
        if (def.Sway is not { } kind || def.SwayM is not { } at || model is null) return null;
        var t = GameData.Tuning;
        var p = $"build.sway.{kind}";
        return new Sway
        {
            Name = "Sway", _piece = piece, _model = model, _path = p, _phase = piece.Data.Uid * 0.61f, Position = new Vector3(at[0], at[1], at[2]),
            _hz = t.F($"{p}.hz"), _rest = Mathf.DegToRad(t.F($"{p}.rest_deg")), _busy = Mathf.DegToRad(t.F($"{p}.busy_deg")), _ramp = t.F($"{p}.ramp_s"),
            _side = t.F($"{p}.side_share"), _wind = t.B($"{p}.wind"), _ringWait = t.F($"{p}.first_ring_s"),
        };
    }

    /// <summary>Verschiebung eines Sitzplatzes (Weltkoordinaten), damit der Spieler mit der Bank schwingt.</summary>
    public Vector3 SeatOffset(float seatHeight) => _piece.GlobalBasis * SwayRules.Offset(_angle, Position.Y - seatHeight);

    public override void _PhysicsProcess(double delta)
    {
        var dt = (float)delta;
        var wind = DayLight.WeatherLookNow().Wind;
        var goal = _wind ? _rest + (_busy - _rest) * Mathf.Clamp(wind, 0f, 1f) : Occupied() ? _busy : _rest;
        _amount = Mathf.MoveToward(_amount, goal, Mathf.Abs(_busy) * dt / Mathf.Max(_ramp, 0.01f));
        _phase += dt * _hz * Mathf.Tau;
        _angle = _amount * Mathf.Sin(_phase);
        if (_model is not null) _model.Rotation = new Vector3(_angle, 0f, _amount * _side * Mathf.Sin(_phase * 0.73f + 1.1f));
        if (_wind) Ring(dt, wind);
    }

    private bool Occupied()
    {
        var near = _piece.Reach;
        return BuildService.Current?.LocalPlayer?.GetParent().GetChildren().OfType<PlayerController>()
            .Any(p => p.NetSeated && p.NetPosition.DistanceTo(_piece.Data.Pos) < near) == true;
    }

    private void Ring(float dt, float wind)
    {
        if ((_ringWait -= dt * (0.4f + wind)) > 0f) return;
        var t = GameData.Tuning;
        _ringWait = (float)GD.RandRange(t.F($"{_path}.ring_s.0"), t.F($"{_path}.ring_s.1"));
        if (IsVisibleInTree()) AudioService.Current?.PlayWorld(t.S($"{_path}.ring"), GlobalPosition);
    }
}
