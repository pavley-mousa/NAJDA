import Panel from "../components/cards/Panel";
import PersonProfileCard from "../components/about/PersonProfileCard";
import { SUPERVISOR, TEAM_MEMBERS } from "../data/team";
import { IconCheck } from "../components/shell/icons";

const OBJECTIVES = [
  "Simulate emergency incidents and patients.",
  "Study ambulance and hospital resource utilization.",
  "Compare patient-to-hospital allocation strategies.",
  "Identify bottlenecks and analyze performance.",
  "Evaluate scenarios through repeated simulation experiments.",
];

export default function About() {
  return (
    <>
      {/* 1 — Project Supervisor (FIRST major section) */}
      <Panel title="Project Supervisor">
        <div className="about-supervisor">
          <PersonProfileCard person={SUPERVISOR} fallbackName="Project Supervisor" large />
          <div style={{ flex: 1, minWidth: 200 }}>
            <p style={{ fontSize: 13.5, color: "var(--text-secondary)", maxWidth: 520 }}>
              The supervisor oversees the NAJDA academic project — its simulation model,
              analysis goals, and final deliverables.
            </p>
            {!SUPERVISOR.photo && (
              <p className="field-hint" style={{ marginTop: 8 }}>
                Photograph pending — no supervisor photo is present in the repository assets yet.
              </p>
            )}
          </div>
        </div>
      </Panel>

      {/* 2 — About the Project */}
      <Panel title="What is NAJDA?">
        <p style={{ fontSize: 15, lineHeight: 1.7, maxWidth: 760 }}>
          NAJDA is a simulation platform that models emergency response systems. It helps us
          understand how ambulances, patients, and hospitals interact, and how different
          decisions affect response performance.
        </p>
        <p lang="ar" dir="rtl" style={{ fontSize: 15, lineHeight: 1.9, maxWidth: 760, marginTop: 12, color: "var(--text-primary)", textAlign: "right", overflowWrap: "break-word" }}>
          نجدة مشروع بيحاكي نظام الطوارئ، وبيخلينا نجرب سيناريوهات مختلفة ونشوف إزاي نوزع
          الإسعافات والمرضى على المستشفيات بكفاءة أفضل.
        </p>
      </Panel>

      {/* 3 — Project Objectives */}
      <Panel title="Project Objectives">
        <ul className="objective-list">
          {OBJECTIVES.map((o) => (
            <li key={o} className="objective-item">
              <IconCheck width={17} height={17} aria-hidden />
              <span>{o}</span>
            </li>
          ))}
        </ul>
        <p className="panel-subtitle" style={{ marginTop: 12 }}>
          NAJDA studies synthetic scenarios for learning and analysis only — it does not
          control real emergency services.
        </p>
      </Panel>

      {/* 4 — Meet Our Team */}
      <Panel title="Meet Our Team" subtitle="Team photographs and names will appear here once supplied.">
        <div className="team-grid">
          {TEAM_MEMBERS.map((member, i) => (
            <PersonProfileCard key={i} person={member} fallbackName={`Team member ${i + 1}`} />
          ))}
        </div>
      </Panel>

      {/* 5 — Academic Notice: rendered as the final persistent notice by the
          shared shell below every page (including this one). */}
    </>
  );
}
