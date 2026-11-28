# API Contract — initial proposal

Senior 1 maintains this document. Any change must be discussed with the frontend and AI/document-processing members, documented here first, and then implemented.

Base path: `/api`

## Upload document
`POST /api/documents`

Request: `multipart/form-data`
- `file`: one PDF or TXT file for MVP

Success (`201`):
```json
{
  "document": {
    "id": "doc_123",
    "filename": "meeting-notes.pdf",
    "status": "processed",
    "uploadedAt": "2026-11-28T10:00:00.000Z"
  }
}
```

## List documents
`GET /api/documents`

Success (`200`):
```json
{
  "documents": [
    {
      "id": "doc_123",
      "filename": "meeting-notes.pdf",
      "status": "processed",
      "uploadedAt": "2026-11-28T10:00:00.000Z"
    }
  ]
}
```

## Ask a question
`POST /api/questions`

Request:
```json
{
  "question": "Why was the product launch postponed?"
}
```

Success (`200`):
```json
{
  "answer": "The launch was postponed because payment integration had not passed testing.",
  "evidence": [
    {
      "documentId": "doc_123",
      "filename": "meeting-notes.pdf",
      "page": 3,
      "chunkId": "chunk_17",
      "quote": "The team postponed the launch because payment integration had not passed testing."
    }
  ],
  "conflicts": [],
  "insufficientEvidence": false
}
```

Insufficient evidence:
```json
{
  "answer": "I could not find enough evidence in the available documents to answer that reliably.",
  "evidence": [],
  "conflicts": [],
  "insufficientEvidence": true
}
```

## Get document
`GET /api/documents/:id`

## Timeline (P1)
`GET /api/timeline`

Success (`200`):
```json
{
  "events": [
    {
      "id": "event_1",
      "date": "2026-11-15",
      "title": "Launch postponed",
      "description": "Payment integration was not ready.",
      "evidence": [
        {
          "documentId": "doc_123",
          "filename": "meeting-notes.pdf",
          "page": 3,
          "chunkId": "chunk_17"
        }
      ]
    }
  ]
}
```

## Error format
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "A question is required."
  }
}
```

HTTP statuses: 400 invalid request, 401 unauthenticated, 403 unauthorized, 404 missing resource, 413 file too large, 415 unsupported file, 500 unexpected server error.

## Contract rules
- Dates are ISO 8601 strings.
- IDs are strings at the API boundary.
- JSON properties use camelCase.
- Evidence must be retrieved from actual uploaded sources.
- Never return private evidence to an unauthorized user.
