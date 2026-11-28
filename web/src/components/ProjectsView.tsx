import type { Project } from "../types";
import { shortId } from "../lib/format";

export default function ProjectsView({
  projects, loaded, error, onRetry, onPick, onTimeline,
}: {
  projects: Project[];
  loaded: boolean;
  error?: string | null;
  onRetry?: () => void;
  onPick: (p: Project) => void;
  onTimeline: (p: Project) => void;
}) {
  return (
    <div className="view">
      <h2>Projects</h2>
      <p className="lede">
        Every project in this workspace, as your role sees it. Open one to read its
        records, its claims and how the decision changed — access is applied by the
        server, so a project you may not see is simply not in this list.
      </p>
      {!loaded && <div className="skeleton"><div /><div /></div>}
      {loaded && error && (
        <div className="banner error" role="alert">
          <span>{error}</span>
          {onRetry && <button type="button" className="ghost-btn sm" onClick={onRetry}>Retry</button>}
        </div>
      )}
      {loaded && !error && projects.length === 0 && (
        <p className="empty">
          No projects are available to your role in this workspace. A workspace with no
          uploaded workbook is empty until an admin or manager uploads one.
        </p>
      )}
      <ul className="cards">
        {projects.map((p) => (
          <li key={p.project_id} className="mini-card">
            <div className="evidence-head">
              <span className="rid" title={p.project_id}>{shortId(p.project_id)}</span>
              <span className="kind">{p.records} records you can read</span>
            </div>
            <h4>{p.project_name}</h4>
            <div className="row">
              <button type="button" className="ghost-btn sm" onClick={() => onPick(p)}>
                Open project →
              </button>
              <button type="button" className="ghost-btn sm" onClick={() => onTimeline(p)}>
                Timeline
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
