# HƯỚNG DẪN G2 — KHUNG DỰ ÁN

- **Ngày:** 21/12/2026
- **Nhánh:** `feat/g2-khung-du-an` (đã gộp vào `main`); phần bổ sung nhỏ nối logger/kiểm tra file ở nhánh `feat/bo-sung-g0-g2`.
- **Việc đã làm:** G2.01–G2.05 (tạo cấu trúc thư mục, `BanGhi`, `config.py`, logger che số CCCD, `main.py` chạy thử bằng dòng lệnh).
- **Lưu ý:** `main.py` hiện gọi `process_file()` bản tạm trong `core/pipeline.py` (trả dữ liệu giả). Sang G7 sẽ thay bằng pipeline thật mà không phải sửa `main.py`.

---

## G2.01. Cấu trúc thư mục và file rỗng

### Vai trò từng thư mục (mỗi thư mục một câu)

| Thư mục | Vai trò |
|---|---|
| `app/` | Giao diện web Streamlit cho người dùng (code ở G8). |
| `core/` | Các module xử lý chính: đọc ảnh, QR, OCR, kiểm tra, phân loại, xuất file. |
| `data/samples/` | Ảnh CCCD giả và file nhãn `labels.csv` để thử nghiệm (được phép commit). |
| `tests/` | Các bài kiểm thử tự động bằng pytest (viết ở G10). |
| `output/` | Nơi lưu file Excel/CSV xuất ra (bị `.gitignore` bỏ qua, không commit). |
| `logs/` | Nơi ghi log chạy chương trình (bị `.gitignore` bỏ qua; script tạo sẵn, logger vẫn tự tạo nếu thiếu). |
| `scripts/` | Các script hỗ trợ: sinh ảnh mẫu, tạo cấu trúc thư mục, thống kê nhãn. |
| `docs/` | Tài liệu dự án (đặc tả nghiệp vụ, lộ trình, hướng dẫn...). |

### File chính ở thư mục gốc

| File | Vai trò |
|---|---|
| `config.py` | Cấu hình tập trung: ngưỡng, trường bắt buộc, giới hạn đầu vào, tên/màu 3 nhóm (G2.03). |
| `main.py` | Chạy thử xử lý ảnh bằng dòng lệnh (G2.05). |
| `requirements.txt` | Danh sách thư viện đã ghim phiên bản (G0.05). |

### Các module trống trong `core/` (sẽ điền dần ở các giai đoạn sau)

| File | Dùng cho việc |
|---|---|
| `core/models.py` | `BanGhi`, `LyDo` (G2.02 — đã viết) |
| `core/normalize.py` | Chuẩn hóa dữ liệu (G7.03–G7.04) |
| `core/logger.py` | Logger + che số CCCD (G2.04 — đã viết) |
| `core/image_io.py` | Đọc ảnh an toàn (G3.02) |
| `core/qr_reader.py` | Đọc QR + tách chuỗi QR (G3.03–G3.07) |
| `core/preprocess.py` | Đánh giá ảnh, nắn thẳng, tiền xử lý (G4) |
| `core/ocr.py` | PaddleOCR + tách trường (G5) |
| `core/validators.py` | Kiểm tra dữ liệu, đối chiếu QR/OCR (G7) |
| `core/classifier.py` | Phân loại 3 nhóm, L10 (G7) |
| `core/pipeline.py` | `process_file`, `process_nhieu` (G7 — hiện có bản tạm) |
| `core/exporter.py` | Xuất Excel/CSV (G9) |
| `core/ai_client.py` | AI tùy chọn, mặc định tắt (G6) |

### Cách chạy thử

```powershell
.\venv\Scripts\python.exe -X utf8 scripts\tao_cau_truc.py
```

**Kết quả mong đợi (lần đầu chạy):**

```text
Đã tạo thư mục: app/
Đã tạo thư mục: core/
Đã tạo thư mục: tests/
Đã tạo thư mục: output/
Đã tạo thư mục: logs/
Đã tạo file rỗng: app/__init__.py
Đã tạo file rỗng: app/app.py
Đã tạo file rỗng: core/__init__.py
Đã tạo file rỗng: core/models.py
... (đủ 18 file rỗng)

Tổng kết: tạo mới 5 thư mục, 18 file rỗng.

Vai trò các thư mục:
  - app/: Giao diện web Streamlit cho người dùng (sẽ code ở G8).
  - core/: Các module xử lý chính: đọc ảnh, QR, OCR, kiểm tra, phân loại, xuất file.
  - data/samples/: Ảnh CCCD giả và file nhãn labels.csv để thử nghiệm.
  - tests/: Các bài kiểm thử tự động bằng pytest (sẽ viết ở G10).
  - output/: Nơi lưu file Excel/CSV xuất ra (không đưa lên Git, đã nằm trong .gitignore).
  - logs/: Nơi ghi log chạy chương trình (không đưa lên Git, đã nằm trong .gitignore).
```

