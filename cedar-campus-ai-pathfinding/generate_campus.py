#!/usr/bin/env python3
"""Generate reproducible fictional campus graphs, Java-friendly JSON and figures.

Python's standard library owns graph data and validation. Matplotlib draws the
figures. Reference shortest paths are test fixtures, not the course Java search
implementation or algorithm-comparison results. Run: python generate_campus.py
"""
from __future__ import annotations
import argparse
import copy
import csv
import hashlib
import heapq
import itertools
import json
import math
from pathlib import Path
import random

VERSION = "1.1.0"
LAYOUTS = {
    "open": ("Open campus", "Four crossings of the central plaza"),
    "districts": ("Two district gateways", "North and south gateways connect the two districts"),
    "barrier": ("Barrier campus", "Only the north gateway crosses the central fence"),
    "indoor": ("Upper-floor connections", "Six enclosed bridges connect neighbouring buildings on floor 2"),
}
BUILDINGS = [
    ("RS", "South Residence", 0, 0), ("DIN", "Dining Hall", 1, 0),
    ("STU", "Student Centre", 3, 0), ("SPT", "Sports Centre", 4, 0),
    ("ART", "Arts", 0, 1), ("LIB", "Library", 1, 1),
    ("CMP", "Computing", 3, 1), ("ENG", "Engineering", 4, 1),
    ("RN", "North Residence", 0, 2), ("HLT", "Health Centre", 1, 2),
    ("BUS", "Business", 3, 2), ("SCI", "Science", 4, 2),
]
SUFFIXES = {
    "EW": ("West entrance", 1, -28, 0, 46, 62),
    "EE": ("East entrance", 1, 28, 0, 254, 62),
    "J1": ("Ground-floor junction", 1, 0, 0, 150, 62),
    "S1": ("Stair landing", 1, -16, 18, 93, 122),
    "L1": ("Elevator stop", 1, 16, 18, 207, 122),
    "S2": ("Stair landing", 2, -16, 18, 93, 194),
    "L2": ("Elevator stop", 2, 16, 18, 207, 194),
    "J2": ("Upper-floor junction", 2, 0, 6, 150, 247),
    "D2": ("Upper-floor destination", 2, 0, -18, 150, 296),
}
INTERNAL = [("EW", "J1", "corridor"), ("EE", "J1", "corridor"),
            ("J1", "S1", "corridor"), ("J1", "L1", "corridor"),
            ("S1", "S2", "stairs"), ("L1", "L2", "elevator"),
            ("S2", "J2", "corridor"), ("L2", "J2", "corridor"),
            ("J2", "D2", "corridor")]
COLORS = {"outdoor": "#193F55", "entrance": "#6F8792", "corridor": "#6F8792",
          "stairs": "#BD5A28", "elevator": "#008C88", "skybridge": "#7753A6"}
INK, PAPER, LIGHT = "#19384B", "#FAFBF8", "#DCE6E6"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def stable_rng(seed, label):
    raw = f"campus-v1:{seed}:{label}".encode()
    return random.Random(int.from_bytes(hashlib.sha256(raw).digest()[:8], "big"))


def node_id(col, row):
    return f"O{row * 6 + col + 1:02d}"


def seconds_to_ms(value):
    # Round UP to 0.1 s, retaining the geometric lower bound.
    return math.ceil(value * 10 - 1e-9) * 100


