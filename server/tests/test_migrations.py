import asyncio
from contextlib import asynccontextmanager

import pytest
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db.session import engine
from app.models import Base, Issue, Todo
from app.seed import seed_database
from conftest import SERVER_DIR, TEST_DATABASE_NAME, TEST_DATABASE_URL, drop_database, execute_sql, recreate_database

OWN_DATABASE_NAME = f"{TEST_DATABASE_NAME}_seed"


@pytest.fixture
def own_database():
    asyncio.run(recreate_database(OWN_DATABASE_NAME))
    url = TEST_DATABASE_URL.set(database=OWN_DATABASE_NAME)
    config = Config(str(SERVER_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url.render_as_string(hide_password=False).replace("%", "%%"))
    command.upgrade(config, "head")
    yield url
    asyncio.run(drop_database(OWN_DATABASE_NAME))


@asynccontextmanager
async def sessions_for(url):
    own_engine = create_async_engine(url)
    try:
        yield async_sessionmaker(own_engine, class_=AsyncSession, expire_on_commit=False)
    finally:
        await own_engine.dispose()


def test_migrations_have_a_single_head(alembic_config):
    assert len(ScriptDirectory.from_config(alembic_config).get_heads()) == 1


def test_empty_database_upgrades_to_head(alembic_config, migrated_database):
    head = ScriptDirectory.from_config(alembic_config).get_current_head()

    async def current_revision() -> str | None:
        async with engine.connect() as connection:
            revision = await connection.run_sync(
                lambda sync_connection: MigrationContext.configure(sync_connection).get_current_revision()
            )
        await engine.dispose()
        return revision

    assert asyncio.run(current_revision()) == head


def test_models_match_migrated_database(alembic_config, migrated_database):
    command.check(alembic_config)


def test_seed_loads_and_can_run_again(own_database):
    async def seed_twice_and_count() -> tuple[dict[str, int], dict[str, int]]:
        async with sessions_for(own_database) as sessions:
            await seed_database(settings.seed_path, sessions)
            expected = await seed_database(settings.seed_path, sessions)
            async with sessions() as session:
                actual = {
                    table.name: await session.scalar(select(func.count()).select_from(table))
                    for table in Base.metadata.sorted_tables
                    if table.name in expected
                }
        return expected, actual

    expected, actual = asyncio.run(seed_twice_and_count())
    assert actual == expected


def test_seed_rerun_keeps_changes_made_in_the_app(own_database):
    async def change_data_then_reseed() -> tuple[str | None, bool]:
        async with sessions_for(own_database) as sessions:
            await seed_database(settings.seed_path, sessions)
            async with sessions() as session, session.begin():
                seeded_issue = await session.get(Issue, "i5")
                seeded_issue.solved_at = settings.app_now
                seeded_issue.resolution_note = "Solved in the app"
                session.add(
                    Issue(
                        id="app_issue",
                        team_id=seeded_issue.team_id,
                        title=seeded_issue.title,
                        owner_id=seeded_issue.owner_id,
                        source_measurable_id=seeded_issue.source_measurable_id,
                        source_week_start=seeded_issue.source_week_start,
                    )
                )
            await seed_database(settings.seed_path, sessions)
            async with sessions() as session:
                reseeded_issue = await session.get(Issue, "i5")
                app_issue = await session.get(Issue, "app_issue")
        return reseeded_issue.resolution_note, app_issue is not None

    assert asyncio.run(change_data_then_reseed()) == ("Solved in the app", True)


def test_reseeding_its_own_database_leaves_the_shared_one_alone(seeded_database, own_database):
    async def delete_then_reseed_own() -> object:
        await execute_sql("DELETE FROM todos WHERE id = 't12'")
        try:
            async with sessions_for(own_database) as sessions:
                await seed_database(settings.seed_path, sessions)
            async with sessions_for(TEST_DATABASE_URL) as sessions, sessions() as session:
                return await session.get(Todo, "t12")
        finally:
            await seed_database(settings.seed_path)
            await engine.dispose()

    assert asyncio.run(delete_then_reseed_own()) is None
