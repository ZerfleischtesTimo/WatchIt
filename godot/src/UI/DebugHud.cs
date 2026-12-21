using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.UI;

/// <summary>
/// Vorlaeufige Anzeige im Spiel. Nur Debug-Builds: Rolle, Spielerzahl, Build, Position, Ausdauer, fps.
/// Immer: Fadenkreuz-Punkt, Interaktions-Hinweis mit Haltebalken, Rucksack und kurze Meldungen.
/// Wird vom Logbuch-HUD (GDD Kap. 10) abgeloest.
/// </summary>
public partial class DebugHud : CanvasLayer
{
    private const float RefreshS = 0.25f;

    private Label _label = null!;
    private Label _prompt = null!;
    private Label _backpack = null!;
    private Label _notice = null!;
    private ProgressBar _hold = null!;
    private InventoryService _inventory = null!;
    private float _timer;
    private float _noticeLeft;
    private ColorRect _dim = null!;
    private Label _sleep = null!;
    private Label _status = null!;
    private Fires.EconomyService _economy = null!;
    private Fires.FireSystem _fires = null!;
    private Label _goal = null!;
    private bool _storageNear;

    public override void _Ready()
    {
        var root = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(root);

        // Wer schlaeft, sieht fast schwarz (die Tagesbilanz-Blende folgt mit dem Logbuch).
        _dim = new ColorRect { Color = new Color(0.03f, 0.02f, 0.02f, 0.88f), Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _dim.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_dim);

        _label = new Label
        {
            Position = new Vector2(16, 12),
            MouseFilter = Control.MouseFilterEnum.Ignore,
            Visible = OS.IsDebugBuild(),
        };
        _label.AddThemeColorOverride("font_color", new Color(0.97f, 0.93f, 0.85f, 0.85f));
        _label.AddThemeColorOverride("font_shadow_color", new Color(0.1f, 0.06f, 0.04f, 0.6f));
        _label.AddThemeFontSizeOverride("font_size", 16);
        root.AddChild(_label);

        var dot = new ColorRect
        {
            Color = new Color(0.97f, 0.93f, 0.85f, 0.7f),
            CustomMinimumSize = new Vector2(4, 4),
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        dot.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center, Control.LayoutPresetMode.KeepSize);
        root.AddChild(dot);

        // Hinweis und Haltebalken knapp unter dem Fadenkreuz
        var box = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore, Alignment = BoxContainer.AlignmentMode.Begin };
        box.SetAnchorsPreset(Control.LayoutPreset.Center);
        box.GrowHorizontal = Control.GrowDirection.Both;
        box.OffsetTop = 24;
        root.AddChild(box);
        _prompt = Text(box, 20);
        _hold = new ProgressBar
        {
            MinValue = 0, MaxValue = 1, ShowPercentage = false, Visible = false,
            CustomMinimumSize = new Vector2(220, 14), MouseFilter = Control.MouseFilterEnum.Ignore,
            SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter,
        };
        box.AddChild(_hold);
        _notice = Text(box, 18);

