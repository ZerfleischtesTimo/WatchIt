using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Player;

/// <summary>
/// Sichtbare Spielfigur (Modell <c>SM_Char_Ranger</c>: dreizehn starre Teile mit dem Pivot am Gelenk, keine Armature).
/// Haengt als Kind am <see cref="PlayerController"/> und bewegt die Teile per Code: Schrittfrequenz aus dem gemessenen
/// Tempo, Arme gegengleich, die Knie beugen beim Vorschwingen, die Huefte senkt sich so weit, dass der tiefere Fuss am Boden bleibt; im Stehen ruhiges Atmen.
/// Der Kopf folgt dem Nicken (<see cref="PitchSource"/>), das Werkzeug liegt in der rechten Hand. Farben je Spieler aus
/// <c>player.avatar_colors</c> nach der Reihenfolge der Peer-Ids. Alle Werte: <c>tuning.json</c> → <c>avatar</c>.
/// Der eigene Spieler sieht seinen Koerper nicht, nur dessen Schatten. Reine Darstellung, nichts davon geht uebers Netz.
/// </summary>
public partial class PlayerAvatar : Node3D
{
    private const uint WorldLayer = 1;
    private const string PaintShirt = "PAINT_A";
    private const string PaintAccent = "PAINT_B";

    /// <summary>Knoten, dessen X-Drehung das Nicken liefert (Kopf-Knoten des Spielers). Ohne: Blick geradeaus.</summary>
    public Node3D? PitchSource { get; set; }
    /// <summary>Festes Tempo statt des gemessenen (Vorschau: laeuft an Ort). Negativ = messen.</summary>
    public float FixedSpeed { get; set; } = -1f;
    /// <summary>Feste Farbe statt der Peer-Reihenfolge (Vorschau). Negativ = aus den Geschwistern bestimmen.</summary>
    public int FixedColor { get; set; } = -1;
    /// <summary>Nur Schatten werfen (eigener Spieler).</summary>
    public bool ShadowOnly { get; set; }
    /// <summary>Sitzhaltung (Spieler auf einem Sitzmoebel): Becken auf Sitzhoehe, Beine nach vorn, kein Laufen.</summary>
    public bool Seated { get; set; }
    /// <summary>Das Modell ist geladen; sonst bleibt der Platzhalter des Spielers sichtbar.</summary>
    public bool HasModel => _hips is not null;

    private Node3D? _hips, _torso, _head, _armL, _armR, _legL, _legR, _shinL, _shinR, _foreL, _foreR, _backpack, _handR;
    private Vector3 _hipsRest, _torsoRest;
    private float _thighLength, _shinLength;
    private StandardMaterial3D? _shirt, _accent;
    private Node3D? _tool;
    /// <summary>Schlagbewegung (<see cref="PlayerController.SwingPose"/>): 1 = ausgeholt, -1 = durchgeschlagen.</summary>
    public float SwingPose { get; set; }
    private Vector3 _lastPos;
    private bool _hasLast;
    private float _speed, _phase, _breath;
    private int _siblings = -1;
    private int _colorIndex;
    private float _snapLeft;

    // Werte aus tuning.json (bei Hot-Reload neu gelesen)
    private float _stride, _fullSwing, _legSwing, _armSwing, _twist, _lean, _sway, _smoothS, _speedMax;
    private float _breathHz, _breathM, _idleArm, _pitchLimit, _holdArm, _holdSwing, _strikeArm;
    private float[] _snapRay = { 0f, 0f };
    private float _seatHeight, _seatLegs;
    private float _kneeRest, _kneeSwing, _elbowRest, _elbowSwing, _holdElbow, _strikeElbow, _seatKnee, _seatArm, _seatElbow;

    /// <summary>Haengt die Figur an einen Spieler. <paramref name="local"/>: nur der Schatten ist zu sehen.</summary>
    public static PlayerAvatar Attach(PlayerController player, Node3D head, bool local)
    {
        var avatar = new PlayerAvatar { Name = "Avatar", PitchSource = head, ShadowOnly = local };
        player.AddChild(avatar);
        return avatar;
    }

