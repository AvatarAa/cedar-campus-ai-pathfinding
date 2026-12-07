package cedar;

import java.io.IOException;
import java.nio.file.*;
import java.util.*;

/** Reads nodes.csv and edges.csv without third-party dependencies. */
public final class CampusCsvLoader {
    private CampusCsvLoader() { }
    public static CampusGraph load(Path directory) throws IOException {
        List<String> nodeLines = Files.readAllLines(directory.resolve("nodes.csv"));
        List<String> edgeLines = Files.readAllLines(directory.resolve("edges.csv"));
        if (nodeLines.isEmpty() || edgeLines.isEmpty()) throw new IOException("CSV file is empty in " + directory);
        Map<String, Integer> nh = header(nodeLines.get(0)), eh = header(edgeLines.get(0));
        List<Node> nodes = new ArrayList<>();
        for (int i = 1; i < nodeLines.size(); i++) if (!nodeLines.get(i).isBlank()) {
            List<String> c = parseCsv(nodeLines.get(i));
            nodes.add(new Node(get(c, nh, "id"), get(c, nh, "name"), get(c, nh, "building"),
                    Integer.parseInt(get(c, nh, "floor")), get(c, nh, "kind"),
                    Double.parseDouble(get(c, nh, "x_m")), Double.parseDouble(get(c, nh, "y_m")),
                    Double.parseDouble(get(c, nh, "z_m"))));
        }
        List<Edge> edges = new ArrayList<>();
        for (int i = 1; i < edgeLines.size(); i++) if (!edgeLines.get(i).isBlank()) {
            List<String> c = parseCsv(edgeLines.get(i));
            edges.add(new Edge(get(c, eh, "id"), get(c, eh, "from"), get(c, eh, "to"),
                    get(c, eh, "type"), Long.parseLong(get(c, eh, "cost_ms")),
                    Boolean.parseBoolean(get(c, eh, "open"))));
        }
        return new CampusGraph(nodes, edges);
    }
    private static Map<String, Integer> header(String line) {
        List<String> fields = parseCsv(line); Map<String, Integer> result = new HashMap<>();
        for (int i = 0; i < fields.size(); i++) result.put(fields.get(i).trim(), i);
        return result;
    }
    private static String get(List<String> row, Map<String, Integer> header, String key) {
        Integer i = header.get(key);
        if (i == null || i >= row.size()) throw new IllegalArgumentException("Missing CSV column: " + key);
        return row.get(i).trim();
    }
    private static List<String> parseCsv(String line) {
        List<String> out = new ArrayList<>(); StringBuilder cell = new StringBuilder(); boolean quoted = false;
        for (int i = 0; i < line.length(); i++) {
            char ch = line.charAt(i);
            if (ch == '"') {
                if (quoted && i + 1 < line.length() && line.charAt(i + 1) == '"') { cell.append('"'); i++; }
                else quoted = !quoted;
            } else if (ch == ',' && !quoted) { out.add(cell.toString()); cell.setLength(0); }
            else cell.append(ch);
        }
        out.add(cell.toString());
        if (quoted) throw new IllegalArgumentException("Unclosed quoted CSV field: " + line);
        return out;
    }
}
