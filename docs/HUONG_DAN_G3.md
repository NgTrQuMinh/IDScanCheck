# HƯỚNG DẪN G3 — QUÉT MÃ QR CCCD

- **Ngày:** 22/12/2026
- **Nhánh:** `feat/g3-quet-qr` cho G3.01–G3.02 (đã gộp vào `main` qua PR #5); `feat/g3-doc-qr` cho G3.03–G3.04 (đã gộp vào `main` qua PR #6); `feat/g3-tach-du-lieu-qr` cho G3.05–G3.07.
- **Việc đã làm:** G3.01 (kiểm tra thư viện OpenCV + pyzbar), G3.02 (`core/image_io.py` — hàm `doc_anh()`), G3.03–G3.04 (`core/qr_reader.py` — hàm `doc_qr()`), G3.05–G3.07 (`core/qr_reader.py` — hàm `tach_chuoi_qr()`, `chuyen_ngay()`, `doc_cccd_tu_qr()`).

---

## G3.01. Kiểm tra OpenCV và pyzbar

- Máy đã cài sẵn từ G0.05 trong `venv`:
  - `opencv-contrib-python==4.10.0.84` — cung cấp `cv2` (dùng thay cho `opencv-python`; **không cài thêm** `opencv-python` để tránh ghi đè/xung đột).
  - `pyzbar==0.1.9` — bản wheel Windows 64-bit đã kèm sẵn `libzbar-64.dll`, nên **không cần cài zbar riêng**.
- Phiên bản kiểm tra được: OpenCV `4.10.0`, pyzbar `0.1.9`.

### Cách chạy thử

```powershell
.\venv\Scripts\python.exe -X utf8 -c "import cv2; from PIL import Image; from pyzbar.pyzbar import decode; print('OpenCV:', cv2.__version__); kq = decode(Image.open(r'data\samples\co_qr\co_qr_01.jpg')); print([x.data.decode('utf-8') for x in kq])"
```

**Kết quả mong đợi:**

```text
OpenCV: 4.10.0
['046085068962||Dương Văn An|26091985|Nam|Số 196 Đường Mẫu Số, Phường Mẫu Số, Thừa Thiên Huế|19112022']
```

- Thử thêm ảnh nghiêng `data\samples\nghieng\nghieng_01.jpg` cũng đọc được 1 QR; ảnh `data\samples\ro_net\ro_net_01.jpg` không có QR nên trả danh sách rỗng (đúng thiết kế).

### Lỗi thường gặp

- `ImportError: Unable to find zbar shared library`: kiểm tra Python đang dùng phải là 64-bit (`.\venv\Scripts\python.exe -c "import platform; print(platform.architecture())"`); nếu đúng 64-bit mà vẫn lỗi thì cài lại `pyzbar`: `.\venv\Scripts\python.exe -m pip install --force-reinstall pyzbar==0.1.9`.
- Cài cả `opencv-python` lẫn `opencv-contrib-python`: có thể ghi đè thư viện `cv2` — chỉ giữ `opencv-contrib-python` theo `requirements.txt`.

---

## G3.02. Hàm đọc ảnh an toàn (`core/image_io.py`)

- Hàm `doc_anh(duong_dan)` trả về **mảng numpy màu BGR** `(cao, rộng, 3)` nếu đọc được, hoặc **`None`** nếu:
  - File không tồn tại;
  - Không đọc được file (lỗi hệ điều hành, không có quyền...);
  - File rỗng (0 byte);
  - File hỏng / không giải mã được thành ảnh.
- Cách đọc: `np.fromfile(str(duong_dan), dtype=np.uint8)` rồi `cv2.imdecode(mang_byte, cv2.IMREAD_COLOR)` — **không dùng `cv2.imread`** vì trên Windows `cv2.imread` có thể không đọc được đường dẫn có dấu tiếng Việt.
- Mỗi lỗi đều được ghi cảnh báo rõ ràng (tiếng Việt có dấu) vào `logs/app.log` qua `cau_hinh_logger()`; chương trình không sập.
- Lưu ý phạm vi: G3.02 chỉ lo **file tồn tại + giải mã được ảnh**. Việc chặn sai đuôi định dạng / file > 5 MB / ảnh quá nhỏ (mã `L03`, `L04`) sẽ làm ở bước kiểm tra đầu vào/pipeline sau.

### Cách chạy thử

```powershell
.\venv\Scripts\python.exe -X utf8 core\image_io.py
```

**Kết quả mong đợi:**

```text
Ảnh hợp lệ: đọc được, kích thước (cao, rộng, kênh) = (730, 1100, 3)
File ảnh hỏng: kết quả = None (mong đợi None)
File không tồn tại: kết quả = None (mong đợi None)
Đường dẫn có dấu tiếng Việt: đọc được, kích thước = (730, 1100, 3)
```

- Lần chạy thử tự chép ảnh mẫu ra file tạm `output\thử ảnh cccd có dấu.jpg` để kiểm tra đường dẫn có dấu tiếng Việt rồi **xóa file tạm** ngay sau đó.
- Trong `logs/app.log` sẽ có 2 dòng cảnh báo mới:

```text
... | WARNING | idscancheck | File ảnh hỏng hoặc không giải mã được: ...\data\samples\loi\file_hong.jpg
... | WARNING | idscancheck | Không tìm thấy file ảnh: ...\data\samples\khong_co.jpg
```

### Ghi chú thêm

- `doc_anh()` đọc được cả `data\samples\loi\anh_qua_nho.jpg` (không phải file hỏng, chỉ nhỏ 400×265) và `sai_dinh_dang.bmp` (BMP hợp lệ nhưng sai đuôi cho phép) — đúng phạm vi G3.02; các kiểm tra đó thuộc bước sau.
- Ảnh trả về luôn có 3 kênh màu BGR, kể cả khi file gốc là ảnh xám.

---

## G3.03–G3.04. Hàm phát hiện và giải mã QR (`core/qr_reader.py`)

> **Thay đổi so với mô tả G3.03 gốc:** mô tả G3.03 gốc ghi hàm `doc_qr(anh)` trả về **chuỗi QR hoặc `None`**. Do yêu cầu của G3.04 cần trả thêm tên biến thể đã đọc thành công để ghi log, kiểu trả về của `doc_qr(anh)` đã đổi thành **tuple `(chuoi_qr, ten_bien_the)`**:
> - Đọc thành công: `(chuoi_qr, "goc")` hoặc `(chuoi_qr, "phong_to_1_5")` / `"phong_to_2_0"` / `"lam_net"`.
> - Không đọc được hoặc có lỗi bất kỳ: `(None, None)`.

### Cách hoạt động

- Nhận `anh` là mảng numpy BGR (đầu ra của `doc_anh()`), dùng `pyzbar.pyzbar.decode` để tìm và giải mã **tất cả** mã QR có trong ảnh.
- Nội dung QR được giải mã UTF-8 (bỏ ký tự hỏng nếu có).
- **Ưu tiên chuỗi chứa ký tự `|`** (đúng định dạng QR CCCD). Nếu ảnh có nhiều mã QR, mã nào có `|` được ưu tiên hơn mã không có `|`.
- **Chỉ dừng thử biến thể khi gặp chuỗi có `|`.** Chuỗi không có `|` chỉ được giữ làm **phương án dự phòng** (lấy chuỗi dự phòng đầu tiên gặp) và chỉ trả về khi đã thử hết mọi biến thể mà không có chuỗi nào chứa `|`.
- **Không bao giờ làm sập:** ảnh `None`, mảng rỗng, sai kiểu, lỗi OpenCV/pyzbar khi tạo biến thể hay lỗi bất ngờ đều được bắt và trả `(None, None)`; lỗi được ghi vào `logs/app.log` (không ghi nội dung QR).
- Thứ tự thử: `goc` (ảnh gốc) → `phong_to_1_5` (phóng to 1.5 lần) → `phong_to_2_0` (phóng to 2 lần) → `lam_net` (kernel làm nét). Mỗi biến thể chỉ tạo ảnh tạm trong bộ nhớ, không lưu file.

### Kết quả chạy thử 8 ảnh QR mẫu (bước tinh gọn biến thể)

- Chạy `doc_qr()` trên **8 ảnh có QR** trong bộ mẫu (`co_qr` 4 ảnh + `nghieng` 4 ảnh, theo `data/samples/labels.csv`): **cả 8 ảnh đều đọc được ngay ở biến thể `goc`** và đều ra chuỗi có `|` → không biến thể nào phải dùng đến trên 8 ảnh gốc.
- Để biết biến thể nào thật sự có ích, đã thử thêm trên **bản sao bị làm khó** của chính 8 ảnh QR đó (thu nhỏ còn 40% / 35% kích thước, làm mờ Gaussian k=9 / k=11, xoay 90°/180°):

| Biến thể | Cứu được ảnh khi thu nhỏ 0.4 | Thu nhỏ 0.35 | Mờ k=9 | Mờ k=11 | Xoay 90°/180° | Kết luận |
|---|---|---|---|---|---|---|
| `xam` (ảnh xám) | 0/8 | 0/8 | 0/8 | 0/8 | 0/8 (gốc đọc được 8/8) | Không cứu được ảnh nào → **đã bỏ** |
| `phong_to_1_5` | **7/8** | **4/8** | 0/8 | 0/8 | — | Giữ |
| `phong_to_2_0` | **8/8** | **6/8** | **3/8** | 0/8 | — | Giữ |
| `lam_net` | 0/8 | **3/8** | **8/8** | **2/8** | — | Giữ |
| `clahe` | 0/8 | 0/8 | 0/8 | 0/8 | — | Không cứu được ảnh nào → **đã bỏ** |
| `xoay_90` | 0/8 | 0/8 | 0/8 | 0/8 | gốc đã đọc được 8/8 | Không cần → **đã bỏ** |

- Ghi chú: `xam`, `clahe`, `xoay_90` là các biến thể G3.04 gốc có nêu; sau khi kiểm tra thực tế không cứu được ảnh nào nên đã bỏ khỏi `CAC_BIEN_THE` để code gọn (pyzbar tự xử lý được ảnh xám và các hướng xoay 90°/180°). Ba biến thể `phong_to_1_5`, `phong_to_2_0`, `lam_net` được giữ vì có cứu được ảnh khi QR bị nhỏ hoặc mờ.

### Cách chạy thử

```powershell
.\venv\Scripts\python.exe -X utf8 core\qr_reader.py
```

**Kết quả mong đợi:**

```text
co_qr/co_qr_01.jpg: biến thể=goc, nội dung=046085068962||Dương Văn An|26091985|Nam|Số 196 Đường Mẫu Số, Phường Mẫu Số, Thừa Thiên Huế|19112022
nghieng/nghieng_01.jpg: biến thể=goc, nội dung=031092000027||Đặng Hữu Sơn|12121992|Nam|Số 99 Đường Số 2, Phường Mẫu Số, Hải Phòng|15062023
ro_net/ro_net_01.jpg: (None, None)
thieu_goc/thieu_goc_01.jpg: (None, None)
anh=None: (None, None)

Kiểm tra 8 ảnh QR mẫu:
  - co_qr/co_qr_01.jpg: biến thể=goc, có '|'=True
  - co_qr/co_qr_02.png: biến thể=goc, có '|'=True
  - co_qr/co_qr_03.jpg: biến thể=goc, có '|'=True
  - co_qr/co_qr_04.png: biến thể=goc, có '|'=True
  - nghieng/nghieng_01.jpg: biến thể=goc, có '|'=True
  - nghieng/nghieng_02.png: biến thể=goc, có '|'=True
  - nghieng/nghieng_03.jpg: biến thể=goc, có '|'=True
  - nghieng/nghieng_04.png: biến thể=goc, có '|'=True
```

### Kiểm tra thêm các quy tắc (đã chạy thử, đều đạt)

- `doc_qr(None)`, mảng rỗng, sai kiểu, ảnh nhiễu không có QR, lỗi bất ngờ → `(None, None)`, không sập.
- Ảnh 1 QR có `|` → trả ngay `(chuoi, "goc")`.
- Ảnh 1 QR không có `|` → vẫn thử hết biến thể, không ra chuỗi có `|` thì trả chuỗi dự phòng kèm biến thể đầu tiên đọc được (ví dụ `("KHONGCO", "goc")`).
- Ảnh có 2 QR (1 mã không `|` + 1 mã có `|`) → trả mã có `|`.
- Mô phỏng: ảnh gốc chỉ ra chuỗi không `|`, biến thể `phong_to_1_5` ra chuỗi có `|` → trả `(chuoi_co_pipe, "phong_to_1_5")` (không dừng ở dự phòng).
- Mô phỏng: một biến thể ném lỗi → bỏ qua, thử tiếp biến thể sau.

---

## G3.05–G3.07. Tách chuỗi QR, chuyển ngày và tạo `BanGhi` (`core/qr_reader.py`)

### G3.05 — `tach_chuoi_qr(chuoi)`

- Trả về tuple `(ket_qua, ly_do)`:
  - Thành công: `(dict, None)` với 6 khóa `so_cccd`, `ho_ten`, `ngay_sinh`, `gioi_tinh`, `noi_thuong_tru`, `ngay_cap` (bỏ phần tử thứ 2 là **số CMND cũ**).
  - Lỗi cấu trúc: `(None, "lý do ...")` (ví dụ không phải chuỗi, chuỗi rỗng, không đúng **7 phần tử**).
- Thứ tự 7 phần tử của QR CCCD: số CCCD `|` số CMND cũ `|` họ tên `|` ngày sinh `|` giới tính `|` nơi thường trú `|` ngày cấp.
- Chỉ kiểm tra **cấu trúc** (đúng 7 phần tử). Mỗi phần tử được cắt khoảng trắng/xuống dòng hai đầu; **phần tử rỗng đổi thành `None`, không báo lỗi** (ví dụ ô CMND cũ để trống `||` vẫn đúng 7 phần tử) để bước kiểm tra sau gắn `L01` nếu là trường bắt buộc.

### G3.06 — `chuyen_ngay(chuoi)`

- Trả về tuple `(ngay, ly_do)`:
  - Hợp lệ: `("dd/mm/yyyy", None)`.
  - Để trống (`None` hoặc chuỗi rỗng): `(None, None)` — **không coi là lỗi** (ví dụ ngày cấp để trống).
  - Sai: `(None, "lý do ...")` — kiểm tra đủ **8 ký tự** và **toàn chữ số ASCII `0`–`9`** trước khi gọi `datetime.strptime(..., "%d%m%Y")`; ngày không tồn tại (ví dụ `31022000`, `29022019`) trả lý do "Ngày không tồn tại".

### G3.07 — `doc_cccd_tu_qr(duong_dan)`

- Ghép: `doc_anh()` → `doc_qr()` → `tach_chuoi_qr()` → `chuyen_ngay()` cho `ngay_sinh` và `ngay_cap` → trả về tuple `(BanGhi, ly_do)`:
  - Thành công: `(BanGhi, None)` với `nguon = "qr"`.
  - Không đọc được ảnh / không có QR / tách chuỗi lỗi: `(None, lý do)`.
- **Ngày sai không làm mất bản ghi:** nếu `chuyen_ngay` lỗi với `ngay_sinh` hoặc `ngay_cap`, hàm **giữ nguyên chuỗi gốc** trong `BanGhi` để bước kiểm tra sau (G7) gắn `L07`; chỉ trả `(None, lý do)` khi đọc ảnh/đọc QR/tách chuỗi thất bại.
- **`do_tin_cay = None`** (và `do_tin_cay_truong = None`) cho nguồn `qr` theo `docs/CLASSIFICATION_RULES.md` (trường này chỉ có khi nguồn là `ocr` hoặc `ai`).
- **`trang_thai`** dùng đúng giá trị mặc định của `BanGhi` trong `core/models.py` (`chua_ro`), G3.07 không tự đặt/xếp nhóm — việc phân loại để G7 làm.
- **Log:** chỉ ghi tên file, tên biến thể đã đọc được và lý do kỹ thuật; **không ghi nội dung QR hay số CCCD**.

### Cách chạy thử

```powershell
.\venv\Scripts\python.exe -X utf8 core\qr_reader.py
```

**Kết quả mong đợi (phần G3.05–G3.07):**

```text
Kiểm tra tach_chuoi_qr (3 ví dụ giả):
  - Hợp lệ: số CCCD=046085068962, họ tên=Dương Văn An, ngày sinh=26091985, giới tính=Nam, ngày cấp=19112022
  - Có khoảng trắng: số CCCD=046085068962, họ tên=Dương Văn An, ngày sinh=26091985, giới tính=Nam, ngày cấp=19112022
  - Sai số phần tử (6): dữ liệu=None, lý do=Chuỗi QR phải có đúng 7 phần tử (hiện có 6)

Kiểm tra chuyen_ngay (6 ca):
  - '26091985': kết quả=26/09/1985, lý do=None -> ĐÚNG (mong đợi 26/09/1985)
  - '19112022': kết quả=19/11/2022, lý do=None -> ĐÚNG (mong đợi 19/11/2022)
  - '31022000': kết quả=None, lý do=Ngày không tồn tại -> ĐÚNG (mong đợi None)
  - '29022019': kết quả=None, lý do=Ngày không tồn tại -> ĐÚNG (mong đợi None)
  - 'abcd1234': kết quả=None, lý do=Ngày phải gồm toàn chữ số -> ĐÚNG (mong đợi None)
  - '1234': kết quả=None, lý do=Ngày phải có đủ 8 chữ số (hiện có 4 ký tự) -> ĐÚNG (mong đợi None)
  - ngày để trống (None): (None, None)

Kiểm tra doc_cccd_tu_qr:
  - Ảnh có QR: nguồn=qr, do_tin_cay=None, trạng thái=chua_ro, ngày sinh=26/09/1985, ngày cấp=19/11/2022
  - Ảnh không QR: ban_ghi=None, lý do=Không đọc được mã QR trong ảnh: ro_net_01.jpg
  - File không tồn tại: ban_ghi=None, lý do=Không đọc được file ảnh: khong_co.jpg
```

### Kiểm tra thêm (script tạm, không lưu trong dự án — tất cả đạt)

- `tach_chuoi_qr`: chuỗi mẫu thật 7 phần tử ánh xạ đúng, bỏ số CMND cũ; cắt khoảng trắng/xuống dòng; các ô rỗng (`||`, `||||||`) thành `None`; chuỗi `None`/rỗng/sai kiểu/6 hoặc 8 phần tử trả `(None, lý do)`.
- `chuyen_ngay`: ngày hợp lệ, năm nhuận `29022020`, ngày để trống (`None`, `""`, khoảng trắng) → `(None, None)`; ngày sai, thiếu số, chữ cái, chữ số Unicode (Ả Rập, full-width) đều bị từ chối có lý do.
- `doc_cccd_tu_qr`: ảnh `co_qr_01.jpg` ra `BanGhi` đúng (`nguon="qr"`, `do_tin_cay=None`, `trang_thai="chua_ro"`, `ngay_sinh="26/09/1985"`, `ngay_cap="19/11/2022"`); ảnh không QR / file thiếu / đường dẫn `None` trả `(None, lý do)`; QR có ngày sai (`31022000`, `00000000`) **vẫn trả `BanGhi`** và giữ nguyên chuỗi gốc; QR có ô trống trả `None` ở trường đó; QR sai cấu trúc trả `(None, lý do)`; log mới chỉ có tên file + biến thể, không chứa nội dung QR hay số CCCD.

---

## Kiểm tra tổng hợp

```powershell
.\venv\Scripts\python.exe -m compileall -q config.py core app main.py scripts tests
```

Không có thông báo lỗi nghĩa là toàn bộ file Python biên dịch được (mã thoát 0).
