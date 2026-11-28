import { useState } from "react";
import { shortId, type Answer, type Citation, type Role } from "../types";

const LABEL: Record<string, string> = {
  answer: "APPROVED ANSWER",
  uncertain: "NO APPROVED DECISION",
  refuse: "RESTRICTED",
  abstain: "NOT IN THE RECORD",
};

function Evidence({ c }: { c: Citation }) {
  return (
    <li className={`evidence ${c.role_in_answer}`}>
      <span className="rid" title={c.record_id}>{shortId(c.record_id)}</span>
      <span className={`st ${c.status.toLowerCase()}`}>{c.status}</span>
      <span className="role">{c.role_in_answer}</span>
      <span className="quote">“{c.quote || "—"}”</span>
    </li>
  );
}

export default function AnswerCard({
  answer,
  onCompare,
  canCompare = true,
}: {
  answer: Answer;
  onCompare: (r: Role) => void;
  /** the role switcher is a demo affordance; signed-in users have a fixed role */
  canCompare?: boolean;
}) {
  const [showRejected, setShowRejected] = useState(true);
  const withheldCount = Number(answer.withheld?.records ?? 0);
  // a contradiction is the loudest thing this app says: colour the whole card for it
  const checkResult = answer.check.result;
  const isCheck = Boolean(checkResult);
  const badge = isCheck
    ? checkResult === "agrees"
      ? "MATCHES THE RECORD"
      : "CONTRADICTS THE RECORD"
    : LABEL[answer.verdict];
  const tone = isCheck
    ? checkResult === "agrees"
      ? "agrees"
      : "contradicts"
    : answer.verdict;

  return (
    <article className={`card ${tone}`}>
      <div className="card-head">
        <span className={`badge ${tone}`}>{badge}</span>
        {answer.project_id && (
          <span className="meta" title={answer.project_id}>{shortId(answer.project_id)}</span>
        )}
        {answer.attribute && <span className="meta">{answer.attribute}</span>}
        <span className="meta grow" />
        <span className="meta">conf {answer.confidence.toFixed(2)}</span>
        <span className="meta">{answer.latency_ms} ms</span>
      </div>

      <p className="answer-text">{answer.text}</p>

      {(answer.value || answer.previous_value) && (
        <div className="values">
          {answer.value && (
            <div className="val current">
              <span className="k">current</span>
              <span className="v">{answer.value}</span>
            </div>
          )}
          {answer.previous_value && (
            <div className="val previous">
              <span className="k">was</span>
              <span className="v">{answer.previous_value}</span>
            </div>
          )}
          {answer.reason && (
            <div className="val reason">
              <span className="k">because</span>
              <span className="v">{answer.reason}</span>
            </div>
          )}
        </div>
      )}

      {answer.check.result && (
        <div className={`check ${answer.check.result}`}>
          <b>{answer.check.result === "agrees" ? "Matches the record" : "Contradicts the record"}</b>
          <span>
            you wrote “{answer.check.claimed}” · approved is “{answer.check.approved}”
            {answer.check.conflict_with ? ` · conflicts with ${answer.check.conflict_with}` : ""}
          </span>
        </div>
      )}

      {answer.citations.length > 0 && (
        <section>
          <h4>Evidence</h4>
          <ul className="evidence-list">
            {answer.citations.map((c) => (
              <Evidence key={c.record_id + c.role_in_answer} c={c} />
            ))}
          </ul>
        </section>
      )}

      {answer.timeline.length > 1 && (
        <section>
          <h4>How this changed</h4>
          <ol className="timeline">
            {answer.timeline.map((t) => (
              <li key={t.record_id} className={t.status.toLowerCase()}>
                <span className="at">{t.at}</span>
                <span className="tv">{t.value}</span>
                <span className={`st ${t.status.toLowerCase()}`}>{t.status}</span>
                {t.reason && <span className="tr">{t.reason}</span>}
              </li>
            ))}
          </ol>
        </section>
      )}

      {answer.items.length > 0 && (
        <section>
          <h4>{answer.intent.kind === "search" ? "Across projects" : "Other records"}</h4>
          <ul className="items">
            {answer.items.map((it, i) => (
              <li key={i}>
                <span className="rid" title={it.record_id ?? undefined}>{it.record_id ? shortId(it.record_id) : it.project}</span>
                {it.project && it.record_id && <span className="pname">{it.project}</span>}
                {it.label && <span className="role">{it.label}</span>}
                <span className="value">{it.value}</span>
                {it.status && <span className={`st ${it.status.toLowerCase()}`}>{it.status}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {answer.rejected.length > 0 && (
        <section>
          <h4>
            <button className="toggle" onClick={() => setShowRejected(!showRejected)}>
              {showRejected ? "▾" : "▸"} Considered and rejected ({answer.rejected.length})
            </button>
          </h4>
          {showRejected && (
            <>
              <ul className="evidence-list rejected">
                {answer.rejected.slice(0, 8).map((c) => (
                  <Evidence key={c.record_id} c={c} />
                ))}
              </ul>
              <p className="hint">
                These carry a different value from the approved one. A similarity search
                would have ranked several of them above the answer.
              </p>
            </>
          )}
        </section>
      )}

      {answer.ask_whom.length > 0 && (
        <section>
          <h4>Who to ask</h4>
          <ul className="people">
            {answer.ask_whom.map((p) => (
              <li key={p.person_id + p.why}>
                <b>{p.name}</b> <span className="role">{p.role}</span>
                <span className="muted"> — {p.why}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {withheldCount > 0 && (
        <p className="withheld">
          {withheldCount} decision record(s) sit above your access level. Counted for
          audit, not disclosed.
        </p>
      )}

      <div className="card-foot">
        {canCompare ? (
          <>
            <span className="muted">same question as</span>
            {(["External", "Staff", "Manager"] as Role[]).map((r) => (
              <button key={r} className="ghost" onClick={() => onCompare(r)}>
                {r}
              </button>
            ))}
          </>
        ) : (
          <span className="muted">
            answered as {answer.role} in {answer.principal?.company ?? "your workspace"}
          </span>
        )}
        <span className="grow" />
        <span className="muted">parser: {answer.intent.parser}</span>
      </div>
    </article>
  );
}
