using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>
/// Wurzel der Spielszene: die fixe Welt plus die Spieler. Nur der Host spawnt Spieler,
/// der MultiplayerSpawner verteilt sie an alle Clients.
/// </summary>
public partial class GameWorld : Node3D
{
    private const string PlayerScene = "res://scenes/player/Player.tscn";
    private const string SpawnPoi = "World/POIs/landing_zone";

    private Node3D _players = null!;
    private MultiplayerSpawner _spawner = null!;
    private PackedScene _playerScene = null!;

    public override void _Ready()
    {
        _players = GetNode<Node3D>("Players");
        _spawner = GetNode<MultiplayerSpawner>("Spawner");
        _playerScene = Res.Load<PackedScene>(PlayerScene);
        _spawner.SpawnFunction = Callable.From<Variant, Node>(CreatePlayer);

        // Die Schau-Kameras der Welt gehoeren zum Menue und zu Screenshots, nicht ins Spiel.
        foreach (var cam in GetNode("World/Cameras").GetChildren().OfType<Camera3D>()) cam.Current = false;

        // Die Demo-Rauchsaeulen sind Kulisse fuers Menue; im Spiel kommt Rauch nur vom FireSystem.
        if (GetNodeOrNull<Node3D>("World/FX") is { } demoFx) demoFx.Visible = false;

        AddChild(new Birds { Name = "Birds" });   // Voegel: reine Deko, nur lokal
        AddChild(new Wildlife { Name = "Wildlife" }); // Rehe und Hasen: ebenso
        AddChild(new Hens { Name = "Hens" }); // Hennen der gebauten Huehnerstaelle: ebenso
        AddChild(new Curios { Name = "Curios" }); // Schatzsuche: Baumstuempfe mit Fundstuecken
        AddChild(new Cats { Name = "Cats" }); // Huettenkatzen der Katzenkoerbe: Ort folgt aus der Spielzeit, nur das Streicheln geht ueber den Host

        // Reine Darstellung, haengt sich selbst an die Kamera: dichtes Gras, fallendes Laub, Schwebeteilchen, Nebel, Schmetterlinge.
        AddChild(new GrassField { Name = "GrassField" });
        AddChild(new LeafFall { Name = "LeafFall" });
        AddChild(new Ambience { Name = "Ambience" });

        var session = NetSession.Instance;
        if (session.IsHost)
        {
            session.PlayerJoined += SpawnPlayer;
            session.PlayerLeft += DespawnPlayer;
            foreach (var id in session.Players.Keys) SpawnPlayer(id);
        }

        if (CmdArgs.Has("quit-after"))
            GetTree().CreateTimer(CmdArgs.GetFloat("quit-after", 10f)).Timeout += ReportAndQuit;
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= SpawnPlayer;
        NetSession.Instance.PlayerLeft -= DespawnPlayer;
    }

    private void SpawnPlayer(long id)
    {
        if (_players.HasNode(id.ToString())) return;
        var index = _players.GetChildCount();
        var max = GameData.Tuning.I("coop.max_players");
        var radius = GameData.Tuning.F("player.spawn_ring_radius_m");
        var angle = Mathf.Tau * index / max;
        var origin = GetNode<Node3D>(SpawnPoi).GlobalPosition + Vector3.Up * GameData.Tuning.F("player.spawn_height_m");
        var pos = origin + new Vector3(Mathf.Cos(angle), 0, Mathf.Sin(angle)) * radius;

        var yaw = Mathf.Atan2(pos.X, pos.Z);   // Blick zum Turm
        // Wer aus einem Spielstand kommt, steht wieder dort, wo er war.
        if (Save.SaveService.SavedSpawn(NetSession.Instance.Players[id]) is { } saved) (pos, yaw) = saved;

        _spawner.Spawn(new Godot.Collections.Dictionary
        {
            ["id"] = id,
            ["name"] = NetSession.Instance.Players[id],
            ["pos"] = pos,
            ["yaw"] = yaw,
        });
    }

    /// <summary>Laeuft auf allen Peers mit denselben Daten (Spawn-Funktion des MultiplayerSpawners).</summary>
    private Node CreatePlayer(Variant data)
    {
        var d = data.AsGodotDictionary();
        var player = _playerScene.Instantiate<PlayerController>();
        player.Name = d["id"].AsInt64().ToString();
        player.DisplayName = d["name"].AsString();
        player.NetPosition = d["pos"].AsVector3();
        player.NetYaw = d["yaw"].AsSingle();
        return player;
    }

    private void DespawnPlayer(long id) => _players.GetNodeOrNull(id.ToString())?.QueueFree();

    /// <summary>Automatisierter Lauf: Zustand ausgeben, damit ein Skript Host und Client vergleichen kann.</summary>
    private void ReportAndQuit()
    {
        Save.SaveService.Current?.SaveNow("testende");
        var players = _players.GetChildren().OfType<PlayerController>().OrderBy(p => p.PeerId).ToList();
        var parts = players.Select(p =>
            $"{p.PeerId}:{p.GlobalPosition.X:F1},{p.GlobalPosition.Y:F1},{p.GlobalPosition.Z:F1}:{p.DisplayName}");
        GD.Print($"NETSTATE role={NetSession.Instance.Role} me={Multiplayer.GetUniqueId()} " +
                 $"build={BuildInfo.Build} players={players.Count} {string.Join(" ", parts)} " +
                 $"trunks={GetNode<ForestCollision>("ForestCollision").ActiveTrunks} " +
                 $"inv={Items.InventoryService.Describe(GetNode<Items.InventoryService>("Inventory").Local)} " +
                 $"hostinv={(NetSession.Instance.IsHost ? GetNode<Items.InventoryService>("Inventory").DescribeAll() : "?")} " +
                 $"nodes={GetNode<ResourceNodes>("ResourceNodes").Describe()} sleep={GetNode<SleepService>("Sleep").Describe()} " +
                 $"fires={GetNode<Fires.FireSystem>("Fires").Describe()} danger={GetNode<Fires.FireSystem>("Fires").Danger} eco={GetNode<Fires.EconomyService>("Economy").Describe()} " +
                 $"tool={Items.ToolService.Current?.Describe() ?? "?"} " +
                 $"aim={players.FirstOrDefault(p => p.IsLocal)?.DescribeAim() ?? "?"} " +
                 $"tower={GetNode<Build.TowerRepair>("Repair").Describe()} " +
                 $"quest={QuestService.Current?.Describe() ?? "?"} " +
                 $"store={GetNode<Items.Stockpile>("Storage").Describe()} " +
                 $"orders={Items.OrderService.Current?.Describe() ?? "?"} " +
                 $"duty={DutyService.Current?.Describe() ?? "?"} " +
                 $"food={SurvivalService.Current?.Describe() ?? "?"} " +
                 $"time={(TimeService.Instance.Running ? "running" : "stopped")}/{TimeService.Instance.Day}/{TimeService.Instance.ClockText}/{TimeService.Instance.Phase} " +
                 $"cozy={(Build.CozyService.Current is { } cozy ? $"{cozy.Stage}/{cozy.Score}" : "-")} built={Build.BuildService.Current?.Describe() ?? "?"} felled={TreeFelling.Current?.Gone.Count ?? 0} painted={Build.BuildService.Current?.DescribePaint() ?? "?"} " +
                 $"photos={Photo.PhotoService.Current?.Describe() ?? "?"} curios={Curios.Current?.Describe() ?? "?"} ground={Items.GroundItems.Current?.Describe() ?? "?"}");
        GetTree().Quit();
    }
}
