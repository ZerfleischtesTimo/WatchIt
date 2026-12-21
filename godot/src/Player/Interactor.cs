using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Player;

/// <summary>
/// Blickstrahl des lokalen Spielers: findet das <see cref="IInteractable"/> im Fadenkreuz und zaehlt die Haltedauer
/// der Interaktionstaste. Haengt nur am lokalen Spieler.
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

    public override void _Ready() => _player = GetParent<PlayerController>();

    public override void _PhysicsProcess(double delta)
    {
        var target = Find();
        if (!ReferenceEquals(target, Target))
        {
            Target = target;
            Reset();
        }

        var bot = CmdArgs.Has("bot");
        var holding = bot
            ? CmdArgs.Has("bot-gather") || CmdArgs.Has("bot-sleep")
            : Input.MouseMode == Input.MouseModeEnum.Captured && Input.IsActionPressed(InputSetup.Interact);
        if (Target is null || !holding)
        {
            // Der Bot haelt dauernd: erst ein neues Ziel loest wieder aus.
            if (!bot || Target is null) Reset();
            return;
        }
        if (_fired) return;

        _held += (float)delta;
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
        var hit = _player.GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (hit.Count == 0) return null;
        return hit["collider"].AsGodotObject() is IInteractable { Available: true } found ? found : null;
    }
}
