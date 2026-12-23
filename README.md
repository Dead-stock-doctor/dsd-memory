# memory

memory-service: lessons (pgvector) and bandit posteriors.

- **Owner:** C
- **Port:** 8005

## Endpoints

- `GET /health`
- `POST /lessons`
- `GET /lessons`
- `GET /lessons/search`
- `PATCH /lessons/{lesson_id}`
- `POST /lessons/{lesson_id}/feedback`
- `GET /posteriors`
- `PUT /posteriors`
- `POST /admin/reset`

Stub endpoints answer **501** `{"todo": "C"}`; request and response models come from `dsd_contracts.api` (see `docs/spec/03-http-apis.md`).

## Run

```bash
uv sync --all-packages            # from the repo root
cd services/memory
uv run pytest
uv run uvicorn app.main:app --reload --port 8005
```
