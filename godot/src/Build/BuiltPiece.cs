using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Ein gesetztes Teil in der Welt (<see cref="BuildService"/>): Koerper auf dem World-Layer (steht im Weg, traegt den Spieler)
/// und auf dem Interaktions-Layer (Blickstrahl). Kaputte Teile (Zustand <c>broken</c>, Startteile der Turmruine) repariert man mit
/// der Interaktionstaste gegen den Reparatur-Anteil der Kosten; abgebaut wird ueber die Taste <c>dismantle</c> (das prueft der Dienst selbst).
/// <para><b>Moebel:</b> Hat das Moebel eine Funktion (<see cref="FurnitureUse"/>: Lagerkiste, Bett, Ofen), benutzt die Interaktionstaste es
/// sofort, genau wie die festen Start-Objekte (einlagern, hinlegen, Kochliste). Moebel ohne Bedienung hebt sie auf (halten). Aufheben geht
/// bei jedem Moebel ueber <c>dismantle</c> halten; getragen laesst es sich neu stellen oder mit derselben Taste zerlegen
/// (<c>BuildService.Placement.cs</c>). Lampen (<see cref="FurnitureUse.Light"/>) leuchten ab der Daemmerung von selbst.</para>
/// <para>Kollision: Quader aus <see cref="BuildShapes"/>; die heile Treppe als Rampe mit Gelaender (<see cref="BuildVisual.StairShapes"/>).
/// Kaputte Treppen und haengende Gelaender nehmen das Dreiecksnetz ihres Modells: Die kaputte Treppe hat damit keine Rampe und
/// bleibt an der Luecke unpassierbar, bis sie repariert ist.</para>
/// </summary>
public partial class BuiltPiece : StaticBody3D, IInteractable, IToolUser
{
    private const uint WorldLayer = 1;

    private BuildService _owner = null!;
    private bool _furniture;
    private string _nameKey = "";
    private OmniLight3D? _light;
    private float _lightEnergy;
    private double _lightWait;

    /// <summary>Was das Moebel kann (Bauteile: nichts).</summary>
    public FurnitureUse Function { get; private set; }
    public bool IsFurniture => _furniture;
    /// <summary>Halbe Diagonale der Grundflaeche: so weit kann die getroffene Flaeche von der Mitte weg sein (Reichweite beim Host).</summary>
    public float Reach { get; private set; }

    public Placed Data { get; private set; } = null!;
    /// <summary>Mitte des Teils: Zielpunkt fuer die Reichweite und den Test-Bot.</summary>
    public Vector3 AimPoint { get; private set; }
    /// <summary>Kaputtes Bauteil: Interagieren repariert.</summary>
    public bool Repairable => !_furniture && PartState.Repairable(Data.State);

    /// <summary>Die Interaktionstaste benutzt das Moebel (statt es aufzuheben).</summary>
    public bool Usable => FurnitureRules.Interactive(Function);

    public string PromptText => Repairable
        ? string.Format(Tr("HUD_REPAIR_PROMPT"), Tr(_nameKey), _owner.MaterialList(_owner.RepairCost(Data)))
        : Usable
            ? string.Format(Tr(_furniture ? "BUILD_PROMPT_USE" : "BUILD_PROMPT_USE_PART"), UsePrompt(), BuildService.KeyName(InputSetup.Dismantle))
            : string.Format(Tr(_furniture ? "BUILD_PROMPT_FURNITURE" : "BUILD_PROMPT_PART"),
                Function == FurnitureUse.Clock ? $"{Tr(_nameKey)} · {TimeService.Instance.ClockText}" : Tr(_nameKey),
                BuildService.KeyName(InputSetup.Interact), BuildService.KeyName(InputSetup.Dismantle));
    public float HoldTimeS => Repairable ? GameData.Tuning.F("repair.hold_time_s") : Usable ? 0f : GameData.Tuning.F("build.place.pickup_hold_s");
    /// <summary>
    /// Ziel der Interaktionstaste sind Moebel (Lagerkiste, Bett und Ofen: ihre Funktion; alle anderen: aufheben) und kaputte Bauteile
    /// (reparieren). Heile Bauteile zeigen keinen Hinweis (sonst stuende an jeder Wand einer).
    /// </summary>
    public bool Available => (_furniture || Repairable || Usable) && !_owner.Busy;
    public string? ToolId => Repairable ? "hammer" : null;

