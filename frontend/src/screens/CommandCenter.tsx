import type { SimulationRunResult } from "../types/api";
import Panel from "../components/cards/Panel";
import KpiCard from "../components/cards/KpiCard";
import PriorityDonut from "../components/charts/PriorityDonut";
import StageWaitBars from "../components/charts/StageWaitBars";
import LineChart from "../components/charts/LineChart";
import EventFeed from "../components/events/EventFeed";
import { EmptyState } from "../components/states/States";
import { IconAmbulance, IconBed, IconBell, IconBuilding, IconTrophy } from "../components/shell/icons";
import { cumulativeWaitingSeries } from "../lib/runSeries";
import { formatSimTime } from "../lib/format";

export default function CommandCenter({ run, live = true }: { run: SimulationRunResult | null; live?: boolean }) {
  const kpis = run?.kpis;
  const waitingSeries = run ? cumulativeWaitingSeries(run) : [];
  const onTrack = Boolean(run && kpis && kpis.hospitals_at_capacity.length === 0 && kpis.unallocated === 0);
  return (
    <>
      <div className="kpi-row">
        <KpiCard
          tint="red" icon={<IconBell width={19} height={19} />} label="Simulated Incident"
          value={run ? kpis!.generated : null}
          support={run ? `${run.incident.incident_id} · ${kpis!.generated} patients generated` : "No run yet"}
        />
        <KpiCard
          tint="teal" icon={<IconAmbulance width={19} height={19} />} label="Available Ambulances"
          value={kpis ? kpis.available_ambulances : null}
          support={run ? `Idle at horizon · fleet of ${run.ambulances.length}` : "Idle at horizon"}
        />
        <KpiCard
          tint="blue" icon={<IconBed width={19} height={19} />} label="Patients in Transit"
          value={kpis ? kpis.in_transit : null}
          support={kpis ? "At simulation horizon" : undefined}
          tooltip="Engine definition: patients whose status at the horizon is in_transit, ambulance_assigned, or picked_up."
        />
        <KpiCard
          tint="amber" icon={<IconBuilding width={19} height={19} />} label="Hospitals at Capacity"
          value={kpis ? kpis.hospitals_at_capacity.length : null}
          support={
            kpis
              ? kpis.hospitals_at_capacity.length > 0
                ? kpis.hospitals_at_capacity.join(", ")
                : "None at horizon"
              : undefined
          }
        />
      </div>

      <div className="grid-2">
        <Panel title="Patient Priority Mix" subtitle="Generated patients by triage priority">
          {run ? <PriorityDonut counts={kpis!.priority_counts} /> : <EmptyState title="No simulation run yet" message="Run a simulation to see the priority mix." />}
        </Panel>
        <Panel title="Event Feed" subtitle="Latest simulated events">
          {run ? <EventFeed events={run.event_log} /> : <EmptyState title="No events yet" message="Events will appear after a simulation run." />}
        </Panel>
      </div>

      <div className="grid-command-bottom">
        <Panel title="System Performance" subtitle="Cumulative average waiting time (triage + treatment) of completed patients">
          {run && waitingSeries.length > 0 ? (
            <>
              <LineChart
                series={[{ label: "Avg waiting (completed patients)", color: "#2678D9", points: waitingSeries }]}
                yUnit=" min"
                xMax={run.horizon_minutes}
                xFormat={(v) => formatSimTime(v)}
                ariaLabel={`System performance: cumulative average waiting time of completed patients over the ${run.horizon_minutes} simulated minutes.`}
              />
              <h4 className="chart-subheading">Mean Waiting Time by Stage</h4>
              <p className="panel-subtitle" style={{ marginBottom: 6 }}>Triage and treatment stages only</p>
              <StageWaitBars triageWait={kpis!.mean_triage_wait} treatmentWait={kpis!.mean_treatment_wait} />
            </>
          ) : run ? (
            <EmptyState title="No completed patients yet" message="System performance appears after a patient completes treatment." />
          ) : (
            <EmptyState title="No simulation run yet" message="Stage waiting times will appear after a run." />
          )}
        </Panel>
        <Panel title="Run Outcome" subtitle={live ? "Patient outcomes at the horizon" : "Patient outcomes at the horizon · demo fixture"}>
          {run ? (
            <>
              <div className="outcome-status" role="status">
                <span className={`outcome-status-icon${onTrack ? "" : " review"}`} aria-hidden>
                  <IconTrophy width={22} height={22} />
                </span>
                <span>
                  <span className="outcome-status-title">{onTrack ? "On Track" : "Needs Review"}</span>
                  <span className="outcome-status-text">
                    {onTrack
                      ? "No hospital at capacity and no unallocated patients at the horizon."
                      : "A hospital is at capacity or patients remain unallocated — review the results."}
                  </span>
                </span>
              </div>
              <div className="detail-rows" role="img" aria-label={`Run outcome: ${kpis!.completed} completed, ${kpis!.unallocated} unallocated, ${kpis!.still_in_system} still in system, ${kpis!.generated} generated.`}>
                <div className="detail-row"><span className="k">Completed</span><span className="v">{kpis!.completed}</span></div>
                <div className="detail-row"><span className="k">Unallocated</span><span className="v">{kpis!.unallocated}</span></div>
                <div className="detail-row"><span className="k">Still in System</span><span className="v">{kpis!.still_in_system}</span></div>
                <div className="detail-row"><span className="k">Generated total</span><span className="v">{kpis!.generated}</span></div>
              </div>
            </>
          ) : (
            <EmptyState title="No simulation run yet" message="Outcomes will appear after a run." />
          )}
        </Panel>
      </div>
    </>
  );
}
