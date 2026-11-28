import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, ask, getHealth, getProjects, getSuggestions, logout } from "./api";
import AnimatedSearchIcon from "./components/AnimatedSearchIcon";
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
import MapView from "./components/MapView";
import WorkspaceView from "./components/WorkspaceView";
import { navigate } from "./router";
import type {
  Answer, Health, Me, Project, Role, SuggestionGroup, View,
} from "./types";
import { EXAMPLE_QUESTIONS, LATEST_AS_OF } from "./lib/format";

const ITEMS: [View, string][] = [
  ["search", "Search"],
  ["projects", "Projects"],
  ["timeline", "Timeline"],
  ["map", "Map"],
  ["history", "History"],
  ["guard", "Draft Guard"],
  ["status", "Status"],
  ["bench", "Benchmark"],
];

const PREVIEW_ROLES: Role[] = ["External", "Staff", "Manager"];

function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 0) return "Can't reach the conFluX API. Check your connection or that the server is running, then retry.";
    if (e.status === 401 || e.status === 403) return "You're not signed in or your role can't do that. Sign in again.";
    if (e.status >= 500) return "The server hit an error. Retry in a moment.";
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
  // admins preview other roles; a signed-out visitor picks a demo role. Both are
  // checked on the server (the demo role only ever selects among synthetic data).
  const canPick = isAdmin || !signedIn;

  const [view, setView] = useState<View>("search");
  const [selectedAsOf, setSelectedAsOf] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectsLoaded, setProjectsLoaded] = useState(false);
  const [groups, setGroups] = useState<SuggestionGroup[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const asOf = selectedAsOf ?? health?.as_of_default ?? "";
  const effectiveAsOf = asOf || LATEST_AS_OF;
  const [timelineProject, setTimelineProject] = useState("");
  const [openProject, setOpenProject] = useState<{ id: string; name: string } | null>(null);
  // admin-only: look at the answer another role would get. Server-enforced.
  const [preview, setPreview] = useState<Role | "">("");
  const previewRole: Role | null = canPick && preview ? preview : null;

  const [loadError, setLoadError] = useState<string | null>(null);
  const dataRequest = useRef(0);
  const answerRequest = useRef(0);

  const refreshData = useCallback(async () => {
    const request = ++dataRequest.current;
    setLoadError(null);
    // Retry transient failures quietly before showing anything: a tunnel or a
    // cold start often needs a second try, and one blip should not blank a demo.
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const [p, h] = await Promise.all([getProjects(previewRole), getHealth(previewRole)]);
        if (request !== dataRequest.current) return;
        setProjects(p.projects);
        setHealth(h);
        setProjectsLoaded(true);
        return;
      } catch (e) {
        if (request !== dataRequest.current) return;
        if (e instanceof ApiError && e.status !== 0 && e.status < 500) {
          setLoadError(errorText(e));
          break;
        }
        if (attempt === 2) setLoadError(errorText(e));
        else await new Promise((r) => setTimeout(r, 600 * (attempt + 1)));
      }
    }
    if (request === dataRequest.current) setProjectsLoaded(true);
  }, [previewRole]);

  useEffect(() => {
    void refreshData();
  }, [refreshData]);

  useEffect(() => {
    let active = true;
    getSuggestions(previewRole).then((r) => {
      if (active) setGroups(r.groups);
    }).catch(() => {});
    return () => { active = false; };
  }, [previewRole]);

  const run = useCallback(
    async (q: string, d: string, role = previewRole) => {
      const request = ++answerRequest.current;
      setBusy(true);
      setError(null);
      setView("search");
      try {
        const result = await ask(q, d || LATEST_AS_OF, role);
        if (request === answerRequest.current) setAnswer(result);
      } catch (e) {
        if (request === answerRequest.current) setError(errorText(e));
      } finally {
        if (request === answerRequest.current) setBusy(false);
      }
    },
    [previewRole],
  );

  // deep link: /ui/app?q=…&as_of=…
  const [booted, setBooted] = useState(false);
  useEffect(() => {
    if (booted) return;
    const q = initialQuery.get("q");
    const d = initialQuery.get("as_of");
    const requested = initialQuery.get("view");
    if (requested && ["search", "projects", "timeline", "history",
                      "guard", "status", "bench", "workspace", "map"].includes(requested)) {
      setView(requested as View);
    }
    if (d) setSelectedAsOf(d);
    if (q) {
      setQuestion(q);
      // no date in the link: use the workspace's own latest record, never a
      // hard-coded demo date (a workbook starting in October has nothing to
      // say as of an August morning)
      void run(q, d ?? "");
      setBooted(true);
      return;
    }
    setBooted(true);
  }, [initialQuery, run, booted]);

  // a session can expire while Home is open; never leave the main pane blank
  // First screen after entering (live demo or signed in): only the search icon
  // and its dots. Clicking it opens the full workspace. Deep links skip it.
  const [entered, setEntered] = useState(
    Boolean(initialQuery.get("q") || initialQuery.get("view")),
  );

  const submit = () => {
    if (question.trim().length >= 4) void run(question, effectiveAsOf);
  };

  const switchAsOf = (d: string) => {
    setSelectedAsOf(d);
    if (answer) void run(answer.question, d);
  };

  const changePreview = (r: Role | "") => {
    ++dataRequest.current;
    ++answerRequest.current;
    setPreview(r);
    setAnswer(null);
    setBusy(false);
    setError(null);
    setHealth(null);
    setProjects([]);
    setProjectsLoaded(false);
    setGroups([]);
    setTimelineProject("");
    setOpenProject(null);
    if (answer) void run(answer.question, selectedAsOf ?? "", r || null);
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
    ++answerRequest.current;
    setAnswer(null);
    await logout().catch(() => {});
    await onSessionChange();
    navigate("/");
  };

  const openWorkspace = () => setView("workspace");

  if (!entered) return <HomeView onOpen={() => setEntered(true)} />;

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
          <DateSelector value={asOf} latestRecord={health?.as_of_default} onChange={switchAsOf} />
        </div>
      </header>

      <nav className="rail" aria-label="Workspace">
        <button type="button" onClick={() => setEntered(false)}>Home</button>
        <div className="rule" />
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

            {canPick && (
              <div className="preview-row">
                <label>
                  {signedIn ? "Preview as" : "Demo role"}
                  <select value={preview} onChange={(e) => changePreview(e.target.value as Role | "")}>
                    <option value="">{signedIn ? "My own role (admin)" : "Staff"}</option>
                    {PREVIEW_ROLES.filter((r) => signedIn || r !== "Staff").map((r) => (
                      <option key={r} value={r}>{r}</option>
                    ))}
                  </select>
                </label>
                <span className="hint">
                  {signedIn
                    ? "Admin only. Shows the answer that role would receive — the check runs on the server, and other roles have no such control."
                    : "Demo only, on the shared synthetic Atlas data. Switch role to see what each one may read."}
                </span>
              </div>
            )}

            {health && health.records === 0 && !previewRole && (
              <p className="notice">
                This workspace has no records yet, so every question comes back as not
                available. Open <button type="button" className="ghost-btn sm"
                onClick={openWorkspace}>Workspace</button> and upload a workbook, then ask again.
              </p>
            )}

            {health && health.records === 0 && previewRole && (
              <p className="notice">
                {previewRole} can't read any records in this workspace. That is the access
                check working, not missing data. Switch the demo role to Staff or Manager.
              </p>
            )}

            <div className="q-meta">
              <span className="chip"><b>Readable</b> {health?.records ?? "—"} records</span>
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
            error={loadError} onRetry={() => void refreshData()}
            onPick={pickProject}
            onTimeline={(p) => { setTimelineProject(p.project_id); setView("timeline"); }}
          />
        )}

        {view === "project" && openProject && (
          <ProjectView
            projectId={openProject.id}
            projectName={openProject.name}
            asOf={effectiveAsOf}
            preview={previewRole}
            onAsk={(q) => { setQuestion(q); void run(q, effectiveAsOf); }}
          />
        )}

        {view === "timeline" && (
          <TimelineView
            projects={projects} projectId={timelineProject} onProject={setTimelineProject}
            asOf={effectiveAsOf} preview={previewRole}
          />
        )}

        {view === "history" && (
          <SearchHistory preview={previewRole} onReplay={(q) => { setQuestion(q); void run(q, asOf); }} />
        )}

        {view === "map" && <MapView asOf={effectiveAsOf} preview={previewRole} />}
        {view === "guard" && <DraftGuard key={previewRole ?? ""} asOf={effectiveAsOf} preview={previewRole} />}
        {view === "status" && <SystemStatus preview={previewRole} />}
        {view === "bench" && <BenchmarkView />}

        {view === "workspace" && (
          signedIn && me ? (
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

/** Signed-in landing: one search icon ringed by dots. A click pulls the dots in
 *  and the search bar takes the icon's place. */
function HomeView({ onOpen }: { onOpen: () => void }) {
  const [collapsed, setCollapsed] = useState(false);
  const go = () => {
    if (collapsed) return;
    setCollapsed(true);
    window.setTimeout(onOpen, 520);
  };
  return (
    <div className="home-stage">
      <button type="button" className="home-orb" onClick={go} aria-label="Open search">
        <AnimatedSearchIcon size={56} collapsed={collapsed} />
      </button>
      <p className={`home-hint${collapsed ? " gone" : ""}`}>Click the search icon to open conFluX</p>
    </div>
  );
}
