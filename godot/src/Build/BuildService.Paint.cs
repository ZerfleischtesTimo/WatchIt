using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.Build;

/// <summary>
/// Streichen (GDD Kap. 05, Regeln <see cref="PaintRules"/>, Darstellung <see cref="PaintMaterials"/>). Der Reiter «Bauen» gibt eine Farbe
/// in die Hand (<see cref="BeginPaint"/>); das angeschaute Teil zeigt sie sofort als Vorschau. Linksklick streicht, gehalten jedes weitere
/// Teil im Blick; Mausrad wechselt die Farbe, <c>rotate</c> zwischen Flaeche, Rahmen und Stoff, <c>tool_next</c> nimmt die Farbe des Teils auf
/// (Pipette), mit Farbroller und <c>sprint</c> gilt der Strich fuer die ganze zusammenhaengende Flaeche. Bei Waenden zaehlt die Seite, auf der man steht.
/// Der Host prueft Farbe und Reichweite und zieht die Farbe ab: Eine Einheit reicht fuer <c>build.paint.strokes_per_unit</c> Flaechen, der Rest
/// bleibt in der offenen Dose der Gruppe (<see cref="_paintOpen"/>, nicht im Spielstand).
/// </summary>
public partial class BuildService
{
    private bool _painting, _stroking;
    private PaintSlot _paintPart = PaintSlot.Face;
    private int _paintColor, _paintOpen;
    private float _paintWait;
    private BuiltPiece? _paintTarget;
    private PaintSlot _paintSlot;
    private Vector3 _paintAt;
    private readonly List<BuiltPiece> _paintShown = new();
    private (int Uid, PaintSlot Slot, int Color, bool Whole)? _paintKey, _paintSent;

    /// <summary>Der lokale Spieler streicht (Klicks und Mausrad gehoeren dann dem Pinsel).</summary>
    public bool Painting => _painting;
    /// <summary>Bauplanphase oder Streichen: Interagieren und Abbauen ruhen.</summary>
    public bool Busy => Placing || Painting;
    /// <summary>Gewaehlte Farbe, 0 = Farbe entfernen. Fuers HUD.</summary>
    public int PaintColorIndex => _paintColor;
    /// <summary>Was gerade gestrichen wird, wenn das Teil es hat (<see cref="PaintSlot.Inside"/> = Stoff).</summary>
    public PaintSlot PaintPart => _paintTarget is { } p && IsInstanceValid(p) ? (p.IsWall && _paintSlot == PaintSlot.Inside ? PaintSlot.Face : _paintSlot) : _paintPart;
    /// <summary>Dahin schaltet die Taste <c>rotate</c>: der naechste Farbplatz, den das angeschaute Teil hat.</summary>
    public PaintSlot NextPaintPart => PaintRules.NextPart(PaintPart, slot => _paintTarget is not { } p || !IsInstanceValid(p) || (slot == PaintSlot.Inside ? p.CanPaintFabric : p.CanPaint(slot)));
    /// <summary>Angeschautes Teil und Slot; null = nichts zum Streichen im Blick.</summary>
    public (BuiltPiece Piece, PaintSlot Slot)? PaintTarget => _paintTarget is { } p && IsInstanceValid(p) ? (p, _paintSlot) : null;
    /// <summary>Werkzeug in der Hand beim Streichen, sonst null (<see cref="ToolService"/>).</summary>
    public string? PaintTool => !_painting ? null : HasRoller && _paintKey is { Whole: true } ? Roller : "paint_brush";
    private const string Roller = "paint_roller";
    public static bool HasRoller => ToolService.Current?.Local.Contains(Roller) == true;

    /// <summary>So viele Flaechen kann der lokale Spieler noch streichen (offene Dose und Vorrat).</summary>
    public int PaintStrokes => _paintOpen + LocalHave(PaintRules.Material) * GameData.Tuning.I("build.paint.strokes_per_unit");

    /// <summary>Farben, die jetzt offen sind (0 = Natur zuerst).</summary>
    public List<int> OpenColors() => PaintRules.Colors(GameData.Db).Where(c => !PaintLock(c).Locked).Select(c => c.Index).Prepend(0).ToList();

    public BuildLock PaintLock(PaintColor color) => PaintRules.SetLock(GameData.Db, GameData.Tuning, color.Set, Context().TowerStage);

    // ------------------------------------------------------------------ Beginnen, beenden, Eingabe

    /// <summary>Farbe in die Hand nehmen (0 = Farbe entfernen). Gesperrte sagt nur, warum nicht.</summary>
    public bool BeginPaint(int color)
    {
        if (color != 0)
        {
            if (PaintRules.Find(GameData.Db, color) is not { } def) return false;
            if (PaintLock(def) is { Locked: true } block)
            {
                _inventory.ShowLocal(LockText(block));
                return false;
            }
        }
        EndPlacement(restore: true);
        _painting = true;
        _paintColor = color;
        _stroking = false;
        ClearPaintPreview();
        Changed?.Invoke();
        return true;
    }