        _backpack = Text(root, 16);
        _backpack.HorizontalAlignment = HorizontalAlignment.Left;
        _backpack.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.BottomLeft, Control.LayoutPresetMode.Minsize, 16);
        _backpack.GrowVertical = Control.GrowDirection.Begin;

        _sleep = Text(root, 20);
        _sleep.SetAnchorsPreset(Control.LayoutPreset.CenterTop);
        _sleep.GrowHorizontal = Control.GrowDirection.Both;
        _sleep.OffsetTop = 72;

        // Rang, Vertrauen, Gutschriften und markierte Raeuche oben rechts
        _status = Text(root, 16);
        _status.HorizontalAlignment = HorizontalAlignment.Right;
        _status.SetAnchorsPreset(Control.LayoutPreset.TopRight);
        _status.GrowHorizontal = Control.GrowDirection.Begin;
        _status.OffsetRight = -16;
        _status.OffsetTop = 12;
        _economy = GetNode<Fires.EconomyService>("../Economy");
        _fires = GetNode<Fires.FireSystem>("../Fires");
        _economy.Changed += RefreshStatus;
        _fires.Changed += RefreshStatus;
        RefreshStatus();

        // Zielzeile oben in der Mitte: Fortschritt der Turm-Reparatur und Turmstufe
        _goal = Text(root, 16);
        _goal.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.CenterTop, Control.LayoutPresetMode.Minsize);
        _goal.GrowHorizontal = Control.GrowDirection.Both;
        _goal.OffsetTop = 12;
        if (Build.TowerRepair.Current is { } repair) repair.Changed += RefreshGoal;
        RefreshGoal();

        _inventory = GetNode<InventoryService>("../Inventory");
        _inventory.Changed += RefreshBackpack;
        if (Stockpile.Current is { } storage) storage.Changed += RefreshBackpack;
        _inventory.Notice += ShowNotice;
        RefreshBackpack();
        SetupDuty(root);
        SetupOrders(root);
        SetupCraft(root);
        SetupQuests(root);
        SetupSurvival(root);
        SetupFaint(root);
        SetupBinoculars(root);
    }

    private static Label Text(Control parent, int size)
    {
        var label = new Label { MouseFilter = Control.MouseFilterEnum.Ignore, HorizontalAlignment = HorizontalAlignment.Center };
        label.AddThemeColorOverride("font_color", new Color(0.97f, 0.93f, 0.85f, 0.95f));
        label.AddThemeColorOverride("font_shadow_color", new Color(0.1f, 0.06f, 0.04f, 0.7f));
        label.AddThemeFontSizeOverride("font_size", size);
        parent.AddChild(label);
        return label;
    }

    private void RefreshStatus()
    {
        var lines = _fires.MarkedForHud().Select(m => string.Format(Tr("HUD_MARKED"), Tr($"WORLD_{m.Sector}"), m.Bearing));
        var rank = Tr($"PROGRESSION_{_economy.Rank.Id}".ToUpperInvariant());
        _status.Text = string.Join("\n", lines.Prepend(string.Format(Tr("HUD_STATUS"), rank, _economy.Trust, _economy.Credits)));
    }

    private void RefreshGoal() =>
        _goal.Text = Build.TowerRepair.Current is { Total: > 0 } repair
            ? string.Format(Tr("HUD_TOWER_GOAL"), repair.DoneCount, repair.Total, repair.Stage) : "";

    private void RefreshBackpack()
    {
        var db = GameData.Db;
        var lines = _inventory.Local.Items.OrderBy(kv => kv.Key).Select(kv => $"{kv.Value} {Tr(Inventory.Info(db, kv.Key).NameKey)}");
        _backpack.Text = string.Join("\n", lines.Prepend(string.Format(Tr("HUD_BACKPACK"), $"{_inventory.LocalWeight:0.#}", $"{_inventory.Capacity:0.#}")));
        _backpack.Text += StorageLine();
        _backpack.Text += OrdersLine();
    }

    /// <summary>Lagerzeile unter dem Rucksack, nur in der Naehe des Lagers: «Lager 2/8: 6 Holz · 3 Bretter».</summary>
    private string StorageLine()
    {
        if (!_storageNear || Stockpile.Current is not { } storage) return "";
        var items = storage.Stock.OrderBy(kv => kv.Key).Select(kv => $"{kv.Value} {Tr(Inventory.Info(GameData.Db, kv.Key).NameKey)}").ToList();
        return "\n" + string.Format(Tr("HUD_STORAGE"), storage.UsedSlots, storage.Slots, items.Count == 0 ? Tr("HUD_STORAGE_EMPTY") : string.Join(" · ", items));
    }

    private void ShowNotice(string text)
    {
        _notice.Text = text;
        _noticeLeft = GameData.Tuning.F("interact.notice_s");
    }

    private void RefreshInteraction(double delta)
    {
        if ((Stockpile.Current?.LocalNear ?? false) != _storageNear) { _storageNear = !_storageNear; RefreshBackpack(); }
        if (_noticeLeft > 0f && (_noticeLeft -= (float)delta) <= 0f) _notice.Text = "";
        var sleep = World.SleepService.Current;
        _dim.Visible = sleep?.LocalSleeping == true;
        _sleep.Text = sleep is null || sleep.Sleeping == 0 ? ""
            : (sleep.LocalSleeping ? Tr("HUD_SLEEPING") + " · " : "") + string.Format(Tr("HUD_SLEEPERS"), sleep.Sleeping, sleep.Total);
        var interactor = GetNode("../Players").GetChildren().OfType<PlayerController>().FirstOrDefault(p => p.IsLocal)
            ?.GetNodeOrNull<Interactor>("Interactor");
        var target = interactor?.Target;
        _prompt.Text = target is null ? "" : string.Format(Tr("HUD_PROMPT"), KeyName(InputSetup.Interact), target.PromptText);
        _hold.Visible = target is not null && interactor!.Progress > 0f && target.HoldTimeS > 0f;
        _hold.Value = interactor?.Progress ?? 0f;
    }

    private static string KeyName(string action) =>
        InputMap.ActionGetEvents(action).OfType<InputEventKey>().Select(k => OS.GetKeycodeString(k.PhysicalKeycode)).FirstOrDefault() ?? "?";

    public override void _Process(double delta)
    {
        RefreshInteraction(delta);
        RefreshDuty(delta);
        RefreshQuests(delta);
        RefreshSurvival();
        RefreshFaint(delta);
        RefreshBinoculars();
        _timer -= (float)delta;
        if (_timer > 0f || !_label.Visible) return;
        _timer = RefreshS;

        var session = NetSession.Instance;
        var players = GetNode("../Players").GetChildren().OfType<PlayerController>().ToList();
        var me = players.FirstOrDefault(p => p.IsLocal);
        var role = session.IsSolo ? "Solo" : session.Role.ToString();
        var text = $"{role} · {players.Count} Spieler · Build {BuildInfo.Build} · {Engine.GetFramesPerSecond():0} fps";
        var time = TimeService.Instance;
        if (time.Running)
            text += $"\n{string.Format(Tr("HUD_DAY"), time.Day)} · {time.ClockText} · {Tr("PHASE_" + time.Phase.ToUpperInvariant())}" +
                    (Mathf.IsEqualApprox(time.TimeScale, 1f) ? "" : $" · x{time.TimeScale:0.#}");
        if (me is not null)
        {
            var p = me.GlobalPosition;
            text += $"\nPos {p.X:0.0} / {p.Y:0.0} / {p.Z:0.0} · Ausdauer {me.Stamina:0}";
        }
        else if (session.Role == NetRole.Client) text += "\n" + Tr("HUD_CONNECTING");
        _label.Text = text;
    }
}
