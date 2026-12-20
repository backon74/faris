from uuid import UUID

import pytest

from app.services.db import Database
from tests.conftest import TEST_DATABASE_URL, needs_database

pytestmark = needs_database
STAFF = UUID("00000000-0000-4000-a000-0000000000f1")


class Rollback(Exception):
    pass


@pytest.fixture
async def db():
    database = Database(TEST_DATABASE_URL, max_size=2)
    await database.open()
    async with database.connection() as connection:
        await connection.execute("reset role")
        await connection.execute(
            "insert into auth.users (id, email) values (%s, 'staff@example.com') on conflict do nothing",
            (STAFF,),
        )
        await connection.execute("set role service_role")
    yield database
    async with database.connection() as connection:
        await connection.execute("reset role")
        await connection.execute("delete from auth.users where id = %s", (STAFF,))
    await database.close()


async def test_connections_use_the_service_role(db):
    async with db.connection() as connection:
        row = await (await connection.execute("select current_user")).fetchone()
    assert row["current_user"] == "service_role"


async def test_a_staff_transaction_records_the_actor(db):
    with pytest.raises(Rollback):
        async with db.staff_transaction(STAFF) as connection:
            office = await (
                await connection.execute(
                    "insert into public.offices (name_en, name_ar) values ('T', 'ت') returning id"
                )
            ).fetchone()
            audit = await (
                await connection.execute(
                    "select actor_id from public.audit_log where table_name = 'offices' and record_id = %s",
                    (str(office["id"]),),
                )
            ).fetchone()
            assert audit["actor_id"] == STAFF
            raise Rollback


async def test_the_actor_does_not_leak_to_the_next_transaction(db):
    with pytest.raises(Rollback):
        async with db.staff_transaction(STAFF):
            raise Rollback
    async with db.transaction() as connection:
        row = await (
            await connection.execute("select current_setting('app.actor_id', true) as actor")
        ).fetchone()
    assert not row["actor"]


async def test_the_api_cannot_change_the_audit_log(db):
    with pytest.raises(Exception, match="permission denied"):
        async with db.transaction() as connection:
            await connection.execute("delete from public.audit_log")


async def test_settings_are_read_from_the_table(db):
    assert (await db.settings())["passages_k"] == 10
