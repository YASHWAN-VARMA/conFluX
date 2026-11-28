# Database Schema — initial MVP proposal

Senior 1 owns the database implementation and maintains this document. Keep the schema small; add fields only when a feature requires them.

## Document
```json
{
  "_id": "ObjectId",
  "filename": "meeting-notes.pdf",
  "mimeType": "application/pdf",
  "status": "uploaded | processing | processed | failed",
  "uploadedBy": "user_id",
  "uploadedAt": "Date",
  "accessLevel": "team | restricted",
  "allowedUserIds": ["user_id"]
}
```

## Chunk
```json
{
  "_id": "ObjectId",
  "documentId": "ObjectId",
  "chunkIndex": 0,
  "text": "Extracted source passage...",
  "page": 3,
  "section": null,
  "createdAt": "Date"
}
```

## Decision (optional structured extraction)
```json
{
  "_id": "ObjectId",
  "title": "Launch postponed",
  "description": "Launch moved because payment integration was not ready.",
  "decisionDate": "Date",
  "people": ["user_id"],
  "team": "Engineering",
  "status": "active | superseded | reversed | disputed | unknown",
  "sourceChunkIds": ["chunk_id"],
  "createdAt": "Date"
}
```

## Event (P1)
```json
{
  "_id": "ObjectId",
  "title": "Payment integration testing failed",
  "eventDate": "Date",
  "description": "The test run did not pass.",
  "sourceChunkIds": ["chunk_id"]
}
```

## User (only if authentication is implemented)
```json
{
  "_id": "ObjectId",
  "name": "Demo User",
  "role": "admin | member",
  "team": "Engineering"
}
```

## Important rules
- Store provenance for every chunk and extracted decision.
- Do not treat AI-extracted fields as confirmed facts without source evidence.
- Preserve old decisions; represent later changes as new records/events.
- Enforce permissions in backend queries, not only in frontend.
