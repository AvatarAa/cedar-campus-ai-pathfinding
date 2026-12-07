"""Extend the preserved 132-node Cedar core with an irregular pedestrian district.

Standard-library generation, validation and independent shortest-path oracle.
Crossing lines in drawings are schematic links, not implicit junctions.
"""
import copy, csv, hashlib, heapq, json, math, random, sys
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from generate_campus import make_campus, stable_rng, seconds_to_ms, export_csv

SIZES = (132, 200, 270, 400)
SEEDS = (7, 42, 101, 2026, 3720)
TOPOLOGIES = ('looped', 'bottleneck')
COSTS = ('baseline', 'varied')
DATA = ROOT/'final-datasets'

def folder(size, seed, topology, cost):
    return DATA/f'n{size}'/f'seed-{seed}'/f'{topology}-{cost}'

def make_graph(size=270, seed=3720, topology='looped', cost='varied'):
    if size < 132 or topology not in TOPOLOGIES or cost not in COSTS:
        raise ValueError('size must be >=132; topology looped/bottleneck; cost baseline/varied')
    data = make_campus(seed, 'open', cost, 'original' if topology=='looped' else 'maze')
    nodes = {n['id']:n for n in data['nodes']}
    core = list(nodes)
    extra = size-132
    maxx = max(n['x_m'] for n in nodes.values())
    centers = [(maxx+150,60), (maxx+320,320), (maxx+620,90), (maxx+780,440)]
    for i in range(extra):
        rng = stable_rng(seed, f'irregular-node-{i}')
        cx,cy = centers[i%4]
        for _ in range(1000):
            x,y = round(rng.gauss(cx,70),2), round(rng.gauss(cy,65),2)
            if all(math.hypot(x-n['x_m'], y-n['y_m'])>7 for n in nodes.values() if n['id'].startswith('X')): break
        else: raise ValueError('Could not place distinct irregular node')
        nid=f'X{i+1:03d}'
        n=dict(id=nid,name=f'Extension district {i%4+1} junction {i+1}',building=None,floor=0,
               kind='district_junction',x_m=x,y_m=y,z_m=0,schematic_x=x,schematic_y=y)
        nodes[nid]=n; data['nodes'].append(n)
    pairs={frozenset((e['from'],e['to'])) for e in data['edges']}
    def dist(a,b):
        return math.hypot(nodes[a]['x_m']-nodes[b]['x_m'],nodes[a]['y_m']-nodes[b]['y_m'])
    def add(a,b,opened=True,kind='outdoor'):
        key=frozenset((a,b))
        if key in pairs: return False
        pairs.add(key); a,b=sorted((a,b)); eid=f'extension:{a}:{b}'
        rng=stable_rng(seed,eid)
        delay=rng.choice([0,5,10,20])
        if cost=='varied': delay+=stable_rng(seed,'congestion:'+eid).choice([0,15,30,60,90])
        length=dist(a,b); base=length/1.4
        data['edges'].append(dict(id=eid,**{'from':a,'to':b},type=kind,cost_ms=seconds_to_ms(base+delay),
             base_seconds=round(base,6),delay_seconds=delay,horizontal_length_m=round(length,6),open=opened))
        return True
    extensions=[f'X{i+1:03d}' for i in range(extra)]
    leaves={n for i,n in enumerate(extensions) if i%11==10}
    # A nearest-prior tree gives connected, non-grid branching; reserved leaves
    # cannot become parents or receive later loops, retaining real dead ends.
    for i,n in enumerate(extensions):
        if i==0:
            parent=min((k for k in core if k.startswith('O')),key=lambda k:(dist(k,n),k))
        else:
            candidates=[k for k in extensions[:i] if k not in leaves]
            parent=min(candidates,key=lambda k:(dist(k,n),k))
        add(parent,n)
    candidates=sorted((dist(a,b),a,b) for i,a in enumerate(extensions) for b in extensions[i+1:]
                      if a not in leaves and b not in leaves and frozenset((a,b)) not in pairs)
    # Controlled extra links: same geometry and tree, different usable loops.
    targets=int(extra*(.45 if topology=='looped' else .08))
    degree=Counter(k for e in data['edges'] if e['open'] for k in (e['from'],e['to']))
    added=0
    for _,a,b in candidates:
        if added>=targets: break
        if degree[a]<6 and degree[b]<6 and add(a,b):
            degree[a]+=1; degree[b]+=1; added+=1
    gateways=[]
    if topology=='looped' and extra:
        # Three additional entrances; bottleneck retains the single bridge.
        for n in sorted((k for k in extensions if k not in leaves),key=lambda k:(nodes[k]['x_m'],k))[:4]:
            parent=min((k for k in core if k.startswith('O')),key=lambda k:(dist(k,n),k))
            if add(parent,n,kind='entrance'): gateways.append([parent,n])
            if len(gateways)==3: break
    # Store a few genuinely closed candidate links for restriction evidence.
    closed=0
    for _,a,b in candidates:
        if closed>=max(0,extra//25): break
        if add(a,b,opened=False): closed+=1
    data['nodes'].sort(key=lambda n:n['id']); data['edges'].sort(key=lambda e:e['id'])
    data['final_configuration']=dict(nodes=size,seed=seed,topology=topology,cost_profile=cost,
        original_core_nodes=132,extension_nodes=extra,extra_loops=added,extra_gateways=gateways,
        geometry='Seeded Gaussian district clusters; nearest-prior branching tree; reserved cul-de-sacs',
        crossing_rule='Abstract links: only shared node IDs are junctions. Schematic crossings do not connect.')
    return data

def adjacency(data, mode='STANDARD'):
    adj={n['id']:[] for n in data['nodes']}
    for e in data['edges']:
        if e['open'] and not (mode=='AVOID_STAIRS' and e['type']=='stairs'):
            adj[e['from']].append((e['to'],int(e['cost_ms']))); adj[e['to']].append((e['from'],int(e['cost_ms'])))
    return adj

def dijkstra(adj,start):
    best={start:0}; fringe=[(0,start)]
    while fringe:
        d,u=heapq.heappop(fringe)
        if best[u]!=d: continue
        for v,w in adj[u]:
            nd=d+w
            if nd<best.get(v,math.inf): best[v]=nd; heapq.heappush(fringe,(nd,v))
    return best

def validate(data, expected):
    nodes={n['id']:n for n in data['nodes']}; edges=data['edges']
    assert len(nodes)==len(data['nodes'])==expected
    assert len({e['id'] for e in edges})==len(edges)
    assert all(e['from'] in nodes and e['to'] in nodes and e['from']!=e['to'] and e['cost_ms']>0 for e in edges)
    # For every goal t, |h(u,t)-h(v,t)| <= distance(u,v)/2 <= edge cost.
    # This is a sufficient all-goal consistency proof, including stored closed links.
    min_slack=math.inf
    for e in edges:
        a,b=nodes[e['from']],nodes[e['to']]
        lower=1000*math.hypot(a['x_m']-b['x_m'],a['y_m']-b['y_m'])/2
        min_slack=min(min_slack,e['cost_ms']-lower)
        assert e['cost_ms']+1e-7>=lower
        if e['type'] in ('stairs','elevator'): assert a['z_m']!=b['z_m']
    adj=adjacency(data); nostairs=adjacency(data,'AVOID_STAIRS')
    assert len(dijkstra(adj,'O06'))==len(dijkstra(nostairs,'O06'))==expected
    # Exhaustive all-pairs admissibility check against independent Dijkstra.
    admissible=0
    for source in sorted(nodes):
        costs=dijkstra(adj,source)
        for goal in nodes:
            h=1000*math.hypot(nodes[source]['x_m']-nodes[goal]['x_m'],nodes[source]['y_m']-nodes[goal]['y_m'])/2
            assert h<=costs[goal]+1e-7
            admissible+=1
    # Tarjan bridges and articulation nodes on the actual usable graph.
    seen={}; low={}; bridges=[]; arts=set(); clock=0
    def dfs(u,parent=None):
        nonlocal clock
        clock+=1; seen[u]=low[u]=clock; children=0
        for v,_ in adj[u]:
            if v==parent: continue
            if v in seen: low[u]=min(low[u],seen[v]); continue
            children+=1; dfs(v,u); low[u]=min(low[u],low[v])
            if low[v]>seen[u]: bridges.append([u,v])
            if parent is not None and low[v]>=seen[u]: arts.add(u)
        if parent is None and children>1: arts.add(u)
    dfs('O06')
    return dict(passed=True,nodes=expected,stored_edges=len(edges),active_edges=sum(e['open'] for e in edges),
        closed_edges=sum(not e['open'] for e in edges),reachable_standard=expected,reachable_avoid_stairs=expected,
        degree_one_nodes=sum(len(v)==1 for v in adj.values()),extension_dead_ends=sum(k.startswith('X') and len(v)==1 for k,v in adj.items()),
        cycle_rank=sum(e['open'] for e in edges)-expected+1,bridges=len(bridges),articulation_points=len(arts),
        min_cost_ms=min(e['cost_ms'] for e in edges),max_cost_ms=max(e['cost_ms'] for e in edges),
        min_heuristic_edge_slack_ms=min_slack,all_pairs_admissibility_checks=admissible,
        heuristic_consistency='Proved for all goals by edge geometric lower bound and triangle inequality',
        bridges_list=bridges,articulation_ids=sorted(arts))

def requests(size,seed):
    ids=sorted(n['id'] for n in make_graph(size,seed)['nodes'])
    core=[k for k in ids if not k.startswith('X')]
    rng=stable_rng(seed,'final-requests-v1'); chosen=set(); out=[]
    for cohort,pool in [('shared_core',core),('whole_campus',ids)]:
        while sum(r['cohort']==cohort for r in out)<50:
            a,b=rng.sample(pool,2)
            if (a,b) in chosen: continue
            if cohort=='whole_campus' and size>132 and not (a.startswith('X') or b.startswith('X')): continue
            chosen.add((a,b)); out.append(dict(request_id=len(out),cohort=cohort,start=a,goal=b))
    return out

def generate_all():
    manifest=[]; tests=0; total_admissible=0
    for size in SIZES:
        for seed in SEEDS:
            req=requests(size,seed)
            for topology in TOPOLOGIES:
                for cost in COSTS:
                    graph=make_graph(size,seed,topology,cost)
                    assert graph==make_graph(size,seed,topology,cost); tests+=1
                    report=validate(graph,size); total_admissible+=report['all_pairs_admissibility_checks']
                    target=folder(size,seed,topology,cost); target.mkdir(parents=True,exist_ok=True)
                    export_csv(graph,target)
                    (target/'campus.json').write_text(json.dumps(graph,indent=2)+'\n',encoding='utf-8')
                    (target/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
                    with (target/'requests.csv').open('w',newline='',encoding='utf-8') as f:
                        w=csv.DictWriter(f,fieldnames=['request_id','cohort','start','goal']); w.writeheader(); w.writerows(req)
                    manifest.append(dict(size=size,seed=seed,topology=topology,cost_profile=cost,directory=target.relative_to(ROOT).as_posix()))
            print(f'Generated and validated n={size}, seed={seed}',flush=True)
    DATA.mkdir(exist_ok=True)
    with (DATA/'manifest.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(manifest[0])); w.writeheader(); w.writerows(manifest)
    result=dict(graph_instances=len(manifest),reproducibility_checks=tests,all_pairs_admissibility_checks=total_admissible,failures=0,
        sizes=SIZES,seeds=SEEDS,requests_per_graph=100,modes=['STANDARD','AVOID_STAIRS'])
    (DATA/'generation_summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result),flush=True)

if __name__=='__main__': generate_all()
