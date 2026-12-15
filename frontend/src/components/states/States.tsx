import { IconAlert, IconInfo } from "../shell/icons";

export function EmptyState({ title, message }: { title: string; message: string }) {
  return (
    <div className="state-box" role="status">
      <IconInfo width={30} height={30} />
      <p className="state-title">{title}</p>
      <p>{message}</p>
    </div>
  );
}

export function LoadingState({ label = "Running simulation…" }: { label?: string }) {
  return (
    <div className="state-box" role="status" aria-live="polite">
      <div className="spinner" aria-hidden />
      <p className="state-title">{label}</p>
    </div>
  );
}

export function ErrorState({ title = "Something went wrong", message }: { title?: string; message: string }) {
  return (
    <div className="state-box" role="alert">
      <IconAlert width={30} height={30} />
      <p className="state-title">{title}</p>
      <p>{message}</p>
    </div>
  );
}
