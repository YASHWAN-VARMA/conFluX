import { useEffect, useState } from "react";
import { getLog } from "../api";
import type { LogEntry } from "../types";
import { fmtDate } from "../lib/format";

export default function SearchHistory({ onReplay }: { onReplay: (q: string) => void }) {
  const [rows, setRows] = useState<LogEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getLog(40)
      .then((r) => setRows(r.entries))
      .catch(() => setError("Could not load the question log."));
  }, []);

  return (
    <div className="view">
      <h2>History</h2>
      <p className="lede">
        Every question asked in this workspace, with what the resolver decided and how long
        it took. This is the audit trail, not a cache.
      </p>
      {error && <div className="banner error" role="alert"><span>{error}</span></div>}
      {!rows && !error && <div className="skeleton"><div /><div /><div /></div>}
      {rows && rows.length === 0 && <p className="empty">Nothing has been asked yet.</p>}
      {rows && rows.length > 0 && (
        <div className="history">
          {rows.map((r) => (
            <button key={r.id} type="button" onClick={() => onReplay(r.question)}>
              <span className="h-q">{r.question}</span>
              <span className="h-meta">
                <span className={`vtag ${r.verdict}`}>{r.verdict}</span>
                {r.value && <span className="item-value">{r.value}</span>}
                <span className="kind">{r.role}</span>
                <span className="date">{fmtDate(r.at.slice(0, 10))}</span>
                {r.latency_ms != null && <span className="kind">{r.latency_ms} ms</span>}
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
