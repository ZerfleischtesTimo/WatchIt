#!/usr/bin/env python3
"""Prueft das Sammeln im Netz (tools/test/run_tests.sh): Host und Client laufen als Bot zu Sammelstellen.
Erwartet: Der Rucksack des Clients entspricht genau dem, was der Host ihm gutgeschrieben hat, der Host hat
selbst gesammelt, und der Client sieht auch die vom Host geleerten Stellen als leer.
Aufruf: check_gather.py <host.log> <client.log>"""
import re, sys
from collections import Counter

def read(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    errors = [l for l in text.splitlines() if "SCRIPT ERROR" in l or l.startswith("ERROR:")]
    m = re.search(r"NETSTATE role=(\w+) me=(\d+) .* inv=(\S+) hostinv=(\S+) nodes=(\d+)/(\d+)", text)
    if not m:
        sys.exit(f"{path}: keine NETSTATE-Zeile mit Rucksack\n{text[-1500:]}")
    inv = Counter() if m.group(3) == "-" else Counter({k: int(v) for k, v in (p.split("=") for p in m.group(3).split(","))})
    return dict(text=text, errors=errors, me=int(m.group(2)), inv=inv, depleted=int(m.group(5)), total=int(m.group(6)))

host, client = read(sys.argv[1]), read(sys.argv[2])
fail = [f"{side}-Log: {e}" for side, s in (("Host", host), ("Client", client)) for e in s["errors"]]
# Der Host protokolliert jede Gutschrift: "[Sammeln] Peer <id> +<n> <material> Stelle <index>"
credited = {client["me"]: Counter(), 1: Counter()}
spots = {client["me"]: 0, 1: 0}
for peer, n, mat in re.findall(r"\[Sammeln\] Peer (\d+) \+(\d+) (\w+)", host["text"]):
    if int(peer) in credited:
        credited[int(peer)][mat] += int(n)
        spots[int(peer)] += 1
if not client["inv"]: fail.append("Client hat nichts gesammelt")
if credited[client["me"]] != client["inv"]:
    fail.append(f"Rucksack des Clients {dict(client['inv'])} weicht von den Gutschriften des Hosts ab {dict(credited[client['me']])}")
if not credited[1]: fail.append("Host hat nichts gesammelt")
if host["total"] != client["total"] or host["total"] == 0:
    fail.append(f"Anzahl Sammelstellen verschieden: Host {host['total']}, Client {client['total']}")
# Der Client endet zuerst; bis dahin muss er mindestens seine eigenen und eine Stelle des Hosts als leer sehen.
if client["depleted"] < spots[client["me"]] + 1:
    fail.append(f"Client sieht nur {client['depleted']} leere Stellen (eigene: {spots[client['me']]})")
if fail:
    print("SAMMELTEST FEHLGESCHLAGEN"); [print("  -", f) for f in fail]; sys.exit(1)
print(f"SAMMELTEST OK  Client {dict(client['inv'])}  Host {dict(credited[1])}  leer beim Client {client['depleted']}/{client['total']}")
