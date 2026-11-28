import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, ask, getHealth, getProjects, getSuggestions, logout } from "./api";
import BenchmarkView from "./components/BenchmarkView";
import DraftGuard from "./components/DraftGuard";
import DateSelector from "./components/DateSelector";
import Link from "./components/Link";
import ProjectsView from "./components/ProjectsView";
import RoleSelector from "./components/RoleSelector";
import SearchHistory from "./components/SearchHistory";
import SearchInterface from "./components/SearchInterface";
import SearchResults from "./components/SearchResults";
import SystemStatus from "./components/SystemStatus";
import TimelineView from "./components/TimelineView";
import WorkspaceView from "./components/WorkspaceView";
import { navigate } from "./router";
import type { Answer, Health, Me, Project, Role, SuggestionGroup, View } from "./types";
import { APP_ROLE_TO_VIEWER, EXAMPLE_QUESTIONS } from "./lib/format";

const ITEMS: [View, string][] = [
  ["search", "Search"],
  ["projects", "Projects"],
  ["timeline", "Timeline"],
  ["history", "History"],
  ["guard", "Draft Guard"],
  ["status", "Status"],
  ["bench", "Benchmark"],
];

function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 0) return "Can't reach the conFluX API. Is `make serve` running on :8000?";
    if (e.status === 422) return "That question wasn't valid. Check the text and the date.";
    return e.message;
  }
  return "Something went wrong.";
}

