"""Database access (design contract, Section 4).

One connection pool. Every connection switches to service_role, so the API
has the rights the contract gives the service role key, and no more.
Staff writes go through staff_transaction(actor_id), which sets
app.actor_id for the transaction, so the audit and updated_by triggers know
who made the change. The setting is local to the transaction.
"""

import re
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

SETTINGS_TTL_SECONDS = 60
ROLE_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")


class Database:
    def __init__(self, url: str, role: str = "service_role", min_size: int = 1, max_size: int = 10):
        if not ROLE_NAME.match(role):
            raise ValueError(f"invalid database role {role!r}")
        self.url = url
        self.role = role
        self._role = role
        self.pool = AsyncConnectionPool(
            url,
            min_size=min_size,
            max_size=max_size,
            open=False,
            kwargs={"autocommit": True, "row_factory": dict_row},
            configure=self._configure,
        )
        self._settings: dict[str, Any] = {}
        self._settings_read_at = 0.0

    async def _configure(self, connection: AsyncConnection) -> None:
        await connection.execute(f"set role {self._role}")

    async def open(self) -> None:
        await self.pool.open(wait=True, timeout=30)

    async def close(self) -> None:
        await self.pool.close()

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[AsyncConnection]:
        async with self.pool.connection() as connection:
            yield connection

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncConnection]:
        async with self.pool.connection() as connection, connection.transaction():
            yield connection

    @asynccontextmanager
    async def staff_transaction(self, actor_id: UUID) -> AsyncIterator[AsyncConnection]:
        """A transaction for a staff write. actor_id is the user id from the JWT."""
        async with self.transaction() as connection:
            await connection.execute("select set_config('app.actor_id', %s, true)", (str(actor_id),))
            yield connection

    async def ping(self) -> None:
        async with self.connection() as connection:
            await connection.execute("select 1")

    def forget_settings(self) -> None:
        """Read the settings table again on the next call (after an admin change)."""
        self._settings_read_at = 0.0

    async def settings(self) -> dict[str, Any]:
        """The settings table (model names, thresholds), cached for a minute."""
        if time.monotonic() - self._settings_read_at > SETTINGS_TTL_SECONDS:
            async with self.connection() as connection:
                rows = await (await connection.execute("select key, value from public.settings")).fetchall()
            self._settings = {row["key"]: row["value"] for row in rows}
            self._settings_read_at = time.monotonic()
        return self._settings
