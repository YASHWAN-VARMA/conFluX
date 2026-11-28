"""Real questions an employee would actually ask, grouped by what they need.

These drive the UI's suggestion chips and double as a demo script: each one
exercises a different part of the resolver.
"""

GROUPS: list[dict] = [
    {
        "label": "What am I allowed to rely on?",
        "why": "The brief's question. Approved value, what it replaced, and why.",
        "items": [
            {"q": "What is the current approved release window for Atlas checkout, and why did it change?",
             "role": "Staff", "as_of": "2026-08-12", "intent": "current"},
            {"q": "What is the current approved retention period for Beacon analytics, and why did it change?",
             "role": "Staff", "as_of": "2026-08-15", "intent": "current"},
            {"q": "What is the current approved export format for Harbor identity, and why did it change?",
             "role": "Staff", "as_of": "2026-09-02", "intent": "current"},
        ],
    },
    {
        "label": "Before I act",
        "why": "The highest-value question on a real team: what could trip me up right now?",
        "items": [
            {"q": "Anything I should know before I act on the release window for Atlas checkout?",
             "role": "Staff", "as_of": "2026-08-12", "intent": "preflight"},
            {"q": "What is still unapproved for Atlas checkout?",
             "role": "Staff", "as_of": "2026-08-12", "intent": "pending"},
            {"q": "Who approved the release window for Atlas checkout?",
             "role": "Staff", "as_of": "2026-08-12", "intent": "approver"},
        ],
    },
    {
        "label": "I'm about to write something",
        "why": "The draft guard: catch a contradiction while it is still a draft, not after it ships.",
        "items": [
            {"q": "I'm writing that the release window for Atlas checkout is Friday 18:00",
             "role": "Staff", "as_of": "2026-08-12", "intent": "check"},
            {"q": "I'm writing that the retention period for Beacon analytics is 30 days",
             "role": "Staff", "as_of": "2026-08-15", "intent": "check"},
            {"q": "I'm writing that the retry limit for Delta support is 4 retries",
             "role": "Staff", "as_of": "2026-08-21", "intent": "check"},
        ],
    },
    {
        "label": "History and provenance",
        "why": "Onboarding, audit, and the question every new joiner asks.",
        "items": [
            {"q": "When did the release window change for Atlas checkout?",
             "role": "Staff", "as_of": "2026-08-12", "intent": "timeline"},
            {"q": "What was the retry limit for Delta support before it changed?",
             "role": "Staff", "as_of": "2026-08-21", "intent": "previous"},
            {"q": "Tell me everything about Cedar onboarding",
             "role": "Staff", "as_of": "2026-08-20", "intent": "dossier"},
        ],
    },
    {
        "label": "Access changes the answer",
        "why": "The same question, three roles. This is the security story in one click.",
        "items": [
            {"q": "What is the current approved support coverage for Ember mobile?",
             "role": "External", "as_of": "2026-08-24", "intent": "refuse"},
            {"q": "What is the current approved support coverage for Ember mobile?",
             "role": "Staff", "as_of": "2026-08-24", "intent": "refuse"},
            {"q": "What is the current approved support coverage for Ember mobile?",
             "role": "Manager", "as_of": "2026-08-24", "intent": "current"},
        ],
    },
    {
        "label": "Across projects",
        "why": "Consistency questions that span the whole record.",
        "items": [
            {"q": "Which projects use JSON for export format?",
             "role": "Manager", "as_of": "2026-10-07", "intent": "search"},
            {"q": "Which projects use Tuesday 10:00 for release window?",
             "role": "Manager", "as_of": "2026-10-07", "intent": "search"},
        ],
    },
]