def xy(n):
    return (n["x_m"], n["y_m"])


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def make_campus(seed=3720, layout="open", cost_profile="baseline", topology_profile="original"):
    if layout not in LAYOUTS:
        raise ValueError(f"Unknown layout: {layout}")
    if cost_profile not in {"baseline", "varied"}:
        raise ValueError(f"Unknown cost profile: {cost_profile}")
    if topology_profile not in {"original", "bottlenecks", "branching", "maze"}:
        raise ValueError(f"Unknown topology profile: {topology_profile}")
    rng = stable_rng(seed, "geometry")
    xs, ys = [0.0], [0.0]
    for _ in range(5):
        xs.append(xs[-1] + rng.randint(112, 132))
    for _ in range(3):
        ys.append(ys[-1] + rng.randint(112, 132))
    data = {
        "schema_version": "1.0", "generator_version": VERSION,
        "campus_name": "Cedar Campus", "fictional": True,
        "layout": layout, "layout_name": LAYOUTS[layout][0],
        "description": LAYOUTS[layout][1], "seed": seed, "directed": False,
        "units": {"coordinates": "metres", "cost": "milliseconds", "display_cost": "seconds"},
        "parameters": {"walking_speed_mps": 1.4, "heuristic_speed_cap_mps": 2.0,
                       "stairs_seconds_per_floor": 20, "elevator_ride_seconds_per_floor": 8,
                       "elevator_wait_seconds_range": [5, 40], "floor_height_m": 3.5,
                       "cost_rounding": "ceil to 100 milliseconds",
                       "randomness": "Seed changes grid spacing, building positions, outdoor delays and elevator waits"},
        "rules": {"all_edges_bidirectional": True, "static_during_search": True,
                  "avoid_stairs_excludes": ["stairs"],
                  "floor_numbering": "0 outdoors and 1 ground floor both have z=0; floor 2 has z=3.5 m",
                  "heuristic_ms": "1000 * hypot(node.x_m-goal.x_m, node.y_m-goal.y_m) / 2.0",
                  "schematic_coordinates": "Display only. Never use for distance or the heuristic.",
                  "intersection_rule": "Same-elevation pedestrian intersections require a shared node. Upper-floor bridges may cross ground paths without a junction.",
                  "accessibility_scope": "Avoid-Stairs only. No verified wheelchair-accessibility claim."},
        "extent_m": [0, 0, xs[-1], ys[-1]], "grid_x_m": xs, "grid_y_m": ys,
        "nodes": [], "edges": [], "buildings": [], "barriers": [],
        "demo_request": {"start": "RS_D2", "goal": "ENG_D2"},
    }
    if cost_profile != "baseline" or topology_profile != "original":
        data["environment_profile"] = {"cost": cost_profile, "topology": topology_profile}
    for row in range(4):
        for col in range(6):
            data["nodes"].append({"id": node_id(col, row), "name": f"Outdoor junction {row*6+col+1}",
                "building": None, "floor": 0, "kind": "outdoor_junction", "x_m": xs[col], "y_m": ys[row], "z_m": 0,
                "schematic_x": col * 360, "schematic_y": row * 360})
    for code, name, col, row in BUILDINGS:
        brng = stable_rng(seed, code)
        cx = (xs[col] + xs[col+1])/2 + brng.randint(-5, 5)
        cy = (ys[row] + ys[row+1])/2 + brng.randint(-5, 5)
        data["buildings"].append({"id": code, "name": name, "col": col, "row": row,
            "footprint_m": [cx-28, cy-32, cx+28, cy+32], "center_m": [cx, cy], "modelled_floors": [1, 2]})
        for suffix, (label, floor, dx, dy, sx, sy) in SUFFIXES.items():
            data["nodes"].append({"id": f"{code}_{suffix}", "name": f"{name}: {label}",
                "building": code, "floor": floor, "kind": suffix, "x_m": cx+dx, "y_m": cy+dy,
                "z_m": (floor-1)*3.5, "schematic_x": col*360+30+sx, "schematic_y": row*360+sy})
    nodes = {n["id"]: n for n in data["nodes"]}

    def add(a, b, kind, *, edge_id=None):
        edge_id = edge_id or f"{kind}:{a}:{b}"
        u, v = nodes[a], nodes[b]
        length = distance(xy(u), xy(v))
        erng = stable_rng(seed, edge_id)
        delay = 0
        floors = abs(u["floor"]-v["floor"])
        if kind == "stairs":
            base = 20*floors
        elif kind == "elevator":
            base, delay = 8*floors, erng.randint(5, 40)
        else:
            base = length/1.4
            if kind == "outdoor":
                delay = erng.choice([0, 0, 0, 10, 20, 30])
            elif kind == "entrance":
                delay = 2
        if cost_profile == "varied" and kind == "outdoor":
            # Congestion is a non-negative delay, so the geometric heuristic
            # remains a lower bound and is consistent on every edge.
            delay += stable_rng(seed, f"congestion:{edge_id}").choice([0, 15, 30, 60, 90])
        data["edges"].append({"id": edge_id, "from": a, "to": b, "type": kind,
            "cost_ms": seconds_to_ms(base+delay), "base_seconds": round(base, 6), "delay_seconds": delay,
            "horizontal_length_m": round(length, 6), "open": True,
            "geometry_m": [[u["x_m"], u["y_m"], u["z_m"]], [v["x_m"], v["y_m"], v["z_m"]]]})

    keep_rows = {0, 1, 2, 3} if layout in {"open", "indoor"} else ({0, 3} if layout=="districts" else {3})
    for row in range(4):
        for col in range(5):
            if col == 2 and row not in keep_rows:
                continue
            add(node_id(col, row), node_id(col+1, row), "outdoor")
    for row in range(3):
        for col in range(6):
            add(node_id(col, row), node_id(col, row+1), "outdoor")
    for code, name, col, row in BUILDINGS:
        add(node_id(col, row), f"{code}_EW", "entrance")
        add(node_id(col+1, row+1), f"{code}_EE", "entrance")
        for a, b, kind in INTERNAL:
            add(f"{code}_{a}", f"{code}_{b}", kind)
    if layout == "indoor":
        for row in range(3):
            for col in [0, 3]:
                left = next(b[0] for b in BUILDINGS if b[2:]==(col, row))
                right = next(b[0] for b in BUILDINGS if b[2:]==(col+1, row))
                add(f"{left}_L2", f"{right}_S2", "skybridge")
    if layout in {"districts", "barrier"}:
        x = (xs[2]+xs[3])/2
        bottom = -22
        for row in sorted(keep_rows):
            y = ys[row]
            if y-11 > bottom:
                data["barriers"].append({"id": f"F{len(data['barriers'])+1}", "type": "fence", "geometry_m": [[x,bottom],[x,y-11]]})
            bottom=y+11
        if bottom < ys[-1]+22:
            data["barriers"].append({"id": f"F{len(data['barriers'])+1}", "type": "fence", "geometry_m": [[x,bottom],[x,ys[-1]+22]]})
    if topology_profile == "bottlenecks":
        # Close selected existing crossings; these are experimental variants,
        # while the default original profile leaves every baseline edge open.
        closed = {"outdoor:O02:O03", "outdoor:O20:O21"}
        changed = []
        for edge in data["edges"]:
            if edge["id"] in closed and edge["type"] == "outdoor":
                edge["open"] = False
                changed.append(edge["id"])
        data["environment_profile"]["closed_edge_ids"] = sorted(changed)
    if topology_profile in {"branching", "maze"}:
        # Keep the original locations and Java input schema, but deliberately
        # change which outdoor paths and building entrances are traversable.
        # Randomized DFS gives a reproducible *connected* outdoor spanning tree;
        # selected extra links create controllable alternate routes. This is a
        # topology change, not merely a new distribution of edge weights.
        outdoor = [e for e in data["edges"] if e["type"] == "outdoor"]
        graph = {n["id"]: [] for n in data["nodes"] if n["floor"] == 0}
        for edge in outdoor:
            a, b = edge["from"], edge["to"]
            graph[a].append((b, edge["id"]))
            graph[b].append((a, edge["id"]))
        topology_rng = stable_rng(seed, f"topology:{layout}:{topology_profile}")
        start = sorted(graph)[0]
        visited = {start}
        stack = [start]
        tree_ids = set()
        while stack:
            u = stack[-1]
            choices = [(v, eid) for v, eid in graph[u] if v not in visited]
            if not choices:
                stack.pop()
                continue
            v, eid = topology_rng.choice(sorted(choices))
            visited.add(v)
            stack.append(v)
            tree_ids.add(eid)
        if visited != set(graph):
            raise ValueError(f"Outdoor junctions not connected before topology modification: {layout}")
        extras = [e["id"] for e in outdoor if e["id"] not in tree_ids]
        topology_rng.shuffle(extras)
        # maze = few loops and many dead-ends; branching = more alternatives.
        add_back = min(len(extras), 3 if topology_profile == "maze" else 9)
        open_outdoors = tree_ids | set(extras[:add_back])
        closed = []
        for edge in outdoor:
            if edge["id"] not in open_outdoors:
                edge["open"] = False
                closed.append(edge["id"])
        # Avoid using buildings as a ubiquitous shortcut around the intended
        # outdoor topology. Every building retains at least one entrance and
        # its internal corridor/lift connectivity, including Avoid-Stairs.
        entrance_rng = stable_rng(seed, f"entrances:{layout}:{topology_profile}")
        two_entrance_buildings = set(entrance_rng.sample(
            sorted(b["id"] for b in data["buildings"]),
            2 if topology_profile == "maze" else 6))
        for building in data["buildings"]:
            code = building["id"]
            if code in two_entrance_buildings:
                continue
            entrances = [e for e in data["edges"]
                         if e["type"] == "entrance" and
                         any(endpoint.startswith(f"{code}_") for endpoint in [e["from"], e["to"]])]
            if len(entrances) != 2:
                raise ValueError(f"Expected two entrances in building {code}")
            keep = entrance_rng.choice(sorted(entrances, key=lambda e:e["id"]))
            for edge in entrances:
                if edge["id"] != keep["id"]:
                    edge["open"] = False
                    closed.append(edge["id"])
        data["environment_profile"].update({
            "description": "Seeded connected outdoor spanning tree plus selected loops, with limited building shortcuts",
            "open_outdoor_edge_count": len(open_outdoors),
            "outdoor_spanning_tree_edges": len(tree_ids),
            "extra_outdoor_loops": add_back,
            "two_entrance_buildings": sorted(two_entrance_buildings),
            "closed_edge_ids": sorted(closed),
        })
    data["nodes"].sort(key=lambda n:n["id"])
    data["edges"].sort(key=lambda e:e["id"])
    return data


