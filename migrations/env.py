import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.db import SCHEMA, Base
from app.settings import settings


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata,
                      version_table="alembic_version", version_table_schema=SCHEMA,
                      include_schemas=True)
    with context.begin_transaction():
        context.run_migrations()


async def main():
    engine = create_async_engine(settings.database_url)
    async with engine.begin() as conn:
        await conn.exec_driver_sql(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    async with engine.connect() as conn:
        await conn.run_sync(run)
        await conn.commit()
    await engine.dispose()


asyncio.run(main())
