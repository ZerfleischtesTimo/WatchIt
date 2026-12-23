namespace SmokeSpotters.Build;

/// <summary>Slots ueber die Grundteile (Boden, Wand, Gelaender, Einsatz, Treppe) hinaus und ihre Gruppen.</summary>
public static partial class BuildCatalog
{
    public const string SlotTrap = "floor_insert", SlotBalcony = "floor_ext", SlotRoof = "roof", SlotRoofCabin = "roof_cabin",
        SlotRoofPatch = "roof_patch", SlotDeco = "deco_ext", SlotFence = "fence", SlotPath = "path";

    public const string MountEdge = "edge", MountTop = "top";

    /// <summary>Liegt wie ein Boden in einer Zelle und traegt (Boden, Falltuer, Balkonzelle).</summary>
    public static bool FloorLike(string? slot) => slot is SlotFloor or SlotTrap or SlotBalcony;
    /// <summary>Dach ueber einer oder mehreren Zellen, auf Wandkronen.</summary>
    public static bool RoofLike(string? slot) => slot is SlotRoof or SlotRoofCabin or SlotRoofPatch;
    /// <summary>Liegt oder steht direkt im Gelaende und folgt dessen Neigung.</summary>
    public static bool GroundLike(string? slot) => slot is SlotFence or SlotPath;
}
