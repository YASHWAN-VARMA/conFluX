import type { Answer } from "../types";
import { UNAVAILABLE_TEXT, isDispute, isUnavailable, shortId } from "../lib/format";
import VerdictIndicator, { toneOf } from "./VerdictIndicator";

export default function AnswerCard({ answer }: { answer: Answer }) {
  const tone = toneOf(answer);
  const unavailable = isUnavailable(answer);
  const dispute = isDispute(answer);
  const check = answer.check ?? {};

  return (
    <article className={`answer-card ${tone}`} aria-live="polite">
      <div className="answer-top">
        <VerdictIndicator answer={answer} />
        {!unavailable && answer.project_id && (
          <span className="meta" title={answer.project_id}>{shortId(answer.project_id)}</span>
        )}
        {!unavailable && answer.attribute && <span className="meta">{answer.attribute}</span>}
        {!unavailable && answer.intent?.parser && (
          <span className="meta" title="How the question was parsed">
            parser: {answer.intent.parser}
          </span>
        )}
        {!unavailable && answer.confidence != null && (
          <span className="meta">confidence {answer.confidence.toFixed(2)}</span>
        )}
        {answer.mode && (
          <span className={`mode-chip ${answer.mode}`} title={
            answer.mode === "ledger"
              ? "Answered from the claim ledger — deterministic, no model involved"
              : answer.mode === "rag"
                ? "Answered by the model from the records below, every citation checked"
                : "The model was unavailable, so the most relevant records are shown"
          }>
            {answer.mode === "ledger" ? "ledger"
              : answer.mode === "rag" ? "retrieved · model" : "retrieved"}
          </span>
        )}
      </div>

      {unavailable ? (
        <p className="neutral-text">{UNAVAILABLE_TEXT}</p>
      ) : (
        <>
          {answer.value && !check.result && !dispute && (
            <div className={`final-value ${answer.verdict === "uncertain" ? "unapproved" : ""}`}>
              {answer.value}
            </div>
          )}

          {answer.verdict === "uncertain" && !dispute && (
            <div className="warn" role="alert">
              Evidence exists, but no record is authoritative enough to approve an answer.
              Do not rely on an unapproved value.
            </div>
          )}

          {dispute && (
            <div className="warn dispute" role="alert">
              Two live approvals disagree. conFluX does not pick one. Review the approved
              records below and ask the owner to settle it.
            </div>
          )}

          <p className="answer-text">{answer.text}</p>

          {check.result && (
            <div className={`check ${check.result}`}>
              <div>
                <span className="k">You wrote</span>
                <span className="v">{check.claimed || "no value found"}</span>
              </div>
              <div>
                <span className="k">Approved</span>
                <span className="v">{check.approved}</span>
              </div>
              {check.conflict_with && (
                <div>
                  <span className="k">Matches</span>
                  <span className="v">
                    {shortId(check.conflict_with)} ({check.conflict_status ?? "not approved"})
                  </span>
                </div>
              )}
            </div>
          )}

          {(answer.previous_value || answer.reason) && !check.result && (
            <dl className="change">
              {answer.previous_value && (
                <div>
                  <dt>Previous value</dt>
                  <dd><s>{answer.previous_value}</s></dd>
                </div>
              )}
              {answer.reason && (
                <div>
                  <dt>Reason for the change</dt>
                  <dd>{answer.reason}</dd>
                </div>
              )}
            </dl>
          )}
        </>
      )}

      {Boolean(answer.withheld?.records) && (
        <p className="hint">
          {String(answer.withheld.records)} decision record(s) sit above your access level.
          Counted for audit; not disclosed.
        </p>
      )}
    </article>
  );
}
