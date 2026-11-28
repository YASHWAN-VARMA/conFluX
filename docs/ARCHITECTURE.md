# Architecture

## Proposed stack
- React + Vite frontend.
- Node.js + Express backend using CommonJS.
- MongoDB for metadata and structured records.
- Separate document-processing and AI-retrieval modules with JSON interfaces.
- AI provider must be replaceable; prefer a permitted free/local option.

Confirm the stack before coding. Record approved changes here and in the relevant contracts.

## High-level flow
Browser (React)
  -> Express API
      -> MongoDB (users, documents, chunks, metadata)
      -> Document processing (extract text, chunks, provenance)
      -> Retrieval (find evidence passages)
      -> Answer generation (grounded answer + cited evidence)
  <- structured JSON response

## Module boundaries
- `frontend/`: UI and API client only. No direct database access or model API keys.
- `backend/`: HTTP routes, validation, authentication/authorization, orchestration and persistence.
- `document-processing/`: file validation, text extraction, chunking and provenance.
- `ai-retrieval/`: retrieve passages and produce evidence-grounded answer data.
- `tests/`: integration/acceptance tests and fixtures.
- `demo/`: fictional demo records and presentation assets.

## Frontend collaboration
Both junior members work in `frontend/`, but split ownership by components/files. Junior 1 owns app shell, navigation and dashboard. Junior 2 owns upload, question-answer and evidence/timeline components. Agree shared component props before both edit shared files.

## Backend collaboration
Senior 1 owns the backend API and database. Senior 2 supplies document-processing and retrieval modules through agreed interfaces. Senior 3 coordinates integration tests and reports issues to the relevant owner.

## Provenance
Every extracted chunk/evidence item must retain:
- documentId
- filename/display name
- page or section when available
- chunkId
- source text
- extraction timestamp

Never show a citation that cannot be mapped to an uploaded source.

## Security
- Validate file type and size.
- Do not expose arbitrary filesystem paths.
- Enforce document permissions on the server before retrieval and before returning evidence.
- Do not put secrets in frontend code or Git.
- Use fictional demo data.
- Avoid logging full sensitive document contents.

## Integration sequence
1. Agree on API and JSON contracts.
2. Create mock responses so frontend can proceed independently.
3. Complete extraction with sample files.
4. Connect backend upload flow to extraction.
5. Complete retrieval against extracted chunks.
6. Connect question endpoint to retrieval.
7. Connect frontend to real endpoints.
8. Run acceptance scenarios and fix failures.
