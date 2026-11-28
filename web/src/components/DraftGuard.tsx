import { asOfLabel } from "../lib/format";
import { useState } from "react";
import { ApiError, ask } from "../api";
import type { Answer } from "../types";
import { isUnavailable } from "../lib/format";
import AnswerCard from "./AnswerCard";
import EvidenceList from "./EvidenceList";
import RejectedEvidence from "./RejectedEvidence";

const SAMPLE = "Our approved release window for Atlas checkout is Friday 18:00.";

export default function DraftGuard({ asOf }: { asOf: string }) {
  const [text, setText] = useState(SAMPLE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);

  const run = async () => {
    if (text.trim().length < 4) return;
    setBusy(true);
    setError(null);
    try {
      setAnswer(await ask(text.trim(), asOf));
    } catch (e) {
      setAnswer(null);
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
          <AnswerCard answer={answer} />
          {!isUnavailable(answer) && (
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
