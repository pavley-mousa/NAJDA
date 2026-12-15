import type {
  LiveCompletedPayload,
  LiveSessionStart,
  LiveSnapshot,
  SimulationConfigRequest,
  SimulationDefaults,
  SimulationRunResult,
} from "../types/api";
import type { ScenarioFormState } from "./validation";

/**
 * Centralized typed client for the Task 12A FastAPI backend.
 * Base URL: VITE_API_BASE_URL when set, otherwise "" (same-origin; the Vite
 * dev/preview proxy forwards /api and /health to http://localhost:8000).
 */
const BASE_URL: string = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  let code = "http_error";
  let message = `Request failed (${res.status}).`;
  try {
    const body = (await res.json()) as {
      error?: { code?: string; message?: string };
      detail?: unknown;
    };
    if (body.error?.message) {
      code = body.error.code ?? code;
      message = body.error.message;
    } else if (typeof body.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body.detail)) {
      // FastAPI validation shape: [{loc, msg, ...}]
      const msgs = body.detail
        .map((d) => (d as { msg?: string })?.msg)
        .filter(Boolean)
        .join("; ");
      if (msgs) { code = "validation_error"; message = msgs; }
    }
  } catch { /* keep defaults */ }
  return new ApiError(res.status, code, message);
}

async function getJson<T>(path: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE_URL}${path}`, { headers: { Accept: "application/json" } });
  } catch {
    throw new ApiError(0, "network_error", "Could not reach the NAJDA Simulation API. Is the backend running on http://localhost:8000?");
  }
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as T;
}

/** Runtime shape check — never trust an unvalidated payload as a result. */
export function validateRunResult(data: unknown): asserts data is SimulationRunResult {
  const bad = (what: string): never => {
    throw new ApiError(502, "invalid_response", `Backend returned an unexpected simulation payload (missing ${what}).`);
  };
  if (typeof data !== "object" || data === null) bad("result object");
  const r = data as Record<string, unknown>;
  if (typeof r.seed !== "number") bad("seed");
  if (typeof r.horizon_minutes !== "number") bad("horizon_minutes");
  if (typeof r.kpis !== "object" || r.kpis === null) bad("kpis");
  const kpis = r.kpis as Record<string, unknown>;
  if (typeof kpis.generated !== "number") bad("kpis.generated");
  if (!Array.isArray((r.config as Record<string, unknown>)?.hospitals)) bad("config.hospitals");
  if (typeof (r.config as Record<string, unknown>)?.incident_x !== "number") bad("config.incident_x");
  if (typeof r.hospitals !== "object" || r.hospitals === null || Array.isArray(r.hospitals)) bad("hospitals");
  if (!Array.isArray(r.ambulances)) bad("ambulances");
  if (!Array.isArray(r.event_log)) bad("event_log");
  if (typeof r.incident !== "object" || r.incident === null) bad("incident");
}

async function postJson<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      method: "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network_error", "Could not reach the NAJDA Simulation API. Is the backend running on http://localhost:8000?");
  }
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as T;
}

export interface LiveStreamHandlers {
  onSnapshot: (snap: LiveSnapshot) => void;
  onCompleted: (payload: LiveCompletedPayload) => void;
  onFailed: (message: string) => void;
}

export const apiClient = {
  async health(): Promise<boolean> {
    try {
      const data = await getJson<{ status?: string }>("/health");
      return data.status === "ok";
    } catch {
      return false;
    }
  },

  async getDefaults(): Promise<SimulationDefaults> {
    return getJson<SimulationDefaults>("/api/v1/simulations/defaults");
  },

  async runSimulation(request: SimulationConfigRequest): Promise<SimulationRunResult> {
    let res: Response;
    try {
      res = await fetch(`${BASE_URL}/api/v1/simulations/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(request),
      });
    } catch {
      throw new ApiError(0, "network_error", "Could not reach the NAJDA Simulation API. Is the backend running on http://localhost:8000?");
    }
    if (!res.ok) throw await parseError(res);
    const data: unknown = await res.json();
    validateRunResult(data);
    return data;
  },

  /* ---------- Paced live execution (SSE) ---------- */

  async startLiveRun(request: SimulationConfigRequest, speed: number): Promise<LiveSessionStart> {
    const data = await postJson<LiveSessionStart>("/api/v1/simulations/live", { config: request, speed });
    if (typeof data?.session_id !== "string") {
      throw new ApiError(502, "invalid_response", "Backend returned an unexpected live-session payload.");
    }
    return data;
  },

  async pauseLiveRun(sessionId: string): Promise<void> {
    await postJson(`/api/v1/simulations/live/${sessionId}/pause`);
  },

  async resumeLiveRun(sessionId: string): Promise<void> {
    await postJson(`/api/v1/simulations/live/${sessionId}/resume`);
  },

  async setLiveSpeed(sessionId: string, speed: number): Promise<void> {
    await postJson(`/api/v1/simulations/live/${sessionId}/speed`, { speed });
  },

  async deleteLiveRun(sessionId: string): Promise<void> {
    let res: Response;
    try {
      res = await fetch(`${BASE_URL}/api/v1/simulations/live/${sessionId}`, { method: "DELETE" });
    } catch {
      throw new ApiError(0, "network_error", "Could not reach the NAJDA Simulation API. Is the backend running on http://localhost:8000?");
    }
    if (!res.ok && res.status !== 404) throw await parseError(res);
  },

  /** Open the SSE stream for a live session. Returns the EventSource so the
   *  caller owns its lifecycle (close on completion/reset/unmount). */
  openLiveStream(sessionId: string, handlers: LiveStreamHandlers): EventSource {
    const source = new EventSource(`${BASE_URL}/api/v1/simulations/live/${sessionId}/stream`);
    source.addEventListener("snapshot", (ev) => {
      try { handlers.onSnapshot(JSON.parse((ev as MessageEvent).data) as LiveSnapshot); } catch { /* ignore malformed frames */ }
    });
    source.addEventListener("completed", (ev) => {
      try { handlers.onCompleted(JSON.parse((ev as MessageEvent).data) as LiveCompletedPayload); } catch { /* ignore malformed frames */ }
    });
    source.addEventListener("failed", (ev) => {
      try {
        const data = JSON.parse((ev as MessageEvent).data) as { error?: string };
        handlers.onFailed(data.error ?? "Live simulation execution failed.");
      } catch { handlers.onFailed("Live simulation execution failed."); }
    });
    source.addEventListener("cancelled", () => {
      handlers.onFailed("Live simulation was cancelled.");
    });
    source.onerror = () => {
      // EventSource fires onerror for transient drops too (it auto-reconnects);
      // only a permanently closed stream (readyState CLOSED = 2) is a failure.
      if (source.readyState === 2) {
        handlers.onFailed("Live simulation stream disconnected. The run may still be active on the backend.");
      }
    };
    return source;
  },
};

