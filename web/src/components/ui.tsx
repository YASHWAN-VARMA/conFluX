import type { ReactNode } from "react";

const P: Record<string, string> = {
  search: "M21 21l-4.3-4.3M11 18a7 7 0 100-14 7 7 0 000 14z",
  clip: "M21 11l-8.6 8.6a5 5 0 01-7-7L14 4a3.3 3.3 0 014.7 4.7l-8.5 8.5a1.7 1.7 0 01-2.4-2.4L15 7",
  chev: "M6 9l6 6 6-6",
  x: "M6 6l12 12M18 6L6 18",
  plus: "M12 5v14M5 12h14",
  lock: "M7 11V8a5 5 0 0110 0v3M6 11h12v9H6z",
  check: "M5 12.5l4.5 4.5L19 7",
  file: "M7 3h7l5 5v13H7zM14 3v5h5",
  link: "M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3A4 4 0 0011 18.7l1-1",
  copy: "M9 9h11v11H9zM5 15V4h11",
  deck: "M4 6h16v11H4zM8 21h8M12 17v4",
  grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
};

export const Ic = ({ n, s = 18, c = "" }: { n: string; s?: number; c?: string }) => (
  <svg width={s} height={s} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className={c}>
    <path d={P[n]} />
  </svg>
);

const TONES = {
  slate: "bg-white/10 text-white/70",
  green: "bg-emerald-400/15 text-emerald-300",
  amber: "bg-amber-400/15 text-amber-300",
  rose: "bg-rose-400/15 text-rose-300",
  sky: "bg-sky-400/15 text-sky-300",
  violet: "bg-violet-400/15 text-violet-300",
};
export type Tone = keyof typeof TONES;

export function Chip({ children, tone = "slate" }: { children: ReactNode; tone?: Tone }) {
  return (
    <span className={"inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs " + TONES[tone]}>
      {children}
    </span>
  );
}

export const Card = ({ children, className = "" }: { children: ReactNode; className?: string }) => (
  <div className={"glass rounded-2xl p-5 " + className}>{children}</div>
);

export const H = ({ children, sub }: { children: ReactNode; sub?: string }) => (
  <div className="mb-5">
    <h2 className="text-xl sm:text-2xl font-light tracking-tight">{children}</h2>
    {sub && <p className="text-sm text-white/50 mt-1 max-w-2xl">{sub}</p>}
  </div>
);

export const short = (s: string, n = 20) => (s.length > n ? s.slice(0, n) + "…" : s);
