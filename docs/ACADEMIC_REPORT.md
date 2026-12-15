# NAJDA — Academic Project Report (Task 13 draft)

> Status: working draft for the Modeling & Simulation course submission.
> Figures marked *(generate)* must be produced from the final engine/API
> before submission; no illustrative numbers are invented in this draft.

## 1. Introduction
NAJDA is a discrete-event simulation of a fictional emergency-response
network after a large-scale incident: synthetic patient generation,
ambulance dispatch and transport, hospital allocation to three fictional
hospitals, triage/treatment queues with limited staff, doctors and
treatment spaces, and medical-supply inventory with periodic-review
replenishment. The project is educational: it does not model any real
incident, hospital, or clinical decision, and all names, capacities and
times are synthetic unless documented otherwise.

## 2. Course alignment (seven topics)
1. *Introduction to Modeling and Simulation* — system definition,
   boundaries and assumptions (`docs/PROJECT_SCOPE.md`,
   `docs/SYSTEM_MODEL.md`).
2. *Probability as Used in Simulation* — PMF/PDF/CDF, theoretical vs
   sample moments (`probability.py`).
3. *Queueing in Simulation* — ambulance, triage and treatment queues;
   M/M/1 and M/M/c (Erlang-C) validation (`hospital.py`, `metrics.py`).
4. *Inventory Simulation* — periodic-review order-up-to policies,
   lead times, stockouts, audit-trail events (`inventory.py`).
5. *Random-Number Generation* — reproducible named streams independent
   of creation order (`random_generator.py`).
6. *Input Modeling* — configured arrival/service/priority/service-mix
   distributions with KS and Chi-Square goodness-of-fit diagnostics
   (`input_modeling.py`).
7. *Output Analysis* — within-run KPIs with censoring at the horizon,
   independent replications with Student-t confidence intervals, and
   allocation-strategy comparison (`metrics.py`, `experiments.py`).

## 3. System model
Entities (patients, ambulances, hospitals, inventory items), state
variables, event graph and guarded state transitions are documented in
`docs/SYSTEM_MODEL.md` and enforced in `models.py`; configuration is
validated in `config.py`. Allocation strategies compared:
`nearest_eligible`, `least_loaded`, `nearest_capable` (`allocation.py`).

## 4. Implementation architecture
- Engine: Python + SimPy (`simulation.py` orchestrates incident
  generation, dispatch, transport, hospital service and inventory).
- API: thin FastAPI layer (`api/`) — request validation and serialization
  only; no simulation logic moves into the API (see `docs/API.md`).
- Frontend: React + TypeScript + Vite (`frontend/`) — five pages
  (Command Center, Live Operations Map, Hospital Network,
  Simulation & Results, About) driven by real API runs; the pre-run DEMO
  fixture is visibly labelled and is replaced by the live result on the
  first successful run. A former Streamlit prototype was removed after
  React reached full parity.
- Reference fidelity: `frontend/screenshots/visual-acceptance/`
  (extracted reference screens, live captures, side-by-side boards and
  the acceptance checklist).

## 5. Verification and validation
- Unit/integration suites: `python -m pytest` (engine, models, metrics,
  experiments) and `npm test` in `frontend/` (35 tests incl. API-client
  and fixture→live integration).
- Queueing validation against M/M/1 and M/M/c analytic results
  (Task 11); API tests execute the real engine and cross-check KPIs
  against direct engine runs (`tests/test_api.py`).

## 6. Experiments and results *(generate before submission)*
- Baseline scenario (defaults from `GET /api/v1/simulations/defaults`):
  report generated/completed/censored counts, mean response/system/
  triage/treatment times, utilizations and stockouts.
- Strategy comparison: `POST /api/v1/experiments/compare` for the three
  allocation strategies; discuss waiting-time and completion trade-offs.
- Replications: `POST /api/v1/experiments/replications` (independent
  seeds) with Student-t CIs for the headline KPIs.

## 7. Limitations and future work
Synthetic inputs only; schematic (non-geographic) map; end-of-run
ambulance positions instead of animated road movement (separate future
task, by design not faked here); no inter-hospital transfers, ICU
pathways, traffic, or real-time data. Model conclusions are limited to
the documented assumptions.

## 8. How to run
See `README.md` (engine, API, frontend) and `ENVIRONMENT_SETUP.md`.
