# The Missing Context — PS-01

A shared starter repository for a five-person team building an Organizational Memory System.

## Team structure
- Junior 1: Frontend UI and dashboard.
- Junior 2: Frontend components and user workflows.
- Senior 1: Backend, APIs and database.
- Senior 2: Document processing, AI and retrieval.
- Senior 3: Integration, testing, debugging and deployment.

## Product goal
Help authorized users reconstruct what happened, why it happened, who was involved, and what evidence supports an explanation using organizational records.

## Proposed stack
- Frontend: React + Vite
- Backend: Node.js + Express (CommonJS)
- Database: MongoDB
- Document processing: PDF/TXT extraction and chunking
- Retrieval and answering: replaceable, evidence-grounded module

Confirm the stack as a team before implementation. Record approved changes in `docs/ARCHITECTURE.md`.

## Read first
1. `AGENTS.md`
2. `docs/PROJECT_OVERVIEW.md`
3. `docs/ARCHITECTURE.md`
4. `docs/API_CONTRACT.md`
5. `docs/DATABASE_SCHEMA.md`
6. `docs/TEAM_ASSIGNMENTS.md`
7. `docs/WORKFLOW.md`

## Rules
- `main` must remain stable and runnable.
- Work on assigned branches and owned folders.
- Do not commit `.env`, credentials, or confidential data.
- Use fictional demo documents.
- Open Pull Requests for changes to `main`.
