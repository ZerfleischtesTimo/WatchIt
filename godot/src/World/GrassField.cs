using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Dichtes Gras um die Kamera (<c>tuning.json</c> → <c>grass</c>): Kacheln im Umkreis, je Kachel ein MultiMesh mit
/// Grasbuescheln (und eines mit Bluetengruppen). Reine Darstellung, auf jedem Rechner gleich (aus der Kachelkoordinate
/// gerechnet), ohne Kollision. Die Bueschel stehen nur auf Gras und (spaerlicher, niedriger) auf Waldboden, nicht auf
/// Weg und Fels, nicht in den freigehaltenen Kreisen, nicht am Turm und nicht unter Wasser.
/// Nach aussen duennt das Gras aus: jede Instanz hat einen Rang 0..1 (Reihenfolge im MultiMesh), gezeichnet werden
/// nur die Instanzen bis zum Anteil <see cref="Keep"/>; der Shader <c>grass_blade.gdshader</c> rechnet denselben
/// Anteil und laesst die Bueschel an der Grenze in den Boden schrumpfen (kein Aufpoppen).
/// Ohne Renderer (Tests) oder mit <c>grass.enabled</c> false passiert nichts.
/// </summary>
public partial class GrassField : Node3D
{
    public static GrassField? Current { get; private set; }

    /// <summary>12 Werte Lage (3x4, zeilenweise) + 4 Werte Zusatzdaten (Wald, Zufall, Bluetenfarbe, Rang).</summary>
    private const int Stride = 16;

    /// <summary>Uniforms aus ground_common.gdshaderinc: vom Gelaende-Material uebernommen, damit Gras und Boden denselben Ton treffen.</summary>
    public static readonly string[] SharedGround =
    {
        "c_grass", "c_grass_dry", "c_grass_lush", "c_forest_floor", "c_moss", "c_needles", "c_forest_bare",
        "patch_m", "patch_dry", "patch_lush", "floor_cell_m", "floor_moss", "floor_needles", "floor_bare",
    };

    private sealed class Tile
    {
        public required MultiMeshInstance3D Grass, Flowers;
        public int GrassCount, FlowerCount, GrassShown = -1, FlowersShown = -1;
        public (int X, int Z) Key;
    }

    /// <summary>Kleiner, fester Zufallsgenerator (xorshift), damit eine Kachel ohne Engine-Aufrufe entsteht.</summary>
    private struct Rng
    {
        private uint _s;
        public Rng(uint seed) { _s = seed == 0 ? 0x9E3779B9u : seed; Next(); Next(); }
        public uint Next() { _s ^= _s << 13; _s ^= _s >> 17; _s ^= _s << 5; return _s; }
        public float F() => (Next() >> 8) * (1f / 16777216f);
        public float Range(float a, float b) => a + (b - a) * F();
        public int Below(int n) => (int)(Next() % (uint)n);
    }

    private readonly Dictionary<(int, int), Tile> _active = new();
    private readonly Stack<Tile> _pool = new();
    private readonly List<Tile> _release = new();
    private TerrainSampler? _terrain;
    private byte[] _splat = Array.Empty<byte>();
    private int _splatW, _splatH;
    private ArrayMesh _tuft = null!, _flower = null!;
    private float[][] _clearings = Array.Empty<float[]>();
    private float[] _grassBuf = Array.Empty<float>(), _flowerBuf = Array.Empty<float>();
    private int[] _order = Array.Empty<int>();
    private bool _running, _reported;
    private float _quality = 1f;

    // Werte aus dem Tuning (einmal gelesen)
    private float _tile, _radius, _keepMargin, _density, _thinStart, _farShare, _thinCurve, _band;
    private float _half, _roadMax, _rockMax, _towerClear, _minCover, _forestShare, _forestScale, _minScale, _maxScale, _heightJitter, _sink, _beyondLevel;
    private float[] _beyond = Array.Empty<float>();
    private float _flowerShare, _pondLevel = float.NegativeInfinity;
    private float[] _pondCenter = { 0f, 0f }, _pondSize = { 0f, 0f };
    private int _buildsPerFrame, _seed;

