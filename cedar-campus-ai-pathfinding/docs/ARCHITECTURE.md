# Architecture

![System architecture](../assets/system_architecture.png)

**Input model.** The project models a simulated campus as a weighted, undirected graph. Each state is a node. Actions traverse permitted edges. The objective is a feasible minimum-travel-time route from a selected start node to a goal node.

**Search pipeline.** `CampusCsvLoader` parses node/edge CSVs. `CampusGraph` constructs traversals and filters closed edges or stair edges in `AVOID_STAIRS` mode. `SearchAlgorithms` runs UCS, Greedy Best-First, or A* with a priority queue. The search code reconstructs the chosen route and returns a `SearchResult` with cost, expansion trace, and runtime. `DemoLauncher` exposes a console interface; `FinalStudy` executes repeatable comparisons.

**Heuristic.** The generated graphs use horizontal Euclidean distance divided by 2 m/s (expressed in milliseconds). Generated edge costs are lower-bounded by this estimate; the generator and test suite check consistency. Under these assumptions A* returns optimal costs, as validated against UCS and an independent Dijkstra implementation.

**Metrics.** `path_cost_ms` measures **simulated travel time**. `median_runtime_ns` measures **computer execution time**, excluding graph loading and plotting. `nodes_expanded` measures unique processed nodes, including the goal.

**Scope.** The campus geometry is synthetic. Crossing lines on the schematic are not implicit graph junctions. Routing restrictions are edge filters, not full physical accessibility guarantees.
