package cedar;

import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

/** Dependency-free correctness checks over the actual generated Cedar layouts. */
public final class SelfTest {
    private SelfTest() { }
    public static void run(Path generatedRoot) throws Exception {
        int checks = 0;
        for (String layout : List.of("open", "districts", "barrier", "indoor")) {
            CampusGraph g = CampusCsvLoader.load(generatedRoot.resolve(layout));
            require(g.nodes().size() == 132, layout + " node count"); checks++;
            require(g.edges().size() >= 160, layout + " edge count"); checks++;
            require(heuristicConsistent(g), layout + " heuristic consistency"); checks++;
            for (String modeName : List.of("STANDARD", "AVOID_STAIRS")) {
                CampusGraph.Mode mode = CampusGraph.Mode.valueOf(modeName);
                SearchResult u = SearchAlgorithms.search(g, SearchAlgorithms.Algorithm.UCS,
                        "RS_D2", "ENG_D2", mode, Set.of(), 1.0);
                SearchResult a = SearchAlgorithms.search(g, SearchAlgorithms.Algorithm.ASTAR,
                        "RS_D2", "ENG_D2", mode, Set.of(), 1.0);
                require(Objects.equals(u.pathCostMillis(), a.pathCostMillis()), layout + " UCS/A* optimal cost"); checks++;
                for (double scale : new double[]{0.0, 0.5}) {
                    SearchResult scaled = SearchAlgorithms.search(g, SearchAlgorithms.Algorithm.ASTAR,
                            "RS_D2", "ENG_D2", mode, Set.of(), scale);
                    require(Objects.equals(u.pathCostMillis(), scaled.pathCostMillis()), layout + " A* heuristic scale " + scale);
                    checks++;
                }
                require(valid(g, u, mode, Set.of()), layout + " UCS path validity"); checks++;
                require(valid(g, a, mode, Set.of()), layout + " A* path validity"); checks++;
                SearchResult greedy = SearchAlgorithms.search(g, SearchAlgorithms.Algorithm.GREEDY,
                        "RS_D2", "ENG_D2", mode, Set.of(), 1.0);
                require(valid(g, greedy, mode, Set.of()), layout + " Greedy path validity"); checks++;
                for (SearchResult traced : List.of(u, a, greedy)) {
                    require(traced.nodesExpanded() == traced.expandedNodeIds().size() &&
                            new HashSet<>(traced.expandedNodeIds()).size() == traced.nodesExpanded() &&
                            !traced.expandedNodeIds().isEmpty() && traced.expandedNodeIds().get(0).equals("RS_D2") &&
                            traced.expandedNodeIds().get(traced.expandedNodeIds().size()-1).equals("ENG_D2"),
                            layout + " " + traced.algorithm() + " expansion trace"); checks++;
                }
                if (u.success() && greedy.success()) require(greedy.pathCostMillis() >= u.pathCostMillis(),
                        layout + " Greedy cannot beat optimal UCS cost"); checks++;
            }
            SearchResult same = SearchAlgorithms.search(g, SearchAlgorithms.Algorithm.UCS,
                    "RS_D2", "RS_D2", CampusGraph.Mode.STANDARD, Set.of(), 1.0);
            require(same.success() && same.pathCostMillis() == 0 && same.path().size() == 1, layout + " start equals goal"); checks++;
        }
        for (String layout : List.of("open", "districts", "barrier", "indoor")) {
            Path fixture = generatedRoot.resolve(layout).resolve("detour_example.json");
            Matcher matcher = Pattern.compile("\\\"blocked_edge_id\\\"\\s*:\\s*\\\"([^\\\"]+)\\\"")
                    .matcher(Files.readString(fixture));
            require(matcher.find(), layout + " detour fixture names its blocked edge"); checks++;
            String blockedEdge = matcher.group(1);
            CampusGraph g = CampusCsvLoader.load(generatedRoot.resolve(layout));
            SearchResult baseline = SearchAlgorithms.search(g, SearchAlgorithms.Algorithm.UCS,
                    "RS_D2", "ENG_D2", CampusGraph.Mode.STANDARD, Set.of(), 1.0);
            SearchResult detour = SearchAlgorithms.search(g, SearchAlgorithms.Algorithm.UCS,
                    "RS_D2", "ENG_D2", CampusGraph.Mode.STANDARD, Set.of(blockedEdge), 1.0);
            require(baseline.success() && baseline.edgeIds().contains(blockedEdge), layout + " baseline uses fixture closure edge"); checks++;
            require(detour.success() && detour.pathCostMillis() > baseline.pathCostMillis() &&
                    !detour.edgeIds().contains(blockedEdge), layout + " closure produces a valid costlier detour"); checks++;
        }
        for (String layout : List.of("open", "districts", "barrier")) {
            CampusGraph g = CampusCsvLoader.load(generatedRoot.resolve(layout));
            String elevator = g.edges().stream().filter(e -> e.type().equalsIgnoreCase("elevator") &&
                    (e.from().contains("ENG") || e.to().contains("ENG"))).map(Edge::id).findFirst().orElseThrow();
            SearchResult fail = SearchAlgorithms.search(g, SearchAlgorithms.Algorithm.ASTAR,
                    "ENG_J1", "ENG_D2", CampusGraph.Mode.AVOID_STAIRS, Set.of(elevator), 1.0);
            require(!fail.success() && fail.pathCostMillis() == null && fail.path().isEmpty(), layout + " outage failure"); checks++;
        }
        CampusGraph indoor = CampusCsvLoader.load(generatedRoot.resolve("indoor"));
        String elevator = indoor.edges().stream().filter(e -> e.type().equalsIgnoreCase("elevator") &&
                (e.from().contains("ENG") || e.to().contains("ENG"))).map(Edge::id).findFirst().orElseThrow();
        SearchResult alternate = SearchAlgorithms.search(indoor, SearchAlgorithms.Algorithm.ASTAR,
                "ENG_J1", "ENG_D2", CampusGraph.Mode.AVOID_STAIRS, Set.of(elevator), 1.0);
        require(alternate.success(), "indoor bridge provides alternate route during outage"); checks++;
        Path diagnostics = generatedRoot.resolveSibling("diagnostics");
        if (Files.isDirectory(diagnostics)) checks += diagnosticChecks(diagnostics);
        System.out.println("Java self-test passed: " + checks + " checks over the generated Cedar graphs.");
    }
    private static int diagnosticChecks(Path root) throws Exception {
        int checks = 0;
        CampusGraph trap = CampusCsvLoader.load(root.resolve("greedy_cost_trap"));
        SearchResult optimal = SearchAlgorithms.search(trap, SearchAlgorithms.Algorithm.UCS,
                "S", "G", CampusGraph.Mode.STANDARD, Set.of(), 1.0);
        SearchResult greedy = SearchAlgorithms.search(trap, SearchAlgorithms.Algorithm.GREEDY,
                "S", "G", CampusGraph.Mode.STANDARD, Set.of(), 1.0);
        require(optimal.success() && greedy.success() && greedy.pathCostMillis() > optimal.pathCostMillis(),
                "diagnostic Greedy trap returns a costlier path"); checks++;

        CampusGraph expansion = CampusCsvLoader.load(root.resolve("astar_expansion"));
        SearchResult ucs = SearchAlgorithms.search(expansion, SearchAlgorithms.Algorithm.UCS,
                "P0", "P6", CampusGraph.Mode.STANDARD, Set.of(), 1.0);
        SearchResult astar = SearchAlgorithms.search(expansion, SearchAlgorithms.Algorithm.ASTAR,
                "P0", "P6", CampusGraph.Mode.STANDARD, Set.of(), 1.0);
        require(ucs.success() && astar.success() && astar.nodesExpanded() < ucs.nodesExpanded(),
                "diagnostic A* expands fewer nodes than UCS"); checks++;

        CampusGraph detourGraph = CampusCsvLoader.load(root.resolve("forced_detour"));
        String shortcut = "forced_detour:F_S:F_G";
        SearchResult detour = SearchAlgorithms.search(detourGraph, SearchAlgorithms.Algorithm.UCS,
                "F_S", "F_G", CampusGraph.Mode.STANDARD, Set.of(shortcut), 1.0);
        require(detour.success() && !detour.edgeIds().contains(shortcut) && detour.path().size() > 2,
                "diagnostic closure forces a detour"); checks++;

        CampusGraph disconnected = CampusCsvLoader.load(root.resolve("unreachable"));
        SearchResult failure = SearchAlgorithms.search(disconnected, SearchAlgorithms.Algorithm.ASTAR,
                "U_S", "U_G", CampusGraph.Mode.STANDARD, Set.of(), 1.0);
        require(!failure.success() && failure.path().isEmpty() &&
                failure.nodesExpanded() == failure.expandedNodeIds().size() &&
                failure.expandedNodeIds().equals(List.of("U_S", "U_A")),
                "diagnostic graph reports unreachable goal with expansion trace"); checks++;
        return checks;
    }
    private static boolean valid(CampusGraph g, SearchResult r, CampusGraph.Mode mode, Set<String> closed) {
        if (!r.success()) return r.path().isEmpty() && r.pathCostMillis() == null;
        if (r.path().size() != r.edgeIds().size() + 1) return false;
        long sum = 0;
        for (int i = 0; i < r.edgeIds().size(); i++) {
            Edge e = g.edge(r.edgeIds().get(i));
            String a = r.path().get(i), b = r.path().get(i + 1);
            if (!(e.from().equals(a) && e.to().equals(b) || e.from().equals(b) && e.to().equals(a))) return false;
            if (!e.open() || closed.contains(e.id())) return false;
            if (mode == CampusGraph.Mode.AVOID_STAIRS && e.type().equalsIgnoreCase("stairs")) return false;
            sum += e.costMillis();
        }
        return Objects.equals(r.pathCostMillis(), sum);
    }
    private static boolean heuristicConsistent(CampusGraph g) {
        for (Node goal : g.nodes()) for (Edge e : g.edges()) {
            double hu = g.heuristicMillis(e.from(), goal.id(), 1.0);
            double hv = g.heuristicMillis(e.to(), goal.id(), 1.0);
            if (hu > e.costMillis() + hv + 1e-7 || hv > e.costMillis() + hu + 1e-7) return false;
        }
        return true;
    }
    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
