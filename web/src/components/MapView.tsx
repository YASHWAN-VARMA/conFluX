import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, getGraph, getTrace } from "../api";
import type { GraphData, GraphNode, Role, TraceData } from "../types";
import { shortId } from "../lib/format";

const STATUS_COLOR: Record<string, string> = {
  Approved: "#8fd3a8",
  Ratified: "#8eb8f0",
  Reference: "#a6a6a6",
  Draft: "#e3c17a",
  Unapproved: "#d98c8c",
};
const STATUSES = Object.keys(STATUS_COLOR);
const LANE_H = 76;
const STEP = 58;
const LEFT = 190;
const TOP = 28;

function color(status: string): string {
  return STATUS_COLOR[status] ?? "#a6a6a6";
}

export default function MapView({ asOf, preview }: { asOf: string; preview: Role | null }) {
  const [data, setData] = useState<GraphData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [picked, setPicked] = useState<string | null>(null);
  const [project, setProject] = useState("");
  const [q, setQ] = useState("What is the current approved release window for Atlas checkout, and why did it change?");
  const [trace, setTrace] = useState<TraceData | null>(null);
  const [tracing, setTracing] = useState(false);
  const [traceErr, setTraceErr] = useState<string | null>(null);

  const runTrace = useCallback(async () => {
    if (q.trim().length < 3) return;
    setTracing(true); setTraceErr(null);
    try { setTrace(await getTrace(q.trim(), asOf, preview)); }
    catch (e) {
      setTrace(null);
      setTraceErr(e instanceof ApiError && e.status === 0
        ? "Can't reach the conFluX API. Check that the server is running, then retry."
        : "The trace could not be built. Retry in a moment.");
    } finally { setTracing(false); }
  }, [q, asOf, preview]);
  const stageOf = useMemo(() => new Map((trace?.records ?? []).map((r) => [r.id, r.stage])), [trace]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await getGraph(asOf, preview));
    } catch (e) {
      setData(null);
      setError(e instanceof ApiError && e.status === 0
        ? "Can't reach the conFluX API. Check that the server is running, then retry."
        : "The map could not be loaded. Retry in a moment.");
    } finally {
      setLoading(false);
    }
  }, [asOf, preview]);
  useEffect(() => { void load(); }, [load]);

  const lanes = useMemo(() => {
    if (!data) return [];
    const wanted = data.projects.filter((p) => !project || p.project_id === project);
    return wanted.map((p) => ({
      ...p,
      nodes: data.nodes.filter((n) => n.project_id === p.project_id)
        .sort((a, b) => a.ts.localeCompare(b.ts)),
    })).filter((l) => l.nodes.length);
  }, [data, project]);

  const pos = useMemo(() => {
    const m = new Map<string, { x: number; y: number }>();
    lanes.forEach((l, li) => l.nodes.forEach((n, i) =>
      m.set(n.id, { x: LEFT + i * STEP, y: TOP + li * LANE_H + 26 })));
    return m;
  }, [lanes]);

  const byId = useMemo(() => new Map((data?.nodes ?? []).map((n) => [n.id, n])), [data]);
  const sel: GraphNode | undefined = picked ? byId.get(picked) : undefined;
  const succ = sel && data?.edges.find((e) => e.from === sel.id)?.to;
  const pred = sel && data?.edges.find((e) => e.to === sel.id)?.from;
  const maxN = Math.max(1, ...lanes.map((l) => l.nodes.length));
  const width = LEFT + maxN * STEP + 40;
  const height = TOP + lanes.length * LANE_H + 8;
  const linked = new Set<string>();
  if (sel) { linked.add(sel.id); if (succ) linked.add(succ); if (pred) linked.add(pred); }

  return (
    <div className="view map-view">
      <h2>Retrieval map</h2>
      <p className="lede">
        See how an answer is built: which records retrieval found, which the answer cited,
        and which it set aside and why. Below it, every decision in the workspace.
        Only records your role can read appear anywhere on this page.
      </p>

      <form className="trace-form" onSubmit={(e) => { e.preventDefault(); void runTrace(); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} aria-label="Question to trace" placeholder="Ask a question to trace its sources" />
        <button type="submit" className="ghost-btn" disabled={tracing}>{tracing ? "Tracing…" : "Trace answer"}</button>
      </form>
      {traceErr && (
        <div className="banner error" role="alert"><span>{traceErr}</span>
          <button type="button" className="ghost-btn sm" onClick={() => void runTrace()}>Retry</button></div>
      )}
      {trace && (
        <section className="trace" aria-label="Answer trace">
          <ol className="trace-flow">
            <li><b>Question</b><span>{trace.role} · as of {trace.as_of ? trace.as_of.slice(0, 10) : "latest"}</span></li>
            <li><b>Access and date filter</b><span>Only records {trace.role} may read, up to the as-of date</span></li>
            <li><b>Retrieve and rank</b><span>Keyword search weighted by authority; replaced records demoted</span></li>
            <li><b>Answer</b><span>{trace.mode === "ledger" ? "Decision ledger" : trace.mode === "rag" ? "Retrieved records + model" : trace.mode}</span></li>
          </ol>
          <div className="trace-answer">
            {trace.verdict === "answer" && trace.value ? (
              <>
                <p className="trace-value">{trace.value}</p>
                {trace.previous_value && <p className="map-prev">replaced {trace.previous_value}</p>}
                {trace.reason && <p className="map-reason"><b>Why:</b> {trace.reason}</p>}
              </>
            ) : <p className="map-reason">{trace.text}</p>}
          </div>
          {trace.records.length === 0 ? (
            <p className="empty">No readable records were retrieved for this question.</p>
          ) : (
            <ul className="trace-list">
              {trace.records.map((r) => (
                <li key={r.id} className={`trace-rec ${r.stage}`}>
                  <button type="button" onClick={() => setPicked(r.id)}>
                    <span className="trace-badge">{r.stage === "cited" ? "Cited" : r.stage === "retrieved" ? "Retrieved" : "Set aside"}</span>
                    <span className="rid">{r.id}</span>
                    <span className="trace-status" style={{ color: color(r.status) }}>{r.status}</span>
                    <span className="trace-why">{r.why}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="map-note">Records above your access level are removed before retrieval and are never listed or counted.</p>
        </section>
      )}

      <h3 className="map-h">All decisions</h3>

      <div className="map-bar">
        <div className="map-legend" aria-label="Status colours">
          {STATUSES.map((s) => (
            <span key={s} className="map-key"><i style={{ background: color(s) }} />{s}</span>
          ))}
          <span className="map-key"><i className="faded" />Superseded</span>
        </div>
        {data && data.projects.length > 1 && (
          <label className="map-filter">
            <span>Project</span>
            <select value={project} onChange={(e) => { setProject(e.target.value); setPicked(null); }}>
              <option value="">All projects</option>
              {data.projects.map((p) => <option key={p.project_id} value={p.project_id}>{p.project}</option>)}
            </select>
          </label>
        )}
      </div>

      {error && (
        <div className="banner error" role="alert">
          <span>{error}</span>
          <button type="button" className="ghost-btn sm" onClick={() => void load()}>Retry</button>
        </div>
      )}
      {loading && !data && <div className="skeleton"><div /><div /></div>}
      {data && !error && data.nodes.length === 0 && (
        <p className="empty">Nothing to draw: there are no decision records your role can read as of this date.</p>
      )}

      {data && lanes.length > 0 && (
        <div className="map-body">
          <div className="map-scroll">
            <svg width={width} height={height} role="group" aria-label="Decision map">
              <defs>
                <marker id="map-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">
                  <path d="M0 0 L8 4 L0 8 z" fill="#a6a6a6" />
                </marker>
              </defs>
              {lanes.map((l, li) => (
                <g key={l.project_id}>
                  <line className="map-lane" x1={8} x2={width - 8} y1={TOP + li * LANE_H + 26} y2={TOP + li * LANE_H + 26} />
                  <text className="map-label" x={10} y={TOP + li * LANE_H + 14}>{l.project}</text>
                  <text className="map-sub" x={10} y={TOP + li * LANE_H + 40}>{shortId(l.project_id)} · {l.nodes.length} records</text>
                </g>
              ))}
              {data.edges.map((e) => {
                const a = pos.get(e.from), b = pos.get(e.to);
                if (!a || !b) return null;
                const lift = Math.min(34, 10 + Math.abs(b.x - a.x) / 6);
                const mx = (a.x + b.x) / 2;
                const hot = sel && (e.from === sel.id || e.to === sel.id);
                return (
                  <path key={`${e.from}-${e.to}`}
                    className={`map-edge${hot ? " hot" : ""}`}
                    d={`M${a.x + 9} ${a.y - 3} Q${mx} ${a.y - lift} ${b.x - 10} ${b.y - 3}`}
                    markerEnd="url(#map-arrow)" />
                );
              })}
              {lanes.flatMap((l) => l.nodes).map((n) => {
                const p = pos.get(n.id);
                if (!p) return null;
                const on = picked === n.id;
                return (
                  <g key={n.id} className={`map-node${n.superseded ? " superseded" : ""}${on ? " on" : ""}${picked && !linked.has(n.id) ? " dim" : ""}${stageOf.get(n.id) ? ` tr-${stageOf.get(n.id)}` : ""}`}
                    transform={`translate(${p.x} ${p.y})`} tabIndex={0} role="button"
                    aria-label={`${n.id}, ${n.status}${n.superseded ? ", superseded" : ""}, ${n.attribute ?? "record"} ${n.value ?? ""}`}
                    onClick={() => setPicked(n.id)}
                    onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setPicked(n.id); } }}>
                    <circle r={on ? 12 : 9} fill={color(n.status)} />
                    <text y={26} textAnchor="middle" className="map-id">{n.id}</text>
                    <title>{`${n.id} · ${n.status} · ${n.attribute ?? ""} ${n.value ?? ""}`}</title>
                  </g>
                );
              })}
            </svg>
          </div>

          <aside className="map-panel" aria-live="polite">
            {!sel && <p className="empty">Select a node to read the record behind it.</p>}
            {sel && (
              <>
                <div className="evidence-head">
                  <span className="rid">{sel.id}</span>
                  <span className="kind" style={{ color: color(sel.status) }}>{sel.status}</span>
                </div>
                <h4>{sel.title || sel.kind}</h4>
                <p className="map-meta">
                  {sel.project} · {sel.kind} · {sel.ts.slice(0, 16).replace("T", " ")}
                </p>
                {sel.attribute && (
                  <p className="map-value"><b>{sel.attribute}</b>: {sel.value}
                    {sel.replaced_value ? <span className="map-prev"> (was {sel.replaced_value})</span> : null}
                  </p>
                )}
                {sel.reason && <p className="map-reason"><b>Why:</b> {sel.reason}</p>}
                <blockquote className="map-text">{sel.text}</blockquote>
                {sel.superseded && (
                  <p className="map-note">Superseded{succ ? <> by <button type="button" className="link-btn" onClick={() => setPicked(succ)}>{succ}</button></> : ""}. Not the current value.</p>
                )}
                {pred && (
                  <p className="map-note">Replaces <button type="button" className="link-btn" onClick={() => setPicked(pred)}>{pred}</button>.</p>
                )}
                <p className="map-src">Source ID: {sel.id}</p>
              </>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
