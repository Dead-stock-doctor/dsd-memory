import pytest

from app.embeddings import hash_embed
from dsd_contracts import Batch, DayContext, situation_text
from dsd_contracts import api as A

pytestmark = pytest.mark.integration
CTX = DayContext(sim_day=1, hour=18, weather="rain", event=None, is_payday=False)


def sit(category="dairy", hours=10.0):
    b = Batch.model_construct(category=category, hours_to_expiry=hours)
    return situation_text(b, CTX)


def mk(client, situation, status="candidate", **kw):
    r = client.post("/lessons", json={"situation": situation, "advice": "do x", "embedding": hash_embed(situation),
                                      **kw})
    assert r.status_code == 201, r.text
    lid = r.json()["lesson_id"]
    if status != "candidate":
        assert client.patch(f"/lessons/{lid}", json={"status": status}).status_code == 200
    return lid


def test_search_pinned_first_never_retired(client):
    close = mk(client, sit(), "active", category="dairy")
    pinned = mk(client, sit("dairy", 40), "pinned", category="dairy")
    mk(client, sit(), "retired", category="dairy")
    mk(client, sit(), "candidate", category="dairy")
    mk(client, sit(), "active", category="bakery")
    res = client.get("/lessons/search", params={"situation": sit(), "category": "dairy"}).json()
    assert [r["lesson_id"] for r in res] == [pinned, close]
    for r in res:
        A.LessonView.model_validate(r)


def test_feedback_lifecycle_and_manager_stickiness(client):
    lid = mk(client, sit(), suggested_discount=0.3)
    for _ in range(3):
        r = client.post(f"/lessons/{lid}/feedback", json={"success": True}).json()
    assert (r["status"], r["alpha"], r["times_used"]) == ("active", pytest.approx(3.71), 3)  # FEEDBACK_DECAY 0.9: 2, 2.9, 3.71
    for _ in range(10):  # alpha 4, beta 11 -> mean .27 < .3
        r = client.post(f"/lessons/{lid}/feedback", json={"success": False}).json()
    assert r["status"] == "retired"
    # manager revives it as pinned: never changes automatically
    assert client.patch(f"/lessons/{lid}", json={"status": "pinned"}).json()["status"] == "pinned"
    for _ in range(5):
        r = client.post(f"/lessons/{lid}/feedback", json={"success": False}).json()
    assert r["status"] == "pinned"
    # manager retire is sticky too
    assert client.patch(f"/lessons/{lid}", json={"status": "retired"}).json()["status"] == "retired"
    for _ in range(20):
        r = client.post(f"/lessons/{lid}/feedback", json={"success": True}).json()
    assert r["status"] == "retired"
    assert client.post("/lessons/nope/feedback", json={"success": True}).status_code == 404


def test_list_by_status(client):
    a = mk(client, sit(), "active")
    mk(client, sit())
    assert [r["lesson_id"] for r in client.get("/lessons", params={"status": "active"}).json()] == [a]


def test_posteriors_repeated_keys(client):
    client.put("/posteriors", json={"dairy:6-12:20": {"alpha": 3, "beta": 2}, "dairy:6-12:30": {"alpha": 1, "beta": 4}})
    client.put("/posteriors", json={"dairy:6-12:20": {"alpha": 5, "beta": 2}})
    got = client.get("/posteriors", params=[("keys", "dairy:6-12:20"), ("keys", "dairy:0-6:0")]).json()
    assert got == {"dairy:6-12:20": {"alpha": 5.0, "beta": 2.0}}


def test_internal_nearest_and_evidence(client):
    lid = mk(client, sit(), category="dairy")
    hit = client.post("/lessons/nearest", json={"embedding": hash_embed(sit()), "k": 1}).json()[0]
    assert hit["lesson_id"] == lid and hit["similarity"] > 0.99
    assert "day 2" in client.post(f"/lessons/{lid}/evidence", json={"evidence": "day 2: B1"}).json()["evidence"]


def test_create_embeds_when_missing(client):
    r = client.post("/lessons", json={"situation": sit(), "advice": "y", "suggested_discount": 0.2})
    assert r.status_code == 201 and r.json()["suggested_discount"] == 0.2


def test_corroborated_candidate_goes_on_probation_and_is_searchable(client):
    lid = mk(client, sit(), category="dairy")
    assert client.post(f"/lessons/{lid}/evidence", json={"evidence": "same night"}).json()["status"] == "candidate"
    assert client.get("/lessons/search", params={"situation": sit(), "category": "dairy"}).json() == []
    r = client.post(f"/lessons/{lid}/evidence", json={"evidence": "day 2 again", "corroborated": True}).json()
    assert r["status"] == "active" and r["evidence"].endswith("day 2 again")
    assert [x["lesson_id"] for x in client.get("/lessons/search", params={"situation": sit()}).json()] == [lid]
    for _ in range(3):  # probation failed: mean 1/4 < 0.3 -> retired, never served again
        client.post(f"/lessons/{lid}/feedback", json={"success": False})
    assert client.get("/lessons?status=retired").json()[0]["lesson_id"] == lid
    assert client.get("/lessons/search", params={"situation": sit()}).json() == []


def test_search_still_answers_when_embedding_fails(client, monkeypatch):
    import app.main as M

    async def refused(_text):
        raise RuntimeError("401 from the embedding model")
    other = sit("dairy", 40)
    trusted = mk(client, other, "active", category="dairy")
    doubted = mk(client, other, "active", category="dairy")
    same = mk(client, sit(), "active", category="dairy")
    pinned = mk(client, other, "pinned", category="dairy")
    mk(client, sit(), "retired", category="dairy")
    mk(client, sit(), "candidate", category="dairy")
    mk(client, sit(), "active", category="bakery")
    for lid, ok in ((trusted, True), (doubted, False), (same, False)):
        assert client.post(f"/lessons/{lid}/feedback", json={"success": ok}).status_code == 200
    monkeypatch.setattr(M, "embed", refused)
    r = client.get("/lessons/search", params={"situation": sit(), "category": "dairy"})
    assert r.status_code == 200
    assert [x["lesson_id"] for x in r.json()] == [pinned, same, trusted, doubted]
    assert len(client.get("/lessons/search", params={"situation": sit(), "category": "dairy", "k": 1}).json()) == 1
