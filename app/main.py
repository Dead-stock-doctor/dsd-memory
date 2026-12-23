"""memory (C, :8005): lessons (pgvector) and bandit posteriors. Milestone 1: valid empty responses, no storage."""
import uuid

from fastapi import FastAPI, HTTPException, Query

from dsd_contracts import Beta
from dsd_contracts import api as A

from .logging_setup import setup_logging
from .settings import settings

SERVICE = "memory"
log = setup_logging(SERVICE, settings.log_level)
app = FastAPI(title=SERVICE, description="memory-service: lessons (pgvector) and bandit posteriors")


@app.get("/health")
async def health() -> dict:
    return {"service": SERVICE, "status": "ok"}


@app.post("/lessons", response_model=A.LessonView, status_code=201)
async def create_lesson(body: A.LessonCreate) -> A.LessonView:
    return A.LessonView(lesson_id=str(uuid.uuid4()), situation=body.situation, advice=body.advice,
                        suggested_discount=body.suggested_discount, alpha=1.0, beta=1.0, status="candidate",
                        evidence=body.evidence, category=body.category, times_used=0)


@app.get("/lessons", response_model=list[A.LessonView])
async def list_lessons(status: str | None = None) -> list[A.LessonView]:
    return []


@app.get("/lessons/search", response_model=list[A.LessonView])
async def search_lessons(situation: str, k: int = 5, category: str | None = None) -> list[A.LessonView]:
    """Active or pinned only, pinned first, then by similarity."""
    return []


@app.patch("/lessons/{lesson_id}", response_model=A.LessonView)
async def patch_lesson(lesson_id: str, body: A.LessonPatch) -> A.LessonView:
    """Manager kill-switch."""
    raise HTTPException(404, "lesson not found")


@app.post("/lessons/{lesson_id}/feedback", response_model=A.LessonView)
async def feedback(lesson_id: str, body: A.FeedbackIn) -> A.LessonView:
    raise HTTPException(404, "lesson not found")


@app.get("/posteriors", response_model=dict[str, Beta])
async def get_posteriors(keys: list[str] = Query(default=[])) -> dict[str, Beta]:
    """Unknown keys are omitted."""
    return {}


@app.put("/posteriors", response_model=dict[str, Beta])
async def put_posteriors(body: dict[str, Beta]) -> dict[str, Beta]:
    return body


@app.post("/admin/reset", response_model=A.Ack)
async def reset() -> A.Ack:
    if settings.env != "dev":
        raise HTTPException(403, "reset allowed only when ENV=dev")
    return A.Ack()