def permitted(edge, mode="standard", closed=()):
    return edge["open"] and edge["id"] not in closed and not (mode=="avoid_stairs" and edge["type"]=="stairs")


def adjacency(data, mode="standard", closed=()):
    if mode not in {"standard", "avoid_stairs"}:
        raise ValueError(f"Unknown routing mode: {mode}")
    unknown=set(closed)-{e["id"] for e in data["edges"]}
    if unknown:
        raise ValueError(f"Unknown closed edge IDs: {sorted(unknown)}")
    adj={n["id"]:[] for n in data["nodes"]}
    for e in data["edges"]:
        if permitted(e, mode, closed):
            adj[e["from"]].append((e["to"],e["cost_ms"],e["id"]))
            adj[e["to"]].append((e["from"],e["cost_ms"],e["id"]))
    return adj


def reference_route(data, start, goal, mode="standard", closed=()):
    """Independent Python test oracle. No search-effort or timing comparisons."""
    adj=adjacency(data,mode,closed)
    if start not in adj or goal not in adj:
        raise ValueError("Start/goal must exist")
    heap=[(0,start)];best={start:0};previous={}
    while heap:
        cost,u=heapq.heappop(heap)
        if cost!=best[u]: continue
        if u==goal:
            nodes=[u];edges=[]
            while u!=start:
                u,eid=previous[u];nodes.append(u);edges.append(eid)
            return {"success":True,"cost_ms":cost,"nodes":nodes[::-1],"edges":edges[::-1]}
        for v,w,eid in adj[u]:
            new=cost+w
            if new<best.get(v,math.inf):
                best[v]=new;previous[v]=(u,eid);heapq.heappush(heap,(new,v))
    return {"success":False,"cost_ms":None,"nodes":[],"edges":[]}