    /// <summary>Hinweis der Funktion, mit denselben Texten wie an den festen Start-Objekten (Lagerkiste, Feldbett, Lagerfeuer).</summary>
    private string UsePrompt() => Function switch
    {
        FurnitureUse.Storage => $"{Tr(_nameKey)}: {Tr("STORAGE_DEPOSIT")}",
        FurnitureUse.Sleep => SleepService.Current?.LocalSleeping == true ? Tr("BED_WAKE") : string.Format(Tr("BED_SLEEP"), Tr(_nameKey)),
        FurnitureUse.Cook => CraftService.Current?.CookPrompt() is { Length: > 0 } cooking ? cooking : $"{Tr(_nameKey)}: {Tr("COOK_PROMPT")}",
        FurnitureUse.Sit => $"{Tr(_nameKey)}: {Tr(_def?.WaterM is null ? "SEAT_SIT" : "SEAT_BATHE")}",
        FurnitureUse.Map => $"{Tr(_nameKey)}: {Tr("MAP_OPEN")}",
        FurnitureUse.Forecast => $"{Tr(_nameKey)}: {Tr("FORECAST_READ")}",
        FurnitureUse.Door => $"{Tr(_nameKey)}: {Tr(Closed ? "DOOR_OPEN" : "DOOR_CLOSE")}",
        FurnitureUse.Bell => $"{Tr(_nameKey)}: {Tr("BELL_RING")}",
        FurnitureUse.Garden => GardenPrompt(),
        FurnitureUse.Coop => CoopPrompt(),
        FurnitureUse.Photo => PhotoPrompt(),
        FurnitureUse.Mail => MailPrompt(),
        FurnitureUse.Finds when World.Curios.Current is { } curios => curios.ShelfPrompt(Tr(_nameKey)),
        FurnitureUse.Radio => $"{Tr(_nameKey)}: {Tr(Data.Flag <= 0 ? "RADIO_ON" : Data.Flag < GameData.Tuning.Count("audio.sources.table_radio.stations") ? "RADIO_NEXT" : "RADIO_OFF")}",
        _ => Tr(_nameKey),
    };

    public void Interact()
    {
        if (Repairable) _owner.RequestRepair(Data.Uid);
        else switch (Function)
        {
            case FurnitureUse.Storage: Stockpile.Current?.RequestDeposit(Data.Uid); break;
            case FurnitureUse.Sleep: SleepService.Current?.RequestToggle(Data.Uid); break;
            case FurnitureUse.Cook when CraftService.Current is { } craft:
                if (craft.CookState != CraftService.CookPhase.Idle) craft.InteractCooking(Data.Uid);
                else craft.OpenCookMenu(Data.Uid);
                break;
            case FurnitureUse.Cook: break;
            case FurnitureUse.Sit: _owner.LocalPlayer?.SitOn(this); break;
            case FurnitureUse.Map: UI.Hud.OpenTab(UI.MapTab.Title); break;
            case FurnitureUse.Forecast: Items.InventoryService.Current?.ShowLocal(World.WorldWeather.ForecastText(TimeService.Instance.Day)); break;
            case FurnitureUse.Door or FurnitureUse.Bell or FurnitureUse.Garden or FurnitureUse.Coop or FurnitureUse.Radio or FurnitureUse.Photo: _owner.RequestUse(Data.Uid); break;
            case FurnitureUse.Mail: ReadMail(); break;
            case FurnitureUse.Finds: World.Curios.Current?.ReadNote(); break;
            default: _owner.BeginMove(Data.Uid); break;
        }
    }

