import { shortId, type Project, type Role } from "../types";

const ACCESS: Record<Role, string> = {
  External: "no records visible",
  Staff: "Internal only",
  Manager: "Internal + Restricted",
};

export default function Sidebar({
  projects,
  role,
  onPick,
}: {
  projects: Project[];
  role: Role;
  onPick: (p: Project) => void;
}) {
  return (
    <aside className="sidebar">
      <div className="side-head">
        <h2>Projects</h2>
        <span className="pill">{projects.length}</span>
      </div>
      <p className="access-note">
        As <b>{role}</b> you can see: <b>{ACCESS[role]}</b>
      </p>
      <ul>
        {projects.map((p) => {
          const hidden = role === "External" || (role === "Staff" && p.restricted === p.records);
          return (
            <li key={p.project_id}>
              <button
                className={hidden ? "project locked" : "project"}
                onClick={() => onPick(p)}
                title={hidden ? "No records visible to this role" : "Open this project"}
              >
                <span className="pid" title={p.project_id}>{shortId(p.project_id)}</span>
                <span className="pname">{p.project_name}</span>
                {hidden && <span className="lock">restricted</span>}
              </button>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}
