using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.UI;

/// <summary>
/// Spiel-HUD (Knoten <c>Hud</c> der Spielszene; der Klassenname ist historisch). Wenig Text, einheitlicher Stil
/// (<see cref="HudTheme"/>): oben links Tag, Uhr und Gefahr, oben rechts Rang, Vertrauen, Gutschriften und der
/// Auftrag, unten links die Saettigung, unten Mitte die Hotbar mit Meldungen darueber, unter dem Fadenkreuz der
/// Interaktions-Hinweis. Das Inventar-Fenster (Tab) steht in <c>DebugHud.Inventory.cs</c>, Zugang von aussen ueber <see cref="Hud"/>.
/// Nur Debug-Builds zeigen zusaetzlich eine kleine Zeile mit Rolle, Build, Position und fps.
/// </summary>
public partial class DebugHud : CanvasLayer
{
    private const float DebugRefreshS = 0.25f;

    private Control _root = null!;
    private PanelContainer _promptPill = null!;
    private Label _promptKey = null!;
    private Label _prompt = null!;
    private ProgressBar _hold = null!;
    private PanelContainer _noticePill = null!;
    private Label _notice = null!;
    private InventoryService _inventory = null!;
    private float _debugTimer;
    private float _noticeLeft;
    private ColorRect _dim = null!;
    private PanelContainer _sleepPill = null!;
    private Label _sleep = null!;
    private Fires.EconomyService _economy = null!;
    private Fires.FireSystem _fires = null!;
    private Node _players = null!;
    private PlayerController? _me;
    private bool _storageNear;
    private bool _oldHotbarHidden;

    public override void _Ready()
    {
        HudTheme.Load(GameData.Tuning);
        var root = _root = new Control { MouseFilter = Control.MouseFilterEnum.Ignore, Theme = HudTheme.Build() };
        root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(root);

        _economy = GetNode<Fires.EconomyService>("../Economy");
        _fires = GetNode<Fires.FireSystem>("../Fires");
        _inventory = GetNode<InventoryService>("../Inventory");
        _players = GetNode("../Players");

        // Wer schlaeft, sieht fast schwarz.
        _dim = new ColorRect { Color = new Color(0.03f, 0.02f, 0.02f, 0.88f), Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _dim.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_dim);

        var dot = new ColorRect
        {
            Color = new Color(HudTheme.Ink, 0.7f),
            CustomMinimumSize = new Vector2(HudTheme.CrosshairPx, HudTheme.CrosshairPx),
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        dot.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center, Control.LayoutPresetMode.KeepSize);
        root.AddChild(dot);

        SetupPrompt(root);
        SetupClock(root);
        SetupStatus(root);
        SetupSurvival(root);
        SetupHotbar(root);

        // Schlafzeile (und «Verbindung wird hergestellt») als Pille oben in der Mitte
        _sleepPill = HudTheme.MakePanel(root, HudTheme.Pill());
        _sleepPill.Visible = false;
        _sleepPill.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.CenterTop, Control.LayoutPresetMode.Minsize, HudTheme.Margin);
        _sleepPill.GrowHorizontal = Control.GrowDirection.Both;
        _sleep = Text(_sleepPill, HudTheme.FontPx);