    /// <summary>
    /// Dev (<c>--avatar-preview[=werkzeug]</c>): stellt vor dem Spieler eine laufende Kopie auf (an Ort, ohne Netz), damit
    /// sich die Figur im Spiel fotografieren laesst. Abstand, Drehung, Tempo, Farbe: <c>avatar.preview_*</c>. Mit <c>--avatar-seated</c> sitzt sie.
    /// </summary>
    public static void SpawnPreview(Node3D player, string tool)
    {
        var t = GameData.Tuning;
        var forward = -player.GlobalTransform.Basis.Z;
        var preview = new PlayerAvatar
        {
            Name = "AvatarPreview", FixedSpeed = t.F("avatar.preview_speed_mps"), FixedColor = t.I("avatar.preview_color"),
            _snapLeft = t.F("avatar.preview_snap_s"),
            Seated = CmdArgs.Has("avatar-seated"), // Dev: Sitzhaltung ansehen (--avatar-seated)
        };
        var at = player.GlobalPosition + forward * t.F("avatar.preview_distance_m");
        // Schaut dem Spieler entgegen, um preview_yaw_deg weggedreht (Dreiviertel-Ansicht).
        var yaw = Mathf.Atan2(forward.X, forward.Z) + Mathf.DegToRad(t.F("avatar.preview_yaw_deg"));
        var root = player.GetTree().CurrentScene ?? player.GetTree().Root;
        Callable.From(() =>
        {
            root.AddChild(preview);
            preview.GlobalPosition = at;
            preview.Rotation = new Vector3(0, yaw, 0);
            preview.ShowTool(tool);
            GD.Print($"[Avatar] Vorschau bei {at.X:0.0},{at.Y:0.0},{at.Z:0.0} Modell={(preview.HasModel ? "ja" : "fehlt")} Werkzeug='{tool}'");
        }).CallDeferred();
    }

    public override void _Ready()
    {
        ReadTuning();
        GameData.Instance.Reloaded += ReadTuning;
        BuildModel();
    }

    public override void _ExitTree() => GameData.Instance.Reloaded -= ReadTuning;

    private void ReadTuning()
    {
        var t = GameData.Tuning;
        _stride = Mathf.Max(t.F("avatar.stride_m"), 0.1f);
        _fullSwing = Mathf.Max(t.F("avatar.full_swing_mps"), 0.1f);
        _legSwing = Mathf.DegToRad(t.F("avatar.leg_swing_deg"));
        _armSwing = Mathf.DegToRad(t.F("avatar.arm_swing_deg"));
        _twist = Mathf.DegToRad(t.F("avatar.torso_twist_deg"));
        _lean = Mathf.DegToRad(t.F("avatar.torso_lean_deg"));
        _sway = Mathf.DegToRad(t.F("avatar.backpack_sway_deg"));
        _smoothS = t.F("avatar.speed_smooth_s");
        _speedMax = t.F("avatar.speed_max_mps");
        _breathHz = t.F("avatar.idle_breath_hz");
        _breathM = t.F("avatar.idle_breath_m");
        _idleArm = Mathf.DegToRad(t.F("avatar.idle_arm_deg"));
        _pitchLimit = Mathf.DegToRad(t.F("avatar.head_pitch_limit_deg"));
        _holdArm = Mathf.DegToRad(t.F("avatar.hold_arm_deg"));
        _holdSwing = t.F("avatar.hold_swing_factor");
        _strikeArm = Mathf.DegToRad(t.F("avatar.strike_arm_deg"));
        _snapRay = t.FArr("avatar.preview_ray_m");
        _kneeRest = Mathf.DegToRad(t.F("avatar.knee_rest_deg"));
        _kneeSwing = Mathf.DegToRad(t.F("avatar.knee_swing_deg"));
        _elbowRest = Mathf.DegToRad(t.F("avatar.elbow_rest_deg"));
        _elbowSwing = Mathf.DegToRad(t.F("avatar.elbow_swing_deg"));
        _holdElbow = Mathf.DegToRad(t.F("avatar.hold_elbow_deg"));
        _strikeElbow = Mathf.DegToRad(t.F("avatar.strike_elbow_deg"));
        _seatKnee = Mathf.DegToRad(t.F("avatar.seat_knee_deg"));
        _seatArm = Mathf.DegToRad(t.F("avatar.seat_arm_deg"));
        _seatElbow = Mathf.DegToRad(t.F("avatar.seat_elbow_deg"));
        _seatHeight = t.F("build.function.sit.seat_height_m");
        _seatLegs = Mathf.DegToRad(t.F("build.function.sit.leg_angle_deg"));
        if (_shirt is not null) ApplyColor(_colorIndex);
    }

