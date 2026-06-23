import pytest
import pytest_asyncio
import asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.core.db import get_db, engine, Base
from app.models.schema import Product, Review

TEST_ITEM_ID = "test-item-999"
TEST_SHOP_ID = "test-shop-999"

@pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for each test case."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest.mark.asyncio
async def test_health_check():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

@pytest.mark.asyncio
async def test_ingest_endpoint_valid():
    # 1. First, call the API to ingest review data
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        payload = {
            "item_id": TEST_ITEM_ID,
            "shop_id": TEST_SHOP_ID,
            "reviews": [
                {"text": "Test review 1", "star_rating": 5},
                {"text": "Test review 2", "star_rating": 2}
            ]
        }
        response = await ac.post("/api/extension/ingest", json=payload)
        
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "queued"
    assert "task_id" in data
    
    # 2. Check the Database directly to verify data was stored
    db_generator = get_db()
    db: AsyncSession = await anext(db_generator)
    try:
        # Verify Product was created
        prod_result = await db.execute(select(Product).filter(Product.id == TEST_ITEM_ID))
        prod = prod_result.scalars().first()
        assert prod is not None
        assert prod.shop_id == TEST_SHOP_ID
        
        # Verify Reviews were created
        rev_result = await db.execute(select(Review).filter(Review.product_id == TEST_ITEM_ID))
        reviews = rev_result.scalars().all()
        assert len(reviews) == 2
        
        texts = {r.raw_text for r in reviews}
        assert "Test review 1" in texts
        assert "Test review 2" in texts
        
        ratings = {r.star_rating for r in reviews}
        assert 5 in ratings
        assert 2 in ratings

        for r in reviews:
            assert r.sentiment_label is None
            assert r.processing_status == "pending"
            assert r.processed_at is None
        
        # Cleanup test data
        await db.delete(prod)  # Cascade will delete reviews too
        await db.commit()
    finally:
        await db.close()

@pytest.mark.asyncio
async def test_ingest_endpoint_invalid():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Payload with missing star_rating
        payload_missing_rating = {
            "item_id": TEST_ITEM_ID,
            "shop_id": TEST_SHOP_ID,
            "reviews": [
                {"text": "Missing star rating"}
            ]
        }
        response = await ac.post("/api/extension/ingest", json=payload_missing_rating)
        assert response.status_code == 422
        
        # Payload with star_rating out of range (6)
        payload_invalid_rating = {
            "item_id": TEST_ITEM_ID,
            "shop_id": TEST_SHOP_ID,
            "reviews": [
                {"text": "Star rating too high", "star_rating": 6}
            ]
        }
        response = await ac.post("/api/extension/ingest", json=payload_invalid_rating)
        assert response.status_code == 422
        
        # Payload with empty text
        payload_empty_text = {
            "item_id": TEST_ITEM_ID,
            "shop_id": TEST_SHOP_ID,
            "reviews": [
                {"text": "", "star_rating": 3}
            ]
        }
        response = await ac.post("/api/extension/ingest", json=payload_empty_text)
        assert response.status_code == 422
