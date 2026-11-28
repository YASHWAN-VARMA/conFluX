import { useState } from "react";
import { changeRole, inviteByEmail, removeMember } from "../api";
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
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("staff");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [inviteLink, setInviteLink] = useState<string | null>(null);
  const [emailed, setEmailed] = useState(false);
  const [busy, setBusy] = useState(false);

  const isAdmin = me.user?.role === "admin";
  const team: TeamMember[] = me.team ?? [];

  const invite = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    setInviteLink(null);
    try {
      const res = await inviteByEmail(email, role);
      setInviteLink(res.link);
      setEmailed(res.emailed);
      setNotice(res.emailed
        ? `Invitation emailed to ${res.email}.`
        : `Invitation created for ${res.email} as ${role}.`);
      setEmail("");
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not create that invitation");
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    if (!inviteLink) return;
    try {
      await navigator.clipboard.writeText(inviteLink);
      setNotice("Link copied. Send it however you like — it works once, for 7 days.");
    } catch {
      setNotice("Could not copy — select the link and copy it manually.");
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
        <span className="count">{team.length}</span>
        {isAdmin && (
          <button className="ghost-btn sm" onClick={() => setOpen(!open)}>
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

      {inviteLink && (
        <div className="invite-result">
          <p className="muted">
            {emailed
              ? "Email sent. The link is also here in case it lands in spam:"
              : "Email is not configured in this build — send this link to them yourself:"}
          </p>
          <div className="invite-link">
            <code>{inviteLink}</code>
            <button className="ghost-btn sm" onClick={copy}>Copy</button>
            <a className="ghost-btn sm" href={`mailto:?body=${encodeURIComponent(inviteLink)}`}>
              Open mail
            </a>
          </div>
          <p className="hint">Single use · expires in 7 days.</p>
        </div>
      )}

      {open && isAdmin && (
        <div className="inline-form">
          <label>
            Their email
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                   placeholder="ravi@company.com" />
          </label>
          <label>
            Role
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((r) => (
                <option key={r} value={r}>{r} — {CAN[r]}</option>
              ))}
            </select>
            <span className="field-hint">
              They receive a single-use link, choose their own password, and join.
            </span>
          </label>
          <button className="submit" onClick={invite} disabled={busy || !email}>
            {busy ? "creating…" : "Create invitation link"}
          </button>
        </div>
      )}

      <ul className="team">
        {team.map((t) => {
          const self = t.user_id === me.user?.user_id;
          return (
            <li key={t.user_id}>
              <b>{t.name}</b>
              {self && <span className="muted">(you)</span>}
              <span className="kind grow">{t.email}</span>
              {isAdmin && !self ? (
                <select
                  className="role-select"
                  aria-label={`Role for ${t.name}`}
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
                <button className="x" title={`Remove ${t.name}`} aria-label={`Remove ${t.name} from the team`} onClick={() => remove(t.user_id, t.name)}>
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
