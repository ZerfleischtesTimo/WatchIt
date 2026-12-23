using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Player;

/// <summary>
/// First-Person-Spieler. Der Eigentuemer (Peer-Id = Knotenname) simuliert die Bewegung selbst
/// (client-autoritativ, GDD Kap. 09) und veroeffentlicht <see cref="NetPosition"/>, <see cref="NetYaw"/>, <see cref="NetPitch"/>
/// ueber den MultiplayerSynchronizer. Alle anderen Peers interpolieren auf diese Werte.
/// </summary>
public partial class PlayerController : CharacterBody3D
{
    private const uint WorldLayer = 1;
    private const uint PlayerLayer = 2;

    [Export] public Vector3 NetPosition { get; set; }
    [Export] public float NetYaw { get; set; }
    [Export] public float NetPitch { get; set; }
    /// <summary>Werkzeug in der Hand (Kennung aus equipment.json, leer oder "hands" = nichts). Setzt der Eigentuemer.</summary>
    [Export] public string NetTool { get; set; } = "";
    /// <summary>Sitzt auf einem Sitzmoebel (Figur sitzt, Kamera tiefer). Setzt der Eigentuemer, die anderen sehen die Haltung.</summary>
    [Export] public bool NetSeated { get; set; }

    public long PeerId { get; private set; }
    public string DisplayName { get; set; } = "";
    public bool IsLocal => PeerId == Multiplayer.GetUniqueId();
    public float Stamina { get; private set; }
    public Camera3D Camera => _camera;
    /// <summary>Test-Bot: schaut gerade auf den Rauch, den er markieren soll.</summary>
    public bool BotAimed { get; private set; }
    /// <summary>Augenpunkt, auch fuer fremde Spieler (Host prueft damit Reichweiten).</summary>
    public Vector3 EyePosition => _head.GlobalPosition;

    private Node3D _head = null!;
    private Camera3D _camera = null!;
    private MeshInstance3D _body = null!;
    private PlayerAvatar _avatar = null!;
    private Label3D _nameplate = null!;
    private Vector3 _spawn;
    private Node3D? _toolView;
    private string _shownTool = "";

    // Werte aus tuning.json (bei Hot-Reload neu gelesen)
    private float _walk, _sprint, _jumpSpeed, _accelGround, _accelAir, _pitchLimit, _respawnBelowY;
    private float _staminaMax, _staminaDrain, _staminaRegen, _interpS;
    private float _gravity;
    private float _botTime;
    private float _eyeHeight, _eyeDrop, _standOffset;
    private Vector3 _standAt;
    private Build.BuiltPiece? _seat;
    private ulong _stoodFrame;

    public override void _EnterTree()
    {
        PeerId = long.Parse(Name);
        SetMultiplayerAuthority((int)PeerId);
    }

    public override void _Ready()
    {
        _head = GetNode<Node3D>("Head");
        _camera = GetNode<Camera3D>("Head/Camera");
        _body = GetNode<MeshInstance3D>("Body");
        _nameplate = GetNode<Label3D>("Nameplate");
        _gravity = (float)ProjectSettings.GetSetting("physics/3d/default_gravity");

        ReadTuning();
        BuildShape();
        GameData.Instance.Reloaded += ReadTuning;
        Settings.Instance.Changed += OnSettingChanged;

        if (IsLocal && OS.IsDebugBuild() && CmdArgs.Has("tp")) ApplyTeleportArg();
        _spawn = NetPosition;
        GlobalPosition = NetPosition;
        Rotation = new Vector3(0, NetYaw, 0);
        Stamina = _staminaMax;
        _nameplate.Text = DisplayName;
        // Spielfigur statt Kapsel; der eigene Spieler sieht davon nur den Schatten. Fehlt das Modell, bleibt die Kapsel.
        _avatar = PlayerAvatar.Attach(this, _head, IsLocal);
        _body.Visible = !_avatar.HasModel;
        if (IsLocal && CmdArgs.Has("avatar-preview")) PlayerAvatar.SpawnPreview(this, CmdArgs.Get("avatar-preview"));

        if (IsLocal)
        {
            _camera.Current = true;
            _camera.Fov = Settings.Instance.GetFloat(Settings.Fov);
            _body.Visible = false;
            _nameplate.Visible = false;
            CollisionLayer = PlayerLayer;
            CollisionMask = WorldLayer;
            AddChild(new Interactor { Name = "Interactor" });
            if (DisplayServer.GetName() != "headless" && !CmdArgs.Has("bot"))
                Input.MouseMode = Input.MouseModeEnum.Captured;
        }
        else
        {
            _camera.Current = false;
            // Fremde Spieler sind reine Darstellung: keine Kollision, Position kommt vom Eigentuemer.
            CollisionLayer = 0;
            CollisionMask = 0;
        }
    }

