import { useState } from "react";
import { dismissReview, resolveReview } from "../api";
import type { ReviewRecord } from "../types";
import { shortId } from "../lib/format";

export default function ReviewPanel({
  records,
  onChanged,
}: {
  records: ReviewRecord[];
  onChanged: () => void;
}) {
  const [open, setOpen] = useState(true);
  if (records.length === 0) return null;

  return (
    <section className="panel review">
      <h3>
        Needs review
        <span className="badge-count">{records.length}</span>
        <button className="ghost-btn sm" onClick={() => setOpen(!open)}>
          {open ? "Hide" : "Show"}
        </button>
      </h3>
      <p className="muted">
        These were stored but no decision could be read out of them. Confirm one and it
        becomes part of what the workspace can answer.
      </p>
      {open &&
        records.map((r) => (
          <ReviewItem key={r.record_id} record={r} onChanged={onChanged} />
        ))}
    </section>
  );
}

function ReviewItem({
  record,
  onChanged,
}: {
  record: ReviewRecord;
  onChanged: () => void;
}) {
  // pre-filled with the model's proposal, which a human must confirm or correct
  const [attribute, setAttribute] = useState(record.suggested_attribute ?? "");
  const [value, setValue] = useState(record.suggested_value ?? "");
  const [reason, setReason] = useState(record.suggested_reason ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const confirm = async () => {
    setBusy(true);
    setError(null);
    try {
      await resolveReview(record.record_id, { attribute, value, reason: reason || undefined });
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not save that claim");
    } finally {
      setBusy(false);
    }
  };

  const dismiss = async () => {
    setBusy(true);
    try {
      await dismissReview(record.record_id);
      onChanged();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="review-item">
      <div className="review-head">
        <span className="rid">{shortId(record.record_id)}</span>
        <span className="muted">{record.kind}</span>
        <span className="kind grow">{record.project_name ?? record.project_id}</span>
        <span className="muted">{record.ts.slice(0, 10)}</span>
      </div>

      <p className="review-body">{record.body}</p>

      {record.suggested_attribute && (
        <p className="suggestion">
          the model suggested <b>{record.suggested_attribute}</b> = <b>{record.suggested_value}</b>
          {" "}— check it before confirming
        </p>
      )}

      <div className="review-form">
        <input placeholder="attribute (e.g. release window)" value={attribute}
               onChange={(e) => setAttribute(e.target.value)} />
        <input placeholder="value — must appear in the text" value={value}
               onChange={(e) => setValue(e.target.value)} />
        <input placeholder="reason (optional)" value={reason}
               onChange={(e) => setReason(e.target.value)} />
        <button className="submit sm" onClick={confirm}
                disabled={busy || attribute.length < 2 || value.length < 1}>
          Confirm claim
        </button>
        <button className="ghost-btn sm" onClick={dismiss} disabled={busy}>
          No decision here
        </button>
      </div>
      {error && <p className="banner error">{error}</p>}
      <p className="hint">
        The value is checked against the text — a claim that is not supported by the
        source is rejected.
      </p>
    </div>
  );
}
