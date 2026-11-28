import { useEffect, useRef, useState } from "react";
import type { Role } from "../types";
import AnimatedSearchIcon from "./AnimatedSearchIcon";
import DateSelector from "./DateSelector";
import RoleSelector from "./RoleSelector";

interface Props {
  expanded: boolean;
  onExpand: () => void;
  question: string;
  onQuestion: (q: string) => void;
  role: Role;
  onRole: (r: Role) => void;
  roleLocked?: boolean;
  asOf: string;
  onAsOf: (d: string) => void;
  busy: boolean;
  onSubmit: () => void;
  compact?: boolean;
  examples?: string[];
  onExample?: (q: string) => void;
  onGoWorkspace?: () => void;
}

export default function SearchInterface(p: Props) {
  const input = useRef<HTMLTextAreaElement>(null);
  const [attachOpen, setAttachOpen] = useState(false);

  useEffect(() => {
    if (p.expanded) {
      const t = window.setTimeout(() => input.current?.focus(), 380);
      return () => window.clearTimeout(t);
    }
  }, [p.expanded]);

  useEffect(() => {
    const el = input.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(Math.max(el.scrollHeight, 56), 140)}px`;
  }, [p.question, p.expanded]);

  const tooShort = p.question.trim().length < 4;

  return (
    <div className={`search ${p.expanded ? "open" : "closed"}`}>
      <div className="search-bar">
        {!p.expanded ? (
          <button type="button" className="search-orb" onClick={p.onExpand} aria-label="Open search">
            <AnimatedSearchIcon />
          </button>
        ) : (
          <>
            <span className="search-lead" aria-hidden="true">
              <AnimatedSearchIcon size={18} />
            </span>
            <textarea
              ref={input}
              className="search-input"
              rows={1}
              value={p.question}
              placeholder="Ask anything about your organisation…"
              aria-label="Question"
              onChange={(e) => p.onQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (!tooShort && !p.busy) p.onSubmit();
                }
              }}
            />
            <div className="attach">
              <button
                type="button" className="icon-btn" aria-expanded={attachOpen}
                aria-label="Where does the data come from?"
                onClick={() => setAttachOpen((v) => !v)}
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                     strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="m21 11-8.6 8.6a5 5 0 0 1-7-7L14 4a3.5 3.5 0 0 1 5 5l-8.6 8.6a2 2 0 0 1-3-3L15 7" />
                </svg>
              </button>
              {attachOpen && (
                <div className="popover" role="note">
                  <b>Where the answers come from</b>
                  <p>
                    A workbook ingested into SQLite — the organiser&apos;s dataset, or your
                    own upload. Every answer cites record ids you can check.
                  </p>
                  {p.onGoWorkspace && (
                    <p>
                      <button type="button" className="ghost-btn sm" onClick={p.onGoWorkspace}>
                        Open Workspace →
                      </button>
                    </p>
                  )}
                </div>
              )}
            </div>
            <button
              type="button" className="submit" disabled={p.busy || tooShort}
              onClick={p.onSubmit} aria-label="Search"
            >
              {p.busy ? <span className="spinner" aria-hidden="true" /> : "Ask"}
            </button>
          </>
        )}
      </div>

      {p.expanded && !p.compact && (
        <div className="search-controls">
          {p.roleLocked ? (
            <span className="access-note">
              Viewing as <b>{p.role}</b> — set by your account.
            </span>
          ) : (
            <RoleSelector role={p.role} onChange={p.onRole} showAccess />
          )}
          <DateSelector value={p.asOf} onChange={p.onAsOf} />
        </div>
      )}

      {p.expanded && p.examples && p.onExample && !p.compact && (
        <ul className="examples" aria-label="Example questions">
          {p.examples.map((q) => (
            <li key={q}>
              <button type="button" onClick={() => p.onExample?.(q)}>{q}</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