    public void EndPaint()
    {
        if (!_painting) return;
        _painting = _stroking = false;
        _paintTarget = null;
        ClearPaintPreview();
        Changed?.Invoke();
    }

    /// <summary>Eingabe beim Streichen; wahr = verbraucht.</summary>
    private bool PaintInput(InputEvent e)
    {
        if (e is InputEventMouseButton { Pressed: true } click)
        {
            switch (click.ButtonIndex)
            {
                case MouseButton.Left:
                    _stroking = true;
                    _paintSent = null;
                    _paintWait = 0f;
                    if (_paintTarget is null) _inventory.ShowLocal(Tr("HUD_PAINT_NOTHING"));
                    return true;
                case MouseButton.Right: EndPaint(); return true;
                case MouseButton.WheelUp: StepColor(-1); return true;
                case MouseButton.WheelDown: StepColor(1); return true;
                default: return false;
            }
        }
        if (e.IsActionPressed(InputSetup.Rotate)) _paintPart = NextPaintPart;
        else if (e.IsActionPressed(InputSetup.ToolNext)) PickColor();
        else if (e.IsActionPressed(InputSetup.Pause)) EndPaint();
        else return false;
        return true;
    }

    private void StepColor(int step)
    {
        var open = OpenColors();
        _paintColor = open[Mathf.PosMod(open.IndexOf(_paintColor) + step, open.Count)];
    }

    /// <summary>Pipette: die Farbe des angeschauten Teils weiterverwenden.</summary>
    private void PickColor()
    {
        if (_paintTarget is not { } node) return;
        var color = PaintRules.Get(node.Data.Paint, _paintSlot);
        if (color != 0 && PaintLock(PaintRules.Find(GameData.Db, color)!).Locked) return;
        _paintColor = color;
    }

    // ------------------------------------------------------------------ Ziel und Vorschau

    private void UpdatePaint(PlayerController me, float dt)
    {
        if (!_painting) return;
        if (World.SleepService.Current?.LocalSleeping == true || me.NetSeated)
        {
            EndPaint();
            return;
        }
        if (_stroking && !_botHolds && !(Input.IsMouseButtonPressed(MouseButton.Left) && Input.MouseMode == Input.MouseModeEnum.Captured)) _stroking = false;
        (_paintTarget, _paintSlot, _paintAt) = AimPaint(me);
        var whole = _paintTarget is not null && HasRoller && Input.MouseMode == Input.MouseModeEnum.Captured && Input.IsActionPressed(InputSetup.Sprint);
        (int, PaintSlot, int, bool)? key = _paintTarget is { } node ? (node.Data.Uid, _paintSlot, _paintColor, whole) : null;
        if (key != _paintKey)
        {
            ClearPaintPreview();
            _paintKey = key;
            if (_paintTarget is { } start)
                foreach (var (uid, paint) in Strokes(start.Data, _paintSlot, _paintColor, whole))
                    if (NodeOf(uid) is { } part)
                    {
                        part.ShowPaint(paint);
                        _paintShown.Add(part);
                    }
        }
        _paintWait -= dt;
        if (!_stroking || _paintTarget is not { } aimed || _paintWait > 0f || key == _paintSent) return;
        _paintSent = key;
        _paintWait = GameData.Tuning.F("build.paint.repeat_s");
        if (!whole && PaintRules.Get(aimed.Data.Paint, _paintSlot) == _paintColor) return; // schon so gestrichen
        me.Swing();
        RequestPaint(aimed.Data.Uid, _paintSlot, _paintColor, whole);
    }

    /// <summary>Vorschau weg: Jedes Teil zeigt wieder, was wirklich drauf ist.</summary>
    private void ClearPaintPreview()
    {
        foreach (var node in _paintShown)
            if (IsInstanceValid(node)) node.ShowPaint(node.Data.Paint);
        _paintShown.Clear();
        _paintKey = null;
    }

    /// <summary>Angeschautes Teil und was daran Farbe bekommt. Hat es nur einen Rahmen (Fenster) oder nur eine Flaeche, gilt das.</summary>
    private (BuiltPiece?, PaintSlot, Vector3) AimPaint(PlayerController me)
    {
        var cam = me.Camera;
        var from = cam.GlobalPosition;
        var query = PhysicsRayQueryParameters3D.Create(from, from - cam.GlobalBasis.Z * GameData.Tuning.F("build.place.range_m"), WorldLayer | Interactor.InteractLayer);
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (hit.Count == 0 || hit["collider"].AsGodotObject() is not BuiltPiece node) return (null, PaintSlot.Face, default);
        var at = hit["position"].AsVector3();
        node = InsertAt(node, at);
        return SlotAt(node, _paintPart, from) is { } slot ? (node, slot, at) : (null, PaintSlot.Face, default);
    }

