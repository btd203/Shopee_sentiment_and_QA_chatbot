# Hướng dẫn chạy Huấn luyện PhoBERT 2-Stage trên Google Colab

Thư mục này chứa toàn bộ các Jupyter Notebooks được tối ưu hóa để chạy trực tiếp trên **Google Colab** (sử dụng GPU miễn phí như T4) nhằm huấn luyện mô hình phân loại cảm xúc review Shopee theo quy trình 2 giai đoạn (2-stage).

---

## 📂 Chuẩn bị Cấu trúc Thư mục trên Google Drive

Để các Notebook chạy mượt mà không lỗi đường dẫn, hãy tạo đúng cấu trúc thư mục sau trên **Google Drive** của bạn (Drive liên kết với tài khoản chạy Colab):

```
My Drive (Drive của tôi)
└── ShopeeSentiment/
    ├── data/
    │   ├── uitvsfc/
    │   │   ├── train.txt      ← Tập train UIT-VSFC chuẩn
    │   │   ├── dev.txt        ← Tập validation UIT-VSFC chuẩn
    │   │   └── test.txt       ← Tập test UIT-VSFC chuẩn
    │   └── shopee/
    │       └── shopee_reviews.csv  ← Dữ liệu review Shopee (cột: text, label)
    ├── checkpoints/
    └── models/
```

*Lưu ý: Nếu chưa chuẩn bị kịp dữ liệu thật, các Notebook đều được trang bị cơ chế **tự tạo dữ liệu giả lập (mock data)** để bạn có thể test chạy thử toàn bộ luồng trước.*

---

## 🚀 Các Bước Thực Hiện Huấn Luyện

### Bước 1: Huấn luyện Giai đoạn 1 (Stage 1)
1. Tải file `train_stage1.ipynb` lên Google Drive hoặc mở trực tiếp trên Colab.
2. Thiết lập Runtime sang **GPU** (Menu `Runtime` → `Change runtime type` → Chọn `T4 GPU`).
3. Chạy tuần tự các cell từ trên xuống dưới.
4. Kết quả: Model đã fine-tune trên domain chuẩn sẽ được lưu tại Google Drive: `ShopeeSentiment/models/stage1/`.

### Bước 2: Huấn luyện Giai đoạn 2 (Stage 2)
1. Mở file `train_stage2.ipynb` trên Google Colab với cấu hình GPU T4.
2. Chạy tuần tự các cell. Notebook sẽ tự động load model Stage 1 vừa huấn luyện làm nền tảng (Foundation) để fine-tune tiếp trên dữ liệu Shopee với learning rate nhỏ (`5e-6`).
3. Kết quả: Model tối ưu cuối cùng lưu tại Google Drive: `ShopeeSentiment/models/stage2/`.

### Bước 3: Đánh giá & Thử nghiệm CLS Embedding
1. Mở file `evaluate.ipynb` để thử nghiệm dự đoán cảm xúc (inference) với các câu tự nhập.
2. Kiểm tra xem quá trình trích xuất **CLS Token Vector (768 chiều)** hoạt động ra sao (đây là input cho Vector DB ở Phase sau).

---

## 💾 Download Model Weights về Local Machine

Khi đã hoàn thành huấn luyện Stage 2, bạn cần truy cập Google Drive của mình, đi vào thư mục `ShopeeSentiment/models/stage2/` và **tải toàn bộ các file** trong đó về máy tính cá nhân.

Các file tải về gồm:
1. `config.json`
2. `pytorch_model.bin` (hoặc `model.safetensors`)
3. `tokenizer_config.json`
4. `vocab.txt`
5. `bpe.codes`
6. Các file config bổ sung của tokenizer (nếu có)

Đặt tất cả các file này vào thư mục dự án ở local tại đường dẫn sau:
📁 `backend/app/models/phobert_weights/`

> Thư mục này chính là nơi Backend FastAPI ở Phase 3 & 4 sẽ gọi tới để load model phân loại và trích xuất CLS embedding bất đồng bộ.
