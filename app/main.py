"""memory (C, :8005): memory-service: lessons (pgvector) and bandit posteriors. Stub: endpoints answer 501 until C builds them."""
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

from dsd_contracts import Beta
from dsd_contracts import api as A

SERVICE, OWNER = "memory", "C"
app = FastAPI(title="memory", description="memory-service: lessons (pgvector) and bandit posteriors")


def todo() -> JSONResponse:
    return JSONResponse(status_code=501, content={"todo": OWNER})


@app.get("/health")
async def health() -> dict:
    return {"service": SERVICE, "status": "ok"}


@app.post("/lessons", response_model=A.LessonView, status_code=201)
async def create_lesson(body: A.LessonCreate):
    return todo()


@app.get("/lessons", response_model=list[A.LessonView])
async def list_lessons(status: str | None = None):
    return todo()


@app.get("/lessons/search", response_model=list[A.LessonView])
async def search_lessons(situation: str, k: int = 5, category: str | None = None):
    """Active or pinned only, pinned first, then by similarity."""
    return todo()


@app.patch("/lessons/{lesson_id}", response_model=A.LessonView)
async def patch_lesson(lesson_id: str, body: A.LessonPatch):
    """Manager kill-switch."""
    return todo()


@app.post("/lessons/{lesson_id}/feedback", response_model=A.LessonView)
async def feedback(lesson_id: str, body: A.FeedbackIn):
    return todo()


@app.get("/posteriors", response_model=dict[str, Beta])
async def get_posteriors(keys: list[str] = Query(default=[])):
    """Unknown keys are omitted."""
    return todo()


@app.put("/posteriors", response_model=dict[str, Beta])
async def put_posteriors(body: dict[str, Beta]):
    return todo()


@app.post("/admin/reset", response_model=A.Ack)
async def reset():
    """Only when ENV=dev."""
    return todo()