    public override void _ExitTree()
    {
        GameData.Instance.Reloaded -= ReadTuning;
        Settings.Instance.Changed -= OnSettingChanged;
    }

    private void ReadTuning()
    {
        var t = GameData.Tuning;
        _walk = t.F("player.walk_speed_mps");
        _sprint = t.F("player.sprint_speed_mps");
        _accelGround = t.F("player.accel_ground_mps2");
        _accelAir = t.F("player.accel_air_mps2");
        _pitchLimit = Mathf.DegToRad(t.F("player.pitch_limit_deg"));
        _respawnBelowY = t.F("player.respawn_below_y_m");
        _staminaMax = t.F("survival.stamina_max");
        _staminaDrain = t.F("survival.stamina_sprint_drain_per_s");
        _staminaRegen = t.F("survival.stamina_regen_per_s");
        _interpS = t.F("net.interp_ms") / 1000f;
        // Absprunggeschwindigkeit aus der Sprunghoehe: v = sqrt(2 g h)
        _jumpSpeed = Mathf.Sqrt(2f * _gravity * t.F("player.jump_height_m"));
        FloorMaxAngle = Mathf.DegToRad(t.F("player.floor_max_angle_deg"));
        _eyeHeight = t.F("player.eye_height_m");
        _eyeDrop = t.F("build.function.sit.eye_drop_m");
        _standOffset = t.F("build.function.sit.stand_offset_m");
        GetNode<MultiplayerSynchronizer>("Sync").ReplicationInterval = 1.0 / t.F("net.sync_hz");
    }

    private void BuildShape()
    {
        var t = GameData.Tuning;
        var radius = t.F("player.capsule_radius_m");
        var height = t.F("player.capsule_height_m");
        GetNode<CollisionShape3D>("Shape").Shape = new CapsuleShape3D { Radius = radius, Height = height };
        GetNode<CollisionShape3D>("Shape").Position = new Vector3(0, height / 2f, 0);
        _body.Mesh = new CapsuleMesh { Radius = radius, Height = height };
        _body.Position = new Vector3(0, height / 2f, 0);
        _head.Position = new Vector3(0, t.F("player.eye_height_m"), 0);
        _nameplate.Position = new Vector3(0, height + radius, 0);
    }

    private void OnSettingChanged(string key)
    {
        if (key == Settings.Fov && IsLocal) _camera.Fov = Settings.Instance.GetFloat(Settings.Fov);
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (!IsLocal) return;
        if (e is InputEventMouseMotion motion && Input.MouseMode == Input.MouseModeEnum.Captured)
        {
            var sens = Mathf.DegToRad(Settings.Instance.GetFloat(Settings.MouseSens)) * AimSensFactor;
            var invert = Settings.Instance.GetBool(Settings.InvertY) ? -1f : 1f;
            RotateY(-motion.Relative.X * sens);
            var pitch = _head.Rotation.X - motion.Relative.Y * sens * invert;
            _head.Rotation = new Vector3(Mathf.Clamp(pitch, -_pitchLimit, _pitchLimit), 0, 0);
        }
    }

    public override void _Process(double delta)
    {
        _avatar.Seated = NetSeated;
        if (NetTool != _shownTool) ShowTool(NetTool);
        if (IsLocal) DipBrush();
        UpdateSwing((float)delta);
        if (IsLocal) UpdateAim((float)delta);
    }

