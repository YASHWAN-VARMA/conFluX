import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, ask, getHealth, getProjects, getSuggestions, logout } from "./api";
import BenchmarkView from "./components/BenchmarkView";
import DateSelector from "./components/DateSelector";
import DraftGuard from "./components/DraftGuard";
import Link from "./components/Link";
import ProjectView from "./components/ProjectView";
import ProjectsView from "./components/ProjectsView";
import SearchHistory from "./components/SearchHistory";
import SearchInterface from "./components/SearchInterface";
import SearchResults from "./components/SearchResults";
import SystemStatus from "./components/SystemStatus";
import TimelineView from "./components/TimelineView";
import WorkspaceView from "./components/WorkspaceView";
import { navigate } from "./router";
import type {
  Answer, Health, Me, Project, Role, SuggestionGroup, View,
} from "./types";
import { EXAMPLE_QUESTIONS } from "./lib/format";

const ITEMS: [View, string][] = [
  ["search", "Search"],
  ["projects", "Projects"],
  ["timeline", "Timeline"],
  ["history", "History"],
  ["guard", "Draft Guard"],
  ["status", "Status"],
  ["bench", "Benchmark"],
];

const PREVIEW_ROLES: Role[] = ["External", "Staff", "Manager"];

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
  const isAdmin = me?.user?.role === "admin";

  const [view, setView] = useState<View>("search");
  const [asOf, setAsOf] = useState("");        // filled from the workspace's own data
  // "" means "not filled in yet": treat it as no upper bound rather than
  // sending an empty date to the API
  const effectiveAsOf = asOf || "9999-12-31";
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectsLoaded, setProjectsLoaded] = useState(false);
  const [groups, setGroups] = useState<SuggestionGroup[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [timelineProject, setTimelineProject] = useState("");
  const [openProject, setOpenProject] = useState<{ id: string; name: string } | null>(null);
  // admin-only: look at the answer another role would get. Server-enforced.
  const [preview, setPreview] = useState<Role | "">("");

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

  // The as-of date is a property of the workspace, not of the demo corpus. A
  // workbook whose records start in October has nothing to say as of an August
  // morning, and every question would come back empty.
  const [asOfTouched, setAsOfTouched] = useState(false);
  useEffect(() => {
    if (asOfTouched) return;
    const fallback = health?.as_of_default ?? "";
    if (fallback && fallback !== asOf) setAsOf(fallback);
  }, [health?.as_of_default, asOfTouched, asOf]);

  const run = useCallback(
    async (q: string, d: string) => {
      setBusy(true);
      setError(null);
      setView("search");
      try {
        setAnswer(await ask(q, d || effectiveAsOf, isAdmin && preview ? preview : null));
      } catch (e) {
        setError(errorText(e));
      } finally {
        setBusy(false);
      }
    },
    [isAdmin, preview, effectiveAsOf],
  );

  // deep link: /ui/app?q=…&as_of=…
  const [booted, setBooted] = useState(false);
  useEffect(() => {
    if (booted) return;
    const q = initialQuery.get("q");
    const d = initialQuery.get("as_of");
    const requested = initialQuery.get("view");
    if (requested && ["home", "search", "projects", "timeline", "history",
                      "guard", "status", "bench", "workspace"].includes(requested)) {
      setView(requested as View);
    }
    if (d) { setAsOf(d); setAsOfTouched(true); }
    if (q) {
      setQuestion(q);
      void run(q, d ?? "2026-08-12");
      setBooted(true);
      return;
    }
    setBooted(true);
  }, [initialQuery, run, booted]);

  // a session can expire while Home is open; never leave the main pane blank
  useEffect(() => {
    if (view === "home" && !signedIn) setView("search");
  }, [view, signedIn]);

  // a signed-in person lands on Home, where their workspace is one click away
  const routed = useRef(false);
  useEffect(() => {
    if (routed.current) return;
    if (!initialQuery.get("q")) {
      if (signedIn) setView("home");
      routed.current = true;
    }
  }, [signedIn, initialQuery]);

  const submit = () => {
    if (question.trim().length >= 4) void run(question, effectiveAsOf);
  };

  const switchAsOf = (d: string) => {
    setAsOfTouched(true);
    setAsOf(d);
    if (answer) void run(answer.question, d);
  };

  const changePreview = (r: Role | "") => {
    setPreview(r);
    if (answer) void run(answer.question, asOf);
  };

  const pickProject = (p: Project) => {
    setOpenProject({ id: p.project_id, name: p.project_name });
    setView("project");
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

  const openWorkspace = () => setView("workspace");

  return (
    <div className="shell">
      <header className="topbar">
        <Link to="/" className="brandmark" aria-label="conFluX home">
          <span className="brand-dot" aria-hidden="true" />
          conFlu<b>X</b>
        </Link>

        <div className="top-controls">
          {signedIn ? (
            <>
              <button type="button" className="company-pill" onClick={openWorkspace}
                      title="Open your workspace">
                {me?.company.name}
                <span className="role-badge">{me?.user?.role}</span>
              </button>
              <button type="button" className="btn-primary sm" onClick={openWorkspace}>
                Workspace
              </button>
              <button type="button" className="link-quiet" onClick={doLogout}>Sign out</button>
            </>
          ) : (
            <>
              <span className="demo-pill">Live demo · read-only</span>
              <Link to="/login" className="link-quiet">Sign in</Link>
              <Link to="/signup" className="btn-primary sm">Create workspace</Link>
            </>
          )}
          <DateSelector value={asOf || (health?.as_of_default ?? "")} onChange={switchAsOf} />
        </div>
      </header>

      <nav className="rail" aria-label="Workspace">
        {signedIn && (
          <>
            <button type="button" className={view === "home" ? "on" : ""}
                    onClick={() => setView("home")}>
              Home
            </button>
            <div className="rule" />
          </>
        )}
        {ITEMS.map(([v, label]) => (
          <button
            key={v} type="button"
            className={v === view || (v === "projects" && view === "project") ? "on" : ""}
            aria-current={v === view ? "page" : undefined}
            onClick={() => setView(v)}
          >
            {label}
          </button>
        ))}
        <div className="rule" />
        <button type="button" className={view === "workspace" ? "on" : ""}
                onClick={() => setView("workspace")}>
          {signedIn ? "Workspace" : "Your workspace"}
        </button>
      </nav>

      <main className="main">
        {view === "home" && me && (
          <HomeView
            me={me}
            projects={projects}
            health={health}
            onOpenWorkspace={openWorkspace}
            onAsk={() => setView("search")}
          />
        )}

        {view === "search" && (
          <>
            <SearchInterface
              expanded question={question} onQuestion={setQuestion}
              onExpand={() => {}}
              asOf={asOf} onAsOf={switchAsOf} busy={busy} onSubmit={submit} compact
              onGoWorkspace={openWorkspace}
              examples={answer ? [] : examples}
              onExample={(q) => { setQuestion(q); void run(q, effectiveAsOf); }}
            />

            {isAdmin && (
              <div className="preview-row">
                <label>
                  Preview as
                  <select value={preview} onChange={(e) => changePreview(e.target.value as Role | "")}>
                    <option value="">My own role (admin)</option>
                    {PREVIEW_ROLES.map((r) => (
                      <option key={r} value={r}>{r}</option>
                    ))}
                  </select>
                </label>
                <span className="hint">
                  Admin only. Shows the answer that role would receive — the check runs on
                  the server, and other roles have no such control.
                </span>
              </div>
            )}

            <div className="q-meta">
              <span className="chip"><b>Corpus</b> {health?.records ?? "—"} records</span>
              <span className="chip"><b>Claims</b> {health?.claims ?? "—"}</span>
              <span className="chip"><b>Workspace</b> {health?.company ?? "—"}</span>
            </div>

            {(answer || error || busy) && (
              <SearchResults
                question={question} asOf={asOf} busy={busy}
                answer={answer} error={error} onRetry={submit}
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

        {view === "project" && openProject && (
          <ProjectView
            projectId={openProject.id}
            projectName={openProject.name}
            asOf={effectiveAsOf}
            onAsk={(q) => { setQuestion(q); void run(q, effectiveAsOf); }}
          />
        )}

        {view === "timeline" && (
          <TimelineView
            projects={projects} projectId={timelineProject} onProject={setTimelineProject}
            asOf={effectiveAsOf}
          />
        )}

        {view === "history" && (
          <SearchHistory onReplay={(q) => { setQuestion(q); void run(q, asOf); }} />
        )}

        {view === "guard" && <DraftGuard asOf={effectiveAsOf} />}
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
              <h2>Your workspace</h2>
              <p className="lede">
                The demo workspace is read-only and shared. Create your own to upload a
                workbook, add meetings by hand and invite your team — your records stay
                invisible to every other company.
              </p>
              <div className="row">
                <Link to="/signup" className="btn-primary">Create a workspace</Link>
                <Link to="/login" className="btn-ghost">Sign in</Link>
              </div>
            </div>
          )
        )}
      </main>
    </div>
  );
}

function HomeView({
  me, projects, health, onOpenWorkspace, onAsk,
}: {
  me: Me;
  projects: Project[];
  health: Health | null;
  onOpenWorkspace: () => void;
  onAsk: () => void;
}) {
  const first = (me.user?.name ?? "there").split(" ")[0];
  const team = me.team?.length ?? 1;
  return (
    <div className="view home">
      <p className="kicker">Signed in</p>
      <h2>Good to see you, {first}.</h2>
      <p className="lede">
        You are an <b>{me.user?.role}</b> at <b>{me.company.name}</b>.
      </p>

      <article className="workspace-card">
        <header>
          <div>
            <h3>{me.company.name}</h3>
            <p className="hint">
              {health?.records ?? 0} records · {health?.claims ?? 0} claims ·{" "}
              {projects.length} visible projects · {team} member{team === 1 ? "" : "s"}
            </p>
          </div>
          <span className="role-badge">{me.user?.role}</span>
        </header>

        {(health?.records ?? 0) === 0 && (
          <p className="notice">
            This workspace has no records yet. Upload a workbook to give it something to
            answer from.
          </p>
        )}

        <div className="workspace-actions">
          <button type="button" className="btn-primary xl" onClick={onOpenWorkspace}>
            Open your workspace <span aria-hidden="true">→</span>
          </button>
          <button type="button" className="btn-ghost xl" onClick={onAsk}>
            Ask a question
          </button>
        </div>

        <ul className="workspace-facts">
          <li><b>Team.</b> {team} people, roles fixed when you invite them.</li>
          <li><b>Records.</b> Uploads replace this workspace&apos;s corpus, never another&apos;s.</li>
          <li><b>Access.</b> {me.user?.role === "external"
            ? "As an external viewer you see no internal records."
            : "Your role decides what you can see, on the server."}</li>
        </ul>
      </article>
    </div>
  );
}
