package cedar;

import java.util.*;

/** Immutable undirected campus graph loaded from the generator's CSV export. */
public final class CampusGraph {
    public enum Mode { STANDARD, AVOID_STAIRS }
    public record Traversal(Node node, Edge edge) { }
    private final Map<String, Node> nodes;
    private final Map<String, Edge> edges;
    private final Map<String, List<Traversal>> adjacency;

    public CampusGraph(Collection<Node> nodeCollection, Collection<Edge> edgeCollection) {
        Map<String, Node> nodeMap = new LinkedHashMap<>();
        for (Node n : nodeCollection) if (nodeMap.put(n.id(), n) != null)
            throw new IllegalArgumentException("Duplicate node: " + n.id());
        Map<String, Edge> edgeMap = new LinkedHashMap<>();
        Map<String, List<Traversal>> adj = new LinkedHashMap<>();
        nodeMap.keySet().forEach(id -> adj.put(id, new ArrayList<>()));
        for (Edge e : edgeCollection) {
            if (edgeMap.put(e.id(), e) != null) throw new IllegalArgumentException("Duplicate edge: " + e.id());
            if (!nodeMap.containsKey(e.from()) || !nodeMap.containsKey(e.to()))
                throw new IllegalArgumentException("Edge references unknown node: " + e.id());
            if (e.costMillis() < 0) throw new IllegalArgumentException("Negative edge cost: " + e.id());
            adj.get(e.from()).add(new Traversal(nodeMap.get(e.to()), e));
            adj.get(e.to()).add(new Traversal(nodeMap.get(e.from()), e));
        }
        adj.values().forEach(list -> list.sort(Comparator.comparing(t -> t.node().id())));
        this.nodes = Collections.unmodifiableMap(nodeMap);
        this.edges = Collections.unmodifiableMap(edgeMap);
        Map<String, List<Traversal>> immutableAdj = new LinkedHashMap<>();
        adj.forEach((id, list) -> immutableAdj.put(id, List.copyOf(list)));
        this.adjacency = Collections.unmodifiableMap(immutableAdj);
    }

    public Node node(String id) {
        Node n = nodes.get(id);
        if (n == null) throw new IllegalArgumentException("Unknown node: " + id);
        return n;
    }
    public Edge edge(String id) {
        Edge e = edges.get(id);
        if (e == null) throw new IllegalArgumentException("Unknown edge: " + id);
        return e;
    }
    public Collection<Node> nodes() { return nodes.values(); }
    public Collection<Edge> edges() { return edges.values(); }
    public List<Traversal> neighbours(String nodeId, Mode mode, Set<String> closedEdgeIds) {
        node(nodeId);
        List<Traversal> result = new ArrayList<>();
        for (Traversal t : adjacency.get(nodeId)) {
            Edge e = t.edge();
            if (!e.open() || closedEdgeIds.contains(e.id())) continue;
            if (mode == Mode.AVOID_STAIRS && e.type().equalsIgnoreCase("stairs")) continue;
            result.add(t);
        }
        return result;
    }
    public double heuristicMillis(String fromId, String goalId, double strength) {
        if (strength < 0 || strength > 1) throw new IllegalArgumentException("Heuristic strength must be in [0,1]");
        Node a = node(fromId), b = node(goalId);
        return strength * 1000.0 * Math.hypot(a.xMetres() - b.xMetres(), a.yMetres() - b.yMetres()) / 2.0;
    }
}
