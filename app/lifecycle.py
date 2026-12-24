"""Lesson lifecycle (starting values from the brief)."""
PROMOTE_MIN_USES = 3
PROMOTE_MEAN = 0.6
RETIRE_MEAN = 0.3


def mean(alpha: float, beta: float) -> float:
    return alpha / (alpha + beta)


def apply_feedback(alpha: float, beta: float, success: bool, gamma: float = 1.0) -> tuple[float, float]:
    """Old feedback fades by gamma (towards the Beta(1, 1) prior) before the new result is added."""
    a, b = 1.0 + gamma * (alpha - 1.0), 1.0 + gamma * (beta - 1.0)
    return (a + 1, b) if success else (a, b + 1)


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


def corroborate(status: str, retired_by: str | None) -> tuple[str, str | None]:
    """Probation (addition to the brief): agents only see active and pinned lessons, so a candidate could never be
    used, earn feedback and be promoted. When the critic draws the same lesson again on a later night, the
    candidate goes active on probation; feedback then keeps it or retires it (mean < RETIRE_MEAN)."""
    return ("active", None) if status == "candidate" else (status, retired_by)
