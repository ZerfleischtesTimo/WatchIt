"""Abes Pickup (SM_Veh_Pickup). Exportiert ueber export_godot_assets.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder

def pickup(name="SM_Veh_Pickup"):
    """Abes Pickup (Pivot Boden-Mitte, Front -Y). Lack PAINT_A, Zierteile PAINT_B, Reifen MetalDark."""
    mb = MeshBuilder(); W = 1.8
    for x in (-0.82, 0.82):
        for y in (-1.45, 1.35):
            mb.cone(0.36, 0.36, 0.26, loc=(x - 0.13 * (1 if x > 0 else -1) * 0 , y, 0.36), mat="PAL_MetalDark", segs=14,
                    rot=Matrix.Rotation(math.radians(90), 3, "Y"))
    mb.box((W - 0.1, 4.6, 0.12), loc=(0, -0.05, 0.55), mat="PAL_MetalDark", bevel=0.03)
    mb.box((W, 1.7, 0.55), loc=(0, -1.55, 0.95), mat="PAINT_A", bevel=0.12, segments=2)        # Motorhaube
    mb.box((W, 1.35, 1.1), loc=(0, -0.2, 1.2), mat="PAINT_A", bevel=0.12, segments=2)          # Kabine
    mb.box((W - 0.2, 0.06, 0.5), loc=(0, -0.9, 1.45), mat="PAL_Glass", bevel=0.02)             # Frontscheibe
    for sx in (-1, 1):
        mb.box((0.06, 0.95, 0.45), loc=(sx * (W / 2 + 0.005), -0.25, 1.45), mat="PAL_Glass", bevel=0.02)
        mb.box((0.08, 1.9, 0.5), loc=(sx * (W / 2 - 0.04), 1.4, 1.0), mat="PAINT_A", bevel=0.05)  # Ladeflaeche Seitenwand
    mb.box((W - 0.16, 1.9, 0.08), loc=(0, 1.4, 0.75), mat="PAL_WoodDark", bevel=0.02)          # Ladeboden
    mb.box((W, 0.08, 0.5), loc=(0, 2.33, 1.0), mat="PAINT_A", bevel=0.04)                     # Heckklappe
    mb.box((W + 0.1, 0.16, 0.18), loc=(0, -2.45, 0.68), mat="PAINT_B", bevel=0.05)             # Stossstange vorn
    mb.box((W + 0.1, 0.14, 0.16), loc=(0, 2.45, 0.68), mat="PAINT_B", bevel=0.05)
    for sx in (-1, 1):
        mb.cone(0.11, 0.11, 0.05, loc=(sx * 0.62, -2.42, 0.98), mat="PAL_RadioFace", segs=12, rot=Matrix.Rotation(math.radians(90), 3, "X"))
    return mb.build_object(name)

