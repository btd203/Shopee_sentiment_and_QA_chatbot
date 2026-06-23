from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.db import Base

class Product(Base):
    __tablename__ = "products"

    id = Column(String, primary_key=True, index=True)  # Represents Shopee's item_id
    shop_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    # Relationship to reviews
    reviews = relationship("Review", back_populates="product", cascade="all, delete-orphan")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    product_id = Column(String, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_text = Column(String, nullable=False)
    clean_text = Column(String, nullable=True)
    star_rating = Column(Integer, nullable=False)
    sentiment_label = Column(String, nullable=True)  # "negative", "neutral", "positive"
    processing_status = Column(String, nullable=False, default="pending", server_default="pending")  # "pending", "processing", "completed", "failed"
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    processed_at = Column(DateTime, nullable=True)

    # Relationship to product
    product = relationship("Product", back_populates="reviews")