        _inventory.Changed += RefreshBackpack;
        if (Stockpile.Current is { } storage) storage.Changed += RefreshBackpack;
        _inventory.Notice += ShowNotice;
        SetupDuty(root);
        SetupOrders(root);
        SetupCraft(root);
        SetupQuests();
        SetupFaint(root);
        SetupBinoculars(root);
        SetupInventory(root);
        RefreshBackpack();
        RefreshStatus();
    }

    public override void _ExitTree() => Hud.Detach(this);

    /// <summary>Zeile in der HUD-Schrift (creme mit Schatten), mittig.</summary>
    private static Label Text(Control parent, int size) => HudTheme.MakeLabel(parent, size);

    /// <summary>Text setzen und die Zeile nur zeigen, wenn sie etwas sagt (leere Zeilen brauchen sonst Platz).</summary>
    private static void SetLine(Label label, string text)
    {
        label.Text = text;
        label.Visible = text.Length > 0;
    }

    /// <summary>Hinweis unter dem Fadenkreuz: Pille mit Tastenkappe und Ziel, darunter ein schmaler Haltebalken.</summary>
    private void SetupPrompt(Control root)
    {
        var box = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        box.SetAnchorsPreset(Control.LayoutPreset.Center);
        box.GrowHorizontal = Control.GrowDirection.Both;
        box.OffsetTop = HudTheme.PromptTop;
        root.AddChild(box);

        _promptPill = HudTheme.MakePanel(box, HudTheme.Pill());
        _promptPill.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        _promptPill.Visible = false;
        var col = HudTheme.MakeColumn(_promptPill, HudTheme.Gap / 2);
        var row = HudTheme.MakeRow(col);
        row.Alignment = BoxContainer.AlignmentMode.Center;
        var cap = HudTheme.Flat(new Color(HudTheme.Ink, 0.12f), HudTheme.Corner, HudTheme.Gap, 0);
        cap.BorderColor = HudTheme.PanelBorder;
        cap.SetBorderWidthAll(HudTheme.Border);
        _promptKey = HudTheme.MakeLabel(HudTheme.MakePanel(row, cap), HudTheme.FontSmallPx, HudTheme.Accent);
        _promptKey.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _prompt = Text(row, HudTheme.FontPx);
        _hold = HudTheme.MakeBar(col, HudTheme.HoldBarSize, HudTheme.Accent, out _);
        _hold.SizeFlagsHorizontal = Control.SizeFlags.Fill;
        _hold.Visible = false;
    }

    private void RefreshBackpack()
    {
        RefreshHotbar();
        RefreshWeight();
        RefreshStorageLine();
        RefreshStatus();
        RefreshActiveTab();
    }

    private void ShowNotice(string text)
    {
        _notice.Text = text;
        _noticePill.Visible = text.Length > 0;
        _noticeLeft = GameData.Tuning.F("interact.notice_s");
    }

    private void RefreshInteraction(double delta)
    {
        if ((Stockpile.Current?.LocalNear ?? false) != _storageNear) { _storageNear = !_storageNear; RefreshStorageLine(); }
        if (_noticeLeft > 0f && (_noticeLeft -= (float)delta) <= 0f) _noticePill.Visible = false;

        var sleep = World.SleepService.Current;
        _dim.Visible = sleep?.LocalSleeping == true;
        var line = sleep is null || sleep.Sleeping == 0 ? ""
            : (sleep.LocalSleeping ? Tr("HUD_SLEEPING") + " · " : "") + string.Format(Tr("HUD_SLEEPERS"), sleep.Sleeping, sleep.Total);
        if (line.Length == 0 && _me is null && NetSession.Instance.Role == NetRole.Client) line = Tr("HUD_CONNECTING");
        _sleep.Text = line;
        _sleepPill.Visible = line.Length > 0;

        var interactor = _me?.GetNodeOrNull<Interactor>("Interactor");
        var target = interactor?.Target;
        _promptPill.Visible = target is not null;
        if (target is null) return;
        _promptKey.Text = KeyName(InputSetup.Interact);
        _prompt.Text = target.PromptText;
        _hold.Visible = target.HoldTimeS > 0f && interactor!.Progress > 0f;
        _hold.Value = interactor!.Progress;
    }

    private static string KeyName(string action) =>
        InputMap.ActionGetEvents(action).OfType<InputEventKey>().Select(k => OS.GetKeycodeString(k.PhysicalKeycode)).FirstOrDefault() ?? "?";

    public override void _Process(double delta)
    {
        _me = _players.GetChildren().OfType<PlayerController>().FirstOrDefault(p => p.IsLocal);
        // Die alte Text-Hotbar des ToolService ist durch die Platz-Hotbar ersetzt.
        if (!_oldHotbarHidden && ToolService.Current?.GetNodeOrNull<CanvasLayer>("Hotbar") is { } old)
        {
            old.Visible = false;
            _oldHotbarHidden = true;
        }
        RefreshInteraction(delta);
        RefreshClock();
        RefreshDuty(delta);
        RefreshQuests(delta);
        RefreshFaint(delta);
        RefreshBinoculars();
        RefreshHotbarFrame(delta);
        RefreshDebug(delta);
    }

    /// <summary>Debug-Zeile unter der Uhr: Rolle, Spielerzahl, Build, fps, Position, Ausdauer, Zeitraffer.</summary>
    private void RefreshDebug(double delta)
    {
        if (!_debug.Visible) return;
        _debugTimer -= (float)delta;
        if (_debugTimer > 0f) return;
        _debugTimer = DebugRefreshS;

        var session = NetSession.Instance;
        var role = session.IsSolo ? "Solo" : session.Role.ToString();
        var text = $"{role} · {_players.GetChildCount()} Spieler · Build {BuildInfo.Build} · {Engine.GetFramesPerSecond():0} fps";
        var time = TimeService.Instance;
        if (time.Running && !Mathf.IsEqualApprox(time.TimeScale, 1f)) text += $" · x{time.TimeScale:0.#}";
        if (_me is not null)
        {
            var p = _me.GlobalPosition;
            text += $"\nPos {p.X:0.0} / {p.Y:0.0} / {p.Z:0.0} · Ausdauer {_me.Stamina:0}";
        }
        _debug.Text = text;
    }
}
