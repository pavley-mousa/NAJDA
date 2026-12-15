# NAJDA Frontend (Tasks 12B + 12C — React + TypeScript + FastAPI)

High-fidelity frontend for the NAJDA academic emergency-response simulation,
built from the approved reference in `docs/NAJDA Emergency Response Dashboard.png`.
Five pages: Command Center, Live Operations Map, Hospital Network,
Simulation & Results, About.

**Task 12C integration:** pages initially show a clearly-labelled DEMO fixture
(`src/data/fixture_run.json`, captured from a real engine run). The Simulation
page executes **real runs** through the FastAPI backend
(`src/lib/apiClient.ts`, state in `src/context/SimulationContext.tsx`):
defaults are loaded from `GET /api/v1/simulations/defaults`, the form is
translated to the exact request model (frontend `fleet_size` → explicit
`ambulances` list, round-robin over the defaults' hospitals, mirroring the
engine's `default_ambulances`), and a validated response replaces the
fixture on **all** pages. By default **Run Simulation** starts a paced
live execution: the backend steps the real SimPy engine event-by-event
and streams snapshots over SSE (`/api/v1/simulations/live…`, see
`docs/API.md`) with 1×/2×/4× speed, Pause, Resume and Reset controls and
a real progress readout; the stream's final `completed` payload is the
same validated result contract. "Run instantly instead" keeps the
original instant `POST /api/v1/simulations/run` path. Failures keep the
previous results and surface the backend message; duplicate submissions
are blocked. Types in `src/types/api.ts` mirror the Task 12A contracts
exactly (plus the live snapshot types).

## Run

Backend (repo root): `uvicorn api.main:app --port 8000`
Frontend: `npm install && npm run dev` (Vite proxies `/api` + `/health` to
`http://localhost:8000`; or set `VITE_API_BASE_URL`).

```bash
npm test           # vitest (incl. API client + fixture→live integration)
npm run typecheck  # tsc strict
npm run build      # production build to dist/
```

Screenshots used for visual verification are in `screenshots/`
(1440×900 desktop for all five pages, 1024×768 tablet, mobile layout at
500px CSS width — Edge headless cannot go below ~485px CSS viewport).

## Notes

- Supervisor/team photos and names are not in the repository yet; the About
  page shows clearly-marked "Photo pending / Name pending" placeholders.
  Supply real assets in `src/data/team.ts`.
- No external fonts, no chart/map libraries: hand-rolled SVG charts and the
  schematic coordinate map (synthetic data only, no geographic map).