    private static PaintSlot? SlotAt(BuiltPiece node, PaintSlot part, Vector3 eye)
    {
        if (part == PaintSlot.Trim && node.CanPaintTrim) return PaintSlot.Trim;
        if (part == PaintSlot.Inside && node.CanPaintFabric) return PaintSlot.Inside;
        if (node.CanPaintFace) return node.IsWall ? PaintRules.SideOf(node.Data, eye - node.GlobalPosition) : PaintSlot.Face;
        return node.CanPaintFabric ? PaintSlot.Inside : node.CanPaintTrim ? PaintSlot.Trim : null;
    }

    /// <summary>Was ein Strich aendert: Teil und sein neuer Anstrich. <paramref name="whole"/> = Farbroller, sonst nur dieses Teil.</summary>
    private List<(int Uid, int Paint)> Strokes(Placed start, PaintSlot slot, int color, bool whole)
    {
        var pieces = whole ? PaintRules.Connected(GameData.Db, Grid, start, _pieces.Values, GameData.Tuning.I("build.paint.roller_max")) : new List<Placed> { start };
        var front = new Basis(Vector3.Up, Mathf.DegToRad(start.YawDeg)).Z * (slot == PaintSlot.Inside ? -1f : 1f);
        var list = new List<(int, int)>();
        foreach (var piece in pieces)
        {
            if (NodeOf(piece.Uid) is not { } node) continue;
            var own = slot == PaintSlot.Trim || !node.IsWall ? slot : PaintRules.SideOf(piece, front); // Waende koennen umgekehrt stehen
            if (!node.CanPaint(own)) continue;
            var paint = PaintRules.With(piece.Paint, own, color);
            if (paint != piece.Paint) list.Add((piece.Uid, paint));
        }
        return list;
    }

    // ------------------------------------------------------------------ Anfrage und Host

    public void RequestPaint(int uid, PaintSlot slot, int color, bool whole)
    {
        if (NetSession.Instance.IsHost) Paint(Multiplayer.GetUniqueId(), uid, slot, color, whole);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.PaintRequest, uid, (int)slot, color, whole);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void PaintRequest(int uid, int slot, int color, bool whole)
    {
        if (NetSession.Instance.IsHost && slot is >= 0 and < PaintRules.Slots) Paint(Multiplayer.GetRemoteSenderId(), uid, (PaintSlot)slot, color, whole);
    }

    private void Paint(long peer, int uid, PaintSlot slot, int color, bool whole)
    {
        if (!_pieces.TryGetValue(uid, out var piece) || NodeOf(uid) is not { } node || PlayerOf(peer) is not { } player) return;
        if (color != 0 && (PaintRules.Find(GameData.Db, color) is not { } def || PaintLock(def).Locked)) return;
        if (!InReach(peer, player, node.AimPoint.MoveToward(player.EyePosition, node.Reach))) return;
        whole &= ToolService.Current?.Owns(peer, Roller) == true;
        var strokes = Strokes(piece, slot, color, whole);
        if (strokes.Count == 0) return;
        var used = 0;
        if (color != 0)
        {
            (var enough, used) = PayPaint(peer, player, strokes.Count, true);
            if (enough == 0) return;
            strokes = strokes.OrderBy(s => _pieces[s.Uid].Pos.DistanceSquaredTo(piece.Pos)).Take(enough).ToList();
        }
        GD.Print($"[Bau] Peer {peer} streicht {strokes.Count}x {piece.Id} ({slot}) {PaintRules.Find(GameData.Db, color)?.Key ?? "natur"} (Farbe {used}, offen {_paintOpen})");
        var (uids, paints) = (strokes.Select(s => s.Uid).ToArray(), strokes.Select(s => s.Paint).ToArray());
        SharePaint(uids, paints, color);
        if (color != 0) Painted?.Invoke(strokes.Count);
    }