def orientation(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def segments_cross(a,b,c,d):
    """Intersection includes touching and collinear overlap, with a small tolerance."""
    def on_segment(p,q,r):
        return abs(orientation(p,q,r))<1e-8 and min(p[0],q[0])-1e-8<=r[0]<=max(p[0],q[0])+1e-8 and min(p[1],q[1])-1e-8<=r[1]<=max(p[1],q[1])+1e-8
    proper=orientation(a,b,c)*orientation(a,b,d)<-1e-8 and orientation(c,d,a)*orientation(c,d,b)<-1e-8
    return proper or any([on_segment(a,b,c),on_segment(a,b,d),on_segment(c,d,a),on_segment(c,d,b)])


def segment_inside_rectangle(a,b,box):
    # Liang-Barsky clipping against a slightly shrunken rectangle: boundary touch is allowed.
    x0,y0,x1,y1=box; eps=1e-7;x0+=eps;y0+=eps;x1-=eps;y1-=eps
    dx,dy=b[0]-a[0],b[1]-a[1];lo,hi=0.0,1.0
    for p,q in [(-dx,a[0]-x0),(dx,x1-a[0]),(-dy,a[1]-y0),(dy,y1-a[1])]:
        if abs(p)<1e-12:
            if q<0:return False
        elif p<0:lo=max(lo,q/p)
        else:hi=min(hi,q/p)
        if lo>hi:return False
    return hi-lo>1e-8


def validate(data):
    errors=[]; nodes={n["id"]:n for n in data["nodes"]}; seen=set();pairs=set()
    def check(ok,msg):
        if not ok: errors.append(msg)
    check(len(nodes)==len(data["nodes"]),"Duplicate node IDs")
    check(len(nodes)==132,"Expected 132 nodes")
    check(len(data["buildings"])==12,"Expected 12 buildings")
    edge_by={e["id"]:e for e in data["edges"]}
    for e in data["edges"]:
        check(e["id"] not in seen,f"Duplicate edge ID {e['id']}");seen.add(e["id"])
        check(e["from"] in nodes and e["to"] in nodes,f"Unknown endpoint {e['id']}")
        if e["from"] not in nodes or e["to"] not in nodes:continue
        u,v=nodes[e["from"]],nodes[e["to"]];kind=e["type"];pair=tuple(sorted([u["id"],v["id"]]))
        check(pair not in pairs,f"Unexpected duplicate endpoint pair {e['id']}");pairs.add(pair)
        check(u["id"]!=v["id"],f"Self-loop {e['id']}")
        check(isinstance(e["cost_ms"],int) and e["cost_ms"]>0,f"Invalid cost {e['id']}")
        check(e["geometry_m"]==[[u["x_m"],u["y_m"],u["z_m"]],[v["x_m"],v["y_m"],v["z_m"]]],f"Geometry endpoints disagree {e['id']}")
        length=distance(xy(u),xy(v))
        check(abs(length-e["horizontal_length_m"])<1e-5,f"Incorrect length {e['id']}")
        check(e["cost_ms"]==seconds_to_ms(e["base_seconds"]+e["delay_seconds"]),f"Incorrect weight formula {e['id']}")
        check(e["cost_ms"]+1e-6>=length/2*1000,f"Heuristic edge bound violated {e['id']}")
        if kind=="corridor":check(u["building"]==v["building"] and u["floor"]==v["floor"]>0,f"Invalid corridor {e['id']}")
        elif kind in {"stairs","elevator"}:
            check(u["building"]==v["building"] and abs(u["floor"]-v["floor"])==1,f"Invalid floor transition {e['id']}")
            check(length==0,f"Vertical landings not aligned {e['id']}")
        elif kind=="outdoor":check(u["floor"]==v["floor"]==0,f"Outdoor edge has indoor endpoint {e['id']}")
        elif kind=="entrance":check(sorted([u["floor"],v["floor"]])==[0,1] and {u["kind"],v["kind"]}&{"EW","EE"},f"Invalid entrance {e['id']}")
        elif kind=="skybridge":check(u["floor"]==v["floor"]==2 and u["building"]!=v["building"],f"Invalid skybridge {e['id']}")
        else:check(False,f"Unknown edge type {kind}")
        if kind in {"outdoor","entrance","skybridge"}:
            for building in data["buildings"]:
                if kind=="skybridge" and building["id"] in {u["building"],v["building"]}:continue
                check(not segment_inside_rectangle(xy(u),xy(v),building["footprint_m"]),f"Path cuts through building: {e['id']} / {building['id']}")
        if u["z_m"]==v["z_m"]==0:
            for fence in data["barriers"]:
                check(not segments_cross(xy(u),xy(v),*fence["geometry_m"]),f"Path crosses fence: {e['id']}")
    # Every intersection of straight, coplanar walk segments must be represented.
    flat=[e for e in data["edges"] if e["type"] not in {"stairs","elevator"}]
    for e,f in itertools.combinations(flat,2):
        if {e["from"],e["to"]}&{f["from"],f["to"]}:continue
        a,b,c,d=[nodes[i] for i in [e["from"],e["to"],f["from"],f["to"]]]
        if len({n["z_m"] for n in [a,b,c,d]})==1:
            check(not segments_cross(xy(a),xy(b),xy(c),xy(d)),f"Unmodelled same-level crossing: {e['id']} / {f['id']}")
    for mode in ["standard","avoid_stairs"]:
        adj=adjacency(data,mode); reached=set();todo=[next(iter(adj))]
        while todo:
            u=todo.pop()
            if u in reached:continue
            reached.add(u);todo.extend(v for v,_,_ in adj[u] if v not in reached)
        check(len(reached)==len(nodes),f"Baseline disconnected in {mode}")
        if mode=="avoid_stairs":
            check(all(edge_by[eid]["type"]!="stairs" for links in adj.values() for _,_,eid in links),"Stair edge escaped filter")
    # Exhaustive consistency checks across every node used as a possible goal.
    for goal in nodes.values():
        h={u["id"]:distance(xy(u),xy(goal))/2*1000 for u in nodes.values()}
        for e in data["edges"]:
            check(abs(h[e["from"]]-h[e["to"]])<=e["cost_ms"]+1e-6,f"Inconsistent heuristic {e['id']} goal {goal['id']}")
    return {"passed":not errors,"errors":errors,"node_count":len(nodes),"edge_count":len(data["edges"]),
            "checks":["IDs and endpoint integrity","positive integer costs and formula agreement","coordinate and geometry agreement",
                      "valid building and floor transitions","paths avoid unrelated building interiors","paths respect fences",
                      "no unmodelled same-elevation crossings","baseline connected in both modes","stair filter",
                      "heuristic consistency for all 132 goals"]}


def scenario_fixtures(data):
    fixtures=[];request=data["demo_request"]
    def case(name,start,goal,mode="standard",closed=()):
        result=reference_route(data,start,goal,mode,closed)
        fixtures.append({"name":name,"start":start,"goal":goal,"mode":mode,"closed_edge_ids":list(closed),"expected":result})
    for mode in ["standard","avoid_stairs"]:
        case(f"Cross-campus journey / {mode}",request["start"],request["goal"],mode)
    case("Start equals goal","LIB_D2","LIB_D2")
    lift=next(e["id"] for e in data["edges"] if e["type"]=="elevator" and e["from"].startswith("ENG_"))
    case("Engineering lift closed / stairs allowed","O01","ENG_D2","standard",[lift])
    case("Engineering lift closed / avoid stairs","O01","ENG_D2","avoid_stairs",[lift])
    lifts=[e["id"] for e in data["edges"] if e["type"]=="elevator"]
    case("All lifts closed / avoid stairs","O01","ENG_D2","avoid_stairs",lifts)
    if data["layout"]=="barrier":
        gate=next(e["id"] for e in data["edges"] if {e["from"],e["to"]}=={"O21","O22"})
        case("Only district gateway closed","O01","ENG_D2","standard",[gate])
    return {"purpose":"Reference correctness fixtures, not algorithm comparison results",
            "oracle":"Independent Python Dijkstra implementation using integer millisecond weights", "cases":fixtures}


def detour_example(data):
    request=data['demo_request'];baseline=reference_route(data,request['start'],request['goal'])
    by={e['id']:e for e in data['edges']}
    for eid in baseline['edges']:
        if by[eid]['type']!='outdoor':continue
        alternative=reference_route(data,request['start'],request['goal'],closed=[eid])
        if alternative['success'] and alternative['cost_ms']>baseline['cost_ms']:
            return {'blocked_edge_id':eid,'baseline_cost_ms':baseline['cost_ms'],'alternative':alternative,
                    'interpretation':'A valid alternative survives this walkway closure, at a higher optimal cost.'}
    raise ValueError('No example of a surviving, more expensive detour for this seed/layout')


def draw_overview(data,output):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    nodes={n["id"]:n for n in data["nodes"]}
    fig,ax=plt.subplots(figsize=(15,10));fig.patch.set_facecolor(PAPER);ax.set_facecolor(PAPER)
    for e in data["edges"]:
        if e["type"] not in {"outdoor","entrance","skybridge"}:continue
        u,v=nodes[e["from"]],nodes[e["to"]];a,b=xy(u),xy(v);color=COLORS[e["type"]]
        if not e["open"]:
            # Grey/red dashed lines mark removed links; they are not traversable.
            ax.plot([a[0],b[0]],[a[1],b[1]],color="#D29C95",lw=1.1,
                    linestyle=(0,(3,5)),alpha=.65,zorder=1)
            continue
        ax.plot([a[0],b[0]],[a[1],b[1]],color=color,lw=2.2 if e["type"]=="outdoor" else 1.4,
                linestyle="--" if e["type"]=="skybridge" else "-",zorder=2)
        if e["type"] in {"outdoor","skybridge"}:
            mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2
            ax.text(mx,my,f"{e['cost_ms']/1000:g}",ha="center",va="center",fontsize=8,color=color,
                    bbox=dict(facecolor=PAPER,edgecolor="none",pad=1.2),zorder=6)
    for b in data["buildings"]:
        x0,y0,x1,y1=b["footprint_m"];cx,cy=b["center_m"]
        ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,facecolor="#E5EFED",edgecolor="#94AEAE",lw=1,zorder=1))
        name=b["name"].replace(" ","\n")
        ax.text(cx,cy,f"{b['id']}\n{name}",ha="center",va="center",fontsize=8.5,color=INK,fontweight="bold",zorder=4)
        for suffix in ["EW","EE"]:
            n=nodes[f"{b['id']}_{suffix}"]
            ax.scatter(*xy(n),s=24,c=PAPER,edgecolors=COLORS["entrance"],zorder=5)
    for n in data["nodes"]:
        if n["floor"]!=0:continue
        ax.scatter(*xy(n),s=40,c=INK,zorder=5)
        ax.annotate(n["id"],xy(n),xytext=(4,6),textcoords="offset points",fontsize=8,color=INK,zorder=7)
    for b in data["barriers"]:
        a,c=b["geometry_m"];ax.plot([a[0],c[0]],[a[1],c[1]],color="#B65737",lw=4,zorder=3)
    ymax=data["extent_m"][3];xmax=data["extent_m"][2]
    ax.text((data["grid_x_m"][2]+data["grid_x_m"][3])/2,ymax*.5,"CENTRAL\nPLAZA" if not data["barriers"] else "FENCE",ha="center",va="center",fontsize=10,color="#8B6D5C" if data["barriers"] else "#869B9C",rotation=90 if data["barriers"] else 0)
    ax.set(xlim=(-28,xmax+28),ylim=(-28,ymax+28));ax.set_aspect("equal");ax.axis("off")
    fig.suptitle(f"Cedar Campus / {data['layout_name']}",x=.055,y=.97,ha="left",fontsize=23,fontweight="bold",color=INK)
    profile = data.get("environment_profile", {})
    active_count = sum(edge["open"] for edge in data["edges"])
    subtitle = (f"Fictional model  |  12 buildings  |  132 nodes  |  {active_count} active links"
                f" (of {len(data['edges'])})  |  seed {data['seed']}"
                f"  |  topology: {profile.get('topology', 'original')}")
    fig.text(.055,.925,subtitle,fontsize=10,color="#56717C")
    handles=[Line2D([0],[0],color=COLORS['outdoor'],lw=2,label='Usable outdoor path'),Line2D([0],[0],color=COLORS['entrance'],lw=2,label='Usable entrance')]
    if any(not e['open'] for e in data['edges']):
        handles.append(Line2D([0],[0],color='#D29C95',lw=1.3,ls='--',label='Closed link (not traversable)'))
    if data['layout']=='indoor':handles.append(Line2D([0],[0],color=COLORS['skybridge'],lw=2,ls='--',label='Floor 2 bridge'))
    if data['barriers']:handles.append(Line2D([0],[0],color='#B65737',lw=3,label='Fence'))
    fig.legend(handles=handles,loc='lower left',bbox_to_anchor=(.05,.047),ncol=4,frameon=False,fontsize=10)
    fig.text(.055,.025,"Labels on paths are simulated seconds. Overview omits interior nodes and entrance weights; see the complete weighted graph.",fontsize=10,color="#56717C")
    ax.plot([15,115],[-16,-16],color=INK,lw=3);ax.text(65,-23,'100 model metres',ha='center',fontsize=8,color=INK)
    fig.subplots_adjust(left=.04,right=.975,bottom=.12,top=.875)
    fig.savefig(output.with_suffix('.png'),dpi=170,facecolor=PAPER)
    fig.savefig(output.with_suffix('.svg'),facecolor=PAPER)
    plt.close(fig)


