"""Draw final evidence from audited Java CSVs and generated graph records."""
import json, sys, statistics
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'presentation_evidence/tools/python_packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch
from audit_final_study import read, output, RESULTS, EVIDENCE

FIG=EVIDENCE/'figures'; FIG.mkdir(exist_ok=True)
COLORS={'UCS':'#2678b1','GREEDY':'#da8b25','ASTAR':'#10856c'}
NAMES={'UCS':'UCS','GREEDY':'Greedy','ASTAR':'A*'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})

def save(fig,name):
    fig.savefig(FIG/(name+'.png'),dpi=250,bbox_inches='tight',facecolor='white')
    fig.savefig(FIG/(name+'.svg'),bbox_inches='tight',facecolor='white'); plt.close(fig)

def interpolate(v, values):
    i=min(int(v//360),len(values)-2); fraction=(v-i*360)/360
    return values[i]+fraction*(values[i+1]-values[i])

def positions(data):
    # Separate the repeated building floors using original schematic coordinates;
    # these positions are for display only and never enter the heuristic.
    coords={}
    for n in data['nodes']:
        if n['id'].startswith('X'): coords[n['id']]=(n['x_m'],n['y_m'])
        else: coords[n['id']]=(interpolate(n['schematic_x'],data['grid_x_m']),interpolate(n['schematic_y'],data['grid_y_m']))
    return coords

def draw(ax,data,closed=False):
    pos=positions(data)
    ax.add_collection(LineCollection([[pos[e['from']],pos[e['to']]] for e in data['edges'] if e['open']],colors='#bcc7cd',linewidths=.8,zorder=1))
    if closed:
        ax.add_collection(LineCollection([[pos[e['from']],pos[e['to']]] for e in data['edges'] if not e['open']],colors='#ce5661',linestyles='dashed',linewidths=1,zorder=1))
    ax.scatter(*zip(*pos.values()),s=8,color='#dce3e7',edgecolor='#a0afb6',linewidths=.2,zorder=2)
    xs,ys=zip(*pos.values()); dx=max(xs)-min(xs); dy=max(ys)-min(ys)
    ax.set_xlim(min(xs)-.03*dx,max(xs)+.03*dx); ax.set_ylim(min(ys)-.08*dy,max(ys)+.08*dy)
    ax.set_aspect('equal'); ax.axis('off'); return pos

def campus_figures():
    selection=json.loads((RESULTS/'demo_selection.json').read_text(encoding='utf-8'))
    directory=ROOT/selection['graph_dir']
    data=json.loads((directory/'campus.json').read_text(encoding='utf-8'))
    report=json.loads((directory/'validation.json').read_text(encoding='utf-8'))
    fig,ax=plt.subplots(figsize=(15,6.7)); pos=draw(ax,data,True)
    for ids,color in [([k for k in pos if not k.startswith('X')],'#3979ad'),([k for k in pos if k.startswith('X')],'#159582')]:
        ax.scatter(*zip(*(pos[k] for k in ids)),s=17,c=color,zorder=3)
    for nid,marker,color in [(selection['start'],'s','#0a9957'),(selection['goal'],'*','#c9273e')]:
        ax.scatter(*pos[nid],s=170,c=color,marker=marker,edgecolors='white',zorder=6)
        ax.annotate(nid,pos[nid],xytext=(8,8),textcoords='offset points',fontsize=12,fontweight='bold',bbox={'facecolor':'white','edgecolor':'none','alpha':.9},zorder=7)
    fig.suptitle('Cedar Campus: 270 usable nodes, beyond the original grid',fontsize=21,fontweight='bold')
    fig.text(.5,.91,f"132 preserved core nodes + 138 irregular district nodes | {report['active_edges']} active edges | {report['degree_one_nodes']} dead ends | {report['bridges']} bridges",ha='center',fontsize=12)
    handles=[Line2D([],[],marker='o',color='#3979ad',ls='',label='Original core'),Line2D([],[],marker='o',color='#159582',ls='',label='Irregular extension'),Line2D([],[],color='#ce5661',ls='--',label='Stored closed link')]
    fig.legend(handles=handles,loc='lower center',ncol=3,frameon=False,bbox_to_anchor=(.5,.04))
    fig.text(.5,.01,'Seed 3720 · looped connectivity + varied costs · all 270 nodes reachable in STANDARD and AVOID_STAIRS · schematic view',ha='center',fontsize=10)
    fig.subplots_adjust(top=.85,bottom=.14); save(fig,'campus_270')
    rows={r['algorithm']:r for r in read(RESULTS/'demo_results.csv')}
    fig,axes=plt.subplots(1,3,figsize=(18,5.3))
    for ax,a in zip(axes,COLORS):
        pos=draw(ax,data); r=rows[a]; expanded=r['expanded_node_ids'].split(';'); hops=set(r['path_edges'].split(';'))
        ax.scatter(*zip(*(pos[k] for k in expanded)),s=14,c=list(range(1,len(expanded)+1)),cmap='YlOrBr',edgecolors='#b87a14',linewidths=.2,zorder=3)
        ax.add_collection(LineCollection([[pos[e['from']],pos[e['to']]] for e in data['edges'] if e['id'] in hops],colors='#7c2aaf',linewidths=2.7,zorder=4))
        for nid,marker,color in [(selection['start'],'s','#0a9957'),(selection['goal'],'*','#c9273e')]: ax.scatter(*pos[nid],s=130,c=color,marker=marker,edgecolors='white',zorder=6)
        ax.set_title(f"{NAMES[a]}\n{int(r['path_cost_ms'])/1000:.1f} s | {r['nodes_expanded']} expanded",fontsize=17,fontweight='bold',color=COLORS[a])
    fig.suptitle(f"Same 270-node graph · {selection['start']} → {selection['goal']} · STANDARD",fontsize=21,fontweight='bold',y=.99)
    fig.text(.5,.90,'Selected example from audited Java outputs; no extra closures; h scale 1.0',ha='center',fontsize=12)
    handles=[Line2D([],[],color='#7c2aaf',lw=3,label='Returned path'),Line2D([],[],marker='o',ls='',color='#dda235',label='Expanded: light → dark = earlier → later'),Line2D([],[],marker='s',ls='',color='#0a9957',label='Start'),Line2D([],[],marker='*',ls='',color='#c9273e',label='Goal')]
    fig.legend(handles=handles,loc='lower center',ncol=4,frameon=False,bbox_to_anchor=(.5,.015),fontsize=10)
    fig.subplots_adjust(top=.78,bottom=.13,wspace=.08); save(fig,'search_comparison')
    # Real structural contrast at the final size, same node coordinates.
    fig,axes=plt.subplots(1,2,figsize=(16,5.5))
    for ax,topology in zip(axes,['looped','bottleneck']):
        d=ROOT/f'final-datasets/n270/seed-3720/{topology}-varied'
        model=json.loads((d/'campus.json').read_text()); validation=json.loads((d/'validation.json').read_text())
        draw(ax,model,True)
        ax.set_title(f"{topology.title()}\n{validation['active_edges']} active edges · {validation['bridges']} bridges · {validation['degree_one_nodes']} dead ends",fontsize=14,fontweight='bold')
    fig.suptitle('Same 270 nodes and geometry; different usable connectivity',fontsize=20,fontweight='bold')
    fig.text(.5,.015,'Grey = open · dashed red = closed · node IDs are the only junctions (line crossings do not imply a connection)',ha='center',fontsize=11)
    fig.subplots_adjust(top=.79,bottom=.1,wspace=.08); save(fig,'topology_comparison')

def charts():
    rows=read(RESULTS/'search_results.csv'); paired=read(RESULTS/'paired_requests.csv')
    groups=defaultdict(list)
    for r in rows:
        if r['cohort']=='whole_campus': groups[(int(r['graph_size']),r['graph_seed'],r['topology'],r['cost_profile'],r['algorithm'])].append(r)
    conditions=[('looped','baseline'),('looped','varied'),('bottleneck','baseline'),('bottleneck','varied')]
    sizes=[132,200,270,400]
    for metric,name,title,ylabel in [('nodes_expanded','expansions_by_size','Search effort across graph sizes','Mean nodes expanded'),('median_runtime_ns','runtime_by_size','Measured execution time across graph sizes','Runtime (ms)'),('path_cost_ms','costs_by_size','Modeled route cost across graph sizes','Mean route cost (seconds)')]:
        fig,axes=plt.subplots(2,2,figsize=(12,8))
        for ax,(topology,cost) in zip(axes.flat,conditions):
            for algorithm,color in COLORS.items():
                means=[]; lower=[]; upper=[]
                for size in sizes:
                    seed_stats=[]
                    for seed in ('7','42','101','2026','3720'):
                        values=[int(r[metric]) for r in groups[(size,seed,topology,cost,algorithm)]]
                        stat=statistics.median(values)/1e6 if metric=='median_runtime_ns' else statistics.mean(values)/(1000 if metric=='path_cost_ms' else 1)
                        seed_stats.append(stat)
                    m=statistics.mean(seed_stats); means.append(m); lower.append(m-min(seed_stats)); upper.append(max(seed_stats)-m)
                ax.errorbar(sizes,means,yerr=[lower,upper],label=NAMES[algorithm],color=color,marker='o',capsize=3,ls='--' if algorithm=='ASTAR' else '-',alpha=.85)
            ax.set_title(f'{topology.title()} / {cost} costs',fontweight='bold'); ax.set_xticks(sizes); ax.set_xlabel('Nodes'); ax.set_ylabel(ylabel); ax.set_ylim(bottom=0); ax.grid(alpha=.2)
        handles,labels=axes.flat[0].get_legend_handles_labels()
        fig.legend(handles,labels,loc='lower center',ncol=3,frameon=False,bbox_to_anchor=(.5,.025))
        fig.suptitle(title,fontsize=20,fontweight='bold')
        fig.text(.5,.005,'Whole-campus cohort · both modes · 5 graph-seed summaries; error bars show min–max, not confidence intervals',ha='center',fontsize=10)
        fig.tight_layout(rect=(0,.075,1,.94)); save(fig,name)
    effects=read(RESULTS/'condition_effects.csv')
    fig,axes=plt.subplots(1,2,figsize=(12,4.8)); labels=[f'{t}\n{c}' for t,c in conditions]
    for ax,field,title,color in zip(axes,['greedy_suboptimal_pct','median_astar_savings_pct'],['Greedy costlier than UCS (%)','Median A* expansion reduction (%)'],['#da8b25','#10856c']):
        values=[float(next(r[field] for r in effects if r['graph_size']=='270' and r['cohort']=='whole_campus' and r['topology']==t and r['cost_profile']==c)) for t,c in conditions]
        ax.bar(range(4),values,color=color); ax.set_xticks(range(4),labels,fontsize=10); ax.set_title(title,fontweight='bold'); ax.grid(axis='y',alpha=.2); ax.set_axisbelow(True)
        for x,v in enumerate(values): ax.text(x,v+.5,f'{v:.1f}',ha='center',fontsize=11)
        ax.set_ylim(0,max(values)*1.2)
    fig.suptitle('Connectivity and costs change the trade-offs at 270 nodes',fontsize=18,fontweight='bold')
    fig.text(.5,.005,'500 whole-campus matched requests per condition across 5 seeds and 2 modes; see CSVs for shared-core results',ha='center',fontsize=10)
    fig.tight_layout(rect=(0,.04,1,.93)); save(fig,'structure_effects')
    # Shared-core matched requests isolate expansion effects from request mix.
    ref={(p['graph_seed'],p['topology'],p['cost_profile'],p['mode'],p['request_id']):int(p['ucs_cost_ms']) for p in paired if p['graph_size']=='132' and p['cohort']=='shared_core'}
    core=[]
    for size in sizes:
        rs=[p for p in paired if p['graph_size']==str(size) and p['cohort']=='shared_core']
        core.append(dict(size=size,requests=len(rs),optimal_cost_changed=sum(int(p['ucs_cost_ms'])!=ref[(p['graph_seed'],p['topology'],p['cost_profile'],p['mode'],p['request_id'])] for p in rs),mean_ucs_expanded=statistics.mean(int(p['ucs_expanded']) for p in rs),mean_astar_expanded=statistics.mean(int(p['astar_expanded']) for p in rs)))
    output(RESULTS/'shared_core_controls.csv',core)
    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    axes[0].plot(sizes,[p['mean_ucs_expanded'] for p in core],marker='o',label='UCS',color=COLORS['UCS']); axes[0].plot(sizes,[p['mean_astar_expanded'] for p in core],marker='o',label='A*',color=COLORS['ASTAR']); axes[0].legend(frameon=False)
    axes[0].set_title('Same original-node requests'); axes[0].set_ylabel('Mean expansions')
    axes[1].bar(sizes,[p['optimal_cost_changed'] for p in core],width=20,color='#667c8a'); axes[1].set_title('Optimal costs changed vs 132-node control'); axes[1].set_ylabel('Matched requests with changed cost'); axes[1].set_ylim(0,max(1,max(p['optimal_cost_changed'] for p in core))*1.2)
    for ax in axes: ax.set_xlabel('Nodes'); ax.set_xticks(sizes); ax.grid(alpha=.2)
    fig.suptitle('Shared-core control: size alone is not route difficulty',fontsize=18,fontweight='bold'); fig.tight_layout(rect=(0,0,1,.92)); save(fig,'shared_core_controls')

def architecture():
    fig,ax=plt.subplots(figsize=(14,5.5)); ax.set_xlim(0,14); ax.set_ylim(0,5.5); ax.axis('off')
    boxes=[(.2,3.1,'Reproducible environments','132 core + irregular extension\n4 sizes × 5 seeds × 4 conditions'),(4.8,3.1,'Validation + CSV export','Connectivity, positivity, h consistency\nall-pairs Dijkstra admissibility'),(9.4,3.1,'Java graph + access rules','Immutable undirected adjacency\nSTANDARD / AVOID_STAIRS / closures'),(9.4,.9,'Existing Java searches','UCS: g | Greedy: h | A*: g+h\nPath + cost + expanded-node trace'),(4.8,.9,'Controlled Java measurements','Identical requests; balanced order\n2 warm-ups + 7 repeated timings'),(.2,.9,'Independent audit + evidence','Python oracle checks every row\nCharts, CLI demo and readiness report')]
    for x,y,title,body in boxes:
        ax.add_patch(FancyBboxPatch((x,y),4.2,1.25,boxstyle='round,pad=.1',facecolor='#e8f1f4',edgecolor='#8ab0c2'))
        ax.text(x+2.1,y+.86,title,ha='center',fontweight='bold',fontsize=13,color='#193f55'); ax.text(x+2.1,y+.36,body,ha='center',fontsize=10,color='#385466')
    for a,b in [((4.4,3.7),(4.8,3.7)),((9,3.7),(9.4,3.7)),((11.5,3.1),(11.5,2.15)),((9.4,1.5),(9,1.5)),((4.8,1.5),(4.4,1.5))]: ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'->','lw':2,'color':'#2b7d96'})
    fig.suptitle('Cedar Campus: final system architecture',fontsize=22,fontweight='bold')
    ax.text(7,.25,'State = campus node · Actions = permitted edges · Goal = chosen destination · Objective = minimum modeled travel time',ha='center',fontsize=11)
    fig.tight_layout(); save(fig,'system_architecture')

if __name__=='__main__':
    campus_figures(); charts(); architecture()
    print('Saved 9 PNG/SVG figure pairs in',FIG)
