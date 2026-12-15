import { useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Sidebar from "./components/shell/Sidebar";
import PageHeader from "./components/shell/PageHeader";
import AcademicNotice from "./components/shell/AcademicNotice";
import CommandCenter from "./screens/CommandCenter";
import LiveOperationsMap from "./screens/LiveOperationsMap";
import HospitalNetwork from "./screens/HospitalNetwork";
import SimulationResults from "./screens/SimulationResults";
import About from "./screens/About";
import { SimulationProvider, useSimulation } from "./context/SimulationContext";
import { FIXTURE_DESCRIPTION } from "./data/fixtures";

const PAGE_META: Record<string, { title: string; subtitle: string }> = {
  "/command-center": { title: "Command Center", subtitle: "Synthetic incident overview and key outcomes" },
  "/live-map": { title: "Live Operations Map", subtitle: "Schematic coordinate view — simulated, not geographic" },
  "/hospitals": { title: "Hospital Network", subtitle: "Hospital capacity, queues and utilization" },
  "/simulation": { title: "Simulation & Results", subtitle: "Configure a scenario and inspect its outcomes" },
  "/about": { title: "About NAJDA", subtitle: "Project, supervisor and team" },
};

function Shell() {
  const [collapsed, setCollapsed] = useState(false);
  const { pathname } = useLocation();
  const meta = PAGE_META[pathname] ?? PAGE_META["/command-center"];
  const sim = useSimulation();
  const run = sim?.run ?? null;
  const source = sim?.source ?? "demo";
  const status = sim?.status ?? "idle";

  const live = sim?.live ?? null;
  const chip = status === "paused" ? (
    <span className="chip" role="status" aria-live="polite">
      <span className="dot" aria-hidden /> Paused — live simulation held
    </span>
  ) : status === "running" ? (
    <span className="chip neutral" role="status" aria-live="polite">
      <span className="dot" aria-hidden /> Running simulation…{live ? ` ${Math.round(live.progressPct)}%` : ""}
    </span>
  ) : source === "live" ? (
    <span className="chip" role="status" style={{ background: "var(--tint-teal)", color: "#157a56", borderColor: "#bfe6d5" }}>
      <span className="dot" style={{ background: "var(--teal)" }} aria-hidden /> Live simulation result
    </span>
  ) : sim?.backendReachable === false ? (
    <span className="chip" title="Backend unreachable — showing the demo fixture. Start the API on http://localhost:8000 to run live simulations." role="status">
      <span className="dot" aria-hidden /> DEMO fixture · backend offline
    </span>
  ) : (
    <span className="chip" title={FIXTURE_DESCRIPTION} role="status">
      <span className="dot" aria-hidden /> DEMO — fixture data
    </span>
  );

  return (
    <div className={`app-shell${collapsed ? " collapsed" : ""}`}>
      <Sidebar
        simulatedHorizonMinutes={
          live && (live.phase === "running" || live.phase === "paused") ? live.simTime : (run?.horizon_minutes ?? null)
        }
        footerLabel={
          status === "paused" ? "Paused at" : live && live.phase === "running" ? "Live simulation time" : source === "live" ? "Simulation Time" : "Demo fixture horizon"
        }
        footerNote={
          status === "paused"
            ? "engine holding — resume to continue"
            : live && live.phase === "running"
              ? `live · ${Math.round(live.progressPct)}% of horizon`
              : source === "live"
                ? "simulated horizon reached"
                : "preview only — not a live run"
        }
      />
      <div className="main-column">
        <PageHeader
          title={meta.title}
          subtitle={meta.subtitle}
          collapsed={collapsed}
          onToggleSidebar={() => setCollapsed((c) => !c)}
          chip={chip}
        />
        <main className="page-body">
          <Routes>
            <Route path="/" element={<Navigate to="/command-center" replace />} />
            <Route path="/command-center" element={<CommandCenter run={run} live={source === "live"} />} />
            <Route path="/live-map" element={<LiveOperationsMap run={run} />} />
            <Route path="/hospitals" element={<HospitalNetwork run={run} />} />
            <Route path="/simulation" element={<SimulationResults run={run} />} />
            <Route path="/about" element={<About />} />
            <Route path="*" element={<Navigate to="/command-center" replace />} />
          </Routes>
          <AcademicNotice />
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <SimulationProvider>
      <Shell />
    </SimulationProvider>
  );
}