    public int ActiveTiles => _active.Count;
    public int Instances => _active.Values.Sum(a => a.GrassCount + a.FlowerCount);

    /// <summary>Anteil der Bueschel, der in dieser Entfernung noch steht (1 nah, far_share am Rand). Gleiche Formel im Shader.</summary>
    public static float Keep(float dist, float thinStart, float radius, float farShare, float curve)
    {
        var t = Mathf.Clamp((dist - thinStart) / Mathf.Max(radius - thinStart, 0.01f), 0f, 1f);
        return Mathf.Lerp(1f, farShare, Mathf.Pow(t, curve));
    }

    /// <summary>Wie viele von <paramref name="count"/> Instanzen (nach Rang sortiert) in dieser Entfernung zu zeichnen sind.</summary>
    public static int Shown(int count, float dist, float thinStart, float radius, float farShare, float curve, float band) =>
        dist >= radius ? 0 : Mathf.Min(count, Mathf.CeilToInt(count * Mathf.Min(1f, Keep(dist, thinStart, radius, farShare, curve) * (1f + band))));

    /// <summary>Waagrechter Abstand eines Punkts zur Kachel (0 = liegt darin).</summary>
    public static float TileDistance((int X, int Z) key, float tile, float x, float z)
    {
        var dx = Mathf.Max(Mathf.Max(key.X * tile - x, x - (key.X + 1) * tile), 0f);
        var dz = Mathf.Max(Mathf.Max(key.Z * tile - z, z - (key.Z + 1) * tile), 0f);
        return Mathf.Sqrt(dx * dx + dz * dz);
    }

    /// <summary>Bueschel je Kachelseite fuer eine Dichte je m2 (versetztes Raster).</summary>
    public static int PerSide(float tile, float densityPerM2) => densityPerM2 <= 0f ? 0 : Mathf.Max(1, Mathf.RoundToInt(tile * Mathf.Sqrt(densityPerM2)));

    /// <summary>Was waechst auf diesem Boden: 0 nichts, 1 Wiese, 2 Waldboden.</summary>
    public static int GroundKind(Color splat, float roadMax, float rockMax, float minCover)
    {
        if (splat.G > roadMax || splat.A > rockMax) return 0;
        if (Mathf.Max(splat.R, splat.B) < minCover) return 0;
        return splat.B > splat.R ? 2 : 1;
    }

    /// <summary>Fester Startwert einer Kachel.</summary>
    public static uint TileSeed(int x, int z, int seed) =>
        unchecked((uint)(x * 73856093) ^ (uint)(z * 19349663) ^ (uint)(seed * 83492791));

    public override void _EnterTree() => Current = this;

    public override void _ExitTree()
    {
        if (Current == this) Current = null;
        Settings.Instance.Changed -= OnSetting;
    }

    public override void _Ready()
    {
        Settings.Instance.Changed += OnSetting;
        CallDeferred(nameof(Setup));
    }

    private void OnSetting(string key)
    {
        if (key != Settings.GrassDensity) return;
        _quality = Mathf.Clamp(Settings.Instance.GetFloat(Settings.GrassDensity), 0f, 1f);
        ReleaseAll();
    }

