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

The root dependency file includes the simulation, testing, and API packages:
- SimPy
- NumPy
- SciPy
- Pandas
- Matplotlib
- Pytest
- FastAPI
- Uvicorn
- HTTPX

The React frontend has its own `package.json` under `frontend/` (Node.js/npm, managed separately from pip).

## 3. Verify imports

~~~powershell
python -c "import simpy, numpy, scipy, pandas, matplotlib, pytest, fastapi, uvicorn; print('NAJDA Environment Ready')"
~~~

Expected output:

~~~text
NAJDA Environment Ready
~~~

## 4. Run automated tests

~~~powershell
python -m pytest -v
~~~

## 5. Run the simulation, API, and frontend

~~~powershell
python main.py
uvicorn api.main:app --port 8000
~~~

In a second terminal:

~~~powershell
cd frontend
npm install
npm run dev
~~~

Open http://localhost:5173 (API docs at http://localhost:8000/docs). See `docs/API.md` and `frontend/README.md`.

## Notes

- Use `.venv` as the project environment.
- Do not commit virtual environments, secrets, local databases, or generated output folders.
- Do not maintain a second Python requirements file; all Python dependencies are listed in the root `requirements.txt`. Frontend (Node) dependencies live in `frontend/package.json`.
