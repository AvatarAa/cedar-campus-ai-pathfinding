#!/usr/bin/env python3
"""Summarize paired Java trial CSVs; does not rerun or alter searches."""
import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path


def read_rows(paths):
    for path in paths:
        with Path(path).open(newline="", encoding="utf-8") as source:
            for row in csv.DictReader(source):
                row["seed"] = Path(path).stem.removeprefix("seed-")
                row["success"] = row["success"].lower() == "true"
                row["cost"] = int(row["path_cost_ms"]) if row["path_cost_ms"] else None
                row["expanded"] = int(row["nodes_expanded"])
                row["runtime"] = int(row["median_runtime_ns"])
                row["scale"] = float(row["heuristic_scale"])
                yield row


def write_summary(rows, path):
    groups = defaultdict(list)
    for r in rows:
        key = (r["experiment"], r["seed"], r["layout"], r["mode"], r["algorithm"], r["heuristic_scale"])
        groups[key].append(r)
    fields = ["experiment", "seed", "layout", "mode", "algorithm", "heuristic_scale",
              "requests", "success_rate", "mean_cost_ms_successful", "median_nodes_expanded", "median_runtime_ns"]
    with Path(path).open("w", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, fieldnames=fields); w.writeheader()
        for key, rs in sorted(groups.items()):
            costs = [r["cost"] for r in rs if r["cost"] is not None]
            w.writerow(dict(zip(fields[:6], key)) | {
                "requests": len(rs), "success_rate": f"{sum(r['success'] for r in rs)/len(rs):.4f}",
                "mean_cost_ms_successful": f"{statistics.mean(costs):.2f}" if costs else "",
                "median_nodes_expanded": f"{statistics.median(r['expanded'] for r in rs):.2f}",
                "median_runtime_ns": f"{statistics.median(r['runtime'] for r in rs):.0f}"})


def write_paired(rows, path):
    by_request = defaultdict(dict)
    for r in rows:
        if r["experiment"] != "paired_algorithm_and_mode":
            continue
        k = (r["seed"], r["layout"], r["mode"], r["start"], r["goal"])
        by_request[k][r["algorithm"]] = r
    comparisons = defaultdict(list)
    for key, algorithms in by_request.items():
        if not all(a in algorithms for a in ("UCS", "GREEDY", "ASTAR")):
            continue
        u, g, a = algorithms["UCS"], algorithms["GREEDY"], algorithms["ASTAR"]
        condition = (key[0], key[1], key[2])
        comparisons[condition].append((u, g, a))
    fields = ["seed", "layout", "mode", "paired_requests", "greedy_successes", "greedy_suboptimal_pct",
              "median_greedy_to_ucs_cost_ratio", "astar_successes", "astar_matches_ucs_cost_pct",
              "astar_fewer_expansions_pct", "median_astar_expansion_reduction_pct"]
    with Path(path).open("w", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, fieldnames=fields); w.writeheader()
        for condition, triples in sorted(comparisons.items()):
            reachable = [(u, g, a) for u, g, a in triples if u["success"] and g["success"] and a["success"]]
            ratios = [g["cost"] / u["cost"] for u, g, _ in reachable if u["cost"]]
            reductions = [100 * (u["expanded"] - a["expanded"]) / u["expanded"] for u, _, a in reachable if u["expanded"]]
            w.writerow({"seed": condition[0], "layout": condition[1], "mode": condition[2],
                        "paired_requests": len(triples), "greedy_successes": sum(g["success"] for _, g, _ in triples),
                        "greedy_suboptimal_pct": f"{100*sum(g['cost']>u['cost'] for u,g,_ in reachable)/len(reachable):.2f}" if reachable else "",
                        "median_greedy_to_ucs_cost_ratio": f"{statistics.median(ratios):.4f}" if ratios else "",
                        "astar_successes": sum(a["success"] for _, _, a in triples),
                        "astar_matches_ucs_cost_pct": f"{100*sum(a['cost']==u['cost'] for u,_,a in reachable)/len(reachable):.2f}" if reachable else "",
                        "astar_fewer_expansions_pct": f"{100*sum(a['expanded']<u['expanded'] for u,_,a in reachable)/len(reachable):.2f}" if reachable else "",
                        "median_astar_expansion_reduction_pct": f"{statistics.median(reductions):.2f}" if reductions else ""})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", nargs="+")
    parser.add_argument("--summary", required=True)
    parser.add_argument("--paired", required=True)
    args = parser.parse_args()
    rows = list(read_rows(args.inputs))
    write_summary(rows, args.summary)
    write_paired(rows, args.paired)
    print(f"Summarized {len(rows)} Java result rows into {args.summary} and {args.paired}")


if __name__ == "__main__":
    main()
