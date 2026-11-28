import type { Answer, Citation } from "../types";
import { ROLE_IN_ANSWER_LABEL, citationKey, dateForRecord, shortId } from "../lib/format";

const WHY: Record<string, string> = {
  current: "Supports the final answer: the live approved record.",
  previous: "The approved value this one replaced.",
  rationale: "Explains why the value changed.",
};

export function EvidenceItem({ c, answer }: { c: Citation; answer: Answer }) {
  const date = dateForRecord(answer, c.record_id);
  return (
    <li className={`evidence ${c.role_in_answer}`}>
      <div className="evidence-head">
        <span className="rid" title={c.record_id}>{shortId(c.record_id)}</span>
        <span className={`tag role-${c.role_in_answer}`}>
          {ROLE_IN_ANSWER_LABEL[c.role_in_answer] ?? c.role_in_answer}
        </span>
        <span className={`status ${c.status.toLowerCase()}`}>{c.status}</span>
        <span className="kind">{c.kind}</span>
        {date && <span className="date">{date}</span>}
      </div>
      <blockquote>{c.quote ? `\u201C${c.quote}\u201D` : "No quotation supplied."}</blockquote>
      {WHY[c.role_in_answer] && <p className="why">{WHY[c.role_in_answer]}</p>}
    </li>
  );
}

export default function EvidenceList({ answer }: { answer: Answer }) {
  if (answer.citations.length === 0) return null;
  return (
    <section className="panel" aria-labelledby="ev-h">
      <h3 id="ev-h">
        Accepted evidence <span className="count">{answer.citations.length}</span>
      </h3>
      <ul className="evidence-list">
        {answer.citations.map((c, i) => (
          <EvidenceItem key={citationKey(c, i)} c={c} answer={answer} />
        ))}
      </ul>
    </section>
  );
}
