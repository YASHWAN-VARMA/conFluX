import { useState } from "react";
import { addRecord } from "../api";
import type { ComposeResult, Project } from "../types";
import { shortId } from "../lib/format";

const KINDS = [
  { id: "meeting", label: "Meeting minutes", hint: "what was agreed in a room",
    statuses: ["Ratified"] },
  { id: "document", label: "Document", hint: "a decision record, plan or note",
    statuses: ["Approved", "Draft", "Reference", "Unapproved"] },
  { id: "message", label: "Message", hint: "chat, email, ticket comment",
    statuses: ["Chatter"] },
];

const STATUS_HINT: Record<string, string> = {
  Approved: "an approved decision — can be the answer",
  Ratified: "minutes that confirm a decision — can be the answer",
  Draft: "a draft — never answers, shows as unconfirmed",
  Reference: "background — never outranks an approval",
  Unapproved: "explicitly rejected — only ever appears as rejected",
  Chatter: "talk — evidence only, never an answer",
};

export default function ComposerPanel({
  projects,
  onAdded,
}: {
  projects: Project[];
  onAdded: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [projectId, setProjectId] = useState(projects[0]?.project_id ?? "");
  const [kind, setKind] = useState("meeting");
  const [status, setStatus] = useState("Ratified");
  const [visibility, setVisibility] = useState("Internal");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ComposeResult | null>(null);

  const kindDef = KINDS.find((k) => k.id === kind) ?? KINDS[0];

  const changeKind = (next: string) => {
    setKind(next);
    const def = KINDS.find((k) => k.id === next) ?? KINDS[0];
    setStatus(def.statuses[0]);
  };

  const submit = async () => {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await addRecord({
        project_id: projectId, kind, body, title, status, visibility,
      });
      setResult(res);
      setBody("");
      setTitle("");
      onAdded();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not add that record");
    } finally {
      setBusy(false);
    }
  };

  if (projects.length === 0) {
    return (
      <section className="panel">
        <h3>Add to memory</h3>
        <p className="muted">Upload a workbook first — a record has to belong to a project.</p>
      </section>
    );
  }

  return (
    <section className="panel">
      <h3>
        Add to memory
        <button className="ghost-btn sm" onClick={() => setOpen(!open)}>
          {open ? "Cancel" : "+ New record"}
        </button>
      </h3>
      <p className="muted">
        Paste a meeting note or a decision. It is read the same way the workbook is,
        and whatever it says becomes answerable immediately.
      </p>

      {open && (
        <div className="inline-form">
          <div className="row2">
            <label>
              Project
              <select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                {projects.map((p) => (
                  <option key={p.project_id} value={p.project_id}>{p.project_name}</option>
                ))}
              </select>
            </label>
            <label>
              Kind
              <select value={kind} onChange={(e) => changeKind(e.target.value)}>
                {KINDS.map((k) => (
                  <option key={k.id} value={k.id}>{k.label} — {k.hint}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="row2">
            <label>
              Status
              <select value={status} onChange={(e) => setStatus(e.target.value)}>
                {kindDef.statuses.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
              <span className="field-hint">{STATUS_HINT[status]}</span>
            </label>
            <label>
              Visibility
              <select value={visibility} onChange={(e) => setVisibility(e.target.value)}>
                <option value="Internal">Internal — staff and managers</option>
                <option value="Restricted">Restricted — managers only</option>
              </select>
            </label>
          </div>
          <label>
            Title
            <input value={title} onChange={(e) => setTitle(e.target.value)}
                   placeholder="Ops review 27 Nov" />
          </label>
          <label>
            What was said
            <textarea rows={4} value={body} onChange={(e) => setBody(e.target.value)}
              placeholder="Review of Atlas checkout: … Final revision: release window is Thursday 09:00, replacing Tuesday 10:00; reason: month-end finance freeze." />
          </label>
          <button className="submit" onClick={submit} disabled={busy || body.trim().length < 10}>
            {busy ? "reading it…" : "Add to memory"}
          </button>
        </div>
      )}

      {error && <p className="banner error">{error}</p>}

      {result && (
        <div className="compose-result">
          <p>
            <span className={`st ${result.record.status.toLowerCase()}`}>
              {result.record.status}
            </span>{" "}
            <b>{shortId(result.record.record_id)}</b> stored
            {result.claims.length === 0
              ? " — no decision found in it."
              : ` — ${result.claims.length} claim${result.claims.length > 1 ? "s" : ""} extracted:`}
          </p>
          {result.claims.map((c, i) => (
            <div className="claim" key={i}>
              <span className="ca">{c.attribute}</span>
              <span className="cv">{c.value}</span>
              {c.reason && <span className="cr">because {c.reason}</span>}
            </div>
          ))}
          {result.needs_review && (
            <p className="banner warn">
              Nothing in that text looked like a decision, so it is stored and queued
              for review. It is searchable and citable, but will not answer questions
              until a claim is confirmed.
            </p>
          )}
        </div>
      )}
    </section>
  );
}
