from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.session import get_db
from app.main import create_app
from app.models import Base
from app.services.seed import ensure_initial_data


@pytest.fixture
async def db_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    yield session_factory
    await engine.dispose()


@pytest.fixture
async def db_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession]:
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="development",
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long",
        dev_auth_bypass=True,
        allowed_origins="http://localhost:5000",
        frontend_url="http://localhost:5000",
    )


@pytest.fixture
async def client(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> AsyncGenerator[AsyncClient]:
    app = create_app(settings_override=test_settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    async with db_session_factory() as session:
        await ensure_initial_data(session, test_settings)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client


@pytest.fixture(autouse=True)
def _reset_sheets_runtime_state() -> None:
    """Token em cache, travas e filas dos envios ao Google também vivem no processo."""
    from app.services.applications_sheets import reset_applications_sheets_state
    from app.services.enrollment_files import reset_enrollment_files_state
    from app.services.extension_hours_sheets import reset_sheets_runtime_state
    from app.services.google_drive import reset_google_drive_state

    reset_sheets_runtime_state()
    reset_applications_sheets_state()
    reset_enrollment_files_state()
    reset_google_drive_state()


@pytest.fixture(autouse=True)
def _reset_rate_limiters() -> None:
    """Os limitadores vivem na memória do processo; cada teste começa do zero."""
    from app.core.rate_limit import reset_all_limiters

    reset_all_limiters()
