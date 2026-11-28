import { useCallback, useEffect, useRef, useState } from "react";
import { ask, getHealth, getMe, logout, searchRecords, uploadWorkbook } from "./api";
import AuthDialog from "./components/AuthDialog";
import Landing, { type SearchRequest } from "./components/Landing";
import { DeckCard, Docs, Insights, Overview, Plan, Workflow, type DeckData } from "./components/Parts";
import StarfieldOCluster from "./components/StarfieldOCluster";
import { Ic, short } from "./components/ui";
import WorkspacePanel from "./components/WorkspacePanel";
import { DEFAULT_ASOF, PARTS, toBackendRole } from "./lib";
import type { Me } from "./types";

type Tab =
  | { id: string; kind: "deck"; title: string; d: DeckData }
  | { id: string; kind: "part"; part: number; deckId: string; title: string; color: string }
  | { id: string; kind: "workspace"; title: string };

const uid = () => Math.random().toString(36).slice(2, 8);

export default function App() {
  const [tabs, setTabs] = useState<Tab[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [authOpen, setAuthOpen] = useState(false);
  const [attachBusy, setAttachBusy] = useState(false);
  const toastTimer = useRef<number>(0);
  const signedIn = Boolean(me?.authenticated);

  const toast = useCallback((m: string) => {
    setMsg(m);
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setMsg(null), 2600);
  }, []);

  const refreshSession = useCallback(async () => {
    try {
      setMe(await getMe());
    } catch {
      setMe(null);
    }
  }, []);

  useEffect(() => {
    void refreshSession();
  }, [refreshSession]);

  const patchDeck = (id: string, patch: Partial<DeckData>) =>
    setTabs((ts) => ts.map((t) => (t.id === id && t.kind === "deck" ? { ...t, d: { ...t.d, ...patch } } : t)));

  const resolve = useCallback(async (id: string, q: string, role: string, asOf: string) => {
    patchDeck(id, { status: "loading", error: undefined });
    try {
      // a signed-in session fixes the viewer role on the server; the role sent here only matters in the demo workspace
      const backendRole = toBackendRole(role);
      // the ledger answers; retrieval adds related context and must never block the answer
      const [answer, rel] = await Promise.all([
        ask(q, backendRole, asOf),
        searchRecords(q, backendRole, asOf).catch(() => ({ hits: [] })),
      ]);
      patchDeck(id, { status: "done", answer, related: rel.hits });
    } catch (e) {
      patchDeck(id, { status: "error", error: e instanceof Error ? e.message : "The API did not answer." });
    }
  }, []);

  const search = useCallback(
    (r: SearchRequest) => {
      const id = uid();
      const role = signedIn ? (me?.user?.role ?? r.role) : r.role;
      const d: DeckData = { q: r.q, role, asOf: r.asOf, status: "loading" };
      setTabs((t) => [...t, { id, kind: "deck", title: r.q, d }]);
      setActive(id);
      const u = new URL(window.location.href);
      u.search = new URLSearchParams({ q: r.q, role: r.role, as_of: r.asOf }).toString();
      window.history.replaceState(null, "", u);
      void resolve(id, r.q, role, r.asOf);
    },
    [resolve, signedIn, me],
  );

  // deep link: ?q=...&role=Manager&as_of=2026-08-24 runs the search on load
  const deepLinked = useRef(false);
  useEffect(() => {
    if (deepLinked.current) return;
    deepLinked.current = true;
    const p = new URLSearchParams(window.location.search);
    const q = p.get("q");
    if (q && q.trim().length >= 4) {
      const role = p.get("role") ?? "Employee";
      const asOf = /^\d{4}-\d{2}-\d{2}/.test(p.get("as_of") ?? "") ? p.get("as_of")!.slice(0, 10) : DEFAULT_ASOF;
      setExpanded(true);
      search({ q: q.trim(), role, asOf });
    }
  }, [search]);

  const openDeck = (t: Extract<Tab, { kind: "deck" }>) => {
    const ids = PARTS.map((_, i) => `${t.id}-p${i + 1}`);
    setTabs((ts) => {
      const have = new Set(ts.map((x) => x.id));
      const add: Tab[] = PARTS.map(([n, c], i) => ({
        id: ids[i], kind: "part" as const, part: i + 1, deckId: t.id, title: n, color: c,
      })).filter((x) => !have.has(x.id));
      return [...ts, ...add];
    });
    setActive(ids[0]);
  };

  const close = (id: string, e?: React.SyntheticEvent) => {
    e?.stopPropagation();
    setTabs((ts) => {
      const i = ts.findIndex((x) => x.id === id);
      const rest = ts.filter((x) => x.id !== id);
      if (active === id) {
        setActive(rest.length ? rest[Math.min(i, rest.length - 1)].id : null);
        if (!rest.length) setExpanded(false);
      }
      return rest;
    });
  };

  const openWorkspace = () => {
    if (!signedIn) {
      setAuthOpen(true);
      return;
    }
    const have = tabs.find((t) => t.kind === "workspace");
    if (have) return setActive(have.id);
    const id = uid();
    setTabs((t) => [...t, { id, kind: "workspace", title: "Workspace" }]);
    setActive(id);
  };

  const doLogout = async () => {
    await logout().catch(() => {});
    setTabs([]);
    setActive(null);
    setExpanded(false);
    await refreshSession();
    toast("Signed out");
  };

  const attach = async (file: File) => {
    if (!signedIn) {
      setAuthOpen(true);
      toast("Sign in to upload a workbook");
      return;
    }
    setAttachBusy(true);
    try {
      const r = await uploadWorkbook(file);
      toast(`Uploaded ${r.filename}: ${r.report.records} records, ${r.report.claims} claims`);
      void getHealth().catch(() => {});
    } catch (e) {
      toast(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setAttachBusy(false);
    }
  };

  const cur = tabs.find((t) => t.id === active);
  const deckOf = (id: string) => tabs.find((t): t is Extract<Tab, { kind: "deck" }> => t.id === id && t.kind === "deck");

  let body: React.ReactNode;
  if (!cur) {
    const p = new URLSearchParams(window.location.search);
    body = (
      <Landing
        onSearch={search}
        open={expanded}
        setOpen={setExpanded}
        onAttach={attach}
        attachBusy={attachBusy}
        initial={{ q: "", role: p.get("role") ?? undefined }}
      />
    );
  } else if (cur.kind === "deck") {
    body = (
      <DeckCard
        d={cur.d}
        opened={tabs.some((x) => x.kind === "part" && x.deckId === cur.id)}
        onOpen={() => openDeck(cur)}
        onRetry={() => void resolve(cur.id, cur.d.q, cur.d.role, cur.d.asOf)}
      />
    );
  } else if (cur.kind === "workspace") {
    body = (
      <div className="h-full overflow-y-auto scroll px-4 sm:px-8 py-8 workspace-wrap">
        {me && <WorkspacePanel me={me} onUploaded={() => void refreshSession()} />}
      </div>
    );
  } else {
    const deck = deckOf(cur.deckId);
    const a = deck?.d.answer;
    body = (
      <div className="h-full overflow-y-auto scroll px-4 sm:px-8 py-8">
        {deck && a ? (
          [
            <Overview key="ov" d={deck.d} a={a} />,
            <Docs key="docs" a={a} related={deck.d.related} toast={toast} />,
            <Workflow key="wf" d={deck.d} a={a} />,
            <Insights key="ins" a={a} />,
            <Plan key="plan" d={deck.d} a={a} toast={toast} />,
          ][cur.part - 1]
        ) : (
          <p className="text-white/50">This deck has no answer yet.</p>
        )}
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col relative">
      <StarfieldOCluster isExpanded={expanded} dim={!!cur} />
      <div className="relative z-10 flex items-center gap-1 px-2 pt-2">
        <div className="flex-1 min-w-0 flex items-center gap-1 overflow-x-auto scroll" role="tablist">
          {tabs.map((t) => (
            <div
              key={t.id}
              role="tab"
              aria-selected={t.id === active}
              tabIndex={0}
              onClick={() => setActive(t.id)}
              onKeyDown={(e) => e.key === "Enter" && setActive(t.id)}
              className={
                "group shrink-0 max-w-[210px] flex items-center gap-2 pl-3 pr-1.5 py-2 rounded-t-xl text-sm cursor-pointer border border-b-0 transition-colors " +
                (t.id === active ? "bg-white/12 border-white/15 text-white" : "bg-white/[0.04] border-white/5 text-white/55 hover:bg-white/10")
              }
            >
              {t.kind === "deck" ? (
                <Ic n="deck" s={14} c="shrink-0 text-sky-300" />
              ) : t.kind === "workspace" ? (
                <Ic n="grid" s={14} c="shrink-0 text-sky-300" />
              ) : (
                <span className="w-2 h-2 rounded-full shrink-0" style={{ background: t.color }} />
              )}
              <span className="truncate">
                {t.kind === "part"
                  ? short(deckOf(t.deckId)?.d.q ?? "", 10) + " · " + t.title
                  : t.title}
              </span>
              <button
                aria-label={"Close " + t.title}
                onClick={(e) => close(t.id, e)}
                className="w-6 h-6 rounded-full flex items-center justify-center hover:bg-white/15 text-white/50 hover:text-white"
              >
                <Ic n="x" s={13} />
              </button>
            </div>
          ))}
          <button
            onClick={() => {
              setActive(null);
              setExpanded(false);
            }}
            aria-label="New search"
            className={"shrink-0 w-8 h-8 rounded-full flex items-center justify-center hover:bg-white/10 " + (!cur ? "bg-white/10 text-sky-300" : "text-white/60")}
          >
            <Ic n="plus" s={16} />
          </button>
        </div>
        <div className="shrink-0 flex items-center gap-2 pl-2 text-sm">
          {signedIn ? (
            <>
              <span className="hidden sm:inline text-white/60 truncate max-w-[160px]" title="your workspace">
                {me?.company.name} · {me?.user?.role}
              </span>
              <button onClick={openWorkspace} className="px-3 py-1.5 rounded-full bg-white/10 hover:bg-white/20">Workspace</button>
              <button onClick={doLogout} className="px-3 py-1.5 rounded-full text-white/60 hover:bg-white/10">Sign out</button>
            </>
          ) : (
            <>
              <span className="hidden sm:inline text-[11px] uppercase tracking-wider text-white/40 border border-white/15 rounded-full px-2.5 py-0.5">demo workspace</span>
              <button onClick={() => setAuthOpen(true)} className="px-3 py-1.5 rounded-full bg-white/10 hover:bg-white/20">Sign in</button>
            </>
          )}
        </div>
      </div>
      <div className="relative z-10 flex-1 min-h-0 border-t border-white/10" key={active || "home"}>
        {body}
      </div>
      {msg && (
        <div className="fixed z-30 left-1/2 -translate-x-1/2 bottom-6 glass rounded-full px-5 py-2.5 text-sm pop bg-[#0b1030]/80">{msg}</div>
      )}
      {authOpen && (
        <AuthDialog
          onClose={() => setAuthOpen(false)}
          onDone={async () => {
            setAuthOpen(false);
            setTabs([]);
            setActive(null);
            setExpanded(false);
            await refreshSession();
            toast("Signed in");
          }}
        />
      )}
    </div>
  );
}
