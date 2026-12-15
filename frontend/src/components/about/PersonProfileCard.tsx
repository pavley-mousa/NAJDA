import type { PersonProfile } from "../../data/team";
import { IconUser } from "../shell/icons";

interface Props {
  person: PersonProfile;
  /** Fallback label when name/photo are pending, e.g. "Team member". */
  fallbackName: string;
  large?: boolean;
}

/** Real supplied photo/name when present; otherwise a clearly-marked placeholder. Never a fake portrait. */
export default function PersonProfileCard({ person, fallbackName, large = false }: Props) {
  const displayName = person.name ?? fallbackName;
  const status = person.name === null
    ? (person.photo === null ? "Name pending · Photo pending" : "Name pending")
    : person.photo === null ? "Photo pending" : null;

  return (
    <figure className="person-card" style={{ margin: 0 }}>
      {person.photo ? (
        <img className="avatar-photo" src={person.photo} alt={`Photograph of ${displayName}`} />
      ) : (
        <span className={`avatar-placeholder${large ? " avatar-photo" : ""}`} role="img"
          aria-label={`${displayName} — photo pending`}>
          <IconUser width={large ? 44 : 30} height={large ? 44 : 30} aria-hidden />
          <span>Photo pending</span>
        </span>
      )}
      <figcaption>
        <span style={{ display: "block", fontSize: large ? 19 : 14.5, fontWeight: 700, color: "var(--navy)" }}>
          {person.name ?? "Name pending"}
        </span>
        {person.role ? (
          <span style={{ display: "block", fontSize: 13, color: "var(--blue-primary)", fontWeight: 600 }}>{person.role}</span>
        ) : null}
        {status ? (
          <span style={{ display: "block", fontSize: 12, color: "var(--text-muted)", marginTop: 3 }}>{status}</span>
        ) : null}
      </figcaption>
    </figure>
  );
}
