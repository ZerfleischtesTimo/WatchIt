using Godot;

namespace SmokeSpotters.Core;

/// <summary>
/// Standard-Tastenbelegung (GDD Kap. 08). Wird beim Start in die <see cref="InputMap"/> eingetragen,
/// damit spaeteres Rebinding an einer Stelle ansetzt. Gamepad folgt mit dem Rebinding-Menue.
/// </summary>
public static class InputSetup
{
    public const string MoveForward = "move_forward";
    public const string MoveBack = "move_back";
    public const string MoveLeft = "move_left";
    public const string MoveRight = "move_right";
    public const string Jump = "jump";
    public const string Sprint = "sprint";
    public const string Crouch = "crouch";
    public const string Interact = "interact";
    public const string Mark = "mark";
    /// <summary>Benutzen, was man in der Hand hat (Essen).</summary>
    public const string Use = "use";
    /// <summary>Halten: durchs Fernglas schauen, wenn eines in der Hand liegt.</summary>
    public const string Aim = "aim";
    public const string ToolNext = "tool_next";
    public const string ToolPrev = "tool_prev";
    /// <summary>Zifferntasten 1.. fuer die Hotbar-Plaetze.</summary>
    public const int HotbarKeys = 5;
    public static string Hotbar(int index) => $"hotbar_{index + 1}";
    /// <summary>Halten: das angeschaute, selbst gebaute Teil abbauen (Bausystem).</summary>
    public const string Dismantle = "dismantle";
    /// <summary>Bauplanphase: Vorschau drehen (zusaetzlich zum Mausrad).</summary>
    public const string Rotate = "rotate";
    /// <summary>Inventar-Fenster des HUD oeffnen und schliessen.</summary>
    public const string Inventory = "inventory";
    public const string Pause = "pause";
    public const string Console = "console";
    /// <summary>Admin-Panel (Debug/AdminPanel.cs), Taste aus <c>debug.admin.admin_key</c>.</summary>
    public const string Admin = "admin";
    public const string ReloadTuning = "reload_tuning";

    public static void RegisterDefaults()
    {
        Bind(MoveForward, Key.W);
        Bind(MoveBack, Key.S);
        Bind(MoveLeft, Key.A);
        Bind(MoveRight, Key.D);
        Bind(Jump, Key.Space);
        Bind(Sprint, Key.Shift);
        Bind(Crouch, Key.Ctrl, Key.C);
        Bind(Interact, Key.E);
        Bind(Mark, Key.F);
        InputMap.ActionAddEvent(Mark, new InputEventMouseButton { ButtonIndex = MouseButton.Middle });
        Bind(Use);
        InputMap.ActionAddEvent(Use, new InputEventMouseButton { ButtonIndex = MouseButton.Left });
        Bind(Aim);
        InputMap.ActionAddEvent(Aim, new InputEventMouseButton { ButtonIndex = MouseButton.Right });
        Bind(ToolNext, Key.Q);
        InputMap.ActionAddEvent(ToolNext, new InputEventMouseButton { ButtonIndex = MouseButton.WheelDown });
        Bind(ToolPrev);
        InputMap.ActionAddEvent(ToolPrev, new InputEventMouseButton { ButtonIndex = MouseButton.WheelUp });
        for (var i = 0; i < HotbarKeys; i++) Bind(Hotbar(i), Key.Key1 + i);
        Bind(Dismantle, Key.X);
        Bind(Rotate, Key.R);
        Bind(Inventory, Key.Tab, Key.I);
        Bind(Pause, Key.Escape);
        Bind(Console, OS.FindKeycodeFromString(GameData.Tuning.S("debug.console_key")));
        Bind(Admin, OS.FindKeycodeFromString(GameData.Tuning.S("debug.admin.admin_key")));
        Bind(ReloadTuning, OS.FindKeycodeFromString(GameData.Tuning.S("debug.hot_reload_key")));
    }

    private static void Bind(string action, params Key[] keys)
    {
        if (!InputMap.HasAction(action)) InputMap.AddAction(action);
        InputMap.ActionEraseEvents(action);
        foreach (var key in keys)
            InputMap.ActionAddEvent(action, new InputEventKey { PhysicalKeycode = key });
    }
}
