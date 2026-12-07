package cedar;

import java.nio.file.Path;
import java.nio.file.Files;
import java.io.IOException;
import java.util.*;

/** Presentation-only wrapper around the existing graph, searches and self-tests. */
public final class DemoLauncher {
    private record Request(Path directory, String start, String goal, CampusGraph.Mode mode) { }
    private record TimedResult(SearchResult result, long medianNanos) { }
    private DemoLauncher() { }

    public static void main(String[] args) throws Exception { compare(args); }

    private static Request request(String[] args) {
        if (args.length == 0) {
            Properties defaults = new Properties();
            Path file = Path.of("final-datasets/demo.properties");
            if (Files.isRegularFile(file)) {
                try (var in = Files.newInputStream(file)) { defaults.load(in); }
                catch (IOException e) { throw new IllegalArgumentException("Cannot read demo.properties", e); }
            }
            return new Request(Path.of(defaults.getProperty("graph", "final-datasets/n270/seed-3720/looped-varied")),
                    defaults.getProperty("start", "O06"), defaults.getProperty("goal", "X138"),
                    CampusGraph.Mode.valueOf(defaults.getProperty("mode", "STANDARD")));
        }
        if (args.length != 4)
            throw new IllegalArgumentException("Expected: <layout-dir> <start> <goal> <STANDARD|AVOID_STAIRS>");
        return new Request(Path.of(args[0]), args[1], args[2],
                CampusGraph.Mode.valueOf(args[3].toUpperCase(Locale.ROOT)));
    }

    public static void compare(String[] args) throws Exception {
        Request r = request(args);
        compare(CampusCsvLoader.load(r.directory()), r);
    }

    public static void one(String[] args) throws Exception {
        if (args.length==0) throw new IllegalArgumentException("demo-one <UCS|GREEDY|ASTAR> [layout-dir start goal mode]");
        SearchAlgorithms.Algorithm algorithm=SearchAlgorithms.Algorithm.valueOf(args[0].toUpperCase(Locale.ROOT));
        Request r=request(Arrays.copyOfRange(args,1,args.length));
        CampusGraph g=CampusCsvLoader.load(r.directory());
        heading(r,g); printResults(List.of(measure(g,r,algorithm)));
    }

    private static TimedResult measure(CampusGraph graph, Request r, SearchAlgorithms.Algorithm algorithm) {
        List<Long> times = new ArrayList<>();
        SearchResult result = null;
        // Same timing protocol as ExperimentRunner; do not rank cold JVM startups.
        for (int i = 0; i < 9; i++) {
            SearchResult attempt = SearchAlgorithms.search(graph, algorithm, r.start(), r.goal(),
                    r.mode(), Set.of(), 1.0);
            if (i >= 2) {
                times.add(attempt.runtimeNanos());
                if (result == null) result = attempt;
            }
        }
        Collections.sort(times);
        return new TimedResult(Objects.requireNonNull(result), times.get(times.size() / 2));
    }

    private static String label(String algorithm) {
        return switch (algorithm) { case "GREEDY" -> "Greedy"; case "ASTAR" -> "A*"; default -> algorithm; };
    }

    private static void heading(Request r, CampusGraph graph) {
        System.out.println("\nCEDAR CAMPUS - AI SEARCH DEMONSTRATION");
        System.out.println("Graph: " + r.directory() + " | Start: " + r.start() + " | Goal: " + r.goal());
        System.out.println("Loaded nodes: " + graph.nodes().size() + " | Active edges: " + graph.edges().stream().filter(Edge::open).count());
        System.out.println("Mode: " + r.mode() + " | Additional closures: none | Heuristic scale: 1.0");
        System.out.println("Runtime: median of 7 measured searches after 2 warm-ups (milliseconds).");
        System.out.println("Path cost: modeled travel time in seconds. Expansions include the goal.\n");
    }

    private static void printResults(List<TimedResult> results) {
        System.out.printf("%-12s | %-7s | %14s | %14s | %14s%n",
                "Algorithm", "Success", "Path Cost (s)", "Nodes Expanded", "Runtime (ms)");
        System.out.println("-------------+---------+----------------+----------------+---------------");
        for (TimedResult t : results) {
            SearchResult r = t.result();
            String cost = r.success() ? String.format(Locale.ROOT, "%.1f", r.pathCostMillis() / 1000.0) : "unreachable";
            System.out.printf(Locale.ROOT, "%-12s | %-7s | %14s | %14d | %14.6f%n",
                    label(r.algorithm()), r.success(), cost, r.nodesExpanded(), t.medianNanos() / 1_000_000.0);
        }
        System.out.println();
        for (TimedResult t : results)
            System.out.println(label(t.result().algorithm()) + " path: " +
                    (t.result().success() ? String.join(" -> ", t.result().path()) : "<no feasible route>"));
    }

