import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { EventRecord } from "../../types/api";
import { formatSimTime } from "../../lib/format";

export function eventDotColor(kind: string): string {
  if (kind.includes("unallocated")) return "#E5484D";
  if (kind.includes("inventory")) return "#F59E0B";
  if (kind.includes("dispatch")) return "#2678D9";
  if (kind.includes("arrival")) return "#20A879";
  if (kind.includes("completed") || kind.includes("idle")) return "#20A88A";
  return "#718096";
}

function idsOf(e: EventRecord): string {
  return [e.patient_id, e.ambulance_id, e.hospital_id, e.item_id]
    .filter((v): v is string => Boolean(v))
    .join(" · ");
}

export function EventList({ events }: { events: EventRecord[] }) {
  return (
    <ol className="event-feed">
      {events.map((e, i) => (
        <li className="event-item" key={`${e.time}-${e.kind}-${i}`}>
          <span className="event-time">{formatSimTime(e.time)}</span>
          <span className="event-dot" style={{ background: eventDotColor(e.kind) }} aria-hidden />
          <span>
            <span className="event-message">{e.message}</span>
            {idsOf(e) ? <span className="event-ids"> — {idsOf(e)}</span> : null}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** Latest-events-first feed with a right-side "View All" drawer (not a page). */
export default function EventFeed({ events, limit = 5 }: { events: EventRecord[]; limit?: number }) {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);

  // Latest first for the preview; chronological inside the drawer.
  const latestFirst = useMemo(() => [...events].reverse(), [events]);
  const preview = latestFirst.slice(0, limit);

  useEffect(() => {
    if (open) closeRef.current?.focus();
  }, [open]);

  function openDrawer() {
    setOpen(true);
  }
  function closeDrawer() {
    triggerRef.current?.focus();
    setOpen(false);
  }

  return (
    <div>
      <EventList events={preview} />
      <div style={{ textAlign: "right", marginTop: 6 }}>
        <button
          ref={triggerRef}
          type="button"
          className="link-button"
          onClick={openDrawer}
          aria-haspopup="dialog"
          aria-expanded={open}
        >
          View All →
        </button>
      </div>

      {open &&
        createPortal(
          <div className="drawer-overlay" onClick={closeDrawer}>
            <aside
              className="drawer"
              role="dialog"
              aria-modal="true"
              aria-label="All simulation events"
              onClick={(ev) => ev.stopPropagation()}
              onKeyDown={(ev) => {
                if (ev.key === "Escape") { closeDrawer(); return; }
                // Simple focus trap: keep Tab cycling inside the drawer.
                if (ev.key === "Tab") {
                  const focusable = ev.currentTarget.querySelectorAll<HTMLElement>(
                    'button, [href], input, [tabindex]:not([tabindex="-1"])',
                  );
                  if (focusable.length === 0) return;
                  const first = focusable[0];
                  const last = focusable[focusable.length - 1];
                  if (ev.shiftKey && document.activeElement === first) { ev.preventDefault(); last.focus(); }
                  else if (!ev.shiftKey && document.activeElement === last) { ev.preventDefault(); first.focus(); }
                }
              }}
            >
              <div className="drawer-header">
                <h2 className="drawer-title">Event Feed — all events</h2>
                <button ref={closeRef} type="button" className="icon-button" onClick={closeDrawer} aria-label="Close event feed">
                  ✕
                </button>
              </div>
              <div className="drawer-body">
                <p className="panel-subtitle" style={{ marginBottom: 10 }}>
                  Chronological simulated events ({events.length}). Times are simulated minutes.
                </p>
                <EventList events={events} />
              </div>
            </aside>
          </div>,
          document.body,
        )}
    </div>
  );
}
