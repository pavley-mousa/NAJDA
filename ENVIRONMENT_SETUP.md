# NAJDA – Environment Setup

**Task:** 03 – Environment Setup  
**Platform:** Windows (PowerShell)

This document records how to create the Python virtual environment, install the required libraries, and confirm that SimPy works.

## 1. Create the virtual environment

From the `NAJDA` project folder:

```
py -m venv .venv
```

## 2. Activate the environment

```
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks the script because of Execution Policy:

```
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 3. Install libraries

```
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Required packages (see `requirements.txt`):

- simpy
- numpy
- scipy
- pandas
- matplotlib
- pytest

## 4. Import check

```
python -c "import simpy, numpy, scipy, pandas, matplotlib, pytest; print('NAJDA Environment Ready')"
```

Expected output:

```
NAJDA Environment Ready
```

## 5. SimPy test

```
python -m pytest -q
```

**Success criterion:** one passing test (`1 passed`) with no errors.

## Notes

- Use `.venv` as the project environment. Extra leftover folders such as `.venv-1` are not required.
- Do not start Task 04 data models until the pytest check passes.
