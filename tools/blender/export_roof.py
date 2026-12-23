"""Exportiert die Bausteine des Satteldachs aus Feldern (assets_roof.py) als .glb nach godot/assets/models/.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_roof.py [--only=PitchEave] [--dry]
Pruefung je Modell wie export_cozy.py (Dreiecke, geschlossen, Material, Quader aus build_shapes). Ende: «ROOF-EXPORT ALLES OK» oder Exit-Code 1."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets_roof as AR
from export_cozy import run

if __name__ == "__main__": run({n: (lambda n=n, f=f: f(n)) for n, f in AR.ROOF.items()}, "ROOF")
