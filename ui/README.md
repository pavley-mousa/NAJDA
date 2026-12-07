# NAJDA UI Prototype

A Streamlit front-end prototype for the NAJDA Emergency Hospital Network Simulation.

## Current limitations

This is a presentation-layer prototype. Dashboard figures, hospital names, capacities, and map positions are synthetic demonstration data. The UI is **not yet connected** to the SimPy simulation engine and does not represent real hospital or ambulance operations.

## Install

From the repository root, create and activate the project's virtual environment, then install the single root dependency list:

~~~powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
~~~

All UI dependencies (Streamlit, Plotly, and Pandas) are already included in the root `requirements.txt`. There is no separate UI requirements file.

## Run

From the repository root:

~~~powershell
streamlit run ui/ui_app.py
~~~

Streamlit normally opens the app at http://localhost:8501.

## Screens

- Command Center
- Live Operations Map (schematic, not geographic)
- Hospital Network
- Simulation & Results (preview controls only)

When the SimPy engine is connected, replace the demo values with actual simulation outputs. Keep simulation logic outside the UI module.
