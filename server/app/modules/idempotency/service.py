from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.core.errors import InvalidInput
from app.models import IdempotencyKey

IDEMPOTENCY_HEADER = "Idempotency-Key"
KEY_PATTERN = r"^[A-Za-z0-9._-]{8,64}$"
KEPT_FOR = timedelta(days=1)


@dataclass(frozen=True)
class IdempotentRequest:
    key: str
    fingerprint: str


async def read_idempotent_request(
    request: Request, key: Annotated[str | None, Header(alias=IDEMPOTENCY_HEADER, pattern=KEY_PATTERN)] = None
) -> IdempotentRequest | None:
    if key is None:
        return None
    digest = sha256(f"{request.method} {request.url.path} ".encode() + await request.body())
    return IdempotentRequest(key, digest.hexdigest())


IdempotencyHeader = Annotated[IdempotentRequest | None, Depends(read_idempotent_request)]


async def earlier_entity_id(
    session: AsyncSession, user_id: str, request: IdempotentRequest | None, new_entity_id: str
) -> str | None:
    if request is None:
        return None
    now = utc_now()
    await session.execute(
        delete(IdempotencyKey).where(IdempotencyKey.user_id == user_id, IdempotencyKey.created_at < now - KEPT_FOR)
    )
    claimed = await session.scalar(
        insert(IdempotencyKey)
        .values(user_id=user_id, key=request.key, fingerprint=request.fingerprint, entity_id=new_entity_id, created_at=now)
        .on_conflict_do_nothing(index_elements=[IdempotencyKey.user_id, IdempotencyKey.key])
        .returning(IdempotencyKey.entity_id)
    )
    if claimed is not None:
        return None
    earlier = await session.get(IdempotencyKey, (user_id, request.key))
    if earlier is None:
        return None
    if earlier.fingerprint != request.fingerprint:
        raise InvalidInput("This Idempotency-Key was already used for a different request", IDEMPOTENCY_HEADER)
    return earlier.entity_id
