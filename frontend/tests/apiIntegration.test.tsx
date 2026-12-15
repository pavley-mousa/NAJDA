import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../src/App";
import { apiClient, buildRunRequest, validateRunResult, ApiError } from "../src/lib/apiClient";
import { DEFAULT_FORM } from "../src/lib/validation";
import { DEMO_FIXTURE } from "../src/data/fixtures";

const defaultsPayload = {
  config: DEMO_FIXTURE.config,
  allocation_strategies: ["nearest_eligible", "least_loaded", "nearest_capable"],
  dispatch_policy: { mode: "fixed_engine_policy", description: "fixed" },
  priorities: ["critical", "high", "normal"],
  services: ["trauma", "general", "burns", "pediatric"],
  distribution_kinds: ["exponential"],
  validation: {},
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

type FetchMock = ReturnType<typeof vi.fn>;

function installFetch(handlers: {
  run?: (body: unknown) => Promise<Response>;
  runDelayMs?: number;
  liveStart?: (body: unknown) => Promise<Response>;
  liveStartDelayMs?: number;
}): FetchMock {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const u = String(url);
    if (u.includes("/health")) return jsonResponse({ status: "ok", service: "NAJDA Simulation API" });
    if (u.includes("/simulations/defaults")) return jsonResponse(defaultsPayload);
    if (u.includes("/simulations/live")) {
      const body = init?.body ? JSON.parse(String(init.body)) : null;
      if (init?.method === "DELETE") return jsonResponse({ session_id: "sess-1", status: "cancelled" });
      if (u.includes("/pause")) return jsonResponse({ session_id: "sess-1", status: "paused", sim_time: 0, speed: 1 });
      if (u.includes("/resume")) return jsonResponse({ session_id: "sess-1", status: "running", sim_time: 0, speed: 1 });
      if (u.includes("/speed")) return jsonResponse({ session_id: "sess-1", status: "running", sim_time: 0, speed: body?.speed ?? 1 });
      if (handlers.liveStartDelayMs) await new Promise((r) => setTimeout(r, handlers.liveStartDelayMs));
      if (handlers.liveStart) return handlers.liveStart(body);
      return jsonResponse({ session_id: "sess-1", status: "running", speed: body?.speed ?? 1, horizon_minutes: 120 }, 201);
    }
    if (u.includes("/simulations/run")) {
      const body = init?.body ? JSON.parse(String(init.body)) : null;
      if (handlers.runDelayMs) await new Promise((r) => setTimeout(r, handlers.runDelayMs));
      if (handlers.run) return handlers.run(body);
      return jsonResponse({ ...DEMO_FIXTURE, seed: 4242 });
    }
    return jsonResponse({}, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** Minimal EventSource stub: tests drive snapshot/completed frames explicitly. */
class StubEventSource {
  static instances: StubEventSource[] = [];
  private listeners = new Map<string, ((ev: { data: string }) => void)[]>();
  closed = false;
  constructor(public url: string) {
    StubEventSource.instances.push(this);
  }
  addEventListener(name: string, fn: (ev: { data: string }) => void) {
    const list = this.listeners.get(name) ?? [];
    list.push(fn);
    this.listeners.set(name, list);
  }
  emit(name: string, data: unknown) {
    for (const fn of this.listeners.get(name) ?? []) fn({ data: JSON.stringify(data) });
  }
  close() {
    this.closed = true;
  }
}

function installEventSource() {
  StubEventSource.instances = [];
  vi.stubGlobal("EventSource", StubEventSource);
  return StubEventSource;
}

function liveSnapshot(status: string = "running", simTime = 30) {
  return {
    session_id: "sess-1",
    status,
    error: null,
    sim_time: simTime,
    progress_pct: (simTime / 120) * 100,
    speed: 1,
    horizon_minutes: 120,
    next_from: DEMO_FIXTURE.event_log.length,
    new_events: [],
    run: DEMO_FIXTURE,
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
  StubEventSource.instances = [];
});

function renderSimulationPage() {
  return render(
    <MemoryRouter initialEntries={["/simulation"]}>
      <App />
    </MemoryRouter>,
  );
}

describe("buildRunRequest (fleet_size translation)", () => {
  const hospitals = [
    { hospital_id: "H1", x: 8, y: 9 },
    { hospital_id: "H2", x: 12, y: 4 },
    { hospital_id: "H3", x: 2, y: 3 },
  ];
  it("builds round-robin ambulances at base-hospital coordinates", () => {
    const req = buildRunRequest({ ...DEFAULT_FORM, fleetSize: 7 }, hospitals);
    expect(req.seed).toBe(42);
    expect(req.patient_count).toBe(36);
    expect(req.allocation_strategy).toBe("nearest_eligible");
    expect(req.ambulances).toHaveLength(7);
    expect(req.ambulances?.[0]).toEqual({ ambulance_id: "AMB-01", base_hospital_id: "H1", x: 8, y: 9 });
    expect(req.ambulances?.[6]).toEqual({ ambulance_id: "AMB-07", base_hospital_id: "H1", x: 8, y: 9 });
    expect(req).not.toHaveProperty("fleet_size");
  });
  it("rejects incomplete form and empty hospital defaults", () => {
    expect(() => buildRunRequest({ ...DEFAULT_FORM, seed: null }, hospitals)).toThrow(ApiError);
    expect(() => buildRunRequest(DEFAULT_FORM, [])).toThrow(/hospitals/);
  });
});

describe("apiClient", () => {
  it("fetches and types defaults", async () => {
    installFetch({});
    const d = await apiClient.getDefaults();
    expect(d.config.hospitals).toHaveLength(3);
    expect(d.allocation_strategies).toContain("nearest_capable");
  });
  it("maps backend 422 error bodies to ApiError", async () => {
    installFetch({
      run: async () => jsonResponse({ error: { code: "invalid_scenario", message: "seed must be an integer of at least 0." } }, 422),
    });
    await expect(apiClient.runSimulation({ seed: -1 })).rejects.toMatchObject({ status: 422, code: "invalid_scenario" });
  });
  it("validates run result shape and rejects malformed payloads", () => {
    expect(() => validateRunResult({ seed: 1 })).toThrow(ApiError);
    expect(() => validateRunResult(DEMO_FIXTURE)).not.toThrow();
  });
  it("converts network failures into a clear ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fetch failed"); }));
    await expect(apiClient.runSimulation({ seed: 1 })).rejects.toMatchObject({ code: "network_error" });
    await expect(apiClient.health()).resolves.toBe(false);
  });
});

