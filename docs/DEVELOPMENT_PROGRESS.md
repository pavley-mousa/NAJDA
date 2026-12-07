# NAJDA — Development Progress

This is a compact milestone dashboard. The detailed task definitions and acceptance checks remain in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md), which is the single source of truth for task-level work.

## Milestone checklist

- [x] **Milestone 1 — Inspect existing project and structure.** Reviewed the GitHub repository, current documentation, dependency file, tests, simulation modules, and all four existing UI screens. Existing structure and UI identity are being preserved.
- [ ] **Milestone 2 — Complete documentation and data models.** Project scope and conceptual model are present. Data-model validation has been strengthened; configuration validation and its tests are now being added. Full-suite verification is still pending.
- [ ] **Milestone 3 — Probability and random-number generation.** Existing implementation is present; validation remains open.
- [ ] **Milestone 4 — Input modeling and patient generation.** Existing implementation is present; review remains open.
- [ ] **Milestone 5 — Ambulance simulation.** Existing implementation is present; correctness review remains open.
- [ ] **Milestone 6 — Hospital queueing simulation.** Existing implementation is present; resource-acquisition review remains open.
- [ ] **Milestone 7 — Hospital allocation engine.** Existing strategies are present; eligibility and load definitions remain under review.
- [ ] **Milestone 8 — Inventory simulation.** Existing implementation is present; edge-case review remains open.
- [ ] **Milestone 9 — Integrate the full SimPy engine.** A runnable engine exists; integration and end-to-end correctness checks remain open.
- [ ] **Milestone 10 — Metrics and output analysis.** KPI calculations exist; definitions and horizon accounting need correction.
- [ ] **Milestone 11 — Experiments, verification, and validation.** Replication and verification examples exist; broader validation remains open.
- [ ] **Milestone 12 — Connect the existing UI to simulation results.** The four-screen Streamlit UI is currently a labeled demonstration prototype and is not connected to the engine.
- [ ] **Milestone 13 — Final testing, documentation, and presentation.** Pending completion of the implementation milestones.

## Current focus

**Milestone 2 — Configuration and data-model validation**

Recent repository change:
- models.py: added validation for incident, patient, event, identifiers, timestamps, and numeric fields.
- tests/test_models.py: added validation coverage for the data records.
- config.py: configuration and network validation are being added.
- tests/test_config.py: configuration validation tests are being added.

## Verification record

- The previous local project snapshot was reported by the developer to have **28 passing tests**. This historical result predates the latest model and configuration changes.
- The latest changes have not yet been run through the complete local test suite.
- Do not mark a milestone complete until the relevant tests pass and its acceptance checks in the roadmap are satisfied.

From the repository root on Windows PowerShell, run:

~~~powershell
python -m pytest -v
~~~

After pulling repository changes, inspect the working tree before making further edits:

~~~powershell
git status -sb
~~~