    /// <summary>
    /// Werkzeug-Modell in die Hand legen: beim lokalen Spieler vor die Kamera (unten rechts), bei anderen an die Seite
    /// des Koerpers. Lage und Drehung: <c>tuning.json</c> → <c>tools.view_*</c> / <c>tools.remote_*</c>.
    /// </summary>
    private void ShowTool(string id)
    {
        _shownTool = id;
        _toolView?.QueueFree();
        _toolView = null;
        _avatar.ShowTool(id);
        if (!IsLocal && _avatar.HasModel) return; // fremde Spieler tragen es in der Hand der Figur
        var db = GameData.Db;
        var isTool = Items.ToolService.IsCarried(db, id);
        if (id.Length == 0 || id == Items.ToolService.Hands || (!isTool && !Items.Inventory.IsKnown(db, id))) return;
        var t = GameData.Tuning;
        var key = IsLocal ? "view" : "remote";
        var pos = t.FArr($"tools.{key}_offset_m");
        var rot = t.FArr($"tools.{key}_rotation_deg");
        var size = t.FArr("tools.placeholder_size_m");
        _toolView = new Node3D
        {
            Name = "Tool", Position = new Vector3(pos[0], pos[1], pos[2]),
            RotationDegrees = new Vector3(rot[0], rot[1], rot[2]),
            Scale = Vector3.One * t.F(isTool ? $"tools.{key}_scale" : $"tools.{key}_item_scale"),
        };
        var visual = World.ModelLib.Visual(Items.ToolService.HeldModel(db, id), new Vector3(size[0], size[1], size[2]), new Color(0.5f, 0.4f, 0.3f));
        _toolView.AddChild(visual);
        // Lange Werkzeuge (Spitzhacke, Angelrute) wuerden mit dem festen Massstab quer durchs Bild ragen: auf view_max_len_m begrenzen.
        if (IsLocal && isTool)
        {
            var longest = LongestExtent(visual, Transform3D.Identity);
            var max = t.F("tools.view_max_len_m");
            if (longest * _toolView.Scale.X > max) _toolView.Scale = Vector3.One * (max / longest);
        }
        (IsLocal ? (Node)_camera : _head).AddChild(_toolView);
    }

    private const string BristleMaterial = "PAL_SignalRed", SleeveMaterial = "PAL_PinNeedleLite";
    private int _dipped = -1;

    /// <summary>Beim Streichen haben Borsten und Rolle die gewaehlte Farbe.</summary>
    private void DipBrush()
    {
        if (Build.BuildService.Current is not { Painting: true } build || _toolView is null)
        {
            _dipped = -1;
            return;
        }
        if (_dipped == build.PaintColorIndex && _dippedView == _toolView) return;
        (_dipped, _dippedView) = (build.PaintColorIndex, _toolView);
        var material = Build.PaintRules.Find(GameData.Db, _dipped) is { } color ? Build.PaintMaterials.Painted(color.Color) : null;
        foreach (var mesh in _toolView.FindChildren("*", nameof(MeshInstance3D), true, false).Cast<MeshInstance3D>())
            for (var i = 0; mesh.Mesh is { } shape && i < shape.GetSurfaceCount(); i++)
                if (shape.SurfaceGetMaterial(i) is { ResourceName: BristleMaterial or SleeveMaterial }) mesh.SetSurfaceOverrideMaterial(i, material);
    }

    private Node3D? _dippedView;

    /// <summary>Laengste Ausdehnung aller Meshes unter <paramref name="node"/> (in dessen Elternraum).</summary>
    private static float LongestExtent(Node3D node, Transform3D parent)
    {
        var xf = parent * node.Transform;
        var longest = 0f;
        if (node is MeshInstance3D { Mesh: not null } mi)
        {
            var size = (xf * mi.Mesh.GetAabb()).Size;
            longest = Mathf.Max(size.X, Mathf.Max(size.Y, size.Z));
        }
        foreach (var child in node.GetChildren())
            if (child is Node3D c) longest = Mathf.Max(longest, LongestExtent(c, xf));
        return longest;
    }

    public override void _PhysicsProcess(double delta)
    {
        var dt = (float)delta;
        if (IsLocal) SimulateLocal(dt);
        else InterpolateRemote(dt);
    }

