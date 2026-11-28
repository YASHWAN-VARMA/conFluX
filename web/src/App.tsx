import { useCallback, useEffect, useMemo, useState } from "react";
import { ask, getHealth, getMe, getProjects, getSuggestions, logout } from "./api";
import AnswerCard from "./components/AnswerCard";
import AuthDialog from "./components/AuthDialog";
import Sidebar from "./components/Sidebar";
import WorkspacePanel from "./components/WorkspacePanel";
import type { Answer, Me, Project, Role, SuggestionGroup } from "./types";

const ROLES: Role[] = ["External", "Staff", "Manager"];

export default function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [view, setView] = useState<"ask" | "workspace">("ask");
  const [authOpen, setAuthOpen] = useState(false);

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

  const signedIn = Boolean(me?.authenticated);
  // signed in → the server decides the role; the switcher is a demo affordance only
  const activeRole: Role = signedIn ? ((me?.user?.viewer_role as Role) ?? "Staff") : role;

  const refreshSession = useCallback(async () => {
    try {
      const m = await getMe();
      setMe(m);
      return m;
    } catch {
      setMe(null);
      return null;
    }
  }, []);

  const refreshData = useCallback(async () => {
    try {
      const [p, h] = await Promise.all([getProjects(), getHealth()]);
      setProjects(p.projects);
      setHealth(`${h.records} records · ${h.claims} claims · ${h.company}`);
    } catch {
      setError("Can't reach the API. Run: make serve");
    }
  }, []);

  useEffect(() => {
    void refreshSession().then(refreshData);
    getSuggestions().then((r) => setGroups(r.groups)).catch(() => {});
  }, [refreshSession, refreshData]);

  const run = useCallback(async (q: string, r: Role, d: string) => {
    setBusy(true);
    setError(null);
    try {
      setAnswer(await ask(q, r, d));
    } catch (e) {
      setError(e instanceof Error ? e.message : "the API didn't answer");
    } finally {
      setBusy(false);
    }
  }, []);

  // deep link: /ui/?q=...&role=Manager&as_of=2026-08-24
  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    const q = p.get("q");
    const r = p.get("role") as Role | null;
    const d = p.get("as_of");
    if (r && ROLES.includes(r)) setRole(r);
    if (d) setAsOf(d);
    if (q) {
      setQuestion(q);
      void run(q, r ?? "Staff", d ?? "2026-08-12");
    }
  }, [run]);

  const submit = () => {
    if (question.trim().length > 3) void run(question, activeRole, asOf);
  };

  const pick = (q: string, r: Role, d: string) => {
    setQuestion(q);
    setRole(r);
    setAsOf(d);
    setView("ask");
    void run(q, signedIn ? activeRole : r, d);
  };

  const switchRole = (r: Role) => {
    if (signedIn) return;
    setRole(r);
    if (answer) void run(question, r, asOf);
  };

  const switchAsOf = (d: string) => {
    setAsOf(d);
    if (answer) void run(question, activeRole, d);
  };

  const openWorkspace = () => {
    if (!signedIn) {
      setAuthOpen(true);
      return;
    }
    setView("workspace");
  };

  const doLogout = async () => {
    await logout().catch(() => {});
    await refreshSession();
    setView("ask");
    setAnswer(null);
    void refreshData();
  };

  const groupsToShow = useMemo(() => groups, [groups]);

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
          {signedIn ? (
            <>
              <span className="company-chip" title="your workspace">
                {me?.company.name}
              </span>
              <nav className="views">
                <button className={view === "ask" ? "on" : ""} onClick={() => setView("ask")}>
                  Ask
                </button>
                <button
                  className={view === "workspace" ? "on" : ""}
                  onClick={openWorkspace}
                >
                  Workspace
                </button>
              </nav>
              <span className="role-badge">{me?.user?.role}</span>
              <button className="ghost light" onClick={doLogout}>Sign out</button>
            </>
          ) : (
            <>
              <span className="demo-pill">demo workspace</span>
              <div className="segmented" role="group" aria-label="viewer role">
                {ROLES.map((r) => (
                  <button key={r} className={r === role ? "on" : ""} onClick={() => switchRole(r)}>
                    {r}
                  </button>
                ))}
              </div>
              <label className="datefield">
                <span>as of</span>
                <input type="date" value={asOf} onChange={(e) => switchAsOf(e.target.value)} />
              </label>
              <button className="ghost light" onClick={() => setAuthOpen(true)}>
                Sign in / Create workspace
              </button>
            </>
          )}
        </div>
      </header>

      {!signedIn && (
        <div className="demo-banner">
          You are in the <b>demo workspace</b> — the organiser&apos;s dataset, read-only.
          Create a workspace to upload your own records.
        </div>
      )}

      <main>
        <Sidebar
          projects={projects}
          role={activeRole}
          onPick={(p) => {
            setView("ask");
            pick(`Tell me everything about ${p.project_name}`, activeRole, asOf);
          }}
        />

        <section className="work">
          {view === "workspace" && me ? (
            <WorkspacePanel
              me={me}
              projects={projects}
              onChanged={() => {
                void refreshSession().then(refreshData);
              }}
            />
          ) : projects.length === 0 ? (
            <div className="empty">
              <h2>This workspace has no records yet</h2>
              <p className="muted">
                Every answer needs something to answer from. Upload a workbook and the
                system will extract claims, report what it understood, and flag anything
                it could not parse.
              </p>
              <button className="primary" onClick={openWorkspace}>
                Go to Workspace → upload
              </button>
            </div>
          ) : (
            <>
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
                  canCompare={!signedIn}
                  onCompare={(r) => pick(answer.question, r, asOf)}
                />
              )}

              <div className={"suggestions" + (answer ? " compact" : "")}>
                {groupsToShow.slice(0, answer ? 3 : 6).map((g) => (
                  <div className="group" key={g.label}>
                    <h3>{g.label}</h3>
                    {!answer && <p>{g.why}</p>}
                    {g.items.slice(0, answer ? 2 : 3).map((it) => (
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
            </>
          )}
        </section>
      </main>

      <footer>
        <span>{health}</span>
        <span className="muted">
          deterministic resolver · model optional · every answer cites its evidence
        </span>
      </footer>

      {authOpen && (
        <AuthDialog
          onClose={() => setAuthOpen(false)}
          onDone={async () => {
            setAuthOpen(false);
            await refreshSession();
            await refreshData();
            setView("workspace");
          }}
        />
      )}
    </div>
  );
}
