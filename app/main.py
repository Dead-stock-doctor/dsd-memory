"""memory (C, :8005): lessons (pgvector) and bandit posteriors. Public bodies come from dsd_contracts.api."""
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert

from dsd_common.metrics import LESSONS, instrument, metrics_response
from dsd_contracts import Beta
from dsd_contracts import api as A

from . import lifecycle
from .db import DIM, LessonRow, PosteriorRow, Session, engine
from .embeddings import embed
from .logging_setup import setup_logging
from .settings import settings

SERVICE = "memory"
log = setup_logging(SERVICE, settings.log_level)
Status = Literal["candidate", "active", "pinned", "retired"]


@asynccontextmanager
async def lifespan(_app):
    yield
    await engine.dispose()


app = FastAPI(title=SERVICE, description="memory-service: lessons (pgvector) and bandit posteriors",
              lifespan=lifespan)
instrument(app, expose=False)


@app.get("/metrics", include_in_schema=False)
async def metrics():
    """Prometheus scrape; first refreshes dsd_lessons{status} from the lessons table (D61)."""
    try:
        async with Session() as s:
            counts = dict((await s.execute(select(LessonRow.status, func.count()).group_by(LessonRow.status))).all())
        for status in ("candidate", "active", "pinned", "retired"):
            LESSONS.labels(status=status).set(counts.get(status, 0))
    except Exception as e:  # the database being away must not hide the other metrics
        log.warning(f"lesson gauge not refreshed: {type(e).__name__}: {e}")
    return await metrics_response()


class LessonCreateIn(A.LessonCreate):
    """The contract body plus an optional precomputed embedding (used by learning's curator)."""
    embedding: list[float] | None = Field(default=None, min_length=DIM, max_length=DIM)


# ---- internal to Person C (learning's curator); not part of api.py ----
class NearestIn(BaseModel):
    embedding: list[float] = Field(min_length=DIM, max_length=DIM)
    k: int = 1
    category: str | None = None
    statuses: list[Status] = ["candidate", "active", "pinned", "retired"]


class LessonHit(A.LessonView):
    similarity: float


class EvidenceIn(BaseModel):
    evidence: str
    corroborated: bool = False  # drawn again on a later night: a candidate goes active on probation


def view(r: LessonRow) -> A.LessonView:
    return A.LessonView(lesson_id=str(r.id), situation=r.situation, advice=r.advice,
                        suggested_discount=r.suggested_discount, alpha=r.alpha, beta=r.beta, status=r.status,
                        evidence=r.evidence, category=r.category, times_used=r.times_used)


async def _get(s, lesson_id: str, lock: bool = False) -> LessonRow:
    try:
        row = await s.get(LessonRow, uuid.UUID(lesson_id), with_for_update=lock)
    except ValueError:
        row = None
    if row is None:
        raise HTTPException(404, "lesson not found")
    return row


async def _nearest(vec: list[float], k: int, category: str | None, statuses: list[str],
                   pinned_first: bool) -> list[tuple[LessonRow, float]]:
    dist = LessonRow.embedding.cosine_distance(vec)
    q = select(LessonRow, dist.label("d")).where(LessonRow.status.in_(statuses))
    if category:
        q = q.where((LessonRow.category == category) | LessonRow.category.is_(None))
    order = [case((LessonRow.status == "pinned", 0), else_=1), dist] if pinned_first else [dist]
    async with Session() as s:
        return [(r, 1 - d) for r, d in (await s.execute(q.order_by(*order).limit(k))).all()]


@app.get("/health")
async def health() -> dict:
    return {"service": SERVICE, "status": "ok"}


@app.post("/lessons", response_model=A.LessonView, status_code=201)
async def create_lesson(body: LessonCreateIn) -> A.LessonView:
    vec = body.embedding or await embed(body.situation)
    row = LessonRow(**body.model_dump(exclude={"embedding"}), embedding=vec)
    async with Session() as s:
        s.add(row)
        await s.commit()
        await s.refresh(row)
    log.info(f"lesson created {row.id}")
    return view(row)


@app.get("/lessons", response_model=list[A.LessonView])
async def list_lessons(status: Status | None = None, category: str | None = None) -> list[A.LessonView]:
    q = select(LessonRow).order_by(LessonRow.created_at, LessonRow.id)
    if status:
        q = q.where(LessonRow.status == status)
    if category:
        q = q.where(LessonRow.category == category)
    async with Session() as s:
        return [view(r) for r in (await s.scalars(q)).all()]


@app.get("/lessons/search", response_model=list[A.LessonView])
async def search_lessons(situation: str, k: int = Query(5, ge=1, le=50),
                         category: str | None = None) -> list[A.LessonView]:
    """Active or pinned only, pinned first, then by cosine similarity. Category matches or is null.

    If the embedding model fails, lessons still go out, ranked without similarity: a refused key must not leave every
    agent without its lessons, and a 500 here made the orchestrator drop them all."""
    try:
        vec = await embed(situation)
    except Exception as e:
        log.warning(f"embedding failed ({type(e).__name__}); lessons ranked without similarity")
        return [view(r) for r in await _ranked_without_similarity(situation, k, category)]
    hits = await _nearest(vec, k, category, ["active", "pinned"], pinned_first=True)
    return [view(r) for r, _ in hits]


