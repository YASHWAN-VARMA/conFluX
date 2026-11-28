import { useState } from "react";
import type { Answer } from "../types";
import { citationKey, dateForRecord, shortId } from "../lib/format";

export default function RejectedEvidence({ answer }: { answer: Answer }) {
  const [open, setOpen] = useState(false);
  if (answer.rejected.length === 0) return null;

  return (
    <section className="panel rejected" aria-labelledby="rej-h">
      <h3 id="rej-h">
        <button
          type="button" className="disclosure" aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          <span className={`chev ${open ? "open" : ""}`} aria-hidden="true">›</span>
          Why other information was not accepted
          <span className="count">{answer.rejected.length}</span>
        </button>
      </h3>
      {open && (
        <>
          <ul className="rejected-list">
            {answer.rejected.map((c, i) => {
              const date = dateForRecord(answer, c.record_id);
              return (
                <li key={citationKey(c, i)}>
                  <div className="evidence-head">
                    <span className="rid" title={c.record_id}>{shortId(c.record_id)}</span>
                    <span className={`status ${c.status.toLowerCase()}`}>{c.status}</span>
                    <span className="kind">{c.kind}</span>
                    {date && <span className="date">{date}</span>}
                  </div>
                  <blockquote>{c.quote ? `\u201C${c.quote}\u201D` : "No quotation supplied."}</blockquote>
                  <p className="why">
                    Carries a different value from the approved one. The resolver ranks by
                    status, so a {c.status.toLowerCase()} record cannot outrank an approval.
                  </p>
                </li>
              );
            })}
          </ul>
          <p className="hint">
            Ranked by status: Approved, Ratified, Reference, Draft, Unapproved. A
            text-similarity search could easily have put several of these above the answer.
          </p>
        </>
      )}
    </section>
  );
}
