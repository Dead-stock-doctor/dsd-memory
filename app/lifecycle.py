"""Lesson lifecycle (starting values from the brief)."""
PROMOTE_MIN_USES = 3
PROMOTE_MEAN = 0.6
RETIRE_MEAN = 0.3


def mean(alpha: float, beta: float) -> float:
    return alpha / (alpha + beta)


def apply_feedback(alpha: float, beta: float, success: bool) -> tuple[float, float]:
    return (alpha + 1, beta) if success else (alpha, beta + 1)


def next_status(status: str, alpha: float, beta: float, times_used: int,
                retired_by: str | None) -> tuple[str, str | None]:
    """Returns (status, retired_by). Pinned, and retired by a manager, never change automatically."""
    if status == "pinned" or (status == "retired" and retired_by == "manager"):
        return status, retired_by
    m = mean(alpha, beta)
    if status == "candidate" and times_used >= PROMOTE_MIN_USES and m > PROMOTE_MEAN:
        return "active", None
    if status == "active" and m < RETIRE_MEAN:
        return "retired", "auto"
    return status, retired_by
