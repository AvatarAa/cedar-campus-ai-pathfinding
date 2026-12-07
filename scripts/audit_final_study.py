"""Independently audit every Java row, aggregate paired effects and select a demo."""
import csv, hashlib, json, math, statistics
from collections import defaultdict
from pathlib import Path
from generate_final_campus import ROOT, DATA, dijkstra, adjacency

RESULTS=ROOT/'final-results'
EVIDENCE=ROOT/'final_evidence'

def read(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

def output(path,rows):
    with Path(path).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def audit():
    rows=read(RESULTS/'search_results.csv'); assert len(rows)==48000
    graphs={}; oracle={}; grouped=defaultdict(dict); optimal=0
    for r in rows:
        directory=r['graph_dir'].replace('\\','/'); mode=r['mode']
        if directory not in graphs:
            data=json.loads((ROOT/directory/'campus.json').read_text(encoding='utf-8'))
            node_map={n['id']:n for n in data['nodes']}; edge_map={e['id']:e for e in data['edges']}
            csv_nodes=read(ROOT/directory/'nodes.csv'); csv_edges=read(ROOT/directory/'edges.csv')
            assert len(csv_nodes)==len(node_map) and len(csv_edges)==len(edge_map)
            assert {n['id'] for n in csv_nodes}==set(node_map) and {e['id'] for e in csv_edges}==set(edge_map)
            for n in csv_nodes:
                assert all(float(n[k])==float(node_map[n['id']][k]) for k in ('x_m','y_m','z_m','floor'))
            for e in csv_edges:
                reference=edge_map[e['id']]
                assert all(e[k]==reference[k] for k in ('from','to','type'))
                assert int(e['cost_ms'])==reference['cost_ms'] and (e['open'].lower()=='true')==reference['open']
            graphs[directory]=(data,{n['id']:n for n in data['nodes']},{e['id']:e for e in data['edges']})
        data,nodes,edges=graphs[directory]
        assert int(r['graph_size'])==len(nodes)
        key=(directory,mode,r['start'])
        if key not in oracle: oracle[key]=dijkstra(adjacency(data,mode),r['start'])
        best=oracle[key].get(r['goal'])
        assert r['success']=='true' and best is not None
        path=r['path_nodes'].split(';'); hops=r['path_edges'].split(';'); expanded=r['expanded_node_ids'].split(';')
        assert path[0]==r['start'] and path[-1]==r['goal'] and len(hops)==len(path)-1
        assert len(expanded)==len(set(expanded))==int(r['nodes_expanded'])<=len(nodes)
        assert expanded[0]==r['start'] and expanded[-1]==r['goal'] and set(path)<=set(expanded)<=nodes.keys()
        total=0
        for u,v,eid in zip(path,path[1:],hops):
            e=edges[eid]
            assert {u,v}=={e['from'],e['to']} and e['open']
            assert not (mode=='AVOID_STAIRS' and e['type']=='stairs')
            total+=e['cost_ms']
        assert total==int(r['path_cost_ms']) and int(r['median_runtime_ns'])>0
        if r['algorithm'] in ('UCS','ASTAR'):
            optimal+=1; assert total==best
        else: assert total>=best
        group=(directory,mode,r['request_id'])
        assert r['algorithm'] not in grouped[group]
        grouped[group][r['algorithm']]=r
    paired=[]
    for key,g in grouped.items():
        assert set(g)=={'UCS','GREEDY','ASTAR'}
        u,gr,a=(g[k] for k in ['UCS','GREEDY','ASTAR'])
        assert len({(r['start'],r['goal'],r['mode'],r['cohort'],r['closed_edges']) for r in g.values()})==1
        paired.append({k:u[k] for k in ['graph_size','graph_seed','topology','cost_profile','graph_dir','mode','request_id','cohort','start','goal']}|
            dict(ucs_cost_ms=int(u['path_cost_ms']),greedy_cost_ms=int(gr['path_cost_ms']),astar_cost_ms=int(a['path_cost_ms']),
                 ucs_expanded=int(u['nodes_expanded']),greedy_expanded=int(gr['nodes_expanded']),astar_expanded=int(a['nodes_expanded']),
                 greedy_penalty_pct=100*(int(gr['path_cost_ms'])/int(u['path_cost_ms'])-1),
                 astar_savings_pct=100*(1-int(a['nodes_expanded'])/int(u['nodes_expanded']))))
    assert len(paired)==16000 and len(graphs)==80
    counts=defaultdict(int); request_sets=defaultdict(set); shared=defaultdict(set)
    for p in paired:
        counts[p['graph_dir']]+=1
        request_sets[(p['graph_size'],p['graph_seed'],p['topology'],p['cost_profile'])].add((p['request_id'],p['start'],p['goal'],p['cohort'],p['mode']))
        if p['cohort']=='shared_core': shared[(p['graph_size'],p['graph_seed'])].add((p['request_id'],p['start'],p['goal'],p['mode']))
    assert set(counts.values())=={200}
    for size,seed,_,_ in request_sets:
        reference=request_sets[(size,seed,'looped','baseline')]
        assert all(request_sets[(size,seed,t,c)]==reference for t in ('looped','bottleneck') for c in ('baseline','varied'))
    for size,seed in shared: assert shared[(size,seed)]==shared[('132',seed)]
    output(RESULTS/'paired_requests.csv',paired)
    # Aggregate by graph seed first; retain graph instances as the replication unit.
    by=defaultdict(list)
    for r in rows:
        by[tuple(r[k] for k in ['graph_size','graph_seed','topology','cost_profile','mode','cohort','algorithm'])].append(r)
    instance=[]
    for key,rs in sorted(by.items()):
        instance.append(dict(zip(['graph_size','graph_seed','topology','cost_profile','mode','cohort','algorithm'],key))|
            dict(requests=len(rs),success_rate_pct=100*sum(r['success']=='true' for r in rs)/len(rs),
                 mean_cost_seconds=statistics.mean(int(r['path_cost_ms'])/1000 for r in rs),
                 mean_expanded=statistics.mean(int(r['nodes_expanded']) for r in rs),
                 median_runtime_ms=statistics.median(int(r['median_runtime_ns'])/1e6 for r in rs)))
    output(RESULTS/'instance_summary.csv',instance)
    groups=defaultdict(list)
    for p in paired: groups[(p['graph_size'],p['topology'],p['cost_profile'],p['cohort'])].append(p)
    effects=[]
    for key,rs in sorted(groups.items()):
        effects.append(dict(zip(['graph_size','topology','cost_profile','cohort'],key))|
            dict(requests=len(rs),greedy_suboptimal_pct=100*sum(p['greedy_cost_ms']>p['ucs_cost_ms'] for p in rs)/len(rs),
                 mean_greedy_penalty_pct=statistics.mean(p['greedy_penalty_pct'] for p in rs),
                 median_astar_savings_pct=statistics.median(p['astar_savings_pct'] for p in rs),
                 astar_fewer_pct=100*sum(p['astar_expanded']<p['ucs_expanded'] for p in rs)/len(rs)))
    output(RESULTS/'condition_effects.csv',effects)
    # Selected example: median positive Greedy penalty among matching 270-node
    # default-graph whole-campus requests where A* saves and Greedy explores less than UCS.
    candidates=[p for p in paired if p['graph_size']=='270' and p['graph_seed']=='3720' and p['topology']=='looped'
                and p['cost_profile']=='varied' and p['mode']=='STANDARD' and p['cohort']=='whole_campus'
                and p['greedy_penalty_pct']>0 and p['astar_savings_pct']>0 and p['greedy_expanded']<p['ucs_expanded']]
    assert candidates,'No suitable demonstration; inspect study before changing selection criteria'
    candidates.sort(key=lambda p:(p['greedy_penalty_pct'],int(p['request_id'])))
    selected=candidates[len(candidates)//2]
    selected['selection_rule']='Median positive Greedy penalty among default-graph whole-campus requests with A* savings and fewer Greedy expansions than UCS'
    selected['eligible_candidates']=len(candidates)
    (RESULTS/'demo_selection.json').write_text(json.dumps(selected,indent=2)+'\n',encoding='utf-8')
    selected_rows=[r for r in rows if r['graph_dir']==selected['graph_dir'] and r['request_id']==selected['request_id'] and r['mode']=='STANDARD']
    assert len(selected_rows)==3
    output(RESULTS/'demo_results.csv',selected_rows)
    directory=selected['graph_dir'].replace('\\','/')
    (DATA/'demo.properties').write_text(f'graph={directory}\nstart={selected["start"]}\ngoal={selected["goal"]}\nmode=STANDARD\n',encoding='utf-8')
    structure=[]
    for directory,(data,_,_) in sorted(graphs.items()):
        report=json.loads((ROOT/directory/'validation.json').read_text(encoding='utf-8'))
        structure.append(dict(directory=directory,**data['final_configuration'])|
            {k:report[k] for k in ['active_edges','closed_edges','degree_one_nodes','extension_dead_ends','cycle_rank','bridges','articulation_points','reachable_standard','reachable_avoid_stairs']})
    # Nested lists in configuration are serialized for a flat CSV.
    for s in structure:
        s['extra_gateways']=json.dumps(s['extra_gateways'])
    output(RESULTS/'structural_statistics.csv',structure)
    # Establish that the preserved actual baseline dataset is the same 132-node control.
    for name in ('nodes.csv','edges.csv'):
        assert read(ROOT/'generated/open'/name)==read(DATA/'n132/seed-3720/looped-baseline'/name)
    preserved=[]
    snapshot=EVIDENCE/'baseline_snapshot'
    for p in (snapshot/'cedar').glob('*.java'):
        if p.name in ('Main.java','DemoLauncher.java'): continue
        assert p.read_bytes()==(ROOT/'src/main/java/cedar'/p.name).read_bytes()
        preserved.append(p.name)
    assert (snapshot/'generate_campus.py').read_bytes()==(ROOT/'generate_campus.py').read_bytes()
    report=dict(rows_audited=len(rows),graphs_audited=len(graphs),matched_requests=len(paired),independent_optimality_checks=optimal,
        problems=0,successes=len(rows),preserved_java_files=preserved,original_generator_unchanged=True,original_132_baseline_matches=True)
    (RESULTS/'audit.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2)); print('Selected demo:',json.dumps(selected))

if __name__=='__main__': audit()
