# Experimental evaluation

## Controlled design

The evaluation crosses four graph sizes (132, 200, 270, 400), five geometry seeds (7, 42, 101, 2026, 3720), two connectivity profiles (looped and bottleneck), and two cost profiles (baseline and varied): **80 graph profiles**. For each profile, 100 ordered start–goal pairs are evaluated in two travel modes, with all three algorithms receiving identical inputs. This yields **16,000 matched problems and 48,000 algorithm runs**.

The five seeds produce five independent geometries per size; the four topology/cost interventions on each seed are *not* 80 independent campus samples. Runtime uses two warm-ups and seven measured runs per search, reported as a median. Synthetic edge weights model travel time; algorithm runtime is measured separately.

## Selected 270-node example

| Algorithm | Travel cost (s) | Expanded nodes |
| --- | ---: | ---: |
| UCS | 1482.5 | 230 |
| Greedy | 1555.6 | 24 |
| A* | 1482.5 | 202 |

Greedy's heuristic-only ordering can favor a short-looking direction that leads to a more expensive route. A* balances cost-so-far with estimated remaining cost. These values describe one deliberately selected instance.

## Aggregate comparison

The `results/summary/headline_summary.csv` table reports 500 matched whole-campus requests per algorithm and size for the looped, varied-cost condition. For the **270-node** cohort, mean expansions were **157.0** (UCS), **121.426** (A*), and **20.448** (Greedy); median runtimes were approximately **0.077**, **0.060**, and **0.013 ms**, respectively. Greedy's mean route cost was higher, so the lowest expansion count is not automatically the best solution.

![Scaling results](../assets/expansions_by_size.png)

The `results/summary/condition_effects.csv` table compares topology and cost interventions. At 270 nodes, in the whole-campus varied-cost cohort, Greedy was suboptimal in **65.2%** of looped cases and **24.4%** of bottleneck cases. This demonstrates that the effect of the heuristic depends on graph structure; it is not a universal property of every looped or bottleneck network.

## Correctness

The saved independent audit reports 48,000 checked algorithm rows and 32,000 UCS/A* optimality checks against a separate Python Dijkstra oracle, with no discrepancies. The Java test suite checks reconstruction, restrictions, cost accounting, and edge cases. Re-run tests locally for independent verification.

## Reproduction

All 80 generated input graph profiles and `final-datasets/manifest.csv` are included. Java 17+ and Python 3 are required for the full experiment and audit.

```bash
./build.sh
java -Xmx512m -cp build/classes cedar.Main self-test-all
java -Xmx512m -cp build/classes cedar.Main final-experiment final-datasets/manifest.csv final-results/search_results.csv
python scripts/audit_final_study.py
```

The experiment writes a large raw CSV (~40 MB), excluded from Git to keep the repository focused. The audit reads that file and regenerates the summaries in `final-results/`. Existing aggregate evidence is committed under `results/summary/` and a stratified raw sample is in `results/sample_search_runs.csv`.

The Python generator can recreate the graph profiles:

```bash
python scripts/generate_final_campus.py
python scripts/test_final_generation.py
```

Plotting scripts may require Matplotlib; the Java search engine does not.

## Interpretation limits

Changing size also changes the available endpoint population and network geometry, so whole-campus size trends alone do not isolate asymptotic complexity. Shared-core endpoint comparisons help distinguish additional exploration from changing route distances. The simulation is not calibrated to real pedestrian travel data, and measured sub-millisecond runtimes are sensitive to JVM and machine conditions.
