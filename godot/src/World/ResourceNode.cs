using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>
/// Eine Sammelstelle (Asthaufen, lose Steine …). Zustand kommt vom Host. Stellen ohne Werkzeug nimmt man mit einem
/// Tastendruck auf; Stellen mit <c>hits</c> &gt; 1 (Baum, Fels) schlaegt man, jeder Schlag gibt einen Teil des Ertrags.
/// </summary>
public partial class ResourceNode : StaticBody3D, IInteractable, IToolUser
{
    public int Index { get; private set; }
    public ResourceNodeDef Def { get; private set; } = null!;
    public bool Depleted { get; private set; }
    /// <summary>Ein Boden oder Weg liegt darueber: Die Stelle ist weg, bis er wieder abgebaut ist (rechnet jeder Peer aus den gebauten Teilen).</summary>
    public bool Covered { get; private set; }
    /// <summary>Halbe mittlere Breite des Modells, fuer <see cref="Covered"/>.</summary>
    public float Radius { get; private set; }
    /// <summary>Host: Tag, an dem die Stelle geleert wurde.</summary>
    public int DepletedDay { get; set; }
    /// <summary>Schlaege, die schon sitzen, und wie viele es insgesamt braucht (0/0 = unberuehrt). Kommt vom Host.</summary>
    public int HitsDone { get; private set; }
    public int HitsTotal { get; private set; }
    /// <summary>Host: gewuerfelter Gesamtertrag der angeschlagenen Stelle, wird ueber die Schlaege verteilt.</summary>
    public int PlannedYield { get; set; }

    private ResourceNodes _owner = null!;
    private CollisionShape3D _shape = null!;
    private Node3D _mesh = null!;
    private Vector3 _meshScale;
    private Tween? _hitTween;

    /// <summary>
    /// Name der Stelle; braucht sie ein Werkzeug, das man nicht in der Hand hat, steht es dahinter. Stellen zum Schlagen
    /// zeigen «Schlagen» und, sobald angeschlagen, den Stand.
    /// </summary>
    public string PromptText
    {
        get
        {
            var name = Tr($"WORLD_{Def.Id}".ToUpperInvariant());
            if (Def.Tool is not null && !_owner.LocalToolFits(Def))
                return string.Format(Tr("HUD_NEEDS_TOOL"), name, Tr($"EQUIPMENT_{Def.Tool}".ToUpperInvariant()));
            if (!Repeat) return name;
            return HitsTotal > 0 ? string.Format(Tr("NODE_HIT_PROGRESS"), name, HitsDone, HitsTotal) : string.Format(Tr("NODE_HIT"), name);
        }
    }
    /// <summary>Halten nur noch, wo es gewollt ist (Angelstelle); Stellen zum Schlagen haben keine Haltedauer.</summary>
    public float HoldTimeS => Def.Hits > 1 ? 0f : Def.TimeS;
    /// <summary>Schlagen, sobald man das passende Werkzeug hat; ohne Werkzeug genuegt ein Druck fuer den Hinweis des Hosts.</summary>
    public bool Repeat => Def.Hits > 1 && _owner.LocalToolFits(Def);
    public string? ToolId => Def.Tool is null ? null : _owner.LocalBestTool(Def);
    public bool Available => !Depleted && !Covered;
    public void Interact() => _owner.RequestGather(Index);

    public void Setup(ResourceNodes owner, int index, ResourceNodeDef def, Vector3 size, Color color, string model)
    {
        _owner = owner;
        Index = index;
        Def = def;
        Name = $"{def.Id}_{index}";
        CollisionLayer = Interactor.InteractLayer;
        CollisionMask = 0;
        Radius = (size.X + size.Z) / 4f;
        var up = Vector3.Up * (size.Y / 2f);
        _shape = new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = up };
        _mesh = ModelLib.Visual(model, size, color);
        _meshScale = _mesh.Scale;
        AddChild(_shape);
        AddChild(_mesh);
    }

    public void SetDepleted(bool depleted)
    {
        Depleted = depleted;
        // Leer oder nachgewachsen: in beiden Faellen beginnt das Schlagen wieder vorne.
        SetHits(0, 0);
        PlannedYield = 0;
        Show();
    }

    public void SetCovered(bool covered)
    {
        if (Covered == covered) return;
        Covered = covered;
        Show();
    }

    private new void Show()
    {
        _mesh.Visible = Available;
        _shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, !Available);
    }

    public void SetHits(int done, int total)
    {
        HitsDone = done;
        HitsTotal = total;
    }

    /// <summary>Rueckmeldung beim Schlag: Das Modell staucht sich kurz und federt zurueck (nur Darstellung).</summary>
    public void PlayHit()
    {
        var t = GameData.Tuning;
        var (squash, time) = (t.F("interact.hit_squash"), t.F("interact.hit_anim_s"));
        if (Def.Material is "wood" or "stone") Audio.AudioService.Current?.PlayWorld(Def.Material == "wood" ? "chop" : "pick", GlobalPosition, t.F("tools.swing.hit_s"));
        _hitTween?.Kill();
        _mesh.Scale = _meshScale;
        if (!IsInsideTree() || squash <= 0f || time <= 0f) return;
        var pressed = new Vector3(_meshScale.X * (1f + squash), _meshScale.Y * (1f - squash), _meshScale.Z * (1f + squash));
        _hitTween = CreateTween();
        _hitTween.TweenProperty(_mesh, "scale", pressed, time * 0.3f).SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.Out);
        _hitTween.TweenProperty(_mesh, "scale", _meshScale, time * 0.7f).SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
    }
}