    private void BuildModel()
    {
        var t = GameData.Tuning;
        var name = t.S("avatar.model");
        if (!World.ModelLib.Exists(name))
        {
            GD.PushWarning($"[Avatar] Modell '{name}' fehlt, es bleibt beim Platzhalter");
            return;
        }
        var model = Res.Load<PackedScene>(World.ModelLib.Path(name)).Instantiate<Node3D>();
        model.Name = "Model";
        model.RotationDegrees = new Vector3(0, t.F("avatar.model_yaw_deg"), 0);
        AddChild(model);
        World.RenderLayers.MarkShelter(model); // Schatten auch im Licht im Haus
        Node3D? Part(string part) => model.FindChild(part, true, false) as Node3D;
        _hips = Part("Hips"); _torso = Part("Torso"); _head = Part("Head");
        _armL = Part("ArmL"); _armR = Part("ArmR"); _legL = Part("LegL"); _legR = Part("LegR");
        _shinL = Part("ShinL"); _shinR = Part("ShinR"); _foreL = Part("ForearmL"); _foreR = Part("ForearmR");
        _backpack = Part("Backpack"); _handR = Part("HandR");
        if (_hips is null || _torso is null || _legL is null)
        {
            GD.PushWarning($"[Avatar] Modell '{name}' hat nicht die erwarteten Teile (Hips, Torso, LegL ...)");
            _hips = null;
            model.QueueFree();
            return;
        }
        _hipsRest = _hips.Position;
        _torsoRest = _torso.Position;
        // Hoehe des Hueftgelenks ueber dem Boden (Pivot des Modells = Boden-Mitte), am Knie geteilt
        _thighLength = -(_shinL?.Position.Y ?? 0f);
        _shinLength = _hips.Position.Y + _legL.Position.Y - _thighLength;

        // Anmal-Slots: je Figur eine eigene Kopie des Materials, damit jeder Spieler seine Farbe bekommt
        foreach (var mesh in model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            mesh.CastShadow = ShadowOnly ? GeometryInstance3D.ShadowCastingSetting.ShadowsOnly : GeometryInstance3D.ShadowCastingSetting.On;
            for (var s = 0; s < (mesh.Mesh?.GetSurfaceCount() ?? 0); s++)
            {
                if (mesh.Mesh!.SurfaceGetMaterial(s) is not StandardMaterial3D source) continue;
                if (source.ResourceName == PaintShirt) mesh.SetSurfaceOverrideMaterial(s, _shirt ??= (StandardMaterial3D)source.Duplicate());
                else if (source.ResourceName == PaintAccent) mesh.SetSurfaceOverrideMaterial(s, _accent ??= (StandardMaterial3D)source.Duplicate());
            }
        }
        ApplyColor(FixedColor >= 0 ? FixedColor : 0);
    }

    private void ApplyColor(int index)
    {
        var t = GameData.Tuning;
        _colorIndex = ColorIndex(index, t.Count("player.avatar_colors"));
        var shirt = t.FArr($"player.avatar_colors.{_colorIndex}.shirt");
        var accent = t.FArr($"player.avatar_colors.{_colorIndex}.accent");
        if (_shirt is not null) World.Surfaces.SetColor(_shirt, new Color(shirt[0], shirt[1], shirt[2]));
        if (_accent is not null) World.Surfaces.SetColor(_accent, new Color(accent[0], accent[1], accent[2]));
    }

    /// <summary>Platz eines Spielers in der Reihenfolge der Peer-Ids (0 = kleinste Id, in der Regel der Host).</summary>
    public static int Rank(long id, IEnumerable<long> all) => all.Count(other => other < id);

    /// <summary>Farbe zum Platz: laeuft bei mehr Spielern als Farben wieder von vorn.</summary>
    public static int ColorIndex(int rank, int colors) => colors <= 0 ? 0 : ((rank % colors) + colors) % colors;

    /// <summary>Phase des Schrittzyklus nach <paramref name="dt"/> Sekunden bei diesem Tempo (ein Zyklus = <paramref name="stride"/> Meter).</summary>
    public static float AdvancePhase(float phase, float speed, float stride, float dt) =>
        Mathf.PosMod(phase + Mathf.Tau * speed / Mathf.Max(stride, 0.01f) * dt, Mathf.Tau);

    /// <summary>Ausschlag 0..1 aus dem Tempo: waechst bis <paramref name="fullSwing"/> und bleibt dann voll.</summary>
    public static float SwingAmount(float speed, float fullSwing) => Mathf.Clamp(speed / Mathf.Max(fullSwing, 0.01f), 0f, 1f);

    /// <summary>Beugung des Knies im Schrittzyklus: nur waehrend das Bein nach vorn schwingt (Phase wie das Bein: Ausschlag = sin).</summary>
    public static float KneeBend(float phase, float rest, float swing) => rest + swing * Mathf.Max(0f, Mathf.Cos(phase));

    /// <summary>Senkrechter Weg von der Huefte zum Knoechel: Oberschenkel um <paramref name="angle"/> nach vorn, Knie um <paramref name="knee"/> gebeugt.</summary>
    public static float LegReach(float thigh, float shin, float angle, float knee) => thigh * Mathf.Cos(angle) + shin * Mathf.Cos(angle - knee);

