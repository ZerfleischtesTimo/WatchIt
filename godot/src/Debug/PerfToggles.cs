using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Debug;

/// <summary>
/// Dev (<c>--perf-off=shadows,ssao,glow,fog,vfog,grass,multimesh,mm:&lt;Pfadteil&gt;,water,mms:&lt;Pfadteil&gt; (ohne Schatten),list,pcss,blend,splits,sundist,sunshadow,blur,sq-high,sq-hard,corners,daylight,msaa2 (2x statt 4x),msaa0</c>): schaltet einzelne Teile der Darstellung ab,
/// damit sich mit <c>capture.sh</c> (Zeile <c>CAPTURE PERF</c>) messen laesst, was die GPU-Zeit kostet.
/// Wird jede Sekunde neu angewendet, weil Tageslicht und Welt Umgebung und Lichter zur Laufzeit setzen.
/// Nur fuer Messungen, nie im Spiel.
/// </summary>
public partial class PerfToggles : Node
{
    private string[] _off = System.Array.Empty<string>();
    private double _next;
    private bool _logged;
    private int _ticks;

    public static void AttachIfRequested(Node parent)
    {
        if (!CmdArgs.Has("perf-off")) return;
        parent.AddChild(new PerfToggles { Name = "PerfToggles", _off = CmdArgs.Get("perf-off").Split(',', System.StringSplitOptions.RemoveEmptyEntries) });
    }

    public override void _Process(double delta)
    {
        _next -= delta;
        if (_next > 0) return;
        _next = 1.0;
        var root = GetTree().Root;
        var all = All(root).ToList();
        bool Off(string key) => _off.Contains(key);

        if (Off("sq-high")) RenderingServer.DirectionalSoftShadowFilterSetQuality(RenderingServer.ShadowQuality.SoftHigh);
        if (Off("sq-hard")) RenderingServer.DirectionalSoftShadowFilterSetQuality(RenderingServer.ShadowQuality.Hard);
        if (Off("msaa2")) root.Msaa3D = Viewport.Msaa.Msaa2X;
        if (Off("msaa0")) root.Msaa3D = Viewport.Msaa.Disabled;
        foreach (var sub in all.OfType<SubViewport>()) if (Off("msaa2") || Off("msaa0")) sub.Msaa3D = root.Msaa3D;
        foreach (var n in all)
        {
            if (Off("shadows") && n is Light3D light) light.ShadowEnabled = false;
            if (Off("grass") && n is World.GrassField grass) grass.Visible = false;
            if (Off("corners") && n is Node3D corners && corners.Name == "WallCorners") corners.Visible = false;
            if (Off("daylight") && n is Node3D daylight && daylight.Name == "Daylight") daylight.Visible = false;
            if (n is DirectionalLight3D sun)
            {
                if (Off("pcss")) sun.LightAngularDistance = 0f;
                if (Off("blend")) sun.DirectionalShadowBlendSplits = false;
                if (Off("splits")) sun.DirectionalShadowMode = DirectionalLight3D.ShadowMode.Parallel2Splits;
                if (Off("sundist")) sun.DirectionalShadowMaxDistance = 100f;
                if (Off("sunshadow")) sun.ShadowEnabled = false;
                if (Off("blur")) sun.ShadowBlur = 0.6f;
            }
            if (n is MultiMeshInstance3D mm && (Off("multimesh") || _off.Any(o => o.StartsWith("mm:") && mm.GetPath().ToString().Contains(o[3..]))))
                mm.Visible = false;
            if (n is MultiMeshInstance3D mms && (Off("mmshadow") || _off.Any(o => o.StartsWith("mms:") && mms.GetPath().ToString().Contains(o[4..]))))
                mms.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            if (Off("water") && n is World.Pond pond) pond.Visible = false;
            if (n is WorldEnvironment { Environment: { } env })
            {
                if (Off("ssao")) env.SsaoEnabled = false;
                if (Off("glow")) env.GlowEnabled = false;
                if (Off("fog")) env.FogEnabled = false;
                if (Off("vfog")) env.VolumetricFogEnabled = false;
                if (Off("ssil")) env.SsilEnabled = false;
                if (Off("sdfgi")) env.SdfgiEnabled = false;
            }
        }
        // Liste erst nach einigen Sekunden: Waldkacheln und Streuung entstehen nach dem Laden
        if (_logged || ++_ticks < 5) return;
        _logged = true;
        if (Off("list"))
            foreach (var g in all.OfType<MultiMeshInstance3D>().GroupBy(m => System.Text.RegularExpressions.Regex.Replace(m.GetPath().ToString(), @"\d+", "#")))
            {
                var first = g.First();
                var mat = first.MaterialOverride?.ResourcePath ?? first.Multimesh?.Mesh?.SurfaceGetMaterial(0)?.ResourcePath ?? "-";
                GD.Print($"[Perf] MM {g.Key} x{g.Count()} Instanzen {g.Sum(m => m.Multimesh?.InstanceCount ?? 0)} Mesh {first.Multimesh?.Mesh?.ResourcePath} Mat {mat}");
            }
        GD.Print($"[Perf] abgeschaltet: {string.Join(",", _off)}");
    }

    private static System.Collections.Generic.IEnumerable<Node> All(Node node)
    {
        yield return node;
        foreach (var child in node.GetChildren())
            foreach (var n in All(child)) yield return n;
    }
}