    private void Setup()
    {
        var t = GameData.Tuning;
        if (!IsInsideTree() || !t.B("grass.enabled") || DisplayServer.GetName() == "headless") return;
        var world = GetParent().GetNodeOrNull("World") ?? GetParent();
        _terrain = TerrainSampler.Find(world);
        if (_terrain is null) { GD.PushWarning("[Welt] Gras: kein Gelaende gefunden"); return; }

        var image = Res.Load<Texture2D>(t.S("scatter.splat")).GetImage();
        if (image.IsCompressed()) image.Decompress();
        image.Convert(Image.Format.Rgba8);
        (_splat, _splatW, _splatH) = (image.GetData(), image.GetWidth(), image.GetHeight());

        _tile = t.F("grass.tile_m");
        _radius = t.F("grass.radius_m");
        _keepMargin = t.F("grass.tile_keep_m");
        _density = t.F("grass.density_per_m2");
        _thinStart = t.F("grass.thin_start_m");
        _farShare = t.F("grass.far_share");
        _thinCurve = t.F("grass.thin_curve");
        _band = t.F("grass.rank_band");
        _buildsPerFrame = t.I("grass.builds_per_frame");
        _minCover = t.F("grass.min_cover");
        _forestShare = t.F("grass.forest_share");
        _forestScale = t.F("grass.forest_scale");
        _minScale = t.F("grass.min_scale");
        _maxScale = t.F("grass.max_scale");
        _heightJitter = t.F("grass.height_jitter");
        _sink = t.F("grass.sink_m");
        _flowerShare = t.F("grass.flowers.share");
        _half = t.F("scatter.core_half_m");
        (_beyond, _beyondLevel) = (t.FArr("grass.beyond"), t.F("far_land.lake.level_y") + t.F("grass.beyond_above_m"));
        _roadMax = t.F("scatter.road_max");
        _rockMax = t.F("scatter.rock_max");
        _towerClear = t.F("scatter.tower_clear_m");
        _seed = t.I("scatter.seed");
        _clearings = Enumerable.Range(0, t.Count("scatter.clearings")).Select(i => t.FArr($"scatter.clearings.{i}")).Concat(CurioRules.Clearings(GameData.Db, t)).ToArray();
        if (t.Has("pond.center_xz"))
        {
            _pondCenter = t.FArr("pond.center_xz");
            _pondSize = t.FArr("pond.size_m");
            _pondLevel = Pond.Level(t, _terrain) + t.F("grass.pond_margin_m");
        }

        var material = BuildMaterial(t, world);
        _tuft = BuildTuftMesh(t);
        _tuft.SurfaceSetMaterial(0, material);
        _flower = BuildFlowerMesh(t);
        _flower.SurfaceSetMaterial(0, material);

        _quality = Mathf.Clamp(Settings.Instance.GetFloat(Settings.GrassDensity), 0f, 1f);
        _running = true;
    }

    /// <summary>Gras-Material: Bodenfarben vom Gelaende-Material, Wind aus <c>tuning.wind</c>, der Rest aus <c>tuning.grass</c>.</summary>
    private static ShaderMaterial BuildMaterial(Tuning t, Node world)
    {
        var material = new ShaderMaterial { Shader = Res.Load<Shader>(t.S("grass.shader")) };
        // Nur gesetzte Werte uebernehmen: die Vorgaben stehen in der gemeinsamen Shader-Datei und sind damit schon gleich.
        if (world.GetNodeOrNull<MeshInstance3D>(t.S("grass.terrain_node")) is { MaterialOverride: ShaderMaterial ground })
            foreach (var name in SharedGround)
            {
                var value = ground.GetShaderParameter(name);
                if (value.VariantType != Variant.Type.Nil) material.SetShaderParameter(name, value);
            }
        else GD.PushWarning("[Welt] Gras: Gelaende-Material nicht gefunden, Bodenfarben aus den Shader-Vorgaben");

        foreach (var key in new[] { "radius_m", "thin_start_m", "far_share", "thin_curve", "fade_m", "rank_band", "far_widen", "tip_mix", "tone_var", "backlight", "normal_bend", "forest_min_scale" })
            material.SetShaderParameter(key, t.F($"grass.{key}"));
        material.SetShaderParameter("c_tip", Rgb(t.FArr("grass.tip_color")));
        material.SetShaderParameter("c_tip_forest", Rgb(t.FArr("grass.tip_color_forest")));
        material.SetShaderParameter("c_petal_a", Rgb(t.FArr("grass.flowers.petal_a")));
        material.SetShaderParameter("c_petal_b", Rgb(t.FArr("grass.flowers.petal_b")));
        material.SetShaderParameter("c_petal_center", Rgb(t.FArr("grass.flowers.center")));
        var windOn = t.Has("wind.enabled") && t.B("wind.enabled");
        material.SetShaderParameter("sway_m", windOn ? t.F("grass.sway_m") : 0f);
        material.SetShaderParameter("wind_dir", Vector2.FromAngle(Mathf.DegToRad(t.F("wind.dir_deg"))));
        foreach (var key in new[] { "speed", "gust_len_m", "gust_speed", "flutter" }) material.SetShaderParameter(key, t.F($"wind.{key}"));
        return material;
    }

