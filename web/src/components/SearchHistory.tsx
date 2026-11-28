import { useEffect, useState } from "react";
import { getLog } from "../api";
import type { LogEntry, Role } from "../types";
import { fmtDate } from "../lib/format";

export default function SearchHistory({ onReplay, preview }: { onReplay: (q: string) => void; preview?: Role | null }) {
  const [rows, setRows] = useState<LogEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [tries, setTries] = useState(0);

  useEffect(() => {
    setRows(null);
    setError(null);
    getLog(40, preview)
      .then((r) => { setRows(r.entries); setNote(r.note ?? null); })
      .catch(() => setError("Could not load your search history."));
  }, [preview, tries]);

  return (
    <div className="view">
      <h2>History</h2>
      <p className="lede">
        Your own questions, with what the resolver decided and how long it took. Other
        people's questions are never shown here; an admin sees the whole workspace's log.
      </p>
      {error && (
        <div className="banner error" role="alert">
          <span>{error}</span>
          <button type="button" className="ghost-btn sm" onClick={() => setTries((n) => n + 1)}>Retry</button>
        </div>
      )}
      {!rows && !error && <div className="skeleton"><div /><div /><div /></div>}
      {rows && rows.length === 0 && <p className="empty">{note ?? "Nothing has been asked yet."}</p>}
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
