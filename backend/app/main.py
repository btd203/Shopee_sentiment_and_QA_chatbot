from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.db import engine, Base
from app.models.schema import Product, Review
from app.api.ingest import router as ingest_router
from app.api.analytics import router as analytics_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # On startup: Create database tables if they do not exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Initialize Qdrant collection
    from app.core.qdrant_client import init_qdrant
    init_qdrant()
    
    yield
    # On shutdown: Clean up connection pools
    await engine.dispose()

app = FastAPI(
    title="Shopee Sentiment Analysis Backend",
    description="Backend service for storing crawled Shopee reviews and executing ML analysis",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware to allow requests from Shopee pages via Chrome DevTools Console snippet
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register endpoints
app.include_router(ingest_router)
app.include_router(analytics_router)

@app.get("/health", tags=["health"])
async def health_check():
    return {"status": "ok"}
