package cedar;

public record Edge(String id, String from, String to, String type, long costMillis,
                   boolean open) { }
