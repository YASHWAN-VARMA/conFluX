import type { TimelinePoint } from "../types";
import { fmtDate, shortId } from "../lib/format";

export default function DecisionTimeline({
  points,
  title = "Decision history",
}: {
  points: TimelinePoint[];
  title?: string;
}) {
  if (points.length === 0) return null;
  return (
    <section className="panel" aria-labelledby="tl-h">
      <h3 id="tl-h">{title}</h3>
      <ol className="timeline">
        {points.map((t, i) => (
          <li key={`${t.record_id}-${i}`} className={t.status.toLowerCase()}>
            <span className="node" aria-hidden="true" />
            <div className="tl-body">
              <div className="evidence-head">
                <span className="date">{fmtDate(t.at)}</span>
                <span className="rid" title={t.record_id}>{shortId(t.record_id)}</span>
                <span className={`status ${t.status.toLowerCase()}`}>{t.status}</span>
              </div>
              <div className="tl-value">{t.value ?? "No value recorded"}</div>
              {t.replaces && (
                <div className="tl-rel">replaces <s>{t.replaces}</s></div>
              )}
              {t.reason && <div className="tl-reason">{t.reason}</div>}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
