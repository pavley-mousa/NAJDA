# NAJDA — Emergency Hospital Network Simulation

NAJDA is an academic **discrete-event simulation** project that studies how a network of hospitals may coordinate its response to a large-scale emergency incident.

The model is designed to explore ambulance dispatch, patient allocation, hospital queues, limited service resources, and medical-supply inventory under uncertain conditions.

> **Academic-use notice:** NAJDA is an educational simulation, not a clinical decision-support system. Hospital names, capacities, patient records, arrivals, travel times, and service parameters used in the model are synthetic unless explicitly documented otherwise. The project does not reconstruct or evaluate the real Warraq incident or any real hospital.

## Project status

This repository currently contains:
- Initial project scope and conceptual-model documentation.
- A Streamlit UI prototype with four demonstration screens.
- Initial environment and dependency setup.

**The SimPy simulation engine is not implemented or connected to the UI yet.** Dashboard values and map coordinates in the prototype are synthetic demo data.

## Planned capabilities

- Generate synthetic emergency incidents and patient cases.
- Simulate ambulance dispatch and transport.
- Compare hospital-allocation policies.
- Model triage and emergency-department queues with limited resources.
- Simulate medical-supply consumption and replenishment.
- Collect performance metrics and compare repeated experiments.

## Course alignment

The project is planned around the seven topics in the Modeling & Simulation course:

1. Introduction to Modeling and Simulation
2. Probability as Used in Simulation
3. Queueing in Simulation
4. Inventory Simulation
5. Random-Number Generation
6. Input Modeling
7. Output Analysis

Only concepts actually implemented and tested will be reported as completed.

## Technology

- Python
- SimPy
- NumPy / SciPy
- Pandas
- Matplotlib
- Streamlit
- Plotly
- Pytest

## Repository structure

\`\`\`text
NAJDA/
├── docs/
│   ├── PROJECT_SCOPE.md
│   └── SYSTEM_MODEL.md
├── ui/
│   ├── ui_app.py
│   └── requirements-ui.txt
├── .gitignore
├── README.md
└── requirements.txt
\`\`\`

## Setup

Create and activate a virtual environment:

\`\`\`powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
\`\`\`

Install dependencies:

\`\`\`powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
\`\`\`

## Run the UI prototype

From the repository root:

\`\`\`powershell
streamlit run ui/ui_app.py
\`\`\`

The dashboard is a **visual prototype only**. It is not yet connected to a SimPy model.

## Documentation

- [Project scope](docs/PROJECT_SCOPE.md)
- [Conceptual system model](docs/SYSTEM_MODEL.md)

## Responsible use and limitations

NAJDA must not be used to dispatch real ambulances, allocate actual patients, evaluate named hospitals or medical personnel, or make clinical decisions. The model is limited by its assumptions and synthetic input data. Any future use of real operational data would require authorization, privacy safeguards, and validation by qualified domain experts.

## License

No license has been assigned yet. All rights are reserved unless a license is added in a later project decision.
