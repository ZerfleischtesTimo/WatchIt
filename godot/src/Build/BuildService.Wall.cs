using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>
/// Wandmoebel (<c>furniture.json → wall_mounted</c>: Regal, Vorhang, Bilder, Uhr, Lichterkette). Sie haengen mit dem Ruecken (−Z des Teils)
/// an einer senkrechten Flaeche, die Front schaut in den Raum. Beide oberen Ecken brauchen Wand dahinter, darum haengt ein Vorhang auch vor
/// einem Fenster. Sie stehen niemandem im Weg (nur Interaktions-Layer): Unter dem Regal hat ein Tisch Platz. Gleiche Pruefung bei Vorschau und Host.
/// </summary>
public static class WallRules
{
    /// <summary>Drehung (Grad), mit der die Front (+Z) entlang der Wandnormale schaut.</summary>
    public static float YawOf(Vector3 normal) => Mathf.PosMod(Mathf.Round(Mathf.RadToDeg(Mathf.Atan2(normal.X, normal.Z))), 360f);

    /// <summary>
    /// Lage zum Blickpunkt auf der Wand: Mitte des Teils im Blick, entlang der Wand und in der Hoehe (gemessen ab <paramref name="baseY"/>) auf <paramref name="snap"/> gerastet.
    /// </summary>
    public static Vector3 Snap(Vector3 point, float yawDeg, float height, float depth, float gap, float snap, float baseY)
    {
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg));
        var (along, front) = (turn.X, turn.Z);
        var u = point.Dot(along);
        var at = point + along * (Mathf.Round(u / snap) * snap - u) + front * (depth / 2f + gap);
        at.Y = baseY + Mathf.Round((point.Y - height / 2f - baseY) / snap) * snap;
        return at;
    }

    /// <summary>Rasterschritte um einen Punkt bis <paramref name="reach"/>, der naechste zuerst (ohne den Punkt selbst).</summary>
    public static IEnumerable<(int U, int V)> Around(int reach) =>
        Enumerable.Range(-reach, 2 * reach + 1).SelectMany(u => Enumerable.Range(-reach, 2 * reach + 1).Select(v => (U: u, V: v)))
            .Where(s => s != (0, 0) && s.U * s.U + s.V * s.V <= reach * reach).OrderBy(s => s.U * s.U + s.V * s.V).ThenBy(s => s.U).ThenBy(s => s.V);

    /// <summary>Ueberschneiden sich zwei Teile an derselben Wandseite? Groessen als Breite, Hoehe, Tiefe.</summary>
    public static bool Overlap(Vector3 pos, float yawDeg, Vector3 size, Vector3 otherPos, float otherYawDeg, Vector3 otherSize, float slack)
    {
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg));
        var d = turn.Inverse() * (otherPos - pos);
        var quarter = Mathf.PosMod(Mathf.RoundToInt((otherYawDeg - yawDeg) / 90f), 2) == 1;
        var (ow, od) = quarter ? (otherSize.Z, otherSize.X) : (otherSize.X, otherSize.Z);
        var mid = d.Y + (otherSize.Y - size.Y) / 2f;
        return Mathf.Abs(d.X) < (size.X + ow) / 2f - slack && Mathf.Abs(mid) < (size.Y + otherSize.Y) / 2f - slack && Mathf.Abs(d.Z) < (size.Z + od) / 2f;
    }
}

public partial class BuildService
{
    /// <summary>Steht hier ein selbst gesetzter Boden oder ein Lagermoebel in der Naehe (<c>build.station_reach_m</c>)? Dort gilt das Lager wie am Turm.</summary>
    public bool NearBase(Vector3 at)
    {
        var reach = GameData.Tuning.F("build.station_reach_m");
        foreach (var piece in _pieces.Values)
        {
            if (piece.Tag.Length > 0) continue;
            var (dx, dz) = (piece.Pos.X - at.X, piece.Pos.Z - at.Z);
            if (dx * dx + dz * dz > reach * reach) continue;
            if (GameData.Db.PartById.TryGetValue(piece.Id, out var part) ? part.Slot == BuildCatalog.SlotFloor : FurnitureRules.StorageSlots(GameData.Db, piece.Id) > 0) return true;
        }
        return false;
    }

    /// <summary>Breite, Hoehe, Tiefe eines Moebels.</summary>
    private static Vector3 SizeOf(FurnitureDef def) =>
        new(def.Footprint[0], def.HeightM ?? GameData.Tuning.F("build.place.furniture_height_m"), def.Footprint[1]);

