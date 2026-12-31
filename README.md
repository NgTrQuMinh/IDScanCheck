# IDScanCheck

![Python 3.10.11](assets/badges/python.svg) ![Streamlit 1.65.0](assets/badges/streamlit.svg) ![OpenCV 4.10.0.84](assets/badges/opencv.svg) ![PaddleOCR 3.8.0](assets/badges/paddleocr.svg) ![Windows Local](assets/badges/windows.svg) ![License MIT](assets/badges/mit.svg)

IDScanCheck là công cụ cục bộ trên Windows đọc thông tin từ ảnh hoặc PDF giấy tờ tùy thân (CCCD, hộ chiếu, giấy phép lái xe), phân loại kết quả thành **Chắc chắn / Cần xem lại / Chưa rõ** và xuất ra Excel/CSV sau khi bạn kiểm tra. Công cụ dành cho người dùng cá nhân cần nhập liệu nhanh: xử lý tại máy, không cần tài khoản hay API key, mặc định che số CCCD trên bảng và log.

**Điểm nổi bật:**

- **Đọc 3 loại giấy tờ:** CCCD (QR + OCR), hộ chiếu (MRZ TD3), giấy phép lái xe — kèm PDF nhiều trang và chụp ảnh từ trình duyệt.
- **Kiểm soát dữ liệu:** phân loại 3 nhóm, sửa/xác nhận thủ công, phát hiện trùng số CCCD trong lô, che số CCCD mặc định.
- **Xuất gọn gàng:** Excel 4 sheet (Tổng hợp + 3 nhóm) hoặc CSV UTF-8-SIG; cảnh báo nếu còn bản ghi nghi ngờ.

## Vì sao có IDScanCheck

Nhập tay thông tin CCCD, hộ chiếu hay GPLX dễ sai sót và mất thời gian; gửi ảnh giấy tờ tùy thân lên dịch vụ trực tuyến lại không an toàn. IDScanCheck xử lý ngay trên máy; dữ liệu chỉ rời máy nếu bạn tự cấu hình AI trong `.env` hoặc tự chia sẻ file đã xuất.

## Ảnh chụp màn hình

| Trang chủ | Kết quả phân loại & xuất file |
|---|---|
| ![Trang chủ IDScanCheck với 3 bước hướng dẫn và khu vực tải ảnh/PDF](assets/screenshot-home.png) | ![Kết quả phân loại 2 ảnh mẫu giả, phần xuất Excel/CSV và bảng dữ liệu đã che số CCCD](assets/screenshot-results.png) |

## Trạng thái và giới hạn

- ✅ **Đã hoạt động:** đọc CCCD, hộ chiếu MRZ TD3, GPLX; PDF tối đa 10 trang (200 dpi); sửa/xác nhận trên giao diện; xuất Excel/CSV; dòng lệnh `main.py`.
- ⚠️ **Hạn chế:** OCR/AI không tự lên **Chắc chắn**; ảnh xoay ngược chưa tự xoay; chất lượng với ảnh chụp thật chưa được kiểm chứng đầy đủ; ảnh công khai mẫu hộ chiếu/GPLX mờ hoặc nhỏ cho kết quả thấp; thành phần AI chưa bật trên giao diện.
- ❌ **Chưa hỗ trợ:** MRZ TD1/TD2/visa; kiểm tra hạn hộ chiếu/GPLX; nhãn GPLX và giá trị nằm trên 2 dòng khác nhau.
- Kết quả chỉ hỗ trợ nhập liệu; luôn đối chiếu giấy tờ gốc.

<details>
<summary>Mục lục</summary>

