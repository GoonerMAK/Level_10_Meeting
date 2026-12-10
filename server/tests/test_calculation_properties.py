import random
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from math import floor
from zoneinfo import ZoneInfo

from hypothesis import given
from hypothesis import strategies as st

from app.calculations.issues import in_issue_order, score_issue_title
from app.calculations.meetings import SECTION_LENGTHS, meeting_rating, section_timer
from app.calculations.numbers import round_half_up, whole_percent
from app.calculations.rocks import rock_progress, rock_status
from app.calculations.scorecard import ScoreStatus, meets_goal, score_status
from app.calculations.time import SCORECARD_WEEKS, CompanyClock, quarter_of, week_start
from app.calculations.todos import completion_for_week
from app.models import Issue, Measurable, Milestone, Todo
from app.models.enums import GoalType, MeetingSection, RockStatus

CHICAGO = ZoneInfo("America/Chicago")

days = st.dates(min_value=date(2000, 1, 1), max_value=date(2100, 12, 31))
moments = st.datetimes(min_value=datetime(2000, 1, 1), max_value=datetime(2100, 12, 31), timezones=st.just(UTC))
zones = st.sampled_from(
    [ZoneInfo(name) for name in ("UTC", "America/Chicago", "Asia/Dhaka", "Australia/Lord_Howe", "America/St_Johns", "Europe/London")]
)
scores = st.decimals(min_value=-1000, max_value=1000, places=2)
seeded_statuses = st.sampled_from(list(RockStatus))


@given(days)
def test_week_start_is_the_monday_on_or_before_the_day(day):
    monday = week_start(day)
    assert monday.weekday() == 0
    assert timedelta(0) <= day - monday < timedelta(days=7)
    assert week_start(monday) == monday


@given(days)
def test_quarter_changes_only_on_the_first_day_of_january_april_july_and_october(day):
    quarter_starts = day.day == 1 and day.month in (1, 4, 7, 10)
    assert (quarter_of(day) != quarter_of(day - timedelta(days=1))) is quarter_starts
    assert quarter_of(day).startswith(f"{day.year}-Q")


@given(moments, zones)
def test_company_today_starts_at_local_midnight_and_ends_at_the_next(now, zone):
    clock = CompanyClock(now=now, timezone=zone)
    assert clock.start_of_day(clock.today) <= now < clock.start_of_day(clock.today + timedelta(days=1))


@given(moments, zones)
def test_scorecard_shows_consecutive_mondays_ending_this_week(now, zone):
    clock = CompanyClock(now=now, timezone=zone)
    weeks = clock.scorecard_weeks
    assert len(weeks) == SCORECARD_WEEKS
    assert weeks[-1] == clock.current_week == week_start(clock.today)
    assert all(later - earlier == timedelta(weeks=1) for earlier, later in pairwise(weeks))
    assert clock.last_closed_week == weeks[-2]


@given(st.data())
def test_whole_percent_is_the_nearest_whole_number_with_halves_rounded_up(data):
    total = data.draw(st.integers(min_value=1, max_value=10_000))
    part = data.draw(st.integers(min_value=0, max_value=total))
    exact = Fraction(part * 100, total)
    assert whole_percent(part, total) == floor(exact + Fraction(1, 2))
    assert 0 <= whole_percent(part, total) <= 100


@given(st.decimals(min_value=-10_000, max_value=10_000, places=6), st.integers(min_value=0, max_value=4))
def test_round_half_up_lands_within_half_a_step_and_rounds_halves_away_from_zero(value, places):
    step = Decimal(1).scaleb(-places)
    rounded = round_half_up(value, places)
    assert rounded.as_tuple().exponent == -places
    assert abs(rounded - value) <= step / 2
    if abs(rounded - value) == step / 2:
        assert abs(rounded) > abs(value)


@given(st.lists(st.integers(min_value=1, max_value=10), min_size=1, max_size=50))
def test_meeting_rating_is_the_mean_to_one_decimal_within_the_ratings_given(ratings):
    rating = meeting_rating(ratings)
    assert rating is not None
    assert rating.as_tuple().exponent == -1
    assert min(ratings) <= rating <= max(ratings)
    assert abs(rating - Decimal(sum(ratings)) / len(ratings)) <= Decimal("0.05")
    assert meeting_rating(random.Random(len(ratings)).sample(ratings, len(ratings))) == rating


@given(st.sampled_from(list(MeetingSection)), moments, st.integers(min_value=-600, max_value=600))
def test_a_section_is_over_time_exactly_when_now_is_past_its_end(section, started_at, seconds_past_end):
    now = started_at + SECTION_LENGTHS[section] + timedelta(seconds=seconds_past_end)
    timer = section_timer(section, started_at, now)
    assert timer.ends_at == started_at + SECTION_LENGTHS[section]
    assert timer.over_time is (seconds_past_end > 0)


issues = st.lists(
    st.builds(
        lambda priority, created_at: (priority, created_at),
        st.none() | st.integers(min_value=1, max_value=5),
        moments,
    ),
    max_size=20,
).map(lambda rows: [Issue(id=f"issue-{index}", priority=priority, created_at=created_at) for index, (priority, created_at) in enumerate(rows)])


@given(issues, st.randoms())
def test_issue_order_ignores_input_order_and_puts_high_priority_first_and_no_priority_last(items, rnd):
    ordered = [issue.id for issue in in_issue_order(items)]
    shuffled = rnd.sample(items, len(items))
    assert [issue.id for issue in in_issue_order(shuffled)] == ordered
    assert sorted(ordered) == sorted(issue.id for issue in items)
    by_id = {issue.id: issue for issue in items}
    ranks = [-(by_id[issue_id].priority or 0) if by_id[issue_id].priority is not None else 1 for issue_id in ordered]
    assert ranks == sorted(ranks)