    /// <summary>Nicken des Kopfs im Modell (vorn = +Z, darum umgekehrtes Vorzeichen), auf <paramref name="limit"/> begrenzt.</summary>
    public static float HeadPitch(float lookPitch, float limit) => -Mathf.Clamp(lookPitch, -limit, limit);

    /// <summary>Werkzeug oder Gegenstand in die rechte Hand legen (leer oder "hands" = nichts).</summary>
    public void ShowTool(string id)
    {
        _tool?.QueueFree();
        _tool = null;
        if (_handR is null) return;
        var db = GameData.Db;
        var isTool = Items.ToolService.IsCarried(db, id);
        if (id.Length == 0 || id == Items.ToolService.Hands || (!isTool && !Items.Inventory.IsKnown(db, id))) return;
        var t = GameData.Tuning;
        var rot = t.FArr("avatar.tool_rotation_deg");
        var size = t.FArr("tools.placeholder_size_m");
        _tool = new Node3D
        {
            Name = "Tool", RotationDegrees = new Vector3(rot[0], rot[1], rot[2]),
            Scale = Vector3.One * t.F(isTool ? "avatar.tool_scale" : "avatar.tool_item_scale"),
        };
        var visual = World.ModelLib.Visual(Items.ToolService.HeldModel(db, id), new Vector3(size[0], size[1], size[2]), new Color(0.5f, 0.4f, 0.3f));
        if (ShadowOnly)
        {
            if (visual is MeshInstance3D single) single.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
            foreach (var mesh in visual.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
        }
        _tool.AddChild(visual);
        _handR.AddChild(_tool);
    }

    public override void _Process(double delta)
    {
        if (_hips is null) return;
        var dt = (float)delta;
        UpdateColor();
        MeasureSpeed(dt);
        Animate(dt);
    }

    public override void _PhysicsProcess(double delta)
    {
        // Vorschau: in den ersten Sekunden auf den Boden setzen (das Gelaende steht beim Start noch nicht ueberall).
        if (_snapLeft <= 0f) return;
        _snapLeft -= (float)delta;
        var from = GlobalPosition + Vector3.Up * _snapRay[0];
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(PhysicsRayQueryParameters3D.Create(from, from + Vector3.Down * (_snapRay[0] + _snapRay[1]), WorldLayer));
        if (hit.Count > 0) GlobalPosition = hit["position"].AsVector3();
    }

    /// <summary>Farbe neu bestimmen, wenn Spieler dazukommen oder gehen: alle Peers rechnen gleich (Reihenfolge der Peer-Ids).</summary>
    private void UpdateColor()
    {
        if (FixedColor >= 0 || GetParent()?.GetParent() is not { } players) return;
        var count = players.GetChildCount();
        if (count == _siblings) return;
        _siblings = count;
        if (!long.TryParse(GetParent().Name, out var me)) return;
        var ids = players.GetChildren().Select(c => long.TryParse(c.Name, out var id) ? id : long.MaxValue);
        ApplyColor(Rank(me, ids));
    }

    private void MeasureSpeed(float dt)
    {
        var target = FixedSpeed;
        if (target < 0f)
        {
            var pos = GlobalPosition;
            var moved = _hasLast ? new Vector3(pos.X - _lastPos.X, 0, pos.Z - _lastPos.Z).Length() : 0f;
            _lastPos = pos;
            _hasLast = true;
            target = dt > 0f ? Mathf.Min(moved / dt, _speedMax) : 0f;
        }
        _speed = Mathf.Lerp(_speed, target, 1f - Mathf.Exp(-dt / Mathf.Max(_smoothS, 0.001f)));
    }

    private void Animate(float dt)
    {
        if (Seated)
        {
            AnimateSeated(dt);
            return;
        }
        var amount = SwingAmount(_speed, _fullSwing);
        if (amount > 0.02f) _phase = AdvancePhase(_phase, _speed, _stride, dt);
        else _phase = Mathf.LerpAngle(_phase, 0f, Mathf.Min(1f, dt * 6f)); // im Stehen zurueck in die Grundstellung
        _breath = Mathf.PosMod(_breath + Mathf.Tau * _breathHz * dt, Mathf.Tau);
        var swing = Mathf.Sin(_phase) * amount;
        var idle = 1f - amount;
        var breath = Mathf.Sin(_breath) * idle;

        // Modell: vorn = +Z, oben = +Y, links = +X. Drehung um X mit negativem Winkel schwingt ein haengendes Teil nach vorn.
        var leg = _legSwing * swing;
        _legL!.Rotation = new Vector3(-leg, 0, 0);
        if (_legR is not null) _legR.Rotation = new Vector3(leg, 0, 0);
        var (kneeL, kneeR) = (KneeBend(_phase, _kneeRest, _kneeSwing * amount), KneeBend(_phase + Mathf.Pi, _kneeRest, _kneeSwing * amount));
        Bend(_shinL, kneeL);
        Bend(_shinR, kneeR);
        // Der tiefere Fuss steht am Boden: so weit senkt sich die Huefte
        var reach = Mathf.Max(LegReach(_thighLength, _shinLength, leg, kneeL), LegReach(_thighLength, _shinLength, -leg, kneeR));
        _hips!.Position = _hipsRest + Vector3.Down * (_thighLength + _shinLength - reach);
        // Becken dreht mit dem vorderen Bein, Schultern gegengleich, der Kopf bleibt geradeaus
        _hips.Rotation = new Vector3(0, -_twist * swing * 0.5f, 0);
        _torso!.Position = _torsoRest + Vector3.Up * (_breathM * breath);
        _torso.Rotation = new Vector3(_lean * amount, _twist * swing, 0);

        var arm = _armSwing * swing;
        var rest = _idleArm * breath;
        if (_armL is not null) _armL.Rotation = new Vector3(arm, 0, rest);
        if (_armR is not null)
            _armR.Rotation = _tool is null ? new Vector3(-arm, 0, -rest) : new Vector3(-_holdArm - arm * _holdSwing - SwingPose * _strikeArm, 0, 0);
        var elbow = _elbowRest + _elbowSwing * amount;
        Bend(_foreL, -elbow - _elbowSwing * Mathf.Max(0f, -swing) * 0.5f);
        Bend(_foreR, _tool is null ? -elbow - _elbowSwing * Mathf.Max(0f, swing) * 0.5f : -_holdElbow - SwingPose * _strikeElbow);
        if (_backpack is not null) _backpack.Visible = true;
        if (_backpack is not null) _backpack.Rotation = new Vector3(-_sway * Mathf.Abs(swing), 0, _sway * swing * 0.5f);
        if (_head is not null)
            _head.Rotation = new Vector3(HeadPitch(PitchSource?.Rotation.X ?? 0f, _pitchLimit) - _torso.Rotation.X, -_twist * swing * 0.5f, 0);
    }

    /// <summary>Knie (positiv) oder Ellbogen (negativ) beugen; aeltere Modelle ohne diese Teile bleiben steif.</summary>
    private static void Bend(Node3D? part, float angle)
    {
        if (part is not null) part.Rotation = new Vector3(angle, 0, 0);
    }

    /// <summary>
    /// Sitzen: Becken auf <c>build.function.sit.seat_height_m</c> ueber dem Fuss (der Spieler steht am Fuss des Moebels),
    /// beide Beine um <c>leg_angle_deg</c> nach vorn, Unterschenkel hinunter, Haende auf den Knien. Der Rucksack ist abgelegt (er steckte sonst in der Lehne).
    /// </summary>
    private void AnimateSeated(float dt)
    {
        _speed = 0f;
        _phase = 0f;
        _breath = Mathf.PosMod(_breath + Mathf.Tau * _breathHz * dt, Mathf.Tau);
        var breath = Mathf.Sin(_breath);
        _legL!.Rotation = new Vector3(-_seatLegs, 0, 0);
        if (_legR is not null) _legR.Rotation = new Vector3(-_seatLegs, 0, 0);
        Bend(_shinL, _seatKnee);
        Bend(_shinR, _seatKnee);
        Bend(_foreL, -_seatElbow);
        Bend(_foreR, _tool is null ? -_seatElbow : -_holdElbow);
        _hips!.Position = new Vector3(_hipsRest.X, _seatHeight, _hipsRest.Z);
        _hips.Rotation = Vector3.Zero;
        _torso!.Position = _torsoRest + Vector3.Up * (_breathM * breath);
        _torso.Rotation = Vector3.Zero;
        if (_armL is not null) _armL.Rotation = new Vector3(-_seatArm, 0, _idleArm * breath);
        if (_armR is not null) _armR.Rotation = _tool is null ? new Vector3(-_seatArm, 0, -_idleArm * breath) : new Vector3(-_holdArm, 0, 0);
        if (_backpack is not null) _backpack.Visible = false;
        if (_head is not null) _head.Rotation = new Vector3(HeadPitch(PitchSource?.Rotation.X ?? 0f, _pitchLimit), 0, 0);
    }
}
