#!/usr/bin/env python3
"""Erzeugt godot/locale/strings.csv (keys,en,de; von Godot als Uebersetzung importiert) aus label_en/label_de der data/*.json + statischen UI-Strings.
Bestehende manuelle Zeilen in locale/strings_manual.csv werden angehaengt."""
import csv, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
rows = {}
def walk(o, prefix):
    if isinstance(o, dict):
        if "label_de" in o:
            key = o.get("name_key") or f"{prefix}_{o.get('id', o.get('stage', o.get('rank', '')))}".upper()
            rows[key] = (o.get("label_en", o["label_de"]), o["label_de"])
        for k, v in o.items():
            if k != "_doc": walk(v, prefix)
    elif isinstance(o, list):
        for v in o: walk(v, prefix)
for f in sorted((ROOT / "data").glob("*.json")):
    walk(json.loads(f.read_text(encoding="utf-8")), f.stem)
man = ROOT / "locale" / "strings_manual.csv"
out = ROOT / "godot" / "locale" / "strings.csv"
with open(out, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n"); w.writerow(["keys", "en", "de"])
    for k in sorted(rows): w.writerow([k, *rows[k]])
    if man.exists():
        for r in list(csv.reader(open(man, encoding="utf-8")))[1:]: w.writerow(r)
print(f"{len(rows)} Keys -> {out}")
