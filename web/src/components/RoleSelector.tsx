import type { Role } from "../types";
import { ROLES, ROLE_ACCESS } from "../lib/format";

export default function RoleSelector({
  role,
  onChange,
  showAccess = false,
}: {
  role: Role;
  onChange: (r: Role) => void;
  showAccess?: boolean;
}) {
  return (
    <div className="role-selector">
      <div className="segmented" role="radiogroup" aria-label="Viewer role">
        {ROLES.map((r) => (
          <button
            key={r} type="button" role="radio" aria-checked={r === role}
            className={r === role ? "on" : ""} onClick={() => onChange(r)}
          >
            {r}
          </button>
        ))}
      </div>
      {showAccess && (
        <span className="access-note">
          Viewing as <b>{role}</b>: {ROLE_ACCESS[role]}. Enforced by the server.
        </span>
      )}
    </div>
  );
}
