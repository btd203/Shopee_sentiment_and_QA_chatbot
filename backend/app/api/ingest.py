import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.db import get_db
from app.models.schema import Product, Review

router = APIRouter(prefix="/api/extension", tags=["ingest"])

class ReviewIngest(BaseModel):
    text: str = Field(..., min_length=1, description="Original review text")
    star_rating: int = Field(..., ge=1, le=5, description="Star rating (1-5)")

class IngestPayload(BaseModel):
    item_id: str = Field(..., min_length=1, description="Shopee product item ID")
    shop_id: str = Field(..., min_length=1, description="Shopee shop ID")
    reviews: List[ReviewIngest] = Field(..., min_length=1, description="List of review objects to ingest")

@router.post("/ingest", status_code=status.HTTP_200_OK)
async def ingest_reviews(payload: IngestPayload, db: AsyncSession = Depends(get_db)):
    try:
        # 1. Upsert Product
        result = await db.execute(select(Product).filter(Product.id == payload.item_id))
        product = result.scalars().first()
        
        if not product:
            product = Product(
                id=payload.item_id,
                shop_id=payload.shop_id,
                name=None
            )
            db.add(product)
            await db.flush()
        else:
            if product.shop_id != payload.shop_id:
                product.shop_id = payload.shop_id
                
        # 2. Add reviews (Chống trùng lặp)
        # Lấy danh sách các text đã tồn tại của product này
        existing_reviews = await db.execute(
            select(Review.raw_text).filter(Review.product_id == payload.item_id)
        )
        existing_texts = {row[0] for row in existing_reviews.all()}
        
        new_reviews = []
        for r in payload.reviews:
            if r.text not in existing_texts:
                review_obj = Review(
                    product_id=payload.item_id,
                    raw_text=r.text,
                    star_rating=r.star_rating,
                    clean_text=None,
                    sentiment_label=None,
                    processing_status="pending",
                    processed_at=None
                )
                new_reviews.append(review_obj)
                existing_texts.add(r.text) # Cập nhật set để tránh trùng ngay trong cùng payload
            
        if new_reviews:
            db.add_all(new_reviews)
            await db.commit()
        else:
            # Nếu tất cả đều đã tồn tại thì không commit
            pass
        
        # 3. Dispatch Celery task
        task_id = None
        if new_reviews:
            from app.worker import process_review_batch
            review_ids = [r.id for r in new_reviews]
            task = process_review_batch.delay(review_ids)
            task_id = task.id
        
        return {
            "status": "queued",
            "task_id": task_id
        }
        
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database ingestion failed: {str(e)}"
        )