    private void SimulateLocal(float dt)
    {
        if (NetSeated)
        {
            SimulateSeated(dt);
            return;
        }
        var input = Vector2.Zero;
        var wantsSprint = false;
        var wantsJump = false;
        if (World.SleepService.Current?.LocalSleeping == true) { } // wer schlaeft, bleibt liegen
        else if (CmdArgs.Has("bot")) input = BotInput(dt);
        else if (Input.MouseMode == Input.MouseModeEnum.Captured)
        {
            input = Input.GetVector(InputSetup.MoveLeft, InputSetup.MoveRight, InputSetup.MoveForward, InputSetup.MoveBack);
            wantsSprint = Input.IsActionPressed(InputSetup.Sprint);
            wantsJump = Input.IsActionJustPressed(InputSetup.Jump);
        }

        var moving = input.LengthSquared() > 0.0001f;
        var sprinting = wantsSprint && moving && input.Y < 0f && Stamina > 0f && IsOnFloor();
        // Hunger (SurvivalService): Die Ausdauer kommt langsamer zurueck, wer schwach ist, geht auch langsamer.
        var hunger = SurvivalService.Current;
        Stamina = Mathf.Clamp(Stamina + (sprinting ? -_staminaDrain : _staminaRegen * (hunger?.LocalRegenFactor ?? 1f) * (Build.CozyService.Current?.RegenFactor ?? 1f)) * dt, 0f, _staminaMax);

        var wish = (Basis * new Vector3(input.X, 0, input.Y)).Normalized() * (sprinting ? _sprint : _walk) * (hunger?.LocalMoveFactor ?? 1f);
        if (!moving) wish = Vector3.Zero;

        var velocity = Velocity;
        var accel = (IsOnFloor() ? _accelGround : _accelAir) * dt;
        var horizontal = new Vector3(velocity.X, 0, velocity.Z).MoveToward(wish, accel);
        velocity.X = horizontal.X;
        velocity.Z = horizontal.Z;
        if (IsOnFloor())
        {
            if (wantsJump) velocity.Y = _jumpSpeed;
        }
        else velocity.Y -= _gravity * dt;
        ClimbLadder(ref velocity, wish, wantsJump);

        Velocity = velocity;
        if (IsOnFloor() && moving && !wantsJump) StepUp(horizontal, dt);
        MoveAndSlide();

        if (GlobalPosition.Y < _respawnBelowY)
        {
            GlobalPosition = _spawn;
            Velocity = Vector3.Zero;
        }

        NetPosition = GlobalPosition;
        NetYaw = Rotation.Y;
        NetPitch = _head.Rotation.X;
    }

    /// <summary>
    /// Lokal: auf ein Sitzmoebel setzen. Fuesse an den Fuss des Moebels, Blick in seine Vorderseite (Modell: vorn = +Z),
    /// Kamera um <c>build.function.sit.eye_drop_m</c> tiefer, keine Kollision (sonst stiesse die Kapsel am Stuhl an).
    /// Aufgestanden wird <c>stand_offset_m</c> vor dem Moebel.
    /// </summary>
    public void SitOn(Build.BuiltPiece seat)
    {
        // Im selben Bild aufgestanden (dieselbe Taste E): nicht gleich wieder hinsetzen
        if (!IsLocal || NetSeated || Engine.GetPhysicsFrames() == _stoodFrame) return;
        _seat = seat;
        var basis = new Basis(Vector3.Up, Mathf.DegToRad(seat.Data.YawDeg));
        var place = seat.SeatFor(this);
        _standAt = seat.StandPoint ?? seat.Data.Pos + basis * new Vector3(place.X, 0, place.Z + (place.Z < 0f ? -_standOffset : _standOffset));
        GlobalPosition = seat.Data.Pos + basis * new Vector3(place.X, 0, place.Z);
        Rotation = new Vector3(0, Mathf.DegToRad(seat.Data.YawDeg + place.Y) + Mathf.Pi, 0);
        Velocity = Vector3.Zero;
        CollisionMask = 0;
        _head.Position = new Vector3(0, _eyeHeight - _eyeDrop, 0);
        _head.Rotation = Vector3.Zero; // Blick nach vorne in den Raum, nicht auf das eigene Sitzkissen
        NetSeated = true;
        NetPosition = GlobalPosition;
        NetYaw = Rotation.Y;
        GD.Print($"[Sitzen] Peer {PeerId} sitzt auf {seat.Data.Id} (Teil {seat.Data.Uid})");
    }

