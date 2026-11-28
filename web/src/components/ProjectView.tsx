import { useEffect, useState } from "react";
import { ApiError, getProject } from "../api";
import type { ProjectDetail, ProjectRecord } from "../types";
import { shortId } from "../lib/format";
import DecisionTimeline from "./DecisionTimeline";

const KIND_LABEL: Record<string, string> = {
  document: "Document",
  message: "Message",
  meeting: "Meeting",
  task: "Task",
};

const GROUPS: [string, string][] = [
  ["document", "Documents"],
  ["meeting", "Meetings"],
  ["message", "Messages"],
  ["task", "Tasks"],
];

export default function ProjectView({
  projectId,
  projectName,
  asOf,
  onAsk,
}: {
  projectId: string;
  projectName: string;
  asOf: string;
  onAsk: (question: string) => void;
}) {
  const [data, setData] = useState<ProjectDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let live = true;
    setLoading(true);
    setError(null);
    getProject(projectId, asOf)
      .then((d) => live && setData(d))
      .catch((e) => {
        if (!live) return;
        setError(e instanceof ApiError ? e.message : "Could not load that project.");
        setData(null);
      })
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [projectId, asOf]);

  const name = data?.project.project_name ?? projectName;

  // the live approved claim, if the project has one
  const approved = data?.claims.filter((c) => c.status === "Approved") ?? [];
  const live = approved.length
    ? approved.reduce((a, b) => (a.ts >= b.ts ? a : b))
    : null;

  return (
    <div className="view">
      <header className="project-head">
        <div>
          <p className="kicker">Project</p>
          <h2>{name}</h2>
          <p className="hint">
            <span className="rid">{shortId(data?.project.project_id ?? projectId)}</span>
            {" · "}
            {data ? `${data.records.length} visible records` : "loading"}
            {data?.withheld ? ` · ${data.withheld} above your access` : ""}
          </p>
        </div>
        <div className="row">
          <button
            type="button"
            className="submit"
            onClick={() => onAsk(`Tell me everything about ${name}`)}
          >
            Ask about this project
          </button>
        </div>
      </header>

      {error && <div className="banner error" role="alert"><span>{error}</span></div>}
      {loading && !data && <div className="skeleton"><div /><div /><div /></div>}

      {data?.hidden && (
        <p className="neutral-text">
          Nothing in this project is visible at your access level.
        </p>
      )}

      {data && !data.hidden && (
        <>
          {live && (
            <section className="panel">
              <h3>The approved decision</h3>
              <p className="final-value small">{live.value}</p>
              {live.replaced_value && (
                <p className="hint">
                  replaced <s>{live.replaced_value}</s>
                  {live.reason ? ` — ${live.reason}` : ""}
                </p>
              )}
              <p className="hint">
                from <span className="rid">{shortId(live.record_id)}</span> ·{" "}
                {live.ts.slice(0, 10)}
              </p>
            </section>
          )}

          <DecisionTimeline points={data.timeline} />

          {GROUPS.map(([kind, label]) => {
            const rows = data.records.filter((r) => r.kind === kind);
            if (rows.length === 0) return null;
            return (
              <section className="panel" key={kind}>
                <h3>
                  {label} <span className="count">{rows.length}</span>
                </h3>
                <ul className="items">
                  {rows.map((r) => (
                    <RecordRow key={r.record_id} r={r} />
                  ))}
                </ul>
              </section>
            );
          })}
        </>
      )}
    </div>
  );
}

function RecordRow({ r }: { r: ProjectRecord }) {
  const [open, setOpen] = useState(false);
  const body = r.body ?? "";
  const long = body.length > 160;
  return (
    <li className="project-record">
      <div className="evidence-head">
        <span className="rid">{shortId(r.record_id)}</span>
        <span className={`status ${r.status.toLowerCase()}`}>{r.status}</span>
        {r.visibility !== "Internal" && (
          <span className="tag">{r.visibility}</span>
        )}
        <span className="kind">{KIND_LABEL[r.kind] ?? r.kind}</span>
        <span className="date">{r.ts.slice(0, 10)}</span>
        {long && (
          <button type="button" className="disclosure sm" onClick={() => setOpen(!open)}>
            <span className={`chev ${open ? "open" : ""}`} aria-hidden="true">›</span>
            {open ? "less" : "read"}
          </button>
        )}
      </div>
      <p className="project-body">
        {open || !long ? body : `${body.slice(0, 160)}…`}
      </p>
    </li>
  );
}
