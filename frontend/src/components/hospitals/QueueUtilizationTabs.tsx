import { useState } from "react";
import type { SimulationRunResult } from "../../types/api";
import GroupedBars from "../charts/GroupedBars";

type Tab = "queues" | "utilization";

/** Lower Hospital Network panels: Queue Length / Hospital Utilization tabs.
 *  Values are end-of-run (simulation horizon) snapshots. */
export default function QueueUtilizationTabs({ run }: { run: SimulationRunResult }) {
  const [tab, setTab] = useState<Tab>("queues");
  const ids = run.config.hospitals.map((h) => h.hospital_id);
  const labels = ids.map((id) => run.hospitals[id]?.name.split(" (")[0] ?? id);

  return (
    <div>
      <div className="tabs" role="tablist" aria-label="Hospital queue and utilization charts">
        <button type="button" role="tab" className="tab" aria-selected={tab === "queues"}
          onClick={() => setTab("queues")}>Queue Length</button>
        <button type="button" role="tab" className="tab" aria-selected={tab === "utilization"}
          onClick={() => setTab("utilization")}>Hospital Utilization</button>
      </div>
      <p className="panel-subtitle" style={{ marginBottom: 10 }}>
        {tab === "queues"
          ? "Patients physically waiting at the simulation horizon (end of run)."
          : "Resource utilization over the run horizon (busy time ÷ capacity × horizon)."}
      </p>
      {tab === "queues" ? (
        <GroupedBars
          categories={labels}
          asPercent={false}
          unitLabel=" patients"
          series={[
            { key: "triage", label: "Triage queue", color: "#2678D9", values: ids.map((id) => run.hospitals[id]?.triage_queue ?? 0) },
            { key: "treatment", label: "Treatment queue", color: "#20A88A", values: ids.map((id) => run.hospitals[id]?.treatment_queue ?? 0) },
          ]}
        />
      ) : (
        <GroupedBars
          categories={labels}
          asPercent
          series={[
            { key: "triage", label: "Triage", color: "#2678D9", values: ids.map((id) => run.hospitals[id]?.utilization.triage ?? 0) },
            { key: "doctors", label: "Doctors", color: "#20A88A", values: ids.map((id) => run.hospitals[id]?.utilization.doctors ?? 0) },
            { key: "spaces", label: "Treatment Spaces", color: "#F59E0B", values: ids.map((id) => run.hospitals[id]?.utilization.spaces ?? 0) },
          ]}
        />
      )}
    </div>
  );
}
