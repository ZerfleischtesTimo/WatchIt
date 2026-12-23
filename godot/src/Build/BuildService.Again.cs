using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.Build;

/// <summary>
/// Zuegig weiterbauen: <c>build_again</c> nimmt das angeschaute Teil samt Anstrich in die Bauplanphase (ohne Ziel das zuletzt gebaute),
/// <c>build_undo</c> nimmt waehrend der Bauplanphase das zuletzt selbst gesetzte Teil zurueck (gleiche Regeln und Rueckgabe wie Abbauen).
/// </summary>
public partial class BuildService
{
    /// <summary>Eigene Teile in der Reihenfolge, in der sie kamen; offen = angefragt, Antwort des Hosts steht aus.</summary>
    private readonly List<int> _mine = new();
    private readonly List<(string Id, Vector3 Pos)> _asked = new();
    private string _lastPart = "";
    private int _lastPaint, _ghostPaint;

    /// <summary>Nummer der Farbe, mit der das naechste Teil gesetzt wird (Flaeche, sonst innen, sonst Rahmen); 0 = roh.</summary>
    public int PlacingPaint => Placing ? Enumerable.Range(0, PaintRules.Slots).Select(i => PaintRules.Get(_ghostPaint, (PaintSlot)i)).FirstOrDefault(c => c != 0) : 0;

    /// <summary>Traegt man gerade ein vorhandenes Moebel (statt Neues zu setzen)?</summary>
    public bool Carrying => _movedUid != 0;

    private void BuildAgain()
    {
        if (_movedUid != 0 || LocalPlayer is not { } me) return;
        var (id, paint) = (_lastPart, _lastPaint);
        if (LookedAt(me) is { } node && BuildCatalog.Find(_entries, node.Data.Id) is not null) (id, paint) = (node.Data.Id, Paintable(node, node.Data.Paint));
        else if (Placing) return;
        if (id.Length == 0)
        {
            _inventory.ShowLocal(Tr("HUD_AGAIN_NOTHING"));
            return;
        }
        if (_ghostEntry?.Id != id && !BeginPlace(id)) return;
        _ghostPaint = paint;
        Changed?.Invoke();
    }

    /// <summary>Nur was dieses Teil annimmt: Flaeche, Innenseite (Waende), Rahmen.</summary>
    private static int Paintable(BuiltPiece node, int paint)
    {
        foreach (var slot in new[] { PaintSlot.Face, PaintSlot.Inside, PaintSlot.Trim })
            if (slot == PaintSlot.Trim ? !node.CanPaintTrim : !node.CanPaintFace || (slot == PaintSlot.Inside && !node.IsWall)) paint = PaintRules.With(paint, slot, 0);
        return paint;
    }

    /// <summary>Gebautes Teil im Fadenkreuz (Blick in eine Fensteroeffnung meint das Fenster).</summary>
    private BuiltPiece? LookedAt(PlayerController me)
    {
        var cam = me.Camera;
        var from = cam.GlobalPosition;
        var query = PhysicsRayQueryParameters3D.Create(from, from - cam.GlobalBasis.Z * GameData.Tuning.F("build.place.range_m"), WorldLayer | Interactor.InteractLayer);
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        return hit.Count > 0 && hit["collider"].AsGodotObject() is BuiltPiece node ? InsertAt(node, hit["position"].AsVector3()) : null;
    }

    private void Undo()
    {
        StopDrag();
        _mine.RemoveAll(uid => !_pieces.ContainsKey(uid));
        if (_mine.Count == 0) _inventory.ShowLocal(Tr("HUD_UNDO_NOTHING"));
        else RequestDismantle(_mine[^1]);
    }

    /// <summary>Diese Anfrage kommt von hier: Das Teil gehoert danach zu den eigenen.</summary>
    private void Expect(string id, Vector3 pos, int paint)
    {
        (_lastPart, _lastPaint) = (id, paint);
        _asked.Add((id, pos));
        if (_asked.Count > GameData.Tuning.I("build.place.undo_max")) _asked.RemoveAt(0);
    }

    private void Arrived(int uid, string id, Vector3 pos)
    {
        var slack = GameData.Tuning.F("build.place.undo_match_m");
        var i = _asked.FindIndex(a => a.Id == id && new Vector2(a.Pos.X - pos.X, a.Pos.Z - pos.Z).Length() < slack && Mathf.Abs(a.Pos.Y - pos.Y) < Grid.Cell); // der Host rundet die Hoehe
        if (i < 0) return;
        _asked.RemoveAt(i);
        _mine.Add(uid);
        if (_mine.Count > GameData.Tuning.I("build.place.undo_max")) _mine.RemoveAt(0);
    }

    /// <summary>Host: frisch gesetztes Teil gleich streichen, soweit Farbe da ist und das Farbmuster offen steht. Sonst bleibt es roh.</summary>
    private void PaintFresh(long peer, PlayerController player, int uid, int wanted)
    {
        if (NodeOf(uid) is not { } node || !_pieces.TryGetValue(uid, out var piece)) return;
        wanted = Paintable(node, wanted);
        var (paint, strokes, last) = (piece.Paint, 0, 0);
        foreach (var slot in new[] { PaintSlot.Face, PaintSlot.Inside, PaintSlot.Trim })
        {
            var color = PaintRules.Get(wanted, slot);
            if (color == 0 || PaintRules.Find(GameData.Db, color) is not { } def || PaintLock(def).Locked) continue;
            (paint, last) = (PaintRules.With(paint, slot, color), color);
            strokes++;
        }
        if (strokes == 0 || PayPaint(peer, player, strokes, false).Strokes == 0) return;
        GD.Print($"[Bau] Peer {peer} setzt {piece.Id} gestrichen ({strokes} Flaechen, offen {_paintOpen})");
        SharePaint(new[] { uid }, new[] { paint }, last);
        Painted?.Invoke(strokes);
    }
}