@given(st.text(min_size=1, max_size=40), days, days)
def test_score_issue_title_names_the_measurable_and_adds_the_year_only_for_another_year(name, week, today):
    title = score_issue_title(name, week, today)
    assert title.startswith(f"{name}, week of ")
    assert title.endswith(f", {week.year}") is (week.year != today.year)


@given(scores, scores)
def test_at_least_and_at_most_both_hold_only_when_the_score_equals_the_goal(goal, score):
    at_least = meets_goal(Measurable(goal_type=GoalType.AT_LEAST, goal_value=goal), score)
    at_most = meets_goal(Measurable(goal_type=GoalType.AT_MOST, goal_value=goal), score)
    exactly = meets_goal(Measurable(goal_type=GoalType.EXACTLY, goal_value=goal), score)
    assert at_least or at_most
    assert (at_least and at_most) is exactly is (score == goal)


@given(scores, scores, scores)
def test_between_means_at_least_the_low_end_and_at_most_the_high_end(low, high, score):
    low, high = min(low, high), max(low, high)
    between = meets_goal(Measurable(goal_type=GoalType.BETWEEN, goal_min=low, goal_max=high), score)
    at_least_low = meets_goal(Measurable(goal_type=GoalType.AT_LEAST, goal_value=low), score)
    at_most_high = meets_goal(Measurable(goal_type=GoalType.AT_MOST, goal_value=high), score)
    assert between is (at_least_low and at_most_high)


@given(days, days)
def test_a_missing_score_is_pending_only_for_the_current_week_or_later(week, current_week):
    measurable = Measurable(goal_type=GoalType.AT_LEAST, goal_value=Decimal(1))
    expected = ScoreStatus.PENDING if week >= current_week else ScoreStatus.OFF_TRACK
    assert score_status(measurable, None, week, current_week) is expected


milestones = st.lists(st.builds(lambda due, done: Milestone(due_date=due, done=done), days, st.booleans()), max_size=20)


@given(seeded_statuses, milestones, days)
def test_rock_status_is_complete_if_seeded_so_and_otherwise_off_track_when_anything_is_past_due(seeded, items, today):
    past_due = any(not item.done and item.due_date < today for item in items)
    status = rock_status(seeded, items, today)
    if seeded is RockStatus.COMPLETE:
        assert status is RockStatus.COMPLETE
    else:
        assert (status is RockStatus.OFF_TRACK) is (seeded is RockStatus.OFF_TRACK or past_due)
    assert rock_status(seeded, list(reversed(items)), today) is status


@given(seeded_statuses, milestones.filter(lambda items: any(not item.done for item in items)), st.data())
def test_finishing_one_more_milestone_never_lowers_rock_progress(seeded, items, data):
    open_indexes = [index for index, item in enumerate(items) if not item.done]
    finished = data.draw(st.sampled_from(open_indexes))
    after = [Milestone(due_date=item.due_date, done=item.done or index == finished) for index, item in enumerate(items)]
    assert rock_progress(seeded, items) <= rock_progress(seeded, after)
    assert 0 <= rock_progress(seeded, after) <= 100


def local_moment(day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=CHICAGO)


todo_rows = st.lists(
    st.tuples(
        st.integers(min_value=-10, max_value=16),
        st.none() | st.tuples(st.integers(min_value=-3, max_value=20), st.times()),
    ),
    max_size=30,
)
mondays = days.map(week_start)


def todos_from(rows, week: date) -> list[Todo]:
    return [
        Todo(
            due_date=week + timedelta(days=due_offset),
            done_at=None if done is None else local_moment(week + timedelta(days=done[0]), done[1]),
        )
        for due_offset, done in rows
    ]


@given(todo_rows, mondays)
def test_completion_counts_only_todos_due_that_week_and_meets_target_at_ninety_percent(rows, week):
    todos = todos_from(rows, week)
    clock = CompanyClock(now=datetime(2026, 1, 1, tzinfo=UTC), timezone=CHICAGO)
    completion = completion_for_week(todos, week, clock)
    due = [todo for todo in todos if week <= todo.due_date <= week + timedelta(days=6)]
    if not due:
        assert completion is None
        return
    assert completion is not None
    sunday = week + timedelta(days=6)
    done_on_time = [todo for todo in due if todo.done_at is not None and todo.done_at.astimezone(CHICAGO).date() <= sunday]
    assert completion.due == len(due)
    assert completion.done == len(done_on_time)
    assert completion.meets_target is (completion.done * 10 >= completion.due * 9)
    assert completion.rate_percent == whole_percent(completion.done, completion.due)


@given(todo_rows, mondays, st.integers(min_value=-104, max_value=104), st.randoms())
def test_completion_is_the_same_when_every_date_moves_by_whole_weeks_or_the_list_is_shuffled(rows, week, weeks_moved, rnd):
    clock = CompanyClock(now=datetime(2026, 1, 1, tzinfo=UTC), timezone=CHICAGO)
    moved_week = week + timedelta(weeks=weeks_moved)
    original = completion_for_week(todos_from(rows, week), week, clock)
    assert completion_for_week(todos_from(rows, moved_week), moved_week, clock) == original
    assert completion_for_week(rnd.sample(todos_from(rows, week), len(rows)), week, clock) == original
