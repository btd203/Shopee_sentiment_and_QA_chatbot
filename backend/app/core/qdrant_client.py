from qdrant_client import QdrantClient
from qdrant_client.http import models
from app.core.config import settings

# Initialize Qdrant Client
qdrant_client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)

COLLECTION_NAME = "shopee_reviews"

def init_qdrant():
    """
    Initialize Qdrant collection on application startup.
    Creates 'shopee_reviews' collection if it does not exist.
    """
    try:
        # Get all existing collections
        collections_response = qdrant_client.get_collections()
        collections = [col.name for col in collections_response.collections]
        
        if COLLECTION_NAME not in collections:
            qdrant_client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=models.VectorParams(
                    size=768,  # PhoBERT embedding CLS vector size (768-dim)
                    distance=models.Distance.COSINE
                )
            )
            print(f"Successfully created Qdrant collection: {COLLECTION_NAME}")
        else:
            print(f"Qdrant collection '{COLLECTION_NAME}' already exists.")
            
    except Exception as e:
        print(f"Failed to initialize Qdrant collection: {e}")
        # Log error but don't crash the server so other parts of backend can run if Qdrant isn't ready
