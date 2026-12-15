import type { ReactNode } from "react";
import { IconUsers } from "../shell/icons";

interface Props {
  label: string;
  /** null renders the pre-run "—" placeholder, never a misleading zero. */
  value: ReactNode;
  support?: ReactNode;
  tint: "red" | "teal" | "blue" | "amber";
  icon: ReactNode;
  tooltip?: string;
}

export default function KpiCard({ label, value, support, tint, icon, tooltip }: Props) {
  return (
    <div className={`kpi-card tint-${tint}`}>
      <div className="kpi-icon" aria-hidden>{icon}</div>
      <div className="kpi-value">{value ?? "—"}</div>
      <div className="kpi-label">
        {label}
        {tooltip ? (
          <span title={tooltip} aria-label={`${label}: ${tooltip}`} style={{ marginLeft: 6, color: "var(--text-muted)" }}>
            <IconUsers width={13} height={13} aria-hidden />
          </span>
        ) : null}
      </div>
      {support ? <div className="kpi-support">{support}</div> : null}
    </div>
  );
}
