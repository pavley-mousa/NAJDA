import { useEffect, useState } from "react";
import type { SimulationRunResult } from "../types/api";
import Panel from "../components/cards/Panel";
import SchematicMap from "../components/map/SchematicMap";
import HospitalDetailPanel from "../components/hospitals/HospitalDetailPanel";
import { EmptyState } from "../components/states/States";

export default function LiveOperationsMap({ run }: { run: SimulationRunResult | null }) {
  const firstId = run?.config.hospitals[0]?.hospital_id ?? null;
  const [selectedId, setSelectedId] = useState<string | null>(firstId);

  // Keep the selection valid when a new run replaces the displayed hospitals.
  useEffect(() => {
    if (run && (selectedId === null || !run.hospitals[selectedId])) {
      setSelectedId(firstId);
    }
  }, [run, selectedId, firstId]);

  if (!run) {
    return (
      <Panel title="Scenario map">
        <EmptyState title="No simulation run yet" message="The schematic map appears after a simulation run." />
      </Panel>
    );
  }

  return (
    <div className="map-layout">
      <section className="panel map-panel" aria-label="Schematic scenario map">
        <SchematicMap run={run} selectedHospitalId={selectedId} onSelectHospital={setSelectedId} />
      </section>
      <Panel title="Hospital Details" subtitle="End-of-run state at the simulation horizon">
        <HospitalDetailPanel run={run} hospitalId={selectedId} />
      </Panel>
    </div>
  );
}