    /// <summary>Lokal: aufstehen (Bewegen, Springen, Interagieren, oder das Moebel ist weg).</summary>
    public void StandUp()
    {
        if (!IsLocal || !NetSeated) return;
        NetSeated = false;
        _seat = null;
        _stoodFrame = Engine.GetPhysicsFrames();
        CollisionMask = WorldLayer;
        _head.Position = new Vector3(0, _eyeHeight, 0);
        GlobalPosition = _standAt;
        Velocity = Vector3.Zero;
        NetPosition = GlobalPosition;
        GD.Print($"[Sitzen] Peer {PeerId} steht auf");
    }

    private void SimulateSeated(float dt)
    {
        // Moebel weggenommen (abgebaut, aufgehoben): aufstehen
        if (_seat is null || !IsInstanceValid(_seat) || !_seat.IsInsideTree())
        {
            StandUp();
            return;
        }
        if (World.SleepService.Current?.LocalSleeping != true && Input.MouseMode == Input.MouseModeEnum.Captured && !CmdArgs.Has("bot")
            && (Input.GetVector(InputSetup.MoveLeft, InputSetup.MoveRight, InputSetup.MoveForward, InputSetup.MoveBack).LengthSquared() > 0.01f
                || Input.IsActionJustPressed(InputSetup.Jump) || Input.IsActionJustPressed(InputSetup.Interact)))
        {
            StandUp();
            return;
        }
        Stamina = Mathf.Min(Stamina + _staminaRegen * dt, _staminaMax);
        GlobalPosition = NetPosition + _seat.SeatSway; // NetPosition bleibt der ruhende Platz
        NetYaw = Rotation.Y;
        NetPitch = _head.Rotation.X;
    }

    private bool _remoteSeated;
    private Vector3 _remoteSway;