    public void Setup(BuildService owner, Placed data, BuildEntry entry, BuildShape shape)
    {
        _owner = owner;
        _entry = entry;
        Data = data;
        _furniture = entry.Kind == BuildKind.Furniture;
        Function = FurnitureRules.UseOf(GameData.Db, GameData.Tuning, entry.Id);
        _nameKey = entry.NameKey;
        Name = $"Piece_{data.Uid}";
        Position = data.Pos;
        Rotation = new Vector3(0, Mathf.DegToRad(data.YawDeg), 0);
        CollisionMask = 0;
        CollisionLayer = entry.OnWall ? Interactor.InteractLayer : WorldLayer | Interactor.InteractLayer; // Wandmoebel stehen niemandem im Weg

        var visual = BuildVisual.Create(GameData.Db, GameData.Tuning, entry, shape, ghost: null, data.State, closed: Closed);
        var shear = owner.ShearOf(data);
        visual.Basis = shear;
        var (min, max) = (Vector3.Inf, -Vector3.Inf);
        var hanging = !_furniture && data.State != PartState.Ok && (entry.Slot == BuildCatalog.SlotStair || entry.Slot == BuildCatalog.SlotRailing) &&
                      BuildVisual.ModelName(GameData.Db, entry, data.State).EndsWith(PartState.ModelSuffix(data.State));
        var meshes = hanging ? BuildVisual.TrimeshShapes(visual) : new List<CollisionShape3D>();
        if (meshes.Count > 0)
        {
            // Kaputt: Dreiecksnetz des Modells (Treppe ohne Rampe, Gelaender haengt). Umriss fuer den Zielpunkt aus der Gestalt.
            foreach (var mesh in meshes) AddChild(mesh);
            (min, max) = shape.Ramp is { } r
                ? (new Vector3(-r.Width / 2f, 0, -r.Run), new Vector3(r.Width / 2f, r.Rise, 0))
                : BuildVisual.Bounds(shape.Solid.Count > 0 ? shape.Solid : shape.Visual);
        }
        else
        {
            (min, max) = AddCollision(shape, shear);
            if (shape.Ramp is { } ramp)
            {
                // Ohne Modell der kaputten Treppe gibt es auch keine Rampe: unpassierbar bis zur Reparatur.
                if (data.State == PartState.Ok)
                    foreach (var part in BuildVisual.StairShapes(ramp)) AddChild(part);
                (min, max) = (min.Min(new Vector3(-ramp.Width / 2f, 0, -ramp.Run)), max.Max(new Vector3(ramp.Width / 2f, ramp.Rise, 0)));
            }
        }
        AimPoint = data.Pos + Basis * ((min + max) / 2f);
        Reach = new Vector2(max.X - min.X, max.Z - min.Z).Length() / 2f;
        AddChild(visual);
        _visual = visual;
        (CanPaintFace, CanPaintTrim) = PaintMaterials.SlotsOf(visual);
        if (_furniture) _def = GameData.Db.FurnitureById[data.Id];
        ShowPaint(data.Paint);
        World.RenderLayers.MarkShelter(visual);
        _leaf = visual.GetNodeOrNull<Node3D>("Leaf");
        AddYard(shape);
        if (Function == FurnitureUse.Light || _def is { LightM: not null, FireM: null }) AddLight(); // auch die Laterne am Badezuber
        if (Function == FurnitureUse.Clock) AddTick();
        if (Function == FurnitureUse.Radio) TuneRadio();
        ShowPhoto();
        ShowFinds();
    }

    /// <summary>Wanduhr: leises Ticken als Schleife am Moebel (<c>audio.sources.clock</c>).</summary>
    private void AddTick() => AddLoop("audio.sources.clock", GameData.Tuning.S("audio.sources.clock.path"));

    /// <summary>Kofferradio: spielt den Sender aus <see cref="Placed.Flag"/>, 0 = aus.</summary>
    private void TuneRadio()
    {
        const string p = "audio.sources.table_radio";
        if (GetNodeOrNull("Tick") is { } old)
        {
            RemoveChild(old);
            old.QueueFree();
        }
        if (Data.Flag > 0 && Data.Flag <= GameData.Tuning.Count($"{p}.stations")) AddLoop(p, GameData.Tuning.S($"{p}.stations.{Data.Flag - 1}"));
    }

