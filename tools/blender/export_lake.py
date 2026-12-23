"""Exportiert Bootssteg, Ruderboot und Fischerhaeuschen (assets_lake.py) als .glb nach godot/assets/models/. Pruefung wie export_cozy.py.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_lake.py [--only=Jetty,Rowboat] [--dry]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets_lake as AL
from export_cozy import run, named

if __name__ == "__main__": run(named(AL.ALL), "LAKE")
