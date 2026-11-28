import { useEffect, useState } from "react";
import type { Answer, Citation, RelatedHit } from "../types";
import { shortId } from "../types";
import { approvedCitations, lens, PARTS, VERDICT, withheldCount } from "../lib";
import { Card, Chip, H, Ic, short, type Tone } from "./ui";

export interface DeckData {
  q: string;
  role: string; // the job title picked in the UI
  asOf: string;
  status: "loading" | "done" | "error";
  answer?: Answer;
  related?: RelatedHit[];
  error?: string;
}

type Toast = (m: string) => void;

const statusTone = (s: string): Tone => {
  const k = s.toLowerCase();
  if (k === "approved" || k === "ratified") return "green";
  if (k === "draft" || k === "unapproved") return "amber";
  if (k === "rejected" || k === "superseded") return "rose";
  return "slate";
};

export function DeckCard({
  d,
  onOpen,
  opened,
  onRetry,
}: {
  d: DeckData;
  onOpen: () => void;
  opened: boolean;
  onRetry: () => void;
}) {
  const a = d.answer;
  const n = a ? a.citations.length + a.rejected.length : 0;
  return (
    <div className="h-full flex flex-col items-center justify-center px-4 enter">
      <p className="text-sm text-white/50 mb-6">
        {d.status === "loading" && "Resolving from the claim ledger…"}
        {d.status === "error" && "The backend could not answer"}
        {d.status === "done" && `1 deck assembled from ${n} cited record${n === 1 ? "" : "s"} for “${short(d.q, 40)}”`}
      </p>
      <button
        onClick={d.status === "error" ? onRetry : onOpen}
        disabled={d.status === "loading"}
        className="deck relative w-[min(560px,92vw)] text-left disabled:cursor-progress"
        aria-label="Open 5-part deck"
      >
        <div className="absolute inset-x-6 -bottom-3 h-full rounded-3xl bg-white/5 border border-white/10" />
        <div className="absolute inset-x-3 -bottom-1.5 h-full rounded-3xl bg-white/[0.07] border border-white/10" />
        <div className="relative glass rounded-3xl overflow-hidden glow">
          <div
            className="h-44 sm:h-52 p-6 flex flex-col justify-between relative"
            style={{
              background:
                "radial-gradient(120% 90% at 85% 0%,rgba(167,139,250,.45),transparent 60%),radial-gradient(90% 90% at 0% 100%,rgba(125,211,252,.35),transparent 60%)",
            }}
          >
            <div className="flex gap-2 flex-wrap">
              <Chip tone="violet">{d.role}</Chip>
              {a && <Chip tone={VERDICT[a.verdict].tone}>{VERDICT[a.verdict].label}</Chip>}
            </div>
            <h2 className="text-2xl sm:text-3xl font-semibold leading-tight">{short(d.q, 60)}</h2>
            <div className="absolute right-5 top-5 flex gap-1">
              {PARTS.map(([, c], i) => (
                <span key={i} className="w-1.5 h-6 rounded-full" style={{ background: c, opacity: 0.8 }} />
              ))}
            </div>
          </div>
          <div className="p-5 flex items-center justify-between gap-3">
            <div className="text-sm text-white/60 min-w-0">
              {d.status === "error" ? (
                <span className="text-rose-300">{d.error}</span>
              ) : (
                "Overview · Docs · Workflow · Insights · Action plan"
              )}
            </div>
            <span className="shrink-0 px-4 py-2 rounded-full bg-gradient-to-r from-sky-300 to-violet-400 text-[#050816] text-sm font-medium">
              {d.status === "loading"
                ? "Resolving…"
                : d.status === "error"
                  ? "Try again"
                  : opened
                    ? "Go to deck"
                    : "Click to Open 5-Part Deck"}
            </span>
          </div>
        </div>
      </button>
    </div>
  );
}

