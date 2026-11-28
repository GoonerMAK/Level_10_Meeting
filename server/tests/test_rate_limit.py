import pytest

from app.core.rate_limit import WriteLimiter
from app.main import write_limiter


class FakeTime:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_writes_past_the_limit_wait_for_the_oldest_to_age_out():
    time = FakeTime()
    limiter = WriteLimiter(limit=3, window_seconds=10, now=time)

    assert [limiter.seconds_to_wait("u2") for _ in range(3)] == [0, 0, 0]
    time.now += 4
    assert limiter.seconds_to_wait("u2") == 6
    assert limiter.seconds_to_wait("u3") == 0
    time.now += 6
    assert limiter.seconds_to_wait("u2") == 0


def test_a_limit_of_zero_turns_it_off():
    limiter = WriteLimiter(limit=0, window_seconds=10)

    assert {limiter.seconds_to_wait("u2") for _ in range(100)} == {0}


@pytest.fixture
def limit_of_two(monkeypatch):
    monkeypatch.setattr(write_limiter, "limit", 2)
    monkeypatch.setattr(write_limiter, "recent", {})


def test_a_user_past_the_limit_gets_429_and_others_are_unaffected(client, limit_of_two):
    client.post("/api/auth/sign-in", json={"user_id": "u2"})
    codes = [client.post("/api/todos/missing/done").status_code for _ in range(3)]
    refused = client.post("/api/todos/missing/done")
    reads = client.get("/api/teams/team_lead/todos")
    client.post("/api/auth/sign-in", json={"user_id": "u3"})
    other_user = client.post("/api/todos/missing/done")

    assert codes == [404, 404, 429]
    assert refused.headers["Retry-After"] == "10"
    assert refused.json() == {
        "error": {"code": "rate_limited", "message": "Too many changes in a short time. Wait 10s and try again"}
    }
    assert reads.status_code == 200
    assert other_user.status_code == 404


def test_sign_in_is_not_limited(client, limit_of_two):
    codes = {client.post("/api/auth/sign-in", json={"user_id": "u2"}).status_code for _ in range(5)}

    assert codes == {200}