async def _ranked_without_similarity(situation: str, k: int, category: str | None) -> list[LessonRow]:
    """Pinned first, then lessons written for exactly this situation, then the most trusted (posterior mean)."""
    q = select(LessonRow).where(LessonRow.status.in_(["active", "pinned"]))
    if category:
        q = q.where((LessonRow.category == category) | LessonRow.category.is_(None))
    q = q.order_by(case((LessonRow.status == "pinned", 0), else_=1), case((LessonRow.situation == situation, 0), else_=1),
                   (LessonRow.alpha / (LessonRow.alpha + LessonRow.beta)).desc(), LessonRow.created_at.desc(),
                   LessonRow.id).limit(k)
    async with Session() as s:
        return list((await s.scalars(q)).all())


@app.patch("/lessons/{lesson_id}", response_model=A.LessonView)
async def patch_lesson(lesson_id: str, body: A.LessonPatch) -> A.LessonView:
    """Manager kill-switch. A manager's retire (or pin) is sticky."""
    async with Session() as s:
        row = await _get(s, lesson_id, lock=True)
        row.status = body.status
        row.retired_by = "manager" if body.status == "retired" else None
        await s.commit()
        await s.refresh(row)
    log.info(f"lesson {lesson_id} -> {body.status} (manager)")
    return view(row)


@app.post("/lessons/{lesson_id}/feedback", response_model=A.LessonView)
async def feedback(lesson_id: str, body: A.FeedbackIn) -> A.LessonView:
    async with Session() as s:
        row = await _get(s, lesson_id, lock=True)
        row.alpha, row.beta = lifecycle.apply_feedback(row.alpha, row.beta, body.success, settings.feedback_decay)
        row.times_used += 1
        status, retired_by = lifecycle.next_status(row.status, row.alpha, row.beta, row.times_used, row.retired_by)
        if status != row.status:
            log.info(f"lesson {lesson_id} {row.status} -> {status}")
        row.status, row.retired_by = status, retired_by
        await s.commit()
        await s.refresh(row)
    return view(row)


@app.get("/posteriors", response_model=dict[str, Beta])
async def get_posteriors(keys: list[str] = Query(default=[])) -> dict[str, Beta]:
    """Unknown keys are omitted (they mean Beta(1, 1))."""
    if not keys:
        return {}
    async with Session() as s:
        rows = (await s.scalars(select(PosteriorRow).where(PosteriorRow.key.in_(keys)))).all()
    return {r.key: Beta(alpha=r.alpha, beta=r.beta) for r in rows}


@app.put("/posteriors", response_model=dict[str, Beta])
async def put_posteriors(body: dict[str, Beta]) -> dict[str, Beta]:
    """Bulk upsert of absolute values."""
    if body:
        stmt = insert(PosteriorRow).values([{"key": k, "alpha": b.alpha, "beta": b.beta} for k, b in body.items()])
        stmt = stmt.on_conflict_do_update(index_elements=["key"],
                                          set_={"alpha": stmt.excluded.alpha, "beta": stmt.excluded.beta})
        async with Session() as s:
            await s.execute(stmt)
            await s.commit()
    return body


@app.post("/admin/reset", response_model=A.Ack)
async def reset() -> A.Ack:
    if settings.env != "dev":
        raise HTTPException(403, "reset allowed only when ENV=dev")
    async with Session() as s:
        await s.execute(delete(LessonRow))
        await s.execute(delete(PosteriorRow))
        await s.commit()
    log.warning("memory reset")
    return A.Ack()


@app.post("/lessons/nearest", response_model=list[LessonHit], include_in_schema=False)
async def nearest(body: NearestIn) -> list[LessonHit]:
    """Internal (learning's curator): nearest lessons of any status, with cosine similarity."""
    hits = await _nearest(body.embedding, body.k, body.category, body.statuses, pinned_first=False)
    return [LessonHit(**view(r).model_dump(), similarity=round(sim, 6)) for r, sim in hits]


@app.post("/lessons/{lesson_id}/evidence", response_model=A.LessonView, include_in_schema=False)
async def add_evidence(lesson_id: str, body: EvidenceIn) -> A.LessonView:
    """Internal (learning's curator): append evidence to a near-duplicate lesson; see lifecycle.corroborate."""
    async with Session() as s:
        row = await _get(s, lesson_id, lock=True)
        row.evidence = f"{row.evidence}\n{body.evidence}".strip()
        if body.corroborated:
            row.status, row.retired_by = lifecycle.corroborate(row.status, row.retired_by)
        await s.commit()
        await s.refresh(row)
    return view(row)
