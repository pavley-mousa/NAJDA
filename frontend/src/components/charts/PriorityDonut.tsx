import type { Priority } from "../../types/api";

const SEGMENTS: { key: Priority; label: string; color: string }[] = [
  { key: "critical", label: "Critical", color: "#E5484D" },
  { key: "high", label: "High", color: "#F59E0B" },
  { key: "normal", label: "Normal", color: "#20A879" },
];

export default function PriorityDonut({ counts }: { counts: Record<Priority, number> }) {
  const total = SEGMENTS.reduce((s, seg) => s + (counts[seg.key] ?? 0), 0);
  const R = 52;
  const circumference = 2 * Math.PI * R;
  let offset = 0;
  const arcs = SEGMENTS.map((seg) => {
    const value = counts[seg.key] ?? 0;
    const frac = total > 0 ? value / total : 0;
    const arc = { ...seg, value, frac, dash: frac * circumference, offset };
    offset += frac * circumference;
    return arc;
  });

  return (
    <div>
      <div className="donut-wrap">
        <svg width={150} height={150} viewBox="0 0 150 150" role="img"
          aria-label={`Patient priority mix: ${arcs.map((a) => `${a.label} ${a.value}`).join(", ")}. Total ${total} generated patients.`}>
          <circle cx={75} cy={75} r={R} fill="none" stroke="#EDF2F7" strokeWidth={17} />
          {arcs.filter((a) => a.frac > 0).map((a) => (
            <circle key={a.key} cx={75} cy={75} r={R} fill="none" stroke={a.color} strokeWidth={17}
              strokeDasharray={`${Math.max(a.dash - 2, 0.5)} ${circumference - a.dash + 2}`}
              strokeDashoffset={-a.offset} transform="rotate(-90 75 75)" strokeLinecap="butt" />
          ))}
          <text x={75} y={72} textAnchor="middle" fontSize={25} fontWeight={800} fill="#142D4E">{total}</text>
          <text x={75} y={92} textAnchor="middle" fontSize={11} fill="#718096">Total</text>
        </svg>
        <ul className="legend-list">
          {arcs.map((a) => (
            <li key={a.key} className="legend-item">
              <span className="legend-swatch" style={{ background: a.color }} aria-hidden />
              <span>{a.label}</span>
              <span className="legend-count">{a.value} ({total > 0 ? Math.round(a.frac * 100) : 0}%)</span>
            </li>
          ))}
        </ul>
      </div>
      <p className="sr-only">
        Generated patients by priority — {arcs.map((a) => `${a.label}: ${a.value}`).join("; ")}.
      </p>
    </div>
  );
}