> Lưu ý: `data/samples/` đã có sẵn từ G1 nên không tính là thư mục mới tạo; nếu chạy trên thư mục trống hoàn toàn thì script tạo thêm cả `data/samples/` (6 thư mục). Chạy lại lần 2 sẽ thấy: `Tổng kết: tạo mới 0 thư mục, 0 file rỗng. Cấu trúc thư mục đã đầy đủ, file cũ được giữ nguyên.` — script **không ghi đè** file đã có nội dung.

> Lưu ý: `output/` và `logs/` nằm trong `.gitignore` nên không xuất hiện trên Git; khi clone về máy khác chỉ cần chạy lại script (logger cũng tự tạo `logs/` nếu thiếu).

---

## G2.02. Mô hình dữ liệu `BanGhi` (`core/models.py`)

- `BanGhi` là dataclass, chỉ bắt buộc truyền `ten_file`; các trường còn lại mặc định `None` / `0` / `[]` / `"chua_ro"`.
- Các trường dữ liệu: `ten_file`, `so_cccd`, `ho_ten`, `ngay_sinh`, `gioi_tinh`, `que_quan`, `noi_thuong_tru`, `ngay_cap`, `ngay_het_han`.
- Các trường trạng thái: `nguon` (`qr`/`ocr`/`ai`/`tay`), `do_tin_cay`, `do_tin_cay_truong`, `truong_khac_qr_ocr`, `canh_bao_anh`, `nhap_tay`, `da_xac_nhan`, `trang_thai` (`chac_chan`/`can_xem_lai`/`chua_ro`, mặc định `chua_ro`), `ly_do`.
- `ly_do` là `list[LyDo]` — mỗi phần tử theo `docs/CLASSIFICATION_RULES.md` là dictionary 3 khóa `ma`, `truong`, `thong_bao`; có hàm `tao_ly_do(ma, truong, thong_bao)` tạo nhanh. (Sheet Excel ghi tắt "danh sách chuỗi", bản chuẩn theo `CLASSIFICATION_RULES.md` là dict 3 khóa.)
- `to_dict()` trả về dictionary đầy đủ các trường (sao chép list/dict để không sửa nhầm bản gốc).

**Cách chạy thử:**

```powershell
.\venv\Scripts\python.exe -X utf8 core\models.py
```

**Kết quả mong đợi:** in ra JSON của một bản ghi mẫu với đủ 18 khóa (`ten_file` ... `ly_do`), tiếng Việt có dấu hiển thị đúng.

---

## G2.03. File cấu hình `config.py`

| Hằng số | Giá trị | Ý nghĩa |
|---|---|---|
| `NGUONG_TIN_CAY_OCR` | `0.8` | Độ tin cậy OCR tối thiểu; dưới mức sinh `L05` |
| `TRUONG_BAT_BUOC` | `["so_cccd", "ho_ten", "ngay_sinh"]` | Thiếu trường nào sinh `L01` |
| `DUNG_LUONG_TOI_DA_MB` | `5` | Dung lượng tối đa mỗi ảnh (MB); quá mức sinh `L03` |
| `DUNG_LUONG_TOI_DA_BYTE` | `5242880` | Đổi sẵn ra byte để so sánh kích thước file |
| `DINH_DANG_ANH_CHO_PHEP` | `(".jpg", ".jpeg", ".png")` | Định dạng ảnh nhận ở bản đầu |
| `CAU_HINH` | dict 12 khóa | Toàn bộ ngưỡng + 3 cờ đã chốt theo `CLASSIFICATION_RULES.md` |
| `TEN_NHOM` | dict 3 khóa | Tên hiển thị: `Chắc chắn`, `Cần xem lại`, `Chưa rõ` |
| `MAU_NHOM` | dict 3 khóa | Màu: `#2E7D32` (xanh), `#F9A825` (vàng cam), `#C62828` (đỏ) |

### Cách chỉnh độ khắt khe (sửa trong `config.py` rồi lưu)

- **OCR chặt hơn:** tăng `NGUONG_TIN_CAY_OCR` (ví dụ `0.85`); dễ hơn: giảm (ví dụ `0.75`).
- **Báo ảnh mờ nhiều hơn:** tăng `CAU_HINH["nguong_do_mo"]`; ít báo mờ hơn: giảm.
- **Báo quá tối / quá sáng nhiều hơn:** tăng `nguong_do_sang_toi` hoặc giảm `nguong_do_sang_sang`.
- **Ảnh nhỏ:** tăng/giảm `canh_nho_toi_thieu` (mặc định 600 điểm ảnh).
- **Tuổi hợp lệ:** chỉnh `tuoi_toi_thieu` / `tuoi_toi_da`.
- **3 cờ đã chốt — không tự đổi khi chưa hỏi:** `bat_L04_cho_qr = True`, `bat_L08 = True`, `bat_doi_chieu_qr_ocr = False`. Nếu đặt `bat_L04_cho_qr = False` thì ảnh đọc QR thành công sẽ bỏ qua cảnh báo ảnh mờ/tối.

**Cách chạy thử:**

```powershell
.\venv\Scripts\python.exe -X utf8 config.py
```

