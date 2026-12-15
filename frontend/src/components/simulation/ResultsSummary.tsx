import type { RunKpis } from "../../types/api";
import { formatMinutes } from "../../lib/format";
import { IconAmbulance, IconClock, IconGauge } from "../shell/icons";

/** Results Summary tiles for the currently displayed run. */
export default function ResultsSummary({ kpis }: { kpis: RunKpis }) {
  const pct = kpis.generated > 0 ? Math.round((kpis.completed / kpis.generated) * 100) : 0;
  const tiles = [
    {
      icon: <IconClock width={20} height={20} />,
      color: "#2678D9",
      value: formatMinutes(kpis.mean_triage_wait + kpis.mean_treatment_wait),
      label: "Avg Waiting Time",
      title: "Mean triage wait + mean treatment wait",
    },
    {
      icon: <IconAmbulance width={20} height={20} />,
      color: "#20A88A",
      value: `${Math.round(kpis.mean_ambulance_util * 100)}%`,
      label: "Ambulance Utilization",
      title: "Mean ambulance utilization over the horizon",
    },
    {
      icon: <IconGauge width={20} height={20} />,
      color: "#F59E0B",
      value: `${pct}%`,
      label: "Completion Rate",
      title: `${kpis.completed} of ${kpis.generated} generated patients completed`,
    },
  ];
  return (
    <div className="result-tiles" role="group" aria-label="Results summary">
      {tiles.map((t) => (
        <div className="result-tile" key={t.label} title={t.title}>
          <div className="result-tile-icon" style={{ color: t.color }} aria-hidden>{t.icon}</div>
          <div className="v">{t.value}</div>
          <div className="l">{t.label}</div>
        </div>
      ))}
    </div>
  );
}
