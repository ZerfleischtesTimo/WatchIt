using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer das Gras um die Kamera (<see cref="GrassField"/>) und das fallende Laub (<see cref="LeafFall"/>): Tuning-Pfade, Formeln, Meshes.</summary>
public partial class SelfTest
{
    private void TestGrass()
    {
        var t = GameData.Tuning;

        // Gras: alle Pfade, die GrassField liest
        Check(t.B("grass.enabled") || !t.B("grass.enabled"), "tuning 'grass.enabled' ist ein Wahrheitswert");
        Check(ResourceLoader.Exists(t.S("grass.shader")), "Gras-Shader vorhanden");
        Check(t.S("grass.terrain_node").Length > 0, "tuning 'grass.terrain_node' vorhanden");
        foreach (var path in new[] { "tile_m", "radius_m", "tile_keep_m", "density_per_m2", "thin_start_m", "far_share", "thin_curve", "fade_m", "rank_band",
                     "min_cover", "forest_share", "forest_scale", "forest_min_scale", "min_scale", "max_scale", "tip_mix",
                     "blade.height_m", "blade.width_m", "blade.tuft_radius_m", "blade.lean_m", "flowers.height_m", "flowers.head_m" })
            Check(t.F($"grass.{path}") > 0f, $"tuning 'grass.{path}' vorhanden und positiv");
        foreach (var path in new[] { "far_widen", "height_jitter", "sink_m", "pond_margin_m", "node_clear_m", "sway_m", "tone_var", "backlight", "normal_bend", "flowers.share" })
            Check(t.F($"grass.{path}") >= 0f, $"tuning 'grass.{path}' vorhanden und nicht negativ");
        foreach (var path in new[] { "builds_per_frame", "blade.count", "blade.seed", "flowers.per_tuft" })
            Check(t.I($"grass.{path}") > 0, $"tuning 'grass.{path}' vorhanden und positiv");
        Check(t.I("grass.flowers.petals") >= 3, "Blueten haben mindestens drei Blaetter");
        foreach (var path in new[] { "tip_color", "tip_color_forest", "flowers.petal_a", "flowers.petal_b", "flowers.center" })
            Check(t.FArr($"grass.{path}") is { Length: 3 } c && c.All(v => v is >= 0f and <= 1f), $"tuning 'grass.{path}' ist eine Farbe");
        var (tile, radius, thin, far, curve, band) = (t.F("grass.tile_m"), t.F("grass.radius_m"), t.F("grass.thin_start_m"), t.F("grass.far_share"), t.F("grass.thin_curve"), t.F("grass.rank_band"));
        Check(thin < radius && t.F("grass.fade_m") < radius - thin && tile < radius, "Gras: Ausduennen und Rand liegen innerhalb des Radius");
        Check(far <= 1f && t.F("grass.forest_share") <= 1f && t.F("grass.flowers.share") < 0.5f && t.F("grass.forest_min_scale") <= 1f, "Gras: Anteile liegen zwischen 0 und 1");
        Check(t.F("grass.min_scale") <= t.F("grass.max_scale") && t.F("grass.height_jitter") < 1f, "Gras: Massstab plausibel");
        Check(t.F("grass.min_cover") < 1f && t.F("grass.blade.height_m") < 1f, "Gras: Deckung und Halmhoehe plausibel");

        // Formeln (rein): Anteil nach Entfernung, gezeichnete Instanzen, Kachelabstand, Raster, Bodenart
        Check(Mathf.IsEqualApprox(GrassField.Keep(0f, thin, radius, far, curve), 1f) && Mathf.IsEqualApprox(GrassField.Keep(thin, thin, radius, far, curve), 1f), "Gras steht bis thin_start_m voll");
        Check(Mathf.IsEqualApprox(GrassField.Keep(radius, thin, radius, far, curve), far) && Mathf.IsEqualApprox(GrassField.Keep(radius * 3f, thin, radius, far, curve), far), "Gras duennt bis far_share aus");
        var mid = GrassField.Keep((thin + radius) / 2f, thin, radius, far, curve);
        Check(mid < 1f && mid > far, "Gras duennt dazwischen stetig aus");
        Check(GrassField.Shown(1000, 0f, thin, radius, far, curve, band) == 1000 && GrassField.Shown(1000, radius, thin, radius, far, curve, band) == 0 &&
              GrassField.Shown(0, 0f, thin, radius, far, curve, band) == 0, "Gezeichnete Instanzen: nah alle, am Radius keine");
        var half = GrassField.Shown(1000, (thin + radius) / 2f, thin, radius, far, curve, band);
        Check(half is > 0 and < 1000 && half >= Mathf.FloorToInt(1000 * mid), "Gezeichnete Instanzen decken den Anteil des Shaders");
        Check(Mathf.IsZeroApprox(GrassField.TileDistance((0, 0), tile, tile / 2f, tile / 2f)) && Mathf.IsEqualApprox(GrassField.TileDistance((1, 0), tile, 0f, tile / 2f), tile) &&
              Mathf.IsEqualApprox(GrassField.TileDistance((-1, -1), tile, 3f, 4f), 5f), "Kachelabstand: 0 in der Kachel, sonst zur naechsten Kante oder Ecke");
        var perSide = GrassField.PerSide(tile, t.F("grass.density_per_m2"));
        Check(perSide > 0 && Mathf.Abs(perSide * perSide / (tile * tile) - t.F("grass.density_per_m2")) < 1f && GrassField.PerSide(tile, 0f) == 0, "Raster trifft die Dichte je m2, Dichte 0 gibt kein Gras");
        Check(perSide * perSide * Mathf.Pi * radius * radius / (tile * tile) < 400000f, "Gras: Gesamtzahl der Bueschel im Umkreis bleibt im Rahmen");
        var (road, rock, cover) = (t.F("scatter.road_max"), t.F("scatter.rock_max"), t.F("grass.min_cover"));
        Check(GrassField.GroundKind(new Color(1, 0, 0, 0), road, rock, cover) == 1 && GrassField.GroundKind(new Color(0, 0, 1, 0), road, rock, cover) == 2, "Gras unterscheidet Wiese und Waldboden");
        Check(GrassField.GroundKind(new Color(1, 0.5f, 0, 0), road, rock, cover) == 0 && GrassField.GroundKind(new Color(1, 0, 0, 0.9f), road, rock, cover) == 0 &&
              GrassField.GroundKind(new Color(0, 0, 0, 0), road, rock, cover) == 0, "Kein Gras auf Weg, Fels und leerem Boden");
        Check(GrassField.TileSeed(1, 2, 3) == GrassField.TileSeed(1, 2, 3) && GrassField.TileSeed(1, 2, 3) != GrassField.TileSeed(2, 1, 3), "Kacheln haben einen festen, eigenen Startwert");
        Check(GrassField.SharedGround.Distinct().Count() == GrassField.SharedGround.Length, "Gemeinsame Bodenwerte sind eindeutig");

        // Meshes: Bueschel und Bluetengruppe stehen auf dem Boden und sind so hoch wie verlangt
        var tuft = GrassField.BuildTuftMesh(t);
        var box = tuft.GetAabb();
        Check(tuft.GetSurfaceCount() == 1 && Mathf.IsZeroApprox(box.Position.Y) && Mathf.IsEqualApprox(box.End.Y, t.F("grass.blade.height_m")), "Grasbueschel: Fuss am Boden, Hoehe = blade.height_m");
        Check(tuft.SurfaceGetArrays(0)[(int)Mesh.ArrayType.Index].AsInt32Array().Length == t.I("grass.blade.count") * 9, "Grasbueschel: drei Dreiecke je Halm");
        var flower = GrassField.BuildFlowerMesh(t);
        Check(flower.GetSurfaceCount() == 1 && Mathf.IsZeroApprox(flower.GetAabb().Position.Y) && flower.GetAabb().End.Y > t.F("grass.flowers.height_m") * 0.5f, "Bluetengruppe: Fuss am Boden, Blueten oben");

        // Einstellung: Grasdichte 0..1
        var s = Settings.Instance;
        var before = s.GetFloat(Settings.GrassDensity);
        s.Write(Settings.GrassDensity, 7f);
        Check(Mathf.IsEqualApprox(s.GetFloat(Settings.GrassDensity), 1f), "Grasdichte wird auf 1 geklemmt");
        s.Write(Settings.GrassDensity, -1f);
        Check(Mathf.IsZeroApprox(s.GetFloat(Settings.GrassDensity)), "Grasdichte wird auf 0 geklemmt");
        s.Write(Settings.GrassDensity, before);
        Check(Tr("SET_GRASS") != "SET_GRASS", "Text SET_GRASS vorhanden");

        // Laub und Schwebeteilchen: alle Pfade, die LeafFall liest
        Check(t.B("leaves.enabled") || !t.B("leaves.enabled"), "tuning 'leaves.enabled' ist ein Wahrheitswert");
        Check(ResourceLoader.Exists(t.S("leaves.shader")) && ResourceLoader.Exists(t.S("leaves.dust.shader")), "Laub- und Staub-Shader vorhanden");
        foreach (var path in new[] { "lifetime_s", "height_m", "fall_mps", "scale_min", "scale_max", "ratio_interval_s",
                     "dust.lifetime_s", "dust.size_m", "dust.speed_mps", "dust.opacity", "dust.sun_power" })
            Check(t.F($"leaves.{path}") > 0f, $"tuning 'leaves.{path}' vorhanden und positiv");
        foreach (var path in new[] { "wind_mps", "speed_spread", "spread_deg", "fold_m", "spin", "swing_m", "swing_speed", "backlight", "meadow_ratio",
                     "dust.wind_mps", "dust.sun_boost", "dust.drift_m" })
            Check(t.F($"leaves.{path}") >= 0f, $"tuning 'leaves.{path}' vorhanden und nicht negativ");
        Check(t.I("leaves.amount") > 0 && t.I("leaves.dust.amount") > 0 && (t.B("leaves.dust.enabled") || true), "Laub und Staub haben eine Menge");
        Check(t.FArr("leaves.box_m") is { Length: 3 } leafBox && leafBox.All(v => v > 0f) && t.FArr("leaves.dust.box_m") is { Length: 3 } dustBox && dustBox.All(v => v > 0f) &&
              t.FArr("leaves.size_m") is { Length: 2 } leafSize && leafSize.All(v => v > 0f), "Laub: Boxen und Blattgroesse plausibel");
        Check(t.FArr("leaves.dust.color") is { Length: 3 }, "tuning 'leaves.dust.color' ist eine Farbe");
        Check(t.F("leaves.speed_spread") < 1f && t.F("leaves.meadow_ratio") <= 1f && t.F("leaves.scale_min") <= t.F("leaves.scale_max"), "Laub: Streuung und Anteile plausibel");
        Check(t.Count("leaves.palette") > 0 && LeafFall.Palette(t).Length == t.Count("leaves.palette"), "Jede Blattfarbe steht in palette.json");
        Check(Mathf.IsEqualApprox(LeafFall.AmountRatio(1f, 0.4f), 1f) && Mathf.IsEqualApprox(LeafFall.AmountRatio(0f, 0.4f), 0.4f) &&
              Mathf.IsEqualApprox(LeafFall.AmountRatio(0.5f, 0.4f), 0.7f), "Laubmenge: Wiese weniger, Wald voll");
        // Bodennebel und Schmetterlinge (Ambience.cs)
        Check(t.B("ambience.enabled") || !t.B("ambience.enabled"), "tuning 'ambience.enabled' ist ein Wahrheitswert");
        Check(t.I("ambience.seed") > 0 && t.F("ambience.update_s") > 0f && ResourceLoader.Exists(t.S("ambience.mist.noise")), "Ambiente: Seed, Takt und Rauschbild vorhanden");
        foreach (var kind in new[] { "mist", "butterflies", "fireflies" })
        {
            Check(ResourceLoader.Exists(t.S($"ambience.{kind}.shader")), $"Shader fuer {kind} vorhanden");
            Check(t.I($"ambience.{kind}.count") > 0 && t.I($"ambience.{kind}.low_bias") > 0 && t.F($"ambience.{kind}.inner_m") < t.F($"ambience.{kind}.outer_m"), $"{kind}: Menge und Ring plausibel");
            foreach (var h in new[] { 0f, 3f, 6.5f, 12f, 19f, 23.9f })
                Check(Ambience.Curve(t, $"ambience.{kind}.hours", h) is >= 0f and <= 1f, $"{kind}: Tageskurve um {h} h zwischen 0 und 1");
        }
        Check(t.FArr("grass.beyond") is { Length: 4 } edge && edge[0] >= t.F("scatter.core_half_m") && edge[0] < edge[1] && edge[2] < edge[3] && t.F("grass.beyond_above_m") > 0f, "Uferwiese hinter dem Kartenrand vollstaendig");
        foreach (var layer in new[] { "mist", "lake_mist" })
            foreach (var path in new[] { "opacity", "drift_mps", "wander_m", "soft_m", "near_m", "far_m", "lift", "count" }) Check(t.F($"ambience.{layer}.{path}") > 0f, $"tuning 'ambience.{layer}.{path}' positiv");
        Check(t.FArr("ambience.lake_mist.area").Length == 4 && t.FArr("ambience.lake_mist.width_m").Length == 2 && t.FArr("ambience.lake_mist.height_m").Length == 2 && t.Count("ambience.lake_mist.hours") > 1
              && ResourceLoader.Exists(t.S("ambience.lake_mist.noise")) && ResourceLoader.Exists(t.S("ambience.lake_mist.shader")), "Seenebel vollstaendig");
        foreach (var path in new[] { "span_m", "height_m", "flap_speed", "fly_speed" }) Check(t.F($"ambience.butterflies.{path}") > 0f, $"tuning 'ambience.butterflies.{path}' positiv");
        foreach (var path in new[] { "size_m", "min_angle", "height_m", "fly_speed", "blink_s", "energy", "far_m" }) Check(t.F($"ambience.fireflies.{path}") > 0f, $"tuning 'ambience.fireflies.{path}' positiv");
        Check(t.FArr("ambience.fireflies.radius_m").Length == 2 && Color.HtmlIsValid(t.S("ambience.fireflies.color")) && Mathf.IsZeroApprox(Ambience.Curve(t, "ambience.fireflies.hours", 13f)) &&
              Mathf.IsEqualApprox(Ambience.Curve(t, "ambience.fireflies.hours", 22.5f), 1f), "Gluehwuermchen nur am Abend und nachts");
        Check(t.FArr("ambience.mist.width_m").Length == 2 && t.FArr("ambience.mist.height_m").Length == 2 && t.FArr("ambience.butterflies.radius_m").Length == 2 && t.Count("ambience.butterflies.colors") > 0, "Ambiente: Bereiche und Farben vorhanden");
        Check(Mathf.IsZeroApprox(Ambience.Curve(t, "ambience.butterflies.hours", 2f)) && Mathf.IsEqualApprox(Ambience.Curve(t, "ambience.butterflies.hours", 13f), 1f), "Schmetterlinge am Tag, nicht nachts");
        Check(t.Has("wind.dir_deg"), "Laub und Gras lesen die Windrichtung");
    }
}
