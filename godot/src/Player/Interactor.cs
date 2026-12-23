using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Player;

/// <summary>
/// Blickstrahl des lokalen Spielers: findet das <see cref="IInteractable"/> im Fadenkreuz und zaehlt die Haltedauer
/// der Interaktionstaste (0 = ein Druck genuegt; gehalten sammelt man im Vorbeigehen alles auf, was man anschaut).
/// Ziele mit <see cref="IInteractable.Repeat"/> werden geschlagen statt gehalten. Haengt nur am lokalen Spieler.
/// </summary>
public partial class Interactor : Node
{
    public const uint InteractLayer = 1 << 2; // Physik-Layer 3 "interactable"
    private const uint WorldLayer = 1;

    public IInteractable? Target { get; private set; }
    /// <summary>Fortschritt der Halte-Aktion, 0 bis 1.</summary>
    public float Progress { get; private set; }

    private PlayerController _player = null!;
    private float _held;
    private bool _fired;
    private float _hitWait;

    public override void _Ready()
    {
        _player = GetParent<PlayerController>();
        AddToGroup("local_interactor");
    }

    private float _botMarkWait;
    private float _botRetry;

    /// <summary>Test-Bot: solange ein unmarkierter Rauch bekannt ist und er hinschaut, jede Sekunde einmal markieren.</summary>
    private bool BotShouldMark(Fires.FireSystem fires, float dt)
    {
        _botMarkWait -= dt;
        if (_botMarkWait > 0f || !_player.BotAimed || !fires.Fires.Any(f => !f.Marked && !f.Reported)) return false;
        _botMarkWait = 1f;
        return true;
    }

    public override void _PhysicsProcess(double delta)
    {
        // Rauch in Blickrichtung markieren (GDD Kap. 03). Der Test-Bot markiert einmal, sobald ein Brand bekannt ist.
        var fires = Fires.FireSystem.Current;
        if (fires is not null && (CmdArgs.Has("bot")
                ? CmdArgs.Has("bot-report") && BotShouldMark(fires, (float)delta)
                : Input.MouseMode == Input.MouseModeEnum.Captured && Input.IsActionJustPressed(InputSetup.Mark)))
            fires.RequestMark();

        // Mit einem Bauplan in der Hand zaehlt nur das Setzen: kein Hinweis, kein E auf Dinge dahinter. Im Sitzen ebenso.
        var target = Build.BuildService.Current is { Busy: true } || _player.NetSeated || Photo.PhotoService.AtViewfinder(_player) ? null : Find(); // im Sitzen: E steht auf; im Sucher loest die Maustaste aus
        if (!ReferenceEquals(target, Target))
        {
            Target = target;
            Reset();
        }

        // Schlagen (IInteractable.Repeat): Die Abklingzeit laeuft immer weiter, auch ohne Ziel und beim Zielwechsel.
        if (_hitWait > 0f) _hitWait -= (float)delta;
        var bot = CmdArgs.Has("bot");
        var captured = Input.MouseMode == Input.MouseModeEnum.Captured;
        if (Target is { Repeat: true })
        {
            // Der Test-Bot schlaegt von selbst im Takt; sonst Interagieren oder linke Maustaste, gehalten = weiter im Takt.
            var striking = bot ? CmdArgs.Has("bot-gather") || CmdArgs.Has("bot-fell") : captured && (Input.IsActionPressed(InputSetup.Interact) || Input.IsActionPressed(InputSetup.Use));
            if (!striking || _hitWait > 0f) return;
            _hitWait = GameData.Tuning.F("interact.hit_cooldown_s");
            _player.Swing();
            Target.Interact();
            return;
        }

        var holding = bot
            ? CmdArgs.Has("bot-gather") || CmdArgs.Has("bot-sleep") || CmdArgs.Has("bot-repair") || CmdArgs.Has("bot-store") || CmdArgs.Has("bot-campfire") || CmdArgs.Has("bot-checkin") || CmdArgs.Has("bot-order") || CmdArgs.Has("bot-open-drop") || (CmdArgs.Has("bot-report") && fires is not null && fires.Fires.Any(f => f.Marked && !f.Reported))
            : captured && Input.IsActionPressed(InputSetup.Interact);
        if (Target is null || !holding)
        {
            // Der Bot haelt dauernd: erst ein neues Ziel loest wieder aus.
            if (!bot || Target is null) Reset();
            return;
        }
        if (_fired)
        {
            // Test-Bot am Lager: Der Host kann die erste Anfrage ablehnen (seine Kopie der Position hinkt nach dem
            // Beitritt kurz nach). Darum alle zwei Sekunden noch einmal, solange noch etwas im Rucksack liegt.
            if (bot && (CmdArgs.Has("bot-store") || CmdArgs.Has("bot-gather")) && (_botRetry += (float)delta) > 2f) { _botRetry = 0f; Reset(); }
            return;
        }

        // Tests duerfen lange Halte-Aktionen abkuerzen (der Host prueft die Dauer noch nicht).
        _held += (float)delta / (bot ? CmdArgs.GetFloat("bot-hold-scale", 1f) : 1f);
        Progress = Target.HoldTimeS > 0f ? Mathf.Clamp(_held / Target.HoldTimeS, 0f, 1f) : 1f;
        if (_held < Target.HoldTimeS) return;
        _fired = true;
        Target.Interact();
    }

