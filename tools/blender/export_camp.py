"""Exportiert NUR die Lager-Requisiten und Sammelstellen (assets_camp.py) als .glb nach godot/assets/models/.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_camp.py [--only=Res_,Prop_Campfire] [--dry]
Bauen, Pruefen und Schreiben macht export_cozy.run; Bilder: tools/blender/render_review.py."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets_camp as AC
from export_cozy import run, named

BUDGET = {"SM_Prop_": 3000, "SM_Res_": 3000}      # validate_models.py liest diese Tabelle als Text; einzelne Ausnahmen stehen in budgets.py
run(named(AC.ALL), "CAMP")
