using Godot;

namespace SmokeSpotters.UI;

/// <summary>
/// Hauptmenue mit Kamerafahrten statt UI-Wechsel:
/// Spielen -> Kamera faehrt zur Wanderkarten-Tafel (Spielstaende als Pins),
/// Einstellungen -> Kamera auf den Turmbalkon, Credits -> Kamera dreht zur Rauchsaeule, Credits steigen auf.
/// </summary>
public partial class MainMenu : Node3D
{
    [Export] public float FlyTime = 1.8f;
    [Export] public float CreditsRiseTime = 28f;

    private Camera3D _cam = null!;
    private Transform3D _home;
    private Control _mainButtons = null!;
    private Control _settingsPanel = null!;
    private Button _back = null!;
    private Label3D _credits = null!;
    private Vector3 _creditsStart;
    private Tween? _tween;

    public override void _Ready()
    {
        _cam = GetNode<Camera3D>("MenuCam");
        _home = _cam.GlobalTransform;
        _mainButtons = GetNode<Control>("UI/Root/Menu");
        _settingsPanel = GetNode<Control>("UI/Root/SettingsPanel");
        _back = GetNode<Button>("UI/Root/Back");
        _credits = GetNode<Label3D>("CreditsColumn/CreditsText");
        _creditsStart = _credits.Position;

        GetNode<Button>("UI/Root/Menu/Play").Pressed += () => FlyTo("Targets/Cam_Saves", showSettings: false);
        GetNode<Button>("UI/Root/Menu/Settings").Pressed += () => FlyTo("Targets/Cam_Settings", showSettings: true);
        GetNode<Button>("UI/Root/Menu/Credits").Pressed += ShowCredits;
        GetNode<Button>("UI/Root/Menu/Quit").Pressed += () => GetTree().Quit();
        _back.Pressed += FlyHome;
        _back.Visible = false;
        _settingsPanel.Visible = false;
        _credits.Visible = false;
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (e.IsActionPressed("ui_cancel") && _back.Visible) FlyHome();
    }

    private void FlyTo(string targetPath, bool showSettings)
    {
        var target = GetNode<Node3D>(targetPath).GlobalTransform;
        StartFlight(target, onDone: () =>
        {
            _back.Visible = true;
            _settingsPanel.Visible = showSettings;
            _back.GrabFocus();
        });
        _mainButtons.Visible = false;
    }

    private void ShowCredits()
    {
        _credits.Position = _creditsStart;
        _credits.Visible = true;
        FlyTo("Targets/Cam_Credits", showSettings: false);
        var rise = CreateTween();
        rise.TweenProperty(_credits, "position:y", _creditsStart.Y + 70f, CreditsRiseTime);
    }

    private void FlyHome()
    {
        _back.Visible = false;
        _settingsPanel.Visible = false;
        StartFlight(_home, onDone: () =>
        {
            _mainButtons.Visible = true;
            _credits.Visible = false;
            GetNode<Button>("UI/Root/Menu/Play").GrabFocus();
        });
    }

    private void StartFlight(Transform3D target, System.Action onDone)
    {
        _tween?.Kill();
        var from = _cam.GlobalTransform;
        _tween = CreateTween().SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.InOut);
        // Ueber einen leicht erhoehten Bogen fliegen, Rotation per Quaternion-Slerp
        _tween.TweenMethod(Callable.From<float>(t =>
        {
            var pos = from.Origin.Lerp(target.Origin, t) + Vector3.Up * Mathf.Sin(t * Mathf.Pi) * 4f;
            var rot = from.Basis.GetRotationQuaternion().Slerp(target.Basis.GetRotationQuaternion(), t);
            _cam.GlobalTransform = new Transform3D(new Basis(rot), pos);
        }), 0f, 1f, FlyTime);
        _tween.TweenCallback(Callable.From(onDone));
    }
}
