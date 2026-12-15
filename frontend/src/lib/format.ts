/** Simulated-time formatting (HH:MM:SS, matching the reference footer). Never wall-clock time. */
export function formatSimTime(minutes: number): string {
  const totalSeconds = Math.round(minutes * 60);
  const hh = Math.floor(totalSeconds / 3600);
  const mm = Math.floor((totalSeconds % 3600) / 60);
  const ss = totalSeconds % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(hh)}:${pad(mm)}:${pad(ss)}`;
}

export function formatMinutes(value: number): string {
  return `${value.toFixed(1)} min`;
}

export function formatPct(ratio: number): string {
  return `${Math.round(ratio * 100)}%`;
}
