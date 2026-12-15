# NAJDA — Development Progress

This is a compact milestone dashboard. The detailed task definitions and acceptance checks remain in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md), which is the single source of truth for task-level work.

## Milestone checklist

- [x] **Milestone 1 — Inspect existing project and structure.** Reviewed the GitHub repository, current documentation, dependency file, tests, simulation modules, and all four existing UI screens. Existing structure and UI identity are being preserved.
- [x] **Milestone 2 — Complete documentation and data models.** Project scope and conceptual model are present. Task 04.1–04.3 model validation, configuration checks, state transitions, guarded assignments, and cross-module identifier reconciliation are complete. Broader operational edge cases remain tracked in their runtime milestones.
- [x] **Milestone 3 — Probability and random-number generation.** Discrete and continuous distributions, PMF/PDF/CDF, theoretical and sample moments, parameter validation, named random streams, statistical checks, and reproducibility are complete.
- [x] **Milestone 4 — Input modeling.** Configured stochastic and fixed inputs are documented with rationale and parameter sources; generated sample summaries and KS/Chi-Square goodness-of-fit diagnostics are covered by tests.
- [ ] **Milestone 5 — Ambulance simulation.** Existing implementation is present; correctness review remains open.
- [ ] **Milestone 6 — Hospital queueing simulation.** Existing implementation is present; resource-acquisition review remains open.
- [ ] **Milestone 7 — Hospital allocation engine.** Existing strategies are present; eligibility and load definitions remain under review.
- [x] **Milestone 8 — Inventory simulation.** Periodic-review order-up-to inventory with structured audit-trail events, phase-ordered same-timestamp transitions, and zero-on-hand duration reporting is complete and verified.
- [ ] **Milestone 9 — Integrate the full SimPy engine.** A runnable engine exists; integration and end-to-end correctness checks remain open.
- [x] **Milestone 10 — Metrics and output analysis.** Population accounting, incident-based response time, censored counts, descriptive within-run statistics (replication inference retained for Task 11), interval utilization, and reconstructed queue-length series are complete and verified.
- [x] **Milestone 11 — Experiments, verification, and validation.** Configuration-preserving independent replications, strategy comparison with optional complete base configuration, replication-level Student-t inference, and warm-up-aware M/M/1 + M/M/c (Erlang-C) validation are complete and verified.
- [x] **Milestone 12 — Build and integrate the React web dashboard.** Task 12A FastAPI backend (`api/`, see `docs/API.md`) and Task 12B/12C React + TypeScript frontend (`frontend/`) are complete: five pages run real engine simulations through the API (DEMO fixture → live result), and the final visual acceptance gate against `docs/NAJDA Emergency Response Dashboard.png` passed (`frontend/screenshots/visual-acceptance/VISUAL_ACCEPTANCE.md`). Streamlit reached full parity and is being removed under Task 13.
- [ ] **Milestone 13 — Final testing, documentation, and presentation.** In progress: documentation reconciliation done, Streamlit removed after verified parity, academic report and presentation drafted; final results figures still to generate.

## Accepted frontend decision

The project owner approved replacing Streamlit with React + TypeScript for the final dashboard. FastAPI connects the frontend to the existing Python/SimPy engine. React reached full feature parity with the Streamlit prototype (same four screens plus About, API-connected), API integration and final frontend checks pass, and the visual acceptance gate is complete (`frontend/screenshots/visual-acceptance/`), so the Streamlit prototype and its dependencies (`streamlit`, `plotly`) are removed under Task 13.

## Current focus

**Next focus: Task 13 — final documentation, Streamlit removal, academic report, and presentation**

Execution order: CI → Models/Config → Probability/RNG → Input Modeling → Ambulance/Incident → Hospital Queues/Allocation → Inventory → Metrics → Experiments/Verification → FastAPI → React UI → remove transitional Streamlit → Final QA.

Recent repository change:
- models.py: validates patient event chronology, explicit patient-state transitions, assignment stages, and synchronized hospital-arrival fields.
- ambulance.py: validates ambulance trip-state transitions and patient assignment lifecycle.
- simulation.py and hospital.py: use guarded model methods instead of direct runtime state/assignment writes.
- tests/test_models.py, tests/test_ambulance.py, tests/test_hospital.py, and tests/test_integration.py: cover lifecycle transitions and cross-module identifier consistency.
- Task 04.1, Task 04.2, and Task 04.3 are complete; broader runtime behavior reviews remain open in Tasks 07–10.
- config.py and tests/test_config.py: configuration and network validation remain covered.
- Task 05 is complete: probability.py supports Bernoulli, Binomial, Poisson, Geometric, Uniform, Exponential, Normal (including explicit lower truncation), Triangular, and deterministic distributions.
- probability.py now evaluates PMF/PDF/CDF and theoretical means/variances; random_generator.py creates reproducible named streams independent of stream creation order.
- tests/test_probability.py and tests/test_random_generator.py verify parameter validation, known probability values, sample means/variances, truncation behavior, and seed/stream reproducibility.
- Task 06 is complete: input_modeling.py documents six configured stochastic inputs and the fixed experiment settings, provides safe sample summaries, a continuous-distribution KS diagnostic, and a categorical Chi-Square GOF diagnostic for priority/service PMFs.
- tests/test_input_modeling.py covers input provenance, empty/small/invalid samples, all configured continuous distributions, priority/service frequency checks, and low expected-frequency rejection.

## Verification record

- The previous local project snapshot was reported by the developer to have **28 passing tests**. This historical result predates the latest model and configuration changes.
- GitHub Actions verification passed on commit `6c1d165a91b3a99bf9d66bcf44b06e8e666f5bae` (run #7): **96 tests passed**, dependency installation succeeded, and the CLI simulation smoke test passed.
- The previous full-suite baseline on commit `72be6a3621e078c8a27259f262bdd0c382f4579b` (run #6) also passed.
- Task 04.3 code commit `f17adbaea995698a112388f18c5517115470718e` passed GitHub Actions run #9: **111 tests passed in 1.39s**, dependency installation succeeded, and the command-line simulation smoke test passed.
- Task 05 code and statistical tests passed GitHub Actions run #24 on commit `0880e06f738b12aba4d936bac5a226f142487a3e`: **200 tests passed in 15.07s**, dependency installation succeeded, and the command-line simulation smoke test passed.
- Task 06 code and input-modeling tests passed GitHub Actions run #36 on commit `4bbca1a590c44e511d3f437622ce7ec363a88020`: **259 tests passed in 17.06s**, dependency installation succeeded, and the command-line simulation smoke test passed.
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