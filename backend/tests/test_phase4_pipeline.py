import pytest
import pytest_asyncio
import asyncio
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db, engine, Base
from app.models.schema import Product, Review
from app.services.cleaner import clean_text
from app.services.phobert_service import phobert_service
from app.core.qdrant_client import qdrant_client, COLLECTION_NAME
from app.services.rag_service import embed_and_store
from app.worker import _process_reviews_async

TEST_ITEM_ID = "test-item-phobert"
TEST_SHOP_ID = "test-shop-phobert"

@pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Cleanup test product
    db_generator = get_db()
    db: AsyncSession = await anext(db_generator)
    try:
        prod_result = await db.execute(select(Product).filter(Product.id == TEST_ITEM_ID))
        prod = prod_result.scalars().first()
        if prod:
            await db.delete(prod)
            await db.commit()
    finally:
        await db.close()
    await engine.dispose()

def test_cleaner_preprocessing():
    # Test unicode normalization, emojis, shopee specific headers, and pyvi word segmentation
    raw_text = "Sản phẩm tốt!  Đóng gói:Cẩn thận\nChất liệu:Nhựa ABS cứng cáp. Giao hàng rất nhanh 🥰. Thích cực kỳ."
    cleaned = clean_text(raw_text)
    
    assert "tốt" in cleaned
    assert "cẩn_thận" in cleaned
    assert "nhựa abs" in cleaned
    assert "giao hàng" in cleaned or "giao_hàng" in cleaned
    # Ensure emojis are removed
    assert "🥰" not in cleaned
    # Check lowercase
    assert "Sản" not in cleaned
    # Check pyvi word segmentation format (underscores used to link words like "giao_hàng", "sản_phẩm" or "cứng_cáp")
    assert "giao_hàng" in cleaned or "sản_phẩm" in cleaned or "cứng_cáp" in cleaned

def test_phobert_inference_and_embeddings():
    test_phrase = "sản_phẩm dùng rất tốt , giao_hàng nhanh"
    
    # 1. Test sentiment predictions
    pred = phobert_service.predict(test_phrase)
    assert "label" in pred
    assert "confidence" in pred
    assert pred["label"] in ["positive", "neutral", "negative"]
    assert pred["label"] == "positive"
    assert pred["confidence"] > 0.5
    
    # 2. Test CLS token embedding extraction
    vector = phobert_service.get_embedding(test_phrase)
    assert isinstance(vector, list)
    assert len(vector) == 768
    assert all(isinstance(val, float) for val in vector)

def test_qdrant_client_collection():
    # Verify collection exists in Qdrant Vector DB
    collections_response = qdrant_client.get_collections()
    collections = [col.name for col in collections_response.collections]
    assert COLLECTION_NAME in collections

@pytest.mark.asyncio
async def test_full_worker_pipeline():
    # 1. Create a dummy product and review in the Database with 'pending' status
    from app.core.db import async_session
    
    async with async_session() as db:
        product = Product(id=TEST_ITEM_ID, shop_id=TEST_SHOP_ID, name="PhoBERT Pipeline Test Product")
        db.add(product)
        await db.flush()
        
        review = Review(
            product_id=TEST_ITEM_ID,
            raw_text="Giao hàng siêu nhanh luôn á, dùng thử thấy rất ưng ý, vote 5 sao",
            star_rating=5,
            processing_status="pending"
        )
        db.add(review)
        await db.commit()
        review_id = review.id

    # 2. Call worker processing async logic manually to simulate Celery task execution
    result = await _process_reviews_async([review_id])
    assert "Processed 1 reviews" in result
    
    # 3. Retrieve DB record and verify updates
    async with async_session() as db:
        updated_result = await db.execute(select(Review).filter(Review.id == review_id))
        updated_review = updated_result.scalars().first()
        
        assert updated_review.processing_status == "completed"
        assert updated_review.clean_text is not None
        assert "ưng_ý" in updated_review.clean_text
        assert updated_review.sentiment_label == "positive"
        assert updated_review.processed_at is not None
        
        # 4. Retrieve point from Qdrant and verify point metadata
        points = qdrant_client.retrieve(
            collection_name=COLLECTION_NAME,
            ids=[review_id]
        )
        assert len(points) == 1
        point = points[0]
        assert point.payload["review_id"] == review_id
        assert point.payload["product_id"] == TEST_ITEM_ID
        assert point.payload["sentiment_label"] == "positive"
        assert point.payload["star_rating"] == 5
        assert point.payload["raw_text"] == "Giao hàng siêu nhanh luôn á, dùng thử thấy rất ưng ý, vote 5 sao"
