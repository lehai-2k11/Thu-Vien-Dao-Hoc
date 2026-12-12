# Thư Viện Đạo Học

Website đọc và lưu giữ các bài viết, suy ngẫm và khảo cứu về đạo học.

## Công nghệ
- Python, FastAPI, Jinja2
- Supabase PostgreSQL
- Render

## Chạy thử trên máy tính

1. Tạo môi trường ảo:
   `py -m venv .venv`
2. Kích hoạt:
   `.\.venv\Scripts\Activate.ps1`
3. Cài thư viện:
   `pip install -r requirements.txt`
4. Tạo file `.env` từ `.env.example` và điền `DATABASE_URL`.
5. Chạy:
   `uvicorn app.main:app --reload`

Mở `http://127.0.0.1:8000`.

## Khởi tạo Supabase

Mở Supabase SQL Editor, chạy toàn bộ file `migrations/001_initial.sql`.

## Triển khai Render

1. Đưa mã nguồn lên một GitHub repository riêng.
2. Tạo Web Service mới trên Render, kết nối repository.
3. Render đọc cấu hình từ `render.yaml`.
4. Thêm biến `DATABASE_URL` trong Environment của service.
5. Deploy và kiểm tra `/health`.

## Trạng thái hiện tại

Đây là nền móng công khai: trang chủ, danh sách chuyên mục, trang chuyên mục, trang đọc bài và kết nối PostgreSQL. Khu vực quản trị, đăng nhập và trình soạn thảo sẽ được triển khai ở giai đoạn tiếp theo.

Lưu ý: Không đưa mật khẩu Supabase, secret key hoặc file `.env` lên GitHub.
