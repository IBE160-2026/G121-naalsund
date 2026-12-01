from httpx import ASGITransport, AsyncClient

from app.core.db import get_session


async def test_health_ok(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_lifespan_ran_alembic_upgrade(client: AsyncClient, database_url: str) -> None:
    # `alembic upgrade head` creates its version table even with no revisions.
    from sqlalchemy import inspect
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(database_url)
    async with engine.connect() as conn:
        tables = await conn.run_sync(lambda c: inspect(c).get_table_names())
    await engine.dispose()
    assert "alembic_version" in tables


async def test_health_db_down_returns_503_without_details(app_env: None, caplog) -> None:
    import logging

    caplog.set_level(logging.DEBUG)
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.main import create_app

    bad_url = "postgresql+asyncpg://nobody:secretpw@127.0.0.1:1/nodb"
    engine = create_async_engine(bad_url)
    sessions = async_sessionmaker(engine)

    async def broken_session():
        async with sessions() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_session] = broken_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        response = await c.get("/api/health")
    await engine.dispose()

    assert response.status_code == 503
    assert response.json() == {
        "error": {"code": "database_unavailable", "message": "The database is not reachable."}
    }
    assert "secretpw" not in response.text
    assert "127.0.0.1" not in response.text
    for record in caplog.records:
        text = record.getMessage() + (record.exc_text or "") + str(record.exc_info or "")
        for leak in ("secretpw", "127.0.0.1", "nobody", "Traceback"):
            assert leak not in text
    assert "Traceback" not in caplog.text


async def test_docs_on_locally_and_openapi_path(client: AsyncClient) -> None:
    assert (await client.get("/api/openapi.json")).status_code == 200
    assert (await client.get("/api/docs")).status_code == 200


def test_docs_off_in_demo(app_env: None, monkeypatch) -> None:
    from app.core.settings import get_settings
    from app.main import create_app

    monkeypatch.setenv("APP_ENV", "demo")
    get_settings.cache_clear()
    app = create_app()
    assert app.docs_url is None
    get_settings.cache_clear()


async def test_demo_docs_404_and_openapi_200(app_env: None, monkeypatch) -> None:
    from app.core.settings import get_settings
    from app.main import create_app

    monkeypatch.setenv("APP_ENV", "demo")
    get_settings.cache_clear()
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        docs = await c.get("/api/docs")
        spec = await c.get("/api/openapi.json")
    get_settings.cache_clear()
    assert docs.status_code == 404
    assert docs.json()["error"]["code"] == "not_found"
    assert spec.status_code == 200


async def test_head_health_without_csrf_header(client: AsyncClient) -> None:
    assert (await client.head("/api/health")).status_code == 200
