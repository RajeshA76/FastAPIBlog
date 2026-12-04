# from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession,async_sessionmaker,create_async_engine
from sqlalchemy.orm import DeclarativeBase#, sessionmaker

from config import settings


DATABASE_URL = f"postgresql+psycopg://{settings.database_user}:{settings.database_password.get_secret_value()}@{settings.database_host}/{settings.database_name}"

engine = create_async_engine(
    DATABASE_URL,
    # connect_args={"check_same_thread": False}, # sqlite3 blocks cross-thread use by default; FastAPI uses a thread pool, so allow it
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit= False,
) # factory the creates database sessions, it is transaction with the db


class Base(DeclarativeBase):
    pass


async def get_db(): # dependency function that provides sessions to our routes
    async with AsyncSessionLocal() as session:
        yield session



# SQLite can't handle concurrent writes well
# You can't just delete and recreate a production db
# createall is not a migration system