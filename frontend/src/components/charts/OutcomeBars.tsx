import { formatMinutes } from "../../lib/format";

interface Row { label: string; minutes: number; color: string; }

/** Selected-run mean durations (minutes). Mean ambulance wait is excluded by design. */
export default function OutcomeBars({ rows }: { rows: Row[] }) {
  const max = Math.max(...rows.map((r) => r.minutes), 0.001);
  return (
    <div role="img" aria-label={rows.map((r) => `${r.label} ${formatMinutes(r.minutes)}`).join(", ")}>
      {rows.map((row) => (
        <div className="bar-row" key={row.label} style={{ gridTemplateColumns: "150px 1fr 84px" }}>
          <span>{row.label}</span>
          <span className="bar-track"><span className="bar-fill" style={{ display: "block", width: `${Math.max((row.minutes / max) * 100, row.minutes > 0 ? 2 : 0)}%`, background: row.color }} /></span>
          <span className="bar-value">{formatMinutes(row.minutes)}</span>
        </div>
      ))}
    </div>
  );
}
