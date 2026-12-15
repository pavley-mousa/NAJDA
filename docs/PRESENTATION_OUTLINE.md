# NAJDA — Presentation Outline (Task 13 draft)

Suggested 12–15 minute structure for the viva/demo. Screenshot references
use the acceptance captures in `frontend/screenshots/visual-acceptance/`.

1. **Problem & scope** — why simulate emergency response; fictional
   network, synthetic data, academic boundaries.
   *Slide: scope bullets from `docs/PROJECT_SCOPE.md`.*
2. **System model** — entities, queues, inventory, allocation problem.
   *Slide: SYSTEM_MODEL diagram/flow.*
3. **Course topics map** — the seven modeling & simulation topics and
   where each lives in code (`probability.py`, `random_generator.py`,
   `input_modeling.py`, `hospital.py`, `inventory.py`, `metrics.py`,
   `experiments.py`).
4. **Architecture** — SimPy engine → FastAPI (`api/`) → React dashboard
   (`frontend/`); Streamlit prototype removed after parity.
5. **Live demo** — open http://localhost:5173, show the labelled DEMO
   fixture, press **Run Simulation**, show the switch to
   "Live simulation result" across all pages.
   *Screenshots: `actual-command-center.png`, `actual-live-map.png`,
   `actual-hospital-network.png`, `actual-simulation-results.png`.*
6. **Reference fidelity** — side-by-side boards built from
   `docs/NAJDA Emergency Response Dashboard.png`
   (`comparison-*.png`); honest deviations (no fake GPS/ETA/Pause).
7. **Experiments** — strategy comparison and replications with CIs via
   the API; headline findings *(insert generated results)*.
8. **Verification** — pytest + frontend tests, M/M/c validation,
   API/engine KPI cross-checks.
9. **Limitations & future work** — synthetic assumptions, schematic map,
   ambulance road-movement animation as a separate future task.
10. **Q&A preparation** — event flow walkthrough
    (creation → dispatch → pickup → transport → triage → treatment →
    completion), censoring at the horizon, seed/stream reproducibility,
    and where each acceptance rule is enforced in code.
