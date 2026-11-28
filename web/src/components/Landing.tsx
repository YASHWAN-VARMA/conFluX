import { useEffect, useRef, useState } from "react";
import { DEFAULT_ASOF, UI_ROLES } from "../lib";
import { Ic } from "./ui";

export interface SearchRequest {
  q: string;
  role: string;
  asOf: string;
}

export default function Landing({
  onSearch,
  open,
  setOpen,
  onAttach,
  attachBusy,
  initial,
}: {
  onSearch: (r: SearchRequest) => void;
  open: boolean;
  setOpen: (v: boolean) => void;
  /** workbook upload; the parent decides whether the user may do it */
  onAttach: (file: File) => void;
  attachBusy: boolean;
  initial?: { q?: string; role?: string; asOf?: string };
}) {
  const [q, setQ] = useState(initial?.q ?? "");
  const [role, setRole] = useState<string | null>(initial?.role ?? null);
  const [asOf, setAsOf] = useState(initial?.asOf ?? DEFAULT_ASOF);
  const [menu, setMenu] = useState(false);
  const [roles, setRoles] = useState<string[]>([...UI_ROLES]);
  const [custom, setCustom] = useState("");
  const [err, setErr] = useState(false);
  const inp = useRef<HTMLInputElement>(null);
  const fi = useRef<HTMLInputElement>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) {
      const t = setTimeout(() => inp.current?.focus(), 450);
      return () => clearTimeout(t);
    }
  }, [open]);

  useEffect(() => {
    const f = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setMenu(false);
    };
    document.addEventListener("mousedown", f);
    return () => document.removeEventListener("mousedown", f);
  }, []);

  const submit = () => {
    if (q.trim().length < 4) {
      setErr(true);
      inp.current?.focus();
      return;
    }
    onSearch({ q: q.trim(), role: role || "Employee", asOf });
  };

  const addRole = () => {
    const r = custom.trim();
    if (!r) return;
    if (!roles.includes(r)) setRoles([...roles, r]);
    setRole(r);
    setCustom("");
    setMenu(false);
  };

  const fade = {
    opacity: open ? 1 : 0,
    pointerEvents: open ? ("auto" as const) : ("none" as const),
    transition: "opacity .35s ease " + (open ? ".35s" : "0s"),
  };

  return (
    <div className="h-full flex flex-col items-center justify-center px-3 enter">
      <div
        className="mb-10 text-center"
        style={{
          opacity: open ? 1 : 0,
          transform: open ? "none" : "translateY(10px)",
          transition: "all .6s ease .2s",
        }}
      >
        <h1 className="text-2xl sm:text-4xl font-light tracking-tight">
          Ask what your organization already knows
        </h1>
        <p className="mt-3 text-sm text-white/50">
          Every answer shows its source, owner, freshness and who can see it.
        </p>
      </div>
      <div
        ref={box}
        data-ring-anchor
        className="relative glass glow rounded-full h-[72px]"
        style={{
          width: open ? "min(880px,94vw)" : "72px",
          transition: "width .7s cubic-bezier(.65,0,.25,1)",
        }}
      >
        <button
          aria-label="Open search"
          onClick={() => setOpen(true)}
          className="absolute inset-0 rounded-full flex items-center justify-center hover:scale-110 transition-transform text-sky-200"
          style={{
            opacity: open ? 0 : 1,
            pointerEvents: open ? "none" : "auto",
            transition: "opacity .25s, transform .3s",
          }}
        >
          <Ic n="search" s={28} />
        </button>
        <div className="absolute inset-0 flex items-center gap-1.5 sm:gap-2 pl-4 sm:pl-6 pr-2.5" style={fade}>
          <input
            ref={inp}
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setErr(false);
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter") submit();
              else if (e.key === "Escape") {
                setOpen(false);
                setMenu(false);
              }
            }}
            placeholder="Search your problem statement or topic..."
            aria-label="Search"
            className={
              "search-input flex-1 min-w-0 bg-transparent text-sm sm:text-base placeholder:text-white/35 " +
              (err ? "placeholder:text-rose-300/80" : "")
            }
          />
          <input
            ref={fi}
            type="file"
            accept=".xlsx,.xlsm"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (f) onAttach(f);
            }}
          />
          <button
            onClick={() => fi.current?.click()}
            aria-label="Upload a workbook"
            title="Upload a workbook (.xlsx) to your workspace"
            className="relative w-10 h-10 shrink-0 rounded-full hover:bg-white/10 flex items-center justify-center text-white/70"
          >
            <Ic n="clip" />
            {attachBusy && (
              <span className="absolute top-1 right-1 w-3 h-3 rounded-full bg-emerald-400 border-2 border-[#0b1030] pop" />
            )}
          </button>
          <button
            onClick={() => setMenu(!menu)}
            aria-haspopup="listbox"
            aria-expanded={menu}
            className="h-10 shrink-0 px-3 rounded-full bg-white/10 border border-white/10 hover:bg-white/15 flex items-center gap-1.5 text-sm whitespace-nowrap"
          >
            <span className="max-w-[80px] sm:max-w-[120px] truncate">{role || "Role"}</span>
            <Ic n="chev" s={14} c={"transition-transform " + (menu ? "rotate-180" : "")} />
          </button>
          <button
            onClick={() => {
              setOpen(false);
              setMenu(false);
            }}
            aria-label="Collapse search"
            title="Collapse (Esc)"
            className="hidden sm:flex w-8 h-8 shrink-0 rounded-full hover:bg-white/10 items-center justify-center text-white/50"
          >
            <Ic n="x" s={15} />
          </button>
          <button
            onClick={submit}
            aria-label="Search"
            className="w-12 h-12 shrink-0 rounded-full bg-gradient-to-br from-sky-300 to-violet-400 text-[#050816] flex items-center justify-center hover:scale-105 transition-transform"
          >
            <Ic n="search" s={20} />
          </button>
        </div>
        {menu && open && (
          <div className="absolute right-14 top-[80px] w-56 glass rounded-2xl p-2 z-20 pop bg-[#0b1030]/80" role="listbox">
            {roles.map((r) => (
              <button
                key={r}
                role="option"
                aria-selected={role === r}
                onClick={() => {
                  setRole(r);
                  setMenu(false);
                }}
                className="w-full text-left px-3 py-2 rounded-xl text-sm hover:bg-white/10 flex justify-between items-center"
              >
                {r}
                {role === r && <Ic n="check" s={15} c="text-sky-300" />}
              </button>
            ))}
            <div className="mt-1 pt-2 border-t border-white/10 flex gap-1.5">
              <input
                value={custom}
                onChange={(e) => setCustom(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && addRole()}
                placeholder="Add custom role"
                className="flex-1 min-w-0 bg-white/5 rounded-lg px-2.5 py-1.5 text-sm outline-none placeholder:text-white/30"
              />
              <button
                onClick={addRole}
                aria-label="Add role"
                className="w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 flex items-center justify-center"
              >
                <Ic n="plus" s={15} />
              </button>
            </div>
            <label className="mt-2 pt-2 border-t border-white/10 flex items-center justify-between gap-2 px-1 text-xs text-white/50">
              as of
              <input
                type="date"
                value={asOf}
                onChange={(e) => e.target.value && setAsOf(e.target.value)}
                className="bg-white/5 rounded-lg px-2 py-1 text-sm text-white/80 outline-none [color-scheme:dark]"
              />
            </label>
          </div>
        )}
      </div>
      {open && err && <p className="mt-4 text-sm text-rose-300/90 enter">Type a problem or topic to search (4+ characters).</p>}
    </div>
  );
}
