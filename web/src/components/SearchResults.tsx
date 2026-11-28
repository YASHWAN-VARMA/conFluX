import type { Answer, Role } from "../types";
import { fmtDate, isUnavailable, shortId } from "../lib/format";
import AnswerCard from "./AnswerCard";
import DecisionTimeline from "./DecisionTimeline";
import EvidenceList from "./EvidenceList";
import RejectedEvidence from "./RejectedEvidence";
import RoleCompare from "./RoleCompare";

export default function SearchResults({
  question, role, asOf, busy, answer, error, onRetry, compareRoles = true,
}: {
  question: string;
  role: Role;
  asOf: string;
  busy: boolean;
  answer: Answer | null;
  error: string | null;
  onRetry: () => void;
  compareRoles?: boolean;
}) {
  const unavailable = answer ? isUnavailable(answer) : false;
  const status = busy ? "Resolving" : error ? "Failed" : answer ? "Complete" : "Idle";

  return (
    <div className="results">
      <header className="q-header">
        <h2>{answer?.question ?? question}</h2>
        <div className="q-meta">
          <span className="chip"><b>Role</b> {answer?.role ?? role}</span>
          <span className="chip"><b>As of</b> {fmtDate(answer?.as_of ?? asOf)}</span>
          <span className={`chip status-${status.toLowerCase()}`}><b>Status</b> {status}</span>
          {answer && !unavailable && (
            <span className="chip"><b>Citations</b> {answer.citations.length}</span>
          )}
          {answer && <span className="chip"><b>Latency</b> {answer.latency_ms} ms</span>}
        </div>
      </header>

      {error && (
        <div className="banner error" role="alert">
          <span>{error}</span>
          <button type="button" onClick={onRetry}>Try again</button>
        </div>
      )}

      {busy && !answer && (
        <div className="skeleton" aria-busy="true" aria-label="Resolving">
          <div /><div /><div />
        </div>
      )}

      {answer && (
        <div className={busy ? "fade" : ""}>
          <AnswerCard answer={answer} />

          {!unavailable && (
            <>
              {answer.items.length > 0 && (
                <section className="panel">
                  <h3>{answer.intent.kind === "search" ? "Across projects" : "Other records"}</h3>
                  <ul className="items">
                    {answer.items.map((it, i) => (
                      <li key={i}>
                        <span className="rid">
                          {it.record_id ? shortId(it.record_id) : it.project}
                        </span>
                        {it.project && it.record_id && <span className="kind">{it.project}</span>}
                        {it.label && <span className="kind">{it.label}</span>}
                        <span className="item-value">{it.value ?? it.approved_value}</span>
                        {it.status && (
                          <span className={`status ${it.status.toLowerCase()}`}>{it.status}</span>
                        )}
                      </li>
                    ))}
                  </ul>
                </section>
              )}

              <EvidenceList answer={answer} />
              <DecisionTimeline points={answer.timeline} />
              <RejectedEvidence answer={answer} />

              {answer.ask_whom.length > 0 && (
                <section className="panel">
                  <h3>Who to ask</h3>
                  <ul className="people">
                    {answer.ask_whom.map((p) => (
                      <li key={p.person_id + p.why}>
                        <b>{p.name}</b>
                        <span className="kind">{p.role}, {p.team}</span>
                        <span className="why">{p.why}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </>
          )}

          {compareRoles && <RoleCompare question={answer.question} asOf={asOf} />}
        </div>
      )}
    </div>
  );
}
