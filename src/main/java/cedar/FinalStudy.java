package cedar;

import java.io.*;
import java.nio.file.*;
import java.util.*;

/** Size-independent validation and balanced, repeated Java search experiments. */
public final class FinalStudy {
    private record Config(int size, long seed, String topology, String cost, Path directory) { }
    private record Request(int id, String cohort, String start, String goal) { }
    private static int passed;
    private FinalStudy() { }

    private static List<Config> configurations(Path manifest) throws IOException {
        List<Config> result = new ArrayList<>();
        for (String line : Files.readAllLines(manifest).subList(1, Files.readAllLines(manifest).size())) {
            if (line.isBlank()) continue;
            String[] c = line.split(",", -1);
            result.add(new Config(Integer.parseInt(c[0]), Long.parseLong(c[1]), c[2], c[3], Path.of(c[4])));
        }
        if (result.isEmpty()) throw new IllegalArgumentException("Empty study manifest");
        return result;
    }

    private static List<Request> requests(Config c) throws IOException {
        List<Request> result = new ArrayList<>();
        List<String> lines = Files.readAllLines(c.directory().resolve("requests.csv"));
        for (String line : lines.subList(1, lines.size())) {
            if (line.isBlank()) continue;
            String[] r = line.split(",", -1);
            result.add(new Request(Integer.parseInt(r[0]), r[1], r[2], r[3]));
        }
        return result;
    }

    public static void experiment(Path manifest, Path output) throws IOException {
        List<Config> configs = configurations(manifest);
        // Fixed randomized block order avoids always timing the largest graphs last.
        Collections.shuffle(configs, new Random(20261205));
        Files.createDirectories(output.toAbsolutePath().getParent());
        long rows = 0;
        try (BufferedWriter w = Files.newBufferedWriter(output)) {
            w.write("graph_size,graph_seed,topology,cost_profile,graph_dir,request_id,cohort,request_seed,mode,start,goal,algorithm,heuristic_scale,closed_edges,success,path_cost_ms,nodes_expanded,median_runtime_ns,path_nodes,path_edges,expanded_node_ids\n");
            for (Config c : configs) {
                CampusGraph graph = CampusCsvLoader.load(c.directory());
                List<Request> requests = requests(c);
                for (Request r : requests) for (CampusGraph.Mode mode : CampusGraph.Mode.values()) {
                    List<SearchAlgorithms.Algorithm> order = new ArrayList<>(List.of(SearchAlgorithms.Algorithm.values()));
                    Collections.shuffle(order, new Random(c.seed() * 101 + r.id() * 7L + mode.ordinal()));
                    Map<SearchAlgorithms.Algorithm, List<Long>> times = new EnumMap<>(SearchAlgorithms.Algorithm.class);
                    Map<SearchAlgorithms.Algorithm, SearchResult> results = new EnumMap<>(SearchAlgorithms.Algorithm.class);
                    for (SearchAlgorithms.Algorithm a : order) times.put(a, new ArrayList<>());
                    for (int repeat = 0; repeat < 9; repeat++) {
                        Collections.rotate(order, 1);
                        for (SearchAlgorithms.Algorithm a : order) {
                            SearchResult attempt = SearchAlgorithms.search(graph, a, r.start(), r.goal(), mode, Set.of(), 1.0);
                            if (repeat >= 2) {
                                times.get(a).add(attempt.runtimeNanos());
                                results.putIfAbsent(a, attempt);
                            }
                        }
                    }
                    for (SearchAlgorithms.Algorithm a : SearchAlgorithms.Algorithm.values()) {
                        SearchResult out = results.get(a);
                        List<Long> measured = times.get(a); Collections.sort(measured);
                        writeRow(w, ""+c.size(), ""+c.seed(), c.topology(), c.cost(), c.directory().toString(),
                                ""+r.id(), r.cohort(), "graph-seed/final-requests-v1", mode.name(), r.start(), r.goal(),
                                a.name(), "1.0", "", ""+out.success(), out.success()?""+out.pathCostMillis():"",
                                ""+out.nodesExpanded(), ""+measured.get(3), String.join(";",out.path()),
                                String.join(";",out.edgeIds()), String.join(";",out.expandedNodeIds()));
                        rows++;
                    }
                }
                w.flush();
                System.out.println("Measured " + c.directory() + ": " + requests.size() + " pairs x 2 modes x 3 algorithms");
            }
        }
        System.out.println("Final study complete: " + rows + " measured rows, 2 warm-ups + 7 measurements per row.");
    }

    private static void writeRow(BufferedWriter w, String... values) throws IOException {
        for (int i=0;i<values.length;i++) {
            if (i>0) w.write(',');
            w.write('"'); w.write(values[i].replace("\"", "\"\"")); w.write('"');
        }
        w.newLine();
    }

    private static void check(boolean condition, String name) {
        if (!condition) throw new AssertionError("Final tests: " + passed + " passed, 1 failure: " + name);
        passed++;
    }

    private static int reachable(CampusGraph g, CampusGraph.Mode mode) {
        Set<String> seen=new HashSet<>(); Deque<String> todo=new ArrayDeque<>(); todo.add("O06");
        while (!todo.isEmpty()) {
            String u=todo.removeFirst(); if (!seen.add(u)) continue;
            for (CampusGraph.Traversal t:g.neighbours(u,mode,Set.of())) if (!seen.contains(t.node().id())) todo.add(t.node().id());
        }
        return seen.size();
    }

