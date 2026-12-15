import { useNavigate } from "react-router-dom";
import type { SimulationRunResult } from "../../types/api";
import { configFor, distanceFromIncident, inventoryStatus, presentationStatus } from "../../lib/hospitalStatus";
import { formatPct } from "../../lib/format";
import StatusPill from "../cards/StatusPill";
import LineChart from "../charts/LineChart";
import { IconBed, IconHospital, IconPin, IconUsers } from "../shell/icons";
import { EmptyState } from "../states/States";
import { assignedCases, hospitalQueueSeries } from "../../lib/runSeries";

interface Props {
  run: SimulationRunResult;
  hospitalId: string | null;
  /** Hide the "View Details" navigation button (already on Hospital Network). */
  showViewDetails?: boolean;
}

export function utilBar(label: string, value: number, color = "#2678D9") {
  const pct = Math.max(0, Math.min(1, value));
  return (
    <div className="bar-row" key={label} style={{ gridTemplateColumns: "150px 1fr 64px" }}>
      <span>{label}</span>
      <span className="bar-track">
        <span className="bar-fill" style={{ display: "block", width: `${pct * 100}%`, background: color }} />
      </span>
      <span className="bar-value">{formatPct(value)}</span>
    </div>
  );
}

/** Selected-hospital details at the simulation horizon, shared by Map + Network pages. */
export default function HospitalDetailPanel({ run, hospitalId, showViewDetails = true }: Props) {
  const navigate = useNavigate();
  if (!hospitalId || !run.hospitals[hospitalId]) {
    return <EmptyState title="No hospital selected" message="Select a hospital marker to see its end-of-run details." />;
  }
  const stats = run.hospitals[hospitalId];
  const cfg = configFor(run.config.hospitals, hospitalId);
  const status = presentationStatus(hospitalId, stats, cfg, run.kpis);
  const dist = distanceFromIncident(run.config.hospitals, hospitalId, run.config.incident_x, run.config.incident_y);
  const busyTriageNote = cfg ? `${cfg.triage_staff} staff` : "—";
  const cases = assignedCases(run, hospitalId);
  const queueSeries = hospitalQueueSeries(run, hospitalId);
  const doctorUtil = cfg && cfg.doctors > 0 ? stats.busy_doctors / cfg.doctors : 0;
  const spaceUtil = cfg && cfg.treatment_spaces > 0 ? 1 - stats.available_spaces / cfg.treatment_spaces : 0;
  const currentLoad = (doctorUtil + spaceUtil) / 2;

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 4 }}>
        <span style={{ color: "var(--red)" }} aria-hidden><IconHospital width={26} height={26} /></span>
        <h3 style={{ fontSize: 16, fontWeight: 700, color: "var(--navy)" }}>{stats.name}</h3>
      </div>
      <div style={{ margin: "8px 0 12px" }}><StatusPill status={status} /></div>

      <div className="detail-rows">
        <div className="detail-row"><span className="k">Supported services</span><span className="v" style={{ textTransform: "capitalize" }}>{stats.supported_services.join(", ")}</span></div>
        {dist !== null && <div className="detail-row"><span className="k"><IconPin width={14} height={14} aria-hidden /> Synthetic distance from incident</span><span className="v">{dist.toFixed(1)} km</span></div>}
        <div className="detail-row"><span className="k"><IconBed width={14} height={14} aria-hidden /> Available treatment spaces</span><span className="v">{stats.available_spaces} / {stats.treatment_spaces}</span></div>
        <div className="detail-row"><span className="k"><IconUsers width={14} height={14} aria-hidden /> Instantaneous occupancy (avg. doctor &amp; space use)</span><span className="v">{formatPct(currentLoad)}</span></div>
        <div className="detail-row"><span className="k">Doctors busy / available</span><span className="v">{stats.busy_doctors} / {stats.available_doctors}</span></div>
        <div className="detail-row"><span className="k">Triage staff capacity</span><span className="v">{busyTriageNote}</span></div>
        <div className="detail-row"><span className="k">Triage queue</span><span className="v">{stats.triage_queue}</span></div>
        <div className="detail-row"><span className="k">Treatment queue</span><span className="v">{stats.treatment_queue}</span></div>
        <div className="detail-row"><span className="k">Inventory</span><span className="v">{inventoryStatus(stats)}</span></div>
        <div className="detail-row"><span className="k">Completed patients</span><span className="v">{stats.completed}</span></div>
      </div>

      <h4 style={{ fontSize: 13, fontWeight: 700, color: "var(--navy)", margin: "16px 0 6px" }}>
        Assigned Cases <span className="pill neutral" aria-label={`${cases.length} patients travelling to this hospital`}>{cases.length}</span>
      </h4>
      {cases.length > 0 ? (
        <ul className="assigned-list">
          {cases.map((p) => (
            <li key={p.patient_id}>
              <span className="assigned-dot" style={{ background: p.priority === "critical" ? "#E5484D" : p.priority === "high" ? "#F59E0B" : "#20A879" }} aria-hidden />
              <span style={{ textTransform: "capitalize" }}>{p.priority} priority</span>
              <span className="assigned-meta">{p.patient_id}{p.assigned_ambulance ? ` · ${p.assigned_ambulance}` : ""} · in transit</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="panel-subtitle">No patients currently travelling to this hospital at the horizon.</p>
      )}

      {queueSeries.length > 1 && (
        <>
          <h4 style={{ fontSize: 13, fontWeight: 700, color: "var(--navy)", margin: "16px 0 6px" }}>Queue trend over time</h4>
          <LineChart
            series={[{ label: "Patients in treatment queue", color: "#F59E0B", points: queueSeries }]}
            height={120}
            xMax={run.horizon_minutes}
            ariaLabel={`Queue length over simulated time for ${stats.name} (treatment stage patients).`}
          />
        </>
      )}

      <h4 style={{ fontSize: 13, fontWeight: 700, color: "var(--navy)", margin: "16px 0 6px" }}>Resource utilization</h4>
      {utilBar("Triage utilization", stats.utilization.triage, "#2678D9")}
      {utilBar("Doctor utilization", stats.utilization.doctors, "#20A88A")}
      {utilBar("Treatment-space utilization", stats.utilization.spaces, "#F59E0B")}

      <h4 style={{ fontSize: 13, fontWeight: 700, color: "var(--navy)", margin: "14px 0 6px" }}>Inventory summary</h4>
      <div className="detail-rows">
        {stats.inventory.map((item) => (
          <div className="detail-row" key={item.item_id}>
            <span className="k">{item.item_id}</span>
            <span className="v">on hand {item.on_hand} · stockout {item.stockout_units}</span>
          </div>
        ))}
      </div>

      {showViewDetails && (
        <button
          type="button"
          className="btn-primary"
          style={{ marginTop: 16 }}
          onClick={() => navigate(`/hospitals?hospital=${encodeURIComponent(hospitalId)}`)}
        >
          View Details →
        </button>
      )}
    </div>
  );
}
