import React, { useMemo } from 'react';

export default function GraphView({ graph, start, goal, result, onNodeClick }) {
  const positions = useMemo(() => {
    if (!graph) return new Map();
    return new Map(graph.nodes.map((n) => [n.id, n]));
  }, [graph]);
  const viewBox = useMemo(() => {
    if (!graph || graph.nodes.length === 0) return '0 0 100 100';
    const xs = graph.nodes.map((n) => n.x);
    const ys = graph.nodes.map((n) => n.y);
    const left = Math.min(...xs) - 45;
    const top = Math.min(...ys) - 45;
    return [left, top, Math.max(...xs) - left + 45, Math.max(...ys) - top + 45].join(' ');
  }, [graph]);
  const routeEdges = useMemo(() => new Set(result?.edgeIds || []), [result]);
  const expanded = useMemo(() => new Set(result?.expandedNodeIds || []), [result]);

  if (!graph) {
    return <div className="map-empty">Loading campus environment…</div>;
  }

  return (
    <div className="graph-stage">
      <svg className="graph-svg" viewBox={viewBox} preserveAspectRatio="xMidYMid meet"
           role="img" aria-label={'Campus graph with ' + graph.nodeCount + ' nodes and ' + graph.edgeCount + ' edges'}>
        <g className="graph-edges">
          {graph.edges.map((edge) => {
            const a = positions.get(edge.from);
            const b = positions.get(edge.to);
            if (!a || !b) return null;
            return <line key={edge.id} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                         className={edge.open ? 'edge' : 'edge closed'}>
              <title>{edge.type + ' · ' + edge.costSeconds.toFixed(1) + ' s'}</title>
            </line>;
          })}
        </g>
        <g className="graph-expanded">
          {graph.nodes.filter((node) => expanded.has(node.id)).map((node) =>
            <circle key={node.id} cx={node.x} cy={node.y} r="8" className="expanded-halo" />
          )}
        </g>
        <g className="graph-route">
          {graph.edges.filter((edge) => routeEdges.has(edge.id)).map((edge) => {
            const a = positions.get(edge.from);
            const b = positions.get(edge.to);
            if (!a || !b) return null;
            return <line key={edge.id} x1={a.x} y1={a.y} x2={b.x} y2={b.y} className="route-edge" />;
          })}
        </g>
        <g className="graph-nodes">
          {graph.nodes.map((node) => {
            const selected = node.id === start ? 'start' : node.id === goal ? 'goal' :
              result?.path?.includes(node.id) ? 'route-node' : 'regular';
            const select = () => onNodeClick?.(node.id);
            return <g key={node.id} className="node-hit" role="button" tabIndex={0}
                      aria-label={'Select ' + node.name + ' (' + node.id + ')'}
                      onClick={select}
                      onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); select(); } }}>
              <circle cx={node.x} cy={node.y} r="10" fill="transparent" />
              <circle cx={node.x} cy={node.y} r={selected === 'start' || selected === 'goal' ? 7 : 3.5}
                      className={'node-dot ' + selected} />
              <title>{node.name + ' · ' + node.id}</title>
              {(selected === 'start' || selected === 'goal') &&
                <text x={node.x + 11} y={node.y - 11} className="node-label">{node.id}</text>}
            </g>;
          })}
        </g>
      </svg>
      <div className="graph-legend" aria-label="Graph legend">
        <span><i className="legend-dot start" /> Start</span>
        <span><i className="legend-dot goal" /> Goal</span>
        <span><i className="legend-line route" /> Route</span>
        <span><i className="legend-dot explored" /> Expanded</span>
      </div>
    </div>
  );
}