    private void Reset()
    {
        _held = 0f;
        Progress = 0f;
        _fired = false;
    }

    private IInteractable? Find()
    {
        var cam = _player.Camera;
        var from = cam.GlobalPosition;
        var to = from - cam.GlobalBasis.Z * GameData.Tuning.F("interact.range_m");
        var query = PhysicsRayQueryParameters3D.Create(from, to, WorldLayer | InteractLayer);
        // Wer in einem Interaktions-Quader steht (Reparaturstelle am Treppenantritt, Asthaufen), trifft ihn trotzdem.
        query.HitFromInside = true;
        var hit = _player.GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (hit.Count > 0)
        {
            var collider = hit["collider"].AsGodotObject();
            // Blick in eine Fensteroeffnung meint das Fenster, nicht die Wand darum (BuildService.InsertAt).
            if (collider is Build.BuiltPiece piece && Build.BuildService.Current is { } build)
                collider = build.InsertAt(piece, hit["position"].AsVector3());
            if (collider is IInteractable { Available: true } found) return found;
            if (World.TreeFelling.Current?.RockHit(collider) is { } rock) return rock;
        }
        return Assist(cam, from, hit.Count > 0 ? from.DistanceTo(hit["position"].AsVector3()) : float.MaxValue);
    }

    private SphereShape3D? _assistShape;

    /// <summary>Zielhilfe: Trifft der Strahl nichts Brauchbares, gilt die Stelle, die am naechsten an der Blickrichtung liegt
    /// (innerhalb interact.assist_deg und interact.assist_range_m). Kleine Dinge am Boden muss man so nicht genau anvisieren.
    /// Was hinter einer Wand liegt (Strahl endet vorher), zaehlt nicht.</summary>
    private IInteractable? Assist(Camera3D cam, Vector3 from, float blockedAt)
    {
        var t = GameData.Tuning;
        float range = t.F("interact.assist_range_m");
        _assistShape ??= new SphereShape3D();
        _assistShape.Radius = range;
        var q = new PhysicsShapeQueryParameters3D { Shape = _assistShape, Transform = new Transform3D(Basis.Identity, from), CollisionMask = InteractLayer };
        var dir = -cam.GlobalBasis.Z;
        float best = Mathf.Cos(Mathf.DegToRad(t.F("interact.assist_deg")));
        IInteractable? pick = null;
        foreach (var r in _player.GetWorld3D().DirectSpaceState.IntersectShape(q, 16))
        {
            if (r["collider"].AsGodotObject() is not Node3D node || node is not IInteractable { Available: true } cand) continue;
            if (node is Build.BuiltPiece piece && piece.Reach > t.F("interact.assist_max_reach_m")) continue; // ein Sonnensegel meint man nicht, wenn man auf den Rasen darunter schaut
            var to = node.GlobalPosition - from;
            float dist = to.Length();
            if (dist < 0.01f || dist > range || dist > blockedAt + t.F("interact.assist_block_slack_m")) continue;
            float dot = to.Normalized().Dot(dir);
            if (dot <= best) continue;
            best = dot;
            pick = cand;
        }
        return pick;
    }
}
