import asyncio

import pytest
from sqlalchemy import delete, func, select

from app.db.session import SessionLocal, engine
from app.models import IdempotencyKey, Issue, Todo

ISSUES_URL = "/api/teams/team_lead/issues"
ADD_TODO_URL = "/api/issues/i8/todos"


def keyed(key):
    return {"Idempotency-Key": key}


@pytest.mark.anyio
async def test_clicks_at_once_with_one_key_make_one_issue(signed_in_clients):
    body = {"title": "Idempotent hiring plan", "priority": None}
    async with signed_in_clients("u2") as clients:
        responses = await asyncio.gather(
            *(clients["u2"].post(ISSUES_URL, json=body, headers=keyed("click-0001")) for _ in range(5))
        )
    try:
        assert [response.status_code for response in responses] == [201] * 5
        assert len({response.json()["id"] for response in responses}) == 1
        assert await count_issues("Idempotent hiring plan") == 1
    finally:
        await delete_created(Issue, "Idempotent hiring plan")


@pytest.mark.anyio
async def test_a_retry_with_the_same_key_returns_the_first_todo(signed_in_clients):
    body = {"title": "Idempotent agency call", "owner_id": "u1"}
    async with signed_in_clients("u6") as clients:
        first = await clients["u6"].post(ADD_TODO_URL, json=body, headers=keyed("retry-0001"))
        retry = await clients["u6"].post(ADD_TODO_URL, json=body, headers=keyed("retry-0001"))
    try:
        assert (first.status_code, retry.status_code) == (201, 201)
        assert retry.json() == first.json()
    finally:
        await delete_created(Todo, "Idempotent agency call")


@pytest.mark.anyio
async def test_a_key_reused_for_another_body_is_refused(signed_in_clients):
    async with signed_in_clients("u2") as clients:
        first = await clients["u2"].post(ISSUES_URL, json={"title": "Idempotent first"}, headers=keyed("reuse-0001"))
        other = await clients["u2"].post(ISSUES_URL, json={"title": "Idempotent other"}, headers=keyed("reuse-0001"))
    try:
        assert first.status_code == 201
        assert other.status_code == 422
        assert other.json()["error"]["fields"] == [
            {"field": "Idempotency-Key", "message": "This Idempotency-Key was already used for a different request"}
        ]
        assert await count_issues("Idempotent other") == 0
    finally:
        await delete_created(Issue, "Idempotent first")


@pytest.mark.anyio
async def test_keys_belong_to_one_user(signed_in_clients):
    body = {"title": "Idempotent per user"}
    async with signed_in_clients("u2", "u3") as clients:
        responses = [await clients[user].post(ISSUES_URL, json=body, headers=keyed("shared-0001")) for user in ("u2", "u3")]
    try:
        assert [response.status_code for response in responses] == [201, 201]
        assert await count_issues("Idempotent per user") == 2
    finally:
        await delete_created(Issue, "Idempotent per user")


@pytest.mark.anyio
async def test_a_malformed_key_is_refused(signed_in_clients):
    async with signed_in_clients("u2") as clients:
        response = await clients["u2"].post(ISSUES_URL, json={"title": "Idempotent bad key"}, headers=keyed("short"))
    await engine.dispose()

    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["field"] == "Idempotency-Key"


async def count_issues(title):
    async with SessionLocal() as session:
        return await session.scalar(select(func.count()).select_from(Issue).where(Issue.title == title))


async def delete_created(model, title):
    async with SessionLocal() as session:
        ids = (await session.scalars(select(model.id).where(model.title == title))).all()
        await session.execute(delete(IdempotencyKey).where(IdempotencyKey.entity_id.in_(ids)))
        await session.execute(delete(model).where(model.id.in_(ids)))
        await session.commit()
    await engine.dispose()
