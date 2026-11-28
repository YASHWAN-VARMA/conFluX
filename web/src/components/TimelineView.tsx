import { asOfLabel } from "../lib/format";
import { useEffect, useState } from "react";
import { ApiError, getTimeline } from "../api";
import type { Project, Role, TimelineResponse } from "../types";
import { UNAVAILABLE_TEXT, shortId } from "../lib/format";
import DecisionTimeline from "./DecisionTimeline";

export default function TimelineView({
  projects, projectId, onProject, asOf, preview,
}: {
  projects: Project[];
  projectId: string;
  onProject: (id: string) => void;
  asOf: string;
  preview: Role | null;
}) {
  const [data, setData] = useState<TimelineResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!projectId) {
      setData(null);
      return;
    }
    let live = true;
    setBusy(true);
    setError(null);
    getTimeline(projectId, asOf, preview)
      .then((d) => live && setData(d))
      .catch((e) => {
        if (!live) return;
        setData(null);
        setError(e instanceof ApiError ? e.message : "Could not load the timeline.");
      })
      .finally(() => live && setBusy(false));
    return () => {
      live = false;
    };
  }, [projectId, asOf, preview]);

  const hidden = data ? data.verdict === "refuse" || data.verdict === "abstain" : false;

  return (
    <div className="view">
      <h2>Timeline</h2>
      <p className="lede">
        How a decision changed over time, as of {asOfLabel(asOf)}. Every point is a record.
      </p>
      <label className="field">
        <span>Project</span>
        <select value={projectId} onChange={(e) => onProject(e.target.value)}>
          <option value="">Choose a project</option>
          {projects.map((p) => (
            <option key={p.project_id} value={p.project_id}>
              {shortId(p.project_id)} · {p.project_name}
            </option>
          ))}
        </select>
      </label>
      {busy && <div className="skeleton"><div /><div /></div>}
      {error && <div className="banner error" role="alert"><span>{error}</span></div>}
      {data && hidden && <p className="neutral-text">{UNAVAILABLE_TEXT}</p>}
      {data && !hidden && (
        <>
          <p className="answer-text">{data.text}</p>
          {data.timeline.length === 0
            ? <p className="empty">No decision history for this project.</p>
            : <DecisionTimeline points={data.timeline} title="Decision history" />}
        </>
      )}
      {!projectId && <p className="empty">Pick a project to see its decision history.</p>}
    </div>
  );
}
