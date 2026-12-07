# Cedar Campus — Cosmic Exploration design direction

## Intent

Cedar Campus should feel like a cinematic exploration interface, not a generic administration dashboard. The visual language combines high-contrast comic-book editorial composition, cosmic cartography, luminous route trails, and oversized display typography. The inspiration is conceptual; the application does not reuse third-party comic characters, screenshots, or artwork.

## Visual system

- **Canvas:** near-black \`#05070e\` and navy \`#0d111d\`.
- **Typography:** oversized condensed headlines with Impact / Arial Black system fallbacks; Segoe UI for controls and explanatory text.
- **Primary action:** electric citron \`#efff80\`, reserved for search actions, selected navigation, and origin markers.
- **Route:** luminous cyan \`#8be8ff\`, used for selected paths and comparison emphasis.
- **Destination:** coral \`#ff829c\`.
- **Data:** pale silver \`#f4f5f9\` with desaturated blue-gray annotations.
- **Atmosphere:** CSS-generated starfields, orbital linework, a stylized sun, and subtle gradients. No external image dependencies.

## Screen hierarchy

1. **Header:** Cedar wordmark, Navigator / Search Lab tabs, local-engine status.
2. **Editorial hero:** “FIND YOUR OWN WAY.” + one-line explanation of the algorithmic experiment.
3. **Left / route control:** dataset, origin, destination, travel mode, algorithm, primary search action.
4. **Center / constellation:** the actual graph from CSV, with origin/destination markers, expanded nodes and luminous route.
5. **Right / signal readout:** travel cost, nodes expanded, runtime, route trace, and a concise algorithm interpretation.
6. **Search Lab extension:** selectable UCS / Greedy / A* metric cards beneath the graph.

## UX rules

- Visual metaphors must not obscure what the graph represents: it is a **synthetic campus**, not astronomical or real-world map data.
- Data must come from the Java search engine; the frontend does not compute search results.
- Never substitute decorative glow for a legible state indicator. Labels, numbers and controls retain sufficient contrast.
- The design should remain usable on smaller windows and with reduced-motion preferences.
- The sun/orbit illustration is decorative; it must not receive keyboard focus or compete with the network.
- The starfield and hero do not represent algorithm results; only the graph's highlighted edges and nodes do.

## Scope of this revision

This is a visual redesign of the Phase 1 React/Electron frontend. Search algorithms, dataset loading, API contracts and packaging direction are unchanged. Pan/zoom, step-by-step playback and installer validation remain future implementation milestones.
