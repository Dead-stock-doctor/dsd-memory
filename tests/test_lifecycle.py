import pytest

from app import lifecycle as L
from app.embeddings import DIM, hash_embed


def test_feedback_increments():
    assert L.apply_feedback(1, 1, True) == (2, 1)
    assert L.apply_feedback(1, 1, False) == (1, 2)


@pytest.mark.parametrize("status,a,b,used,by,exp", [
    ("candidate", 4, 1, 3, None, ("active", None)),       # mean .8 after 3 uses
    ("candidate", 4, 1, 2, None, ("candidate", None)),    # not used enough
    ("candidate", 3, 2, 3, None, ("candidate", None)),    # mean .6 is not > .6
    ("candidate", 1, 9, 9, None, ("candidate", None)),    # brief: candidates are never auto-retired
    ("active", 1, 3, 9, None, ("retired", "auto")),       # mean .25
    ("active", 3, 7, 9, None, ("active", None)),          # mean .3 is not < .3
    ("pinned", 1, 9, 9, None, ("pinned", None)),          # manager-owned
    ("retired", 9, 1, 9, "manager", ("retired", "manager")),
    ("retired", 9, 1, 9, "auto", ("retired", "auto")),
])
def test_next_status(status, a, b, used, by, exp):
    assert L.next_status(status, a, b, used, by) == exp


def test_hash_embed_deterministic_and_normalised():
    v = hash_embed("dairy | 6-12h to expiry | rain | event=none | payday=no")
    assert len(v) == DIM and v == hash_embed("dairy | 6-12h to expiry | rain | event=none | payday=no")
    assert abs(sum(x * x for x in v) - 1) < 1e-9


@pytest.mark.parametrize("status,by,exp", [
    ("candidate", None, ("active", None)),                # probation
    ("active", None, ("active", None)),
    ("pinned", None, ("pinned", None)),
    ("retired", "manager", ("retired", "manager")),       # a manager's retire is final
    ("retired", "auto", ("retired", "auto")),             # failed probation stays retired
])
def test_corroborate(status, by, exp):
    assert L.corroborate(status, by) == exp
