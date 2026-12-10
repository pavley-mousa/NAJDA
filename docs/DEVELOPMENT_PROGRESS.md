# NAJDA — Development Progress

This is a compact milestone dashboard. The detailed task definitions and acceptance checks remain in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md), which is the single source of truth for task-level work.

## Milestone checklist

- [x] **Milestone 1 — Inspect existing project and structure.** Reviewed the GitHub repository, current documentation, dependency file, tests, simulation modules, and all four existing UI screens. Existing structure and UI identity are being preserved.
- [ ] **Milestone 2 — Complete documentation and data models.** Project scope and conceptual model are present. Data-model validation and configuration validation tests have been added. Full-suite verification must pass in GitHub Actions before this milestone can be accepted.
- [ ] **Milestone 3 — Probability and random-number generation.** Existing implementation is present; validation remains open.
- [ ] **Milestone 4 — Input modeling and patient generation.** Existing implementation is present; review remains open.
- [ ] **Milestone 5 — Ambulance simulation.** Existing implementation is present; correctness review remains open.
- [ ] **Milestone 6 — Hospital queueing simulation.** Existing implementation is present; resource-acquisition review remains open.
- [ ] **Milestone 7 — Hospital allocation engine.** Existing strategies are present; eligibility and load definitions remain under review.
- [ ] **Milestone 8 — Inventory simulation.** Existing implementation is present; edge-case review remains open.
- [ ] **Milestone 9 — Integrate the full SimPy engine.** A runnable engine exists; integration and end-to-end correctness checks remain open.
- [ ] **Milestone 10 — Metrics and output analysis.** KPI calculations exist; definitions and horizon accounting need correction.
- [ ] **Milestone 11 — Experiments, verification, and validation.** Replication and verification examples exist; broader validation remains open.
- [ ] **Milestone 12 — Build and integrate the React web dashboard.** React + TypeScript is approved as the final frontend, with FastAPI as a thin API over Python/SimPy. The current Streamlit prototype is transitional and will be removed after React feature parity and final tests.
- [ ] **Milestone 13 — Final testing, documentation, and presentation.** Pending completion of the implementation milestones.

## Accepted frontend decision

The project owner approved replacing Streamlit with React + TypeScript for the final dashboard. FastAPI will connect the frontend to the existing Python/SimPy engine. Keep the Streamlit prototype temporarily as a visual reference; do not remove it until React feature parity, API integration, and final checks pass.

## Current focus

**First gate — GitHub Actions automation, then Milestone 2 verification**

Execution order: CI → Models/Config → Probability/RNG → Input Modeling → Ambulance/Incident → Hospital Queues/Allocation → Inventory → Metrics → Experiments/Verification → FastAPI → React UI → remove transitional Streamlit → Final QA.

Recent repository change:
- models.py: added validation for incident, patient, event, identifiers, timestamps, and numeric fields.
- tests/test_models.py: added validation coverage for the data records.
- config.py: configuration and network validation have been added.
- tests/test_config.py: configuration validation tests have been added.

## Verification record

- The previous local project snapshot was reported by the developer to have **28 passing tests**. This historical result predates the latest model and configuration changes.
- GitHub Actions verification passed on commit `6cdbe9cb026b6cf51a65df70b06fde1344938b11` (run #4): dependency installation, the complete Pytest suite, and the CLI simulation smoke test all succeeded. This confirms the automated test gate is working for that commit.
- Do not mark a milestone complete until the relevant tests pass and its acceptance checks in the roadmap are satisfied.

### Test directly on GitHub

1. Open the repository and select **Actions**.
2. Choose **Python Tests**.
3. Open the latest run and inspect the **Python 3.11 / pytest** job.
4. A green check means the configured tests and CLI smoke test passed for that commit. Open the job to view individual test output.
5. To start a run manually, choose **Run workflow**, select `main`, and confirm.

From the repository root on Windows PowerShell, run:

~~~powershell
python -m pytest -v
~~~

After pulling repository changes, inspect the working tree before making further edits:

~~~powershell
git status -sb
~~~