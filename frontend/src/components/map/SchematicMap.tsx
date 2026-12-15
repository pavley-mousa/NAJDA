import { useMemo, useState } from "react";
import type { AmbulanceStats, HospitalConfig } from "../../types/api";
import { presentationStatus, type PresentationStatus } from "../../lib/hospitalStatus";
import type { SimulationRunResult } from "../../types/api";

export const STATUS_COLORS: Record<PresentationStatus, string> = {
  Normal: "#20A879",
  Busy: "#F59E0B",
  Full: "#E5484D",
};

interface Props {
  run: SimulationRunResult;
  selectedHospitalId: string | null;
  onSelectHospital: (id: string) => void;
}

export function mapBounds(run: SimulationRunResult) {
  const xs = [...run.config.hospitals.map((h) => h.x), run.config.incident_x, ...run.ambulances.map((a) => a.x)];
  const ys = [...run.config.hospitals.map((h) => h.y), run.config.incident_y, ...run.ambulances.map((a) => a.y)];
  const padX = Math.max((Math.max(...xs) - Math.min(...xs)) * 0.18, 1.5);
  const padY = Math.max((Math.max(...ys) - Math.min(...ys)) * 0.18, 1.5);
  return {
    minX: Math.min(...xs) - padX, maxX: Math.max(...xs) + padX,
    minY: Math.min(...ys) - padY, maxY: Math.max(...ys) + padY,
  };
}

function ticks(min: number, max: number): number[] {
  const span = max - min;
  const step = span > 16 ? 4 : span > 8 ? 2 : 1;
  const out: number[] = [];
  for (let v = Math.ceil(min / step) * step; v <= max; v += step) out.push(Math.round(v * 10) / 10);
  return out;
}

/** Deterministic pseudo-random 0..1 from grid indices (stable backdrop blocks). */
function hash2(a: number, b: number): number {
  const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453;
  return s - Math.floor(s);
}

/**
 * Stylized schematic map over the synthetic km grid — NOT a geographic map:
 * the street/river backdrop is decorative only, and every marker is plotted
 * at its true synthetic coordinate. Ambulance markers show end-of-run
 * positions only (slightly fanned out when several share one coordinate).
 */
