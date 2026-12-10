# NAJDA — Emergency Hospital Network Simulation

[![Python Tests](https://github.com/pavley-mousa/NAJDA/actions/workflows/python-tests.yml/badge.svg?branch=main)](https://github.com/pavley-mousa/NAJDA/actions/workflows/python-tests.yml)

NAJDA is an academic **discrete-event simulation** project that studies how a fictional network of hospitals may coordinate its response to a large-scale emergency incident.

It models synthetic patient generation, ambulance dispatch and transport, hospital allocation, emergency queues, limited service resources, and medical-supply inventory.

> **Academic-use notice:** NAJDA is an educational operations simulation, not a clinical decision-support system. Hospital names, capacities, patient records, arrivals, travel times, and service parameters are synthetic unless explicitly documented otherwise. The project does not reconstruct or evaluate the real Warraq incident or any real hospital.

## Current status

- Initial project scope and conceptual model are documented.
- A SimPy simulation engine and automated test suite are present.
- A four-screen Streamlit prototype exists as a temporary migration reference; the approved final dashboard will use React + TypeScript with FastAPI.
- **The UI is not yet connected to the SimPy engine.** Dashboard figures and the schematic map are demonstration data, not simulation results.
- Core code review and metric correctness improvements remain in progress.

See [development progress](docs/DEVELOPMENT_PROGRESS.md) for the current milestone and [the development roadmap](docs/DEVELOPMENT_ROADMAP.md) for detailed tasks and acceptance checks.

## UI preview

![NAJDA dashboard concept](docs/NAJDA%20Emergency%20Response%20Dashboard.png)

## Course alignment

The project is organized around the seven Modeling & Simulation course topics:

1. Introduction to Modeling and Simulation
2. Probability as Used in Simulation
3. Queueing in Simulation
4. Inventory Simulation
5. Random-Number Generation
6. Input Modeling
7. Output Analysis

See [PROJECT_SCOPE.md](docs/PROJECT_SCOPE.md) for project objectives and boundaries, and [SYSTEM_MODEL.md](docs/SYSTEM_MODEL.md) for the conceptual system model.

## Technology

- Python
- SimPy
- NumPy and SciPy
- Pandas
- Matplotlib and Plotly
- FastAPI (planned API layer)
- React + TypeScript (approved frontend; implementation pending)
- Recharts and Leaflet (planned visualization libraries)
- Streamlit (temporary prototype only; removal follows successful React migration)
- Pytest

## Repository structure

~~~text
NAJDA/
├── docs/
│   ├── PROJECT_SCOPE.md
│   ├── SYSTEM_MODEL.md
│   ├── DEVELOPMENT_PROGRESS.md
│   └── DEVELOPMENT_ROADMAP.md
├── tests/
├── ui/
│   ├── ui_app.py
│   └── README.md
├── config.py
├── models.py
├── probability.py
├── random_generator.py
├── input_modeling.py
├── incident_generator.py
├── ambulance.py
├── allocation.py
├── hospital.py
├── inventory.py
├── simulation.py
├── metrics.py
├── experiments.py
├── main.py
├── requirements.txt
└── .gitignore
~~~

## Setup

From the repository root, create and activate a virtual environment:

~~~powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
~~~

Install all simulation and UI dependencies:

~~~powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
~~~

## Run one simulation

~~~powershell
python main.py
~~~

Example with custom parameters:

~~~powershell
python main.py --seed 1 --patients 40 --ambulances 6 --strategy least_loaded
~~~

## Run tests on GitHub

GitHub Actions runs the full Pytest suite and a small command-line simulation smoke test automatically when code is pushed to `main` or a pull request targets `main`.

1. Open the repository's **Actions** tab.
2. Select **Python Tests**.
3. Open the latest run and inspect the **Python 3.11 / pytest** job. Expand a failed step to see its error and test output.
4. To start a run manually, select **Run workflow**, choose `main`, and start the workflow.

A green check means the configured automated checks passed for that commit. It does not replace model validation or visual review.

## Run tests locally

~~~powershell
python -m pytest -v
~~~

## Current UI and planned web application

The existing Streamlit prototype can still be opened during the migration:

~~~powershell
streamlit run ui/ui_app.py
~~~

It uses synthetic demonstration values and a schematic map; do not interpret these as live hospital or ambulance data. The approved final frontend is React + TypeScript, served through a small FastAPI integration layer. Frontend setup and run commands will be added when the `frontend/` application is created. Streamlit will be removed only after the React dashboard has feature parity, is connected to the real simulation engine, and passes the final checks.

## Responsible use and limitations

NAJDA must not be used to direct real ambulances, allocate actual patients, evaluate named hospitals or medical personnel, or make clinical decisions. Model conclusions are limited to synthetic inputs and documented assumptions. Any future use of real operational data requires authorization, privacy safeguards, and validation by qualified domain experts.

## License

No license has been assigned yet. All rights are reserved unless a license is added in a later project decision.