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
/// Die kleine Debug-Zeile (Rolle, Build, Position, fps) ist normal aus: an mit <c>--debug-hud</c>, <c>hud.debug_line</c>
/// oder dem Schalter im Admin-Panel (<see cref="Hud.DebugLine"/>).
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
    private HudGlyph _promptMouse = null!;
    private HBoxContainer _hitDots = null!;
    private int _dotsDone = -1, _dotsTotal = -1;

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
        Debug.PerfToggles.AttachIfRequested(this);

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
        SetupBuildHelp(root);
        SetupInventory(root);
        RefreshBackpack();
        RefreshStatus();
    }

    public override void _ExitTree() => Hud.Detach(this);

    /// <summary>Debug-Zeile unter der Uhr an oder aus (Admin-Panel).</summary>
    internal bool DebugLineVisible
    {
        get => _debug.Visible;
        set
        {
            _debug.Visible = value;
            _debugTimer = 0f;
        }
    }

    /// <summary>Zeile in der HUD-Schrift (creme mit Schatten), mittig.</summary>
    private static Label Text(Control parent, int size) => HudTheme.MakeLabel(parent, size);

    /// <summary>Text setzen und die Zeile nur zeigen, wenn sie etwas sagt (leere Zeilen brauchen sonst Platz).</summary>
    private static void SetLine(Label label, string text)
    {
        label.Text = text;
        label.Visible = text.Length > 0;
    }

    /// <summary>
    /// Hinweis unter dem Fadenkreuz: Pille mit Tastenkappe und Ziel, darunter ein schmaler Haltebalken. Ziele zum Schlagen
    /// (<see cref="IInteractable.Repeat"/>) zeigen zusaetzlich das Maus-Zeichen (linke Taste) und den Stand als Punkte.
    /// </summary>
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
        _promptMouse = HudGlyph.Make(row, HudGlyph.Kind.Mouse, HudTheme.Accent, HudTheme.GlyphPx + HudTheme.Gap / 2);
        _promptMouse.Visible = false;
        _promptKey = HudTheme.MakeKeyCap(row, "");
        _prompt = Text(row, HudTheme.FontPx);
        _prompt.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _hitDots = HudTheme.MakeRow(col, HudTheme.Gap / 2);
        _hitDots.Alignment = BoxContainer.AlignmentMode.Center;
        _hitDots.Visible = false;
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
        // Unter einer offenen Liste (Kochen, Herstellen, Bestellen) oder dem Inventar stoert der Hinweis.
        _promptPill.Visible = target is not null && !Hud.InventoryOpen && Build.CraftService.Current?.MenuOpen != true && Items.OrderService.Current?.MenuOpen != true;
        if (target is null) return;
        _promptKey.Text = KeyName(InputSetup.Interact);
        _promptMouse.Visible = target.Repeat;
        // Stellen zum Schlagen: der Stand steht als Punkte darunter, nicht als «(2/4)» im Text.
        if (target is World.ResourceNode { Repeat: true } node)
        {
            _prompt.Text = string.Format(Tr("NODE_HIT"), Tr($"WORLD_{node.Def.Id}".ToUpperInvariant()));
            ShowHitDots(node.HitsDone, node.HitsTotal);
        }
        else
        {
            _prompt.Text = target.PromptText;
            ShowHitDots(0, 0);
        }
        _hold.Visible = target.HoldTimeS > 0f && interactor!.Progress > 0f;
        _hold.Value = interactor!.Progress;
    }

    /// <summary>Punkte fuer Schlaege: gefuellt = sitzt schon, leer = fehlt noch. 0 Schlaege insgesamt = keine Punkte.</summary>
    private void ShowHitDots(int done, int total)
    {
        _hitDots.Visible = total > 0;
        if (done == _dotsDone && total == _dotsTotal) return;
        (_dotsDone, _dotsTotal) = (done, total);
        foreach (var child in _hitDots.GetChildren())
        {
            _hitDots.RemoveChild(child);
            child.QueueFree();
        }
        for (var i = 0; i < total; i++)
        {
            var dot = new Panel { CustomMinimumSize = new Vector2(HudTheme.HitDotPx, HudTheme.HitDotPx), MouseFilter = Control.MouseFilterEnum.Ignore };
            var box = HudTheme.Flat(i < done ? HudTheme.Accent : new Color(HudTheme.InkDim, 0.3f), HudTheme.HitDotPx / 2);
            box.BorderColor = i < done ? HudTheme.Accent : HudTheme.PanelBorder;
            box.SetBorderWidthAll(HudTheme.Border);
            dot.AddThemeStyleboxOverride("panel", box);
            _hitDots.AddChild(dot);
        }
    }

    private static string KeyName(string action) =>
        InputMap.ActionGetEvents(action).OfType<InputEventKey>().Select(k => OS.GetKeycodeString(k.PhysicalKeycode)).FirstOrDefault() ?? "?";

    public override void _Process(double delta)
    {
        _me = _players.GetChildren().OfType<PlayerController>().FirstOrDefault(p => p.IsLocal);
        RefreshInteraction(delta);
        RefreshClock();
        RefreshDuty(delta);
        RefreshQuests(delta);
        RefreshFaint(delta);
        RefreshBinoculars();
        RefreshHotbarFrame(delta);
        RefreshBuildHelp();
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
