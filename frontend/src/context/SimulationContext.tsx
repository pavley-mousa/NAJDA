import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { apiClient, ApiError } from "../lib/apiClient";
import { DEMO_FIXTURE } from "../data/fixtures";
import type {
  LiveRunStatus,
  SimulationConfigRequest,
  SimulationDefaults,
  SimulationRunResult,
} from "../types/api";

export type RunSource = "demo" | "live";
export type RunStatus = "idle" | "running" | "paused" | "success" | "error";

export interface LiveState {
  sessionId: string;
  phase: LiveRunStatus;
  simTime: number;
  progressPct: number;
  speed: number;
}

export interface SimulationContextValue {
  run: SimulationRunResult;
  source: RunSource;
  status: RunStatus;
  error: string | null;
  defaults: SimulationDefaults | null;
  backendReachable: boolean | null;
  /** Live paced execution state (null before the first live run). */
  live: LiveState | null;
  /** Returns true on genuine success; false on failure/guarded duplicate. */
  runSimulation: (request: SimulationConfigRequest) => Promise<boolean>;
  /** Start watching a real paced engine execution streamed over SSE. */
  startLiveRun: (request: SimulationConfigRequest, speed: number) => Promise<boolean>;
  pauseLiveRun: () => Promise<void>;
  resumeLiveRun: () => Promise<void>;
  setLiveSpeed: (speed: number) => Promise<void>;
  /** Cancel the live session (backend thread joined) and restore the DEMO fixture. */
  resetLiveRun: () => void;
  dismissError: () => void;
}

export const SimulationContext = createContext<SimulationContextValue | null>(null);

export function useSimulation(): SimulationContextValue | null {
  return useContext(SimulationContext);
}

/**
 * Single run-state owner. Starts on the labelled DEMO fixture; the fixture
 * is replaced only by validated live API data. The instant path
 * (``runSimulation``) is preserved; ``startLiveRun`` additionally streams
 * paced engine progress (snapshots of the actual live engine state) and
 * swaps in the final validated result when the stream completes.
 * Failed/duplicate submissions never overwrite the displayed result, and
 * the live stream lives here so page navigation never restarts a run.
 */
export function SimulationProvider({ children }: { children: ReactNode }) {
  const [run, setRun] = useState<SimulationRunResult>(DEMO_FIXTURE);
  const [source, setSource] = useState<RunSource>("demo");
  const [status, setStatus] = useState<RunStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const [defaults, setDefaults] = useState<SimulationDefaults | null>(null);
  const [backendReachable, setBackendReachable] = useState<boolean | null>(null);
  const [live, setLive] = useState<LiveState | null>(null);
  const inFlight = useRef(false);
  const liveActiveRef = useRef(false);
  const streamRef = useRef<EventSource | null>(null);
  const sessionRef = useRef<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const healthy = await apiClient.health();
      if (cancelled) return;
      setBackendReachable(healthy);
      if (!healthy) return;
      try {
        const d = await apiClient.getDefaults();
        if (!cancelled) setDefaults(d);
      } catch { /* defaults stay null; Run surfaces a clear error */ }
    })();
    return () => {
      cancelled = true;
      streamRef.current?.close();
      streamRef.current = null;
    };
  }, []);

  const closeStream = useCallback(() => {
    streamRef.current?.close();
    streamRef.current = null;
  }, []);

  const runSimulation = useCallback(async (request: SimulationConfigRequest): Promise<boolean> => {
    if (inFlight.current || liveActiveRef.current) return false; // duplicate-submission guard
    inFlight.current = true;
    setStatus("running");
    setError(null);
    try {
      const result = await apiClient.runSimulation(request);
      closeStream();
      setRun(result);
      setSource("live");
      setStatus("success");
      setBackendReachable(true);
      return true;
    } catch (e) {
      setStatus("error");
      setError(e instanceof ApiError ? e.message : "Simulation request failed unexpectedly.");
      return false;
    } finally {
      inFlight.current = false;
    }
  }, [closeStream]);

  const startLiveRun = useCallback(async (request: SimulationConfigRequest, speed: number): Promise<boolean> => {
    if (inFlight.current || liveActiveRef.current) return false;
    inFlight.current = true;
    setStatus("running");
    setError(null);
    try {
      const session = await apiClient.startLiveRun(request, speed);
      liveActiveRef.current = true;
      sessionRef.current = session.session_id;
      setLive({ sessionId: session.session_id, phase: "running", simTime: 0, progressPct: 0, speed: session.speed });
      setBackendReachable(true);
      closeStream();
      streamRef.current = apiClient.openLiveStream(session.session_id, {
        onSnapshot: (snap) => {
          setLive({
            sessionId: snap.session_id,
            phase: snap.status,
            simTime: snap.sim_time,
            progressPct: snap.progress_pct,
            speed: snap.speed,
          });
          setRun(snap.run);
          setSource("live");
          setStatus(snap.status === "paused" ? "paused" : "running");
        },
        onCompleted: (payload) => {
          closeStream();
          liveActiveRef.current = false;
          sessionRef.current = null;
          setRun(payload.result);
          setSource("live");
          setStatus("success");
          setLive((prev) =>
            prev ? { ...prev, phase: "completed", progressPct: 100, simTime: payload.result.horizon_minutes } : prev,
          );
        },
        onFailed: (message) => {
          closeStream();
          liveActiveRef.current = false;
          sessionRef.current = null;
          setStatus("error");
          setError(message);
          setLive((prev) => (prev ? { ...prev, phase: "failed" } : prev));
        },
      });
      return true;
    } catch (e) {
      setStatus("error");
      setError(e instanceof ApiError ? e.message : "Live simulation request failed unexpectedly.");
      return false;
    } finally {
      inFlight.current = false;
    }
  }, [closeStream]);

  const pauseLiveRun = useCallback(async () => {
    const sid = sessionRef.current;
    if (!sid) return;
    try {
      await apiClient.pauseLiveRun(sid);
      setLive((prev) => (prev ? { ...prev, phase: "paused" } : prev));
      setStatus("paused");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not pause the live simulation.");
    }
  }, []);

  const resumeLiveRun = useCallback(async () => {
    const sid = sessionRef.current;
    if (!sid) return;
    try {
      await apiClient.resumeLiveRun(sid);
      setLive((prev) => (prev ? { ...prev, phase: "running" } : prev));
      setStatus("running");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not resume the live simulation.");
    }
  }, []);

  const setLiveSpeed = useCallback(async (speed: number) => {
    setLive((prev) => (prev ? { ...prev, speed } : prev));
    const sid = sessionRef.current;
    if (!sid) return;
    try {
      await apiClient.setLiveSpeed(sid, speed);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not change the playback speed.");
    }
  }, []);

  const resetLiveRun = useCallback(() => {
    const sid = sessionRef.current;
    closeStream();
    liveActiveRef.current = false;
    sessionRef.current = null;
    setLive(null);
    setRun(DEMO_FIXTURE);
    setSource("demo");
    setStatus("idle");
    setError(null);
    if (sid) {
      void apiClient.deleteLiveRun(sid).catch(() => undefined);
    }
  }, [closeStream]);

  const dismissError = useCallback(() => {
    setError(null);
    setStatus((s) => (s === "error" ? "idle" : s));
  }, []);

  return (
    <SimulationContext.Provider value={{
      run, source, status, error, defaults, backendReachable, live,
      runSimulation, startLiveRun, pauseLiveRun, resumeLiveRun, setLiveSpeed, resetLiveRun, dismissError,
    }}>
      {children}
    </SimulationContext.Provider>
  );
}
