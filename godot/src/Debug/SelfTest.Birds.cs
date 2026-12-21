using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer die Voegel (<see cref="Birds"/>, reine Deko): Tuning-Pfade, Wertebereiche, Landeplaetze, reine Funktionen.</summary>
public partial class SelfTest
{
    private void TestBirds()
    {
        var t = GameData.Tuning;
        // Load liest jeden Pfad, den Birds.cs braucht; ein fehlender Pfad wirft und laesst den Abschnitt scheitern.
        var c = Birds.Config.Load(t);
        Check(t.Has("birds.enabled"), "tuning 'birds.enabled' vorhanden");
        Check(c.PopulationCheck > 0f, "birds.population_check_s positiv");

        // Tagesphasen: jede hat einen Anteil 0..1, nachts sind keine Voegel da, morgens die meisten
        var phases = Enumerable.Range(0, t.Count("time.phases")).Select(i => t.S($"time.phases.{i}.id")).ToArray();
        foreach (var phase in phases)
            Check(c.Activity.TryGetValue(phase, out var a) && a is >= 0f and <= 1f, $"birds.activity.{phase} vorhanden, 0 bis 1");
        Check(c.Activity.Keys.All(phases.Contains), "birds.activity kennt nur Tagesphasen aus time.phases");
        Check(c.Activity.GetValueOrDefault("night", 1f) == 0f, "Nachts fliegen keine Voegel");
        Check(c.Activity.Count > 0 && c.Activity.GetValueOrDefault("morning") >= c.Activity.Values.Max(), "Morgens sind am meisten Voegel unterwegs");
        Check(Birds.TargetCount(c.MaxCount, 0f) == 0 && Birds.TargetCount(c.MaxCount, 1f) == c.MaxCount && Birds.TargetCount(10, 0.56f) == 6 &&
              Birds.TargetCount(10, 7f) == 10, "Sollbestand folgt dem Anteil der Tagesphase");

        // Singvogel
        foreach (var model in new[] { c.ModelBody, c.ModelWing, c.ModelPerch, c.HawkModel })
            Check(model.StartsWith("SM_Fauna_") && ModelLib.Exists(model), $"Vogelmodell '{model}' vorhanden");
        Check(c.Scale > 0f && c.WingMount.X > 0f, "Singvogel: Skala positiv, Fluegelansatz links (x > 0)");
        Check(c.MaxCount > 0 && c.FlockMin >= 2 && c.FlockMax <= 5 && c.FlockMin <= c.FlockMax && c.FlockMax <= c.MaxCount, "Schwaerme haben 2 bis 5 Voegel");
        foreach (var (lo, hi, what) in new[]
                 {
                     (c.RoamMin, c.RoamMax, "roam_radius_m"), (c.HeightMin, c.HeightMax, "height_m"), (c.SpeedMin, c.SpeedMax, "speed_mps"),
                     (c.FlapMin, c.FlapMax, "flap_s"), (c.GlideMin, c.GlideMax, "glide_s"), (c.LandIntervalMin, c.LandIntervalMax, "land.interval_s"),
                     (c.SitMin, c.SitMax, "sit.duration_s"), (c.IdleMin, c.IdleMax, "sit.idle_gap_s"), (c.LookMin, c.LookMax, "sit.look_deg"),
                     (c.HawkRadiusMin, c.HawkRadiusMax, "hawk.radius_m"), (c.HawkAltMin, c.HawkAltMax, "hawk.altitude_m"), (c.HawkSpeedMin, c.HawkSpeedMax, "hawk.speed_mps"),
                 })
            Check(lo > 0f && lo <= hi, $"birds: Bereich {what} ist positiv und geordnet");
        foreach (var (v, what) in new[]
                 {
                     (c.WaypointReach, "waypoint_reach_m"), (c.WaypointTimeout, "waypoint_timeout_s"), (c.LeaderTurn, "leader_turn_deg_s"), (c.LeaveTimeout, "leave_timeout_s"),
                     (c.Accel, "accel_mps2"), (c.Cohesion, "cohesion"), (c.SpreadSide, "spread_m[0]"), (c.SpreadUp, "spread_m[1]"), (c.SeparationDist, "separation_m"),
                     (c.MinClearance, "min_clearance_m"), (c.BankMax, "bank_max_deg"), (c.BankSmooth, "bank_smooth"), (c.FlapHz, "flap_hz"), (c.FlapAngle, "flap_deg"),
                     (c.GlideBlend, "glide_blend"), (c.AvoidRadius, "avoid_radius_m"), (c.AvoidTop, "avoid_top_m"), (c.LandSearch, "land.search_radius_m"),
                     (c.TowerWeight, "land.tower_weight"), (c.ApproachUp, "land.approach_up_m"), (c.ApproachReach, "land.approach_reach_m"), (c.LandSpeed, "land.speed_mps"),
                     (c.LandReach, "land.reach_m"), (c.LandTimeout, "land.timeout_s"), (c.LookS, "sit.look_s"), (c.HopS, "sit.hop_s"), (c.PeckS, "sit.peck_s"),
                     (c.FleeRadius, "sit.flee_radius_m"), (c.TakeoffS, "takeoff.time_s"), (c.TakeoffSpeed, "takeoff.speed_mps"), (c.TakeoffClimb, "takeoff.climb_mps"),
                     (c.TakeoffFlap, "takeoff.flap_factor"), (c.PerchCheck, "perches.check_s"), (c.SnapUp, "perches.snap_up_m"), (c.SnapDown, "perches.snap_down_m"),
                     (c.NatureRadius, "perches.nature_radius_m"), (c.HawkScale, "hawk.scale"), (c.HawkBobPeriod, "hawk.bob_period_s"), (c.HawkRadial, "hawk.radial_mps"),
                     (c.DebugFlockDistance, "debug.flock_distance_m"), (c.DebugFlockRadius, "debug.flock_radius_m"), (c.DebugPerchRange, "debug.perch_range_m"),
                     (c.DebugGroundDistance, "debug.ground_distance_m"), (c.DebugHawkRadius, "debug.hawk_radius_m"),
                 })
            Check(v > 0f, $"birds: {what} positiv");
        Check(c.SitMin >= 5f && c.SitMax <= 20f, "Voegel sitzen 5 bis 20 Sekunden");
        Check(Mathf.IsEqualApprox(c.FleeRadius, 4f) && c.FleeChain >= 0f && c.FleeDelay >= 0f, "Voegel fliegen auf, wenn ein Spieler naeher als 4 m kommt");
        Check(c.PlayerShare is >= 0f and <= 1f, "flock.player_share liegt zwischen 0 und 1");
        Check(c.SpawnRadius > c.RoamMax && c.DespawnRadius > c.SpawnRadius, "Schwaerme erscheinen ausserhalb des Streifgebiets und verschwinden noch weiter draussen");
        Check(c.LandSpeed < c.SpeedMin && c.LandSpeed * c.LandSpeed / c.Accel < c.ApproachReach, "Der Vogel kann am Anflugpunkt enger drehen, als dieser gross ist");
        Check(c.LandReach < c.ApproachReach && c.LandTimeout > (c.ApproachOut + c.ApproachUp) / c.LandSpeed, "Der Endanflug passt in die Frist");
        Check(c.TakeoffSpeed >= c.SpeedMin && c.TakeoffSpeed <= c.SpeedMax, "Auffliegen liegt im Tempobereich");
        Check(c.PeckMin >= 1 && c.PeckMin <= c.PeckMax && c.HopHeight > 0f && c.PeckAngle > 0f, "Picken und Huepfen haben Mass");
        Check(c.HeightMin > c.MinClearance, "Die Flughoehe liegt ueber dem Mindestabstand zum Boden");
        Check(c.DebugFlockCount is >= 2 and <= 5 && c.DebugFlockRadius < c.DebugFlockDistance, "Test-Schwarm bleibt vor der Kamera");

        // Landeplaetze am Turm: ueber dem Kabinenboden, innerhalb des Ausweich-Zylinders, Antenne hoechster Punkt
        Check(c.TowerPerches.Length >= 8, "Der Turm hat mindestens 8 Landeplaetze");
        Check(c.TowerPerches.All(p => p.Y > 9f && p.Y < c.AvoidTop + c.SnapUp && new Vector2(p.X, p.Z).Length() < c.AvoidRadius),
            "Turm-Landeplaetze liegen ueber dem Kabinenboden und im Ausweich-Zylinder");
        Check(c.TowerPerches.Distinct().Count() == c.TowerPerches.Length, "Turm-Landeplaetze sind verschieden");
        Check(c.FleeRadius + c.FleeChain < c.AvoidRadius + c.ApproachOut + c.LandSearch, "Es bleiben Landeplaetze ausser Reichweite des Spielers");
        Check(c.Nature.Length > 0 && c.Nature.All(n => n.Prefix.Length > 0 && n.Sink >= 0f && (n.Model.Length == 0 || ModelLib.Exists(n.Model))) && c.NatureMax > 0,
            "Natur-Landeplaetze: Namensanfang, Modell und Einsinken gueltig");
        Check(c.Nature.Any(n => n.Prefix.StartsWith("Forest_")) && c.Nature.Any(n => n.Prefix.StartsWith("moss_rock")), "Tannenspitzen und Findlinge sind Landeplaetze");
        Check(Enumerable.Range(0, t.Count("scatter.layers")).Any(i => t.S($"scatter.layers.{i}.id") == "moss_rock"), "Die Findlings-Schicht heisst 'moss_rock' (Knotenname der Streuung)");

        // Greifvogel
        Check(c.HawkCount is >= 1 and <= 2, "1 bis 2 Greifvoegel");
        Check(c.HawkAltMin >= 80f && c.HawkAltMax <= 150f, "Greifvoegel kreisen 80 bis 150 m ueber dem Turm");
        Check(c.HawkDespawn > c.HawkRadiusMax + c.HawkJitter && c.HawkBank > 0f && c.HawkBank < Mathf.Pi / 4f && c.HawkBob < c.HawkAltMin, "Greifvogel: Kreis, Schraeglage und Abgang plausibel");

        // Reine Funktionen
        var (l, r) = Birds.WingRotations(0.4f);
        Check(Mathf.IsEqualApprox(l, 0.4f) && Mathf.IsEqualApprox(r, Mathf.Pi - 0.4f), "Fluegel: links der Winkel, rechts 180 Grad minus Winkel");
        var tipL = new Basis(Vector3.Back, l) * Vector3.Right;
        var tipR = new Basis(Vector3.Back, r) * Vector3.Right;
        Check(tipL.Y > 0f && tipR.Y > 0f && Mathf.IsEqualApprox(tipL.Y, tipR.Y) && Mathf.IsEqualApprox(tipL.X, -tipR.X), "Beide Fluegelspitzen heben sich spiegelgleich");
        Check(Birds.BankFor(5f, 0.1f, 1f) < 0f && Birds.BankFor(-5f, 0.1f, 1f) > 0f && Birds.BankFor(0f, 0.1f, 1f) == 0f &&
              Mathf.IsEqualApprox(Birds.BankFor(-500f, 0.1f, 0.8f), 0.8f), "Schraeglage: in die Kurve, begrenzt");
        // Rollen um die Flugrichtung (+Z) mit negativem Winkel senkt den linken Fluegel (+X): Linkskurve.
        Check((new Basis(Vector3.Back, Birds.BankFor(5f, 0.1f, 1f)) * Vector3.Right).Y < 0f, "Linkskurve senkt den linken Fluegel");
        var look = Basis.LookingAt(Vector3.Right, Vector3.Up, true);
        Check((look.Z - Vector3.Right).Length() < 0.001f && (look.X - Vector3.Up.Cross(Vector3.Right)).Length() < 0.001f, "Modell-Front +Z zeigt in Flugrichtung, +X ist links");
        Check(Birds.TowerAvoid(new Vector3(20f, 5f, 0f), Vector3.Forward, 6f, 15f, 4f) == Vector3.Zero &&
              Birds.TowerAvoid(new Vector3(2f, 30f, 0f), Vector3.Forward, 6f, 15f, 4f) == Vector3.Zero, "Ausweichen: ausserhalb und ueber dem Turm kein Druck");
        var push = Birds.TowerAvoid(new Vector3(2f, 5f, 0f), new Vector3(-1f, 0f, 0.2f), 6f, 15f, 4f);
        Check(push.X > 0f && push.Z > 0f && Mathf.IsZeroApprox(push.Y), "Ausweichen: nach aussen und seitlich in Wunschrichtung");
        Check(Birds.TowerAvoid(new Vector3(2f, 5f, 0f), new Vector3(-1f, 0f, -0.2f), 6f, 15f, 4f).Z < 0f, "Ausweichen: die Seite folgt dem Wunsch");
    }
}
