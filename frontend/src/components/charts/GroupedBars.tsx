export interface BarSeries { key: string; label: string; color: string; values: number[] }
interface Props {
  categories: string[];
  series: BarSeries[];
  /** 0..1 ratios rendered as %; otherwise raw units are labelled. */
  asPercent: boolean;
  unitLabel?: string;
}

/** Grouped vertical bars (hand-rolled SVG) with a text summary for screen readers. */
export default function GroupedBars({ categories, series, asPercent, unitLabel }: Props) {
  const W = 640, H = 230, padL = 44, padB = 34, padT = 12, plotW = W - padL - 16, plotH = H - padB - padT;
  const all = series.flatMap((s) => s.values);
  const max = Math.max(...all, asPercent ? 1 : 0, 0.001);
  const niceMax = asPercent ? 1 : max;
  const groupW = plotW / Math.max(categories.length, 1);
  const barW = Math.min(26, (groupW * 0.72) / Math.max(series.length, 1));
  const y = (v: number) => padT + plotH - (v / niceMax) * plotH;
  const ticks = asPercent ? [0, 0.5, 1] : [0, niceMax / 2, niceMax];

  const summary = categories.map((cat, i) =>
    `${cat}: ${series.map((s) => `${s.label} ${asPercent ? `${Math.round(s.values[i] * 100)}%` : s.values[i]}${unitLabel ?? ""}`).join(", ")}`,
  ).join("; ");

  return (
    <div>
      <div className="chart-legend" aria-hidden>
        {series.map((s) => (
          <span key={s.key} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
            <span style={{ width: 12, height: 12, borderRadius: 3, background: s.color, display: "inline-block" }} />
            {s.label}
          </span>
        ))}
      </div>
      <svg className="grouped-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Bar chart. ${summary}`} preserveAspectRatio="xMidYMid meet">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={padL} x2={W - 16} y1={y(t)} y2={y(t)} stroke="#E6ECF3" strokeWidth={1} />
            <text x={padL - 8} y={y(t) + 4} textAnchor="end" fontSize={11} fill="#94A3B8">
              {asPercent ? `${Math.round(t * 100)}%` : Number.isInteger(t) ? t : t.toFixed(1)}
            </text>
          </g>
        ))}
        {categories.map((cat, i) => {
          const gx = padL + i * groupW;
          const totalW = barW * series.length + (series.length - 1) * 4;
          return (
            <g key={cat}>
              {series.map((s, si) => {
                const v = s.values[i] ?? 0;
                const x = gx + (groupW - totalW) / 2 + si * (barW + 4);
                const h = (v / niceMax) * plotH;
                return (
                  <g key={s.key}>
                    <rect x={x} y={y(v)} width={barW} height={Math.max(h, v > 0 ? 2 : 0)} rx={3} fill={s.color} />
                    <title>{`${cat} — ${s.label}: ${asPercent ? `${Math.round(v * 100)}%` : v}${unitLabel ?? ""}`}</title>
                  </g>
                );
              })}
              <text x={gx + groupW / 2} y={H - 12} textAnchor="middle" fontSize={12} fill="#718096">{cat}</text>
            </g>
          );
        })}
      </svg>
      <p className="sr-only">{summary}</p>
    </div>
  );
}
