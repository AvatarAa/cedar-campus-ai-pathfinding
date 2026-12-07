package cedar;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.Executors;

/**
 * Loopback-only HTTP adapter for the desktop UI. It reuses the existing Java
 * graph loader and search engine; it does not implement search in the frontend.
 */
public final class DesktopServer {
    private static final int[] SIZES = {132, 200, 270, 400};
    private static final String[] TOPOLOGIES = {"looped", "bottleneck"};
    private static final String[] COSTS = {"varied", "baseline"};
    private final Path root;
    private final Path assets;

    private DesktopServer(Path root, Path assets) {
        this.root = root.toAbsolutePath().normalize();
        this.assets = assets.toAbsolutePath().normalize();
    }

    public static void main(String[] args) throws Exception {
        Path root = Path.of(".");
        Path assets = Path.of("desktop/dist");
        int port = 0;
        for (int i = 0; i < args.length; i++) {
            if (i + 1 >= args.length) throw new IllegalArgumentException("Missing value for " + args[i]);
            switch (args[i]) {
                case "--root" -> root = Path.of(args[++i]);
                case "--assets" -> assets = Path.of(args[++i]);
                case "--port" -> port = Integer.parseInt(args[++i]);
                default -> throw new IllegalArgumentException("Unknown option: " + args[i]);
            }
        }
        if (port < 0 || port > 65535) throw new IllegalArgumentException("Invalid port");
        DesktopServer app = new DesktopServer(root, assets);
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", port), 0);
        server.createContext("/", app::handle);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println("CEDAR_READY " + server.getAddress().getPort());
        System.out.flush();
    }

