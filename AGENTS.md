# Shared instructions for all AI coding agents

## Before coding
1. Read this file and the relevant files in `docs/`.
2. Read `docs/TEAM_ASSIGNMENTS.md` and identify the requesting member's team and ownership.
3. Inspect the existing code before creating or changing files.
4. State a brief plan and list the files you intend to modify.

## Team ownership
- Junior 1 and Junior 2 own `frontend/**`.
- Senior 1 owns `backend/**` and maintains API/database contracts.
- Senior 2 owns `document-processing/**` and `ai-retrieval/**`.
- Senior 3 owns `tests/**`, `demo/**`, integration verification and deployment support.
- Do not edit files outside your assigned ownership.
- Do not edit another member's files or overwrite their work.
- Shared root files, configuration, contracts and architecture require approval from the integration lead (Senior 3) and the relevant contract owner (Senior 1).

## Shared contracts
- Treat `docs/API_CONTRACT.md` and `docs/DATABASE_SCHEMA.md` as the source of truth.
- Do not silently change endpoint paths, methods, field names, types, response shapes or error formats.
- Propose contract changes first; get approval and update the documentation before implementing them.
- Use mock data that exactly matches the API contract while a real endpoint is unavailable.

## Engineering rules
- Prefer small, readable, modular changes.
- Follow the existing language, module system, naming and folder conventions.
- Do not add frameworks, services or dependencies without approval.
- Validate inputs and handle errors explicitly.
- Never hardcode API keys, passwords or tokens.
- Keep real `.env` files out of Git; document variable names in `.env.example`.
- Use only fictional demo data.
- Preserve document/page provenance for every evidence passage.
- Never invent answers, quotes, filenames, page numbers or citations.
- Represent missing or contradictory evidence explicitly.
- Enforce access permissions on the server, not only in the UI.

## Git and collaboration
- Do not push, merge, rebase, reset or force-push unless a human explicitly asks.
- Do not commit another member's changes.
- Do not switch branches or rewrite Git history without asking.
- Before finishing, report changed files, behavior, tests run, results, limitations and integration needs.

## Definition of done
A task is complete only when the requested behavior works, relevant tests or reproducible manual checks are provided, the agreed contracts are followed, no unrelated files are changed, and the agent reports its changes.
