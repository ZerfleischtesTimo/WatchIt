using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Fires;

/// <summary>
/// Braende (GDD Kap. 03). Der Host laesst sie entstehen, wachsen, von der Patrouille finden oder zum Waldbrand werden
/// und verteilt den Stand; alle Peers stellen dazu die Rauchsaeule der Stufe hin.
/// Spieler markieren einen Rauch in Blickrichtung und melden ihn am Funkgeraet (Anfrage an den Host).
/// </summary>
public partial class FireSystem : Node3D
{
    public static FireSystem? Current { get; private set; }

    public sealed class Fire
    {
        public int Id;
        public Vector3 Position;
        public int Stage;
        public bool Marked, Reported;
        // nur Host
        public float AgeMin, OutInMin;
        public bool Tutorial;
        public Node3D? Visual;
        public int VisualStage = -1;
    }

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath EconomyPath = "../Economy";

    private static readonly string[] SmokeScenes =
    {
        "res://scenes/fx/Smoke_Stage0_Smolder.tscn", "res://scenes/fx/Smoke_Stage1_Plume.tscn",
        "res://scenes/fx/Smoke_Stage2_Fire.tscn", "res://scenes/fx/Smoke_Stage3_Blaze.tscn",
    };

    private readonly Dictionary<int, Fire> _fires = new();
    private readonly RandomNumberGenerator _rng = new();
    private PackedScene[] _smoke = Array.Empty<PackedScene>();
    private TerrainSampler? _terrain;
    private InventoryService _inventory = null!;
    private EconomyService _economy = null!;
    private Node _players = null!;
    private Vector3 _tower;
    private int _nextId = 1;
    private float _sinceSpawnMin = float.MaxValue;
    private bool _tutorialDone, _firstReportDone;
    private int _wildfireDay, _wildfiresToday;

    public IReadOnlyCollection<Fire> Fires => _fires.Values;
    public Radio RadioNode { get; private set; } = null!;
    public event Action? Changed;
    /// <summary>Host: Ein Brand wurde per Funk gemeldet (fuer Auftraege).</summary>
    public event Action? Reported;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _smoke = SmokeScenes.Select(p => Res.Load<PackedScene>(p)).ToArray();
        _terrain = TerrainSampler.Find(GetNode(WorldPath));
        _inventory = GetNode<InventoryService>(InventoryPath);
        _economy = GetNode<EconomyService>(EconomyPath);
        _players = GetNode(PlayersPath);
        var tower = GameData.Db.World.TowerPosition;
        _tower = new Vector3(tower[0], _terrain?.HeightAt(tower[0], tower[2]) ?? 0f, tower[2]);
        _rng.Randomize();
        PlaceRadio();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;

