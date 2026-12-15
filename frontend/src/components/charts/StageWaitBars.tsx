import { formatMinutes } from "../../lib/format";

interface Row { label: string; minutes: number; color: string; }

/** Mean waiting time by stage — Triage Wait and Treatment Wait ONLY.
 *  Mean ambulance waiting time is deliberately never shown in this frontend. */
export default function StageWaitBars({ triageWait, treatmentWait }: { triageWait: number; treatmentWait: number }) {
  const rows: Row[] = [
    { label: "Triage Wait", minutes: triageWait, color: "#2678D9" },
    { label: "Treatment Wait", minutes: treatmentWait, color: "#20A88A" },
  ];
  const max = Math.max(...rows.map((r) => r.minutes), 0.001);
  return (
    <div role="img" aria-label={`Mean waiting time by stage: Triage ${formatMinutes(triageWait)}, Treatment ${formatMinutes(treatmentWait)}.`}>
      {rows.map((row) => (
        <div className="bar-row" key={row.label}>
          <span>{row.label}</span>
          <span className="bar-track"><span className="bar-fill" style={{ display: "block", width: `${Math.max((row.minutes / max) * 100, row.minutes > 0 ? 2 : 0)}%`, background: row.color }} /></span>
          <span className="bar-value">{formatMinutes(row.minutes)}</span>
        </div>
      ))}
      <p className="panel-subtitle" style={{ marginTop: 8 }}>Mean minutes, patients who reached each stage in this run.</p>
    </div>
  );
}