    /// <summary>Klangschleife am Moebel, Lautstaerke und Reichweite aus <paramref name="p"/>. Ohne Tonausgabe (Tests) nichts.</summary>
    private void AddLoop(string p, string path)
    {
        var t = GameData.Tuning;
        if (AudioServer.GetDriverName() == "Dummy" || !ResourceLoader.Exists(path)) return;
        var stream = Res.Load<AudioStream>(path);
        if (stream is AudioStreamWav { LoopMode: AudioStreamWav.LoopModeEnum.Disabled } wav)
        {
            wav = (AudioStreamWav)wav.Duplicate();
            wav.LoopMode = AudioStreamWav.LoopModeEnum.Forward;
            wav.LoopEnd = (int)(wav.Data.Length / (wav.Stereo ? 4 : 2));
            stream = wav;
        }
        var player = new AudioStreamPlayer3D
        {
            Name = "Tick", Stream = stream, Bus = t.S("audio.sources.bus"), VolumeDb = t.F($"{p}.volume_db"),
            AttenuationModel = AudioStreamPlayer3D.AttenuationModelEnum.InverseDistance,
            UnitSize = t.F($"{p}.unit_size_m"), MaxDistance = t.F($"{p}.max_distance_m"), Autoplay = true,
        };
        AddChild(player);
    }

    /// <summary>Lampe: warmes Punktlicht aus <c>build.function.light</c>, Helligkeit nach Uhrzeit und Wetter wie die Kabinenlampe (<see cref="DayLight.LampNow"/>).</summary>
    private void AddLight()
    {
        var t = GameData.Tuning;
        const string p = "build.function.light";
        _lightEnergy = t.F($"{p}.energy");
        _light = new OmniLight3D
        {
            Name = "Light", Position = _def?.LightM is { } at ? new Vector3(at[0], at[1], at[2]) : Vector3.Up * t.F($"{p}.offset_y_m"), LightColor = BuildShapes.Rgb(t.FArr($"{p}.color")),
            OmniRange = _def?.LightRangeM ?? t.F($"{p}.range_m"), OmniAttenuation = t.F($"{p}.attenuation"), ShadowEnabled = t.B($"{p}.shadow"), Visible = false,
        };
        World.RenderLayers.SkipBulkShadows(_light);
        AddChild(_light);
        if (_def?.ShadeMat is { } shade) AddShade(shade);
    }

    /// <summary>Licht unter einem Dach (<c>build.function.light.indoor</c>): Schatten, damit es nicht durch die Waende scheint, und nur in der Naehe.</summary>
    public static void Indoor(OmniLight3D light, bool indoor)
    {
        var t = GameData.Tuning;
        const string p = "build.function.light";
        light.ShadowEnabled = t.B(indoor ? $"{p}.indoor.shadow" : $"{p}.shadow");
        if (indoor) World.RenderLayers.OnlyShelterShadows(light);
        else World.RenderLayers.SkipBulkShadows(light);
        light.ShadowBlur = indoor ? t.F($"{p}.indoor.shadow_blur") : 1f;
        light.DistanceFadeEnabled = indoor;
        light.DistanceFadeBegin = light.DistanceFadeShadow = t.F($"{p}.indoor.fade_begin_m");
        light.DistanceFadeLength = t.F($"{p}.indoor.fade_length_m");
    }

    /// <summary>Die Lampe steht drinnen oder draussen. Drinnen wirft ihr eigenes Gehaeuse keinen Schatten, es umschliesst die Flamme.</summary>
    public void SetIndoor(bool indoor)
    {
        if (_light is null) return;
        Indoor(_light, indoor);
        foreach (var node in FindChildren("*", nameof(GeometryInstance3D), true, false))
            ((GeometryInstance3D)node).CastShadow = indoor ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On;
    }

    public override void _Ready() => SetProcess(_light is not null || _crop is not null || _nest is not null || _mailFlag is not null);

    public override void _Process(double delta)
    {
        if ((_lightWait -= delta) > 0) return;
        _lightWait = GameData.Tuning.F("build.function.light.update_s");
        UpdateCrop();
        UpdateEggs();
        UpdateMail();
        if (_light is null) return;
        var factor = DayLight.LampNow();
        _light.Visible = factor > 0f;
        _light.LightEnergy = _lightEnergy * factor;
        UpdateGlow(factor);
    }

    private Node3D? _visual;
    private string _cladding = "";

