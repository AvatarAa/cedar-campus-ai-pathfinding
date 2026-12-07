package cedar;

import java.nio.file.Path;
import java.util.*;

public final class Main {
    private Main() { }
    public static void main(String[] args) throws Exception {
        if (args.length == 0 || args[0].equals("help")) { help(); return; }
        switch (args[0]) {
            case "demo" -> DemoLauncher.compare(Arrays.copyOfRange(args, 1, args.length));
            case "demo-one" -> DemoLauncher.one(Arrays.copyOfRange(args, 1, args.length));
            case "menu" -> DemoLauncher.menu(Arrays.copyOfRange(args, 1, args.length));
            case "self-test-all" -> DemoLauncher.runTests();
            case "final-test" -> FinalStudy.selfTest(Path.of(args.length>1?args[1]:"final-datasets/manifest.csv"));
            case "final-experiment" -> {
                if (args.length!=3) throw new IllegalArgumentException("final-experiment <manifest.csv> <output.csv>");
                FinalStudy.experiment(Path.of(args[1]),Path.of(args[2]));
            }
            case "route" -> route(args);
            case "experiment" -> {
                if (args.length != 5) { help(); throw new IllegalArgumentException("Invalid experiment arguments"); }
                ExperimentRunner.run(Path.of(args[1]), Path.of(args[2]), Integer.parseInt(args[3]), Long.parseLong(args[4]));
                System.out.println("Experiment CSV written to " + args[2]);
            }
            case "self-test" -> SelfTest.run(Path.of(args.length > 1 ? args[1] : "generated"));
            default -> { help(); throw new IllegalArgumentException("Unknown command: " + args[0]); }
        }
    }
    private static void route(String[] a) throws Exception {
        if (a.length < 6 || a.length > 8) { help(); throw new IllegalArgumentException("Invalid route arguments"); }
        CampusGraph graph = CampusCsvLoader.load(Path.of(a[1]));
        SearchAlgorithms.Algorithm algorithm = SearchAlgorithms.Algorithm.valueOf(a[2].toUpperCase(Locale.ROOT));
        CampusGraph.Mode mode = CampusGraph.Mode.valueOf(a[5].toUpperCase(Locale.ROOT));
        Set<String> closed = a.length >= 7 && !a[6].equals("-") ? Set.of(a[6].split(";")) : Set.of();
        double strength = a.length == 8 ? Double.parseDouble(a[7]) : 1.0;
        SearchResult r = SearchAlgorithms.search(graph, algorithm, a[3], a[4], mode, closed, strength);
        System.out.println("algorithm=" + r.algorithm() + " success=" + r.success());
        System.out.println("path=" + (r.path().isEmpty() ? "<none>" : String.join(" -> ", r.path())));
        System.out.println("path_cost_ms=" + r.pathCostMillis() + " nodes_expanded=" + r.nodesExpanded());
        System.out.println("expanded_node_ids=" + String.join(";", r.expandedNodeIds()));
        System.out.printf(Locale.ROOT, "runtime_ms=%.6f%n", r.runtimeNanos() / 1_000_000.0);
        System.out.println("edge_ids=" + String.join(";", r.edgeIds()));
    }
    private static void help() {
        System.out.println("Cedar Campus search runner (Java 17, no external libraries)");
        System.out.println("route <layout-dir> <UCS|GREEDY|ASTAR> <start> <goal> <STANDARD|AVOID_STAIRS> [closed-edge-ids-semicolon-separated|-] [heuristic-scale]");
        System.out.println("experiment <generated-root> <output.csv> <ordered-pair-count> <request-seed>");
        System.out.println("self-test [generated-root]");
        System.out.println("demo [layout-dir start goal STANDARD|AVOID_STAIRS] (defaults from final-datasets/demo.properties)");
        System.out.println("demo-one <UCS|GREEDY|ASTAR> [layout-dir start goal mode]");
        System.out.println("menu [layout-dir start goal STANDARD|AVOID_STAIRS] (Enter compares all three)");
        System.out.println("self-test-all (baseline, branching, and maze)");
        System.out.println("final-test [manifest.csv] (size-independent correctness checks)");
        System.out.println("final-experiment <manifest.csv> <output.csv> (balanced repeated measurements)");
    }
}
