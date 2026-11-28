# Project Overview — PS-01: The Missing Context

## Problem
Organizational knowledge is scattered across meeting notes, decisions, documents, updates and people. A person joining a project later may find what happened but not why, who made the decision, what evidence supported it, or whether it was later changed.

## Product
Build an Organizational Memory System that lets authorized users search organizational records and reconstruct the context behind events and decisions.

## Questions it should answer
- What happened?
- Why did it happen?
- Who made or contributed to the decision?
- When did it happen?
- What evidence supports this answer?
- Was the decision later changed or contradicted?

## MVP user journey
1. An authorized user uploads a sample PDF or TXT record.
2. The system extracts text and preserves document/page provenance.
3. The system stores searchable passages and useful metadata.
4. The user asks a question.
5. Retrieval finds relevant evidence.
6. The system generates an answer only from that evidence.
7. The UI displays the answer, sources, dates, and conflicts or uncertainty.

## MVP priorities
P0:
- Upload and list supported documents.
- Extract text and preserve source document and page/section.
- Ask a question and retrieve relevant passages.
- Return an answer with evidence citations.
- Admit when evidence is insufficient.
- Show conflicting records rather than silently choosing one.
- Basic server-side access checks for restricted records.

P1, only after P0 works:
- Decision/event timeline.
- Person and team filters.
- Better semantic search.
- Explicit superseded/reversed decision display.

## Non-goals
- A generic chatbot answering from model knowledge.
- An autonomous system making company decisions.
- A guarantee that extracted information is always correct.
- Real confidential company data in the hackathon demo.

## Fictional demo scenario
Use fictional company records:
- Meeting note: launch postponed because payment integration failed testing.
- Follow-up decision: launch date moved by one week.
- Later update: integration passed testing and the launch date was restored.

Ask: "Why was the launch postponed, who decided it, and was the decision later changed?"

Show the answer, exact source references, chronological sequence, and later update.