    private void handle(HttpExchange exchange) throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                sendJson(exchange, 405, obj("error", "Only GET is supported"));
                return;
            }
            String path = exchange.getRequestURI().getPath();
            Map<String, String> q = query(exchange.getRequestURI().getRawQuery());
            switch (path) {
                case "/api/health" -> sendJson(exchange, 200, obj("status", "ok", "engine", "java"));
                case "/api/datasets" -> sendJson(exchange, 200, datasets());
                case "/api/graph" -> sendJson(exchange, 200, graph(q.getOrDefault("dataset", "270-looped-varied")));
                case "/api/search" -> sendJson(exchange, 200, search(q, false));
                case "/api/compare" -> sendJson(exchange, 200, search(q, true));
                default -> {
                    if (path.startsWith("/api/")) sendJson(exchange, 404, obj("error", "Unknown API endpoint"));
                    else serveAsset(exchange, path);
                }
            }
        } catch (IllegalArgumentException e) {
            sendJson(exchange, 400, obj("error", e.getMessage()));
        } catch (Exception e) {
            System.err.println("Desktop API error: " + e);
            sendJson(exchange, 500, obj("error", "Unable to process this request"));
        } finally {
            exchange.close();
        }
    }

    private List<Object> datasets() {
        List<Object> list = new ArrayList<>();
        for (int size : SIZES) for (String topology : TOPOLOGIES) for (String cost : COSTS) {
            String id = size + "-" + topology + "-" + cost;
            if (Files.isRegularFile(directory(id).resolve("nodes.csv"))) {
                list.add(obj("id", id, "size", size, "topology", topology,
                        "costProfile", cost, "label", size + " nodes · " + topology + " · " + cost));
            }
        }
        return list;
    }

    private Path directory(String id) {
        // Never interpret user input as a filesystem path.
        String[] parts = id.split("-");
        if (parts.length != 3) throw new IllegalArgumentException("Unknown dataset");
        int size;
        try { size = Integer.parseInt(parts[0]); }
        catch (NumberFormatException e) { throw new IllegalArgumentException("Unknown dataset"); }
        if (Arrays.stream(SIZES).noneMatch(n -> n == size) ||
                !Arrays.asList(TOPOLOGIES).contains(parts[1]) ||
                !Arrays.asList(COSTS).contains(parts[2])) {
            throw new IllegalArgumentException("Unknown dataset");
        }
        Path result = root.resolve("final-datasets/n" + size + "/seed-3720/" + parts[1] + "-" + parts[2]).normalize();
        if (!result.startsWith(root)) throw new IllegalArgumentException("Invalid dataset");
        return result;
    }

    private Object graph(String id) throws IOException {
        Path dir = directory(id);
        CampusGraph graph = CampusCsvLoader.load(dir);
        Map<String, double[]> schematic = schematicCoordinates(dir.resolve("nodes.csv"));
        List<Object> nodes = new ArrayList<>();
        for (Node n : graph.nodes()) {
            double[] xy = schematic.getOrDefault(n.id(), new double[]{n.xMetres(), n.yMetres()});
            nodes.add(obj("id", n.id(), "name", n.name(), "building", n.building(),
                    "floor", n.floor(), "kind", n.kind(), "x", xy[0], "y", xy[1]));
        }
        List<Object> edges = new ArrayList<>();
        for (Edge e : graph.edges()) {
            edges.add(obj("id", e.id(), "from", e.from(), "to", e.to(),
                    "type", e.type(), "open", e.open(), "costSeconds", e.costMillis() / 1000.0));
        }
        String start = graph.nodes().stream().anyMatch(n -> n.id().equals("O23")) ? "O23" : graph.nodes().iterator().next().id();
        String goal = graph.nodes().stream().anyMatch(n -> n.id().equals("X100")) ? "X100" :
                graph.nodes().stream().reduce((a, b) -> b).orElseThrow().id();
        return obj("dataset", id, "nodeCount", nodes.size(), "edgeCount", edges.size(),
                "defaultStart", start, "defaultGoal", goal, "nodes", nodes, "edges", edges);
    }

    private Object search(Map<String, String> q, boolean compare) throws IOException {
        String id = q.getOrDefault("dataset", "270-looped-varied");
        CampusGraph graph = CampusCsvLoader.load(directory(id));
        String start = required(q, "start");
        String goal = required(q, "goal");
        graph.node(start);
        graph.node(goal);
        CampusGraph.Mode mode = CampusGraph.Mode.valueOf(q.getOrDefault("mode", "STANDARD").toUpperCase(Locale.ROOT));
        double strength = Double.parseDouble(q.getOrDefault("strength", "1"));
        if (!Double.isFinite(strength) || strength < 0 || strength > 1)
            throw new IllegalArgumentException("Heuristic strength must be between 0 and 1");
        if (!compare) {
            SearchAlgorithms.Algorithm algorithm = SearchAlgorithms.Algorithm.valueOf(
                    q.getOrDefault("algorithm", "ASTAR").toUpperCase(Locale.ROOT));
            return result(SearchAlgorithms.search(graph, algorithm, start, goal, mode, Set.of(), strength));
        }
        List<Object> results = new ArrayList<>();
        for (SearchAlgorithms.Algorithm algorithm : SearchAlgorithms.Algorithm.values()) {
            results.add(result(SearchAlgorithms.search(graph, algorithm, start, goal, mode, Set.of(), strength)));
        }
        return obj("dataset", id, "start", start, "goal", goal, "mode", mode.name(),
                "measurement", "single search; runtime excludes graph loading", "results", results);
    }

    private static Object result(SearchResult r) {
        return obj("algorithm", r.algorithm(), "success", r.success(), "path", r.path(),
                "edgeIds", r.edgeIds(), "expandedNodeIds", r.expandedNodeIds(),
                "nodesExpanded", r.nodesExpanded(),
                "pathCostSeconds", r.pathCostMillis() == null ? null : r.pathCostMillis() / 1000.0,
                "runtimeMs", r.runtimeNanos() / 1_000_000.0);
    }

    private static String required(Map<String, String> q, String key) {
        String value = q.get(key);
        if (value == null || value.isBlank() || value.length() > 100)
            throw new IllegalArgumentException("Missing or invalid " + key);
        return value;
    }

    private static Map<String, String> query(String raw) {
        Map<String, String> result = new HashMap<>();
        if (raw == null || raw.isEmpty()) return result;
        if (raw.length() > 2048) throw new IllegalArgumentException("Query too long");
        for (String item : raw.split("&")) {
            String[] kv = item.split("=", 2);
            String key = URLDecoder.decode(kv[0], StandardCharsets.UTF_8);
            String value = kv.length == 2 ? URLDecoder.decode(kv[1], StandardCharsets.UTF_8) : "";
            result.put(key, value);
        }
        return result;
    }

    private static Map<String, double[]> schematicCoordinates(Path csv) throws IOException {
        List<String> lines = Files.readAllLines(csv, StandardCharsets.UTF_8);
        if (lines.isEmpty()) throw new IOException("Empty nodes.csv");
        List<String> headers = csvCells(lines.get(0));
        int id = headers.indexOf("id"), x = headers.indexOf("schematic_x"), y = headers.indexOf("schematic_y");
        Map<String, double[]> coordinates = new HashMap<>();
        if (id < 0 || x < 0 || y < 0) return coordinates;
        for (int i = 1; i < lines.size(); i++) {
            if (lines.get(i).isBlank()) continue;
            List<String> cells = csvCells(lines.get(i));
            coordinates.put(cells.get(id), new double[]{
                    Double.parseDouble(cells.get(x)), Double.parseDouble(cells.get(y))});
        }
        return coordinates;
    }

    private static List<String> csvCells(String line) {
        List<String> out = new ArrayList<>();
        StringBuilder cell = new StringBuilder();
        boolean quoted = false;
        for (int i = 0; i < line.length(); i++) {
            char c = line.charAt(i);
            if (c == '"') {
                if (quoted && i + 1 < line.length() && line.charAt(i + 1) == '"') { cell.append('"'); i++; }
                else quoted = !quoted;
            } else if (c == ',' && !quoted) { out.add(cell.toString()); cell.setLength(0); }
            else cell.append(c);
        }
        out.add(cell.toString());
        return out;
    }

    private void serveAsset(HttpExchange exchange, String requestPath) throws IOException {
        String name = requestPath.equals("/") ? "index.html" : requestPath.substring(1);
        Path file = assets.resolve(name).normalize();
        if (!file.startsWith(assets) || !Files.isRegularFile(file)) {
            sendJson(exchange, 404, obj("error", "Page not found"));
            return;
        }
        String contentType = name.endsWith(".html") ? "text/html; charset=utf-8" :
                name.endsWith(".js") ? "application/javascript; charset=utf-8" :
                name.endsWith(".css") ? "text/css; charset=utf-8" :
                name.endsWith(".svg") ? "image/svg+xml" : "application/octet-stream";
        byte[] bytes = Files.readAllBytes(file);
        exchange.getResponseHeaders().set("Content-Type", contentType);
        exchange.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        exchange.getResponseHeaders().set("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'");
        exchange.sendResponseHeaders(200, bytes.length);
        exchange.getResponseBody().write(bytes);
    }

    private static Map<String, Object> obj(Object... pairs) {
        Map<String, Object> map = new LinkedHashMap<>();
        for (int i = 0; i < pairs.length; i += 2) map.put((String) pairs[i], pairs[i + 1]);
        return map;
    }

    private static void sendJson(HttpExchange exchange, int status, Object value) throws IOException {
        byte[] bytes = json(value).getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        exchange.getResponseHeaders().set("Cache-Control", "no-store");
        exchange.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        exchange.sendResponseHeaders(status, bytes.length);
        exchange.getResponseBody().write(bytes);
    }

    private static String json(Object value) {
        if (value == null) return "null";
        if (value instanceof Boolean || value instanceof Number) return value.toString();
        if (value instanceof Map<?, ?> map) {
            List<String> fields = new ArrayList<>();
            for (var entry : map.entrySet()) fields.add(json(entry.getKey().toString()) + ":" + json(entry.getValue()));
            return "{" + String.join(",", fields) + "}";
        }
        if (value instanceof Iterable<?> values) {
            List<String> elements = new ArrayList<>();
            for (Object element : values) elements.add(json(element));
            return "[" + String.join(",", elements) + "]";
        }
        StringBuilder b = new StringBuilder("\"");
        for (char c : value.toString().toCharArray()) {
            switch (c) {
                case '"' -> b.append("\\\"");
                case '\\' -> b.append("\\\\");
                case '\n' -> b.append("\\n");
                case '\r' -> b.append("\\r");
                case '\t' -> b.append("\\t");
                default -> {
                    if (c < 32) b.append(String.format("\\u%04x", (int) c));
                    else b.append(c);
                }
            }
        }
        return b.append('"').toString();
    }
}
