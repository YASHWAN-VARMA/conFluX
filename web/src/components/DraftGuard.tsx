import { asOfLabel } from "../lib/format";
import { useState } from "react";
import { ApiError, ask } from "../api";
import type { Answer, Role } from "../types";
import { isUnavailable } from "../lib/format";
import AnswerCard from "./AnswerCard";
import EvidenceList from "./EvidenceList";
import RejectedEvidence from "./RejectedEvidence";

const SAMPLE = "Our approved release window for Atlas checkout is Friday 18:00.";
const CHECK_PREFIX = "I'm about to write: ";
const MAX_STATEMENT_LENGTH = 500 - CHECK_PREFIX.length;

export default function DraftGuard({ asOf, preview }: { asOf: string; preview: Role | null }) {
  const [text, setText] = useState(SAMPLE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ answer: Answer; asOf: string; text: string } | null>(null);
  const answer = result?.asOf === asOf && result.text === text ? result.answer : null;
  const evaluated = answer?.check?.result === "agrees" || answer?.check?.result === "contradicts";

  const run = async () => {
    if (text.trim().length < 4) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const answer = await ask(CHECK_PREFIX + text.trim(), asOf, preview);
      setResult({ answer, asOf, text });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The check failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="view">
      <h2>Draft Guard</h2>
      <p className="lede">
        Paste a sentence you are about to write or publish. conFluX checks it against the
        approved record, as of {asOfLabel(asOf)}. Name the project and the attribute — for
        example &ldquo;the release window for Atlas checkout is Friday 18:00&rdquo;.
      </p>
      <textarea
        className="guard-input" rows={3} value={text} aria-label="Statement to check"
        maxLength={MAX_STATEMENT_LENGTH}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="row">
        <button
          type="button" className="submit" onClick={run}
          disabled={busy || text.trim().length < 4}
        >
          {busy ? "Checking…" : "Check against the record"}
        </button>
      </div>
      {error && <div className="banner error" role="alert"><span>{error}</span></div>}
      {answer && (
        <div className="guard-result">
          {evaluated || isUnavailable(answer) ? <AnswerCard answer={answer} /> : (
            <p className="neutral-text" role="status">
              Couldn’t verify the statement. Include the project, attribute and claimed value.
            </p>
          )}
          {evaluated && (
            <>
              <EvidenceList answer={answer} />
              <RejectedEvidence answer={answer} />
            </>
          )}
        </div>
      )}
    </div>
  );
}
