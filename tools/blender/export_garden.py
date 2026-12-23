"""Exportiert Garten und Platz (assets_garden.py) als .glb nach godot/assets/models/: SM_Furn_<id> (Hochbeet, Holzstapel, Wegweiser, Fahnenmast,
Sonnensegel, Vogelhaus, Briefkasten, Pflanzkuebel, Steingrill), SM_Prop_GardenStage1..3 und SM_Prop_Flag;
dazu Huehnerstall, Ei, Eierkorb und Spiegeleier (assets_coop.py).
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_garden.py [--only=Furn_planter,Prop_Flag] [--dry]
Pruefung je Modell wie export_cozy.py (Dreiecke, geschlossen, Material, Quader aus build_shapes). Ende: «GARDEN-EXPORT ALLES OK» oder Exit-Code 1."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets_garden as AG
import assets_coop as ACP
from export_cozy import run, named

if __name__ == "__main__": run(named(AG.ALL + ACP.ALL), "GARDEN")
