# Cedar Campus Desktop — Phase 1

A local React interface backed by the original Java search algorithms. The desktop app uses Electron to launch a loopback-only Java HTTP service. No route-search logic is duplicated in JavaScript.

## Current capabilities

- Campus Navigator and Search Lab tabs
- Real CSV graph datasets, 132 / 200 / 270 / 400 nodes, looped/bottleneck, varied/baseline
- Select start and goal by dropdown or clicking the SVG graph
- UCS, Greedy Best-First Search and A* through the existing Java engine
- STANDARD and AVOID_STAIRS modes
- Route, expanded-node overlay, modeled travel time, node count and single-run execution time
- Side-by-side algorithm metrics for the same request

**Not yet implemented:** animation playback, drag-to-pan and zoom, installer validation, runtime bundling, edge-closure controls, accessibility testing, and production hardening.

## Local development

Prerequisites: Java 17+, Node.js 20+, npm.

From the repository root, build Java first:

Windows:
\`\`\`powershell
.\scripts\build.cmd
\`\`\`

macOS/Linux:
\`\`\`bash
./build.sh
\`\`\`

Then:
\`\`\`bash
cd desktop
npm install
npm run build
npm run desktop:dev
\`\`\`

Electron launches the local Java server automatically and displays the built frontend. To work with Vite hot reload, start the Java service separately on port 8765:

\`\`\`bash
java --add-modules jdk.httpserver -cp build/classes cedar.DesktopServer --port 8765
\`\`\`

Then run \`cd desktop && npm run dev\` and open http://127.0.0.1:5173.

## Packaging direction

A future Windows installer will use \`jlink\` to create a bundled Java runtime in \`desktop/resources/runtime\`, package a compiled \`cedar-server.jar\` in \`desktop/resources\`, and bundle \`desktop/dist\` plus \`final-datasets\`. The Electron configuration already declares these resource locations, but **do not publish an installer until the runtime and JAR are built and tested on a clean Windows machine**.

The local API binds only to 127.0.0.1, accepts allowlisted datasets, and uses JSON responses. The HTTP service has no authentication because it is designed for local use only; avoid exposing its port on a network.

## Architecture

Electron → loopback Java HTTP server → CampusCsvLoader / CampusGraph → SearchAlgorithms → SearchResult → React SVG.

API endpoints:
- \`GET /api/health\`
- \`GET /api/datasets\`
- \`GET /api/graph?dataset=270-looped-varied\`
- \`GET /api/search?dataset=270-looped-varied&start=O23&goal=X100&mode=STANDARD&algorithm=ASTAR\`
- \`GET /api/compare?dataset=270-looped-varied&start=O23&goal=X100&mode=STANDARD\`

## Next milestones

1. Add graph pan/zoom and search expansion playback.
2. Add explicit test coverage for the API and UI.
3. Bundle a Java runtime and produce a reproducible signed/unsigned Windows installer.
4. Test on a clean Windows laptop.