    private void InterpolateRemote(float dt)
    {
        // Mitspieler setzt sich oder steht auf (repliziert ueber NetSeated); Logzeile fuer den Netztest
        if (NetSeated != _remoteSeated)
        {
            _remoteSeated = NetSeated;
            GD.Print($"[Sitzen] Mitspieler Peer {PeerId} {(NetSeated ? "sitzt" : "steht auf")}");
        }
        var k = 1f - Mathf.Exp(-dt / Mathf.Max(_interpS, 0.001f));
        var sway = NetSeated ? Build.BuildService.Current?.SeatSwayAt(NetPosition) ?? Vector3.Zero : Vector3.Zero;
        GlobalPosition = (GlobalPosition - _remoteSway).Lerp(NetPosition, k) + sway;
        _remoteSway = sway;
        Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, NetYaw, k), 0);
        _head.Rotation = new Vector3(Mathf.Lerp(_head.Rotation.X, NetPitch, k), 0, 0);
    }

    /// <summary>Startpunkt dieses Spielers (dorthin faellt zurueck, wer aus der Welt faellt).</summary>
    public Vector3 SpawnPoint => _spawn;

    /// <summary>Lokaler Spieler: an einen Ort versetzen (Ohnmacht). Die Bewegung ist client-autoritativ, darum nur beim Besitzer.</summary>
    public void TeleportTo(Vector3 at)
    {
        if (!IsLocal) return;
        GlobalPosition = at;
        Velocity = Vector3.Zero;
        NetPosition = at;
    }

    /// <summary>Lokaler Spieler: Blickrichtung setzen (Grad; Konsole <c>tp</c>, Bildaufnahmen).</summary>
    public void LookTo(float yawDeg, float pitchDeg)
    {
        if (!IsLocal) return;
        Rotation = new Vector3(0, Mathf.DegToRad(yawDeg), 0);
        _head.Rotation = new Vector3(Mathf.DegToRad(pitchDeg), 0, 0);
        NetYaw = Rotation.Y;
        NetPitch = _head.Rotation.X;
    }

    /// <summary>Dev/Test: Startpunkt per <c>--tp=x,y,z[,gierwinkel]</c> setzen.</summary>
    private void ApplyTeleportArg()
    {
        var v = CmdArgs.Get("tp").Split(',');
        if (v.Length < 3) return;
        NetPosition = new Vector3(v[0].ToFloat(), v[1].ToFloat(), v[2].ToFloat());
        if (v.Length > 3) NetYaw = Mathf.DegToRad(v[3].ToFloat());
    }

    /// <summary>Testlauf ohne Eingabe: laeuft ein paar Sekunden einen Bogen und bleibt dann stehen.</summary>
    private Vector2 BotInput(float dt)
    {
        var walkS = CmdArgs.GetFloat("bot-walk-s", 4f);
        _botTime += dt;
        if (CmdArgs.Has("bot-path")) return BotPath(dt);
        if (CmdArgs.Has("bot-gather"))
            return GetNodeOrNull<World.ResourceNodes>("../../ResourceNodes")?.Nearest(GlobalPosition) is { } node ? BotApproach(node.GlobalPosition) : Vector2.Zero;
        if (CmdArgs.Has("bot-report") && Fires.FireSystem.Current is { } fires)
        {
            // Erst zum Rauch drehen (der Interactor markiert), dann zum Funkgeraet.
            var open = System.Linq.Enumerable.FirstOrDefault(fires.Fires, f => !f.Marked && !f.Reported);
            if (open is null) return BotApproach(fires.RadioNode.GlobalPosition);
            var to = open.Position - GlobalPosition;
            Rotation = new Vector3(0, Mathf.Atan2(-to.X, -to.Z), 0);
            BotAimed = true;
            return Vector2.Zero;
        }
        if (CmdArgs.Has("bot-fell"))
            return World.TreeFelling.Current?.NearestForBot(GlobalPosition) is { } trunk ? BotApproach(trunk) : Vector2.Zero;
        if (CmdArgs.Has("bot-repair"))
            return Build.TowerRepair.Current?.NearestForBot(GlobalPosition) is { } spot ? BotApproach(spot.GlobalPosition) : Vector2.Zero;
        if (CmdArgs.Has("bot-checkin"))
            return Fires.FireSystem.Current?.RadioNode is { } radio ? BotApproach(radio.GlobalPosition) : Vector2.Zero;
        if (CmdArgs.Has("bot-store"))
            return Items.Stockpile.Current?.Crate is { } crate ? BotApproach(crate.AimPoint) : Vector2.Zero;
        if (CmdArgs.Has("bot-campfire"))
            return Build.CraftService.Current?.Fire is { } fire ? BotApproach(fire.AimPoint) : Vector2.Zero;
        if (CmdArgs.Has("bot-order"))
            return Items.OrderService.Current?.Board is { } board ? BotApproach(board.AimPoint) : Vector2.Zero;
        if (CmdArgs.Has("bot-open-drop"))
            return Items.OrderService.Current?.Crate is { } drop ? BotApproach(drop.AimPoint) : Vector2.Zero;
        if (CmdArgs.Has("bot-sleep"))
            return World.SleepService.Current?.StartCot is { } cot ? BotApproach(cot.GlobalPosition) : Vector2.Zero;
        if (_botTime > walkS) return Vector2.Zero;
        RotateY(Mathf.DegToRad(CmdArgs.GetFloat("bot-turn", 20f)) * dt);
        return new Vector2(0, -1);
    }

    /// <summary>Testlauf <c>--bot-gather</c> / <c>--bot-sleep</c>: zum Ziel gehen und hinschauen; ausgeloest wird ueber den Interactor.</summary>
    private Vector2 BotApproach(Vector3 aim)
    {
        var flat = new Vector3(aim.X - GlobalPosition.X, 0, aim.Z - GlobalPosition.Z);
        Rotation = new Vector3(0, Mathf.Atan2(-flat.X, -flat.Z), 0);
        var eye = _head.GlobalPosition;
        _head.Rotation = new Vector3(Mathf.Atan2(aim.Y - eye.Y, flat.Length()), 0, 0);
        return flat.Length() > GameData.Tuning.F("interact.range_m") * 0.5f ? new Vector2(0, -1) : Vector2.Zero;
    }

    private int _pathIndex;
    private float _pathLog;
    private float _pathStuck;
    private Vector3 _pathLast;

    /// <summary>
    /// Testlauf <c>--bot-path=x,z;x,z;…</c>: laeuft die Wegpunkte der Reihe nach ab (nur Richtung, kein Springen) und
    /// meldet die Lage. So laesst sich pruefen, ob ein Weg (Turmtreppe bis in die Kabine) ohne Sprung begehbar ist.
    /// </summary>
    private Vector2 BotPath(float dt)
    {
        var points = CmdArgs.Get("bot-path").Split(';', System.StringSplitOptions.RemoveEmptyEntries);
        if ((_pathLog -= dt) <= 0f)
        {
            _pathLog = 0.5f;
            var p = GlobalPosition;
            _pathStuck = p.DistanceTo(_pathLast) < 0.05f && _pathIndex < points.Length ? _pathStuck + 0.5f : 0f;
            _pathLast = p;
            GD.Print($"[Bot] Pfad {_pathIndex}/{points.Length} pos {p.X:0.00},{p.Y:0.00},{p.Z:0.00}" + (_pathStuck >= 1.5f ? " HAENGT" : ""));
            if (_pathStuck >= 1.5f && _pathStuck < 2.1f)
                for (var i = 0; i < GetSlideCollisionCount(); i++)
                {
                    var c = GetSlideCollision(i);
                    var shape = c.GetColliderShape() as Node3D;
                    var box = shape is CollisionShape3D cs ? cs.GlobalTransform * cs.Shape.GetDebugMesh().GetAabb() : default;
                    GD.Print($"[Bot] Hindernis {shape?.Name} n={c.GetNormal()} bei {c.GetPosition()} Kasten {box.Position} + {box.Size}");
                }
        }
        if (_pathIndex >= points.Length) return Vector2.Zero;
        var v = points[_pathIndex].Split(',');
        var flat = new Vector3(v[0].ToFloat() - GlobalPosition.X, 0, v[1].ToFloat() - GlobalPosition.Z);
        if (flat.Length() < 0.25f)
        {
            GD.Print($"[Bot] Pfad Punkt {_pathIndex} erreicht y={GlobalPosition.Y:0.00}");
            _pathIndex++;
            return Vector2.Zero;
        }
        Rotation = new Vector3(0, Mathf.Atan2(-flat.X, -flat.Z), 0);
        return new Vector2(0, -1);
    }

    /// <summary>
    /// Stufen steigen: Ist der Weg nach vorn von einer niedrigen Kante versperrt (Bretterkante am Podest, Tuerschwelle,
    /// selbst gebauter Boden), hebt sich der Spieler bis <c>player.step_height_m</c> darueber, wenn oben Platz und Boden ist.
    /// </summary>
    private void StepUp(Vector3 horizontal, float dt)
    {
        if (horizontal.LengthSquared() < 0.01f) return;
        var t = GameData.Tuning;
        var step = t.F("player.step_height_m");
        var from = GlobalTransform;
        if (!TestMove(from, horizontal * dt)) return; // freie Bahn
        if (TestMove(from, Vector3.Up * step)) return; // kein Platz ueber dem Kopf
        var raised = from.Translated(Vector3.Up * step);
        var dir = horizontal.Normalized();
        foreach (var reach in t.FArr("player.step_reach_m"))
        {
            if (TestMove(raised, dir * reach)) continue;
            var over = raised.Translated(dir * reach);
            var hit = new KinematicCollision3D();
            if (!TestMove(over, Vector3.Down * step, hit)) continue; // darunter nichts: keine Stufe
            if (hit.GetNormal().Dot(Vector3.Up) < Mathf.Cos(FloorMaxAngle)) continue;
            var landed = over.Origin + hit.GetTravel();
            if (landed.Y <= from.Origin.Y + t.F("player.step_min_m")) return;
            GlobalPosition = landed;
            return;
        }
    }
}
