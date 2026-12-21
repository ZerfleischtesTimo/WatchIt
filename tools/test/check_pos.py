#!/usr/bin/env python3
"""Prueft die Endposition des lokalen Spielers aus einer NETSTATE-Zeile.
Aufruf: check_pos.py <log> <bezeichnung> <y_min> <y_max>"""
import re, sys
log, label, y_min, y_max = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
text = open(log, encoding="utf-8", errors="replace").read()
errors = [l for l in text.splitlines() if "SCRIPT ERROR" in l or l.startswith("ERROR:")]
m = re.search(r"NETSTATE role=\w+ me=(\d+) .*? \1:(-?[\d.]+),(-?[\d.]+),(-?[\d.]+):", text)
if errors or not m:
    sys.exit(f"FEHLER {label}: {errors[:3] or 'keine NETSTATE-Zeile'}")
y = float(m.group(3))
if not (y_min <= y <= y_max):
    sys.exit(f"FEHLER {label}: Hoehe {y} ausserhalb {y_min}..{y_max}")
print(f"OK   {label}: Hoehe {y}")
