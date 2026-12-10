# NAJDA — Development Roadmap

**Purpose:** One source of truth for detailed implementation tasks, progress status, and acceptance checks.  
**Working mode:** Solo developer, incremental delivery.  
**Rule:** A task is marked complete only after its acceptance checks pass.  
**Progress dashboard:** See [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md) for the compact milestone checklist. This roadmap remains the detailed task tracker; the dashboard does not duplicate acceptance criteria.

## Progress summary

| Task | Workstream | Status |
|---|---|---|
| 01 | Project scope and problem definition | Complete |
| 02 | Conceptual system model | Complete |
| 03 | Python environment and repository setup | Complete |
| 04 | Data models and configuration | Implemented; validation review and full-suite verification ongoing |
| 05 | Probability and random-number generation | Implemented; validation ongoing |
| 06 | Input modeling | Partially implemented |
| 07 | Incident generation and ambulance dispatch | Implemented; correctness fixes required |
| 08 | Hospital queues and allocation | Implemented; correctness fixes required |
| 09 | Inventory and replenishment | Implemented; edge-case review required |
| 10 | Metrics and output analysis | Implemented; metric definitions require correction |
| 11 | Experiments, verification, and validation | Partially implemented |
| 12 | UI integration with the simulation engine | UI prototype only; integration pending |
| 13 | Final documentation, report, and presentation | Pending |

The previous local test baseline reported by the developer was **28 tests passed**. That historical result is not treated as current verification. The GitHub Actions workflow is now the repeatable test gate for new commits.

---

## Task 01 — Project Scope and Problem Definition

**Course alignment:** Chapter 1  
**Status:** Complete

Deliverables:
- Define the emergency-response problem and research question.
- Set project objectives and boundaries.
- Distinguish fictional/synthetic inputs from real-world facts.
- Document limitations and responsible-use constraints.

Acceptance checks:
- docs/PROJECT_SCOPE.md exists.
- The model is clearly identified as an academic simulation.
- No real hospital performance or patient outcome is claimed.

## Task 02 — Conceptual System Model

**Course alignment:** Chapter 1  
**Status:** Complete

Deliverables:
- Define entities, attributes, activities, resources, queues, state variables, and events.
- Define the system boundary and environment.
- Document the patient flow and allocation rules.
- Record initial assumptions and model inputs/outputs.

Acceptance checks:
- docs/SYSTEM_MODEL.md contains the conceptual model.
- Patient flow and resource interactions are internally consistent.
- Deferred features are clearly separated from the initial model.

## Task 03 — Environment and Repository Setup

**Course alignment:** Development foundation  
**Status:** Complete

Deliverables:
- Python virtual environment.
- Root dependency file.
- Git repository and ignore rules.
- SimPy import and environment test.

Acceptance checks:
- Required packages import successfully.
- Virtual environments and secrets are excluded from Git.
- GitHub main is synchronized with the local working tree.

## Task 04 — Data Models and Configuration

**Course alignment:** Chapter 1  
**Status:** Implemented; validation review and full-suite verification ongoing

Files:
- models.py
- config.py
- tests/test_models.py
- tests/test_config.py

Work:
- Represent Incident, Patient, Ambulance, Hospital, and event records.
- Keep capacities, distributions, fleet size, and experiment parameters configurable.
- Validate invalid IDs, priorities, service labels, and parameter ranges.
- Validate probability maps and distribution parameters before simulation setup.
- Ensure ambulance base hospitals and network identifiers are consistent.

Acceptance checks:
- Model and configuration unit tests pass.
- Invalid configurations fail with clear errors.
- No simulation parameters are duplicated as unexplained constants across modules.
- The complete test suite passes after the changes.

## Task 05 — Probability and Random-Number Generation

**Course alignment:** Chapters 2 and 5  
**Status:** Implemented; validation ongoing

Files:
- probability.py
- random_generator.py

Work:
- Validate PMFs.
- Generate categorical and continuous random variates.
- Support documented distributions used by the model.
- Calculate sample mean, variance, and standard deviation.
- Keep named random streams reproducible from a seed.

Acceptance checks:
- Same seed and same call sequence reproduce the same values.
- Distribution parameter validation is tested.
- Generated samples are checked against theoretical properties with appropriate tolerances.

## Task 06 — Input Modeling

**Course alignment:** Chapter 6  
**Status:** Partially implemented

File:
- input_modeling.py

Work:
- Document synthetic input assumptions and parameters.
- Summarize generated input samples.
- Demonstrate goodness-of-fit methods where appropriate.
- Keep assumed inputs distinct from measured observations.

