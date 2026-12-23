using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Photo;

namespace SmokeSpotters.Player;

/// <summary>
/// Fernglas (GDD Kap. 08): Wer eines aus der Hotbar haelt und <see cref="InputSetup.Aim"/> haelt, schaut hindurch.
/// Das Sichtfeld geht weich auf <c>player.fov_deg / zoom</c>, die Maus wird im selben Verhaeltnis langsamer,
/// das Hand-Modell verschwindet. Dasselbe gilt fuer die Fotokamera (Sucher, <see cref="PhotoService"/>), dort zoomt das Mausrad. Maske und Fadenkreuz zeichnet das HUD (<c>DebugHud.Binoculars</c>).
/// Nur lokal; der Host erfaehrt es beim Markieren (<see cref="FireSystem.RequestMark"/>).
/// </summary>
public partial class PlayerController
{
    /// <summary>Fernglas, durch das der lokale Spieler gerade schaut (leer = keines).</summary>
    public string AimTool { get; private set; } = "";
    /// <summary>Uebergang 0 (blosses Auge) bis 1 (ganz am Auge).</summary>
    public float AimBlend { get; private set; }
    /// <summary>Faktor auf die Maus-Empfindlichkeit: aktuelles Sichtfeld / eingestelltes Sichtfeld.</summary>
    public float AimSensFactor => AimBlend > 0f ? _camera.Fov / Mathf.Max(1f, Settings.Instance.GetFloat(Settings.Fov)) : 1f;

    private float _aimFov, _cameraFov;

    /// <summary>Am Zoom der Fotokamera drehen (Mausrad im Sucher), positiv = naeher heran.</summary>
    public void ZoomCamera(int steps) => _cameraFov = PhotoRules.Zoom(GameData.Tuning, _cameraFov, steps);

    private void UpdateAim(float dt)
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        var tools = ToolService.Current;
        var bot = CmdArgs.Has("bot");
        // Test-Bot: --bot-aim waehlt das erste Fernglas der Hotbar und haelt es ans Auge.
        if (bot && CmdArgs.Has("bot-aim") && tools is not null && !FireRules.IsBinoculars(db, tools.Selected))
            foreach (var id in tools.Slots)
                if (FireRules.IsBinoculars(db, id)) { tools.Select(id); break; }

        if (_cameraFov <= 0f) _cameraFov = t.FArr("photo.fov_deg")[1];
        AimTool = WantsAim(db, tools, bot) ? NetTool : "";
        var was = AimBlend;
        if (AimTool.Length > 0) _aimFov = PhotoRules.IsCamera(db, AimTool) ? _cameraFov : FireRules.AimFovDeg(t, db, AimTool);
        AimBlend = Mathf.MoveToward(AimBlend, AimTool.Length > 0 ? 1f : 0f, dt / Mathf.Max(t.F("binoculars.raise_s"), 0.001f));
        if (AimBlend > 0f || was > 0f)
            _camera.Fov = Mathf.Lerp(Settings.Instance.GetFloat(Settings.Fov), _aimFov, Mathf.SmoothStep(0f, 1f, AimBlend));
        if (_toolView is not null) _toolView.Visible = AimBlend < 0.5f;
    }

    /// <summary>Nicht in Menues, im Schlaf oder mit freier Maus; nur mit dem gewaehlten Fernglas in der Hand.</summary>
    private bool WantsAim(GameDb db, ToolService? tools, bool bot)
    {
        if (tools is null || tools.Selected != NetTool || !(FireRules.IsBinoculars(db, NetTool) || PhotoRules.IsCamera(db, NetTool))) return false;
        if (World.SleepService.Current?.LocalSleeping == true) return false;
        if (OrderService.Current?.MenuOpen == true || Build.CraftService.Current?.MenuOpen == true) return false;
        return bot ? CmdArgs.Has("bot-aim") : Input.MouseMode == Input.MouseModeEnum.Captured && Input.IsActionPressed(InputSetup.Aim);
    }

    /// <summary>Fuer NETSTATE: <c>1:19</c> = schaut durch, Sichtfeld 19 Grad.</summary>
    public string DescribeAim() => $"{(AimTool.Length > 0 ? 1 : 0)}:{Mathf.RoundToInt(_camera.Fov)}";
}
