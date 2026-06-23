from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func

from app.core.db import get_db
from app.models.schema import Product, Review
from app.services import rag_service

router = APIRouter(prefix="/api/products", tags=["analytics"])

class ProductResponse(BaseModel):
    id: str
    shop_id: str
    name: Optional[str] = None
    created_at: str
    dominant_label: Optional[str] = None
    total_reviews: int

class ProductStatsResponse(BaseModel):
    positive: int
    neutral: int
    negative: int
    total: int

class ReviewResponse(BaseModel):
    id: int
    raw_text: str
    star_rating: int
    sentiment_label: Optional[str] = None
    created_at: str

class ChatRequest(BaseModel):
    question: str

class ChatResponse(BaseModel):
    answer: str

@router.get("", response_model=List[ProductResponse])
async def get_products(db: AsyncSession = Depends(get_db)):
    try:
        # Query products ordered by created_at desc
        prod_result = await db.execute(select(Product).order_by(Product.created_at.desc()))
        products = prod_result.scalars().all()
        
        # Query review stats per product to compute total_reviews and dominant_label
        stats_result = await db.execute(
            select(
                Review.product_id,
                Review.sentiment_label,
                func.count(Review.id)
            )
            .group_by(Review.product_id, Review.sentiment_label)
        )
        stats_rows = stats_result.all()
        
        # Process stats: product_id -> {sentiment_label: count, "total": total}
        prod_stats = {}
        for pid, label, count in stats_rows:
            if pid not in prod_stats:
                prod_stats[pid] = {"positive": 0, "neutral": 0, "negative": 0, "total": 0}
            
            prod_stats[pid]["total"] += count
            if label in ["positive", "neutral", "negative"]:
                prod_stats[pid][label] = count
                
        response = []
        for p in products:
            stats = prod_stats.get(p.id, {"positive": 0, "neutral": 0, "negative": 0, "total": 0})
            
            # Determine dominant label
            dominant = None
            max_val = 0
            for lbl in ["positive", "neutral", "negative"]:
                if stats[lbl] > max_val:
                    max_val = stats[lbl]
                    dominant = lbl
            
            if stats["total"] > 0 and dominant is None:
                dominant = "neutral"
                
            response.append(ProductResponse(
                id=p.id,
                shop_id=p.shop_id,
                name=p.name,
                created_at=p.created_at.isoformat(),
                dominant_label=dominant,
                total_reviews=stats["total"]
            ))
            
        return response
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch products: {str(e)}"
        )

@router.get("/{product_id}/stats", response_model=ProductStatsResponse)
async def get_product_stats(product_id: str, db: AsyncSession = Depends(get_db)):
    try:
        # Check if product exists
        prod_exists = await db.execute(select(Product).filter(Product.id == product_id))
        if not prod_exists.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
            
        stats_result = await db.execute(
            select(
                Review.sentiment_label,
                func.count(Review.id)
            )
            .filter(Review.product_id == product_id)
            .group_by(Review.sentiment_label)
        )
        rows = stats_result.all()
        
        stats = {"positive": 0, "neutral": 0, "negative": 0, "total": 0}
        for label, count in rows:
            stats["total"] += count
            if label in ["positive", "neutral", "negative"]:
                stats[label] = count
                
        return ProductStatsResponse(**stats)
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch stats: {str(e)}"
        )

@router.get("/{product_id}/reviews", response_model=List[ReviewResponse])
async def get_product_reviews(product_id: str, limit: int = 5, db: AsyncSession = Depends(get_db)):
    try:
        # Check if product exists
        prod_exists = await db.execute(select(Product).filter(Product.id == product_id))
        if not prod_exists.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
            
        # Fetch latest reviews
        result = await db.execute(
            select(Review)
            .filter(Review.product_id == product_id)
            .order_by(Review.created_at.desc())
            .limit(limit)
        )
        reviews = result.scalars().all()
        
        return [
            ReviewResponse(
                id=r.id,
                raw_text=r.raw_text,
                star_rating=r.star_rating,
                sentiment_label=r.sentiment_label,
                created_at=r.created_at.isoformat() if r.created_at else ""
            )
            for r in reviews
        ]
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch reviews: {str(e)}"
        )

@router.post("/{product_id}/chat", response_model=ChatResponse)
async def chat_with_product(product_id: str, payload: ChatRequest, db: AsyncSession = Depends(get_db)):
    try:
        # Check if product exists
        prod_exists = await db.execute(select(Product).filter(Product.id == product_id))
        if not prod_exists.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
            
        # 1. Retrieve context
        context = await run_in_threadpool(
            rag_service.retrieve_context, 
            product_id=product_id, 
            query_text=payload.question, 
            top_k=5
        )
        
        if not context:
            return ChatResponse(answer="Không tìm thấy đánh giá nào liên quan đến sản phẩm này để phục vụ câu hỏi.")
            
        # 2. Generate summary
        answer = await run_in_threadpool(
            rag_service.generate_summary,
            context=context,
            query=payload.question
        )
        
        return ChatResponse(answer=answer)
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat pipeline failed: {str(e)}"
        )
