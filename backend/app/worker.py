import asyncio
from datetime import datetime
from celery import Celery
from sqlalchemy.future import select

from app.core.config import settings
from app.core.db import async_session
from app.models.schema import Review
from app.services.cleaner import clean_text
from app.services.phobert_service import phobert_service
from app.services.rag_service import embed_and_store
from app.core.qdrant_client import init_qdrant

# Initialize Qdrant collection on startup/load of the worker
init_qdrant()

# Configure Celery App
celery_app = Celery(
    "shopee_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Ho_Chi_Minh",
    enable_utc=True,
)

async def _process_reviews_async(review_ids: list):
    async with async_session() as session:
        # Fetch reviews matching the list of IDs
        result = await session.execute(
            select(Review).filter(Review.id.in_(review_ids))
        )
        reviews = result.scalars().all()
        
        if not reviews:
            return f"No reviews found for IDs: {review_ids}"
            
        for review in reviews:
            try:
                # Mark status as processing
                review.processing_status = "processing"
                await session.commit()
                
                # 1. Cleaner processing
                cleaned = clean_text(review.raw_text)
                
                # 2. PhoBERT predictions
                pred = phobert_service.predict(cleaned)
                vector = phobert_service.get_embedding(cleaned)
                
                # 3. Store vector & metadata in Qdrant
                embed_and_store(
                    review_id=review.id,
                    product_id=review.product_id,
                    sentiment_label=pred["label"],
                    raw_text=review.raw_text,
                    star_rating=review.star_rating,
                    vector=vector
                )
                
                # 4. Save results to PostgreSQL
                review.clean_text = cleaned
                review.sentiment_label = pred["label"]
                review.processing_status = "completed"
                review.processed_at = datetime.utcnow()
                
            except Exception as e:
                print(f"Error processing review ID {review.id}: {e}")
                review.processing_status = "failed"
                
            await session.commit()
            
    return f"Processed {len(reviews)} reviews"

@celery_app.task(name="app.worker.process_review_batch")
def process_review_batch(review_ids: list):
    """
    Celery task to asynchronously clean review text, run PhoBERT sentiment
    and CLS embedding extraction, update DB records, and push vectors to Qdrant.
    """
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
    return loop.run_until_complete(_process_reviews_async(review_ids))
