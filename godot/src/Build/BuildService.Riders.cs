using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>
/// Kleinzeug auf Moebeln (GDD Kap. 05): Was auf einem Tisch oder Schrank steht, kommt beim Tragen mit, und das Moebel laesst sich nicht
/// zerlegen, solange etwas darauf steht. Ein Teppich traegt nicht (<c>build.furniture_bearer_min_m</c>).
/// </summary>
public partial class BuildService
{
    private readonly List<int> _carriedRiders = new();

    /// <summary>Alle Moebel, die auf diesem stehen, auch uebereinander. Gerechnet, nicht getastet: Getragenes hat lokal keine Kollision.</summary>
    private List<int> Riders(int uid)
    {
        var found = new List<int>();
        var t = GameData.Tuning;
        var open = new Queue<int>(new[] { uid });
        while (open.TryDequeue(out var below))
        {
            if (!_pieces.TryGetValue(below, out var bearer) || !GameData.Db.FurnitureById.TryGetValue(bearer.Id, out var table)) continue;
            foreach (var piece in _pieces.Values)
            {
                if (piece.Uid == uid || found.Contains(piece.Uid) || !GameData.Db.FurnitureById.TryGetValue(piece.Id, out var def) || def.WallMounted) continue;
                if (!FurnitureRules.RestsOn(t, table, bearer, piece)) continue;
                found.Add(piece.Uid);
                open.Enqueue(piece.Uid);
            }
        }
        return found;
    }

    /// <summary>Lokal: Das Kleinzeug haengt an der Vorschau, das echte ist solange weg.</summary>
    private void CarryRiders(Placed bearer, List<int> riders)
    {
        var (db, t) = (GameData.Db, GameData.Tuning);
        foreach (var piece in riders.Select(r => _pieces[r]))
        {
            if (BuildCatalog.Find(_entries, piece.Id) is not { } entry || NodeOf(piece.Uid) is not { } node || _ghost is null) continue;
            var (at, yaw) = FurnitureRules.Ride(bearer, Vector3.Zero, 0f, piece);
            var ghost = BuildVisual.Create(db, t, entry, BuildShapes.Furniture(t, db.FurnitureById[piece.Id]), _ghostMaterial);
            ghost.Position = at;
            ghost.RotationDegrees = new Vector3(0f, yaw, 0f);
            _ghost.AddChild(ghost);
            node.SetCarried(true);
            _carriedRiders.Add(piece.Uid);
        }
    }

    /// <summary>Bauplanphase zu Ende: Was der Host nicht versetzt hat, steht wieder da. Versetztes bekommt danach ohnehin einen neuen Knoten.</summary>
    private void DropRiders()
    {
        foreach (var uid in _carriedRiders) NodeOf(uid)?.SetCarried(false);
        _carriedRiders.Clear();
    }
}