    /// <summary>Verkleidung dieser Wand: die eigene oder, mit Oeffnung, die der Nachbarn.</summary>
    public string Cladding => _cladding.Length > 0 ? _cladding : GameData.Db.PartById.TryGetValue(Data.Id, out var part) ? part.Cladding ?? "" : "";
    private BuildEntry _entry = null!;

    /// <summary>Wand mit Oeffnung: Modell in der Verkleidung ihrer Nachbarwaende (leer = Bretter). Nur das Bild wechselt.</summary>
    public void SetCladding(string cladding)
    {
        if (_cladding == cladding || _visual is not { } old || Data.State != PartState.Ok) return;
        _cladding = cladding;
        var (db, t) = (GameData.Db, GameData.Tuning);
        var visual = BuildVisual.Create(db, t, _entry, BuildShapes.Part(t, db.PartById[Data.Id]), ghost: null, Data.State, cladding: cladding);
        (visual.Basis, visual.Visible) = (old.Basis, old.Visible);
        World.RenderLayers.MarkShelter(visual);
        RemoveChild(old);
        old.QueueFree();
        AddChild(visual);
        _visual = visual;
        ShowPaint(Data.Paint);
    }

    /// <summary>Hat das Modell eine Flaeche bzw. Rahmen und Leisten zum Streichen?</summary>
    public bool CanPaintFace { get; private set; }
    public bool CanPaintTrim { get; private set; }
    /// <summary>Moebel mit Stoff, der sich umfaerben laesst (<c>fabric</c>).</summary>
    public bool CanPaintFabric => _def?.Fabric is not null;

    /// <summary>Nimmt das Teil an diesem Platz Farbe an? <see cref="PaintSlot.Inside"/> ist bei Waenden die Innenseite, bei Moebeln der Stoff.</summary>
    public bool CanPaint(PaintSlot slot) => slot switch
    {
        PaintSlot.Trim => CanPaintTrim,
        PaintSlot.Inside => IsWall ? CanPaintFace : CanPaintFabric,
        _ => CanPaintFace,
    };
    /// <summary>Wand: Aussen- und Innenseite sind getrennt gestrichen.</summary>
    public bool IsWall => !_furniture && _entry.Slot == BuildCatalog.SlotWall;

    /// <summary>Neuer Anstrich (alle Peers).</summary>
    public void SetPaint(int paint)
    {
        Data = Data with { Paint = paint };
        ShowPaint(paint);
    }

    /// <summary>
    /// Anstrich zeigen, ohne ihn zu uebernehmen (Vorschau). Ungestrichen zeigen Startteile des Turms die Farben der Ruine
    /// (<c>build.place.start_paint</c>), Bauteile ihre rohe Oberflaeche (<c>build.paint.raw</c>) und Moebel die Farben ihres Modells.
    /// </summary>
    public void ShowPaint(int paint)
    {
        if (_visual is null || (!CanPaintFace && !CanPaintTrim && !CanPaintFabric)) return;
        var (db, t) = (GameData.Db, GameData.Tuning);
        (Color, Color)? start = null;
        if (Data.Tag.Length > 0 && !_furniture)
        {
            var floorLike = _entry.Slot == BuildCatalog.SlotFloor || Data.State == PartState.Boarded;
            start = (BuildShapes.Rgb(t.FArr(floorLike ? "build.place.start_paint.floor_a" : "build.place.start_paint.wall_a")), BuildShapes.Rgb(t.FArr("build.place.start_paint.wall_b")));
        }
        var model = WallCladding.Model(BuildVisual.ModelName(db, _entry, Data.State), _cladding);
        PaintMaterials.Apply(_visual, paint, IsWall, _furniture ? null : PaintMaterials.Raw(t, model), _furniture ? null : PaintMaterials.Raw(t, model, PaintSlot.Trim), start, _furniture ? "PAINT" : PaintMaterials.Ground(t, model), _def?.Fabric);
        PaintGables();
    }

    /// <summary>Einsatz (Fenster) um <paramref name="shift"/> verschoben zeichnen (Weltrichtung). Kollision und Blickziel bleiben.</summary>
    public void ShiftVisual(Vector3 shift)
    {
        if (_visual is not null) _visual.Position = Basis.Inverse() * shift;
    }

