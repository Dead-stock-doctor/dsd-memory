# memory

memory-service: lessons with pgvector similarity search, and the bandit's Beta posteriors. Schema `memory`.

- **Owner:** C
- **Port:** 8005 (runs `alembic upgrade head` on container start)

## Endpoints (bodies from `dsd_contracts.api`)

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | |
| POST | `/lessons` | `LessonCreate` (+ optional `embedding`, 1536 floats) → `LessonView`; embeds the situation when no embedding is given |
| GET | `/lessons?status=` | list |
| GET | `/lessons/search?situation=&k=5&category=` | active or pinned only, pinned first, then cosine similarity; category matches or is null. If embedding fails: pinned, then the same situation, then the highest α/(α+β) (never a 500) |
| PATCH | `/lessons/{id}` | `LessonPatch` — manager kill-switch; a manager retire or pin is sticky (`retired_by=manager`) |
| POST | `/lessons/{id}/feedback` | `{success}` → α or β +1, `times_used` +1, lifecycle |
| GET | `/posteriors?keys=a&keys=b` | `{key: Beta}`, unknown keys omitted |
| PUT | `/posteriors` | bulk upsert of absolute values |
| POST | `/admin/reset` | `ENV=dev` only, else 403 |

C-internal (learning's curator, hidden from OpenAPI): `POST /lessons/nearest {embedding, k, category, statuses}`
→ lessons + `similarity`; `POST /lessons/{id}/evidence {evidence}`.

Lifecycle (starting values): candidate → active at mean > 0.6 after ≥ 3 uses; active → retired (`retired_by=auto`)
at mean < 0.3; pinned and manager-retired never change automatically.

Embeddings: Azure `AZURE_OPENAI_EMBED` when `AZURE_OPENAI_*` is set; otherwise a deterministic hashing embedding
(dev only, logs a warning). Do not mix the two in one database.

## Run

```bash
cd services/memory
DATABASE_URL=postgresql+asyncpg://dsd:dsd@localhost:5432/dsd uv run pytest   # integration tests need the compose db
uv run alembic upgrade head && uv run uvicorn app.main:app --reload --port 8005
```
