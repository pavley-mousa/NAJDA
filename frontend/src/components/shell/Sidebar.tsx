import { NavLink } from "react-router-dom";
import BrandMark from "./BrandMark";
import { IconClock, IconHospital, IconHome, IconInfo, IconPin, IconPlay } from "./icons";
import { formatSimTime } from "../../lib/format";

export const NAV_ITEMS = [
  { to: "/command-center", label: "Command Center", short: "Command", Icon: IconHome },
  { to: "/live-map", label: "Live Operations Map", short: "Live Map", Icon: IconPin },
  { to: "/hospitals", label: "Hospital Network", short: "Hospitals", Icon: IconHospital },
  { to: "/simulation", label: "Simulation & Results", short: "Simulation", Icon: IconPlay },
  { to: "/about", label: "About", short: "About", Icon: IconInfo },
] as const;

interface Props {
  /** Simulated horizon reached by the latest successful run, or null. */
  simulatedHorizonMinutes: number | null;
  footerLabel?: string;
  footerNote?: string;
}

export default function Sidebar({ simulatedHorizonMinutes, footerLabel = "Simulation Time", footerNote }: Props) {
  return (
    <aside className="sidebar" aria-label="NAJDA primary navigation and brand">
      <div className="brand">
        <BrandMark />
        <span className="brand-text">
          <span className="brand-name">NAJDA</span>
          <span className="brand-sub" style={{ display: "block" }}>EMERGENCY RESPONSE SIMULATOR</span>
        </span>
      </div>

      <nav className="main-nav" aria-label="Primary">
        {NAV_ITEMS.map(({ to, label, Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
            aria-label={label}
            title={label}
          >
            {({ isActive }) => (
              <>
                <Icon />
                <span className="nav-label">{label}</span>
                {isActive ? <span className="sr-only">(current page)</span> : null}
              </>
            )}
          </NavLink>
        ))}
        <div className="nav-spacer" />
      </nav>

      <div className="sidebar-footer">
        <span className="sidebar-footer-text">
          <span className="sim-time-label">{footerLabel}</span>
          <span className="sim-time-value">
            <IconClock width={16} height={16} />
            {simulatedHorizonMinutes === null
              ? "No simulation run yet"
              : formatSimTime(simulatedHorizonMinutes)}
          </span>
          {simulatedHorizonMinutes !== null && footerNote ? (
            <span style={{ fontSize: 11, color: "rgba(255,255,255,.55)" }}>
              {footerNote}
            </span>
          ) : null}
        </span>
        <span className="sr-only">
          {simulatedHorizonMinutes === null
            ? "No simulation run yet"
            : `Simulated time: ${simulatedHorizonMinutes} minutes horizon reached`}
        </span>
      </div>
    </aside>
  );
}
