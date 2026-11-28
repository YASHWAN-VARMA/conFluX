/**
 * A 40-line router. No dependency, no hash: the API serves index.html for any
 * /ui/* path, so clean URLs like /ui/login survive a refresh.
 */
import { useCallback, useEffect, useState } from "react";

const BASE = (import.meta.env.BASE_URL || "/ui/").replace(/\/$/, "");

export function currentPath(): string {
  const p = window.location.pathname;
  const rest = p.startsWith(BASE) ? p.slice(BASE.length) : p;
  return rest === "" || rest === "/" ? "/" : rest;
}

export function navigate(to: string, opts: { replace?: boolean } = {}): void {
  const target = `${BASE}${to === "/" ? "/" : to}`;
  if (window.location.pathname + window.location.search === target) return;
  if (opts.replace) window.history.replaceState({}, "", target);
  else window.history.pushState({}, "", target);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

export function useRoute() {
  const [path, setPath] = useState(currentPath);
  const [query, setQuery] = useState(() => new URLSearchParams(window.location.search));

  useEffect(() => {
    const onPop = () => {
      setPath(currentPath());
      setQuery(new URLSearchParams(window.location.search));
      window.scrollTo(0, 0);
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const go = useCallback((to: string) => navigate(to), []);
  return { path, query, go };
}