    private static void compare(CampusGraph graph, Request request) {
        heading(request, graph);
        List<TimedResult> results = new ArrayList<>();
        for (SearchAlgorithms.Algorithm algorithm : SearchAlgorithms.Algorithm.values())
            results.add(measure(graph, request, algorithm));
        printResults(results);
        System.out.println("\nUCS orders by cost so far (g), exploring cheap prefixes in many directions.");
        System.out.println("Greedy orders by estimated remaining cost (h), so a promising direction can lead to a costly detour.");
        System.out.println("A* orders by g + h; a consistent heuristic preserves optimal cost while guiding the search.");
        SearchResult u = results.get(0).result(), g = results.get(1).result(), a = results.get(2).result();
        if (u.success() && g.success() && a.success()) {
            System.out.printf(Locale.ROOT, "This request: Greedy costs %+.1f s vs UCS; A* expands %d fewer nodes than UCS.%n",
                    (g.pathCostMillis() - u.pathCostMillis()) / 1000.0, u.nodesExpanded() - a.nodesExpanded());
            System.out.println("UCS/A* cost agreement: " + Objects.equals(u.pathCostMillis(), a.pathCostMillis()));
        } else {
            System.out.println("At least one search could not find a feasible route; inspect success before comparing costs.");
        }
        System.out.println("This is a selected example. Runtime is noisy; no algorithm always has the lowest search effort.");
    }

    public static void runTests() throws Exception {
        for (String root : List.of("generated", "challenge-branching", "challenge-maze")) {
            System.out.println("\nTesting " + root + "...");
            SelfTest.run(Path.of(root));
        }
        System.out.println("All three environment suites completed successfully.");
        Path manifest=Path.of("final-datasets/manifest.csv");
        if (Files.isRegularFile(manifest)) FinalStudy.selfTest(manifest);
        else throw new IOException("Final dataset manifest missing. Run scripts/generate_final_campus.py first.");
    }

    public static void menu(String[] args) throws Exception {
        Request request = request(args);
        CampusGraph graph = CampusCsvLoader.load(request.directory());
        // Do not close System.in; this menu may also be called by another launcher.
        Scanner input = new Scanner(System.in);
        while (true) {
            System.out.println("\nCEDAR CAMPUS MENU - " + request.start() + " -> " + request.goal());
            System.out.println("Graph: " + request.directory() + " | Mode: " + request.mode());
            System.out.println("1. Run UCS\n2. Run Greedy\n3. Run A*\n4. Compare all three algorithms [default]\n5. Run automated tests\n6. Exit\n7. Change graph, start, goal or routing mode\n8. List node IDs");
            System.out.print("Choose 1-8, or press Enter to compare: ");
            if (!input.hasNextLine()) { System.out.println("\nEnd of input. Goodbye."); return; }
            String choice = input.nextLine().trim();
            switch (choice) {
                case "1", "2", "3" -> {
                    heading(request, graph);
                    printResults(List.of(measure(graph, request,
                            SearchAlgorithms.Algorithm.values()[Integer.parseInt(choice) - 1])));
                }
                case "", "4" -> compare(graph, request);
                case "5" -> runTests();
                case "6" -> { System.out.println("Goodbye."); return; }
                case "7" -> {
                    try {
                        Request changed=configure(input,request);
                        CampusGraph loaded=CampusCsvLoader.load(changed.directory());
                        loaded.node(changed.start()); loaded.node(changed.goal());
                        graph=loaded; request=changed;
                        System.out.println("Request updated. Press Enter to compare the same conditions across all algorithms.");
                    } catch (IOException | IllegalArgumentException e) {
                        System.out.println("Request unchanged: " + e.getMessage());
                    }
                }
                case "8" -> {
                    List<String> ids=graph.nodes().stream().map(Node::id).sorted().toList();
                    for (int i=0;i<ids.size();i++) System.out.print(ids.get(i)+(i%8==7?"\n":"  "));
                    System.out.println();
                }
                default -> System.out.println("Please choose 1-8. Press Enter for the full comparison.");
            }
        }
    }

    private static String prompt(Scanner input, String label, String fallback) {
        System.out.print(label + " [" + fallback + "]: ");
        if (!input.hasNextLine()) throw new IllegalArgumentException("End of input during configuration");
        String value=input.nextLine().trim(); return value.isEmpty()?fallback:value;
    }

    private static Request configure(Scanner input, Request current) throws IOException {
        System.out.println("Presets: 270, 200, 400, baseline132, maze132; or enter a graph directory.");
        String selected=prompt(input,"Graph",current.directory().toString());
        String directory=switch(selected) {
            case "270","200","400" -> "final-datasets/n"+selected+"/seed-3720/looped-varied";
            case "baseline132" -> "generated/open";
            case "maze132" -> "challenge-maze/open";
            default -> selected;
        };
        CampusGraph loaded=CampusCsvLoader.load(Path.of(directory));
        Set<String> ids=new HashSet<>(loaded.nodes().stream().map(Node::id).toList());
        String start=prompt(input,"Start node",ids.contains(current.start())?current.start():"O06");
        String goal=prompt(input,"Goal node",ids.contains(current.goal())?current.goal():"ART_EE");
        String mode=prompt(input,"Mode (STANDARD/AVOID_STAIRS)",current.mode().name());
        return new Request(Path.of(directory),start,goal,CampusGraph.Mode.valueOf(mode.toUpperCase(Locale.ROOT)));
    }
}