describe("fixture-to-live transition (App integration)", () => {
  it("starts as DEMO, streams a paced live run, then shows the final live result", async () => {
    const ES = installEventSource();
    let sentBody: unknown = null;
    const fetchMock = installFetch({
      liveStart: async (body) => { sentBody = body; return jsonResponse({ session_id: "sess-1", status: "running", speed: 1, horizon_minutes: 120 }, 201); },
    });
    renderSimulationPage();
    expect(screen.getAllByText(/DEMO/).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: /run simulation/i }));

    // Live session started with the real-shaped request (config + speed).
    await waitFor(() => expect(ES.instances).toHaveLength(1));
    const startCalls = fetchMock.mock.calls.filter(
      (c) => String(c[0]).includes("/simulations/live") && (c[1] as RequestInit | undefined)?.method !== "DELETE" && !String(c[0]).match(/\/(pause|resume|speed)/),
    );
    expect(startCalls).toHaveLength(1);
    const body = sentBody as { config: { ambulances: unknown[]; seed: number }; speed: number };
    expect(body.config.seed).toBe(42);
    expect(body.config.ambulances).toHaveLength(6);
    expect(body.speed).toBe(1);

    // Streamed snapshot drives the running UI before completion.
    ES.instances[0].emit("snapshot", liveSnapshot("running", 30));
    expect(await screen.findByText(/Running simulation/)).toBeTruthy();
    expect(screen.getAllByText(/25%/).length).toBeGreaterThan(0);

    // Completion swaps in the final validated result.
    ES.instances[0].emit("completed", { session_id: "sess-1", result: { ...DEMO_FIXTURE, seed: 99 } });
    expect(await screen.findByText(/Simulation completed successfully/)).toBeTruthy();
    expect(screen.getByText(/Live simulation result/)).toBeTruthy();
    expect(screen.queryByText(/DEMO — fixture data/)).toBeNull();
    expect(ES.instances[0].closed).toBe(true);
  });

  it("instant run still works through the original POST /simulations/run contract", async () => {
    let sentBody: unknown = null;
    const fetchMock = installFetch({
      run: async (body) => { sentBody = body; return jsonResponse({ ...DEMO_FIXTURE, seed: 4242 }); },
    });
    renderSimulationPage();
    fireEvent.click(screen.getByRole("button", { name: /run instantly/i }));
    expect(await screen.findByText(/Simulation completed successfully/)).toBeTruthy();
    const runCalls = fetchMock.mock.calls.filter((c) => String(c[0]).includes("/simulations/run"));
    expect(runCalls).toHaveLength(1);
    expect((sentBody as { seed: number }).seed).toBe(42);
  });

  it("pause/resume/speed/reset drive the live session controls", async () => {
    const ES = installEventSource();
    const fetchMock = installFetch({});
    renderSimulationPage();
    fireEvent.click(screen.getByRole("button", { name: /run simulation/i }));
    await waitFor(() => expect(ES.instances).toHaveLength(1));
    ES.instances[0].emit("snapshot", liveSnapshot("running", 30));
    expect(await screen.findByText(/Running simulation/)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /^pause$/i }));
    await waitFor(() => expect(fetchMock.mock.calls.some((c) => String(c[0]).includes("/pause"))).toBe(true));
    expect(await screen.findByText(/Paused — live simulation held/)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /resume/i }));
    await waitFor(() => expect(fetchMock.mock.calls.some((c) => String(c[0]).includes("/resume"))).toBe(true));

    fireEvent.click(screen.getByRole("button", { name: "4×" }));
    await waitFor(() => expect(fetchMock.mock.calls.some((c) => String(c[0]).includes("/speed"))).toBe(true));

    fireEvent.click(screen.getByRole("button", { name: /reset/i }));
    await waitFor(() => expect(fetchMock.mock.calls.some((c) => (c[1] as RequestInit | undefined)?.method === "DELETE")).toBe(true));
    expect(await screen.findByText(/DEMO — fixture data/)).toBeTruthy();
  });

  it("backend validation error keeps previous (demo) results and shows the message", async () => {
    installEventSource();
    installFetch({
      liveStart: async () => jsonResponse({ error: { code: "invalid_scenario", message: "patient_count must be an integer of at least 1." } }, 422),
    });
    renderSimulationPage();
    fireEvent.click(screen.getByRole("button", { name: /run simulation/i }));
    expect(await screen.findByText(/patient_count must be an integer of at least 1/)).toBeTruthy();
    expect(screen.getAllByText(/DEMO/).length).toBeGreaterThan(0);
    expect(screen.queryByText(/completed successfully/i)).toBeNull();
  });

  it("network failure surfaces an error without crashing", async () => {
    const fetchMock = vi.fn(async (url: string) => {
      const u = String(url);
      if (u.includes("/health")) return jsonResponse({ status: "ok" });
      if (u.includes("/defaults")) return jsonResponse(defaultsPayload);
      if (u.includes("/live") || u.includes("/run")) throw new TypeError("fetch failed");
      return jsonResponse({}, 404);
    });
    vi.stubGlobal("fetch", fetchMock);
    renderSimulationPage();
    fireEvent.click(screen.getByRole("button", { name: /run simulation/i }));
    expect(await screen.findByText(/Could not reach the NAJDA Simulation API/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /run simulation/i })).toBeTruthy();
  });

  it("blocks duplicate live starts while a session is starting/active", async () => {
    const ES = installEventSource();
    const fetchMock = installFetch({ liveStartDelayMs: 250 });
    renderSimulationPage();
    const btn = screen.getByRole("button", { name: /run simulation/i });
    fireEvent.click(btn);
    await waitFor(() => expect((screen.getByRole("button", { name: /running/i }) as HTMLButtonElement).disabled).toBe(true));
    fireEvent.click(screen.getByRole("button", { name: /running/i }));
    await waitFor(() => expect(ES.instances).toHaveLength(1));
    ES.instances[0].emit("completed", { session_id: "sess-1", result: DEMO_FIXTURE });
    expect(await screen.findByText(/Simulation completed successfully/)).toBeTruthy();
    const startCalls = fetchMock.mock.calls.filter(
      (c) => String(c[0]).includes("/simulations/live") && (c[1] as RequestInit | undefined)?.method !== "DELETE" && !String(c[0]).match(/\/(pause|resume|speed)/),
    );
    expect(startCalls).toHaveLength(1);
  });
});