    /// <summary>Bild aus, solange die Vorschau zum Aufwerten genau hier liegt (Kollision und Blickziel bleiben).</summary>
    public void ShowVisual(bool shown)
    {
        if (_visual is not null) _visual.Visible = shown;
    }

    /// <summary>Aufgehoben (lokal, waehrend der Bauplanphase): unsichtbar und nicht im Weg, bis gesetzt oder abgebrochen wird.</summary>
    public void SetCarried(bool carried)
    {
        Visible = !carried;
        if (GetNodeOrNull<AudioStreamPlayer3D>("Tick") is { } tick) tick.StreamPaused = carried;
        foreach (var child in GetChildren())
            if (child is CollisionShape3D shape) shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, carried);
    }
}

/// <summary>
/// Sichtbarer Teil eines gesetzten Teils oder seiner Vorschau: das Modell <c>SM_Build_&lt;id&gt;[_Broken|_Boarded]</c> bzw.
/// <c>SM_Furn_&lt;id&gt;</c> (sonst <c>furniture.model</c>), und nur wenn keines da ist, die Quader der Gestalt.
/// </summary>
public static partial class BuildVisual
{
    public const string PaintA = "PAINT_A", PaintB = "PAINT_B";

    /// <summary>
    /// Name des Modells fuer einen Eintrag im Zustand <paramref name="state"/>; leer = es gibt keines (Quader als Rueckfall).
    /// Fehlt die Zustands-Variante, gilt das heile Modell.
    /// </summary>
    public static string ModelName(GameDb db, BuildEntry entry, string state = PartState.Ok)
    {
        if (entry.Kind == BuildKind.Part)
        {
            var name = $"SM_Build_{entry.Id}";
            if (PartState.ModelSuffix(state) is { Length: > 0 } suffix && ModelLib.Exists(name + suffix)) return name + suffix;
            return ModelLib.Exists(name) ? name : "";
        }
        if (entry.Kind != BuildKind.Furniture) return "";
        var own = $"SM_Furn_{entry.Id}";
        if (ModelLib.Exists(own)) return own;
        return db.FurnitureById[entry.Id].Model is { } model && ModelLib.Exists(model) ? model : "";
    }

    /// <param name="ghost">Null = echtes Teil; sonst das halbtransparente Material der Vorschau (gruen/rot, liegt ueber dem ganzen Modell).</param>
    public static Node3D Create(GameDb db, Tuning t, BuildEntry entry, BuildShape shape, Material? ghost, string state = PartState.Ok, bool closed = true,
        string? cladding = null)
    {
        var root = new Node3D { Name = "Visual" };
        if (WallCladding.Model(ModelName(db, entry, state), cladding) is { Length: > 0 } model)
        {
            var node = Res.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>();
            AddModel(root, node, entry, shape, model, closed);
            AddHanging(root, db, entry);
            if (ghost is not null) Tint(root, ghost);
            return root;
        }
        var main = new StandardMaterial3D { AlbedoColor = BuildShapes.MainColor(t, entry.Cost), Roughness = 0.9f };
        var glass = new StandardMaterial3D { AlbedoColor = BuildShapes.Rgb(t.FArr("build.place.colors.glass")), Roughness = 0.2f };
        AddFallback(root, t, shape, ghost, main, glass, entry.Slot == BuildCatalog.SlotInsert, closed);
        return root;
    }

    /// <summary>Haengendes Teil des Moebels (<c>sway_model</c>), auch in der Vorschau; bewegt wird es von <see cref="Sway"/>.</summary>
    private static void AddHanging(Node3D root, GameDb db, BuildEntry entry)
    {
        if (entry.Kind != BuildKind.Furniture || db.FurnitureById[entry.Id] is not { SwayModel: { } model, SwayM: { } at } || !ModelLib.Exists(model)) return;
        var hanging = new Node3D { Name = "Hanging", Position = new Vector3(at[0], at[1], at[2]) };
        hanging.AddChild(Res.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>());
        root.AddChild(hanging);
    }

    /// <summary>Material der Vorschau: halbtransparent, ohne Schatten und Licht, Farbe setzt der Dienst (gruen/rot).</summary>
    public static StandardMaterial3D GhostMaterial(float alpha) => new()
    {
        Transparency = BaseMaterial3D.TransparencyEnum.Alpha, ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
        AlbedoColor = new Color(1, 1, 1, alpha), CullMode = BaseMaterial3D.CullModeEnum.Disabled,
    };