    public override void _Process(double delta)
    {
        if (!_running || GetViewport().GetCamera3D() is not { } camera) return;
        var eye = camera.GlobalPosition;
        FollowBuild();

        // Zu ferne Kacheln zurueck in den Vorrat, bei den uebrigen die Zahl der gezeichneten Instanzen nachfuehren.
        _release.Clear();
        foreach (var tile in _active.Values)
        {
            var d = TileDistance(tile.Key, _tile, eye.X, eye.Z);
            if (d > _radius + _keepMargin) { _release.Add(tile); continue; }
            Show(tile, d);
        }
        foreach (var tile in _release) Release(tile);
        if (_quality <= 0f) return;

        // Fehlende Kacheln: die naechsten zuerst, hoechstens builds_per_frame je Bild.
        var reach = Mathf.CeilToInt(_radius / _tile);
        var (cx, cz) = VegetationTint.ChunkOf(eye.X, eye.Z, _tile);
        for (var built = 0; built < _buildsPerFrame; built++)
        {
            var best = float.MaxValue;
            (int X, int Z) pick = default;
            for (var z = cz - reach; z <= cz + reach; z++)
                for (var x = cx - reach; x <= cx + reach; x++)
                {
                    if (_active.ContainsKey((x, z))) continue;
                    var d = TileDistance((x, z), _tile, eye.X, eye.Z);
                    if (d < _radius && d < best) (best, pick) = (d, (x, z));
                }
            if (best == float.MaxValue)
            {
                if (!_reported) GD.Print($"[Welt] Gras: {_active.Count} Kacheln, {Instances} Bueschel (Dichte {_density * _quality:0.0}/m2)");
                _reported = true;
                break;
            }
            var tile = Build(pick);
            _active[pick] = tile;
            Show(tile, best);
        }
    }

    private void Show(Tile tile, float dist)
    {
        var grass = Shown(tile.GrassCount, dist, _thinStart, _radius, _farShare, _thinCurve, _band);
        if (grass != tile.GrassShown)
        {
            tile.GrassShown = grass;
            tile.Grass.Multimesh.VisibleInstanceCount = grass;
            tile.Grass.Visible = grass > 0;
        }
        var flowers = Shown(tile.FlowerCount, dist, _thinStart, _radius, _farShare, _thinCurve, _band);
        if (flowers != tile.FlowersShown)
        {
            tile.FlowersShown = flowers;
            tile.Flowers.Multimesh.VisibleInstanceCount = flowers;
            tile.Flowers.Visible = flowers > 0;
        }
    }

    private void Release(Tile tile)
    {
        _active.Remove(tile.Key);
        tile.Grass.Visible = false;
        tile.Flowers.Visible = false;
        _pool.Push(tile);
    }

    private void ReleaseAll()
    {
        foreach (var tile in _active.Values.ToList()) Release(tile);
        _reported = false;
    }

    /// <summary>Bodenart an einer Stelle aus der Splat-Karte (R Gras, G Weg, B Waldboden, A Fels); ausserhalb der Kernkarte leer.</summary>
    public Color SplatAt(float x, float z)
    {
        if (_splat.Length == 0 || Mathf.Abs(x) >= _half || Mathf.Abs(z) >= _half) return new Color(0, 0, 0, 0);
        var px = Mathf.Clamp(Mathf.RoundToInt((x + _half) / (2f * _half) * (_splatW - 1)), 0, _splatW - 1);
        var pz = Mathf.Clamp(Mathf.RoundToInt((z + _half) / (2f * _half) * (_splatH - 1)), 0, _splatH - 1);
        var i = (pz * _splatW + px) * 4;
        const float inv = 1f / 255f;
        return new Color(_splat[i] * inv, _splat[i + 1] * inv, _splat[i + 2] * inv, _splat[i + 3] * inv);
    }

