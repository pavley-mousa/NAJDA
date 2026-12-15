import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import type { SimulationRunResult } from "../types/api";
import Panel from "../components/cards/Panel";
import HospitalCard from "../components/hospitals/HospitalCard";
import HospitalDetailPanel from "../components/hospitals/HospitalDetailPanel";
import QueueUtilizationTabs from "../components/hospitals/QueueUtilizationTabs";
import { EmptyState } from "../components/states/States";
import { waitingByPriority } from "../lib/runSeries";

const BADGE_COLORS = ["#2678D9", "#F59E0B", "#E5484D", "#20A88A", "#20A879"];
const PRIORITY_ROWS = [
  { key: "critical" as const, label: "Critical", color: "#E5484D" },
  { key: "high" as const, label: "High", color: "#F59E0B" },
  { key: "normal" as const, label: "Normal", color: "#20A879" },
];

export default function HospitalNetwork({ run }: { run: SimulationRunResult | null }) {
  const [params] = useSearchParams();
  const preselected = params.get("hospital");
  const firstId = run?.config.hospitals[0]?.hospital_id ?? null;
  const [selectedId, setSelectedId] = useState<string | null>(preselected ?? firstId);

  // "View Details" from the map preselects via ?hospital=…
  useEffect(() => {
    if (preselected) setSelectedId(preselected);
  }, [preselected]);

  if (!run) {
    return (
      <Panel title="Hospital Network">
        <EmptyState title="No simulation run yet" message="Hospital cards appear after a simulation run." />
      </Panel>
    );
  }

  const waiting = waitingByPriority(run);
  const waitingMax = Math.max(...PRIORITY_ROWS.map((r) => waiting[r.key]), 1);

  return (
    <>
      <div className="hospital-grid" role="group" aria-label="Hospitals">
        {run.config.hospitals.map((cfg, i) => {
          const stats = run.hospitals[cfg.hospital_id];
          if (!stats) return null;
          return (
            <HospitalCard
              key={cfg.hospital_id}
              config={cfg}
              stats={stats}
              kpis={run.kpis}
              selected={selectedId === cfg.hospital_id}
              onSelect={setSelectedId}
              badgeColor={BADGE_COLORS[i % BADGE_COLORS.length]}
            />
          );
        })}
      </div>

      <div className="grid-command-bottom">
        <Panel title="Queues & Utilization" subtitle="End-of-run snapshots per hospital">
          <h4 className="chart-subheading" style={{ marginTop: 0 }}>Waiting Patients by Priority</h4>
          <p className="panel-subtitle" style={{ marginBottom: 8 }}>
            Patients in the triage or treatment queue at the simulation horizon, by priority.
          </p>
          <div role="img" aria-label={`Waiting patients by priority: ${PRIORITY_ROWS.map((r) => `${r.label} ${waiting[r.key]}`).join(", ")}.`}>
            {PRIORITY_ROWS.map((r) => (
              <div className="bar-row" key={r.key} style={{ gridTemplateColumns: "86px 1fr 44px" }}>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 7 }}>
                  <span aria-hidden style={{ width: 10, height: 10, borderRadius: "50%", background: r.color, display: "inline-block" }} />
                  {r.label}
                </span>
                <span className="bar-track"><span className="bar-fill" style={{ display: "block", width: `${(waiting[r.key] / waitingMax) * 100}%`, background: r.color }} /></span>
                <span className="bar-value">{waiting[r.key]}</span>
              </div>
            ))}
          </div>
          <div style={{ marginTop: 18 }}>
            <QueueUtilizationTabs run={run} />
          </div>
        </Panel>
        <Panel title="Hospital Details" subtitle="Selected hospital at the simulation horizon">
          <HospitalDetailPanel run={run} hospitalId={selectedId} showViewDetails={false} />
        </Panel>
      </div>
    </>
  );
}