        // Dev/Test: --fire-at=peilung,distanz setzt beim Start einen Brand.
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("fire-at"))
        {
            var v = CmdArgs.Get("fire-at").Split(',');
            if (v.Length >= 2) Spawn(v[0].ToFloat(), v[1].ToFloat(), tutorial: false);
        }
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (Current == this) Current = null;
    }

    private void PlaceRadio()
    {
        var t = GameData.Tuning;
        var xz = t.FArr("report.field_radio_position_xz");
        var size = t.FArr("report.field_radio_size_m");
        var rgb = t.FArr("report.field_radio_color");
        RadioNode = new Radio();
        RadioNode.Setup(this, new Vector3(size[0], size[1], size[2]), new Color(rgb[0], rgb[1], rgb[2]), t.S("report.field_radio_model"));
        RadioNode.Position = new Vector3(xz[0], _terrain?.HeightAt(xz[0], xz[1]) ?? 0f, xz[1]);
        AddChild(RadioNode);
    }

    // ------------------------------------------------------------------ Host: Simulation

    public override void _Process(double delta)
    {
        if (!NetSession.Instance.IsHost) return;
        var time = TimeService.Instance;
        if (time.Running) UpdateDanger(time.Day);
        var minutes = time.GameMinutesFor(delta);
        if (minutes <= 0f) return;
        var t = GameData.Tuning;
        var db = GameData.Db;

        if (time.Day != _wildfireDay)
        {
            _wildfireDay = time.Day;
            _wildfiresToday = 0;
        }

        // Tutorial-Brand: einmal, im Nah-Ring.
        if (!_tutorialDone && time.Day == t.I("fire.tutorial_fire_day") && time.Hour >= t.F("fire.tutorial_fire_hour"))
        {
            var near = db.World.Rings.First(r => r.Id == "near");
            if (OnLand(0f, 360f, t.F("fire.min_tower_distance_m"), near.ToM) is { } first)
            {
                _tutorialDone = true;
                Spawn(first.Bearing, first.Distance, tutorial: true);
            }
        }

        // Zufaellige Braende
        _sinceSpawnMin += minutes;
        // Wie die Sim: Gefahrenstufe des Tages, Schonfrist, Obergrenze offener (noch nicht gemeldeter) Braende.
        var rate = FireRules.SpawnChancePerHour(t, time.Day, time.Phase, Danger, NetSession.Instance.Players.Count,
            _fires.Values.Count(f => !f.Reported)) * FireRules.WeatherRateMult(t, World.WorldWeather.On(time.Day), time.Hour);
        if (_sinceSpawnMin >= t.F("fire.min_spawn_gap_s") && _rng.Randf() < rate * minutes / 60f)
            SpawnRandom();

        var night = time.Phase == "night";
        var coverage = FireRules.PatrolCoverage(t, time.Hour);
        foreach (var fire in _fires.Values.ToList())
        {
            if (fire.Reported)
            {
                fire.OutInMin -= minutes;
                if (fire.OutInMin <= 0f) Remove(fire, "HUD_FIRE_OUT");
                continue;
            }

            fire.AgeMin += minutes * (night ? t.F("fire.night_growth_mult") : 1f);
            // Der Tutorial-Brand wartet auf Stufe 1, bis die erste Meldung gemacht ist.
            if (fire.Tutorial && !_firstReportDone)
                fire.AgeMin = Mathf.Min(fire.AgeMin, FireRules.StageEnd(db.Fires.Stages, 1) - 0.01f);

            var stage = FireRules.StageAt(db.Fires.Stages, fire.AgeMin);
            if (stage == FireRules.BurnedOut)
            {
                Wildfire(fire);
                continue;
            }
            if (!fire.Marked && !fire.Tutorial && coverage > 0f &&
                _rng.Randf() < 1f - Mathf.Exp(-coverage / t.F("patrol.detect_delay_s") * minutes))
            {
                GD.Print($"[Brand] {fire.Id} von der Patrouille gemeldet");
                Remove(fire, "HUD_PATROL");
                continue;
            }
            if (stage != fire.Stage)
            {
                fire.Stage = stage;
                GD.Print($"[Brand] {fire.Id} Stufe {stage}");
                Publish(fire);
            }
        }
    }

    private void SpawnRandom()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        var ring = Pick(db.World.Rings, r => db.World.RingFireWeight.GetValueOrDefault(r.Id));
        var sector = Pick(db.World.Sectors, s => s.FireWeight);
        var span = Mathf.PosMod(sector.BearingTo - sector.BearingFrom, 360f);
        if (OnLand(sector.BearingFrom, span, Mathf.Max(ring.FromM, t.F("fire.min_tower_distance_m")), ring.ToM) is not { } spot) return;
        var (bearing, distance) = spot;
        var pos = _tower + FireRules.Direction(bearing) * distance;
        if (_fires.Values.Any(f => f.Position.DistanceTo(pos) < t.F("fire.min_distance_m"))) return;
        Spawn(bearing, distance, tutorial: false);
    }

    /// <summary>Zufaellige Stelle im Kreisabschnitt, nicht im See. Null, wenn nach <c>fire.spawn_tries</c> Versuchen alles Wasser war.</summary>
    private (float Bearing, float Distance)? OnLand(float bearingFrom, float span, float fromM, float toM)
    {
        var t = GameData.Tuning;
        for (var i = 0; i < t.I("fire.spawn_tries"); i++)
        {
            var (bearing, distance) = (bearingFrom + _rng.Randf() * span, _rng.RandfRange(fromM, toM));
            var pos = _tower + FireRules.Direction(bearing) * distance;
            if (_terrain is null || !FarLand.InLake(t, _terrain, pos.X, pos.Z)) return (bearing, distance);
        }
        return null;
    }

    private T Pick<T>(IReadOnlyList<T> items, Func<T, float> weight)
    {
        var roll = _rng.Randf() * items.Sum(weight);
        foreach (var item in items)
        {
            roll -= weight(item);
            if (roll <= 0f) return item;
        }
        return items[^1];
    }

    private void Spawn(float bearing, float distance, bool tutorial)
    {
        var pos = _tower + FireRules.Direction(bearing) * distance;
        pos.Y = _terrain?.HeightAt(pos.X, pos.Z) ?? pos.Y;
        var fire = new Fire { Id = _nextId++, Position = pos, Tutorial = tutorial };
        _fires[fire.Id] = fire;
        _sinceSpawnMin = 0f;
        GD.Print($"[Brand] {fire.Id} entsteht{(tutorial ? " (Tutorial-Brand)" : "")}: Peilung {FireRules.BearingDeg(_tower, pos):0}, " +
                 $"{distance:0} m, Hoehe {pos.Y:0.0}, Sektor {SectorOf(fire).Id}, Ring {RingOf(fire)}");
        Publish(fire);
        DutyService.Current?.NoteNewFire();
    }

    private void Wildfire(Fire fire)
    {
        var t = GameData.Tuning;
        var loss = _wildfiresToday < t.I("penalties.wildfire.max_per_day")
            ? t.I("penalties.wildfire.trust_loss")
            : t.I("penalties.wildfire.extra_fire_trust_loss");
        _wildfiresToday++;
        _economy.Add(-loss, 0);
        DutyService.Current?.NoteWildfire();
        GD.Print($"[Brand] {fire.Id} wird zum Waldbrand, Vertrauen -{loss}");
        Remove(fire, "HUD_WILDFIRE", loss);
    }

    private SectorDef SectorOf(Fire fire) => FireRules.SectorAt(GameData.Db, FireRules.BearingDeg(_tower, fire.Position));

    private string RingOf(Fire fire) => FireRules.RingAt(GameData.Db, TowerDistance(fire));

    private float TowerDistance(Fire fire) => new Vector2(fire.Position.X - _tower.X, fire.Position.Z - _tower.Z).Length();

    // ------------------------------------------------------------------ Verteilen

    private void Publish(Fire fire)
    {
        Show(fire);
        Changed?.Invoke();
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.FireState, fire.Id, fire.Position, fire.Stage, fire.Marked, fire.Reported);
    }

    private void Remove(Fire fire, string noticeKey, int amount = 0)
    {
        var sector = SectorOf(fire).Id;
        FireGone(fire.Id, noticeKey, sector, amount);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.FireGone, fire.Id, noticeKey, sector, amount);
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        foreach (var f in _fires.Values) RpcId(peer, MethodName.FireState, f.Id, f.Position, f.Stage, f.Marked, f.Reported);
        SendDangerTo(peer);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void FireState(int id, Vector3 position, int stage, bool marked, bool reported)
    {
        if (!_fires.TryGetValue(id, out var fire)) _fires[id] = fire = new Fire { Id = id };
        fire.Position = position;
        fire.Stage = stage;
        fire.Marked = marked;
        fire.Reported = reported;
        Show(fire);
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void FireGone(int id, string noticeKey, string sector, int amount)
    {
        if (!_fires.Remove(id, out var fire)) return;
        fire.Visual?.QueueFree();
        _inventory.ShowLocal(string.Format(Tr(noticeKey), Tr($"WORLD_{sector}"), amount));
        Changed?.Invoke();
    }

    /// <summary>Rauchsaeule der aktuellen Stufe hinstellen.</summary>
    private void Show(Fire fire)
    {
        if (fire.VisualStage == fire.Stage && fire.Visual is not null) return;
        fire.Visual?.QueueFree();
        fire.Visual = _smoke[Math.Clamp(fire.Stage, 0, _smoke.Length - 1)].Instantiate<Node3D>();
        fire.Visual.Name = $"Fire{fire.Id}_S{fire.Stage}_{Time.GetTicksMsec()}";
        fire.Visual.Position = fire.Position;
        fire.VisualStage = fire.Stage;
        AddChild(fire.Visual);
    }

    // ------------------------------------------------------------------ Markieren und Melden

    /// <summary>Lokaler Spieler markiert den Rauch in Blickrichtung.</summary>
    public void RequestMark()
    {
        // Wer gerade durchs Fernglas schaut, schickt dessen Kennung mit (leer = blosses Auge).
        var aim = _players.GetNodeOrNull<PlayerController>(Multiplayer.GetUniqueId().ToString())?.AimTool ?? "";
        if (NetSession.Instance.IsHost) Mark(Multiplayer.GetUniqueId(), aim);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.MarkRequest, aim);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void MarkRequest(string aimTool)
    {
        if (NetSession.Instance.IsHost) Mark(Multiplayer.GetRemoteSenderId(), aimTool);
    }

    private void Mark(long peer, string aimTool)
    {
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;
        var db = GameData.Db;
        var eye = player.EyePosition;
        var look = FireRules.BearingDeg(Vector3.Zero, -player.GlobalBasis.Z);
        // Das Fernglas zaehlt nur, wenn der Spieler eines besitzt (der Host glaubt die Angabe sonst nicht).
        if (!FireRules.IsBinoculars(db, aimTool) || ToolService.Current?.Owns(peer, aimTool) != true) aimTool = "";
        var cone = FireRules.MarkConeDeg(GameData.Tuning, db, aimTool);
        var fire = _fires.Values
            .Where(f => !f.Marked && !f.Reported && FireRules.CanMark(GameData.Tuning, db, f.Stage, TowerDistance(f), aimTool))
            .Select(f => (Fire: f, Off: FireRules.AngleDiffDeg(look, FireRules.BearingDeg(eye, f.Position))))
            .Where(c => c.Off <= cone).OrderBy(c => c.Off).Select(c => c.Fire).FirstOrDefault();
        if (fire is null)
        {
            _inventory.Tell(peer, "HUD_MARK_NONE");
            return;
        }
        fire.Marked = true;
        GD.Print($"[Brand] {fire.Id} markiert von Peer {peer}{(aimTool.Length > 0 ? $" (durch {aimTool})" : "")}");
        Publish(fire);
    }

    /// <summary>Lokaler Spieler meldet am Funkgeraet.</summary>
    public void RequestReport()
    {
        if (NetSession.Instance.IsHost) Report(Multiplayer.GetUniqueId());
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.ReportRequest);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ReportRequest()
    {
        if (NetSession.Instance.IsHost) Report(Multiplayer.GetRemoteSenderId());
    }

    /// <summary>Steht irgendwo ein Feuerpeiler (Moebel mit Tag <c>report.firefinder_tag</c>)? Die gesetzten Teile kennt jeder Peer.</summary>
    public static bool HasFirefinder => Build.BuildService.Current?.HasFurnitureTag(GameData.Tuning.S("report.firefinder_tag")) == true;

    private void Report(long peer)
    {
        var t = GameData.Tuning;
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;
        if (player.EyePosition.DistanceTo(RadioNode.GlobalPosition) > t.F("interact.range_m") + t.F("interact.host_range_slack_m"))
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }
        var fire = _fires.Values.Where(f => f.Marked && !f.Reported).MinBy(f => f.Id);
        if (fire is null)
        {
            _inventory.Tell(peer, "HUD_REPORT_NONE");
            return;
        }
        var finder = HasFirefinder;
        var (credits, trust) = FireRules.Reward(t, fire.Stage, RingOf(fire), NetSession.Instance.Players.Count, finder);
        fire.Reported = true;
        fire.OutInMin = t.F("fire.extinguish_after_report_s");
        _firstReportDone = true;
        _economy.Add(trust, credits);
        DutyService.Current?.NoteReport();
        GD.Print($"[Brand] {fire.Id} gemeldet von Peer {peer}: Stufe {fire.Stage}, +{credits} CR, +{trust} V{(finder ? ", mit Feuerpeiler" : "")}");
        Publish(fire);
        Reported?.Invoke();
        if (peer == Multiplayer.GetUniqueId()) Rewarded(credits, trust);
        else RpcId(peer, MethodName.Rewarded, credits, trust);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Rewarded(int credits, int trust) => _inventory.ShowLocal(string.Format(Tr("HUD_REPORT_DONE"), credits, trust));

    /// <summary>Fuer das HUD: markierte, noch nicht gemeldete Raeuche mit Sektor und Peilung vom Turm.</summary>
    public IEnumerable<(string Sector, int Bearing)> MarkedForHud() =>
        _fires.Values.Where(f => f.Marked && !f.Reported).OrderBy(f => f.Id)
            .Select(f => (SectorOf(f).Id, Mathf.RoundToInt(FireRules.BearingDeg(_tower, f.Position))));

    // ------------------------------------------------------------------ Spielstand

    /// <summary>Host: Braende und Zaehler fuer den Spielstand.</summary>
    public Save.FiresSave Snapshot() => new()
    {
        NextId = _nextId, TutorialDone = _tutorialDone, FirstReportDone = _firstReportDone,
        WildfireDay = _wildfireDay, WildfiresToday = _wildfiresToday,
        Active = _fires.Values.OrderBy(f => f.Id).Select(f => new Save.FireSave
        {
            Id = f.Id, Pos = new[] { f.Position.X, f.Position.Y, f.Position.Z }, AgeMin = f.AgeMin, Stage = f.Stage,
            Marked = f.Marked, Reported = f.Reported, OutInMin = f.OutInMin, Tutorial = f.Tutorial,
        }).ToList(),
    };

    /// <summary>Host: Braende aus einem Spielstand uebernehmen; was schon brennt, verschwindet ohne Meldung.</summary>
    public void Restore(Save.FiresSave save)
    {
        if (!NetSession.Instance.IsHost) return;
        foreach (var fire in _fires.Values.ToList())
        {
            _fires.Remove(fire.Id);
            fire.Visual?.QueueFree();
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.FireDropped, fire.Id);
        }
        _nextId = Math.Max(1, save.NextId);
        _tutorialDone = save.TutorialDone;
        _firstReportDone = save.FirstReportDone;
        _wildfireDay = save.WildfireDay;
        _wildfiresToday = save.WildfiresToday;
        _sinceSpawnMin = 0f;
        ResetDanger();
        var stages = GameData.Db.Fires.Stages.Count;
        foreach (var s in save.Active)
        {
            var fire = new Fire
            {
                Id = s.Id, Position = new Vector3(s.Pos[0], s.Pos[1], s.Pos[2]), AgeMin = s.AgeMin,
                Stage = Math.Clamp(s.Stage, 0, stages - 1), Marked = s.Marked, Reported = s.Reported,
                OutInMin = s.OutInMin, Tutorial = s.Tutorial,
            };
            _fires[fire.Id] = fire;
            _nextId = Math.Max(_nextId, fire.Id + 1);
            Publish(fire);
        }
        Changed?.Invoke();
    }

    /// <summary>Brand ohne HUD-Meldung entfernen (Laden eines Spielstands).</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void FireDropped(int id)
    {
        if (_fires.Remove(id, out var fire)) fire.Visual?.QueueFree();
        Changed?.Invoke();
    }

    public string Describe() =>
        _fires.Count == 0 ? "-" : string.Join(",", _fires.Values.OrderBy(f => f.Id)
            .Select(f => $"{f.Id}:s{f.Stage}{(f.Marked ? "m" : "")}{(f.Reported ? "r" : "")}"));
}