    /// <summary>Anteil Wald an einer Stelle (0 Wiese, 1 Wald), fuer <see cref="LeafFall"/>. Ohne Karte 1.</summary>
    public float ForestShareAt(float x, float z)
    {
        if (_splat.Length == 0) return 1f;
        var s = SplatAt(x, z);
        return s.R + s.B < 0.01f ? 1f : s.B / (s.R + s.B);
    }

    /// <summary>Uferwiese hinter dem Kartenrand (<c>grass.beyond</c>): dort gibt es keine Splat-Karte, das Gras laeuft trotzdem weiter bis ans Wasser.</summary>
    private bool Beyond(float x, float z) =>
        (Mathf.Abs(x) >= _half || Mathf.Abs(z) >= _half) && x > _beyond[0] && x < _beyond[1] && z > _beyond[2] && z < _beyond[3];

    private bool Blocked(float x, float z)
    {
        if (x * x + z * z < _towerClear * _towerClear) return true;
        foreach (var c in _clearings)
            if ((x - c[0]) * (x - c[0]) + (z - c[1]) * (z - c[1]) < c[2] * c[2]) return true;
        return Covered(x, z) || NearNode(x, z);
    }

    // Sammelstellen (Asthaufen, Steine, Pilze ...) frei halten, sonst verschwinden sie im hohen Gras (Handtest 22.12.2026).
    // Lage in Zellen von NodeCellM Metern, einmal gelesen, sobald die Stellen gesetzt sind (gleich auf allen Peers).
    private const float NodeCellM = 8f;
    private Dictionary<(int, int), List<Vector2>>? _nodeCells;
    private float _nodeClear;

    private bool NearNode(float x, float z)
    {
        if (_nodeCells is null)
        {
            if (GetTree().CurrentScene?.GetNodeOrNull<ResourceNodes>("ResourceNodes") is not { Nodes.Count: > 0 } nodes) return false;
            _nodeClear = GameData.Tuning.F("grass.node_clear_m");
            _nodeCells = new Dictionary<(int, int), List<Vector2>>();
            foreach (var node in nodes.Nodes)
            {
                var key = (Mathf.FloorToInt(node.Position.X / NodeCellM), Mathf.FloorToInt(node.Position.Z / NodeCellM));
                if (!_nodeCells.TryGetValue(key, out var list)) _nodeCells[key] = list = new List<Vector2>();
                list.Add(new Vector2(node.Position.X, node.Position.Z));
            }
        }
        var (cx, cz) = (Mathf.FloorToInt(x / NodeCellM), Mathf.FloorToInt(z / NodeCellM));
        for (var dx = -1; dx <= 1; dx++)
        for (var dz = -1; dz <= 1; dz++)
            if (_nodeCells.TryGetValue((cx + dx, cz + dz), out var list))
                foreach (var p in list)
                    if ((p.X - x) * (p.X - x) + (p.Y - z) * (p.Y - z) < _nodeClear * _nodeClear) return true;
        return false;
    }

    private bool InPondArea(float x, float z) =>
        Mathf.Abs(x - _pondCenter[0]) < _pondSize[0] * 0.5f && Mathf.Abs(z - _pondCenter[1]) < _pondSize[1] * 0.5f;

