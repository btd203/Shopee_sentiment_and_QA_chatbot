import asyncio
from sqlalchemy.future import select
from app.core.db import async_session
from app.models.schema import Review
from app.worker import process_review_batch

async def trigger_pending():
    async with async_session() as db:
        result = await db.execute(
            select(Review.id).filter(Review.processing_status == "pending")
        )
        review_ids = [row[0] for row in result.all()]
        
        if not review_ids:
            print("No pending reviews found in database.")
            return
            
        print(f"Found {len(review_ids)} pending reviews. Dispatching Celery task...")
        # Dispatch in batches of 50 to Celery
        batch_size = 50
        for i in range(0, len(review_ids), batch_size):
            batch = review_ids[i:i+batch_size]
            task = process_review_batch.delay(batch)
            print(f"Dispatched batch {i//batch_size + 1} ({len(batch)} reviews). Task ID: {task.id}")

if __name__ == "__main__":
    asyncio.run(trigger_pending())
