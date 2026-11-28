import type { Answer, Project, Role, SuggestionGroup } from "./types";

// Same-origin by default: the bundle is served by the API itself at /ui,
// and the Vite dev server proxies the same paths to :8000.
const BASE = (import.meta.env.VITE_API as string) ?? "";

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return (await res.json()) as T;
}

export const ask = (
  question: string,
  role: Role,
  asOf: string,
  extra: { narrate?: boolean } = {},
): Promise<Answer> =>
  json<Answer>("/ask", {
    method: "POST",
    body: JSON.stringify({ question, role, as_of: `${asOf}T09:00:00`, ...extra }),
  });

export const getProjects = () => json<{ projects: Project[] }>("/projects");
export const getSuggestions = () => json<{ groups: SuggestionGroup[] }>("/questions");
export const getHealth = () =>
  json<{ ok: boolean; records: number; claims: number; model: string }>("/health");
export const getBench = () =>
  json<{ summary: Record<string, number> }>("/bench");
