import json
import re
import argparse
import asyncio
import httpx
import sys

# Khắc phục lỗi in tiếng Việt trên Windows Console
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# CẤU HÌNH CRAWL ĐÃ CHỐT
MAX_REVIEWS = 500
MAX_LOW_STAR = 100
BACKEND_URL = "http://localhost:8000/api/extension/ingest"

async def process_har(file_path):
    print(f"Đang đọc file HAR: {file_path}")
    try:
        with open(file_path, 'r', encoding='utf-8-sig') as f:
            har_data = json.load(f)
    except Exception as e:
        print(f"Lỗi đọc file: {e}")
        return
    
    entries = har_data.get('log', {}).get('entries', [])
    
    shop_id = None
    item_id = None
    all_reviews = {}  # Sử dụng dict để tự động loại bỏ review trùng lặp (trùng text)
    
    print("Đang tìm kiếm các request API get_ratings...")
    for entry in entries:
        req_url = entry.get('request', {}).get('url', '')
        if "get_ratings" in req_url:
            # Lấy shop_id và item_id từ URL param
            if not shop_id or not item_id:
                shop_match = re.search(r'shopid=(\d+)', req_url)
                item_match = re.search(r'itemid=(\d+)', req_url)
                if shop_match: shop_id = shop_match.group(1)
                if item_match: item_id = item_match.group(1)
            
            # Lấy dữ liệu JSON trả về
            resp_content = entry.get('response', {}).get('content', {}).get('text', '')
            encoding = entry.get('response', {}).get('content', {}).get('encoding', '')
            
            if resp_content:
                try:
                    if encoding == 'base64':
                        import base64
                        decoded_bytes = base64.b64decode(resp_content)
                        # Thử decode bằng utf-8, nếu lỗi thì bỏ qua
                        resp_content = decoded_bytes.decode('utf-8', errors='ignore')
                        
                    data = json.loads(resp_content)
                    ratings = data.get('data', {}).get('ratings', [])
                    if ratings:
                        for r in ratings:
                            text = r.get('comment', '')
                            if text:
                                text = text.strip()
                            if text:
                                all_reviews[text] = r.get('rating_star')
                except Exception:
                    pass
    
    if not all_reviews:
        print("❌ Không tìm thấy review nào có nội dung chữ trong file HAR. Hãy đảm bảo bạn đã lật trang review trong lúc record Network.")
        return
        
    print(f"✅ Đã tìm thấy tổng cộng {len(all_reviews)} review duy nhất từ file HAR.")
    
    # -----------------------------------------------------
    # ÁP DỤNG QUY TẮC PHÂN TẦNG (Stratified Filtering)
    # -----------------------------------------------------
    low_stars = []
    high_stars = []
    
    for text, star in all_reviews.items():
        if star in [1, 2, 3]:
            low_stars.append({"text": text, "star_rating": star})
        else:
            high_stars.append({"text": text, "star_rating": star})
            
    # Lấy tối đa 100 review (1,2,3 sao)
    selected_low = low_stars[:MAX_LOW_STAR]
    
    # Bù phần còn lại bằng review 4,5 sao để đạt tối đa 500
    remaining_quota = MAX_REVIEWS - len(selected_low)
    selected_high = high_stars[:remaining_quota]
    
    final_reviews = selected_low + selected_high
    
    print("\n📊 --- KẾT QUẢ SAU KHI LỌC ---")
    print(f"Mục tiêu: Tối đa {MAX_LOW_STAR} review 1-3 sao | Tối đa {MAX_REVIEWS} tổng cộng")
    print(f"- Số review 1-3 sao thu được: {len(selected_low)} (Lọc từ {len(low_stars)} có sẵn)")
    print(f"- Số review 4-5 sao thu được: {len(selected_high)} (Lọc từ {len(high_stars)} có sẵn)")
    print(f"-> TỔNG CỘNG CHUẨN BỊ GỬI: {len(final_reviews)}")
    print("------------------------------\n")
    
    if not shop_id or not item_id:
        print("❌ LỖI: Không tìm thấy shop_id và item_id trong URL API. Vui lòng record file HAR cẩn thận hơn.")
        return
        
    # Gửi lên Backend
    payload = {
        "item_id": item_id,
        "shop_id": shop_id,
        "reviews": final_reviews
    }
    
    print(f"🚀 Đang POST dữ liệu về {BACKEND_URL} ...")
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(BACKEND_URL, json=payload, timeout=30.0)
            resp.raise_for_status()
            res_data = resp.json()
            print(f"🎉 THÀNH CÔNG! Đã lưu vào Database. Task ID: {res_data.get('task_id')}")
        except httpx.HTTPStatusError as e:
            print(f"❌ Backend trả về lỗi: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            print(f"❌ Không thể kết nối tới Backend: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Script parse Shopee HAR file -> gửi vào Backend")
    parser.add_argument("file", help="Đường dẫn tới file HAR (VD: shopee.har)")
    args = parser.parse_args()
    
    asyncio.run(process_har(args.file))
