import type { PresentationStatus } from "../../lib/hospitalStatus";

export default function StatusPill({ status }: { status: PresentationStatus }) {
  const cls = status === "Normal" ? "normal" : status === "Busy" ? "busy" : "full";
  return <span className={`pill ${cls}`}>{status}</span>;
}
