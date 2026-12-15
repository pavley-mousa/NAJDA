import { useMemo, useState } from "react";
import type { SimulationRunResult } from "../types/api";
import Panel from "../components/cards/Panel";
import ScenarioForm from "../components/simulation/ScenarioForm";
import StrategyRadioGroup, { STRATEGY_OPTIONS } from "../components/simulation/StrategyRadioGroup";
import ResultsSummary from "../components/simulation/ResultsSummary";
import OutcomeBars from "../components/charts/OutcomeBars";
import LineChart from "../components/charts/LineChart";
import { cumulativeWaitingSeries } from "../lib/runSeries";
import { formatSimTime } from "../lib/format";
import GroupedBars from "../components/charts/GroupedBars";
import { EmptyState } from "../components/states/States";
import { IconCheck, IconPlay } from "../components/shell/icons";
import { DEFAULT_FORM, validateScenario, type ScenarioFormState } from "../lib/validation";
import { useSimulation } from "../context/SimulationContext";
import { apiClient, buildRunRequest, ApiError } from "../lib/apiClient";

/**
 * The input page (Task 12C: real FastAPI integration).
 * The form is translated via buildRunRequest (fleet_size → explicit
 * ambulances list, mirroring the engine's default_ambulances) and executed
 * through SimulationContext. Results shown are ALWAYS the context run:
 * the labelled demo fixture until a validated live response replaces it.
 * Without a provider (isolated unit tests) it falls back to the 12B pending
 * notice and never fabricates a result.
 */
