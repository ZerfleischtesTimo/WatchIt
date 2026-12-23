"""Exportiert die Aussenteile Zaun, Tor, Wege, Laternen, Bank und Picknicktisch (assets_yard.py), Feuerschale bis Trockenmauer (assets_patio.py) als .glb nach godot/assets/models/.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_yard.py [--only=fence,lamp_post] [--dry]
Pruefung je Modell wie export_cozy.py (Dreiecke, geschlossen, Material, Quader aus build_shapes). Ende: «YARD-EXPORT ALLES OK» oder Exit-Code 1."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets_yard as AY
import assets_patio as AP
from export_cozy import run, named

if __name__ == "__main__": run(named(AY.YARD + AP.PATIO), "YARD")
