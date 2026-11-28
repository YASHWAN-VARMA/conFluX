import { useState } from "react";
import { ask } from "../api";
import type { Answer, Role } from "../types";
import { ROLES, isUnavailable } from "../lib/format";
import VerdictIndicator from "./VerdictIndicator";

/** Sends the same question as each role and shows what each one actually gets. */
export default function RoleCompare({ question, asOf }: { question: string; asOf: string }) {
  const [rows, setRows] = useState<Record<string, Answer | string> | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    setBusy(true);
    const out: Record<string, Answer | string> = {};
    await Promise.all(
      ROLES.map(async (r) => {
        try {
          out[r] = await ask(question, r as Role, asOf);
        } catch (e) {
          out[r] = e instanceof Error ? e.message : "Request failed";
        }
      }),
    );
    setRows(out);
    setBusy(false);
  };

  return (
    <section className="panel" aria-labelledby="cmp-h">
      <h3 id="cmp-h">Same question, three roles</h3>
      <p className="hint">
        Each role is sent to the backend separately. The server decides what each one may see.
      </p>
      {!rows ? (
        <button type="button" className="ghost-btn" onClick={run} disabled={busy}>
          {busy ? "Asking as each role…" : "Compare External, Staff and Manager"}
        </button>
      ) : (
        <div className="compare-grid">
          {ROLES.map((r) => {
            const a = rows[r];
            return (
              <div key={r} className="compare-col">
                <div className="compare-role">{r}</div>
                {typeof a === "string" || !a ? (
                  <p className="hint">{a ?? "No result"}</p>
                ) : (
                  <>
                    <VerdictIndicator answer={a} />
                    {!isUnavailable(a) && a.value && <div className="compare-value">{a.value}</div>}
                    <div className="hint">
                      {isUnavailable(a)
                        ? "No evidence shown."
                        : `${a.citations.length} accepted, ${a.rejected.length} rejected`}
                    </div>
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