export default function SimulationResults({ run: runProp }: { run: SimulationRunResult | null }) {
  const sim = useSimulation();
  const run = runProp ?? sim?.run ?? null;
  const [form, setForm] = useState<ScenarioFormState>(DEFAULT_FORM);
  const [attempted, setAttempted] = useState(false);
  const [pendingIntegration, setPendingIntegration] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const errors = useMemo(() => validateScenario(form), [form]);
  const isValid = Object.keys(errors).length === 0;
  const showErrors = attempted || pendingIntegration ? errors : isValid ? {} : errors;
  const running = sim?.status === "running";
  const paused = sim?.status === "paused";
  const live = sim?.live ?? null;
  const liveActive = Boolean(live && (live.phase === "running" || live.phase === "paused"));
  const [speed, setSpeed] = useState<number>(1);

  function patch(p: Partial<ScenarioFormState>) {
    setForm((f) => ({ ...f, ...p }));
    setPendingIntegration(false);
    setLocalError(null);
    sim?.dismissError();
  }

  async function prepareRequest() {
    if (!sim) return null;
    let hospitals = sim.defaults?.config.hospitals;
    if (!hospitals) {
      const defaults = await apiClient.getDefaults();
      hospitals = defaults.config.hospitals;
    }
    return buildRunRequest(form, hospitals);
  }

  /** Primary action: watch the real engine execute, paced minute-by-minute. */
  async function handleRun() {
    setAttempted(true);
    setLocalError(null);
    if (!isValid || running || paused || liveActive) return;
    if (!sim) {
      setPendingIntegration(true);
      return;
    }
    try {
      const request = await prepareRequest();
      if (request) await sim.startLiveRun(request, speed);
    } catch (e) {
      setLocalError(e instanceof ApiError ? e.message : "Could not prepare the simulation request.");
    }
  }

  /** Secondary action: the original instant run (unchanged API contract). */
  async function handleInstantRun() {
    setAttempted(true);
    setLocalError(null);
    if (!isValid || running || paused || liveActive) return;
    if (!sim) {
      setPendingIntegration(true);
      return;
    }
    try {
      const request = await prepareRequest();
      if (request) await sim.runSimulation(request);
    } catch (e) {
      setLocalError(e instanceof ApiError ? e.message : "Could not prepare the simulation request.");
    }
  }

  function handleSpeed(next: number) {
    setSpeed(next);
    if (liveActive) void sim?.setLiveSpeed(next);
  }

  const errorEntries = Object.entries(showErrors);
  const ids = run?.config.hospitals.map((h) => h.hospital_id) ?? [];
  const labels = ids.map((id) => run?.hospitals[id]?.name.split(" (")[0] ?? id);

  return (
    <>
      {errorEntries.length > 0 && (
        <div className="form-error-summary" role="alert" aria-live="polite">
          <strong>Please fix the following before running:</strong>
          <ul>
            {errorEntries.map(([key, msg]) => (
              <li key={key}><a href={`#field-${key === "horizonMinutes" ? "horizon" : key}`}>{msg}</a></li>
            ))}
          </ul>
        </div>
      )}
      {pendingIntegration && isValid && !sim && (
        <p className="pending-notice" role="status">
          <strong>Backend integration pending (Task 12C).</strong> This form is fully validated locally, but no
          simulation was executed and no result was fabricated. Charts below show the labelled DEMO fixture run.
        </p>
      )}
      {sim?.status === "error" && (sim.error || localError) && (
        <div className="form-error-summary" role="alert">
          <strong>Simulation failed.</strong> {sim.error ?? localError} The previously displayed
          results were kept unchanged.
          <button type="button" className="link-button" onClick={() => { sim.dismissError(); setLocalError(null); }}>
            Dismiss
          </button>
        </div>
      )}
      {localError && sim?.status !== "error" && (
        <div className="form-error-summary" role="alert">
          <strong>Simulation failed.</strong> {localError}
        </div>
      )}
      {sim?.status === "success" && sim.source === "live" && (
        <p className="pending-notice" role="status" style={{ background: "var(--tint-teal)", borderColor: "#bfe6d5", color: "#157a56" }}>
          <strong>Simulation completed successfully.</strong> Live result from the NAJDA Simulation API
          (seed {run?.seed}, horizon {run?.horizon_minutes} min). All pages now show this run.
        </p>
      )}
      {sim && sim.source === "demo" && sim.status !== "running" && (
        <p className="field-hint" role="status">
          Showing the labelled DEMO fixture. Pressing Run Simulation executes a real run on the backend
          {sim.backendReachable === false ? " — backend currently unreachable (start it on http://localhost:8000)" : ""}.
        </p>
      )}

      <div className="sim-grid-row1">
        <Panel title="Scenario Configuration" style={{ gridColumn: "span 3" }}>
          <ScenarioForm
            form={form}
            errors={isValid ? {} : showErrors}
            onChange={patch}
            engineConfig={run?.config}
          />
        </Panel>

        <Panel title="Allocation Strategies" style={{ gridColumn: "span 3" }}>
          <StrategyRadioGroup value={form.strategy} onChange={(strategy) => patch({ strategy })} />
          <button
            type="button"
            className="btn-primary"
            style={{ marginTop: 18 }}
            disabled={!isValid || running || paused || liveActive}
            aria-describedby={!isValid ? "run-disabled-hint" : undefined}
            aria-busy={running}
            onClick={() => { void handleRun(); }}
          >
            <IconPlay width={16} height={16} /> {running ? "Running…" : paused ? "Paused" : "Run Simulation"}
          </button>
          {!isValid ? (
            <p className="field-hint" id="run-disabled-hint">Fix the highlighted fields to enable Run.</p>
          ) : paused ? (
            <p className="field-hint" role="status">Paused — the backend engine is holding at the current simulated time.</p>
          ) : running ? (
            <p className="field-hint" role="status">Watching the real engine execute live — navigate freely, the run continues.</p>
          ) : (
            <p className="field-hint">Executes a real, paced simulation on the backend (1× = 1 simulated minute per real second).</p>
          )}

          <div className="live-controls" aria-label="Live playback controls">
            <div className="preset-row" role="group" aria-label="Playback speed">
              {[1, 2, 4].map((s) => (
                <button
                  key={s}
                  type="button"
                  className="preset-chip"
                  aria-pressed={speed === s}
                  onClick={() => handleSpeed(s)}
                >
                  {s}×
                </button>
              ))}
              <span className="field-hint" style={{ alignSelf: "center" }}>playback speed</span>
            </div>
            <div className="live-btnrow">
              <button
                type="button"
                className="preset-chip"
                disabled={!liveActive}
                aria-pressed={paused}
                onClick={() => { void (paused ? sim?.resumeLiveRun() : sim?.pauseLiveRun()); }}
              >
                {paused ? "Resume" : "Pause"}
              </button>
              <button
                type="button"
                className="preset-chip"
                disabled={!live}
                onClick={() => sim?.resetLiveRun()}
              >
                Reset
              </button>
              <button
                type="button"
                className="link-button"
                disabled={!isValid || liveActive}
                onClick={() => { void handleInstantRun(); }}
              >
                Run instantly instead
              </button>
            </div>
            {live && (
              <div className="live-progress" role="status" aria-live="polite">
                <progress value={Math.round(live.progressPct)} max={100} aria-label="Simulation progress" />
                <span>
                  {live.phase === "failed"
                    ? "Live simulation failed."
                    : live.phase === "completed"
                      ? `Completed · ${formatSimTime(run?.horizon_minutes ?? live.simTime)} simulated`
                      : `${paused ? "Paused" : "Running"} · ${Math.round(live.progressPct)}% · ${formatSimTime(live.simTime)} / ${formatSimTime(run?.horizon_minutes ?? 0)} simulated at ${live.speed}×`}
                </span>
              </div>
            )}
          </div>
        </Panel>

        <Panel
          title="Average Waiting Time"
          subtitle={`Cumulative average (triage + treatment) of completed patients · ${
            STRATEGY_OPTIONS.find((s) => s.value === run?.strategy)?.label ?? run?.strategy ?? "selected run"
          }`}
          style={{ gridColumn: "span 6" }}
        >
          {run && cumulativeWaitingSeries(run).length > 0 ? (
            <LineChart
              series={[
                {
                  label: STRATEGY_OPTIONS.find((s) => s.value === run.strategy)?.label ?? run.strategy,
                  color: "#2678D9",
                  points: cumulativeWaitingSeries(run),
                },
              ]}
              yUnit=" min"
              height={340}
              xMax={run.horizon_minutes}
              xFormat={(v) => formatSimTime(v)}
              ariaLabel={`Average waiting time over simulated time for the ${run.strategy} run.`}
            />
          ) : liveActive ? (
            <EmptyState title="Simulation running live" message={`No patient has completed yet at ${formatSimTime(live?.simTime ?? 0)} simulated — the curve appears at the first completion.`} />
          ) : (
            <EmptyState title="No run displayed" message="Average waiting time will appear after a successful run." />
          )}
        </Panel>
      </div>

      <div className="sim-grid-row2">
        <Panel title="Hospital Utilization" subtitle="Displayed run · % of capacity over the horizon" style={{ gridColumn: "span 7" }}>
          {run ? (
            <GroupedBars
              categories={labels}
              asPercent
              series={[
                { key: "triage", label: "Triage utilization", color: "#2678D9", values: ids.map((id) => run.hospitals[id]?.utilization.triage ?? 0) },
                { key: "doctors", label: "Doctors utilization", color: "#20A88A", values: ids.map((id) => run.hospitals[id]?.utilization.doctors ?? 0) },
                { key: "spaces", label: "Treatment-space utilization", color: "#F59E0B", values: ids.map((id) => run.hospitals[id]?.utilization.spaces ?? 0) },
              ]}
            />
          ) : (
            <EmptyState title="No run displayed" message="Utilization will appear after a successful run." />
          )}
        </Panel>
        <Panel
          title="Results Summary"
          subtitle={sim?.source === "live" ? "Live run from the NAJDA Simulation API" : "Displayed (demo fixture) run"}
          style={{ gridColumn: "span 5" }}
        >
          {run ? (
            <>
              <ResultsSummary kpis={run.kpis} />
              <h4 className="chart-subheading">Selected-Run Outcomes (min)</h4>
              <OutcomeBars
                rows={[
                  { label: "Mean Response Time", minutes: run.kpis.mean_response_time, color: "#2678D9" },
                  { label: "Mean System Time", minutes: run.kpis.mean_system_time, color: "#20A88A" },
                  { label: "Mean Triage Wait", minutes: run.kpis.mean_triage_wait, color: "#F59E0B" },
                  { label: "Mean Treatment Wait", minutes: run.kpis.mean_treatment_wait, color: "#8B5CF6" },
                ]}
              />
              {sim?.status === "success" && sim.source === "live" && (
                <div className="summary-success" role="status">
                  <IconCheck width={16} height={16} aria-hidden /> Simulation Completed Successfully!
                </div>
              )}
            </>
          ) : (
            <EmptyState title="No run displayed" message="Summary tiles will appear after a successful run." />
          )}
        </Panel>
      </div>
    </>
  );
}