Acceptance checks:
- Every input distribution has a documented reason and parameter source.
- Synthetic values are never described as fitted real hospital data.
- Tests cover small samples and invalid parameters.

## Task 07 — Incident Generation and Ambulance Dispatch

**Course alignment:** Chapters 2, 3, 5, and 6  
**Status:** Implemented; correctness fixes required

Files:
- incident_generator.py
- ambulance.py
- simulation.py

Work:
- Generate a finite patient population and release patients over simulated time.
- Maintain ambulance states and availability.
- Simulate travel to the scene, pickup, hospital transport, and return.
- Apply priority with FIFO for equal-priority patients.

Review items:
- Ensure a patient is not removed from the priority queue and held while no ambulance is available; later higher-priority arrivals must be handled according to the declared dispatch rule.
- Define ambulance waiting time separately from travel-to-scene and pickup time.
- Include unfinished ambulance trips in end-of-run utilization accounting.

Acceptance checks:
- Priority ordering is tested with more than one waiting patient.
- Ambulance capacity is never exceeded.
- Every trip has consistent start, travel, return, and availability timestamps.

## Task 08 — Hospital Queues and Allocation

**Course alignment:** Chapter 3  
**Status:** Implemented; correctness fixes required

Files:
- hospital.py
- allocation.py

Work:
- Model triage and emergency-treatment queues.
- Enforce staff, doctor, and treatment-space capacities.
- Compare nearest eligible, least loaded, and nearest capable strategies.
- Define queue discipline and no-eligible-hospital handling.

Review items:
- Request doctor and treatment-space resources without unintentionally reserving one while waiting for the other.
- Measure waiting time from the end of triage until all treatment resources are acquired.
- Correct busy-time accumulation so a newly acquired resource is not counted as busy before service begins.
- Ensure allocation load measures do not accidentally double-count the same work without an explicit definition.

Acceptance checks:
- Tests verify priority/FIFO behavior.
- Concurrent treatment never exceeds configured capacity.
- Resource utilization is between 0 and 1 and matches known small test cases.

## Task 09 — Inventory and Replenishment

**Course alignment:** Chapter 4  
**Status:** Implemented; edge-case review required

File:
- inventory.py

Work:
- Track on-hand and on-order quantities independently per hospital.
- Apply periodic review interval N and target level M.
- Calculate order quantity: Qi = max(0, M - (on_hand + on_order)).
- Receive replenishment after lead time.
- Record consumption and shortages.

Acceptance checks:
- Multiple outstanding orders do not inflate inventory position.
- Replenishment occurs at the correct simulation time.
- Inventory never becomes negative.
- Shortage units and order events reconcile.

## Task 10 — Metrics and Output Analysis

**Course alignment:** Chapter 7  
**Status:** Implemented; metric definitions require correction

File:
- metrics.py

Work:
- Define each KPI precisely.
- Calculate queue waiting times, response time, time in system, and utilization.
- Calculate mean, variance, standard deviation, percentiles, and confidence intervals where sample size permits.
- Keep censored/incomplete cases separate from completed cases.

Review items:
- Ambulance queue waiting must not include travel-to-scene and pickup time.
- Treatment waiting must include the complete wait for required treatment resources.
- Time-in-system must use the correct start and completion timestamps.
- In-progress ambulances at the simulation horizon must contribute their elapsed busy time.

Acceptance checks:
- KPI calculations are tested using hand-computable examples.
- Empty and one-observation samples are handled explicitly.
- Resource and queue metrics have documented definitions.

## Task 11 — Experiments, Verification, and Validation

**Course alignment:** Chapters 1, 3, and 7  
**Status:** Partially implemented

Files:
- experiments.py
- tests/

Work:
- Run multiple independent replications.
- Compare allocation strategies under comparable input conditions.
- Preserve all custom base configuration values during replications.
- Use confidence intervals and uncertainty summaries appropriately.
- Verify simplified M/M/1 or M/M/c cases against theoretical expectations.
- Document validation limits due to synthetic data.

Acceptance checks:
- Replication count and seeds are controlled.
- Custom hospital, distribution, and inventory settings survive replication setup.
- Verification tests use stable tolerances and sufficient simulated observations.
- The report distinguishes verification from real-world validation.

## Task 12 — UI Integration

**Course alignment:** Demonstration and reporting layer  
**Status:** UI prototype only; integration pending

Files:
- ui/ui_app.py

Work:
- Preserve the current NAJDA visual identity and four main screens.
- Replace hardcoded demo metrics with actual simulation results.
- Make the Run Simulation button call the simulation interface.
- Display the selected scenario, seed, allocation strategy, and run status.
- Label any remaining schematic map or synthetic demo data clearly.

