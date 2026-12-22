# HƯỚNG DẪN G3 — QUÉT MÃ QR CCCD

- **Ngày:** 22/12/2026
- **Nhánh:** `feat/g3-quet-qr` (tách từ `main` sau khi gộp G0–G2)
- **Việc đã làm:** G3.01 (kiểm tra thư viện OpenCV + pyzbar), G3.02 (`core/image_io.py` — hàm `doc_anh()`).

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

## Kiểm tra tổng hợp

```powershell
.\venv\Scripts\python.exe -m compileall -q config.py core app main.py scripts tests
```

Không có thông báo lỗi nghĩa là toàn bộ file Python biên dịch được (mã thoát 0).
