package cedar;

import java.util.List;

public record SearchResult(String algorithm, boolean success, List<String> path,
                           List<String> edgeIds, Long pathCostMillis,
                           int nodesExpanded, List<String> expandedNodeIds,
                           long runtimeNanos) { }