export function Overview({ d, a }: { d: DeckData; a: Answer }) {
  const L = lens(d.role);
  const v = VERDICT[a.verdict];
  const wh = withheldCount(a);
  return (
    <div className="enter max-w-5xl mx-auto">
      <H sub={`Answered as ${a.role ?? d.role} · as of ${(a.as_of ?? d.asOf).slice(0, 10)}`}>{d.q}</H>
      <div className="grid md:grid-cols-3 gap-4">
        <Card className="md:col-span-2">
          <div className="flex flex-wrap gap-2 mb-3">
            <Chip tone={v.tone}>{v.label}</Chip>
            {a.attribute && <Chip>{a.attribute}</Chip>}
            {a.project_id && <Chip tone="sky">{shortId(a.project_id)}</Chip>}
            <Chip>confidence {a.confidence.toFixed(2)}</Chip>
          </div>
          {a.value && <div className="text-3xl font-light mb-2">{a.value}</div>}
          <p className="text-white/80 leading-relaxed">{a.text}</p>
          {a.previous_value && (
            <p className="text-sm text-white/50 mt-2">
              Replaces <s>{a.previous_value}</s>
            </p>
          )}
          {a.reason && <p className="text-sm text-white/50 mt-2">{a.reason}</p>}
          <div className="mt-4 rounded-xl bg-white/5 p-3 text-sm">
            <div className="text-white/80 mb-1">How a {d.role} sees this</div>
            <div className="text-white/50">{L.view}</div>
          </div>
        </Card>
        <Card>
          <h3 className="font-medium mb-3">Trust summary</h3>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-white/60">Authority</span>
              <Chip tone="green">{approvedCitations(a).length} approved</Chip>
            </div>
            <div className="flex justify-between">
              <span className="text-white/60">Rejected</span>
              <Chip tone={a.rejected.length ? "amber" : "slate"}>{a.rejected.length} record{a.rejected.length === 1 ? "" : "s"}</Chip>
            </div>
            <div className="flex justify-between">
              <span className="text-white/60">Restricted</span>
              <Chip tone={wh ? "sky" : "slate"}>{wh} withheld</Chip>
            </div>
            <div className="flex justify-between">
              <span className="text-white/60">Parser</span>
              <Chip>{a.intent.parser ?? "n/a"}</Chip>
            </div>
          </div>
        </Card>
      </div>
      <Card className="mt-4">
        <h3 className="font-medium mb-4">Context behind the decision</h3>
        {a.timeline.length === 0 ? (
          <p className="text-sm text-white/50">No earlier decisions are recorded for this question.</p>
        ) : (
          <ol className="relative border-l border-white/15 ml-2 space-y-5">
            {a.timeline.map((t, i) => (
              <li key={`${t.record_id}-${i}`} className="pl-5 relative">
                <span className="absolute -left-[5px] top-1.5 w-2.5 h-2.5 rounded-full bg-sky-300" />
                <div className="text-xs text-white/40">
                  {t.at.slice(0, 10)} · {shortId(t.record_id)} · {t.status}
                </div>
                <div className="text-white/80">{t.value ?? "no value"}</div>
                {t.reason && <div className="text-sm text-white/50">{t.reason}</div>}
              </li>
            ))}
          </ol>
        )}
      </Card>
      {(a.rejected.length > 0 || a.verdict === "uncertain") && (
        <Card className="mt-4 border-rose-400/30">
          <h3 className="font-medium text-rose-200 mb-1">Conflicting information</h3>
          <p className="text-sm text-white/65">
            {a.verdict === "uncertain"
              ? "Records disagree and none is approved, so the system will not state a value."
              : "These records were set aside in favour of the approved one."}
          </p>
          <ul className="mt-2 space-y-1 text-sm text-white/55">
            {a.rejected.slice(0, 4).map((c, i) => (
              <li key={i}>
                <span className="font-mono text-white/70">{shortId(c.record_id)}</span> · {c.status}: “{short(c.quote || "", 110)}”
              </li>
            ))}
          </ul>
        </Card>
      )}
      {a.ask_whom.length > 0 && (
        <Card className="mt-4">
          <h3 className="font-medium mb-3">Who to ask</h3>
          <ul className="space-y-2 text-sm">
            {a.ask_whom.map((p) => (
              <li key={p.person_id}>
                <span className="text-white/90">{p.name}</span>{" "}
                <span className="text-white/45">· {p.role}, {p.team}</span>
                <div className="text-white/50">{p.why}</div>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

function RecordCard({ c, rejected, toast }: { c: Citation; rejected?: boolean; toast: Toast }) {
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center text-violet-300 shrink-0">
          <Ic n="file" />
        </div>
        <div className="min-w-0">
          <div className="font-medium leading-snug break-words">“{c.quote || "no quote"}”</div>
          <div className="text-xs text-white/45 mt-0.5">
            <span title={c.record_id}>{shortId(c.record_id)}</span> · {c.kind}
          </div>
        </div>
      </div>
      <div className="flex flex-wrap gap-1.5">
        <Chip tone={statusTone(c.status)}>{c.status}</Chip>
        <Chip tone={rejected ? "rose" : "sky"}>{c.role_in_answer}</Chip>
      </div>
      <div className="mt-auto">
        <button
          onClick={() => {
            try {
              void navigator.clipboard.writeText(c.record_id);
            } catch {
              /* clipboard can be blocked */
            }
            toast("Copied " + c.record_id);
          }}
          className="px-3 py-1.5 rounded-full bg-white/10 hover:bg-white/20 text-sm flex items-center gap-1.5"
        >
          <Ic n="copy" s={14} />
          Copy record ID
        </button>
      </div>
    </Card>
  );
}

export function Docs({ a, related, toast }: { a: Answer; related?: RelatedHit[]; toast: Toast }) {
  const wh = withheldCount(a);
  const cited = new Set([...a.citations, ...a.rejected].map((c) => c.record_id));
  const more = (related ?? []).filter((h) => !cited.has(h.record_id));
  return (
    <div className="enter max-w-5xl mx-auto">
      <H sub="The records behind this answer, with their status and the quote that was used.">Documents and assets</H>
      {a.citations.length + a.rejected.length === 0 && wh === 0 && (
        <p className="text-white/50">No records were cited for this question.</p>
      )}
      <div className="grid sm:grid-cols-2 gap-4">
        {a.citations.map((c, i) => <RecordCard key={"c" + i} c={c} toast={toast} />)}
        {a.rejected.map((c, i) => <RecordCard key={"r" + i} c={c} rejected toast={toast} />)}
        {wh > 0 && (
          <Card className="flex flex-col gap-3">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center text-violet-300 shrink-0">
                <Ic n="lock" />
              </div>
              <div>
                <div className="font-medium">{wh} record{wh === 1 ? "" : "s"} withheld</div>
                <div className="text-xs text-white/45 mt-0.5">Not visible to the {a.role} role.</div>
              </div>
            </div>
            <Chip tone="violet"><Ic n="lock" s={11} />Restricted</Chip>
          </Card>
        )}
      </div>
      {more.length > 0 && (
        <>
          <h3 className="font-medium mt-8 mb-1">Related records</h3>
          <p className="text-sm text-white/50 mb-4 max-w-2xl">
            Found by text search across what this role may read. Context only: the answer above comes from the approved record, not from these.
          </p>
          <div className="grid sm:grid-cols-2 gap-4">
            {more.map((h) => (
              <Card key={h.record_id} className="flex flex-col gap-2">
                <div className="font-medium leading-snug break-words">{h.title || shortId(h.record_id)}</div>
                <div className="text-sm text-white/60 break-words">{h.snippet}</div>
                <div className="flex flex-wrap gap-1.5 mt-auto pt-1">
                  <Chip tone={statusTone(h.status)}>{h.status}</Chip>
                  <Chip>{h.kind}</Chip>
                  <Chip tone="sky">{shortId(h.record_id)}</Chip>
                  <Chip>match {Math.round(h.score * 100)}%</Chip>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

export function Workflow({ d, a }: { d: DeckData; a: Answer }) {
  const L = lens(d.role);
  const [done, setDone] = useState<Record<number, boolean>>({});
  return (
    <div className="enter max-w-3xl mx-auto">
      <H sub="Tick each step as you go. Every step names the reason behind it.">{d.role} workflow</H>
      <div className="space-y-3">
        {L.steps.map(([t, w], i) => (
          <button
            key={i}
            onClick={() => setDone({ ...done, [i]: !done[i] })}
            className="w-full text-left glass rounded-2xl p-4 flex gap-4 items-start hover:bg-white/10 transition-colors"
          >
            <span className={"mt-0.5 w-8 h-8 shrink-0 rounded-full flex items-center justify-center text-sm border " + (done[i] ? "bg-emerald-400 text-[#050816] border-emerald-400" : "border-white/25 text-white/60")}>
              {done[i] ? <Ic n="check" s={16} /> : i + 1}
            </span>
            <span>
              <span className={"block font-medium " + (done[i] ? "line-through text-white/40" : "")}>{t}</span>
              <span className="block text-sm text-white/55 mt-0.5">{w}</span>
            </span>
          </button>
        ))}
      </div>
      {a.ask_whom.length > 0 && (
        <p className="text-sm text-white/50 mt-4">If you are stuck, ask {a.ask_whom[0].name} ({a.ask_whom[0].role}).</p>
      )}
    </div>
  );
}

export function Insights({ a }: { a: Answer }) {
  const total = a.citations.length + a.rejected.length;
  const M: [string, string, number, string][] = [
    ["Confidence", Math.round(a.confidence * 100) + "%", a.confidence * 100, "#6ee7b7"],
    ["Evidence approved", `${approvedCitations(a).length} of ${total}`, total ? (approvedCitations(a).length / total) * 100 : 0, "#7dd3fc"],
    ["Rejected records", String(a.rejected.length), Math.min(100, a.rejected.length * 25), "#fda4af"],
    ["Latency", `${Math.round(a.latency_ms)} ms`, Math.min(100, a.latency_ms / 5), "#fcd34d"],
  ];
  const [g, setG] = useState(0);
  useEffect(() => {
    const t = setTimeout(() => setG(1), 80);
    return () => clearTimeout(t);
  }, []);
  const pos: [number, number][] = [[70, 40], [330, 40], [40, 150], [360, 150], [200, 205]];
  const nodes = [
    ...a.citations.map((c) => ({ id: c.record_id, bad: false })),
    ...a.rejected.map((c) => ({ id: c.record_id, bad: true })),
  ].slice(0, 5);
  const notes = [
    a.intent.kind ? `Question was read as "${a.intent.kind}" by the ${a.intent.parser ?? "resolver"} parser.` : null,
    ...Object.entries(a.check ?? {}).filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`),
    withheldCount(a) ? `${withheldCount(a)} record(s) were withheld from this role.` : null,
    a.reason,
  ].filter(Boolean) as string[];
  return (
    <div className="enter max-w-5xl mx-auto">
      <H sub="How well the records cover this question, and how far to trust the answer.">Key data and insights</H>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {M.map(([l, v, p, c]) => (
          <Card key={l}>
            <div className="text-sm text-white/55">{l}</div>
            <div className="text-3xl font-light mt-1">{v}</div>
            <div className="h-1.5 rounded-full bg-white/10 mt-4 overflow-hidden">
              <div className="bar h-full rounded-full" style={{ width: g ? p + "%" : "0%", background: c }} />
            </div>
          </Card>
        ))}
      </div>
      <div className="grid md:grid-cols-2 gap-4 mt-4">
        <Card>
          <h3 className="font-medium mb-2">How the records connect</h3>
          <svg viewBox="0 0 400 250" className="w-full" role="img" aria-label="Cited records around the answer">
            {nodes.map((n, i) => (
              <line key={i} x1="200" y1="115" x2={pos[i][0]} y2={pos[i][1]} stroke={n.bad ? "#fda4af" : "rgba(255,255,255,.25)"} strokeDasharray={n.bad ? "4 4" : "0"} />
            ))}
            <circle cx="200" cy="115" r="30" fill="rgba(125,211,252,.18)" stroke="#7dd3fc" style={{ animation: "pulse 3s infinite" }} />
            <text x="200" y="119" textAnchor="middle" fontSize="11" fill="#e6e9f5">Answer</text>
            {nodes.map((n, i) => (
              <g key={i}>
                <circle cx={pos[i][0]} cy={pos[i][1]} r="8" fill={n.bad ? "#fda4af" : "#a78bfa"} />
                <text x={pos[i][0]} y={pos[i][1] + (pos[i][1] > 180 ? 22 : -14)} textAnchor="middle" fontSize="11" fill="rgba(230,233,245,.75)">
                  {shortId(n.id)}
                </text>
              </g>
            ))}
          </svg>
          <p className="text-xs text-white/45">Dashed red line marks a rejected record.</p>
        </Card>
        <Card>
          <h3 className="font-medium mb-3">Notes</h3>
          <ul className="space-y-3 text-sm text-white/70">
            {notes.length === 0 && <li>Nothing else to flag for this answer.</li>}
            {notes.map((n, i) => <li key={i}>{n}</li>)}
          </ul>
        </Card>
      </div>
    </div>
  );
}

export function Plan({ d, a, toast }: { d: DeckData; a: Answer; toast: Toast }) {
  const rej = a.rejected.slice(0, 2).map((c) => shortId(c.record_id)).join(", ");
  const items = [
    a.verdict === "answer" && a.value
      ? `Use ${a.value}${a.attribute ? ` as the current ${a.attribute}` : ""}`
      : a.verdict === "uncertain"
        ? "Do not state a value yet: get the disputed records resolved"
        : a.verdict === "refuse"
          ? "Request access from the owner before relying on this"
          : "Rephrase the question or find the owner of this topic",
    `Cite ${approvedCitations(a).length || "the"} approved record${approvedCitations(a).length === 1 ? "" : "s"} when you share it`,
    a.rejected.length ? `Tell the owners of the rejected records (${rej}) so they are fixed` : null,
    a.ask_whom.length ? `Ask ${a.ask_whom[0].name} (${a.ask_whom[0].role}) to confirm` : null,
    `Brief the ${d.role} group on the verified answer`,
    "Record the decision and its reason",
  ].filter(Boolean) as string[];
  const [c, setC] = useState<Record<number, boolean>>({});
  const n = Object.values(c).filter(Boolean).length;
  const summary = `${d.q} (${d.role})\n${a.text}\n` + items.map((x, i) => (c[i] ? "[x] " : "[ ] ") + x).join("\n");
  const copy = (t: string, m: string) => {
    try {
      void navigator.clipboard.writeText(t);
    } catch {
      /* clipboard can be blocked */
    }
    toast(m);
  };
  return (
    <div className="enter max-w-3xl mx-auto">
      <H sub="Next steps and a summary you can pass on.">Action plan and conclusion</H>
      <Card>
        <div className="flex justify-between text-sm mb-2">
          <span className="text-white/60">Progress</span>
          <span>{n} of {items.length}</span>
        </div>
        <div className="h-1.5 rounded-full bg-white/10 overflow-hidden mb-4">
          <div className="bar h-full rounded-full bg-emerald-300" style={{ width: (n / items.length) * 100 + "%" }} />
        </div>
        <div className="space-y-1">
          {items.map((x, i) => (
            <button key={i} onClick={() => setC({ ...c, [i]: !c[i] })} className="w-full text-left flex items-center gap-3 px-2 py-2.5 rounded-xl hover:bg-white/5">
              <span className={"w-5 h-5 shrink-0 rounded-md border flex items-center justify-center " + (c[i] ? "bg-emerald-300 border-emerald-300 text-[#050816]" : "border-white/30")}>
                {c[i] && <Ic n="check" s={13} />}
              </span>
              <span className={c[i] ? "line-through text-white/40" : ""}>{x}</span>
            </button>
          ))}
        </div>
      </Card>
      <Card className="mt-4">
        <h3 className="font-medium mb-1">Conclusion</h3>
        <p className="text-sm text-white/65">{a.text}</p>
        <div className="flex flex-wrap gap-2 mt-4">
          <button onClick={() => copy(summary, "Summary copied")} className="px-4 py-2 rounded-full bg-gradient-to-r from-sky-300 to-violet-400 text-[#050816] text-sm font-medium flex items-center gap-2">
            <Ic n="copy" s={15} />Copy summary
          </button>
          <button onClick={() => copy(location.href, "Link copied")} className="px-4 py-2 rounded-full bg-white/10 hover:bg-white/20 text-sm flex items-center gap-2">
            <Ic n="link" s={15} />Share link
          </button>
        </div>
      </Card>
    </div>
  );
}
