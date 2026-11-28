from datetime import date
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.calculations.issues import score_issue_title
from app.calculations.scorecard import score_status
from app.calculations.time import CompanyClock
from app.core.clock import utc_now
from app.core.errors import InvalidInput
from app.core.permissions import CurrentUser
from app.core.schemas import UserRef
from app.models import Measurable, Score
from app.models.enums import AuditAction, AuditEntity
from app.modules.activity.service import record
from app.modules.live.hub import publish_change
from app.modules.scorecard.schemas import Goal, MeasurableRow, Scorecard, ScoreCell
from app.modules.teams.service import company_clock, get_changeable_row, readable_team_clock


async def get_changeable_measurable(session: AsyncSession, current_user: CurrentUser, measurable_id: str) -> Measurable:
    return await get_changeable_row(session, current_user, Measurable, measurable_id, "Measurable")


def ensure_scorecard_week(clock: CompanyClock, week_start: date) -> None:
    if week_start not in clock.scorecard_weeks:
        raise InvalidInput("Scores can only be entered for the last 13 weeks, as a Monday", "week_start")


async def get_score_value(session: AsyncSession, measurable_id: str, week_start: date) -> Decimal | None:
    return await session.scalar(
        select(Score.value).where(Score.measurable_id == measurable_id, Score.week_start == week_start)
    )


def score_cell(measurable: Measurable, week_start: date, value: Decimal | None, clock: CompanyClock) -> ScoreCell:
    return ScoreCell(week_start=week_start, value=value, status=score_status(measurable, value, week_start, clock.current_week))


async def get_scorecard(session: AsyncSession, current_user: CurrentUser, team_id: str) -> Scorecard:
    clock = await readable_team_clock(session, current_user, team_id)
    weeks = clock.scorecard_weeks
    measurables = (
        await session.scalars(
            select(Measurable).where(Measurable.team_id == team_id).options(selectinload(Measurable.owner)).order_by(Measurable.position, Measurable.id)
        )
    ).all()
    scores = await session.execute(
        select(Score.measurable_id, Score.week_start, Score.value).where(
            Score.measurable_id.in_([measurable.id for measurable in measurables]),
            Score.week_start.between(weeks[0], weeks[-1]),
        )
    )
    values = {(measurable_id, week): value for measurable_id, week, value in scores}
    rows = [
        MeasurableRow(
            id=measurable.id,
            name=measurable.name,
            owner=UserRef.model_validate(measurable.owner),
            unit=measurable.unit,
            goal=Goal.from_measurable(measurable),
            cells=[score_cell(measurable, week, values.get((measurable.id, week)), clock) for week in weeks],
        )
        for measurable in measurables
    ]
    return Scorecard(weeks=weeks, current_week=clock.current_week, measurables=rows)


def score_action(previous: Decimal | None, value: Decimal | None) -> AuditAction:
    if previous is None:
        return AuditAction.CREATED
    if value is None:
        return AuditAction.DELETED
    return AuditAction.UPDATED


async def set_score(
    session: AsyncSession, current_user: CurrentUser, measurable_id: str, week_start: date, value: Decimal | None
) -> ScoreCell:
    measurable = await get_changeable_measurable(session, current_user, measurable_id)
    clock = await company_clock(session, measurable.team_id)
    ensure_scorecard_week(clock, week_start)
    previous = await get_score_value(session, measurable_id, week_start)
    if value is None:
        await session.execute(delete(Score).where(Score.measurable_id == measurable_id, Score.week_start == week_start))
    else:
        statement = insert(Score).values(
            measurable_id=measurable_id, week_start=week_start, value=value, updated_by_id=current_user.id
        )
        await session.execute(
            statement.on_conflict_do_update(
                index_elements=[Score.measurable_id, Score.week_start],
                set_={"value": value, "updated_by_id": current_user.id, "updated_at": utc_now()},
            )
        )
    if previous != value:
        record(
            session,
            user_id=current_user.id,
            team_id=measurable.team_id,
            entity=AuditEntity.SCORE,
            entity_id=f"{measurable_id}:{week_start}",
            label=score_issue_title(measurable.name, week_start, clock.today),
            action=score_action(previous, value),
            changes=[("value", previous, value)],
        )
    await session.commit()
    await publish_change(measurable.team_id, "scorecard")
    return score_cell(measurable, week_start, value, clock)
