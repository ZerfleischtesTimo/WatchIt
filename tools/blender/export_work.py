"""Exportiert NUR die Modelle fuer Werkplatz, Lager und Lieferung (assets_work.py) als .glb nach godot/assets/models/.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_work.py [--only=Workbench,StorageCrate] [--dry]
Bauen, Pruefen und Schreiben macht export_cozy.run; Bilder: tools/blender/render_review.py. Ende: «WORK-EXPORT ALLES OK» oder Exit-Code 1."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets_work as AW
from export_cozy import run, named

# validate_models.py liest diese Tabelle als Text (laengster Praefix gilt); einzelne Ausnahmen stehen in budgets.py
BUDGET = {"SM_Prop_Sawhorse": 3000, "SM_Prop_StorageCrate": 3000, "SM_Prop_StorageCrateFull": 3000, "SM_Prop_Workbench": 3000,
          "SM_Prop_DropCrate": 3000, "SM_Prop_RepairMarker": 3000, "SM_Prop_NoticeBoard": 3000, "SM_Prop_WashLine": 3000, "SM_Prop_TrailBoard": 3000}
run(named(AW.ALL), "WORK")
