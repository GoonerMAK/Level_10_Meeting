from datetime import date, timedelta
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.calculations.time import CompanyClock
from app.calculations.todos import completion_for_week
from app.core.clock import utc_now
from app.core.errors import InvalidInput, NotFound
from app.core.permissions import CurrentUser
from app.models import Issue, Todo, User
from app.models.enums import AuditAction, AuditEntity
from app.modules.activity.service import Changed, record
from app.modules.idempotency.service import IdempotentRequest, earlier_entity_id
from app.modules.live.hub import publish_change
from app.modules.teams.service import can_own_todos, company_clock, get_changeable_row, readable_team_clock
from app.modules.todos.schemas import TodoList, TodoOut

TODO_DETAILS = (selectinload(Todo.owner), selectinload(Todo.source_issue))
NOT_DELETED = Todo.deleted_at.is_(None)
DUE_AFTER = timedelta(days=7)


async def todo_out(session: AsyncSession, todo_id: str, clock: CompanyClock) -> TodoOut:
    todo = await session.scalar(
        select(Todo).where(Todo.id == todo_id).options(*TODO_DETAILS).execution_options(populate_existing=True)
    )
    if todo is None:
        raise NotFound("To-Do not found")
    return TodoOut.from_todo(todo, clock)


async def list_todos(session: AsyncSession, current_user: CurrentUser, team_id: str) -> TodoList:
    clock = await readable_team_clock(session, current_user, team_id)
    week = clock.last_closed_week
    shown = (
        await session.scalars(
            select(Todo)
            .where(
                Todo.team_id == team_id,
                NOT_DELETED,
                or_(Todo.done_at.is_(None), Todo.done_at >= clock.start_of_day(week)),
            )
            .options(*TODO_DETAILS)
            .order_by(Todo.due_date, Todo.id)
        )
    ).all()
    due_that_week = await session.scalars(
        select(Todo).where(Todo.team_id == team_id, NOT_DELETED, Todo.due_date.between(week, week + timedelta(days=6)))
    )
    return TodoList(
        completion_week=week,
        completion=completion_for_week(due_that_week, week, clock),
        todos=[TodoOut.from_todo(todo, clock) for todo in shown],
    )


async def get_changeable_todo(session: AsyncSession, current_user: CurrentUser, todo_id: str) -> Todo:
    todo = await get_changeable_row(session, current_user, Todo, todo_id, "To-Do")
    if todo.deleted_at is not None:
        raise NotFound("To-Do not found")
    return todo


async def ensure_can_own_todos(session: AsyncSession, team_id: str, owner_id: str) -> None:
    owner = await session.scalar(select(User.id).where(User.id == owner_id, can_own_todos(team_id)))
    if owner is None:
        raise InvalidInput("Owner must be a Team Member of this team or an Admin", "owner_id")


def record_todo(
    session: AsyncSession, current_user: CurrentUser, todo: Todo, action: AuditAction, changes: list[Changed]
) -> None:
    record(
        session,
        user_id=current_user.id,
        team_id=todo.team_id,
        entity=AuditEntity.TODO,
        entity_id=todo.id,
        label=todo.title,
        action=action,
        changes=changes,
    )


async def add_todo_to_issue(
    session: AsyncSession,
    current_user: CurrentUser,
    issue_id: str,
    title: str,
    owner_id: str,
    idempotent: IdempotentRequest | None = None,
) -> TodoOut:
    issue = await get_changeable_row(session, current_user, Issue, issue_id, "Issue")
    await ensure_can_own_todos(session, issue.team_id, owner_id)
    clock = await company_clock(session, issue.team_id)
    todo_id = str(uuid4())
    earlier_id = await earlier_entity_id(session, current_user.id, idempotent, todo_id)
    if earlier_id:
        return await todo_out(session, earlier_id, clock)
    todo = Todo(
        id=todo_id,
        team_id=issue.team_id,
        title=title,
        owner_id=owner_id,
        due_date=clock.today + DUE_AFTER,
        source_issue_id=issue.id,
    )
    session.add(todo)
    record_todo(
        session,
        current_user,
        todo,
        AuditAction.CREATED,
        [("owner_id", None, owner_id), ("due_date", None, todo.due_date), ("source_issue_id", None, issue.id)],
    )
    await session.commit()
    await publish_change(issue.team_id, "todos")
    return await todo_out(session, todo.id, clock)


async def set_todo_done(session: AsyncSession, current_user: CurrentUser, todo_id: str, done: bool) -> TodoOut:
    todo = await get_changeable_todo(session, current_user, todo_id)
    previous = todo.done_at
    if done and todo.done_at is None:
        todo.done_at = utc_now()
    if not done:
        todo.done_at = None
    if todo.done_at != previous:
        record_todo(session, current_user, todo, AuditAction.UPDATED, [("done_at", previous, todo.done_at)])
    await session.commit()
    await publish_change(todo.team_id, "todos")
    return await todo_out(session, todo_id, await company_clock(session, todo.team_id))


async def update_todo(
    session: AsyncSession,
    current_user: CurrentUser,
    todo_id: str,
    title: str | None,
    owner_id: str | None,
    due_date: date | None,
) -> TodoOut:
    todo = await get_changeable_todo(session, current_user, todo_id)
    changes: list[Changed] = []
    if owner_id is not None and owner_id != todo.owner_id:
        await ensure_can_own_todos(session, todo.team_id, owner_id)
        changes.append(("owner_id", todo.owner_id, owner_id))
        todo.owner_id = owner_id
    if title is not None and title != todo.title:
        changes.append(("title", todo.title, title))
        todo.title = title
    if due_date is not None and due_date != todo.due_date:
        changes.append(("due_date", todo.due_date, due_date))
        todo.due_date = due_date
    if changes:
        record_todo(session, current_user, todo, AuditAction.UPDATED, changes)
    await session.commit()
    await publish_change(todo.team_id, "todos")
    return await todo_out(session, todo_id, await company_clock(session, todo.team_id))


async def delete_todo(session: AsyncSession, current_user: CurrentUser, todo_id: str) -> None:
    todo = await get_changeable_todo(session, current_user, todo_id)
    todo.deleted_at = utc_now()
    record_todo(session, current_user, todo, AuditAction.DELETED, [("deleted_at", None, todo.deleted_at)])
    await session.commit()
    await publish_change(todo.team_id, "todos")
