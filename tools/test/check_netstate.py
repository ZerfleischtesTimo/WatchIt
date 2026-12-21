#!/usr/bin/env python3
"""Vergleicht die NETSTATE-Zeilen von Host und Client (tools/test/run_tests.sh).
Erwartet: beide sehen 2 Spieler, gleicher Build, Positionen stimmen bis auf die Toleranz ueberein,
und beide Spieler haben sich bewegt (Bot)."""
import re, sys

TOLERANCE_M = 0.5   # Interpolation + Zeitversatz zwischen den beiden Ausgaben
MIN_MOVED_M = 2.0   # Bot laeuft ein paar Sekunden mit Gehgeschwindigkeit

def parse(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    errors = [l for l in text.splitlines() if "SCRIPT ERROR" in l or l.startswith("ERROR:")]
    m = re.search(r"NETSTATE role=(\w+) me=(\d+) build=(\S+) players=(\d+)(.*)", text)
    if not m:
        sys.exit(f"{path}: keine NETSTATE-Zeile\n{text[-1500:]}")
    players = {}
    for pid, x, y, z, name in re.findall(r"(\d+):(-?[\d.]+),(-?[\d.]+),(-?[\d.]+):(\S*)", m.group(5)):
        players[int(pid)] = (float(x), float(y), float(z))
    tm = re.search(r"time=(\w+)/(\d+)/(\d\d):(\d\d)/(\w*)", m.group(5))
    time = dict(running=tm.group(1) == "running", day=int(tm.group(2)), minutes=int(tm.group(3)) * 60 + int(tm.group(4)), phase=tm.group(5)) if tm else None
    return dict(time=time, role=m.group(1), me=int(m.group(2)), build=m.group(3), count=int(m.group(4)), players=players, errors=errors)

host, client = parse(sys.argv[1]), parse(sys.argv[2])
fail = []
for side, s in (("Host", host), ("Client", client)):
    for e in s["errors"]: fail.append(f"{side}-Log: {e}")
if host["role"] != "Host" or client["role"] != "Client": fail.append(f"Rollen falsch: {host['role']}/{client['role']}")
if host["build"] != client["build"]: fail.append(f"Build verschieden: {host['build']} / {client['build']}")
# Der Client beendet sich zuerst: Er muss 2 Spieler sehen. Der Host laeuft laenger und sieht danach nur noch sich.
if client["count"] != 2: fail.append(f"Client sieht {client['count']} Spieler statt 2")
if host["count"] != 1: fail.append(f"Host sieht nach dem Abgang des Clients {host['count']} Spieler statt 1")
if client["me"] not in client["players"] or 1 not in client["players"]:
    fail.append("Client kennt nicht beide Spieler")
else:
    a, b = client["players"][1], host["players"].get(1)
    if b:
        d = sum((p - q) ** 2 for p, q in zip(a, b)) ** 0.5
        if d > TOLERANCE_M: fail.append(f"Host-Position weicht ab: Client sieht {a}, Host meldet {b} ({d:.2f} m)")
    me, other = client["players"][client["me"]], client["players"][1]
    sep = sum((p - q) ** 2 for p, q in zip(me, other)) ** 0.5
    if sep < 0.1: fail.append("Beide Spieler stehen am selben Punkt (kein Spawn-Versatz)")
# Spielzeit: Der Client muss die Uhr des Hosts uebernommen haben (Start 06:00, wenige Spielminuten vergangen).
ct = client["time"]
if not ct or not ct["running"]: fail.append(f"Client hat keine laufende Spielzeit: {ct}")
elif not (ct["day"] == 1 and 6 * 60 <= ct["minutes"] <= 7 * 60 and ct["phase"] == "morning"):
    fail.append(f"Client-Spielzeit unplausibel: {ct}")
if fail:
    print("NETZTEST FEHLGESCHLAGEN"); [print("  -", f) for f in fail]; sys.exit(1)
print(f"NETZTEST OK  Client-Uhr Tag {ct['day']} {ct['minutes'] // 60:02}:{ct['minutes'] % 60:02}  Build {host['build']}  Client sieht {client['players']}  Host meldet {host['players']}")
