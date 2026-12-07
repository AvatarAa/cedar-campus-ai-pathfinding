#!/usr/bin/env python3
"""Write small deterministic graphs for demonstrating search behaviour."""
from pathlib import Path
import csv

ROOT = Path(__file__).resolve().parents[1] / "diagnostics"

GRAPHS = {
    "greedy_cost_trap": (
        [("S", 0, 0), ("G", 100, 0), ("X", 90, 0), ("A", 0, 40), ("B", 50, 40)],
        [("S", "X", 90000), ("X", "G", 10000),
         ("S", "A", 21000), ("A", "B", 26000), ("B", "G", 33000)],
    ),
    "astar_expansion": (
        [(f"P{i}", i * 50, 0) for i in range(7)] + [(f"Q{i}", i * 50, 20) for i in range(6)],
        [(f"P{i}", f"P{i+1}", 25000) for i in range(6)] +
        [(f"P{i}", f"Q{i}", 10000) for i in range(6)],
    ),
    "forced_detour": (
        [("F_S", 0, 0), ("F_G", 100, 0), ("F_A", 25, 30), ("F_B", 75, 30)],
        [("F_S", "F_G", 51000), ("F_S", "F_A", 20000),
         ("F_A", "F_B", 25000), ("F_B", "F_G", 20000)],
    ),
    "unreachable": (
        [("U_S", 0, 0), ("U_A", 10, 0), ("U_G", 100, 0), ("U_B", 110, 0)],
        [("U_S", "U_A", 6000), ("U_G", "U_B", 6000)],
    ),
}

for name, (nodes, links) in GRAPHS.items():
    folder = ROOT / name
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "nodes.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "name", "building", "floor", "kind", "x_m", "y_m", "z_m"])
        for node_id, x, y in nodes:
            writer.writerow([node_id, node_id, name, 1, "diagnostic", x, y, 0])
    with (folder / "edges.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "from", "to", "type", "cost_ms", "open"])
        for a, b, cost in links:
            writer.writerow([f"{name}:{a}:{b}", a, b, "walkway", cost, "True"])

print(f"Wrote {len(GRAPHS)} deterministic diagnostic graphs to {ROOT}")