    private (Vector3 Pos, float YawDeg, bool Aimed) AimWall(FurnitureDef def, bool hasHit, Vector3 point, Vector3 normal, BuiltPiece? piece, float playerYaw)
    {
        var t = GameData.Tuning;
        var yaw = WallRules.YawOf(normal);
        if (!hasHit || Mathf.Abs(normal.Y) > t.F("build.wall_items.normal_y_max")) return (point, playerYaw, false);
        var size = SizeOf(def);
        var at = WallRules.Snap(point, yaw, size.Y, size.Z, t.F("build.wall_items.gap_m") + Bulge(piece?.Data, normal), t.F("build.wall_items.snap_m"), piece?.Data.Pos.Y ?? _tower.Origin.Y);
        if (WallProblem(def, at, yaw, _movedUid).Length == 0) return (at, yaw, true);
        // Knapp daneben (Raumecke, Decke, Nachbarstueck): an die naechste freie Stelle rutschen, hoechstens slide_m weit.
        var snap = t.F("build.wall_items.snap_m");
        foreach (var (u, v) in WallRules.Around(Mathf.RoundToInt(t.F("build.wall_items.slide_m") / snap)))
        {
            var moved = at + new Basis(Vector3.Up, Mathf.DegToRad(yaw)).X * (u * snap) + Vector3.Up * (v * snap);
            if (WallProblem(def, moved, yaw, _movedUid).Length == 0) return (moved, yaw, true);
        }
        return (at, yaw, true);
    }

    /// <summary>Woelbung der Wand auf der Seite, auf die <paramref name="front"/> zeigt (<see cref="BuildPartDef.BulgeM"/>).</summary>
    private static float Bulge(Placed? wall, Vector3 front) =>
        wall is not null && GameData.Db.PartById.TryGetValue(wall.Id, out var part) && part.BulgeM is { } bulge && front.Dot(new Basis(Vector3.Up, Mathf.DegToRad(wall.YawDeg)).Z) > 0.5f ? bulge : 0f;

    /// <summary>Was hinter den beiden oberen Ecken liegt (null = keine Wand).</summary>
    private IEnumerable<GodotObject?> Behind(FurnitureDef def, Vector3 pos, float yawDeg)
    {
        var t = GameData.Tuning;
        var size = SizeOf(def);
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg));
        var inset = t.F("build.wall_items.corner_inset_m");
        foreach (var side in new[] { -1f, 1f })
        {
            var from = pos + turn * new Vector3(side * (size.X / 2f - inset), size.Y - inset, size.Z / 2f);
            var query = PhysicsRayQueryParameters3D.Create(from, from - turn.Z * (size.Z + t.F("build.wall_items.reach_m")), WorldLayer);
            var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
            yield return hit.Count > 0 && hit["normal"].AsVector3().Dot(turn.Z) >= t.F("build.wall_items.facing_min") ? hit["collider"].AsGodotObject() : null;
        }
    }

    private string WallProblem(FurnitureDef def, Vector3 pos, float yawDeg, int ignoreUid)
    {
        // Nur eine Ecke an der Wand: Es ragt ueber Raumecke oder Wandende hinaus, es fehlt also Platz und nicht die Wand.
        var walls = Behind(def, pos, yawDeg).Count(c => c is not null);
        if (walls < 2) return walls == 0 ? "BUILD_BAD_WALL" : "BUILD_BAD_BLOCKED";
        var t = GameData.Tuning;
        var size = SizeOf(def);
        var slack = t.F("build.wall_items.corner_inset_m");
        foreach (var other in _pieces.Values)
            if (other.Uid != ignoreUid && GameData.Db.FurnitureById.TryGetValue(other.Id, out var hung) && hung.WallMounted &&
                WallRules.Overlap(pos, yawDeg, size, other.Pos, other.YawDeg, SizeOf(hung), slack / 2f)) return "BUILD_BAD_BLOCKED";
        // Raum vor der Wand: Moebel, Balken, Nachbarwand. Der Quader laesst rundum etwas Luft, damit die eigene Wand nicht zaehlt.
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg));
        var query = new PhysicsShapeQueryParameters3D
        {
            Shape = new BoxShape3D { Size = new Vector3(size.X - 2f * slack, size.Y - 2f * slack, Mathf.Max(size.Z - slack, 0.01f)) }, CollisionMask = WorldLayer,
            Transform = new Transform3D(turn, pos + Vector3.Up * size.Y / 2f + turn.Z * slack / 2f),
        };
        return GetWorld3D().DirectSpaceState.IntersectShape(query, 1).Count > 0 ? "BUILD_BAD_BLOCKED" : "";
    }

    /// <summary>Haengt oder steht noch ein Moebel an diesem Bauteil? Dann bleibt es, bis das Moebel weg ist (sonst schwebte es).</summary>
    private bool BearsFurniture(int uid)
    {
        if (NodeOf(uid) is not { IsFurniture: false } node) return false;
        var t = GameData.Tuning;
        var up = t.F("build.place.probe_up_m");
        foreach (var piece in _pieces.Values)
        {
            if (!GameData.Db.FurnitureById.TryGetValue(piece.Id, out var def) || piece.Pos.DistanceTo(node.AimPoint) > node.Reach + t.F("build.wall_items.search_m")) continue;
            if (def.WallMounted)
            {
                if (Behind(def, piece.Pos, piece.YawDeg).Contains(node)) return true;
                continue;
            }
            var from = piece.Pos + Vector3.Up * up;
            var query = PhysicsRayQueryParameters3D.Create(from, from + Vector3.Down * (up + t.F("build.place.support_tolerance_m")), WorldLayer);
            if (NodeOf(piece.Uid) is { } own) query.Exclude = new Godot.Collections.Array<Rid> { own.GetRid() };
            var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
            if (hit.Count > 0 && hit["collider"].AsGodotObject() == node) return true;
        }
        return false;
    }
}
