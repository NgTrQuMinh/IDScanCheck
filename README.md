# IDScanCheck

Công cụ đọc thông tin CCCD từ ảnh/PDF trên máy tính, giao diện Streamlit, chạy cục bộ.

## Yêu cầu

- Windows (dự án viết cho Windows) và Python **3.10.11** (đã kiểm tra với bản này).
- Có mạng ở lần cài đặt đầu tiên để tải thư viện và model OCR.
- Dung lượng trống đủ cho `venv` và thư viện (PaddleOCR/PaddlePaddle chiếm khá nhiều dung lượng).

## Cài đặt

Mở PowerShell hoặc Command Prompt tại thư mục dự án:

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

- Nếu chưa có lệnh `python`, hãy cài Python 3.10.11 và chọn **Add Python to PATH** khi cài.
- Lần đầu chạy OCR cần mạng để tải model (khoảng **30 MB**), lưu tại `%USERPROFILE%\.paddlex\official_models`; các lần sau dùng lại bộ nhớ đệm này.

## Chạy

Nháy đúp `run.bat` ở thư mục dự án. File này tự kích hoạt `venv`, mở Streamlit chỉ tại `localhost`, tắt gửi thống kê sử dụng, tự mở trình duyệt (mặc định `http://localhost:8501`) và giữ cửa sổ khi có lỗi. Nếu thiếu `venv`, `run.bat` báo cách tạo.

Chạy tay:

```powershell
.\venv\Scripts\python.exe -m streamlit run app\app.py --server.address localhost --browser.gatherUsageStats false --server.headless false --server.showEmailPrompt false
```

## Cấu trúc thư mục

```text
app/app.py             Giao diện Streamlit
core/                  Xử lý ảnh/PDF, QR, OCR, kiểm tra, phân loại, xuất Excel/CSV
scripts/               Công cụ hỗ trợ (đánh giá, kiểm tra bí mật, sinh ảnh mẫu...)
tests/                 Kiểm thử pytest (dữ liệu giả)
data/samples/          30 ảnh CCCD giả + labels.csv để thử
docs/                  Tài liệu nội bộ (không commit Git)
run.bat                Chạy nhanh trên Windows
main.py                Chạy dòng lệnh (không giao diện)
requirements.txt       Thư viện đã ghim phiên bản
.env.example           Mẫu cấu hình AI tùy chọn
```

## Tính năng

- Tải nhiều ảnh JPG/JPEG/PNG (tối đa 5 MB/tệp) hoặc PDF nhiều trang (tối đa 10 trang, 200 dpi).
- Chụp ảnh trực tiếp trên trình duyệt (chỉ với `localhost`/HTTPS); ảnh chụp mờ bị cảnh báo.
- Đọc QR CCCD và OCR trường thông tin, đối chiếu QR/OCR, phân loại **Chắc chắn / Cần xem lại / Chưa rõ**, sửa tay và phát hiện trùng số CCCD trong lô.
- Xuất kết quả Excel/CSV; mặc định che số CCCD trên bảng và log.

## Giới hạn đã biết

- OCR ảnh không có QR chỉ là bản nháp (luôn thuộc Cần xem lại, cần người dùng xác nhận; không tự lên Chắc chắn).
- Ảnh xoay ngược chưa được tự xoay: OCR đang tắt phân loại hướng, nên ảnh chỉ có OCR bị xoay ngược có thể không đọc được.
- Dữ liệu mẫu trong `data/samples/` là ảnh CCCD **giả** do chương trình sinh ra, không phải giấy tờ thật.
- Chất lượng với ảnh chụp điện thoại thật chưa được kiểm chứng đầy đủ (mới thử bộ ảnh giả; việc thử 20 ảnh thật thuộc G12.04 đang chờ làm).
- Hiện xử lý CCCD; hộ chiếu/GPLX mới có hàm đọc nội bộ, chưa nối giao diện.

## Cấu hình AI tùy chọn (mặc định tắt)

- Không cần AI hay API key để dùng các tính năng CCCD cơ bản; giao diện hiện chưa bật gọi AI.
- Nếu dùng thành phần AI: sao chép `.env.example` thành `.env` ở thư mục gốc, điền `AI_PROVIDER`, `MODEL_NAME` và `API_KEY` (khi dùng dịch vụ cloud); không cần tạo `.env` nếu không dùng.
- Không dán khóa vào chat, mã nguồn, log hay ảnh chụp màn hình; không commit `.env`.

## Bảo mật và dữ liệu

- Chỉ dùng ảnh giả hoặc ảnh đã che khi thử nghiệm; không đưa ảnh CCCD thật, dữ liệu cá nhân thật lên Git/chat/log.
- `.env`, `data/real/`, `output/`, `logs/` đã được `.gitignore` bỏ qua.
- Log tự động che mọi dãy 12 số CCCD thành `********1234`; ảnh tạm trong `%TEMP%` được dọn khi xóa ảnh hoặc thoát chương trình.
- Kiểm tra nhanh trước khi chia sẻ/chạy:

```powershell
.\venv\Scripts\python.exe -X utf8 -m pytest -q
.\venv\Scripts\python.exe -X utf8 scripts\kiem_tra_bi_mat.py --nap-khoa-tu-env
```
