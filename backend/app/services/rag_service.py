from qdrant_client.http import models
from app.core.qdrant_client import qdrant_client, COLLECTION_NAME

from app.services.phobert_service import phobert_service
from app.services.cleaner import clean_text
from app.core.config import settings
from openai import OpenAI

def embed_and_store(
    review_id: int, 
    product_id: str, 
    sentiment_label: str, 
    raw_text: str, 
    star_rating: int, 
    vector: list
):
    """
    Store review vector embedding in Qdrant Vector DB with relevant payload metadata.
    """
    try:
        qdrant_client.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                models.PointStruct(
                    id=review_id,
                    vector=vector,
                    payload={
                        "review_id": review_id,
                        "product_id": product_id,
                        "star_rating": star_rating,
                        "sentiment_label": sentiment_label,
                        "raw_text": raw_text
                    }
                )
            ]
        )
    except Exception as e:
        print(f"Failed to store vector in Qdrant for review {review_id}: {e}")
        raise e

def retrieve_context(product_id: str, query_text: str, top_k: int = 5):
    """
    Retrieve top_k relevant reviews from Qdrant for a given product_id.
    """
    try:
        # Clean and tokenize query text
        cleaned_query = clean_text(query_text)
        
        # Get embedding vector
        query_vector = phobert_service.get_embedding(cleaned_query)
        
        # Define filter for product_id
        product_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="product_id",
                    match=models.MatchValue(value=product_id)
                )
            ]
        )
        
        # Search Qdrant
        search_result = qdrant_client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_vector,
            query_filter=product_filter,
            limit=top_k
        )
        
        # Extract raw texts
        context_texts = [hit.payload.get("raw_text", "") for hit in search_result if hit.payload]
        return [text for text in context_texts if text]
    except Exception as e:
        print(f"Error retrieving context from Qdrant: {e}")
        return []

def generate_summary(context: list, query: str) -> str:
    """
    Call DeepSeek LLM via OpenAI-compatible SDK to answer the query based on review context.
    """
    try:
        openai_client = OpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL
        )
        
        system_prompt = (
            "Bạn là một trợ lý AI chuyên nghiệp phân tích đánh giá sản phẩm Shopee. "
            "Dưới đây là một số đánh giá thực tế của khách hàng về sản phẩm.\n"
            "Hãy tổng hợp thông tin từ các đánh giá này để trả lời câu hỏi của người dùng một cách trung thực, khách quan và ngắn gọn bằng tiếng Việt.\n"
            "Chỉ trả lời dựa trên thông tin được cung cấp trong đánh giá. Nếu đánh giá không chứa câu trả lời, hãy nêu rõ điều đó."
        )
        
        context_str = "\n".join([f"- {text}" for text in context])
        user_prompt = f"--- BẮT ĐẦU CÁC ĐÁNH GIÁ ---\n{context_str}\n--- KẾT THÚC CÁC ĐÁNH GIÁ ---\n\nCâu hỏi: {query}"
        
        response = openai_client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3
        )
        
        return response.choices[0].message.content
    except Exception as e:
        print(f"Error generating summary from DeepSeek: {e}")
        return f"Không thể lấy câu trả lời từ AI do lỗi hệ thống: {str(e)}"