**Kết quả mong đợi:** in các hằng số, `CAU_HINH` dạng JSON (đúng 3 cờ `true`, `true`, `false`), `TEN_NHOM` và `MAU_NHOM`.

---

## G2.04. Logger che số CCCD (`core/logger.py`)

- `che_so("001090000001")` → `"********0001"` (8 dấu `*` + 4 số cuối, giữ đúng độ dài); `che_so(None)` → `"********"`.
- `BoLocCheSo` là bộ lọc logging: mọi dãy **12 chữ số** trong tin nhắn hoặc tham số `%s` (kể cả số nguyên, dict, tuple) bị thay bằng `********1234`; dãy 11 hoặc 13 chữ số không bị thay (đúng phạm vi số CCCD 12 số).
- `cau_hinh_logger()` tạo logger tên `idscancheck`, ghi ra `logs/app.log` (UTF-8, xoay file khi vượt ~1 MB, giữ 3 file cũ), gắn sẵn bộ lọc ở **cả logger lẫn handler** để sau này thêm handler khác (ví dụ in ra màn hình) vẫn không lộ số CCCD; gọi nhiều lần không thêm handler trùng.
- `logs/` đã nằm trong `.gitignore` nên log không bị commit.

**Cách chạy thử:**

```powershell
.\venv\Scripts\python.exe -X utf8 core\logger.py
```

**Kết quả mong đợi:**

```text
Thử che_so('001090000001'): ********0001
Thử che_so(None): ********
Đã ghi log vào: D:\LAPTRINHs\Tools\IDScanCheck\logs\app.log
3 dòng log cuối (số CCCD đã bị che):
  2026-12-21 ... | INFO | idscancheck | Bắt đầu xử lý ảnh mẫu, so_cccd=********0001
  2026-12-21 ... | WARNING | idscancheck | Chuỗi 12 số lọt vào tin nhắn: ********1234
  2026-12-21 ... | INFO | idscancheck | Nhiều tham số: file=co_qr_01.jpg, ma=********9012
```

(Thời gian trong log thay đổi theo lúc chạy; số CCCD giả trong log luôn chỉ còn 4 số cuối.)

---

## G2.05. `main.py` chạy thử bằng dòng lệnh

- `main.py` nhận 1 hoặc nhiều đường dẫn ảnh từ tham số dòng lệnh, gọi `process_file()` trong `core/pipeline.py` rồi in kết quả gọn gàng: trường dữ liệu, nguồn, độ tin cậy, nhóm (tên + mã + màu), danh sách lý do.
- `main.py` khởi tạo logger (`cau_hinh_logger()`) và ghi log tên file, trạng thái, mã lý do (không ghi số CCCD đầy đủ); file ảnh không tồn tại sẽ in `Không tìm thấy file ảnh: ...` rồi bỏ qua, không sập.
- `process_file()` hiện là **bản tạm** trong `core/pipeline.py`: không đọc ảnh, luôn trả cùng một `BanGhi` giả (số CCCD giả `001090000001`, nguồn `ocr`, độ tin cậy `0.75`, trạng thái `can_xem_lai`, lý do `L05`) — chỉ để thử in kết quả. Sang G7 sẽ thay bằng pipeline thật (đọc ảnh → QR/OCR → kiểm tra → phân loại).
- Thiếu tham số: in hướng dẫn sử dụng và thoát với mã lỗi 1 (không sập).

**Cách chạy thử:**

```powershell
.\venv\Scripts\python.exe -X utf8 main.py data\samples\co_qr\co_qr_01.jpg
```

**Kết quả mong đợi:**

```text
====================================================
KẾT QUẢ XỬ LÝ: co_qr_01.jpg
====================================================
Số CCCD         : 001090000001
Họ tên          : Nguyễn Văn An
Ngày sinh       : 15/03/1990
Giới tính       : Nam
Quê quán        : Hà Nội
Nơi thường trú  : Số 1 đường Mẫu, Hà Nội
Ngày cấp        : 01/01/2021
Có giá trị đến  : (không có)
Nguồn dữ liệu   : ocr
Độ tin cậy      : 0.75
Trạng thái      : Cần xem lại (can_xem_lai, #F9A825)
Lý do:
  - [L05] Dòng 'so_cccd' đọc chưa chắc chắn (trường: so_cccd)
```

Có thể truyền nhiều ảnh để thử xử lý lần lượt (ảnh không tồn tại sẽ báo `Không tìm thấy file ảnh: ...` rồi bỏ qua):

```powershell
.\venv\Scripts\python.exe -X utf8 main.py data\samples\co_qr\co_qr_01.jpg data\samples\choi\choi_02.png
```

Thiếu tham số:

```powershell
.\venv\Scripts\python.exe -X utf8 main.py
```

→ In 2 dòng hướng dẫn `Cách dùng: ...` và `Ví dụ: ...`.

---

## Kiểm tra tổng hợp

```powershell
.\venv\Scripts\python.exe -m compileall -q config.py core app main.py scripts tests
```

Không có thông báo lỗi nghĩa là toàn bộ file Python biên dịch được (mã thoát 0).
