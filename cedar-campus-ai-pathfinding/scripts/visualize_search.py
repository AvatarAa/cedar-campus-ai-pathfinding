#!/usr/bin/env python3
"""Plot UCS, Greedy, and A* on the same graph from an ExperimentRunner CSV."""
import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt

COLORS = {"UCS": "#2878B5", "GREEDY": "#D9822B", "ASTAR": "#17856B"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph_dir", type=Path, help="Directory containing nodes.csv and edges.csv")
    parser.add_argument("results_csv", type=Path, help="Java ExperimentRunner output")
    parser.add_argument("experiment", help="Exact experiment label in the results CSV")
    parser.add_argument("output", type=Path, help="Output PNG path")
    args = parser.parse_args()
    nodes = {}
    with (args.graph_dir / "nodes.csv").open(encoding="utf-8", newline="") as f:
        for node in csv.DictReader(f):
            nodes[node["id"]] = (float(node["x_m"]), float(node["y_m"]))
    edges = []
    with (args.graph_dir / "edges.csv").open(encoding="utf-8", newline="") as f:
        for edge in csv.DictReader(f):
            edges.append(edge)
    with args.results_csv.open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["experiment"] == args.experiment]
    by_algorithm = {row["algorithm"]: row for row in rows}
    if set(by_algorithm) != {"UCS", "GREEDY", "ASTAR"}:
        raise SystemExit(f"Expected UCS, GREEDY, ASTAR rows for {args.experiment}; found {sorted(by_algorithm)}")
    first = by_algorithm["UCS"]
    if any((r["start"], r["goal"]) != (first["start"], first["goal"]) for r in by_algorithm.values()):
        raise SystemExit("Algorithms do not share the same start and goal")
    fig, axes = plt.subplots(1, 3, figsize=(16, 6), sharex=True, sharey=True)
    fig.patch.set_facecolor("#FAFBF8")
    for ax, algorithm in zip(axes, ("UCS", "GREEDY", "ASTAR")):
        row = by_algorithm[algorithm]
        ax.set_facecolor("#FAFBF8")
        expanded = row["expanded_node_ids"].split(";") if row["expanded_node_ids"] else []
        expansion_rank = {node_id: i + 1 for i, node_id in enumerate(expanded)}
        path = row["path_nodes"].split(";") if row["path_nodes"] else []
        path_edges = {frozenset((path[i], path[i + 1])) for i in range(len(path) - 1)}
        for edge in edges:
            # Closed edges are absent from the search graph. Do not display
            # them as if they were traversable connections.
            if edge["open"].strip().lower() != "true":
                continue
            a, b = edge["from"], edge["to"]
            x1, y1 = nodes[a]; x2, y2 = nodes[b]
            ax.plot([x1, x2], [y1, y2], color="#D4DDDA", lw=2.0, zorder=1)
            if frozenset((a, b)) in path_edges:
                ax.plot([x1, x2], [y1, y2], color="#C4473A", lw=4.5, zorder=2)
        xs = [p[0] for p in nodes.values()]; ys = [p[1] for p in nodes.values()]
        ax.scatter(xs, ys, s=80, c="#E8ECE8", edgecolors="#84938D", linewidths=1.1, zorder=3)
        if expanded:
            ex = [nodes[n][0] for n in expanded]
            ey = [nodes[n][1] for n in expanded]
            ranks = [expansion_rank[n] for n in expanded]
            ax.scatter(ex, ey, s=110, c=ranks, cmap="YlOrBr", vmin=1, vmax=max(ranks),
                       edgecolors="#704B16", linewidths=1.0, zorder=4)
        if len(nodes) <= 30:
            for node_id, (x, y) in nodes.items():
                suffix = f" ·{expansion_rank[node_id]}" if node_id in expansion_rank else ""
                ax.annotate(node_id + suffix, (x, y), xytext=(4, 6), textcoords="offset points",
                            fontsize=8, color="#213E49", zorder=6)
        ax.scatter(*nodes[first["start"]], marker="s", s=150, c="#3A9A5B", edgecolors="white", linewidths=1.5, zorder=7)
        ax.scatter(*nodes[first["goal"]], marker="*", s=210, c="#C4473A", edgecolors="white", linewidths=1, zorder=7)
        cost = f"{int(row['path_cost_ms'])/1000:.1f} s" if row["path_cost_ms"] else "unreachable"
        ax.set_title(f"{algorithm}\nCost {cost} · {row['nodes_expanded']} expanded", color=COLORS[algorithm], fontweight="bold")
        ax.set_aspect("equal", adjustable="box")
        ax.grid(alpha=.15)
        ax.set_xlabel("x (m)")
    axes[0].set_ylabel("y (m)")
    fig.suptitle(f"Search comparison · {args.experiment}\nSame graph and request: {first['start']} → {first['goal']}",
                 x=.04, ha="left", fontsize=16, fontweight="bold", color="#19384B")
    fig.text(.04, .025, "Grey nodes were not expanded; amber nodes show expansion order; red edges are the returned path.",
             fontsize=10, color="#56717C")
    fig.tight_layout(rect=(0, .06, 1, .88))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180, facecolor=fig.get_facecolor())
    fig.savefig(args.output.with_suffix(".svg"), facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved {args.output} and {args.output.with_suffix('.svg')}")


if __name__ == "__main__":
    main()