    private static boolean valid(CampusGraph g, SearchResult r, String start, String goal, CampusGraph.Mode mode, Set<String> closed) {
        if (r.nodesExpanded()>g.nodes().size() || r.nodesExpanded()!=r.expandedNodeIds().size()
                || new HashSet<>(r.expandedNodeIds()).size()!=r.nodesExpanded()) return false;
        if (!r.success()) return r.path().isEmpty() && r.edgeIds().isEmpty() && r.pathCostMillis()==null;
        if (r.path().isEmpty() || !r.path().get(0).equals(start) || !r.path().get(r.path().size()-1).equals(goal)
                || r.path().size()!=r.edgeIds().size()+1) return false;
        long cost=0;
        for (int i=0;i<r.edgeIds().size();i++) {
            Edge e=g.edge(r.edgeIds().get(i)); String u=r.path().get(i),v=r.path().get(i+1);
            if (!(e.from().equals(u)&&e.to().equals(v) || e.to().equals(u)&&e.from().equals(v))) return false;
            if (!e.open() || closed.contains(e.id()) || mode==CampusGraph.Mode.AVOID_STAIRS&&e.type().equalsIgnoreCase("stairs")) return false;
            cost+=e.costMillis();
        }
        return Objects.equals(cost,r.pathCostMillis());
    }

    public static void selfTest(Path manifest) throws IOException {
        passed=0; List<Config> configs=configurations(manifest);
        for (Config c:configs) {
            CampusGraph g=CampusCsvLoader.load(c.directory());
            check(g.nodes().size()==c.size(),"node count "+c.directory());
            check(g.edges().stream().allMatch(e->e.costMillis()>0),"strictly positive costs");
            check(reachable(g,CampusGraph.Mode.STANDARD)==c.size(),"STANDARD connectivity");
            check(reachable(g,CampusGraph.Mode.AVOID_STAIRS)==c.size(),"AVOID_STAIRS connectivity");
            boolean consistent=true;
            for (Node goal:g.nodes()) {
                if (g.heuristicMillis(goal.id(),goal.id(),1)!=0) consistent=false;
                for (Edge e:g.edges()) {
                    double a=g.heuristicMillis(e.from(),goal.id(),1),b=g.heuristicMillis(e.to(),goal.id(),1);
                    if (Math.abs(a-b)>e.costMillis()+1e-7) consistent=false;
                }
            }
            check(consistent,"exhaustive all-goal heuristic consistency");
            List<Request> requests=requests(c);
            check(requests.size()==100 && requests.stream().map(r->r.start()+":"+r.goal()).distinct().count()==100,"100 distinct requests");
            List<Request> sampled=new ArrayList<>(requests.subList(0,5));
            sampled.addAll(requests.subList(50,55));
            for (Request r:sampled) for (CampusGraph.Mode mode:CampusGraph.Mode.values()) {
                List<SearchResult> results=new ArrayList<>();
                for (SearchAlgorithms.Algorithm a:SearchAlgorithms.Algorithm.values()) {
                    SearchResult result=SearchAlgorithms.search(g,a,r.start(),r.goal(),mode,Set.of(),1);
                    check(result.success() && valid(g,result,r.start(),r.goal(),mode,Set.of()),"valid reachable path, cost, restriction and termination");
                    results.add(result);
                }
                check(Objects.equals(results.get(0).pathCostMillis(),results.get(2).pathCostMillis()),"UCS/A* optimal-cost agreement");
                check(results.get(1).pathCostMillis()>=results.get(0).pathCostMillis(),"Greedy cannot beat UCS optimum");
            }
            SearchResult same=SearchAlgorithms.search(g,SearchAlgorithms.Algorithm.ASTAR,"O06","O06",CampusGraph.Mode.STANDARD,Set.of(),1);
            check(same.success() && same.pathCostMillis()==0 && same.path().equals(List.of("O06")),"start equals goal");
        }
        CampusGraph test=new CampusGraph(List.of(new Node("S","S","",1,"",0,0,0),new Node("A","A","",2,"",0,0,3.5),
                new Node("G","G","",2,"",20,0,3.5),new Node("U","isolated","",0,"",50,0,0)),
                List.of(new Edge("stairs","S","A","stairs",20000,true),new Edge("lift","S","A","elevator",30000,true),
                        new Edge("walk","A","G","corridor",20000,true)));
        for (SearchAlgorithms.Algorithm a:SearchAlgorithms.Algorithm.values()) {
            SearchResult avoided=SearchAlgorithms.search(test,a,"S","G",CampusGraph.Mode.AVOID_STAIRS,Set.of(),1);
            check(avoided.success() && avoided.edgeIds().contains("lift") && !avoided.edgeIds().contains("stairs")
                    && valid(test,avoided,"S","G",CampusGraph.Mode.AVOID_STAIRS,Set.of()),"avoid stairs uses elevator");
            SearchResult outage=SearchAlgorithms.search(test,a,"S","G",CampusGraph.Mode.AVOID_STAIRS,Set.of("lift"),1);
            check(!outage.success() && valid(test,outage,"S","G",CampusGraph.Mode.AVOID_STAIRS,Set.of("lift")),"closed elevator makes goal unreachable");
            SearchResult unreachable=SearchAlgorithms.search(test,a,"S","U",CampusGraph.Mode.STANDARD,Set.of(),1);
            check(!unreachable.success() && unreachable.nodesExpanded()==3 && valid(test,unreachable,"S","U",CampusGraph.Mode.STANDARD,Set.of()),"unreachable goal terminates");
        }
        System.out.println("Final size-independent self-test passed: " + passed + " checks over " + configs.size() + " graphs; failures: 0.");
    }
}
