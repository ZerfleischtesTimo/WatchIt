using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Fundstueck-Regal: zeigt, was die Gruppe im Wald gefunden hat (Faecher: <c>shelf_m</c> je Stueck in world.json → <c>curios</c>).</summary>
public partial class BuiltPiece
{
    private readonly Dictionary<string, Node3D> _finds = new();

    /// <summary>So viele Fundstuecke stehen gerade im Regal.</summary>
    public int FindsVisible => _finds.Count;

    /// <summary>Faecher nach dem Stand der Schatzsuche fuellen.</summary>
    public void ShowFinds()
    {
        if (Function != FurnitureUse.Finds) return;
        foreach (var gone in _finds.Keys.Where(id => Curios.Current?.IsFound(id) != true).ToList())
        {
            _finds[gone].QueueFree();
            _finds.Remove(gone);
        }
        foreach (var def in Curios.All.Where(c => !_finds.ContainsKey(c.Id) && Curios.Current?.IsFound(c.Id) == true))
        {
            var m = def.ShelfM; // x, y, z im Regal, Drehung in Grad
            var node = Res.Load<PackedScene>(CurioBody.CurioModel(def)).Instantiate<Node3D>();
            node.Position = new Vector3(m[0], m[1], m[2]);
            node.Rotation = new Vector3(0f, Mathf.DegToRad(m[3]), 0f);
            RenderLayers.MarkShelter(node);
            AddChild(node);
            _finds[def.Id] = node;
        }
    }
}
