import type { SeriesPoint } from "../../lib/runSeries";

interface Props {
  /** One or more series sharing a single y-axis (same unit). */
  series: { label: string; color: string; points: SeriesPoint[] }[];
  yUnit?: string;
  xMax?: number;
  xFormat?: (v: number) => string;
  height?: number;
  ariaLabel?: string;
}

const W = 640;
const padL = 46;
const padR = 14;
const padT = 14;

/** Hand-rolled SVG line chart: thin 2px lines, >=8px markers, hover <title>s,
 *  legend for >=2 series, recessive gridlines, text in text tokens. */
export default function LineChart({ series, yUnit = "", xMax, height = 210, xFormat, ariaLabel }: Props) {
  const padB = 30;
  const H = height;
  const plotW = W - padL - padR;
  const plotH = H - padB - padT;
  const all = series.flatMap((s) => s.points);
  if (all.length === 0) return null;
  const xLimit = xMax ?? Math.max(...all.map((p) => p.x), 1);
  const yMaxRaw = Math.max(...all.map((p) => p.y), 0.001);
  const yMax = yMaxRaw * 1.15;
  const x = (v: number) => padL + (v / xLimit) * plotW;
  const y = (v: number) => padT + plotH - (v / yMax) * plotH;
  const yTicks = [0, yMaxRaw / 2, yMaxRaw].map((v) => Math.round(v * 10) / 10);
  const xTicks = [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(xLimit * f));

  const summary = series
    .map((s) => `${s.label}: ${s.points.map((p) => `${p.y.toFixed(1)}${yUnit}`).join(", ")}`)
    .join("; ");

  return (
    <div>
      {series.length > 1 && (
        <div className="chart-legend" aria-hidden>
          {series.map((s) => (
            <span key={s.label} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <span style={{ width: 14, height: 3, borderRadius: 2, background: s.color, display: "inline-block" }} />
              {s.label}
            </span>
          ))}
        </div>
      )}
      <svg
        className="grouped-chart"
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={ariaLabel ?? `Line chart. ${summary}`}
        preserveAspectRatio="xMidYMid meet"
      >
        {yTicks.map((t, i) => (
          <g key={i}>
            <line x1={padL} x2={W - padR} y1={y(t)} y2={y(t)} stroke="#E6ECF3" strokeWidth={1} />
            <text x={padL - 8} y={y(t) + 4} textAnchor="end" fontSize={11} fill="#94A3B8">
              {Number.isInteger(t) ? t : t.toFixed(1)}
            </text>
          </g>
        ))}
        {xTicks.map((t, i) => (
          <text
            key={i}
            x={i === xTicks.length - 1 ? x(t) - 2 : i === 0 ? x(t) + 2 : x(t)}
            y={H - 10}
            textAnchor={i === xTicks.length - 1 ? "end" : i === 0 ? "start" : "middle"}
            fontSize={11}
            fill="#94A3B8"
          >
            {xFormat ? xFormat(t) : `${t}`}
          </text>
        ))}
        {series.map((s) => (
          <g key={s.label}>
            <polyline
              points={s.points.map((p) => `${x(p.x)},${y(p.y)}`).join(" ")}
              fill="none"
              stroke={s.color}
              strokeWidth={2}
              strokeLinejoin="round"
              strokeLinecap="round"
            />
            {s.points.map((p, i) => (
              <g key={i}>
                <circle cx={x(p.x)} cy={y(p.y)} r={4} fill={s.color} stroke="#ffffff" strokeWidth={2} />
                <title>{`${s.label} — t=${xFormat ? xFormat(p.x) : p.x} : ${p.y.toFixed(1)}${yUnit}`}</title>
              </g>
            ))}
          </g>
        ))}
      </svg>
      <p className="sr-only">{ariaLabel ?? summary}</p>
    </div>
  );
}