- [Vì sao có IDScanCheck](#vì-sao-có-idscancheck)
- [Ảnh chụp màn hình](#ảnh-chụp-màn-hình)
- [Trạng thái và giới hạn](#trạng-thái-và-giới-hạn)
- [Bắt đầu nhanh](#bắt-đầu-nhanh)
- [Tính năng](#tính-năng)
- [Cách hoạt động](#cách-hoạt-động)
- [Công nghệ sử dụng](#công-nghệ-sử-dụng)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Yêu cầu hệ thống](#yêu-cầu-hệ-thống)
- [Cài đặt chi tiết](#cài-đặt-chi-tiết)
- [Cấu hình (tùy chọn)](#cấu-hình-tùy-chọn)
- [Cách dùng](#cách-dùng)
- [Kiểm thử](#kiểm-thử)
- [Câu hỏi thường gặp](#câu-hỏi-thường-gặp)
- [Dữ liệu và quyền riêng tư](#dữ-liệu-và-quyền-riêng-tư)
- [Lịch sử phiên bản](#lịch-sử-phiên-bản)
- [Giấy phép](#giấy-phép)

</details>

## Bắt đầu nhanh

Yêu cầu Python 3.10.11 trên Windows và đang đứng tại thư mục gốc dự án trong PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\run.bat
```

`run.bat` khởi động Streamlit tại `http://localhost:8501` và tự mở trình duyệt. Lần OCR đầu tiên cần Internet để tải model PaddleOCR; các lần sau dùng bộ nhớ đệm tại `%USERPROFILE%\.paddlex\official_models`.

## Tính năng

### Đọc giấy tờ

- ✅ **CCCD:** đọc QR và OCR, đối chiếu dữ liệu, phân loại 3 nhóm, phát hiện trùng số CCCD trong cùng lô (L10).
- ✅ **Hộ chiếu:** đọc vùng MRZ chuẩn TD3 (2 dòng × 44 ký tự), kể cả khi OCR tách hoặc gộp dòng.
- ✅ **Giấy phép lái xe (GPLX):** tách số giấy phép, họ tên, ngày sinh, hạng, ngày hết hạn theo bộ nhãn mẫu 2025 công khai và mẫu cũ.
- ✅ **Đầu vào linh hoạt:** tải nhiều ảnh JPG/JPEG/PNG (tối đa 5 MB/tệp) hoặc PDF nhiều trang (tối đa 10 trang, 200 dpi); chụp ảnh trực tiếp từ trình duyệt (chỉ trên `localhost`/HTTPS).

### Kiểm tra và xuất dữ liệu

- ✅ **Kiểm tra và sửa:** giao diện 3 tab; sửa nhanh trong bảng, nhập tay bản ghi chưa rõ, thay ảnh, xem ảnh gốc và phóng to.
- ✅ **Xuất dữ liệu:** Excel 4 sheet (Tổng hợp + 3 nhóm) hoặc CSV UTF-8-SIG phân tách `;`; chọn phạm vi xuất, cảnh báo và yêu cầu xác nhận nếu còn bản ghi nghi ngờ.

### Bảo mật và mở rộng

- ✅ **Bảo mật dữ liệu:** xử lý cục bộ, che số CCCD trên bảng và log, dọn ảnh tạm trong `%TEMP%\idscancheck_*`, quét lộ bí mật trước khi chia sẻ.
- 🧪 **Thành phần AI tùy chọn:** có sẵn client cấu hình qua `.env`, nhưng giao diện hiện chưa bật gọi AI; mặc định không dùng mạng ngoài để OCR.

## Cách hoạt động

```mermaid
flowchart TD
    UI[Streamlit / main.py] --> IO[Ảnh & PDF]
    IO --> P[core/pipeline.py]
    P --> QR[Đọc QR]
    P --> OCR[PaddleOCR]
    OCR --> F[Tách trường CCCD / MRZ / GPLX]
    QR --> C[Chuẩn hóa & phân loại]
    F --> C
    C --> E[Xuất Excel / CSV]
```

## Công nghệ sử dụng

| Tầng | Công nghệ | Phiên bản |
|---|---|---|
| Ngôn ngữ | Python (Windows) | 3.10.11 |
| Giao diện | Streamlit | 1.65.0 |
| Ảnh, QR | opencv-contrib-python | 4.10.0.84 |
| Ảnh, QR | NumPy | 2.2.6 |
| Ảnh, QR | Pillow | 12.3.0 |
| Ảnh, QR | pyzbar | 0.1.9 |
| OCR | PaddleOCR | 3.8.0 |
| OCR | PaddlePaddle (CPU) | 3.3.1 |
| PDF | pypdfium2 | 5.15.2 |
| Bảng, Excel | pandas | 2.3.3 |
| Bảng, Excel | openpyxl | 3.1.5 |
| Cấu hình AI tùy chọn | python-dotenv | 1.2.4 |
| Kiểm thử | pytest | 9.2.0 |

## Cấu trúc thư mục

```text
app/app.py             Giao diện Streamlit
core/                  Pipeline xử lý ảnh/PDF, QR, OCR, MRZ/GPLX, phân loại, xuất dữ liệu
data/samples/          Ảnh CCCD giả, 2 ảnh lỗi để thử và labels.csv (30 ảnh có nhãn)
scripts/               Công cụ hỗ trợ: đánh giá OCR, kiểm tra bí mật, sinh ảnh mẫu...
tests/                 Kiểm thử pytest offline với dữ liệu giả
docs/                  Tài liệu phát triển cục bộ (không đưa lên Git)
.streamlit/config.toml Chủ đề sáng và giới hạn tải lên của Streamlit
main.py                Chạy dòng lệnh, không giao diện
run.bat                Khởi động nhanh trên Windows
requirements.txt       Thư viện trực tiếp đã ghim phiên bản
.env.example           Mẫu biến môi trường cho thành phần AI tùy chọn
```

## Yêu cầu hệ thống

- **Hệ điều hành:** Windows (dự án viết cho Windows).
- **Python:** 3.10.11 (bản đã kiểm tra).
- **Mạng:** cần khi cài thư viện và lần đầu tải model OCR; sau đó có thể dùng offline.
- **Dung lượng:** đủ cho `venv` và model PaddleOCR/PaddlePaddle.

Kiểm tra Python:

```powershell
python --version
```

## Cài đặt chi tiết

Từ thư mục làm việc của bạn (nếu đã có mã nguồn, bỏ qua 2 lệnh đầu):

```powershell
git clone https://github.com/NgTrQuMinh/IDScanCheck.git
cd IDScanCheck
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Nếu chưa có lệnh `python`, cài Python 3.10.11 và chọn **Add Python to PATH** khi cài. Không cài thêm `opencv-python` vì trùng với `opencv-contrib-python`.

Chạy giao diện bằng `run.bat`, hoặc chạy tay:

```powershell
.\venv\Scripts\python.exe -m streamlit run app\app.py --server.address localhost --browser.gatherUsageStats false --server.headless false --server.showEmailPrompt false
```

## Cấu hình (tùy chọn)

Các biến dưới đây chỉ dùng cho thành phần AI tùy chọn (`core/ai_client.py`); không bắt buộc để đọc giấy tờ bằng QR/OCR. Sao chép `.env.example` thành `.env` ở thư mục gốc rồi điền khi cần:

```powershell
Copy-Item .env.example .env
```

| Biến | Kiểu | Bắt buộc | Mặc định | Cách lấy |
|---|---|---|---|---|
| `AI_PROVIDER` | chuỗi (`gemini` hoặc `deepseek`) | Không | `gemini` | Chọn nhà cung cấp trong `.env.example` |
| `AI_BASE_URL` | chuỗi URL | Không | Theo `AI_PROVIDER` | Để trống dùng địa chỉ mặc định; điền URL cổng chat completions nếu khác |
| `API_KEY` | chuỗi | Không | Rỗng | Lấy từ trang quản lý khóa của nhà cung cấp; chỉ đặt trong `.env` |
| `MODEL_NAME` | chuỗi | Không | Rỗng | Điền đúng tên model theo tài liệu nhà cung cấp |
| `AI_JSON_MODE` | số nguyên (`0`/`1`) | Không | `0` | `1` chỉ khi cổng/model hỗ trợ `response_format` JSON |
| `AI_TIMEOUT_GIAY` | số nguyên (giây) | Không | `30` | Tăng khi model cục bộ chậm |
| `AI_TOI_DA_MOI_LAN_CHAY` | số nguyên | Không | `50` | `0` để chặn gọi AI; tính cả lần thử lại |

Không commit `.env`, không dán khóa vào mã nguồn, log, chat hoặc ảnh chụp màn hình. Các ngưỡng nhận diện dùng chung nằm trong `config.py`.

## Cách dùng

### Giao diện Streamlit

1. Nháy đúp `run.bat` (hoặc chạy lệnh Streamlit ở trên) rồi mở `http://localhost:8501`.
2. Ở mục **Tải ảnh/PDF**, chọn một hoặc nhiều ảnh JPG/JPEG/PNG hoặc PDF; hoặc mở tab **Chụp ảnh** để chụp trực tiếp (camera chỉ hoạt động trên `localhost`/HTTPS).
3. Bấm **Bắt đầu trích xuất** và chờ thanh tiến độ hoàn tất.
4. Kiểm tra kết quả ở 3 tab **Chắc chắn / Cần xem lại / Chưa rõ**; sửa hoặc xác nhận bản ghi nghi ngờ nếu cần. Mặc định số CCCD được che, có thể tắt che để xem/sửa đầy đủ.
5. Ở mục **Xuất kết quả**, chọn nhóm muốn xuất, xác nhận nếu còn bản ghi nghi ngờ, rồi tải file Excel hoặc CSV.

### Dòng lệnh

```powershell
.\venv\Scripts\python.exe -X utf8 main.py data\samples\co_qr\co_qr_01.jpg
.\venv\Scripts\python.exe -X utf8 main.py data\samples\co_qr\co_qr_01.jpg data\samples\khong_qr\khong_qr_01.jpg
.\venv\Scripts\python.exe -X utf8 main.py --hien-day-du data\samples\co_qr\co_qr_01.jpg
```

- Mặc định in kết quả theo 3 nhóm và che số CCCD (chỉ hiện 4 số cuối).
- `--hien-day-du` hiện đầy đủ số CCCD trên màn hình; không dùng khi chia sẻ màn hình.
- Có thể truyền nhiều ảnh/PDF cùng lúc. Mỗi trang PDF là một bản ghi `tên.pdf - trang k`.

## Kiểm thử

Chạy bộ kiểm thử offline (dữ liệu giả):

```powershell
.\venv\Scripts\python.exe -X utf8 -m pytest -q --no-header
```

Các kiểm tra chất lượng/bảo mật khác:

```powershell
.\venv\Scripts\python.exe -X utf8 -m compileall -q app core config.py main.py scripts tests
.\venv\Scripts\python.exe -m pip check
git diff --check
.\venv\Scripts\python.exe -X utf8 scripts\kiem_tra_bi_mat.py --nap-khoa-tu-env
```

## Câu hỏi thường gặp

**`run.bat` báo không tìm thấy `venv`?**
Tạo môi trường và cài thư viện theo mục **Cài đặt chi tiết** ở trên.

**Lần đầu chạy OCR bị chậm hoặc cần mạng?**
PaddleOCR tải model về `%USERPROFILE%\.paddlex\official_models` ở lần đầu; các lần sau dùng lại bộ nhớ đệm.

**Mở file CSV bằng Excel bị mất số 0 đầu của số CCCD?**
Dùng file Excel `.xlsx` khi cần xem/sửa; CSV dùng UTF-8-SIG, phân tách `;`, phù hợp để nhập vào phần mềm khác.

**Vì sao ảnh OCR đúng mà vẫn nằm ở Cần xem lại?**
Theo quy tắc an toàn, dữ liệu OCR chưa được người dùng xác nhận thì không tự lên Chắc chắn.

## Dữ liệu và quyền riêng tư

- Ứng dụng xử lý ảnh và dữ liệu trên máy; không tự gửi dữ liệu ra ngoài. Chỉ có tải thư viện/model khi cài đặt và tùy chọn AI nếu tự cấu hình `.env`.
- Ảnh tải lên được lưu tạm trong `%TEMP%\idscancheck_*`, tự xóa khi thoát/đổi danh sách/xóa tất cả; thư mục cũ hơn 24 giờ được dọn khi khởi động.
- Log ghi tại `logs/app.log`, tự động che dãy 12 số CCCD và không ghi tên file gốc.
- `.env`, `data/real/`, `output/`, `logs/` đã nằm trong `.gitignore`; `data/samples/` chỉ chứa ảnh CCCD giả dùng cho thử nghiệm.

## Lịch sử phiên bản

Xem [CHANGELOG.md](CHANGELOG.md).

## Giấy phép

Dự án phát hành theo giấy phép **MIT** — xem [LICENSE](LICENSE).