def draw_full_graph(data,output):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    nodes={n['id']:n for n in data['nodes']}
    fig,ax=plt.subplots(figsize=(26,16.5));fig.patch.set_facecolor(PAPER);ax.set_facecolor(PAPER)
    for b in data['buildings']:
        x,y=b['col']*360,b['row']*360
        ax.add_patch(Rectangle((x+38,y+28),284,294,fc='#EEF3F0',ec='#DFE8E3',lw=.8,zorder=0))
        ax.text(x+180,y+329,f"{b['id']}  {b['name']}",ha='center',fontsize=8.7,fontweight='bold',color=INK)
    for e in data['edges']:
        u,v=nodes[e['from']],nodes[e['to']]
        a=(u['schematic_x'],u['schematic_y']);b=(v['schematic_x'],v['schematic_y']);kind=e['type']
        ax.plot([a[0],b[0]],[a[1],b[1]],color=COLORS[kind],lw=1.2 if kind!='outdoor' else 1.8,
                ls='--' if kind=='stairs' else '-.',zorder=1) if kind in {'stairs','skybridge'} else ax.plot([a[0],b[0]],[a[1],b[1]],color=COLORS[kind],lw=1.2 if kind!='outdoor' else 1.8,zorder=1)
        mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2
        # Keep short vertical-edge costs clear of their node labels.
        if kind in {'stairs','elevator'}:mx+=-24 if kind=='stairs' else 24
        if kind=='corridor' and u['kind']=='J2':mx+=25
        ax.text(mx,my,f"{e['cost_ms']/1000:g}",ha='center',va='center',fontsize=7.8,color=COLORS[kind],bbox=dict(fc=PAPER,ec='none',pad=.5),zorder=4)
    for n in data['nodes']:
        x,y=n['schematic_x'],n['schematic_y'];outside=n['floor']==0
        fill=INK if outside else ('#D9F0EA' if n['floor']==2 else 'white')
        ax.scatter(x,y,s=27 if outside else 20,c=fill,edgecolors=INK,lw=.7,zorder=5)
        label=n['id'] if outside else n['kind']
        dx,dy=(0,12) if outside else (0,-14)
        if n['kind']=='D2':dx,dy=25,0
        ax.text(x+dx,y+dy,label,ha='left' if dx else 'center',va='center',fontsize=7.4,fontweight='bold',color=INK,zorder=6)
        if n['id'] in data['demo_request'].values():
            ax.scatter(x,y,s=105,facecolors='none',edgecolors='#BA3C43' if n['id']==data['demo_request']['goal'] else '#267A4A',lw=2,zorder=6)
    ax.set(xlim=(-50,1850),ylim=(-45,1125));ax.set_aspect('equal');ax.axis('off')
    fig.suptitle(f"Complete weighted graph / {data['layout_name']}",x=.035,y=.977,ha='left',fontsize=23,fontweight='bold',color=INK)
    fig.text(.035,.944,f"132 nodes, {len(data['edges'])} edges. Every edge label is seconds. Building prefix + local label gives the full node ID (e.g. ENG_S2).",fontsize=12,color='#56717C')
    fig.text(.035,.923,'Example request: green ring = RS_D2 (start); red ring = ENG_D2 (goal).',fontsize=10,color='#56717C')
    handles=[Line2D([0],[0],color=COLORS[k],ls='--' if k=='stairs' else '-.' if k=='skybridge' else '-',lw=2,label=k.title()) for k in ['outdoor','entrance','corridor','stairs','elevator']+(['skybridge'] if data['layout']=='indoor' else [])]
    fig.legend(handles=handles,loc='lower left',bbox_to_anchor=(.032,.025),ncol=6,frameon=False,fontsize=10)
    fig.text(.035,.009,"Schematic positions only. Crossings without a node are not junctions. Ground-floor labels: EW, EE, J1, S1, L1. Floor 2: S2, L2, J2, D2.",fontsize=10,color='#56717C')
    fig.subplots_adjust(left=.02,right=.985,bottom=.068,top=.92)
    fig.savefig(output.with_suffix('.png'),dpi=170,facecolor=PAPER)
    fig.savefig(output.with_suffix('.svg'),facecolor=PAPER)
    plt.close(fig)


