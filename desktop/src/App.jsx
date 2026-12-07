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
  return <div className="metric">
    <div className="metric-label">{label}</div>
    <div className="metric-value">{value}<span>{unit || ''}</span></div>
  </div>;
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
    if (pickTarget === 'start') setStart(id);
    else setGoal(id);
    setRoute(null); setComparison(null);
  }

  function switchTab(next) {
    setTab(next);
    setError('');
  }

  return <div className="app cosmic">
    <div className="cosmos-backdrop" aria-hidden="true" />
    <header className="topbar">
      <div className="brand">
        <span className="brand-symbol" aria-hidden="true">✳</span>
        <div className="brand-wordmark"><strong>CEDAR<span className="brand-period">.</span></strong><small>AI PATHFINDING SYSTEM</small></div>
      </div>
      <nav className="tabs" aria-label="Application sections">
        <button className={tab === 'navigator' ? 'tab active' : 'tab'} onClick={() => switchTab('navigator')}>
          <span className="tab-number">01</span> NAVIGATOR
        </button>
        <button className={tab === 'lab' ? 'tab active' : 'tab'} onClick={() => switchTab('lab')}>
          <span className="tab-number">02</span> SEARCH LAB
        </button>
      </nav>
      <div className="topbar-right"><span className="status-dot" /> JAVA ENGINE <span className="topbar-online">/ LOCAL</span></div>
    </header>

    <section className="hero" aria-label="Cedar Campus">
      <div className="hero-copy">
        <div className="hero-kicker"><span className="hero-kicker-line" /> AN EXPLORATION OF INTELLIGENT PATHFINDING <span className="hero-edition">EDITION 001</span></div>
        <h1>FIND YOUR <span>OWN WAY.</span></h1>
        <p>Every node is a possibility. Every connection is a decision. Explore the algorithms that turn a network into a path.</p>
        <div className="hero-notation">CAMPUS NAVIGATION <span>×</span> ALGORITHM VISUALIZATION <span>×</span> JAVA SEARCH ENGINE</div>
      </div>
      <div className="hero-art" aria-hidden="true">
        <div className="orbit orbit-one" /><div className="orbit orbit-two" />
        <div className="hero-sun"><div className="hero-sun-inner" /></div>
        <div className="hero-trail" /><span className="hero-star hero-star-one">✦</span>
        <span className="hero-star hero-star-two">✧</span><span className="hero-star hero-star-three">✦</span>
        <div className="hero-art-caption">EXPLORE THE UNKNOWN / 001</div>
      </div>
    </section>

    <main className="workspace">
      <aside className="controls panel">
        <div className="panel-overline"><span className="section-index">01 /</span> ROUTE CONTROL</div>
        <h2>SET YOUR<br /><em>COURSE.</em></h2>
        <p className="muted">Choose a network, set your coordinates, and begin the search.</p>

        <label htmlFor="dataset">01 — NETWORK</label>
        <select id="dataset" value={dataset} onChange={(e) => setDataset(e.target.value)}>
          {datasets.length ? datasets.map((d) => <option key={d.id} value={d.id}>{d.label}</option>) :
            <option value={dataset}>Loading environments…</option>}
        </select>

        <div className="two-inputs">
          <div><label htmlFor="start">02 — ORIGIN</label>
            <select id="start" value={start} onChange={(e) => { setStart(e.target.value); setRoute(null); setComparison(null); }}>
              {nodes.map((n) => <option key={n.id} value={n.id}>{n.id}</option>)}
            </select></div>
          <div><label htmlFor="goal">03 — DESTINATION</label>
            <select id="goal" value={goal} onChange={(e) => { setGoal(e.target.value); setRoute(null); setComparison(null); }}>
              {nodes.map((n) => <option key={n.id} value={n.id}>{n.id}</option>)}
            </select></div>
        </div>

        <div className="pick-row" role="group" aria-label="Map click behavior">
          <button className={pickTarget === 'start' ? 'chip selected' : 'chip'} onClick={() => setPickTarget('start')}>
            PICK ORIGIN</button>
          <button className={pickTarget === 'goal' ? 'chip selected' : 'chip'} onClick={() => setPickTarget('goal')}>
            PICK DESTINATION</button>
        </div>

        <label htmlFor="mode">04 — TRAVEL MODE</label>
        <select id="mode" value={mode} onChange={(e) => { setMode(e.target.value); setRoute(null); setComparison(null); }}>
          <option value="STANDARD">Standard navigation</option>
          <option value="AVOID_STAIRS">Avoid stairs</option>
        </select>

        {tab === 'navigator' && <>
          <label htmlFor="algorithm">05 — SEARCH METHOD</label>
          <select id="algorithm" value={algorithm} onChange={(e) => { setAlgorithm(e.target.value); setRoute(null); }}>
            {Object.entries(algorithmNames).map(([key, label]) =>
              <option key={key} value={key}>{label}</option>)}
          </select>
        </>}

        <button className="primary" disabled={!graph || busy || !start || !goal}
                onClick={tab === 'navigator' ? runOne : runAll}>
          <span>{busy ? 'SEARCHING…' : tab === 'navigator' ? 'DISCOVER ROUTE' : 'RUN COMPARISON'}</span>
          <span className="primary-arrow" aria-hidden="true">↗</span>
        </button>
        {error && <div className="error" role="alert">{error}</div>}
        <div className="sidebar-note"><span className="note-symbol" aria-hidden="true">✳</span>
          <strong>THE EXPERIMENT</strong>
          <p>This is a simulated campus graph, not a real-world navigation map. Avoid-stairs excludes stair edges but does not certify accessibility.</p>
        </div>
      </aside>

      <section className="main-column">
        <div className="map-panel panel">
          <div className="panel-heading">
            <div><div className="panel-overline"><span className="section-index">02 /</span> {tab === 'navigator' ? 'LIVE NETWORK' : 'SEARCH OBSERVATORY'}</div>
              <h2>{tab === 'navigator' ? 'THE CONSTELLATION' : 'THE SEARCH FIELD'}<span className="heading-period">.</span></h2>
            </div>
            <span className="count">{graph ? graph.nodeCount + ' NODES / ' + graph.edgeCount + ' EDGES' : 'LOADING NETWORK'}</span>
          </div>
          <GraphView graph={graph} start={start} goal={goal} result={activeResult} onNodeClick={chooseNode} />
          <div className="map-caption"><span>FIG. 01 — CAMPUS GRAPH VISUALIZATION</span><span>SELECT A NODE TO CHANGE YOUR {pickTarget === 'start' ? 'ORIGIN' : 'DESTINATION'}</span></div>
        </div>

        {tab === 'lab' && <div className="lab-results">
          <div className="section-heading"><h2>THREE WAYS <em>FORWARD.</em></h2><span>SAME GRAPH / SAME ROUTE / SAME MODE</span></div>
          <div className="comparison-grid">
            {['UCS', 'GREEDY', 'ASTAR'].map((name, index) => {
              const result = comparison?.results?.find((r) => r.algorithm === name);
              return <button key={name} className={focus === name ? 'comparison-card focused' : 'comparison-card'}
                             onClick={() => setFocus(name)}>
                <span className="comparison-index">0{index + 1} / {name}</span>
                <strong>{algorithmNames[name]}</strong>
                <span className="comparison-value">{result ? fmt(result.pathCostSeconds) + ' s' : '—'}</span>
                <small>{result ? result.nodesExpanded + ' EXPANDED · ' + fmt(result.runtimeMs, 3) + ' MS' :
                  'AWAITING SEARCH'}</small>
              </button>;
            })}
          </div>
          <p className="muted small">Measured Java search times exclude graph loading. A single execution is not a reliable runtime benchmark.</p>
        </div>}
      </section>

      <aside className="insights panel">
        <div className="panel-overline"><span className="section-index">03 /</span> SIGNAL READOUT</div>
        <h2>{activeResult ? algorithmNames[activeResult.algorithm] : 'AWAITING<br />DISCOVERY'.split('<br />').map((part, i) => <React.Fragment key={part}>{i > 0 && <br />}{part}</React.Fragment>)}</h2>
        {activeResult ? <>
          <div className="readout-status"><span className="readout-pulse" /> {activeResult.success ? 'PATH FOUND' : 'NO PATH FOUND'}</div>
          <div className="metrics">
            <Metric label="MODELED TRAVEL TIME" value={fmt(activeResult.pathCostSeconds)} unit=" s" />
            <Metric label="NODES EXPANDED" value={activeResult.nodesExpanded} />
            <Metric label="JAVA EXECUTION" value={fmt(activeResult.runtimeMs, 3)} unit=" ms" />
          </div>
          <div className="eyebrow">ROUTE TRACE / NODE SEQUENCE</div>
          <div className="route-list">{activeResult.success ? activeResult.path.join('  →  ') : 'No feasible route found.'}</div>
          <div className="insight-note">{activeResult.algorithm === 'GREEDY' ?
            'Greedy prioritizes estimated remaining cost. Fewer expansions do not guarantee a cheaper route.' :
            activeResult.algorithm === 'ASTAR' ?
            'A* combines accumulated travel cost with the heuristic estimate.' :
            'UCS prioritizes accumulated travel cost and provides the optimal-cost baseline.'}</div>
        </> : <div className="empty-insights">
          <div className="empty-icon" aria-hidden="true">✦</div>
          <p>The universe is waiting.<br />Run a search to reveal the path, explored nodes, and algorithm metrics.</p>
        </div>}
        <div className="insights-footer"><span>ENGINE / JAVA</span><span>UCS · GREEDY · A*</span><span>DATA / SYNTHETIC CAMPUS</span></div>
      </aside>
    </main>
    <footer className="app-footer"><span>CEDAR CAMPUS © 2026</span><span>BUILT TO EXPLORE THE LOGIC OF MOVEMENT.</span><span>VOL. 001 — PATHFINDING</span></footer>
  </div>;
}
