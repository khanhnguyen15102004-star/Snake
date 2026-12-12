# HƯỚNG DẪN CÀI ĐẶT BACKEND – SNAKE DICTIONARY

## 1. Yêu cầu hệ thống
- Python 3.10 trở lên (khuyến nghị Python 3.11).
- Windows, macOS hoặc Linux.
- Khuyến nghị GPU để tăng tốc xử lý YOLO/Swin; có thể chạy bằng CPU.

## 2. Chuẩn bị dịch vụ và API Key
- Google AI Studio: Tạo Gemini API Key tại https://aistudio.google.com/app/apikey.
- MongoDB Atlas: Tạo Database, tài khoản truy cập và lấy Connection URI.
- Qdrant Cloud: Tạo Cluster, lấy Cluster URL và API Key.

## 3. Cài đặt môi trường

Mở Terminal tại thư mục `backend/` và chạy:

```bash
python -m venv venv
```

Kích hoạt môi trường:

```bash
# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

Cài đặt thư viện:

```bash
pip install -r requirements.txt
```

## 4. Cấu hình biến môi trường

Tạo file `.env` trong thư mục `backend/`, cùng cấp với `main.py`:

```env
MONGO_URI="your_mongodb_connection_uri"
DATABASE_NAME="Snake_Dictionary"

QDRANT_URL="your_qdrant_cluster_url"
QDRANT_API_KEY="your_qdrant_api_key"

GOOGLE_API_KEY="your_gemini_api_key"

SECRET_KEY="your_secret_key"
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_SECOND=900
REFRESH_TOKEN_EXPIRE_SECOND=604800
```

Thay các giá trị mẫu bằng thông tin tương ứng. Không chia sẻ file `.env` hoặc API Key công khai.

## 5. Khởi chạy Backend

```bash
python -m uvicorn backend.main:app --reload
```