using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Player;

namespace SmokeSpotters.UI;

/// <summary>
/// Reiter «Karte» im Inventar-Fenster: Papierkarte rund um den Turm (<c>map.image</c>, erzeugt mit
/// <c>tools/map/gen_map_image.py</c>, Seitenlaenge <c>map.size_m</c>, Norden oben = −Z), darauf Entfernungsringe, Turm,
/// Lager und alle Spieler; die Ringe sind die Grenzen der Brand-Ringe aus <c>world.json</c>. Steht ein Kartentisch (Moebel mit Tag <c>map.table_tag</c>), kommen die Peilungen der markierten,
/// noch nicht gemeldeten Rauchsaeulen dazu: eine Linie vom Turm in Richtung der Peilung mit Sektor und Grad. Rein lokal,
/// alles Gezeigte kennt jeder Peer ohnehin. Am Kartentisch oeffnet die Interaktionstaste diesen Reiter.
/// </summary>
public sealed partial class MapTab : IHudTab
{
    public const string Title = "HUD_TAB_MAP";
    public string TitleKey => Title;

    private MapCanvas _canvas = null!;
    private Label _bearings = null!;
    private Label _hint = null!;

    public Control Build()
    {
        var t = GameData.Tuning;
        var row = new HBoxContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        row.AddThemeConstantOverride("separation", HudTheme.Gap * 2);

        var frame = new AspectRatioContainer { Ratio = 1f, SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        row.AddChild(frame);
        // quadratisch: so breit wie hoch, die Legende nimmt den Rest
        row.Resized += () => frame.CustomMinimumSize = new Vector2(row.Size.Y, 0f);
        var paper = new TextureRect
        {
            Texture = ResourceLoader.Exists(t.S("map.image")) ? Res.Load<Texture2D>(t.S("map.image")) : null,
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.Scale,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        frame.AddChild(paper);
        _canvas = new MapCanvas { MouseFilter = Control.MouseFilterEnum.Ignore, ClipContents = true };
        paper.AddChild(_canvas);
        _canvas.SetAnchorsPreset(Control.LayoutPreset.FullRect);

        var side = new VBoxContainer { CustomMinimumSize = new Vector2(t.I("map.side_width_px"), 0f), SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        side.AddThemeConstantOverride("separation", HudTheme.Gap);
        row.AddChild(side);
        var head = HudTheme.MakeLabel(side, HudTheme.FontPx, HudTheme.Accent);
        head.Text = Hud.T("MAP_LEGEND");
        head.HorizontalAlignment = HorizontalAlignment.Left;
        var legend = HudTheme.MakeLabel(side, HudTheme.FontSmallPx, HudTheme.Ink);
        legend.HorizontalAlignment = HorizontalAlignment.Left;
        legend.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        legend.Text = string.Format(Hud.T("MAP_LEGEND_TEXT"), string.Join(", ", Rings().Select(r => $"{r:0} m")));
        var bearHead = HudTheme.MakeLabel(side, HudTheme.FontPx, HudTheme.Accent);
        bearHead.Text = Hud.T("MAP_BEARINGS");
        bearHead.HorizontalAlignment = HorizontalAlignment.Left;
        _bearings = HudTheme.MakeLabel(side, HudTheme.FontSmallPx, HudTheme.Ink);
        _bearings.HorizontalAlignment = HorizontalAlignment.Left;
        _hint = HudTheme.MakeLabel(side, HudTheme.FontSmallPx, HudTheme.InkDim);
        _hint.HorizontalAlignment = HorizontalAlignment.Left;
        _hint.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        return row;
    }

    public void Refresh()
    {
        var table = HasTable;
        var marked = FireSystem.Current?.MarkedForHud().ToList() ?? new List<(string Sector, int Bearing)>();
        _bearings.Text = !table ? "—"
            : marked.Count == 0 ? Hud.T("MAP_BEARINGS_NONE")
            : string.Join("\n", marked.Select(m => $"{Hud.T($"WORLD_{m.Sector}")} {m.Bearing:000}°"));
        _hint.Text = Hud.T(table ? "MAP_HINT_TABLE" : "MAP_HINT_NO_TABLE");
        _canvas.ShowBearings = table;
        _canvas.QueueRedraw();
    }

    /// <summary>Grenzen der Brand-Ringe (world.json), soweit sie auf der Karte liegen.</summary>
    private static IEnumerable<float> Rings() =>
        GameData.Db.World.Rings.Select(r => r.ToM).Where(r => r < GameData.Tuning.F("map.size_m") / 2f);

    /// <summary>Steht ein Kartentisch? Erst dann zeigt die Karte die Peilungen.</summary>
    public static bool HasTable => SmokeSpotters.Build.BuildService.Current?.HasFurnitureTag(GameData.Tuning.S("map.table_tag")) == true;

    /// <summary>Zeichnet Ringe, Turm, Lager, Spieler und Peilungen ueber die Papierkarte.</summary>
    private sealed partial class MapCanvas : Control
    {
        public bool ShowBearings;
        private double _wait;

        public override void _Process(double delta)
        {
            if (!IsVisibleInTree()) return;
            _wait -= delta;
            if (_wait > 0) return;
            _wait = GameData.Tuning.F("map.redraw_s");
            QueueRedraw();
        }

        /// <summary>Weltpunkt (x, z) auf die Karte: Mitte = Turm, oben = Norden (−Z).</summary>
        private Vector2 ToMap(Vector3 world, Vector3 tower, float sizeM) =>
            Size / 2f + new Vector2(world.X - tower.X, world.Z - tower.Z) / sizeM * Size;

        public override void _Draw()
        {
            var t = GameData.Tuning;
            var size = t.F("map.size_m");
            var ink = Rgb(t, "map.ink");
            var line = t.F("map.line_px");
            var towerArr = GameData.Db.World.TowerPosition;
            var tower = new Vector3(towerArr[0], 0f, towerArr[2]);
            var center = ToMap(tower, tower, size);
            var font = ThemeDB.FallbackFont;
            var fontPx = HudTheme.FontSmallPx;

            foreach (var r in Rings())
            {
                var px = r / size * Size.X;
                DrawArc(center, px, 0f, Mathf.Tau, 96, ink with { A = 0.35f }, line);
                // Beschriftung oben rechts auf dem Ring (45 Grad), damit sie nicht mit den Himmelsrichtungen kollidiert
                DrawString(font, center + new Vector2(1f, -1f).Normalized() * px + new Vector2(line * 2f, -line * 2f), $"{r:0} m",
                    HorizontalAlignment.Left, -1, fontPx, ink with { A = 0.7f });
            }
            // Himmelsrichtungen am Rand
            foreach (var (key, dir) in new[] { ("N", new Vector2(0, -1)), ("E", new Vector2(1, 0)), ("S", new Vector2(0, 1)), ("W", new Vector2(-1, 0)) })
                DrawString(font, center + dir * (Size.X / 2f - fontPx * 1.2f) - new Vector2(fontPx * 0.35f, -fontPx * 0.35f), Hud.T($"MAP_DIR_{key}"),
                    HorizontalAlignment.Left, -1, HudTheme.FontPx, ink);

            if (ShowBearings && FireSystem.Current is { } fires)
            {
                var red = Rgb(t, "map.bearing_color");
                foreach (var (sector, bearing) in fires.MarkedForHud())
                {
                    var d = FireRules.Direction(bearing);
                    var end = center + new Vector2(d.X, d.Z) * Size.X * 0.7f;
                    DrawLine(center, end, red, line * 1.5f);
                    var label = center + new Vector2(d.X, d.Z) * (Size.X * 0.42f);
                    DrawString(font, label + new Vector2(line * 3f, 0f), $"{bearing:000}°", HorizontalAlignment.Left, -1, fontPx, red);
                }
            }

            // Lager (Lagerfeuer) und Turm
            var camp = t.FArr("camp.fire_position_xz");
            var campPx = ToMap(new Vector3(camp[0], 0f, camp[1]), tower, size);
            DrawCircle(campPx, line * 2.5f, Rgb(t, "map.camp_color"));
            DrawRect(new Rect2(center - Vector2.One * line * 3f, Vector2.One * line * 6f), ink);

            // Spieler: Punkt mit Blickrichtung, der eigene in Bernstein
            if (GetTree().CurrentScene?.GetNodeOrNull("Players") is { } players)
                foreach (var p in players.GetChildren().OfType<PlayerController>())
                {
                    var at = ToMap(p.GlobalPosition, tower, size);
                    var color = p.IsLocal ? HudTheme.Accent : Rgb(t, "map.mate_color");
                    var f = -p.GlobalTransform.Basis.Z;
                    var dir = new Vector2(f.X, f.Z).Normalized();
                    DrawColoredPolygon(new[] { at + dir * line * 5f, at + dir.Rotated(2.5f) * line * 3.5f, at + dir.Rotated(-2.5f) * line * 3.5f }, color);
                    if (!p.IsLocal && p.DisplayName.Length > 0)
                        DrawString(font, at + new Vector2(line * 4f, line * 2f), p.DisplayName, HorizontalAlignment.Left, -1, fontPx, color);
                }
        }

        private static Color Rgb(Tuning t, string path)
        {
            var c = t.FArr(path);
            return new Color(c[0], c[1], c[2], c.Length > 3 ? c[3] : 1f);
        }
    }
}
