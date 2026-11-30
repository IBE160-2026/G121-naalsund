import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.pg


async def test_health_on_postgres(pg_client: AsyncClient) -> None:
    response = await pg_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