    private Tile Build((int X, int Z) key)
    {
        var tile = _pool.Count > 0 ? _pool.Pop() : NewTile();
        tile.Key = key;
        tile.GrassShown = tile.FlowersShown = -1;

        var n = PerSide(_tile, _density * _quality);
        var cells = n * n;
        if (_order.Length != cells)
        {
            _order = new int[cells];
            _grassBuf = new float[cells * Stride];
            _flowerBuf = new float[cells * Stride];
        }
        for (var i = 0; i < cells; i++) _order[i] = i;
        var rng = new Rng(TileSeed(key.X, key.Z, _seed));
        // Zufaellige Reihenfolge der Rasterzellen: der Rang einer Instanz haengt dann nicht von ihrer Lage ab.
        for (var i = cells - 1; i > 0; i--)
        {
            var j = rng.Below(i + 1);
            (_order[i], _order[j]) = (_order[j], _order[i]);
        }

        var step = _tile / Mathf.Max(n, 1);
        var (x0, z0) = (key.X * _tile, key.Z * _tile);
        int grass = 0, flowers = 0;
        var terrain = _terrain!;
        for (var i = 0; i < cells; i++)
        {
            // Alle Zufallswerte immer ziehen, damit die Kachel unabhaengig von Ablehnungen gleich bleibt.
            var x = x0 + (_order[i] % n + rng.F()) * step;
            var z = z0 + (_order[i] / n + rng.F()) * step;
            var yaw = rng.F() * Mathf.Tau;
            var size = rng.Range(_minScale, _maxScale);
            var tall = 1f + (rng.F() * 2f - 1f) * _heightJitter;
            var (tone, hue, pick, sparse) = (rng.F(), rng.F(), rng.F(), rng.F());

            var kind = GroundKind(SplatAt(x, z), _roadMax, _rockMax, _minCover);
            var beyond = kind == 0 && Beyond(x, z);
            if (beyond) kind = 1;
            if (kind == 0 || (kind == 2 && sparse > _forestShare) || Blocked(x, z)) continue;
            var y = terrain.HeightAt(x, z);
            if ((y < _pondLevel && InPondArea(x, z)) || (beyond && y < _beyondLevel)) continue;
            if (kind == 2) size *= _forestScale;

            var flower = kind == 1 && pick < _flowerShare;
            var buf = flower ? _flowerBuf : _grassBuf;
            var a = (flower ? flowers++ : grass++) * Stride;
            var (cos, sin) = (Mathf.Cos(yaw) * size, Mathf.Sin(yaw) * size);
            buf[a] = cos; buf[a + 1] = 0f; buf[a + 2] = sin; buf[a + 3] = x;
            buf[a + 4] = 0f; buf[a + 5] = size * tall; buf[a + 6] = 0f; buf[a + 7] = y - _sink * size;
            buf[a + 8] = -sin; buf[a + 9] = 0f; buf[a + 10] = cos; buf[a + 11] = z;
            buf[a + 12] = kind == 2 ? 1f : 0f; buf[a + 13] = tone; buf[a + 14] = hue; buf[a + 15] = 0f;
        }
        tile.GrassCount = Fill(tile.Grass.Multimesh, _grassBuf, grass);
        tile.FlowerCount = Fill(tile.Flowers.Multimesh, _flowerBuf, flowers);
        return tile;
    }

    /// <summary>Rang eintragen (Reihenfolge / Anzahl) und die Instanzen ins MultiMesh schreiben.</summary>
    private static int Fill(MultiMesh mm, float[] scratch, int count)
    {
        mm.VisibleInstanceCount = -1;   // wiederverwendete Kachel: alte Grenze loesen, bevor die Anzahl wechselt
        mm.InstanceCount = count;
        if (count == 0) return 0;
        var data = new float[count * Stride];
        Array.Copy(scratch, data, data.Length);
        for (var i = 0; i < count; i++) data[i * Stride + 15] = i / (float)count;
        mm.Buffer = data;
        return count;
    }

    private Tile NewTile()
    {
        var tile = new Tile { Grass = NewInstance(_tuft), Flowers = NewInstance(_flower) };
        AddChild(tile.Grass);
        AddChild(tile.Flowers);
        return tile;
    }

