import asyncio
from sqlalchemy.future import select
from sqlalchemy import func
from app.core.db import async_session
from app.models.schema import Review
from app.core.qdrant_client import qdrant_client, COLLECTION_NAME

async def check_status():
    async with async_session() as db:
        # Check review processing status counts
        status_query = await db.execute(
            select(Review.processing_status, func.count(Review.id))
            .group_by(Review.processing_status)
        )
        statuses = status_query.all()
        
        print("\n==========================================")
        print("POSTGRESQL PROCESSING STATUS COUNTS")
        print("==========================================")
        if not statuses:
            print("No reviews found in the database.")
        for status, count in statuses:
            print(f"Status '{status}': {count} reviews")
            
        # Check sentiment label counts
        sentiment_query = await db.execute(
            select(Review.sentiment_label, func.count(Review.id))
            .group_by(Review.sentiment_label)
        )
        sentiments = sentiment_query.all()
        
        print("\n==========================================")
        print("POSTGRESQL SENTIMENT LABEL COUNTS")
        print("==========================================")
        for label, count in sentiments:
            label_name = label if label else "NULL (Pending)"
            print(f"Label '{label_name}': {count} reviews")
            
        # Check Qdrant collection status
        print("\n==========================================")
        print("QDRANT VECTOR DATABASE COLLECTION")
        print("==========================================")
        try:
            col_info = qdrant_client.get_collection(COLLECTION_NAME)
            print(f"Collection Name: {COLLECTION_NAME}")
            print(f"Vector Count:    {col_info.points_count}")
            print(f"Vector Size:     {col_info.config.params.vectors.size}")
            print(f"Distance Metric: {col_info.config.params.vectors.distance}")
            print(f"Status:          {col_info.status}")
        except Exception as e:
            print(f"Failed to query Qdrant collection info: {e}")
        print("==========================================\n")

if __name__ == "__main__":
    asyncio.run(check_status())
