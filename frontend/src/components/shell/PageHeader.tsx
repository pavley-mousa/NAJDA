import { IconMenu } from "./icons";

interface Props {
  title: string;
  subtitle?: string;
  collapsed: boolean;
  onToggleSidebar: () => void;
  /** e.g. a DEMO chip in fixture/preview mode; null for a neutral state chip. */
  chip: React.ReactNode;
}

export default function PageHeader({ title, subtitle, collapsed, onToggleSidebar, chip }: Props) {
  return (
    <header className="page-header">
      <button
        type="button"
        className="header-collapse"
        onClick={onToggleSidebar}
        aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        aria-expanded={!collapsed}
      >
        <IconMenu />
      </button>
      <div>
        <h1 className="page-title">{title}</h1>
        {subtitle ? <p className="page-subtitle">{subtitle}</p> : null}
      </div>
      <div className="header-spacer" />
      {chip}
    </header>
  );
}