Acceptance checks:
- UI runs without errors.
- Running a scenario calls the real SimPy engine.
- Displayed KPIs match the returned simulation result.
- No demo values are shown as real simulation outputs.

## Task 13 — Final Documentation and Submission

**Course alignment:** Final academic delivery  
**Status:** Pending

Deliverables:
- Update README with accurate project status and run instructions.
- Keep the project scope and conceptual model consistent with implemented behavior.
- Write architecture and assumptions documentation only where needed.
- Prepare a project report, presentation outline, and code/viva explanation.
- Record limitations and future work.

Acceptance checks:
- A clean environment can install dependencies and run the tests.
- A reviewer can run one simulation and the Streamlit UI using documented commands.
- Every claimed feature is implemented and tested.
- The student can explain the main simulation flow and key code modules.

---

## Scope-control rules

- Work on one task at a time; do not start the next task until the current task's acceptance checks pass.
- Do not create separate task lists in multiple documents. Update this roadmap as the single detailed task tracker.
- PROJECT_SCOPE.md defines why and what is in scope.
- SYSTEM_MODEL.md defines how the modeled system behaves.
- This roadmap defines what to implement next and how completion is checked.
- DEVELOPMENT_PROGRESS.md is only a compact milestone dashboard and does not duplicate detailed task acceptance checks.
- Inter-hospital transfers, ICU pathways, live maps, real data connections, and medical decision support are not part of the initial deliverable. Add them only if the base model is correct and the course requirements are already met.
---

## Prioritized implementation order

This is the execution order based on technical dependencies. Keep the task IDs below stable; use this sequence to decide what to work on next.

| Order | Existing task | Workstream | Dependency / gate |
|---:|---|---|---|
| 0 | CI setup | GitHub Actions test automation | Must exist before further code changes |
| 1 | 04 | Data models and configuration | All model/configuration tests pass |
| 2 | 05 | Probability and random-number generation | Distribution and reproducibility tests pass |
| 3 | 06 | Input modeling | Input summaries and goodness-of-fit tests pass |
| 4 | 07 | Incident generation and ambulance dispatch | Priority, timing, and fleet-capacity tests pass |
| 5 | 08 | Hospital queues and allocation | Resource-capacity, waiting-time, and allocation tests pass |
| 6 | 09 | Inventory and replenishment | Random demand, lead time, stock, and order reconciliation tests pass |
| 7 | 10 | Metrics and output analysis | Hand-calculated KPI tests pass |
| 8 | 11 | Experiments, verification, and validation | Replications preserve settings and verification cases pass |
| 9 | 12A | FastAPI service and API contract | Engine and result formats are stable |
| 10 | 12B | React + TypeScript design system and four screens | API contract is documented; use clearly marked fixtures during visual work |
| 11 | 12C | Connect React screens to real simulation results | API integration tests and UI smoke tests pass |
| 12 | 13 | Final documentation and academic delivery | Clean setup, all tests, and end-to-end demo pass |

### Work rules and completion gates

1. Work on one focused task at a time. A task is not complete because its code exists; it is complete only when its acceptance checks and relevant tests pass.
2. Keep changes small and reviewable. Use descriptive variable names and comments that explain meaningful logic, not comments that merely repeat the code.
3. Do not create a second simulation engine in JavaScript. Python/SimPy remains the single source of simulation truth; the web application consumes API results.
4. Keep the current Streamlit prototype runnable while the React application is developed. The original project brief lists a Streamlit dashboard, so do not remove it or claim React replaces the academic deliverable until that requirement has been explicitly accepted.
5. Never present mock values as simulation results. Any fixtures used during UI styling must be visibly labelled as demo data and replaced by API-backed results before integration is complete.
6. Do not add a database, authentication, microservices, live GPS, real traffic, or inter-hospital transfers unless a documented project requirement justifies the added complexity.
7. Update this roadmap and the compact progress dashboard after each accepted task. Do not create additional competing task lists.

### GitHub-based test gate

The workflow `.github/workflows/python-tests.yml` runs on pushes to `main`, pull requests targeting `main`, and manual runs from the Actions tab.

The workflow currently checks:
- Dependency installation from `requirements.txt`.
- The complete Pytest suite using Python 3.11.
- A command-line simulation smoke test using a small synthetic scenario.

A green workflow is required before a code task is accepted. A green result only proves that the configured automated checks passed; it does not replace model verification, validation, or visual review.

To run it manually:
1. Open the repository's **Actions** tab.
2. Select **Python Tests**.
3. Select **Run workflow**, choose `main`, then start the run.
4. Open the latest run and inspect the **Python 3.11 / pytest** job and its logs.

For a code change, verify that the successful run's commit SHA matches the commit you intend to accept.