export default function AppShell({
  me,
  onSessionChange,
  initialQuery,
}: {
  me: Me | null;
  onSessionChange: () => Promise<void>;
  initialQuery: URLSearchParams;
}) {
  const signedIn = Boolean(me?.authenticated);
  const lockedRole: Role | null = signedIn
    ? (APP_ROLE_TO_VIEWER[me?.user?.role ?? "staff"] ?? "Staff")
    : null;

  const [view, setView] = useState<View>("search");
  const [role, setRole] = useState<Role>("Staff");
  const [asOf, setAsOf] = useState("2026-08-12");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectsLoaded, setProjectsLoaded] = useState(false);
  const [groups, setGroups] = useState<SuggestionGroup[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [timelineProject, setTimelineProject] = useState("");

  const activeRole: Role = lockedRole ?? role;

  const refreshData = useCallback(async () => {
    try {
      const [p, h] = await Promise.all([getProjects(), getHealth()]);
      setProjects(p.projects);
      setHealth(h);
    } catch {
      setError("Can't reach the conFluX API. Is `make serve` running on :8000?");
    } finally {
      setProjectsLoaded(true);
    }
  }, []);

  useEffect(() => {
    void refreshData();
    getSuggestions().then((r) => setGroups(r.groups)).catch(() => {});
  }, [refreshData]);

  const run = useCallback(
    async (q: string, r: Role, d: string) => {
      setBusy(true);
      setError(null);
      setView("search");
      try {
        setAnswer(await ask(q, r, d));
      } catch (e) {
        setError(errorText(e));
      } finally {
        setBusy(false);
      }
    },
    [],
  );

  // deep link: /app?q=…&role=…&as_of=…  (the landing page hands off here)
  const [booted, setBooted] = useState(false);
  useEffect(() => {
    if (booted) return;
    const q = initialQuery.get("q");
    const r = initialQuery.get("role") as Role | null;
    const d = initialQuery.get("as_of");
    if (r) setRole(r);
    if (d) setAsOf(d);
    if (q) {
      setQuestion(q);
      void run(q, (lockedRole ?? r) ?? "Staff", d ?? "2026-08-12");
    }
    setBooted(true);
  }, [initialQuery, run, booted, lockedRole]);

  const submit = () => {
    if (question.trim().length >= 4) void run(question, activeRole, asOf);
  };

  const switchRole = (r: Role) => {
    if (lockedRole) return;
    setRole(r);
    if (answer) void run(answer.question, r, asOf);
  };

  const switchAsOf = (d: string) => {
    setAsOf(d);
    if (answer) void run(answer.question, activeRole, d);
  };

  const pickProject = (p: Project) => {
    setQuestion(`Tell me everything about ${p.project_name}`);
    void run(`Tell me everything about ${p.project_name}`, activeRole, asOf);
  };

  const examples = useMemo(() => {
    const flat = groups.flatMap((g) => g.items.map((i) => i.q));
    return flat.length ? flat.slice(0, 4) : EXAMPLE_QUESTIONS;
  }, [groups]);

  const doLogout = async () => {
    await logout().catch(() => {});
    setAnswer(null);
    await onSessionChange();
    navigate("/");
  };

  return (
    <div className="shell">
      <header className="topbar">
        <Link to="/" className="brandmark" aria-label="conFluX home">
          conFlu<b style={{ color: "var(--accent)" }}>X</b>
        </Link>
        <div className="top-controls">
          {signedIn ? (
            <>
              <span className="company-tag">{me?.company.name}</span>
              <span className="role-badge">{me?.user?.role}</span>
              <button type="button" className="ghost-btn sm" onClick={doLogout}>
                Sign out
              </button>
            </>
          ) : (
            <>
              <span className="company-tag" title="the organiser's dataset">demo workspace</span>
              <RoleSelector role={role} onChange={switchRole} />
              <Link to="/login" className="ghost-btn sm">Sign in</Link>
            </>
          )}
          <DateSelector value={asOf} onChange={switchAsOf} />
        </div>
      </header>

      <nav className="rail" aria-label="Workspace">
        {ITEMS.map(([v, label]) => (
          <button
            key={v} type="button" className={v === view ? "on" : ""}
            aria-current={v === view ? "page" : undefined}
            onClick={() => setView(v)}
          >
            {label}
          </button>
        ))}
        <div className="rule" />
        <button
          type="button" className={view === "workspace" ? "on" : ""}
          onClick={() => setView("workspace")}
        >
          Workspace
        </button>
        {!signedIn && (
          <Link to="/signup" className="ghost-btn sm" style={{ margin: "8px 10px" }}>
            Create workspace
          </Link>
        )}
      </nav>

      <main className="main">
        {view === "search" && (
          <>
            <SearchInterface
              expanded question={question} onQuestion={setQuestion}
              onExpand={() => {}}
              role={activeRole} onRole={switchRole} roleLocked={Boolean(lockedRole)}
              asOf={asOf} onAsOf={switchAsOf} busy={busy} onSubmit={submit} compact
              onGoWorkspace={() => setView("workspace")}
              examples={answer ? [] : examples}
              onExample={(q) => { setQuestion(q); void run(q, activeRole, asOf); }}
            />
            <div className="q-meta">
              <span className="chip"><b>Corpus</b> {health?.records ?? "—"} records</span>
              <span className="chip"><b>Claims</b> {health?.claims ?? "—"}</span>
              <span className="chip"><b>Workspace</b> {health?.company ?? "—"}</span>
            </div>
            {(answer || error || busy) && (
              <SearchResults
                question={question} role={activeRole} asOf={asOf} busy={busy}
                answer={answer} error={error} onRetry={submit}
                compareRoles={!lockedRole}
              />
            )}
          </>
        )}

        {view === "projects" && (
          <ProjectsView
            projects={projects} loaded={projectsLoaded}
            onPick={pickProject}
            onTimeline={(p) => { setTimelineProject(p.project_id); setView("timeline"); }}
          />
        )}

        {view === "timeline" && (
          <TimelineView
            projects={projects} projectId={timelineProject} onProject={setTimelineProject}
            role={activeRole} asOf={asOf}
          />
        )}

        {view === "history" && (
          <SearchHistory
            onReplay={(q) => { setQuestion(q); void run(q, activeRole, asOf); }}
          />
        )}

        {view === "guard" && <DraftGuard role={activeRole} asOf={asOf} />}
        {view === "status" && <SystemStatus />}
        {view === "bench" && <BenchmarkView />}

        {view === "workspace" && (
          me ? (
            <WorkspaceView
              me={me} projects={projects}
              onChanged={() => { void onSessionChange().then(refreshData); }}
            />
          ) : (
            <div className="view">
              <h2>Workspace</h2>
              <p className="lede">
                Creating a workspace gives you a private place to upload your own workbook,
                add meetings by hand and invite your team. The demo workspace is read-only.
              </p>
              <div className="row">
                <Link to="/signup" className="submit" style={{ height: 40, padding: "0 20px" }}>
                  Create a workspace
                </Link>
                <Link to="/login" className="ghost-btn" style={{ padding: "9px 18px" }}>
                  Sign in
                </Link>
              </div>
            </div>
          )
        )}
      </main>
    </div>
  );
}
