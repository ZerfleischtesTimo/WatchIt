"""Vorratskiste (SM_Prop_SupplyCrate). Exportiert ueber export_godot_assets.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder

def supply_crate(name="SM_Prop_SupplyCrate"):
    """Lieferkiste der Forstzentrale (Oliv, Stencil-Band, Kufen). Pivot Boden-Mitte."""
    mb = MeshBuilder(); W, D, H = 0.9, 0.6, 0.52; skid = 0.07
    for x in (-0.3, 0.3):
        mb.box((0.1, D, skid), loc=(x, 0, skid / 2), mat="PAL_WoodDark", bevel=0.015)
    mb.box((W, D, H), loc=(0, 0, skid + H / 2), mat="PAL_CrateOlive", bevel=0.035, segments=2)
    # Band folgt der Oberflaeche ueber alle 4 Seiten (umlaufende Huelle, 4 mm Ueberstand)
    mb.box((W + 0.008, D + 0.008, 0.11), loc=(0, 0, skid + H * 0.62), mat="PAL_CrateStencil", bevel=0.035, segments=2)
    # Deckelkante (Lippe) + Eck-Beschlaege
    mb.box((W + 0.02, D + 0.02, 0.05), loc=(0, 0, skid + H - 0.025), mat="PAL_CrateOlive", bevel=0.02, segments=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((0.07, 0.07, 0.09), loc=(sx * (W / 2 - 0.025), sy * (D / 2 - 0.025), skid + 0.045), mat="PAL_MetalDark", bevel=0.012)
    # Griffleisten seitlich
    for sx in (-1, 1):
        mb.box((0.04, 0.26, 0.05), loc=(sx * (W / 2 + 0.02), 0, skid + H * 0.4), mat="PAL_WoodDark", bevel=0.012)
    return mb.build_object(name)

