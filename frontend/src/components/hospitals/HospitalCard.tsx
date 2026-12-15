import type { HospitalConfig, HospitalStats, RunKpis } from "../../types/api";
import { inventoryStatus, presentationStatus } from "../../lib/hospitalStatus";
import StatusPill from "../cards/StatusPill";

interface Props {
  config: HospitalConfig;
  stats: HospitalStats;
  kpis: RunKpis;
  selected: boolean;
  onSelect: (id: string) => void;
  badgeColor?: string;
}

const BADGE_COLORS = ["#2678D9", "#F59E0B", "#E5484D", "#20A88A", "#20A879"];

export default function HospitalCard({ config, stats, kpis, selected, onSelect, badgeColor: badgeColorProp }: Props) {
  const status = presentationStatus(config.hospital_id, stats, config, kpis);
  const badgeColor = badgeColorProp ?? BADGE_COLORS[Math.abs(config.hospital_id.split("").reduce((a, c) => a + c.charCodeAt(0), 0)) % BADGE_COLORS.length];
  return (
    <button
      type="button"
      className={`panel hospital-card${selected ? " selected" : ""}`}
      onClick={() => onSelect(config.hospital_id)}
      aria-pressed={selected}
      aria-label={`${stats.name}, status ${status}`}
    >
      <span className="hospital-card-head">
        <span className="hospital-badge" style={{ background: badgeColor }} aria-hidden>H</span>
        <span style={{ flex: 1, minWidth: 0 }}>
          <span className="hospital-name">{stats.name}</span>
          <span style={{ display: "block", fontSize: 12, color: "var(--text-secondary)" }}>{config.hospital_id} · {config.location_id}</span>
        </span>
        <StatusPill status={status} />
      </span>

      <span className="service-tags" aria-label="Supported services">
        {stats.supported_services.map((s) => (
          <span key={s} className="service-tag">{s}</span>
        ))}
      </span>

      <span className="detail-rows" style={{ marginTop: 6 }}>
        <span className="detail-row"><span className="k">Emergency capacity</span><span className="v">{config.treatment_spaces}</span></span>
        <span className="detail-row"><span className="k">Doctors busy</span><span className="v">{stats.busy_doctors} / {config.doctors}</span></span>
        <span className="detail-row"><span className="k">Treatment spaces available</span><span className="v">{stats.available_spaces} / {config.treatment_spaces}</span></span>
        <span className="detail-row"><span className="k">Queue length</span><span className="v">{stats.triage_queue + stats.treatment_queue}</span></span>
        <span className="detail-row"><span className="k">Inventory status</span><span className="v">{inventoryStatus(stats)}</span></span>
        <span className="detail-row"><span className="k">Triage staff capacity</span><span className="v">{config.triage_staff}</span></span>
      </span>
    </button>
  );
}
