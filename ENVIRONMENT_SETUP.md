# NAJDA — Environment Setup

**Task:** 03 — Environment Setup  
**Platform:** Windows / PowerShell

This document records the one-time setup for the Python environment. The repository uses one dependency file at the project root to avoid maintaining duplicate package lists.

## 1. Create and activate the virtual environment

From the project root:

~~~powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
~~~

If PowerShell blocks script activation:

~~~powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
~~~

## 2. Install dependencies

~~~powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
~~~

The root dependency file includes the simulation, testing, and UI packages:
- SimPy
- NumPy
- SciPy
- Pandas
- Matplotlib
- Pytest
- Streamlit
- Plotly

## 3. Verify imports

~~~powershell
python -c "import simpy, numpy, scipy, pandas, matplotlib, pytest, streamlit, plotly; print('NAJDA Environment Ready')"
~~~

Expected output:

~~~text
NAJDA Environment Ready
~~~

## 4. Run automated tests

~~~powershell
python -m pytest -v
~~~

## 5. Run the simulation and UI

~~~powershell
python main.py
streamlit run ui/ui_app.py
~~~

## Notes

- Use `.venv` as the project environment.
- Do not commit virtual environments, secrets, local databases, or generated output folders.
- Do not maintain a second requirements file for the UI; all dependencies are listed in the root `requirements.txt`.