export default function SchematicMap({ run, selectedHospitalId, onSelectHospital }: Props) {
  const [zoom, setZoom] = useState(1);
  const bounds = useMemo(() => mapBounds(run), [run]);
  const { minX, maxX, minY, maxY } = bounds;
  const width = (maxX - minX) / zoom;
  const height = (maxY - minY) / zoom;
  const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
  const vx = cx - width / 2, vy = cy - height / 2;
  const xTicks = ticks(minX, maxX);
  const yTicks = ticks(minY, maxY);
  const sx = (x: number) => x;
  const sy = (y: number) => minY + maxY - y; // flip: larger data-y appears higher

  const statusOf = (h: HospitalConfig): PresentationStatus => {
    const stats = run.hospitals[h.hospital_id];
    return stats ? presentationStatus(h.hospital_id, stats, h, run.kpis) : "Normal";
  };

  // Decorative city-block backdrop (data-space grid cells).
  const cols = 16;
  const rows = 12;
  const cellW = width / cols;
  const cellH = height / rows;
  const blocks = [];
  for (let i = 0; i < cols; i++) {
    for (let j = 0; j < rows; j++) {
      const r = hash2(i + Math.round(vx), j + Math.round(vy));
      const fill = r < 0.14 ? "#E3EFE0" : r < 0.3 ? "#EFE9DB" : "#F8F7F2";
      blocks.push(
        <rect key={`b-${i}-${j}`} x={vx + i * cellW + cellW * 0.08} y={vy + j * cellH + cellH * 0.1}
          width={cellW * 0.84} height={cellH * 0.8} rx={cellW * 0.06} fill={fill} />,
      );
    }
  }

  const riverPath = `M ${vx + width * 0.52} ${vy} C ${vx + width * 0.62} ${vy + height * 0.3}, ${vx + width * 0.78} ${vy + height * 0.42}, ${vx + width * 0.86} ${vy + height * 0.68} C ${vx + width * 0.92} ${vy + height * 0.86}, ${vx + width * 0.9} ${vy + height * 0.94}, ${vx + width * 0.97} ${vy + height}`;
  const roadSet = [
    `M ${vx} ${vy + height * 0.22} H ${vx + width}`,
    `M ${vx} ${vy + height * 0.58} H ${vx + width}`,
    `M ${vx} ${vy + height * 0.82} H ${vx + width}`,
    `M ${vx + width * 0.18} ${vy} V ${vy + height}`,
    `M ${vx + width * 0.45} ${vy} V ${vy + height}`,
    `M ${vx + width * 0.72} ${vy} V ${vy + height}`,
    `M ${vx} ${vy + height * 0.4} C ${vx + width * 0.4} ${vy + height * 0.52}, ${vx + width * 0.65} ${vy + height * 0.3}, ${vx + width} ${vy + height * 0.46}`,
    `M ${vx + width * 0.1} ${vy + height} C ${vx + width * 0.3} ${vy + height * 0.6}, ${vx + width * 0.55} ${vy + height * 0.45}, ${vx + width * 0.8} ${vy}`,
  ];

  return (
    <div className="map-canvas">
      <div className="map-toolbar" role="group" aria-label="Map zoom controls">
        <button type="button" className="icon-button" aria-label="Zoom in" onClick={() => setZoom((z) => Math.min(z * 1.35, 3))}>+</button>
        <button type="button" className="icon-button" aria-label="Zoom out" onClick={() => setZoom((z) => Math.max(z / 1.35, 1))}>−</button>
        <button type="button" className="icon-button" aria-label="Reset view" onClick={() => setZoom(1)}>◎</button>
      </div>

      <svg
        viewBox={`${vx} ${vy} ${width} ${height}`}
        preserveAspectRatio="xMidYMid meet"
        role="group"
        aria-label="Schematic simulation map showing hospitals, the synthetic incident, and end-of-run ambulance positions on a coordinate grid"
        style={{ minHeight: 480, height: "auto" }}
      >
        <rect x={vx} y={vy} width={width} height={height} fill="#F4F3EC" />
        {blocks}
        <path d={riverPath} fill="none" stroke="#BFE0F0" strokeWidth={height * 0.085} strokeLinecap="round" />
        {roadSet.map((d, i) => (
          <path key={`rc-${i}`} d={d} fill="none" stroke="#D9DFE7" strokeWidth={width * 0.022} strokeLinecap="round" />
        ))}
        {roadSet.map((d, i) => (
          <path key={`r-${i}`} d={d} fill="none" stroke="#FFFFFF" strokeWidth={width * 0.015} strokeLinecap="round" />
        ))}

        {xTicks.map((x) => (
          <text key={`x${x}`} x={sx(x)} y={vy + height - height * 0.012} textAnchor="middle" fontSize={height * 0.024} fill="#94A3B8">{x}</text>
        ))}
        {yTicks.map((y) => (
          <text key={`y${y}`} x={vx + width * 0.01} y={sy(y) - height * 0.008} fontSize={height * 0.024} fill="#94A3B8">{y}</text>
        ))}

        {/* solid links: incident -> hospitals, colored by hospital status */}
        {run.config.hospitals.map((h) => (
          <line key={`link-${h.hospital_id}`} x1={sx(run.config.incident_x)} y1={sy(run.config.incident_y)}
            x2={sx(h.x)} y2={sy(h.y)} stroke={STATUS_COLORS[statusOf(h)]} strokeWidth={width / 300} opacity={0.75}
            strokeLinecap="round" />
        ))}

        {/* incident marker */}
        <g transform={`translate(${sx(run.config.incident_x)} ${sy(run.config.incident_y)})`} role="img"
          aria-label={`Synthetic incident ${run.incident.incident_id} at X ${run.config.incident_x}, Y ${run.config.incident_y}`}>
          <title>{`Incident ${run.incident.incident_id} (synthetic)`}</title>
          <circle r={height * 0.06} fill="#E5484D" opacity={0.13} />
          <circle r={height * 0.042} fill="#E5484D" opacity={0.18} />
          <path d={`M 0 ${-height * 0.027} L ${width * 0.018} ${height * 0.02} L ${-width * 0.018} ${height * 0.02} Z`} fill="#E5484D" stroke="#ffffff" strokeWidth={width / 320} />
          <text y={height * 0.013} textAnchor="middle" fontSize={height * 0.028} fontWeight={800} fill="#fff">!</text>
        </g>

        {/* hospital markers */}
        {run.config.hospitals.map((h) => {
          const status = statusOf(h);
          const color = STATUS_COLORS[status];
          const selected = h.hospital_id === selectedHospitalId;
          return (
            <g key={h.hospital_id} transform={`translate(${sx(h.x)} ${sy(h.y)})`}
              role="button" tabIndex={0}
              aria-label={`Hospital ${h.name}, status ${status}. Select for details.`}
              aria-pressed={selected}
              style={{ cursor: "pointer" }}
              onClick={() => onSelectHospital(h.hospital_id)}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelectHospital(h.hospital_id); } }}>
              <title>{`${h.hospital_id} — ${h.name} (${status})`}</title>
              {selected && <circle r={height * 0.055} fill="none" stroke={color} strokeWidth={width / 220} strokeDasharray={`${width / 160} ${width / 180}`} />}
              <path d={`M 0 ${height * 0.048} L ${-width * 0.021} ${-height * 0.008} A ${width * 0.021} ${height * 0.038} 0 1 1 ${width * 0.021} ${-height * 0.008} Z`} fill={color} stroke="#ffffff" strokeWidth={width / 280} />
              <text y={height * 0.002} textAnchor="middle" fontSize={height * 0.034} fontWeight={800} fill="#fff">H</text>
              <text y={height * 0.088} textAnchor="middle" fontSize={height * 0.026} fontWeight={600} fill="#142D4E">{h.hospital_id}</text>
            </g>
          );
        })}
        {/* ambulances: end-of-run positions, fanned out when co-located */}
        {run.ambulances.map((a: AmbulanceStats, i: number) => {
          const ox = ((i % 3) - 1) * width * 0.016;
          const oy = (((i + 1) % 3) - 1) * height * 0.02;
          return (
            <g key={a.ambulance_id} transform={`translate(${sx(a.x) + ox} ${sy(a.y) + oy})`}>
              <title>{`${a.ambulance_id} — current position (${a.status})`}</title>
              <rect x={-width * 0.013} y={-height * 0.021} width={width * 0.026} height={height * 0.042} rx={height * 0.009}
                fill="#ffffff" stroke="#142D4E" strokeWidth={width / 300} />
              <path d={`M ${-width * 0.0065} 0 H ${width * 0.0065} M 0 ${-height * 0.0115} V ${height * 0.0115}`}
                stroke="#E5484D" strokeWidth={width / 280} />
            </g>
          );
        })}

      </svg>

      <div className="map-legend" aria-label="Map legend">
        <span><span aria-hidden style={{ color: STATUS_COLORS.Normal }}>●</span> Hospital — Normal</span>
        <span><span aria-hidden style={{ color: STATUS_COLORS.Busy }}>●</span> Hospital — Busy</span>
        <span><span aria-hidden style={{ color: STATUS_COLORS.Full }}>●</span> Hospital — Full</span>
        <span><span aria-hidden style={{ color: "#E5484D" }}>▲</span> Incident</span>
        <span><span aria-hidden>＋</span> Ambulance — end-of-run position</span>
      </div>
      <p className="map-note">Synthetic coordinates — not a geographic map</p>
    </div>
  );
}