    private static MultiMeshInstance3D NewInstance(Mesh mesh) => new()
    {
        Multimesh = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = mesh },
        CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        GIMode = GeometryInstance3D.GIModeEnum.Disabled,
        Visible = false,
    };

    // ------------------------------------------------------------------ Meshes

    private sealed class MeshData
    {
        public readonly List<Vector3> Verts = new(), Normals = new();
        public readonly List<Color> Colors = new();
        public readonly List<Vector2> Uvs = new();
        public readonly List<int> Indices = new();

        public int Add(Vector3 v, Color c, Vector2 lateral)
        {
            Verts.Add(v); Normals.Add(Vector3.Up); Colors.Add(c); Uvs.Add(lateral);
            return Verts.Count - 1;
        }

        public void Tri(int a, int b, int c) { Indices.Add(a); Indices.Add(b); Indices.Add(c); }

        public ArrayMesh ToMesh()
        {
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = Verts.ToArray();
            arrays[(int)Mesh.ArrayType.Normal] = Normals.ToArray();
            arrays[(int)Mesh.ArrayType.Color] = Colors.ToArray();
            arrays[(int)Mesh.ArrayType.TexUV] = Uvs.ToArray();
            arrays[(int)Mesh.ArrayType.Index] = Indices.ToArray();
            var mesh = new ArrayMesh();
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            return mesh;
        }
    }

    /// <summary>
    /// Ein spitzer, leicht gebogener Halm aus zwei Segmenten (5 Ecken, 3 Dreiecke). Farbe r = Hoehe am Halm 0..1,
    /// UV = seitlicher Versatz von der Halmmitte in Metern (Modell-XZ), damit der Shader den Halm verbreitern kann.
    /// </summary>
    private static void AddBlade(MeshData m, Vector2 foot, Vector2 dir, Vector2 across, float height, float halfWidth, float lean)
    {
        Vector3 At(Vector2 p, float y) => new(p.X, y, p.Y);
        var mid = foot + dir * lean * 0.3f;
        var tip = foot + dir * lean;
        var (w0, w1) = (across * halfWidth, across * halfWidth * 0.72f);
        var low = new Color(0f, 0f, 0f);
        var half = new Color(0.5f, 0f, 0f);
        var a = m.Add(At(foot - w0, 0f), low, -w0);
        var b = m.Add(At(foot + w0, 0f), low, w0);
        var c = m.Add(At(mid - w1, height * 0.5f), half, -w1);
        var d = m.Add(At(mid + w1, height * 0.5f), half, w1);
        var e = m.Add(At(tip, height), new Color(1f, 0f, 0f), Vector2.Zero);
        m.Tri(a, b, d); m.Tri(a, d, c); m.Tri(c, d, e);
    }

    /// <summary>Grasbueschel: <c>grass.blade.count</c> Halme, die aus der Mitte nach aussen fallen. Fuss bei y = 0.</summary>
    public static ArrayMesh BuildTuftMesh(Tuning t)
    {
        var count = t.I("grass.blade.count");
        var (height, width, radius, lean) = (t.F("grass.blade.height_m"), t.F("grass.blade.width_m"), t.F("grass.blade.tuft_radius_m"), t.F("grass.blade.lean_m"));
        var rng = new Rng((uint)t.I("grass.blade.seed"));
        var m = new MeshData();
        for (var i = 0; i < count; i++)
        {
            var angle = (i + rng.F() * 0.8f) / count * Mathf.Tau;
            var dir = Vector2.FromAngle(angle);
            // Der erste Halm steht in der Mitte und ist der hoechste, die andern ringsum.
            var foot = i == 0 ? Vector2.Zero : dir * radius * rng.Range(0.35f, 1f);
            var across = Vector2.FromAngle(angle + Mathf.Pi * 0.5f + rng.Range(-0.7f, 0.7f));
            var h = i == 0 ? height : height * rng.Range(0.55f, 0.95f);
            AddBlade(m, foot, dir, across, h, width * 0.5f * rng.Range(0.75f, 1.1f), lean * rng.Range(0.5f, 1.2f));
        }
        return m.ToMesh();
    }

    /// <summary>
    /// Bluetengruppe: <c>grass.flowers.per_tuft</c> Stiele mit einer gefalteten Bluete (Blaetter g = 1, Mitte b = 1) und ein paar
    /// kurzen Halmen am Fuss. Die Bluetenfarbe waehlt der Shader je Instanz.
    /// </summary>
    public static ArrayMesh BuildFlowerMesh(Tuning t)
    {
        var count = t.I("grass.flowers.per_tuft");
        var petals = t.I("grass.flowers.petals");
        var (height, head) = (t.F("grass.flowers.height_m"), t.F("grass.flowers.head_m"));
        var (bladeH, bladeW, radius, lean) = (t.F("grass.blade.height_m"), t.F("grass.blade.width_m"), t.F("grass.blade.tuft_radius_m"), t.F("grass.blade.lean_m"));
        var rng = new Rng((uint)t.I("grass.blade.seed") + 17u);
        var m = new MeshData();
        var petal = new Color(1f, 1f, 0f);
        var center = new Color(1f, 0f, 1f);
        for (var i = 0; i < count; i++)
        {
            var angle = (i + rng.F() * 0.6f) / count * Mathf.Tau;
            var dir = Vector2.FromAngle(angle);
            var foot = dir * radius * rng.Range(0.3f, 1f);
            var h = height * rng.Range(0.7f, 1.1f);
            var top2 = foot + dir * lean * 0.4f;
            var top = new Vector3(top2.X, h, top2.Y);
            // Stiel: zwei gekreuzte schmale Dreiecke, damit er von keiner Seite verschwindet
            var across = new Vector2(-dir.Y, dir.X) * bladeW * 0.12f;
            foreach (var side in new[] { across, dir * bladeW * 0.12f })
            {
                var s0 = m.Add(new Vector3(foot.X - side.X, 0f, foot.Y - side.Y), new Color(0f, 0f, 0f), Vector2.Zero);
                var s1 = m.Add(new Vector3(foot.X + side.X, 0f, foot.Y + side.Y), new Color(0f, 0f, 0f), Vector2.Zero);
                var s2 = m.Add(top, new Color(1f, 0f, 0f), Vector2.Zero);
                m.Tri(s0, s1, s2);
            }
            // Bluetenblaetter: jedes Blatt gefaltet (Spitze hoch, Kerben tief), Nachbarn teilen sich die Kerbe
            var r = head * rng.Range(0.8f, 1.15f);
            var spin = rng.F() * Mathf.Tau;
            var half = Mathf.Tau / petals / 2f;
            for (var k = 0; k < petals; k++)
            {
                var a0 = spin + k * Mathf.Tau / petals;
                var p0 = m.Add(top, petal, Vector2.Zero);
                var tip = m.Add(top + new Vector3(Mathf.Cos(a0) * r, r * 0.30f, Mathf.Sin(a0) * r), petal, Vector2.Zero);
                var left = m.Add(top + new Vector3(Mathf.Cos(a0 - half) * r * 0.42f, r * 0.06f, Mathf.Sin(a0 - half) * r * 0.42f), petal, Vector2.Zero);
                var right = m.Add(top + new Vector3(Mathf.Cos(a0 + half) * r * 0.42f, r * 0.06f, Mathf.Sin(a0 + half) * r * 0.42f), petal, Vector2.Zero);
                m.Tri(p0, left, tip);
                m.Tri(p0, tip, right);
            }
            // Mitte: kleine Pyramide ueber dem Kelch
            var c0 = m.Add(top + Vector3.Up * r * 0.30f, center, Vector2.Zero);
            var first = -1;
            var last = -1;
            for (var k = 0; k < petals; k++)
            {
                var a0 = spin + (k + 0.5f) * Mathf.Tau / petals;
                var ring = m.Add(top + Vector3.Up * r * 0.10f + new Vector3(Mathf.Cos(a0), 0f, Mathf.Sin(a0)) * r * 0.34f, center, Vector2.Zero);
                if (first < 0) first = ring;
                if (last >= 0) m.Tri(c0, last, ring);
                last = ring;
            }
            m.Tri(c0, last, first);
        }
        // Kurze Halme am Fuss, damit die Gruppe im Gras steht
        for (var i = 0; i < 3; i++)
        {
            var angle = (i + rng.F()) / 3f * Mathf.Tau;
            var dir = Vector2.FromAngle(angle);
            AddBlade(m, dir * radius * 0.4f, dir, new Vector2(-dir.Y, dir.X), bladeH * rng.Range(0.5f, 0.8f), bladeW * 0.5f, lean * 0.8f);
        }
        return m.ToMesh();
    }

    private static Color Rgb(float[] v) => new(v[0], v[1], v[2]);
}
