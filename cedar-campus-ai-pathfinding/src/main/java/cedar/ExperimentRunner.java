package cedar;

import java.io.*;
import java.nio.file.*;
import java.util.*;

/** Paired experiments: every algorithm receives the same layout, request and mode. */
public final class ExperimentRunner {
    private static final List<String> LAYOUTS = List.of("open", "districts", "barrier", "indoor");
    private static final List<SearchAlgorithms.Algorithm> ALGORITHMS = List.of(
            SearchAlgorithms.Algorithm.UCS, SearchAlgorithms.Algorithm.GREEDY, SearchAlgorithms.Algorithm.ASTAR);
    private static final int TIMING_REPEATS = 7;
    private ExperimentRunner() { }

    public static void run(Path datasetRoot, Path output, int pairCount, long requestSeed) throws IOException {
        Map<String, CampusGraph> graphs = new LinkedHashMap<>();
        for (String layout : LAYOUTS) graphs.put(layout, CampusCsvLoader.load(datasetRoot.resolve(layout)));
        List<String[]> pairs = choosePairs(graphs.get("open"), pairCount, requestSeed);
        Files.createDirectories(output.toAbsolutePath().getParent());
        try (BufferedWriter w = Files.newBufferedWriter(output)) {
            w.write("experiment,layout,mode,start,goal,algorithm,heuristic_scale,closed_edges,success,path_cost_ms,nodes_expanded,median_runtime_ns,path_nodes,path_edges,expanded_node_ids\n");
            for (String layout : LAYOUTS) {
                CampusGraph graph = graphs.get(layout);
                for (String[] pair : pairs) {
                    for (CampusGraph.Mode mode : CampusGraph.Mode.values()) {
                        for (SearchAlgorithms.Algorithm algorithm : ALGORITHMS) {
                            addRow(w, "paired_algorithm_and_mode", layout, graph, mode, pair[0], pair[1], algorithm, 1.0, Set.of());
                        }
                    }
                    for (double scale : new double[]{0.0, 0.5, 1.0})
                        addRow(w, "astar_heuristic_strength", layout, graph, CampusGraph.Mode.STANDARD,
                                pair[0], pair[1], SearchAlgorithms.Algorithm.ASTAR, scale, Set.of());
                }
            }
            // A generator-supplied detour fixture, not an invented toy graph.
            CampusGraph open = graphs.get("open");
            String blocked = "outdoor:O08:O09";
            for (SearchAlgorithms.Algorithm algorithm : ALGORITHMS)
                addRow(w, "designed_real_map_detour", "open", open, CampusGraph.Mode.STANDARD,
                        "RS_D2", "ENG_D2", algorithm, 1.0, Set.of(blocked));
            Path diagnostics = datasetRoot.resolveSibling("diagnostics");
            if (Files.isDirectory(diagnostics)) {
                CampusGraph trap = CampusCsvLoader.load(diagnostics.resolve("greedy_cost_trap"));
                CampusGraph expansion = CampusCsvLoader.load(diagnostics.resolve("astar_expansion"));
                CampusGraph forced = CampusCsvLoader.load(diagnostics.resolve("forced_detour"));
                CampusGraph unreachable = CampusCsvLoader.load(diagnostics.resolve("unreachable"));
                for (SearchAlgorithms.Algorithm algorithm : ALGORITHMS) {
                    addRow(w, "diagnostic_greedy_cost_trap", "greedy_cost_trap", trap, CampusGraph.Mode.STANDARD,
                            "S", "G", algorithm, 1.0, Set.of());
                    addRow(w, "diagnostic_astar_expansion", "astar_expansion", expansion, CampusGraph.Mode.STANDARD,
                            "P0", "P6", algorithm, 1.0, Set.of());
                    addRow(w, "diagnostic_forced_detour", "forced_detour", forced, CampusGraph.Mode.STANDARD,
                            "F_S", "F_G", algorithm, 1.0, Set.of("forced_detour:F_S:F_G"));
                    addRow(w, "diagnostic_unreachable", "unreachable", unreachable, CampusGraph.Mode.STANDARD,
                            "U_S", "U_G", algorithm, 1.0, Set.of());
                }
            }
            // Elevator outage plus Avoid-Stairs produces different reachability by topology.
            String elevator = open.edges().stream().filter(e -> e.type().equalsIgnoreCase("elevator") &&
                    (e.from().contains("ENG") || e.to().contains("ENG"))).map(Edge::id).findFirst().orElse("");
            if (!elevator.isEmpty()) for (String layout : LAYOUTS) for (SearchAlgorithms.Algorithm algorithm : ALGORITHMS)
                addRow(w, "elevator_outage_avoid_stairs", layout, graphs.get(layout), CampusGraph.Mode.AVOID_STAIRS,
                        "ENG_J1", "ENG_D2", algorithm, 1.0, Set.of(elevator));
        }
    }

    private static List<String[]> choosePairs(CampusGraph graph, int count, long seed) {
        if (count < 1) throw new IllegalArgumentException("Pair count must be positive");
        List<String> ids = graph.nodes().stream().map(Node::id).sorted().toList();
        Random random = new Random(seed); LinkedHashMap<String, String[]> unique = new LinkedHashMap<>();
        long max = (long) ids.size() * (ids.size() - 1);
        if (count > max) throw new IllegalArgumentException("Pair count exceeds possible ordered pairs");
        while (unique.size() < count) {
            String a = ids.get(random.nextInt(ids.size())), b = ids.get(random.nextInt(ids.size()));
            if (a.equals(b)) continue;
            unique.putIfAbsent(a + "\u0000" + b, new String[]{a, b});
        }
        return List.copyOf(unique.values());
    }

    private static void addRow(BufferedWriter w, String experiment, String layout, CampusGraph graph,
                               CampusGraph.Mode mode, String start, String goal,
                               SearchAlgorithms.Algorithm algorithm, double strength, Set<String> closed)
            throws IOException {
        List<Long> times = new ArrayList<>(); SearchResult result = null;
        for (int i = 0; i < TIMING_REPEATS + 2; i++) {
            SearchResult attempt = SearchAlgorithms.search(graph, algorithm, start, goal, mode, closed, strength);
            if (i >= 2) times.add(attempt.runtimeNanos());
            if (result == null) result = attempt;
        }
        Collections.sort(times); long median = times.get(times.size() / 2);
        String cost = result.pathCostMillis() == null ? "" : result.pathCostMillis().toString();
        row(w, experiment, layout, mode.name(), start, goal, algorithm.name(), Double.toString(strength),
                String.join(";", new TreeSet<>(closed)), Boolean.toString(result.success()), cost,
                Integer.toString(result.nodesExpanded()), Long.toString(median),
                String.join(";", result.path()), String.join(";", result.edgeIds()),
                String.join(";", result.expandedNodeIds()));
    }
    private static void row(BufferedWriter w, String... cells) throws IOException {
        for (int i = 0; i < cells.length; i++) {
            if (i > 0) w.write(',');
            String value = cells[i] == null ? "" : cells[i];
            w.write('"'); w.write(value.replace("\"", "\"\"")); w.write('"');
        }
        w.newLine();
    }
}
