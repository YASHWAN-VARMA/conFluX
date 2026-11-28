import { useCallback, useEffect, useMemo, useState } from "react";
import { ask, getHealth, getProjects, getSuggestions } from "./api";
import AnswerCard from "./components/AnswerCard";
import Sidebar from "./components/Sidebar";
import type { Answer, Project, Role, SuggestionGroup } from "./types";

const ROLES: Role[] = ["External", "Staff", "Manager"];

export default function App() {
  const [role, setRole] = useState<Role>("Staff");
  const [asOf, setAsOf] = useState("2026-08-12");
  const [question, setQuestion] = useState(
    "What is the current approved release window for Atlas checkout, and why did it change?",
  );
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [groups, setGroups] = useState<SuggestionGroup[]>([]);
  const [health, setHealth] = useState<string>("");

  useEffect(() => {
    getProjects().then((r) => setProjects(r.projects)).catch(() => {});
    getSuggestions().then((r) => setGroups(r.groups)).catch(() => {});
    getHealth()
      .then((h) => setHealth(`${h.records} records · ${h.claims} claims · ${h.model}`))
      .catch(() => setError("Can't reach the API. Run: make serve"));
  }, []);

  const run = useCallback(
    async (q: string, r: Role, d: string) => {
      setBusy(true);
      setError(null);
      try {
        setAnswer(await ask(q, r, d));
      } catch {
        setError("The API didn't answer. Is `make serve` running on :8000?");
      } finally {
        setBusy(false);
      }
    },
    [],
  );

  // deep link: /ui/?q=...&role=Manager&as_of=2026-08-24  → runs on load
  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    const q = p.get("q");
    const r = (p.get("role") as Role) || null;
    const d = p.get("as_of");
    if (r && ROLES.includes(r)) setRole(r);
    if (d) setAsOf(d);
    if (q) {
      setQuestion(q);
      run(q, (r as Role) || "Staff", d || "2026-08-12");
    }
  }, [run]);

  const submit = () => {
    if (question.trim().length > 3) run(question, role, asOf);
  };

  const pick = (q: string, r: Role, d: string) => {
    setQuestion(q);
    setRole(r);
    setAsOf(d);
    run(q, r, d);
  };

  // changing role or as-of re-runs the current question: the access demo in one click
  const switchRole = (r: Role) => {
    setRole(r);
    if (answer) run(question, r, asOf);
  };
  const switchAsOf = (d: string) => {
    setAsOf(d);
    if (answer) run(question, role, d);
  };

  const groups_ = useMemo(() => groups, [groups]);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="dot" />
          <div>
            <h1>conFluX</h1>
            <p>Authoritative answers from a claim ledger — not from retrieved text.</p>
          </div>
        </div>

        <div className="controls">
          <div className="segmented" role="group" aria-label="viewer role">
            {ROLES.map((r) => (
              <button
                key={r}
                className={r === role ? "on" : ""}
                onClick={() => switchRole(r)}
                title={`Ask as ${r}`}
              >
                {r}
              </button>
            ))}
          </div>
          <label className="datefield">
            <span>as of</span>
            <input
              type="date"
              value={asOf}
              onChange={(e) => switchAsOf(e.target.value)}
            />
          </label>
        </div>
      </header>

      <main>
        <Sidebar
          projects={projects}
          role={role}
          onPick={(p) => pick(`Tell me everything about ${p.project_name}`, role, asOf)}
        />

        <section className="work">
          <div className="askbox">
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  submit();
                }
              }}
              rows={2}
              placeholder="Ask about a project, a decision, or check something you're about to write…"
            />
            <button className="primary" onClick={submit} disabled={busy}>
              {busy ? "resolving…" : "Ask"}
            </button>
          </div>

          {error && <div className="banner error">{error}</div>}

          {answer && (
            <AnswerCard
              answer={answer}
              onCompare={(r) => pick(answer.question, r, asOf)}
            />
          )}

          {!answer && (
            <div className="suggestions">
              {groups_.map((g) => (
                <div className="group" key={g.label}>
                  <h3>{g.label}</h3>
                  <p>{g.why}</p>
                  {g.items.map((it) => (
                    <button
                      key={it.q + it.role}
                      className="chip"
                      onClick={() => pick(it.q, it.role, it.as_of)}
                    >
                      <span className={`tag ${it.role.toLowerCase()}`}>{it.role}</span>
                      {it.q}
                    </button>
                  ))}
                </div>
              ))}
            </div>
          )}

          {answer && (
            <div className="suggestions compact">
              {groups_.slice(0, 3).map((g) => (
                <div className="group" key={g.label}>
                  <h3>{g.label}</h3>
                  {g.items.slice(0, 2).map((it) => (
                    <button
                      key={it.q + it.role}
                      className="chip"
                      onClick={() => pick(it.q, it.role, it.as_of)}
                    >
                      <span className={`tag ${it.role.toLowerCase()}`}>{it.role}</span>
                      {it.q}
                    </button>
                  ))}
                </div>
              ))}
            </div>
          )}
        </section>
      </main>

      <footer>
        <span>{health}</span>
        <span className="muted">
          deterministic resolver · model optional · every answer cites its evidence
        </span>
      </footer>
    </div>
  );
}
