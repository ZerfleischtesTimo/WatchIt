using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>Voegel und Gebautes: Vogelhaeuser sind beliebte Landeplaetze, eine gemuetliche Station lockt mehr Schwaerme an.</summary>
public partial class Birds
{
    private readonly Dictionary<int, Perch> _houses = new();

    /// <summary>Landeplaetze der gesetzten Vogelhaeuser nachfuehren (im Takt der uebrigen Plaetze).</summary>
    private void CheckHouses()
    {
        var now = BuildService.Current?.PointsOf(FurnitureRules.FunctionBirdhouse).ToDictionary(p => p.Uid) ?? new();
        foreach (var uid in _houses.Keys.Where(uid => !now.ContainsKey(uid)).ToList())
        {
            _houses[uid].Valid = false; // wer dort sitzt, fliegt beim naechsten Blick auf
            _perches.Remove(_houses[uid]);
            _houses.Remove(uid);
        }
        foreach (var (uid, point) in now)
        {
            if (!_houses.TryGetValue(uid, out var perch)) _perches.Add(_houses[uid] = perch = new Perch { House = true });
            (perch.Pos, perch.Out, perch.Valid) = (point.At, point.Out, true);
        }
    }
}
