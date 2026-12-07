import React, { useEffect, useMemo, useState } from 'react';
import GraphView from './GraphView.jsx';

async function request(path, params = {}) {
  const query = new URLSearchParams(params).toString();
  const response = await fetch(path + (query ? '?' + query : ''));
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'The Java search service returned an error.');
  return body;
}

const algorithmNames = { UCS: 'Uniform Cost Search', GREEDY: 'Greedy Best-First', ASTAR: 'A* Search' };
const fmt = (value, digits = 1) => value == null ? 'Unreachable' : Number(value).toLocaleString(undefined, {
  minimumFractionDigits: digits, maximumFractionDigits: digits
});

function Metric({ label, value, unit }) {
  return <div className="metric"><div className="metric-label">{label}</div>
    <div className="metric-value">{value}<span>{unit || ''}</span></div></div>;
}

export default function App() {
  const [tab, setTab] = useState('navigator');
  const [datasets, setDatasets] = useState([]);
  const [dataset, setDataset] = useState('270-looped-varied');
  const [graph, setGraph] = useState(null);
  const [start, setStart] = useState('');
  const [goal, setGoal] = useState('');
  const [mode, setMode] = useState('STANDARD');
  const [algorithm, setAlgorithm] = useState('ASTAR');
  const [pickTarget, setPickTarget] = useState('goal');
  const [route, setRoute] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [focus, setFocus] = useState('ASTAR');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    request('/api/datasets').then(setDatasets).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    let active = true;
    setGraph(null); setRoute(null); setComparison(null); setError('');
    request('/api/graph', { dataset }).then((data) => {
      if (!active) return;
      setGraph(data);
      setStart(data.defaultStart);
      setGoal(data.defaultGoal);
    }).catch((e) => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [dataset]);

  const activeResult = tab === 'navigator' ? route :
    comparison?.results?.find((r) => r.algorithm === focus) || null;
  const nodes = useMemo(() => (graph?.nodes || []).slice().sort((a, b) => a.id.localeCompare(b.id)), [graph]);
  const params = { dataset, start, goal, mode };

  async function runOne() {
    if (!graph || busy) return;
    setBusy(true); setError('');
    try { setRoute(await request('/api/search', { ...params, algorithm })); }
    catch (e) { setError(e.message); setRoute(null); }
    finally { setBusy(false); }
  }

  async function runAll() {
    if (!graph || busy) return;
    setBusy(true); setError('');
    try { setComparison(await request('/api/compare', params)); }
    catch (e) { setError(e.message); setComparison(null); }
    finally { setBusy(false); }
  }

  function chooseNode(id) {
    if (pickTarget === 'start') { setStart(id); }
    else { setGoal(id); }
    setRoute(null); setComparison(null);
  }

  function switchTab(next) {
    setTab(next);
    setError('');
  }

  return <div className="app">
    <header className="topbar">
      <div className="brand"><span className="brand-symbol">C</span>
        <div><strong>CEDAR</strong><small>Campus Pathfinding</small></div>
      </div>
      <div className="topbar-right"><span className="status-dot" /> Java engine · Local
        <span className="header-divider" /> Simulated campus network</div>
    </header>
    <nav className="tabs" aria-label="Application sections">
      <button className={tab === 'navigator' ? 'tab active' : 'tab'} onClick={() => switchTab('navigator')}>
        Navigator</button>
      <button className={tab === 'lab' ? 'tab active' : 'tab'} onClick={() => switchTab('lab')}>
        Search Lab</button>
      <span className="version">Desktop foundation · v0.1</span>
    </nav>
    <main className="workspace">
      <aside className="controls panel">
        <div className="eyebrow">CONFIGURATION</div>
        <h1>{tab === 'navigator' ? 'Plan a route' : 'Compare search strategies'}</h1>
        <p className="muted">Explore weighted routes across a synthetic campus environment.</p>
        <label htmlFor="dataset">Campus environment</label>
        <select id="dataset" value={dataset} onChange={(e) => setDataset(e.target.value)}>
          {datasets.length ? datasets.map((d) => <option key={d.id} value={d.id}>{d.label}</option>) :
            <option value={dataset}>Loading environments…</option>}
        </select>
        <div className="two-inputs">
          <div><label htmlFor="start">Start</label>
            <select id="start" value={start} onChange={(e) => { setStart(e.target.value); setRoute(null); setComparison(null); }}>
              {nodes.map((n) => <option key={n.id} value={n.id}>{n.id}</option>)}
            </select></div>
          <div><label htmlFor="goal">Destination</label>
            <select id="goal" value={goal} onChange={(e) => { setGoal(e.target.value); setRoute(null); setComparison(null); }}>
              {nodes.map((n) => <option key={n.id} value={n.id}>{n.id}</option>)}
            </select></div>
        </div>
        <div className="pick-row" role="group" aria-label="Map click behavior">
          <button className={pickTarget === 'start' ? 'chip selected' : 'chip'} onClick={() => setPickTarget('start')}>
            Click map: set start</button>
          <button className={pickTarget === 'goal' ? 'chip selected' : 'chip'} onClick={() => setPickTarget('goal')}>
            Set goal</button>
        </div>
        <label htmlFor="mode">Travel mode</label>
        <select id="mode" value={mode} onChange={(e) => { setMode(e.target.value); setRoute(null); setComparison(null); }}>
          <option value="STANDARD">Standard</option>
          <option value="AVOID_STAIRS">Avoid stairs</option>
        </select>
        {tab === 'navigator' && <>
          <label htmlFor="algorithm">Search algorithm</label>
          <select id="algorithm" value={algorithm} onChange={(e) => { setAlgorithm(e.target.value); setRoute(null); }}>
            {Object.entries(algorithmNames).map(([key, label]) =>
              <option key={key} value={key}>{label}</option>)}
          </select>
        </>}
        <button className="primary" disabled={!graph || busy || !start || !goal}
                onClick={tab === 'navigator' ? runOne : runAll}>
          {busy ? 'Running Java search…' : tab === 'navigator' ? 'Find route' : 'Compare all three'}
          <span aria-hidden="true">→</span>
        </button>
        {error && <div className="error" role="alert">{error}</div>}
        <div className="sidebar-note"><strong>About the environment</strong>
          <p>Coordinates and travel times are simulated. Avoid-stairs removes stair edges; it does not certify accessibility.</p>
        </div>
      </aside>

      <section className="main-column">
        <div className="map-panel panel">
          <div className="panel-heading"><div>
            <div className="eyebrow">{tab === 'navigator' ? 'CAMPUS NAVIGATOR' : 'AI SEARCH LABORATORY'}</div>
            <h2>{tab === 'navigator' ? 'Interactive network' : 'Algorithm exploration'}</h2>
          </div>
          <span className="count">{graph ? graph.nodeCount + ' nodes · ' + graph.edgeCount + ' edges' : 'Loading'}</span></div>
          <GraphView graph={graph} start={start} goal={goal} result={activeResult} onNodeClick={chooseNode} />
          <div className="map-caption">Select nodes directly on the map. Blue edges show the returned route; cyan halos indicate expanded nodes.</div>
        </div>
        {tab === 'lab' && <div className="lab-results">
          <div className="section-heading"><h2>Algorithm comparison</h2><span>Same graph · same request · same mode</span></div>
          <div className="comparison-grid">
            {['UCS', 'GREEDY', 'ASTAR'].map((name) => {
              const result = comparison?.results?.find((r) => r.algorithm === name);
              return <button key={name} className={focus === name ? 'comparison-card focused' : 'comparison-card'}
                             onClick={() => setFocus(name)}>
                <strong>{algorithmNames[name]}</strong>
                <span>{result ? fmt(result.pathCostSeconds) + ' s travel' : 'Not run yet'}</span>
                <small>{result ? result.nodesExpanded + ' expanded · ' + fmt(result.runtimeMs, 3) + ' ms' :
                  'Run comparison to view metrics'}</small>
              </button>;
            })}
          </div>
          <p className="muted small">Runtime is one measured Java search, excluding graph loading. It is not a stable benchmark ranking.</p>
        </div>}
      </section>

      <aside className="insights panel">
        <div className="eyebrow">SEARCH RESULTS</div>
        <h2>{activeResult ? algorithmNames[activeResult.algorithm] : 'Ready to explore'}</h2>
        {activeResult ? <>
          <div className="metrics">
            <Metric label="Modeled travel time" value={fmt(activeResult.pathCostSeconds)} unit=" s" />
            <Metric label="Nodes expanded" value={activeResult.nodesExpanded} />
            <Metric label="Execution time" value={fmt(activeResult.runtimeMs, 3)} unit=" ms" />
          </div>
          <div className="eyebrow">ROUTE</div>
          <div className="route-list">{activeResult.success ? activeResult.path.join('  →  ') : 'No feasible route found.'}</div>
          <div className="insight-note">{activeResult.algorithm === 'GREEDY' ?
            'Greedy prioritizes estimated remaining cost. Fewer expansions do not guarantee a cheaper route.' :
            activeResult.algorithm === 'ASTAR' ?
            'A* combines accumulated travel cost with the heuristic estimate.' :
            'UCS prioritizes accumulated travel cost and provides the optimal-cost baseline.'}</div>
        </> : <div className="empty-insights">
          <div className="empty-icon">↗</div>
          <p>Run a search to see the chosen path, expanded nodes and execution metrics from Java.</p>
        </div>}
        <div className="insights-footer">Engine: UCS · Greedy · A*<br/>Data: generated campus networks</div>
      </aside>
    </main>
  </div>;
}
