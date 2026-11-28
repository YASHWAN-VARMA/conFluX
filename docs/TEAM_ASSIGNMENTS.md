# Team Assignments and File Ownership

Five people work on one product. This document defines ownership to reduce collisions. Update member names if desired, but preserve clear ownership boundaries.

## Junior 1 — Frontend foundation
Owns:
- `frontend/src/App.*`
- `frontend/src/main.*`
- `frontend/src/layout/**`
- `frontend/src/pages/Dashboard*`
Responsibilities:
- React app shell, navigation, dashboard layout and shared page structure.
- Set up routing if agreed.
- Use mock data matching `API_CONTRACT.md` until backend is ready.

## Junior 2 — Frontend features
Owns:
- `frontend/src/components/upload/**`
- `frontend/src/components/chat/**`
- `frontend/src/components/evidence/**`
- `frontend/src/pages/Documents*`
- `frontend/src/pages/Ask*`
Responsibilities:
- Document upload UI, document list presentation, question/answer UI, citations, conflicts and evidence display.
- Use mock data matching `API_CONTRACT.md` until backend is ready.

## Frontend coordination
Both juniors work in `frontend/`, so they must not edit the same files at the same time. Junior 1 owns the app shell/layout; Junior 2 owns feature components/pages listed above. Agree component props and shared CSS conventions before integration. If a shared file needs modification, nominate one owner for that change.

## Senior 1 — Backend, APIs and database
Owns:
- `backend/**`
- `docs/API_CONTRACT.md`
- `docs/DATABASE_SCHEMA.md`
Responsibilities:
- Express server, routes, validation, persistence, API orchestration and server-side access checks.
- Maintain the API/database contracts.
- Provide mock or working endpoints for frontend integration.

## Senior 2 — Document processing, AI and retrieval
Owns:
- `document-processing/**`
- `ai-retrieval/**`
Responsibilities:
- PDF/TXT extraction, chunking and source provenance.
- Retrieval, evidence ranking, grounded answer generation, insufficient-evidence and conflict handling.
- Agree stable JSON interfaces with Senior 1 before coding.

## Senior 3 — Integration, QA, debugging and deployment
Owns:
- `tests/**`
- `demo/**`
Responsibilities:
- Prepare fictional sample documents and expected answers.
- Test each module as it becomes available.
- Run end-to-end tests for upload, question answering, citations, missing evidence, conflicts, chronology and permissions.
- Report reproducible bugs to the relevant owner.
- Coordinate integration, deployment and demo readiness.
- Do not independently rewrite production code owned by other members; coordinate fixes with the owner.

## Shared files
`AGENTS.md`, `.agents/**`, `README.md`, `docs/ARCHITECTURE.md`, `.gitignore`, `.env.example`, root manifests and lockfiles are shared. The integration lead coordinates changes; the relevant contract owner approves contract changes.

## Handoff checklist
Each member reports:
1. What works.
2. Files changed.
3. How to run it.
4. Tests performed and results.
5. Required environment variables/dependencies.
6. Known limitations and integration needs.
