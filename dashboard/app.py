import streamlit as st
import requests
import pandas as pd
import plotly.express as px
from datetime import datetime

# Setup Page Configuration
st.set_page_config(
    page_title="Shopee Sentiment & RAG Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Backend URL configuration
BACKEND_URL = st.sidebar.text_input("Backend URL", value="http://127.0.0.1:8000")

# Custom Stylesheet for Premium Aesthetics
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');
    
    /* Global Styles */
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Cards Style */
    .dashboard-card {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 16px;
        margin-bottom: 16px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -2px rgba(0, 0, 0, 0.1);
    }
    
    .card-title {
        font-size: 16px;
        font-weight: 600;
        color: #f1f5f9;
        margin-bottom: 12px;
        border-bottom: 1px solid #334155;
        padding-bottom: 6px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    
    /* Stat boxes */
    .stats-container {
        display: grid;
        grid-template-columns: 1fr 1fr 1fr;
        gap: 10px;
    }
    
    .stat-box {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-radius: 8px;
        padding: 12px 6px;
        text-align: center;
    }
    
    .stat-box.pos { border-left: 4px solid #10b981; }
    .stat-box.neu { border-left: 4px solid #f59e0b; }
    .stat-box.neg { border-left: 4px solid #ef4444; }
    
    .stat-val {
        font-size: 22px;
        font-weight: 700;
    }
    
    .stat-val.pos { color: #10b981; }
    .stat-val.neu { color: #f59e0b; }
    .stat-val.neg { color: #ef4444; }
    
    .stat-lbl {
        font-size: 11px;
        color: #94a3b8;
        margin-top: 4px;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    
    /* Badges */
    .badge {
        display: inline-block;
        padding: 3px 8px;
        border-radius: 9999px;
        font-size: 10px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    
    .badge.pos { background-color: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.3); }
    .badge.neu { background-color: rgba(245, 158, 11, 0.15); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); }
    .badge.neg { background-color: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); }
    
    /* Topbar details */
    .topbar-container {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-radius: 12px;
        padding: 16px 20px;
        margin-bottom: 20px;
    }
    
    .topbar-meta {
        font-size: 13px;
        color: #64748b;
        display: flex;
        gap: 20px;
        margin-top: 6px;
    }
    
    /* Review List styling */
    .review-item {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-radius: 8px;
        padding: 10px 12px;
        margin-bottom: 10px;
    }
    
    .review-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 6px;
    }
    
    .review-stars {
        color: #eab308;
        font-size: 12px;
    }
    
    .review-text {
        font-size: 12px;
        color: #cbd5e1;
        line-height: 1.4;
        white-space: pre-wrap;
    }
    
    /* Devtools Note widget */
    .devtools-widget {
        background-color: rgba(30, 41, 59, 0.5);
        border: 1px dashed #475569;
        border-radius: 8px;
        padding: 12px;
        margin-top: 20px;
    }
    
    .devtools-widget-title {
        font-size: 12px;
        font-weight: 600;
        color: #e2e8f0;
        margin-bottom: 6px;
        display: flex;
        align-items: center;
        gap: 6px;
    }
    
    .devtools-widget-body {
        font-size: 11px;
        color: #94a3b8;
        line-height: 1.4;
    }
</style>
""", unsafe_allow_html=True)

# Helper Function: API Queries
def fetch_api(endpoint: str, method: str = "GET", payload: dict = None):
    url = f"{BACKEND_URL}{endpoint}"
    try:
        if method == "POST":
            res = requests.post(url, json=payload, timeout=25)
        else:
            res = requests.get(url, timeout=10)
        if res.status_code == 200:
            return res.json()
        else:
            st.error(f"API Error ({res.status_code}): {res.text}")
            return None
    except Exception as e:
        st.error(f"Không thể kết nối tới server backend tại: {url}. Lỗi: {e}")
        return None

# Helper Function: Build Shopee product URL
def shopee_url(shop_id, item_id) -> str:
    """Construct a direct Shopee product URL from shop_id and item_id."""
    if shop_id and item_id:
        return f"https://shopee.vn/product/{shop_id}/{item_id}"
    return ""

# Fetch products list
products = fetch_api("/api/products") or []

# Sidebar (Product selection)
with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/f/fe/Shopee.svg", width=60)
    st.subheader("Cửa hàng & Sản phẩm")
    
    if products:
        # Create product map for selectors
        prod_options = {}
        for p in products:
            prod_name = p['name'] or 'Sản phẩm ' + p['id'][:8]
            lbl = f"📦 {prod_name} ({p['total_reviews']} đánh giá)"
            prod_options[lbl] = p

        selected_lbl = st.radio("Chọn sản phẩm phân tích:", list(prod_options.keys()))
        selected_prod = prod_options[selected_lbl]
        selected_prod_id = selected_prod['id']

        # Show product name + Shopee link below the radio
        prod_link = shopee_url(selected_prod.get('shop_id'), selected_prod_id)
        if prod_link:
            st.markdown(
                f"""<a href="{prod_link}" target="_blank"
                    style="display:inline-flex; align-items:center; gap:6px;
                           font-size:12px; color:#f97316; text-decoration:none;
                           background:rgba(249,115,22,0.1); border:1px solid rgba(249,115,22,0.3);
                           border-radius:6px; padding:4px 10px; margin-top:6px;">
                    🛍️ Xem sản phẩm trên Shopee
                </a>""",
                unsafe_allow_html=True
            )
    else:
        st.warning("Chưa có sản phẩm nào được nhập vào hệ thống.")
        selected_prod = None
        selected_prod_id = None
        


# Initialize Session States for Chat Questions
if "chat_history" not in st.session_state:
    st.session_state.chat_history = {}
if "last_selected_prod_id" not in st.session_state:
    st.session_state.last_selected_prod_id = None
if "prefilled_question" not in st.session_state:
    st.session_state.prefilled_question = None

# If user switches product, clean up temp prefilled question (but keep history)
if selected_prod_id != st.session_state.last_selected_prod_id:
    st.session_state.last_selected_prod_id = selected_prod_id
    st.session_state.prefilled_question = None

# Main Dashboard Content
if selected_prod:
    # 0. Load Data for Selected Product
    stats = fetch_api(f"/api/products/{selected_prod_id}/stats") or {"positive": 0, "neutral": 0, "negative": 0, "total": 0}
    reviews = fetch_api(f"/api/products/{selected_prod_id}/reviews?limit=5") or []
    
    # 1. TOPBAR SECTION
    try:
        created_dt = datetime.fromisoformat(selected_prod["created_at"])
        formatted_date = created_dt.strftime("%d/%m/%Y %H:%M")
    except Exception:
        formatted_date = selected_prod["created_at"]

    dom_label = selected_prod["dominant_label"] or "neutral"
    
    prod_url = shopee_url(selected_prod.get('shop_id'), selected_prod_id)
    shopee_link_html = (
        f'<a href="{prod_url}" target="_blank" '
        f'style="display:inline-flex; align-items:center; gap:6px; '
        f'font-size:13px; color:#f97316; text-decoration:none; '
        f'background:rgba(249,115,22,0.1); border:1px solid rgba(249,115,22,0.3); '
        f'border-radius:8px; padding:5px 14px; white-space:nowrap;">'
        f'🛍️ Xem trên Shopee</a>'
    ) if prod_url else ""

    st.markdown(f"""
    <div class="topbar-container">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;">
            <div style="display: flex; align-items: center; gap: 14px; flex-wrap: wrap;">
                <h2 style="margin: 0; color: #f8fafc; font-size: 24px; font-weight: 700;">
                    {selected_prod['name'] or 'Sản phẩm Shopee ' + selected_prod_id}
                </h2>
                {shopee_link_html}
            </div>
            <span class="badge {dom_label[:3]}">Nhãn chủ đạo: {dom_label}</span>
        </div>
        <div class="topbar-meta">
            <span><b>Shop ID:</b> {selected_prod['shop_id']}</span>
            <span><b>Item ID:</b> {selected_prod_id}</span>
            <span><b>Ngày crawl đầu tiên:</b> {formatted_date}</span>
            <span><b>Tổng số đánh giá:</b> {selected_prod['total_reviews']}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # 2. COLUMNS LAYOUT: LEFT PANEL (Stats & Charts) | RIGHT PANEL (RAG Chat)
    col_left, col_right = st.columns([40, 60])
    
    with col_left:
        # A. Card "Tổng quan"
        st.markdown(f"""
        <div class="dashboard-card">
            <div class="card-title">📈 Tổng quan Cảm xúc</div>
            <div class="stats-container">
                <div class="stat-box pos">
                    <div class="stat-val pos">{stats['positive']}</div>
                    <div class="stat-lbl">Tích cực</div>
                </div>
                <div class="stat-box neu">
                    <div class="stat-val neu">{stats['neutral']}</div>
                    <div class="stat-lbl">Trung lập</div>
                </div>
                <div class="stat-box neg">
                    <div class="stat-val neg">{stats['negative']}</div>
                    <div class="stat-lbl">Tiêu cực</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # B. Card "Phân bổ cảm xúc"
        with st.container():
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
            st.markdown('<div class="card-title">📊 Phân bổ Tỷ lệ (%)</div>', unsafe_allow_html=True)
            
            total = stats.get("total", 0)
            if total > 0:
                df_pie = pd.DataFrame({
                    "Cảm xúc": ["Tích cực", "Trung lập", "Tiêu cực"],
                    "Số lượng": [stats["positive"], stats["neutral"], stats["negative"]]
                })
                fig = px.pie(
                    df_pie, 
                    values="Số lượng", 
                    names="Cảm xúc",
                    color="Cảm xúc",
                    color_discrete_map={
                        "Tích cực": "#10b981", # Emerald
                        "Trung lập": "#f59e0b", # Amber
                        "Tiêu cực": "#ef4444"  # Rose
                    },
                    hole=0.4
                )
                fig.update_layout(
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    font_color='#f1f5f9',
                    margin=dict(t=10, b=10, l=10, r=10),
                    height=200,
                    showlegend=True,
                    legend=dict(
                        orientation="h",
                        yanchor="bottom",
                        y=-0.2,
                        xanchor="center",
                        x=0.5
                    )
                )
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            else:
                st.info("Chưa có biểu đồ cảm xúc do thiếu dữ liệu đánh giá.")
            st.markdown('</div>', unsafe_allow_html=True)
            
        # C. Card "Review gần đây"
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown('<div class="card-title">💬 Nhận xét Gần đây</div>', unsafe_allow_html=True)
        
        if reviews:
            for r in reviews:
                lbl = r.get("sentiment_label") or "neutral"
                rating_stars = "⭐" * r["star_rating"]
                
                # Truncate raw_text if too long for preview
                text_preview = r["raw_text"]
                if len(text_preview) > 120:
                    text_preview = text_preview[:120] + "..."
                    
                st.markdown(f"""
                <div class="review-item">
                    <div class="review-header">
                        <span class="review-stars">{rating_stars}</span>
                        <span class="badge {lbl[:3]}">{lbl}</span>
                    </div>
                    <div class="review-text">{text_preview}</div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("Chưa có nhận xét nào được nạp.")
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col_right:
        # Chat Panel Container
        st.markdown("""
        <div class="dashboard-card" style="margin-bottom: 0px;">
            <div class="card-title" style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #334155;">
                <span>🤖 Hỏi đáp Sản phẩm (RAG)</span>
                <span class="badge" style="background-color: rgba(59, 130, 246, 0.15); color: #60a5fa; border: 1px solid rgba(59, 130, 246, 0.3);">
                    DeepSeek · top-5 reviews
                </span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Get or init chat history for current product
        prod_history = st.session_state.chat_history.setdefault(selected_prod_id, [])
        
        # Suggested questions chips
        st.markdown("<p style='font-size: 12px; color: #94a3b8; margin: 8px 0 4px 0;'>💡 Câu hỏi gợi ý nhanh:</p>", unsafe_allow_html=True)
        chip_col1, chip_col2, chip_col3 = st.columns(3)
        
        q1 = "Sản phẩm này có ưu điểm gì nổi bật?"
        q2 = "Người mua thường phàn nàn về điều gì?"
        q3 = "Chất liệu sản phẩm có giống mô tả không?"
        
        if chip_col1.button(q1, key="chip1", use_container_width=True):
            st.session_state.prefilled_question = q1
        if chip_col2.button(q2, key="chip2", use_container_width=True):
            st.session_state.prefilled_question = q2
        if chip_col3.button(q3, key="chip3", use_container_width=True):
            st.session_state.prefilled_question = q3
            
        # Display Message List
        chat_container = st.container(height=350)
        with chat_container:
            if not prod_history:
                st.markdown("<p style='text-align: center; color: #64748b; margin-top: 100px; font-size: 14px;'>Hãy đặt câu hỏi để tìm hiểu kỹ hơn về chất lượng sản phẩm!</p>", unsafe_allow_html=True)
            for msg in prod_history:
                with st.chat_message(msg["role"]):
                    st.write(msg["content"])
                    
        # Check if we have a prefilled question to submit
        active_question = None
        if st.session_state.prefilled_question:
            active_question = st.session_state.prefilled_question
            st.session_state.prefilled_question = None  # Consume the question
            
        # Standard Chat Input Box
        user_input = st.chat_input("Hỏi AI về chất lượng, ưu/nhược điểm của sản phẩm...")
        if user_input:
            active_question = user_input
            
        # Handle chat query if any active question exists
        if active_question:
            # Append user question to local array to show it instantly
            prod_history.append({"role": "user", "content": active_question})
            with chat_container:
                with st.chat_message("user"):
                    st.write(active_question)
                    
            # Call POST API to get answer
            with chat_container:
                with st.chat_message("assistant"):
                    message_placeholder = st.empty()
                    with st.spinner("AI đang xử lý đánh giá..."):
                        res_chat = fetch_api(
                            f"/api/products/{selected_prod_id}/chat",
                            method="POST",
                            payload={"question": active_question}
                        )
                    if res_chat:
                        answer = res_chat.get("answer", "Không nhận được phản hồi từ AI.")
                    else:
                        answer = "Không thể kết nối với dịch vụ RAG backend."
                    message_placeholder.write(answer)
                    
            # Update session state history
            prod_history.append({"role": "assistant", "content": answer})
            st.rerun()

else:
    st.info("Chọn sản phẩm từ danh sách sidebar để xem kết quả phân tích cảm xúc và trò chuyện.")
