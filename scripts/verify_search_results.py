#!/usr/bin/env python3
"""External-to-Java correctness audit for matched routing experiments.

Does NOT call the Java search implementations. Reconstructs paths from CSV and
runs an independent Python Dijkstra oracle for every UCS/A* matched request.
Usage:
  python3 scripts/verify_search_results.py <graph_root> <experiment_csv>
"""
import csv
import heapq
import math
import sys
from collections import defaultdict
from pathlib import Path


def load_csv(path):
    with path.open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def load_graph(graph_folder):
    nodes = {r['id']: r for r in load_csv(graph_folder / 'nodes.csv')}
    edges = {r['id']: r for r in load_csv(graph_folder / 'edges.csv')}
    adjacency = defaultdict(list)
    for e in edges.values():
        adjacency[e['from']].append((e['to'], e))
        adjacency[e['to']].append((e['from'], e))
    return nodes, edges, adjacency


def shortest_path_cost(adjacency, start, goal, mode, closed):
    frontier = [(0, start)]
    best = {start: 0}
    while frontier:
        cost, here = heapq.heappop(frontier)
        if best.get(here) != cost:
            continue
        if here == goal:
            return cost
        for nxt, edge in adjacency[here]:
            if edge['open'].lower() != 'true' or edge['id'] in closed:
                continue
            if mode == 'AVOID_STAIRS' and edge['type'] == 'stairs':
                continue
            new = cost + int(edge['cost_ms'])
            if new < best.get(nxt, math.inf):
                best[nxt] = new
                heapq.heappush(frontier, (new, nxt))
    return None


def verify(root, results_csv):
    cached = {}
    checked = 0
    optimal_checks = 0
    problems = []
    grouped = defaultdict(dict)
    for row in load_csv(results_csv):
        if row['experiment'] != 'paired_algorithm_and_mode':
            continue
        layout = row['layout']
        if layout not in cached:
            cached[layout] = load_graph(root / layout)
        nodes, edges, adjacency = cached[layout]
        start, goal = row['start'], row['goal']
        mode = row['mode']
        closed = set(filter(None, row['closed_edges'].split(';')))
        path = list(filter(None, row['path_nodes'].split(';')))
        hops = list(filter(None, row['path_edges'].split(';')))
        expanded = list(filter(None, row['expanded_node_ids'].split(';')))
        if start not in nodes or goal not in nodes:
            problems.append(f'Unknown start/goal {start}->{goal}')
            continue
        if len(expanded) != int(row['nodes_expanded']) or len(expanded) != len(set(expanded)):
            problems.append(f'Expanded-node inconsistency {start}->{goal} {row["algorithm"]}')
        success = row['success'].lower() == 'true'
        if success:
            if not path or path[0] != start or path[-1] != goal or len(hops) != len(path) - 1:
                problems.append(f'Invalid path shape {start}->{goal} {row["algorithm"]}')
            else:
                total = 0
                for u, v, eid in zip(path, path[1:], hops):
                    e = edges.get(eid)
                    if (not e or {e['from'], e['to']} != {u, v} or e['open'].lower() != 'true'
                        or eid in closed or (mode == 'AVOID_STAIRS' and e['type'] == 'stairs')):
                        problems.append(f'Invalid path edge {start}->{goal}: {eid}')
                    else:
                        total += int(e['cost_ms'])
                if total != int(row['path_cost_ms']):
                    problems.append(f'Cost mismatch {start}->{goal} {row["algorithm"]}')
        elif row['path_cost_ms'] or path or hops:
            problems.append(f'Failure with populated path {start}->{goal} {row["algorithm"]}')
        if row['algorithm'] in ('UCS', 'ASTAR'):
            oracle = shortest_path_cost(adjacency, start, goal, mode, closed)
            actual = int(row['path_cost_ms']) if success else None
            optimal_checks += 1
            if oracle != actual:
                problems.append(f'Optimality mismatch {start}->{goal} {row["algorithm"]}: {actual} vs {oracle}')
        key = (layout, mode, start, goal)
        grouped[key][row['algorithm']] = row
        checked += 1
    for key, group in grouped.items():
        if set(group) != {'UCS', 'GREEDY', 'ASTAR'}:
            problems.append(f'Missing paired algorithms for {key}')
    print(f'Graph root: {root}')
    print(f'Experiment CSV: {results_csv}')
    print(f'Algorithm result rows checked: {checked}')
    print(f'Independent Dijkstra optimality checks: {optimal_checks}')
    print(f'Problems found: {len(problems)}')
    for problem in problems[:20]:
        print('ERROR:', problem)
    return not problems


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: python scripts/verify_search_results.py <graph_root> <experiment_csv>')
    sys.exit(0 if verify(Path(sys.argv[1]), Path(sys.argv[2])) else 1)