    /// <summary>
    /// Host: Farbe fuer <paramref name="wanted"/> Flaechen bezahlen (offene Dose, Rucksack, Lager). Reicht sie nicht fuer alle, gilt mit
    /// <paramref name="partly"/> der bezahlte Teil, sonst nichts. Rueckgabe: bezahlte Flaechen und neu angebrochene Einheiten.
    /// </summary>
    private (int Strokes, int Units) PayPaint(long peer, PlayerController player, int wanted, bool partly)
    {
        var per = GameData.Tuning.I("build.paint.strokes_per_unit");
        var units = _inventory.Of(peer).Count(PaintRules.Material);
        if (Stockpile.Current is { } storage && Stockpile.OnStation(player.GlobalPosition)) units += storage.Stock.GetValueOrDefault(PaintRules.Material);
        var enough = Math.Min(wanted, _paintOpen + units * per);
        if (!partly && enough < wanted) enough = 0;
        var used = PaintRules.UnitsFor(enough, _paintOpen, per);
        var cost = new Dictionary<string, int> { [PaintRules.Material] = Math.Max(used, 1) };
        if (enough == 0 || (used > 0 && Stockpile.Current?.TakeCombined(peer, cost, player.GlobalPosition) != true))
        {
            _inventory.TellMissing(peer, Stockpile.Current?.Missing(peer, cost, player.GlobalPosition));
            return (0, 0);
        }
        _paintOpen += used * per - enough;
        return (enough, used);
    }

    /// <summary>Host: neuen Anstrich an alle verteilen.</summary>
    private void SharePaint(int[] uids, int[] paints, int color)
    {
        ApplyPaint(uids, paints, color, _paintOpen);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyPaint, uids, paints, color, _paintOpen);
    }

    /// <summary>Host: so viele Flaechen hat jemand gerade gestrichen (Auftraege).</summary>
    public event Action<int>? Painted;

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyPaint(int[] uids, int[] paints, int color, int open)
    {
        _paintOpen = open;
        ClearPaintPreview();
        Vector3? at = null;
        for (var i = 0; i < Math.Min(uids.Length, paints.Length); i++)
        {
            if (!_pieces.TryGetValue(uids[i], out var piece) || NodeOf(uids[i]) is not { } node) continue;
            _pieces[uids[i]] = piece with { Paint = paints[i] };
            node.SetPaint(paints[i]);
            if (at is not null) continue;
            at = _paintTarget?.Data.Uid == uids[i] ? _paintAt : node.AimPoint;
            Acted?.Invoke(BuildAct.Painted, piece.Id, at.Value);
        }
        if (at is { } spot) Splash(spot, PaintRules.Find(GameData.Db, color)?.Color);
        QueuePosts();
        Changed?.Invoke();
    }

    /// <summary>Host an einen Nachzuegler: Rest der offenen Dose (die Farben der Teile kommen mit <see cref="ApplyAll"/>).</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyPaintOpen(int open) => _paintOpen = open;

    /// <summary>Ein paar Farbspritzer an der Stelle des Pinsels.</summary>
    private void Splash(Vector3 at, Color? color)
    {
        var t = GameData.Tuning;
        if (color is null || DisplayServer.GetName() == "headless" || GetViewport().GetCamera3D() is not { } cam || cam.GlobalPosition.DistanceTo(at) > t.F("build.feedback.range_m")) return;
        AddChild(Dust(t, at.MoveToward(cam.GlobalPosition, 0.05f), 0f, "build.paint.splash", color));
    }

    // ------------------------------------------------------------------ Test-Bot

    private int _botPaintTries;

    /// <summary><c>--bot-paint=wall_planks:PAINT_BARN_RED[:Trim],…</c>: streicht das zuletzt selbst gesetzte Teil dieser Art (Vorgabe Flaeche; <c>:all</c> = alle mit dem Roller).</summary>
    private bool BotPaintTick()
    {
        if (!CmdArgs.Has("bot-paint") || _botPaintTries++ >= 2) return false;
        var here = PlayerOf(Multiplayer.GetUniqueId())?.GlobalPosition ?? Vector3.Zero;
        foreach (var job in CmdArgs.Get("bot-paint").Split(',').Select(x => x.Split(':')).Where(x => x.Length >= 2))
            if (_pieces.Values.Where(p => p.Tag.Length == 0 && p.Id == job[0]).OrderBy(p => p.Pos.DistanceSquaredTo(here)).FirstOrDefault() is { } piece)
                RequestPaint(piece.Uid, job.Length > 2 && Enum.TryParse<PaintSlot>(job[2], true, out var slot) ? slot : PaintSlot.Face,
                    PaintRules.Find(GameData.Db, job[1])?.Index ?? 0, job.Length > 2 && job[^1] == "all");
        return true;
    }

    /// <summary>Testausgabe: gestrichene Teile und eine Pruefsumme ihrer Farben.</summary>
    public string DescribePaint()
    {
        var painted = _pieces.Values.Where(p => p.Paint != 0).OrderBy(p => p.Uid).ToList();
        return $"{painted.Count}/{painted.Aggregate(17, (sum, p) => unchecked(sum * 31 + p.Uid * 7 + p.Paint)) & 0xFFFF:x4}";
    }
}