def draw_building(data,code,output):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    nodes={n['id']:n for n in data['nodes'] if n['building']==code}
    building=next(b for b in data['buildings'] if b['id']==code)
    coords={'EW':(0,0),'EE':(6,0),'J1':(3,0),'S1':(1.4,1.4),'L1':(4.6,1.4),'S2':(1.4,4),'L2':(4.6,4),'J2':(3,5.4),'D2':(3,7)}
    fig,ax=plt.subplots(figsize=(11,10));fig.patch.set_facecolor(PAPER);ax.set_facecolor(PAPER)
    ax.add_patch(Rectangle((-.7,-.7),7.4,2.8,fc='#EAF0F0',ec='none'))
    ax.add_patch(Rectangle((-.7,3.35),7.4,4.3,fc='#E7F2EC',ec='none'))
    ax.text(-.5,1.85,'GROUND FLOOR',fontsize=10,color='#56717C',fontweight='bold')
    ax.text(-.5,7.35,'FLOOR 2',fontsize=10,color='#56717C',fontweight='bold')
    for e in data['edges']:
        if e['from'] not in nodes or e['to'] not in nodes:continue
        a=coords[nodes[e['from']]['kind']];b=coords[nodes[e['to']]['kind']];kind=e['type']
        ax.plot([a[0],b[0]],[a[1],b[1]],color=COLORS[kind],ls='--' if kind=='stairs' else '-',lw=3,zorder=1)
        mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2
        label=f"{e['cost_ms']/1000:g} s"+(f"\n{kind}" if kind in {'stairs','elevator'} else '')
        if kind=='stairs':mx-=.52
        if kind=='elevator':mx+=.52
        if nodes[e['from']]['kind']=='J2':mx+=.6
        ax.text(mx,my,label,ha='center',va='center',fontsize=12,color=COLORS[kind],bbox=dict(fc=PAPER,ec='none',pad=2),zorder=4)
    for n in nodes.values():
        x,y=coords[n['kind']];ax.scatter(x,y,s=105,c='white',edgecolors=INK,lw=2,zorder=5)
        ax.annotate(n['id'],(x,y),xytext=(0,-21),textcoords='offset points',ha='center',fontsize=12,fontweight='bold',color=INK)
    ax.set(xlim=(-1,7),ylim=(-1,8));ax.set_aspect('equal');ax.axis('off')
    fig.suptitle(f"Building detail / {building['name']}",x=.07,y=.97,ha='left',fontsize=23,color=INK,fontweight='bold')
    fig.text(.07,.923,'Same stored nodes and weights as the full graph. All connections are bidirectional.',fontsize=11,color='#56717C')
    fig.text(.07,.045,'Avoid-Stairs excludes only S1-S2. Corridors to both landings remain available.\nElevator cost includes the fixed wait for this generated scenario.',fontsize=11,color='#56717C')
    fig.subplots_adjust(top=.89,bottom=.10)
    fig.savefig(output.with_suffix('.png'),dpi=160,facecolor=PAPER)
    fig.savefig(output.with_suffix('.svg'),facecolor=PAPER)
    plt.close(fig)