    private static void Tint(Node node, Material material)
    {
        if (node is GeometryInstance3D geo)
        {
            geo.MaterialOverride = material;
            geo.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        }
        foreach (var child in node.GetChildren()) Tint(child, material);
    }

    /// <summary>Dreiecksnetze aller Meshes unter <paramref name="visual"/> als Kollision, im Koordinatensystem von <paramref name="visual"/>s Elternteil.</summary>
    public static List<CollisionShape3D> TrimeshShapes(Node3D visual)
    {
        var list = new List<CollisionShape3D>();
        Collect(visual, visual.Transform, list);
        return list;

        static void Collect(Node node, Transform3D local, List<CollisionShape3D> list)
        {
            if (node is MeshInstance3D { Mesh: { } mesh } && mesh.CreateTrimeshShape() is { } shape)
                list.Add(new CollisionShape3D { Name = $"Mesh{list.Count}", Shape = shape, Transform = local });
            foreach (var child in node.GetChildren().OfType<Node3D>()) Collect(child, local * child.Transform, list);
        }
    }

    /// <summary>Kollision der Treppe als schraeger Quader, Oberseite auf der Lauflinie (Masse wie frueher in <c>World/TowerCollision.cs</c>).</summary>
    public static CollisionShape3D RampShape(BuildRamp ramp) => Slab("StairRamp", ramp, 0f, ramp.Thickness, ramp.Width, -ramp.Thickness / 2f, ramp.LeadIn, 0f);

    /// <summary>Rampe und, wenn die Treppe eines hat, beidseits das Gelaender (beginnt erst <see cref="BuildRamp.RailStart"/> nach dem Antritt).</summary>
    public static IEnumerable<CollisionShape3D> StairShapes(BuildRamp ramp)
    {
        yield return RampShape(ramp);
        if (ramp.RailHeight <= 0f || ramp.RailThickness <= 0f) yield break;
        foreach (var side in new[] { -1f, 1f })
            yield return Slab("StairRail", ramp, side * (ramp.Width + ramp.RailThickness) / 2f, ramp.RailHeight, ramp.RailThickness, ramp.RailHeight / 2f, 0f, ramp.RailStart);
    }

    /// <summary>
    /// Quader entlang der Lauflinie (Antritt im Ursprung, Lauf nach −Z, Hoehe +Y). <paramref name="lift"/> verschiebt ihn senkrecht
    /// zur Lauflinie (negativ = Oberseite liegt auf der Linie), <paramref name="leadIn"/> verlaengert ihn vor den Antritt,
    /// <paramref name="start"/> laesst ihn erst so weit nach dem Antritt beginnen.
    /// </summary>
    private static CollisionShape3D Slab(string name, BuildRamp ramp, float sideOffset, float height, float width, float lift, float leadIn, float start)
    {
        var top = new Vector3(0, ramp.Rise + ramp.TopExtra, -ramp.Run);
        var bottom = start > 0f ? top * (start / ramp.Run) : new Vector3(0, 0, leadIn);
        var along = top - bottom;
        // Drehung um X: die lokale −Z-Achse des Quaders zeigt die Lauflinie hinauf.
        var basis = new Basis(Vector3.Right, Mathf.Atan2(along.Y, -along.Z));
        var center = (bottom + top) / 2f + basis.Y * lift + Vector3.Right * sideOffset;
        return new CollisionShape3D
        {
            Name = name,
            Shape = new BoxShape3D { Size = new Vector3(width, height, along.Length()) },
            Transform = new Transform3D(basis, center),
        };
    }

    /// <summary>Umriss der Gestalt (kleinste und groesste Ecke) im Koordinatensystem des Teils.</summary>
    public static (Vector3 Min, Vector3 Max) Bounds(IEnumerable<BuildBox> boxes)
    {
        var (min, max) = (Vector3.Inf, -Vector3.Inf);
        foreach (var box in boxes) (min, max) = (min.Min(box.Center - box.Size / 2f), max.Max(box.Center + box.Size / 2f));
        return (min, max);
    }
}