/**
 * Translate the frontend scenario form into the exact backend request model.
 * The API has no `fleet_size` field: it expects an explicit `ambulances`
 * list. Fleet translation mirrors the engine's `default_ambulances`
 * (config.py): round-robin base assignment, AMB-01…, positioned at the
 * base hospital's coordinates, using the defaults endpoint's hospitals.
 */
export function buildRunRequest(
  form: ScenarioFormState,
  defaultHospitals: { hospital_id: string; x: number; y: number }[],
): SimulationConfigRequest {
  if (form.seed === null || form.patientCount === null || form.fleetSize === null || form.horizonMinutes === null) {
    throw new ApiError(422, "invalid_scenario", "All scenario fields are required.");
  }
  if (defaultHospitals.length === 0) {
    throw new ApiError(422, "invalid_scenario", "Backend defaults (hospitals) are unavailable, so the ambulance fleet cannot be built.");
  }
  const ambulances = Array.from({ length: form.fleetSize }, (_, i) => {
    const base = defaultHospitals[i % defaultHospitals.length];
    return {
      ambulance_id: `AMB-${String(i + 1).padStart(2, "0")}`,
      base_hospital_id: base.hospital_id,
      x: base.x,
      y: base.y,
    };
  });
  return {
    seed: form.seed,
    patient_count: form.patientCount,
    horizon_minutes: form.horizonMinutes,
    allocation_strategy: form.strategy,
    ambulances,
  };
}
