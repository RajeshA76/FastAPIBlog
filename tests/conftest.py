# where we put fixtures other type of setup for pytest

import asyncio
import os
import sys
from collections.abc import AsyncGenerator

os.environ["DATABASE_URL"] = ("postgresql+psycopg://bloguser:blogpass@127.0.0.1/test_blog")

os.environ["S3_BUCKET_NAME"] = "test-bucket"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing-only"

os.environ["S3_ACCESS_KEY_ID"] = "testing"
os.environ["S3_SECRET_ACCESS_KEY"] = "testing"
os.environ["S3_REGION"] = "us-east-1"

os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

import boto3
import pytest
from httpx import ASGITransport,AsyncClient
from moto import mock_aws
from sqlalchemy.ext.asyncio import AsyncSession,async_sessionmaker,create_async_engine
from sqlalchemy.pool import NullPool

from database import get_db,Base
from main import app


pytest_plugins = ["anyio"] # it helps us to write async test functions, it is used as decorator

@pytest.fixture(scope="session") # It runs once for entire test session
def anyio_backend():
    # Psycopg async can't run on Windows' default ProactorEventLoop,
    # so use a SelectorEventLoop there.
    if sys.platform == "win32":
        return ("asyncio", {"loop_factory": asyncio.SelectorEventLoop})
    return "asyncio"


"""
Transactional Rollback Pattern -> We create all of the database tables at once at start of the test session
Then each individual test runs inside a db transaction
After each test completes we rollback that transaction
at the end of transaction, we drop all of db tables
"""

@pytest.fixture(scope="session")
def test_engine():
    engine = create_async_engine(
        os.environ["DATABASE_URL"],
        poolclass = NullPool, # which disables connection pooling entirely
    )
    return engine

@pytest.fixture(scope="session")
async def setup_database(test_engine):
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all) # create all tables

    yield

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all) # Drop all Tables

    await test_engine.dispose()


@pytest.fixture # default scope -> function scope
async def db_session(
    test_engine,
    setup_database,
)-> AsyncGenerator[AsyncSession]:

    conn = await test_engine.connect()
    trans = await conn.begin()

    test_async_session = async_sessionmaker(
        bind=conn,
        class_ = AsyncSession,
        expire_on_commit= False,
        join_transaction_mode = "create_savepoint", # fake commit , instead of doing real commit it saves savepoint. nothing actually commited
    )

    async with test_async_session() as session:
        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()
            await conn.close()


@pytest.fixture
def mocked_aws():
    with mock_aws():
        s3 = boto3.client("s3",region_name="us-east-1")
        s3.create_bucket(Bucket=os.environ["S3_BUCKET_NAME"])
        yield s3

# Dependency Overwrites
@pytest.fixture
async def client(
    db_session: AsyncSession,
    mocked_aws,
) -> AsyncGenerator[AsyncClient]:

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport= ASGITransport(app=app),
        base_url = "http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


"""
AsyncClient with ASGI transport doesn't run app lifecycle events
"""

## Auth Helpers

async def create_test_user(
        client: AsyncClient,
        username: str = "testuser",
        email: str = "test@example.com",
        password: str = "testpassword123!"
)-> dict:
    response = await client.post("/api/users",
                                 json= {
                                     "username": username,
                                     "password": password,
                                     "email": email
                                 })

    assert response.status_code == 201 , f"Failed to create user: {response.text}"
    return response.json()

async def login_user(
        client: AsyncClient,
        email:str= "test@example.com",
        password: str = "testpassword123!"
):
    response = await client.post("/api/users/token",
                                 data={
                                     "username": email,
                                     "password": password
                                 })
    assert response.status_code == 200, f"Failed to login: {response.text}"
    return response.json()["access_token"]

def auth_header(token:str)-> dict[str,str]:
    return {"Authorization": f"Bearer {token}"}