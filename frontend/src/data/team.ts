/**
 * About-page people. No supervisor/team photographs or names exist in the
 * repository, so entries are explicit placeholders — never invented people.
 * Replace `photo`/`name` here when real assets are supplied.
 */
export interface PersonProfile {
  name: string | null;
  photo: string | null;
  role: string | null;
}

export const SUPERVISOR: PersonProfile = {
  name: null, // Name pending — not present in repository assets
  photo: null, // Photo pending — not present in repository assets
  role: "Project Supervisor",
};

/** Layout placeholders only; add real members (name + photo path) here. */
export const TEAM_MEMBERS: PersonProfile[] = [
  { name: null, photo: null, role: null },
  { name: null, photo: null, role: null },
  { name: null, photo: null, role: null },
  { name: null, photo: null, role: null },
];
