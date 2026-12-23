using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>Sichtbarer Teil eines Gegenstands: das Modell aus <c>assets/models</c>, sonst ein farbiger Quader als Platzhalter.</summary>
public static class ModelLib
{
    public static bool Exists(string model) => model.Length > 0 && ResourceLoader.Exists(Path(model));

    public static string Path(string model) => $"res://assets/models/{model}.glb";

    /// <summary>Pivot des Ergebnisses liegt am Boden in der Mitte (wie die Modelle), der Quader wird dafuer angehoben.</summary>
    public static Node3D Visual(string model, Vector3 size, Color color, float roughness = 0.9f)
    {
        if (Exists(model)) return Res.Load<PackedScene>(Path(model)).Instantiate<Node3D>();
        return new MeshInstance3D
        {
            Mesh = new BoxMesh { Size = size },
            Position = Vector3.Up * (size.Y / 2f),
            MaterialOverride = new StandardMaterial3D { AlbedoColor = color, Roughness = roughness },
        };
    }
}
