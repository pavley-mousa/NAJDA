# NAJDA — Final Visual Acceptance Gate

**Reference (single source of truth):** `docs/NAJDA Emergency Response Dashboard.png`
(1536×1024, four screens). No substitute reference was used.

**Actual captures:** live React app after a genuine UI run (seed 42, defaults),
1440×1800 viewport, saved as `actual-<screen>.png` beside this file.

**Comparison boards:** `comparison-<screen>.png` (reference left, actual right,
both scaled to 750 px wide) and `comparison-all-stacked.png`.

Extracted reference screens: `ref-command-center.png` 750×470,
`ref-live-map.png` 746×470, `ref-hospital-network.png` 750×374,
`ref-simulation-results.png` 746×374.

## Fixes applied during this gate (genuine deviations only)

1. **Simulated-time format** — sidebar footer and all simulated clocks now use
   `HH:MM:SS` (e.g. `02:00:00`), matching the reference footer (`00:42:17`)
   instead of the previous `120:00`.
2. **Command Center KPI icon** — "Patients in Transit" now uses the bed icon
   shown in the reference (was a generic users icon).
3. **Map detail panel** — Distance / Available treatment spaces / Current load
   rows now carry the reference's row icons (pin / bed / users) and appear in
   the reference order; Assigned Cases are boxed case rows like the reference.
4. **Results Summary success strip** — the green
   "✓ Simulation Completed Successfully!" strip now also appears at the bottom
   of the Results Summary panel, as in the reference Simulation screen.

## Per-screen comparison

### Command Center
- Layout: sidebar + 4 KPI cards + donut/Event Feed row + performance/outcome
  row — same composition and order as the reference.
- Colors/icons: pastel KPI tints, colored KPI icons, donut palette, navy
  sidebar gradient all match the reference family.
- Accepted differences: KPI values/labels are real engine outputs (36 generated
  patients, not the reference's invented 12/8/27/1 or ↑ trend deltas); donut
  segments are the engine's Critical/High/Normal priorities (not invented
  severity labels); the header chip reads "Live simulation result" instead of
  the reference's "Simulation Running" with Pause/Stop buttons (no fake
  controls — the run is a completed batch simulation); System Performance is a
  single-series cumulative-waiting chart (no dual-axis %/min mixing, no
  invented utilization time-series); On Track status is inside the Run Outcome
  panel rather than a separate card.

### Live Operations Map
- Layout: street-style schematic map with river/roads, status-colored hospital
  pins, incident marker, route lines, zoom controls, legend, and right detail
  panel with Assigned Cases and View Details — same composition as reference.
- Accepted differences: backdrop is a stylized schematic over the synthetic km
  grid, explicitly labelled "Synthetic coordinates — not a geographic map"
  (no fake GPS/geography); ambulance markers show end-of-run positions only
  (no road movement/ETA — separate future task); Assigned Cases show patient,
  ambulance and "in transit" (no invented ETA minutes); legend sits top-right
  because bottom corners would cover the H2/H3 pins at their real coordinates;
  hospital names/distances/loads are real engine values.

### Hospital Network
- Layout: three hospital cards with H-badge, status pill and capacity rows,
  waiting-by-priority bars, queues/utilization tabs, and a details panel —
  same composition as the reference.
- Accepted differences: card rows say "Treatment spaces available" (not
  "Beds Available") and inventory is "In Stock"/"Shortage Recorded" (not the
  reference's OK/Low) per the honesty rules already established for this
  screen; priority labels are Critical/High/Normal; the details panel is a
  functional superset of the reference's compact panel (scrolls).

### Simulation & Results
- Layout: Scenario Configuration | Allocation Strategies | Average Waiting
  Time chart, then Hospital Utilization + Results Summary with success strip —
  same composition as the reference.
- Accepted differences: form fields are the approved engine inputs (seed,
  patient count, fleet size, horizon) with steppers/presets, not the
  reference's Incident Volume/Hospital Capacity dropdowns; strategy
  descriptions stay visible under each option (explainability); the waiting
  chart shows the selected run's real cumulative series only (the reference's
  three decaying curves are invented shapes, and Run keeps its one-run
  contract); utilization bars are grouped by resource per hospital (the
  reference's grouping is ambiguous); summary tiles are Avg Waiting /
  Ambulance Utilization / Completion Rate from real KPIs.

## Global differences (all screens)
- Navigation keeps the five approved pages with full labels; the reference
  image itself is inconsistent (7 items, truncated labels in one panel,
  a non-functional Settings entry) and restructuring navigation was out of
  scope for this gate.
- Page density: the reference panels are compact fitted screens; the actual
  app is designed for a 1440 px viewport and scrolls. Typography, spacing and
  the navy/blue/teal palette match the reference family at that viewport.

## Verification
- `npm run typecheck` — passes.
- `npm test` — 35/35 tests pass (live API integration preserved unchanged).
- `npm run build` — passes.
- Live UI run re-verified after the fixes: DEMO → Live transition intact on
  all four screens plus About.

## Freeze statement
The frontend is frozen at this accepted state. No further visual changes
except defect fixes. Next step: Task 13 (final documentation).
