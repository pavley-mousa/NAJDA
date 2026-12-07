# NAJDA UI Prototype

A Streamlit front-end prototype for the NAJDA Emergency Hospital Network Simulation.

## Important

This is a presentation-layer prototype only. Dashboard figures, hospital names, capacities, and map locations are synthetic demonstration data. The UI is not connected to the SimPy simulation engine yet and does not represent real hospital or ambulance operations.

## Install

From the repository root, activate the project virtual environment and install all dependencies:

~~~powershell
python -m pip install -r requirements.txt
~~~

Or install only the UI requirements:

~~~powershell
python -m pip install -r ui/requirements-ui.txt
~~~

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

When the SimPy engine is implemented, replace the synthetic constants and charts with actual simulation outputs. Keep simulation logic outside the UI module.
