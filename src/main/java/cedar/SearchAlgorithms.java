package cedar;

import java.util.*;

public final class SearchAlgorithms {
    public enum Algorithm { UCS, GREEDY, ASTAR }
    private record Entry(String node, long g, double priority, long order) { }
    private SearchAlgorithms() { }

    public static SearchResult search(CampusGraph graph, Algorithm algorithm, String start, String goal,
                                      CampusGraph.Mode mode, Set<String> closedEdgeIds, double heuristicStrength) {
        graph.node(start); graph.node(goal);
        Set<String> closedEdges = Set.copyOf(closedEdgeIds);
        long started = System.nanoTime();
        Comparator<Entry> ordering = Comparator.comparingDouble(Entry::priority)
                .thenComparingLong(Entry::g).thenComparing(Entry::node).thenComparingLong(Entry::order);
        PriorityQueue<Entry> fringe = new PriorityQueue<>(ordering);
        Map<String, Long> bestG = new HashMap<>();
        Map<String, String> parentNode = new HashMap<>(), parentEdge = new HashMap<>();
        Set<String> expanded = new HashSet<>();
        List<String> expandedOrder = new ArrayList<>();
        long sequence = 0;
        bestG.put(start, 0L);
        fringe.add(new Entry(start, 0, priority(graph, algorithm, start, goal, 0, heuristicStrength), sequence++));

        while (!fringe.isEmpty()) {
            Entry current = fringe.remove();
            if (current.g() != bestG.getOrDefault(current.node(), Long.MAX_VALUE)) continue;
            if (!expanded.add(current.node())) continue;
            expandedOrder.add(current.node());
            if (current.node().equals(goal))
                return success(algorithm, start, goal, current.g(), expandedOrder,
                        System.nanoTime() - started, parentNode, parentEdge);
            for (CampusGraph.Traversal next : graph.neighbours(current.node(), mode, closedEdges)) {
                if (expanded.contains(next.node().id())) continue;
                long tentative = Math.addExact(current.g(), next.edge().costMillis());
                if (tentative < bestG.getOrDefault(next.node().id(), Long.MAX_VALUE)) {
                    bestG.put(next.node().id(), tentative);
                    parentNode.put(next.node().id(), current.node());
                    parentEdge.put(next.node().id(), next.edge().id());
                    double p = priority(graph, algorithm, next.node().id(), goal, tentative, heuristicStrength);
                    fringe.add(new Entry(next.node().id(), tentative, p, sequence++));
                }
            }
        }
        return new SearchResult(algorithm.name(), false, List.of(), List.of(), null,
                expandedOrder.size(), List.copyOf(expandedOrder), System.nanoTime() - started);
    }

    private static double priority(CampusGraph graph, Algorithm algorithm, String node, String goal,
                                   long cost, double heuristicStrength) {
        return switch (algorithm) {
            case UCS -> cost;
            case GREEDY -> graph.heuristicMillis(node, goal, 1.0);
            case ASTAR -> cost + graph.heuristicMillis(node, goal, heuristicStrength);
        };
    }

    private static SearchResult success(Algorithm algorithm, String start, String goal, long cost,
                                        List<String> expandedOrder, long elapsed, Map<String,String> parentNode,
                                        Map<String,String> parentEdge) {
        List<String> nodes = new ArrayList<>(), edges = new ArrayList<>();
        String current = goal; nodes.add(current);
        while (!current.equals(start)) {
            String parent = parentNode.get(current), edge = parentEdge.get(current);
            if (parent == null || edge == null) throw new IllegalStateException("Broken parent chain at " + current);
            edges.add(edge); current = parent; nodes.add(current);
        }
        Collections.reverse(nodes); Collections.reverse(edges);
        return new SearchResult(algorithm.name(), true, List.copyOf(nodes), List.copyOf(edges),
                cost, expandedOrder.size(), List.copyOf(expandedOrder), elapsed);
    }
}
