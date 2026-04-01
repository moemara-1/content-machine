# n8n Notes

Workflow specs are documented in `docs/n8n_workflows.md`.

Recommended pattern:

- use n8n for scheduling, retries, notifications, and queue choreography
- keep all creative logic inside the FastAPI backend
- treat backend entity IDs as the source of truth for idempotency
