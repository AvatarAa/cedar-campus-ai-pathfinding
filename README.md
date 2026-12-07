# Cedar Campus — AI Pathfinding & Search Analysis

A Java-based route-planning and benchmarking system for weighted, simulated campus networks. It implements **Uniform Cost Search (UCS)**, **Greedy Best-First Search**, and **A*** and compares their solution quality, search effort, and runtime across different graph structures and travel constraints.

![270-node campus network](assets/campus_270.png)

## Desktop preview

![Cedar Campus desktop interface — Find Your Own Way](assets/cedar-desktop-preview.webp)

The desktop interface combines a **Campus Navigator** and **Search Lab** with the existing Java pathfinding engine. See [desktop setup instructions](desktop/README.md) to run the application locally.

## Highlights

- **Three search strategies:** UCS prioritizes accumulated cost `g(n)`, Greedy prioritizes heuristic estimate `h(n)`, and A* prioritizes `g(n) + h(n)`.
- **Configurable networks:** 132, 200, 270, and 400 nodes; looped versus bottleneck topology; baseline versus varied edge costs; `STANDARD` and `AVOID_STAIRS` travel modes.
- **Reproducible experiments:** 5 geometry seeds, 80 graph profiles, and 16,000 matched search problems evaluated across 3 algorithms (48,000 recorded runs in the original evaluation).
- **Verification:** Path validity, route-cost summation, reachability, and UCS/A* optimality comparisons against an independent Dijkstra oracle.
- **Interactive command-line demo:** Select a graph, start/goal, mode, or algorithm without modifying the source.

## Example result

The default **270-node** network (`O23 → X100`, `STANDARD`, looped topology with varied costs) produces:

| Algorithm | Modeled travel time | Nodes expanded |
| --- | ---: | ---: |
| UCS | 1,482.5 s | 230 |
| Greedy | 1,555.6 s | 24 |
| A* | 1,482.5 s | 202 |

Greedy explores fewer nodes but returns a route **73.1 seconds longer** on this request. A* matches UCS's minimum modeled cost while expanding **28 fewer nodes**. This is a selected example, not a universal ranking. Execution times vary by machine and workload.

![Search comparison](assets/search_comparison.png)

## Quick start

**Requirements:** JDK 17 or newer. The Java search engine uses no third-party libraries. Python 3 is optional for graph generation and analysis; plotting uses Matplotlib.

### Windows (PowerShell / Command Prompt)

From the repository root:

```powershell
.\scripts\run.cmd demo
.\scripts\run.cmd menu
.\scripts\run.cmd self-test-all
```

You can also open the folder in VS Code, select **Run and Debug → Cedar Campus — Full AI Demonstration**, and press **F5**. Use **Interactive Menu** to change scenarios.

Java is resolved from `CEDAR_JAVA_HOME`, then `JAVA_HOME`, then your `PATH`. No machine-specific JDK directory is committed.

### macOS / Linux

```bash
./scripts/run.sh demo
./scripts/run.sh menu
./scripts/run.sh self-test-all
```

To run a specific graph:

```bash
./scripts/run.sh demo final-datasets/n200/seed-3720/looped-varied O06 X050 STANDARD
```

For the interactive menu, choose `7` to change graph/start/goal/mode, `4` to compare all algorithms, `5` to run tests, and `8` to list available node IDs. **`O06` starts with the letter O**, not the digit zero.

## Project structure

```text
src/main/java/cedar/    Java graph model, algorithms, demo, experiments, tests
scripts/                CLI wrappers, Python generation, audit and plotting
final-datasets/         Reproducible graph inputs for all 80 profiles
generated/              Original baseline fixtures
challenge-*/            Structural test fixtures
diagnostics/            Designed edge and failure cases
assets/                 Selected campus diagrams and experiment charts
results/                Aggregated results and representative raw search rows
docs/                   Design and experimental methodology
```

## Architecture

`CampusCsvLoader` loads graph nodes and weighted edges → `CampusGraph` applies routing constraints → `SearchAlgorithms` executes UCS, Greedy, or A* → `SearchResult` stores the route and metrics → `DemoLauncher` and `FinalStudy` present results and run controlled experiments.

See [architecture](docs/ARCHITECTURE.md) and [experiments](docs/EXPERIMENTS.md).

## Reproducing the evaluation

All 80 input profiles and the manifest are committed. To regenerate the complete 48,000-row dataset:

```bash
./build.sh
java -Xmx512m -cp build/classes cedar.Main final-experiment final-datasets/manifest.csv final-results/search_results.csv
```

Then run the independent audit:

```bash
python scripts/audit_final_study.py
```

The audit reads `final-results/search_results.csv` after the experiment generates it. The raw ~40 MB CSV is deliberately omitted from Git history; the repository includes aggregate tables and a representative sample.

## Limitations

- The campus is **synthetic**, not a geospatially accurate map or a real-time navigation service.
- `AVOID_STAIRS` removes stair edges but does **not** certify wheelchair accessibility.
- A* optimality relies on the generator's verified consistent, admissible heuristic and nonnegative edge costs; arbitrary user graphs require their own checks.
- Timing on small graphs is noisy. Interpret runtime together with path cost and nodes expanded.

## Technology

Java 17+, Python 3, CSV/JSON graph datasets, Matplotlib (optional plotting), VS Code (optional).
