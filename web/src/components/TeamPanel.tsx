import { useState } from "react";
import { changeRole, inviteMember, removeMember } from "../api";
import type { Me, TeamMember } from "../types";

const ROLES = ["admin", "manager", "staff", "external"];

const CAN: Record<string, string> = {
  admin: "everything, including the team",
  manager: "upload, add records, see restricted",
  staff: "ask, add records, see internal only",
  external: "ask only, sees no records",
};

export default function TeamPanel({
  me,
  onChanged,
}: {
  me: Me;
  onChanged: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("staff");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const isAdmin = me.user?.role === "admin";
  const team: TeamMember[] = me.team ?? [];

  const invite = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await inviteMember({ name, email, password, role });
      setNotice(`${name} can now sign in as ${role}.`);
      setName("");
      setEmail("");
      setPassword("");
      setOpen(false);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not add that person");
    } finally {
      setBusy(false);
    }
  };

  const setMemberRole = async (userId: string, next: string) => {
    setError(null);
    try {
      await changeRole(userId, next);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not change that role");
    }
  };

  const remove = async (userId: string, who: string) => {
    if (!window.confirm(`Remove ${who} from this workspace?`)) return;
    setError(null);
    try {
      await removeMember(userId);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not remove that person");
    }
  };

  return (
    <section className="panel">
      <h3>
        Team
        <span className="pill">{team.length}</span>
        {isAdmin && (
          <button className="ghost small" onClick={() => setOpen(!open)}>
            {open ? "Cancel" : "+ Add teammate"}
          </button>
        )}
      </h3>

      <p className="muted">
        Roles decide what someone can see and do. A workspace always needs at least
        one admin.
      </p>

      {error && <p className="banner error">{error}</p>}
      {notice && <p className="banner ok">{notice}</p>}

      {open && isAdmin && (
        <div className="inline-form">
          <div className="row2">
            <label>
              Name
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Ravi Kumar" />
            </label>
            <label>
              Email
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                     placeholder="ravi@company.com" />
            </label>
          </div>
          <div className="row2">
            <label>
              Temporary password
              <input type="text" value={password} onChange={(e) => setPassword(e.target.value)}
                     placeholder="at least 8 characters" />
            </label>
            <label>
              Role
              <select value={role} onChange={(e) => setRole(e.target.value)}>
                {ROLES.map((r) => (
                  <option key={r} value={r}>{r} — {CAN[r]}</option>
                ))}
              </select>
            </label>
          </div>
          <button className="primary" onClick={invite} disabled={busy || !name || !email || password.length < 8}>
            {busy ? "adding…" : "Add to workspace"}
          </button>
          <p className="hint">
            There is no email delivery here — tell them the password yourself. They can
            sign in immediately.
          </p>
        </div>
      )}

      <ul className="team">
        {team.map((t) => {
          const self = t.user_id === me.user?.user_id;
          return (
            <li key={t.user_id}>
              <b>{t.name}</b>
              {self && <span className="muted">(you)</span>}
              <span className="muted grow">{t.email}</span>
              {isAdmin && !self ? (
                <select
                  className="role-select"
                  value={t.role}
                  onChange={(e) => setMemberRole(t.user_id, e.target.value)}
                >
                  {ROLES.map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              ) : (
                <span className="role-badge">{t.role}</span>
              )}
              {isAdmin && !self && (
                <button className="x" title="remove" onClick={() => remove(t.user_id, t.name)}>
                  ×
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