def export_csv(data,folder):
    keys=['id','name','building','floor','kind','x_m','y_m','z_m','schematic_x','schematic_y']
    with (folder/'nodes.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,keys);w.writeheader();w.writerows(data['nodes'])
    keys=['id','from','to','type','cost_ms','base_seconds','delay_seconds','horizontal_length_m','open']
    with (folder/'edges.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,keys,extrasaction='ignore');w.writeheader();w.writerows(data['edges'])


def run_self_checks():
    # Meaningful positive and negative checks of the generator's contracts.
    passed=[]
    for seed in [7,42,3720]:
        matched={}
        for layout in LAYOUTS:
            d=make_campus(seed,layout);r=validate(d)
            assert r['passed'],(seed,layout,r['errors'])
            assert d==make_campus(seed,layout),'Seed is not reproducible'
            fixtures=scenario_fixtures(d)['cases']
            detour_example(d)
            assert fixtures[0]['expected']['success'] and fixtures[1]['expected']['success']
            assert fixtures[1]['expected']['cost_ms']>=fixtures[0]['expected']['cost_ms']
            assert fixtures[2]['expected']['cost_ms']==0
            assert fixtures[3]['expected']['success']
            assert fixtures[4]['expected']['success']==(layout=='indoor')
            assert not fixtures[5]['expected']['success']
            if layout=='barrier':assert not fixtures[6]['expected']['success']
            for case in fixtures:
                result=case['expected'];by={e['id']:e for e in d['edges']}
                if result['success']:
                    assert sum(by[i]['cost_ms'] for i in result['edges'])==result['cost_ms']
                    assert all(permitted(by[i],case['mode'],case['closed_edge_ids']) for i in result['edges'])
            passed.append(f'seed {seed}: {layout}')
            if not matched:matched={e['id']:e for e in d['edges']}
            else:
                assert all(e==matched[e['id']] for e in d['edges'] if e['id'] in matched),'Shared edge costs changed across layouts'
    # New structural profiles must remain reproducible and connected under both
    # routing modes, and must actually change the usable graph connectivity.
    for seed in [7, 42, 3720]:
        for layout in LAYOUTS:
            original = make_campus(seed, layout)
            baseline_open = sum(e["open"] for e in original["edges"] if e["type"] == "outdoor")
            for profile in ["branching", "maze"]:
                changed = make_campus(seed, layout, "baseline", profile)
                assert changed == make_campus(seed, layout, "baseline", profile), "Challenge seed is not reproducible"
                report = validate(changed)
                assert report["passed"], (seed, layout, profile, report["errors"])
                changed_open = sum(e["open"] for e in changed["edges"] if e["type"] == "outdoor")
                assert changed_open < baseline_open, "Challenge profile failed to change outdoor topology"
                assert changed["environment_profile"]["outdoor_spanning_tree_edges"] == 23
                assert sum(e["open"] for e in changed["edges"] if e["type"] == "entrance") >= 12
    assert make_campus(7)!=make_campus(42),'Different seeds did not vary environment'
    revised=make_campus(3720,'open','varied','bottlenecks')
    revised_report=validate(revised)
    assert revised_report['passed'],revised_report['errors']
    assert any(not edge['open'] for edge in revised['edges']),'Topology profile did not close selected crossings'
    assert any(edge['delay_seconds']>0 for edge in revised['edges'] if edge['type']=='outdoor'),'Cost profile did not vary outdoor delays'
    assert make_campus(3720,'open')==make_campus(3720,'open','baseline','original'),'Baseline defaults changed'
    broken=make_campus();broken['edges'][0]['cost_ms']=0
    assert not validate(broken)['passed'],'Validator failed to reject an invalid weight'
    broken=make_campus();e=next(e for e in broken['edges'] if e['type']=='corridor');e['type']='elevator'
    assert not validate(broken)['passed'],'Validator failed to reject a wrong floor transition'
    broken=make_campus(layout='barrier')
    forbidden=next(e for e in make_campus()['edges'] if {e['from'],e['to']}=={'O09','O10'})
    broken['edges'].append(forbidden)
    assert not validate(broken)['passed'],'Validator failed to reject a fence crossing'
    return {'passed':True,'tested_configurations':passed,'negative_cases':['zero edge weight','invalid elevator transition','path crossing a fence'],
            'fixtures_checked':['route edge sums','restriction compliance','start equals goal','lift closure and bridge alternative','all lifts closed','only gateway closed'],
            'scope':'Generator correctness only. Java algorithm checks are in the separate Java self-test and Python oracle audit.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed',type=int,default=3720)
    parser.add_argument('--layout',choices=['all',*LAYOUTS],default='all')
    parser.add_argument('--output',type=Path,default=Path('generated'))
    parser.add_argument('--cost-profile',choices=['baseline','varied'],default='baseline')
    parser.add_argument('--topology-profile',choices=['original','bottlenecks','branching','maze'],default='original')
    parser.add_argument('--no-plots',action='store_true')
    parser.add_argument('--self-test',action='store_true')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    if args.self_test:
        result=run_self_checks();write_json(args.output/'self_checks.json',result)
        print('Generator self-checks passed: 12 baseline configurations, 24 structural-profile configurations, and negative tests.')
    summaries=[]
    for layout in LAYOUTS if args.layout=='all' else [args.layout]:
        d=make_campus(args.seed,layout,args.cost_profile,args.topology_profile);report=validate(d)
        if not report['passed']:raise ValueError(report['errors'])
        folder=args.output/layout;folder.mkdir(parents=True,exist_ok=True)
        write_json(folder/'campus.json',d);export_csv(d,folder)
        write_json(folder/'validation.json',report)
        fixtures=scenario_fixtures(d);write_json(folder/'reference_cases.json',fixtures)
        try:
            detour = detour_example(d)
        except ValueError:
            # A sparse maze may contain true cut edges. No surviving detour is
            # itself a valid challenge case, rather than generator failure.
            detour = {"blocked_edge_id": None, "status": "no_surviving_detour_for_demo_request",
                      "interpretation": "This sparse graph needs a different request or permits route failure under closures."}
        write_json(folder/'detour_example.json',detour)
        if not args.no_plots:
            draw_overview(d,folder/'campus_overview')
            draw_full_graph(d,folder/'weighted_graph')
            if layout=='open':draw_building(d,'ENG',folder/'engineering_detail')
        summaries.append({'layout':layout,'name':d['layout_name'],'nodes':len(d['nodes']),'edges':len(d['edges']),
                          'reference_standard_seconds':fixtures['cases'][0]['expected']['cost_ms']/1000,
                          'reference_avoid_stairs_seconds':fixtures['cases'][1]['expected']['cost_ms']/1000,
                          'validation_passed':report['passed']})
        print(f"{layout}: {len(d['nodes'])} nodes, {len(d['edges'])} edges. Validation passed.")
    write_json(args.output/'summary.json',{'seed':args.seed,'graphs':summaries})


if __name__=='__main__':main()
