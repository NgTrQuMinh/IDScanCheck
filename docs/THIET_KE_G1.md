# THIẾT KẾ G1 — YÊU CẦU, DỮ LIỆU MẪU VÀ GIAO DIỆN

- **Cập nhật:** 21/12/2026 (G1.01–G1.07; bổ sung bảng so sánh loại giấy tờ, 2 màn hình giao diện, nhóm ảnh `choi`, nhóm ảnh quá tối `toi`, thư mục file lỗi mẫu `loi/` và script thống kê ảnh mẫu).
- **Nguồn chuẩn nghiệp vụ:** `docs/CLASSIFICATION_RULES.md` (nếu tài liệu này ghi khác thì làm theo `CLASSIFICATION_RULES.md`).
- **Phạm vi:** chốt yêu cầu bản đầu, danh sách trường, quy tắc 3 nhóm, phác thảo giao diện và mô tả bộ ảnh mẫu giả (`data/samples/`).

## G1.01. Loại giấy tờ hỗ trợ ở bản đầu

### So sánh các loại giấy tờ và đề xuất thứ tự làm

| Loại giấy tờ | Độ khó | Có QR? | Mức nhạy cảm dữ liệu | Đề xuất |
|---|---|---|---|---|
| **CCCD gắn chip** | Thấp–trung bình: mẫu thống nhất, ít trường, có QR chuẩn để đối chiếu | Có (QR trên thẻ, chuỗi 7 phần) | Cao (họ tên, ngày sinh, số CCCD, địa chỉ, ảnh chân dung) | **Làm đầu tiên (bản đầu)** |
| CCCD cũ / CMND không chip | Trung bình–cao: không QR, phải OCR toàn bộ; mẫu cũ đa dạng, chữ dễ mờ | Không | Cao | Để G13 |
| Hộ chiếu | Trung bình–cao: đọc mã MRZ 2 dòng ở đáy + OCR; ít ảnh mẫu phù hợp | Không QR phổ biến (có MRZ, có thể có chip) | Rất cao (dữ liệu quốc tế, số hộ chiếu) | Để G13 |
| Bằng lái xe | Trung bình: mẫu đa dạng (PET có QR, giấy cũ không QR), trường ít | Tùy loại | Cao | Để G13 |

**Kết luận:** chọn **CCCD gắn chip** làm loại giấy tờ duy nhất của bản đầu vì có QR giúp đối chiếu nhanh, độ khó thấp nhất và dễ sinh ảnh mẫu giả. Các loại khác để giai đoạn G13.

### Phạm vi đầu vào đã chốt

| Hạng mục | Đã chốt |
|---|---|
| Loại giấy tờ | **Chỉ CCCD** (Căn cước công dân gắn chip) |
| Định dạng ảnh | `jpg`, `jpeg`, `png` |
| Dung lượng | Tối đa **5 MB/ảnh** (đặt `maxUploadSize = 5` trong `.streamlit/config.toml` ở G8) |
| Số ảnh mỗi lần | Nhiều ảnh (xử lý theo lô) |
| Ngoài phạm vi (để G13) | CCCD cũ/CMND không chip, Hộ chiếu, Bằng lái xe, PDF nhiều trang, chụp camera trực tiếp |

- File sai định dạng, quá 5 MB hoặc không giải mã được thành ảnh → bản ghi `chua_ro` + lý do `L03`, không làm sập chương trình.

## G1.02. Danh sách trường và tên biến thống nhất

### Trường dữ liệu chính (dùng chung toàn dự án)

| Tên biến | Kiểu dữ liệu | Định dạng | Bắt buộc | Ghi chú |
|---|---|---|---|---|
| `so_cccd` | `str` hoặc `None` | Chuỗi 12 chữ số | **Có** | Luôn là chuỗi để giữ số `0` đầu; không dùng số nguyên |
| `ho_ten` | `str` hoặc `None` | Chữ tiếng Việt, viết hoa chữ cái đầu mỗi từ | **Có** | Giữ nguyên dấu |
| `ngay_sinh` | `str` hoặc `None` | `dd/mm/yyyy` | **Có** | Ngày phải tồn tại và hợp lệ (L07) |
| `gioi_tinh` | `str` hoặc `None` | `Nam` hoặc `Nữ` | Không | Chuẩn hóa từ `Nam/Male/M`, `Nữ/Nu/Female/F`; dùng cho L08 |
| `que_quan` | `str` hoặc `None` | Chuỗi | Không | |
| `noi_thuong_tru` | `str` hoặc `None` | Chuỗi | Không | |
| `ngay_cap` | `str` hoặc `None` | `dd/mm/yyyy` | Không | |
| `ngay_het_han` | `str` hoặc `None` | `dd/mm/yyyy` | Không | |

- Trường bắt buộc lấy từ `CAU_HINH["truong_bat_buoc"] = ["so_cccd", "ho_ten", "ngay_sinh"]`; thiếu trường bắt buộc nào → `chua_ro` + `L01`.
- Các trường nội bộ của `BanGhi` (`ten_file`, `nguon`, `do_tin_cay`, `do_tin_cay_truong`, `truong_khac_qr_ocr`, `canh_bao_anh`, `nhap_tay`, `da_xac_nhan`, `trang_thai`, `ly_do`) giữ nguyên theo `docs/CLASSIFICATION_RULES.md` mục 2 và `docs/BAO_CAO_HUONG_LAM_VA_PHAN_TICH_HE_THONG.md` mục 4.3.
- Quy ước đặt tên: biến/hàm/mã lý do **tiếng Việt không dấu**; thông báo hiển thị cho người dùng **tiếng Việt có dấu**.

### Cấu hình đã chốt (đặt trong `config.py` ở G2)

| Khóa | Giá trị | Ghi chú |
|---|---|---|
| `truong_bat_buoc` | `["so_cccd", "ho_ten", "ngay_sinh"]` | Thiếu → `L01` → `chua_ro` |
| `nguong_tin_cay_ocr` | `0.8` | Dưới ngưỡng → `L05` |
| `nguong_do_mo` | `100.0` | Ước lượng, tinh chỉnh bằng ảnh mẫu |
| `nguong_do_sang_toi` / `nguong_do_sang_sang` | `40` / `220` | Ước lượng |
| `canh_nho_toi_thieu` | `600` | Cạnh dài tối thiểu (điểm ảnh) |
| `tuoi_toi_thieu` / `tuoi_toi_da` | `0` / `120` | |
| `bat_L04_cho_qr` | `True` | Ảnh mờ/tối vẫn cảnh báo dù QR đọc được |
| `bat_L08` | `True` | Đối chiếu số CCCD với giới tính/năm sinh |
| `bat_doi_chieu_qr_ocr` | `False` | Không chạy OCR khi QR đã thành công |

Không tự đổi 3 cờ đã chốt khi chưa hỏi người dùng.

## G1.03. Quy tắc phân 3 nhóm

> Tiêu chí 3 nhóm đã được chốt trong `docs/CLASSIFICATION_RULES.md` (3 cờ cấu hình, mã lý do, 18 ca kiểm thử), không cần hỏi lại; dưới đây là bản tóm tắt để tra cứu nhanh.

| Nhóm (`trang_thai`) | Màu | Tên hiển thị | Điều kiện (theo thứ tự ưu tiên) | Mã lý do thường gặp | Câu hiển thị cho người dùng (ví dụ) |
|---|---|---|---|---|---|
| `chua_ro` | Đỏ | Chưa rõ | Có ít nhất 1 lý do `L01`, `L02`, `L03` hoặc `L13` | `L01`: thiếu trường bắt buộc; `L02`: không đọc được giấy tờ; `L03`: file hỏng/sai định dạng/quá 5 MB; `L13`: lỗi bất ngờ | "Thiếu họ tên", "Không đọc được giấy tờ trong ảnh", "File hỏng, sai định dạng hoặc quá 5 MB", "Lỗi xử lý ảnh, hãy thử lại hoặc nhập tay" |
| `can_xem_lai` | Vàng | Cần xem lại | Còn ít nhất 1 lý do khác (kể cả lý do mềm), hoặc chưa đủ bằng chứng để chắc chắn | `L04` ảnh mờ/tối/sáng/nhỏ, `L05` OCR không chắc chắn, `L06` số CCCD sai, `L07` ngày sinh sai, `L08` không khớp giới tính/năm sinh, `L09` QR khác OCR, `L10` trùng số CCCD, `L11` họ tên có ký tự lạ, `L12` nhập tay chưa xác nhận | "Ảnh hơi mờ, nên kiểm tra kỹ", "Dòng 'Số CCCD' đọc chưa chắc chắn", "Số CCCD chỉ có 11 chữ số", "Ngày sinh không hợp lệ", "Dữ liệu nhập tay, cần xác nhận" |
| `chac_chan` | Xanh | Chắc chắn | Không còn lý do nào và có bằng chứng: nguồn `qr`, hoặc `ocr`/`ai` có `do_tin_cay >= nguong_tin_cay_ocr`, hoặc `da_xac_nhan == True` | (rỗng) | (không có lý do) |

- Chi tiết điều kiện từng mã `L01`–`L13`, loại cứng/mềm và câu thông báo mẫu: `CLASSIFICATION_RULES.md` mục 4.
- Thao tác người dùng trên giao diện (nhập tay, "Xác nhận đúng", sửa trường): `CLASSIFICATION_RULES.md` mục 8. Đặc biệt: nhập tay đủ trường từ `chua_ro` chỉ lên `can_xem_lai` + `L12`, **không bao giờ lên thẳng `chac_chan`**.

## G1.04. Phác thảo giao diện (Streamlit — sẽ code ở G8)

Giao diện gồm **2 màn hình chính**: màn hình tải ảnh và màn hình kết quả có 3 tab. Trong màn hình kết quả, **ảnh nằm bên trái, dữ liệu nằm bên phải**.

### Màn hình 1 — Tải ảnh

```
┌──────────────────────────────────────────────────────────────────┐
│  IDScanCheck — Trích xuất CCCD từ ảnh                           │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  Kéo thả ảnh vào đây hoặc bấm để chọn                      │  │
│  │  Chấp nhận: jpg / jpeg / png — tối đa 5 MB mỗi ảnh         │  │
│  │  Chọn được nhiều ảnh                                        │  │
│  └────────────────────────────────────────────────────────────┘  │
│  Ảnh đã chọn: [thumbnail + tên file + nút xóa]  (cuộn ngang)    │
│                                                                  │
│  [ Bắt đầu xử lý ]                                               │
│  Tiến độ: [████████████░░░░░░░░] 12/24 ảnh                       │
└──────────────────────────────────────────────────────────────────┘
```

### Màn hình 2 — Kết quả (3 tab)

```
┌──────────────────────────────────────────────────────────────────┐
│  IDScanCheck — Kết quả      [ Tải ảnh khác ]  [ Xuất Excel ]  [ Xuất CSV ] │
│                                                                  │
│  ┌────────────────┐   ┌────────────────┐   ┌────────────────┐   │
│  │ 🟢 Chắc chắn   │   │ 🟡 Cần xem lại │   │ 🔴 Chưa rõ     │   │
│  │      15        │   │       6        │   │       3        │   │
│  └────────────────┘   └────────────────┘   └────────────────┘   │
│                                                                  │
│  Tab: [ Chắc chắn (15) ] [ Cần xem lại (6) ] [ Chưa rõ (3) ]    │
│  ┌────────────────────────────┬───────────────────────────────┐  │
│  │  ẢNH (bên trái)            │  DỮ LIỆU (bên phải)           │  │
│  │  ┌──────────────────────┐  │  so_cccd        : 001090000001│  │
│  │  │  ảnh CCCD thu nhỏ    │  │  ho_ten         : Nguyễn Văn An│ │
│  │  │  (bấm để phóng to)   │  │  ngay_sinh      : 15/03/1990  │  │
│  │  └──────────────────────┘  │  gioi_tinh      : Nam         │  │
│  │                            │  que_quan       : ...         │  │
│  │                            │  noi_thuong_tru : ...         │  │
│  │                            │  ngay_cap       : ...         │  │
│  │                            │  ngay_het_han   : ...         │  │
│  │                            │  Lý do: L05 — Dòng 'Số CCCD'  │  │
│  │                            │         đọc chưa chắc chắn    │  │
│  │                            │  [ Lưu thay đổi ]             │  │
│  │                            │  [ Xác nhận đúng ]            │  │
│  │                            │  [ Nhập tay ]                 │  │
│  └────────────────────────────┴───────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

### Bảng màu gợi ý

| Thành phần | Màu | Mã |
|---|---|---|
| Nền trang | Xám trắng | `#F5F7FA` |
| Chữ chính | Xám đậm | `#1F2937` |
| Nhóm Chắc chắn | Xanh lá | `#2E7D32` |
| Nhóm Cần xem lại | Vàng cam | `#F9A825` |
| Nhóm Chưa rõ | Đỏ | `#C62828` |
| Nút hành động chính | Xanh dương | `#2563EB` |
| Trường đang có lý do | Nền vàng nhạt, viền vàng | `#FFF8E1` / `#F9A825` |

### Mô tả từng thành phần

1. **Tải ảnh:** `st.file_uploader` nhận nhiều file `jpg/jpeg/png`; giới hạn 5 MB/ảnh. File lỗi vẫn hiện trong danh sách ở tab `Chưa rõ` với lý do `L03`, không làm sập app.
2. **Bắt đầu xử lý:** nút **"Bắt đầu xử lý"** + **thanh tiến độ** theo số ảnh đã xong; nút **"Tải ảnh khác"** / **"Xóa tất cả và làm lại"** xóa ảnh tạm, kết quả và bộ nhớ đệm.
3. **3 thẻ thống kê** xanh/vàng/đỏ luôn hiển thị đúng số lượng của 3 nhóm; **tên tab** có kèm số lượng `(n)`. Sau mỗi thao tác (sửa, xác nhận, nhập tay) phải cập nhật lại cả thẻ lẫn tên tab.
4. **Bố cục mỗi bản ghi:** ảnh bên trái (bấm để phóng to), dữ liệu bên phải dạng bảng/biểu mẫu sửa được; trường đang có lý do được tô vàng; cột lý do hiển thị mã (`L05`, `L06`, ...) và câu thông báo tiếng Việt có dấu.
5. **Nút thao tác trên từng bản ghi:**
   - `can_xem_lai`: có nút **"Xác nhận đúng"** — nếu còn lý do cứng thì giữ nguyên nhóm và hiện lý do; nếu chỉ còn lý do mềm thì bản ghi lên `chac_chan`.
   - `chua_ro`: người dùng **nhập tay** đủ trường bắt buộc → chạy lại kiểm tra, đặt `nguon = "tay"`, `nhap_tay = True`, gắn `L12` → vào `can_xem_lai` (không bao giờ lên thẳng `chac_chan`).
   - Bất kỳ nhóm nào: sửa một trường rồi bấm **"Lưu thay đổi"** → đặt `da_xac_nhan = False`, chạy lại toàn bộ kiểm tra kể cả `L10` cho cả lô.
6. **Xuất dữ liệu:** nút **Xuất Excel** và **Xuất CSV** (định dạng file chốt ở G9; CSV ghi `utf-8-sig`, cột số CCCD lưu dạng văn bản để giữ số `0` đầu).
7. **Thông báo & lỗi:** mọi thông báo bằng tiếng Việt có dấu; lỗi bất ngờ được bắt và hiển thị `L13` thay vì sập trang.

## G1.05–G1.07. Bộ dữ liệu mẫu giả

> **Không dùng ảnh CCCD thật.** Toàn bộ ảnh mẫu là ảnh giả được sinh bằng `scripts/tao_anh_mau.py` (Pillow + OpenCV tạo mã QR), tên/ngày/địa chỉ/số CCCD đều là dữ liệu giả; trên mỗi ảnh có dòng "MẪU GIẢ - DỮ LIỆU THỬ NGHIỆM". Ảnh mẫu và `labels.csv` được phép commit theo `.gitignore`.

### Cách tạo ảnh giả hợp lệ và cách che thông tin thật

- **Ưu tiên ảnh tự tạo:** dùng script sinh thẻ giả với dữ liệu bịa hoàn toàn (họ tên, số CCCD, địa chỉ, ngày tháng đều không ứng với người thật). Số CCCD tuân theo quy ước giả định của L08 và có dòng ghi chú "MẪU GIẢ".
- **Nếu buộc phải dùng ảnh giấy tờ thật để thử:** phải che/mờ trước khi lưu hoặc chia sẻ:
  - che số CCCD (chỉ để lại tối đa 4 số cuối);
  - che họ tên, ngày sinh, quê quán/nơi thường trú, ảnh chân dung;
  - che hoặc làm mờ mã QR (QR chứa gần như toàn bộ thông tin cá nhân);
  - lưu riêng trong `data/real/` (đã bị `.gitignore` bỏ qua, **không commit**), không dán lên chat/AI, xóa sau khi dùng xong.
- **Không đưa ảnh thật vào `data/samples/`** hay bất kỳ file nào được commit lên Git.

### Danh sách tình huống ảnh (đủ và xấu)

| Tình huống | Có trong bộ mẫu hiện tại? | Ghi chú |
|---|---|---|
| Rõ nét, chụp thẳng, đủ góc | Có | `ro_net`, `co_qr`, `khong_qr` |
| Có QR còn đọc được | Có | `co_qr`, `nghieng` (8 ảnh) |
| Không có QR | Có | `ro_net`, `mo`, `choi`, `toi`, `khong_qr` |
| Mờ nhẹ (chữ vẫn đọc được) | Có | `mo` ảnh 01–02 |
| Mờ nặng (chữ khó đọc) | Có | `mo` ảnh 03–04 |
| Nghiêng | Có | `nghieng` (xoay 8–14°, có QR) |
| Chói / quá sáng | Có | `choi` (vệt chói trắng chéo + tăng sáng toàn ảnh) |
| Quá tối | Có | `toi` (2 ảnh làm tối mạnh, độ sáng trung bình < 40) |
| Thiếu góc / mất QR | Có | `thieu_goc` (cắt mất góc phải trên chứa QR) |
| Quá nhỏ (< 600 px), file hỏng, sai định dạng | Có | `data/samples/loi/` (3 file lỗi mẫu, không tính vào 30 ảnh mẫu) |
| > 5 MB | Chưa có trong Git | Tạo file tạm khi chạy test G3/G10 để tránh phình repo (mong đợi `L03`) |

### Bộ ảnh mẫu hiện tại (G1.05, G1.07)

- **Số lượng:** **30 ảnh** = 7 nhóm × 4 ảnh + nhóm `toi` 2 ảnh (nằm trong khoảng 20–30 ảnh); xen kẽ `.jpg` và `.png`.
- **Thư mục `data/samples/<nhóm>/`:**

| Nhóm | Số ảnh | Có QR | Đặc điểm | Cảnh báo kỳ vọng | Mục đích |
|---|---|---|---|---|---|
| `ro_net` | 4 | Không | Rõ nét, chụp thẳng, nền sạch | — | Luồng OCR ở điều kiện lý tưởng |
| `mo` | 4 | Không | 2 ảnh mờ nhẹ (Gaussian bán kính 1.6) + 2 ảnh mờ nặng (bán kính 4.5) | `mo` | Kiểm tra cảnh báo ảnh mờ / `L04` (mờ nhẹ còn đọc được chữ; mờ nặng dễ thành `L02`) |
| `nghieng` | 4 | Có | Xoay 8–14° (cả hai chiều) | — | Kiểm tra QR/tiền xử lý ảnh nghiêng |
| `choi` | 4 | Không | Vệt chói trắng chéo + tăng sáng toàn ảnh, độ sáng trung bình > 220 | `qua_sang` | Kiểm tra cảnh báo ảnh quá sáng / `L04` |
| `toi` | 2 | Không | Làm tối mạnh toàn ảnh (nhân độ sáng 0.16), độ sáng trung bình < 40 | `qua_toi` | Kiểm tra cảnh báo ảnh quá tối / `L04` |
| `co_qr` | 4 | Có | Rõ nét, chụp thẳng | — | Luồng QR thành công (nguồn `qr`) |
| `khong_qr` | 4 | Không | Rõ nét, nền xám hơi tối | — | Luồng OCR khi ảnh không có QR |
| `thieu_goc` | 4 | Bị cắt mất | Cắt mất góc phải trên (mất cả QR) | — | Ảnh thiếu góc, QR không đọc được |

- **File lỗi mẫu trong `data/samples/loi/` (không tính vào 30 ảnh mẫu, không có dòng trong `labels.csv`):**

| File | Mô tả | Mong đợi khi xử lý |
|---|---|---|
| `anh_qua_nho.jpg` | Ảnh rõ nét thu nhỏ còn 400×265 px (< 600 px) | Cảnh báo `qua_nho` / `L04` |
| `file_hong.jpg` | File chữ thường, không giải mã được thành ảnh | `L03` → `chua_ro` |
| `sai_dinh_dang.bmp` | Ảnh BMP hợp lệ nhưng đuôi không thuộc `jpg/jpeg/png` | `L03` → `chua_ro` |
| `README.md` | Ghi chú mục đích từng file lỗi | — |

- **Độ sáng/độ mờ đã kiểm chứng với ngưỡng ước lượng trong `CAU_HINH`:**
  - Ảnh thường: độ sáng trung bình **176–191** (giữa khoảng tối 40 và sáng 220 nên không bị báo `qua_sang`/`qua_toi` oan); độ mờ Laplacian **~1400–3200** (> 100).
  - `mo`: độ mờ Laplacian **~12.6** (mờ nhẹ) và **~0.5** (mờ nặng), đều dưới ngưỡng 100 → cảnh báo `mo`.
  - `choi`: độ sáng trung bình **~223** (> 220) → cảnh báo `qua_sang`.
  - `toi`: độ sáng trung bình **~30.3** (< 40) → cảnh báo `qua_toi`; Laplacian **~40** cũng dưới 100 nên khi đánh giá ảnh tối cần ưu tiên cảnh báo `qua_toi` (có thể kèm `mo` trong `canh_bao_anh`).
- **Quy ước số CCCD trong ảnh giả:** `mã tỉnh (3) + chữ số giới tính/thế kỷ (1) + 2 số cuối năm sinh (2) + 6 số ngẫu nhiên`. Chữ số thứ 4: `0` = Nam (1900–1999), `1` = Nữ (1900–1999), `2` = Nam (2000–2099), `3` = Nữ (2000–2099) — khớp quy ước đang dùng cho `L08` (vẫn cần tự kiểm chứng với nguồn chính thức khi dùng dữ liệu thật). Các ảnh trong bộ có số CCCD **không trùng nhau** để đánh giá từng ảnh độc lập; ca trùng `L10` sẽ tạo riêng khi viết pytest.
- **Chuỗi QR giả (7 phần, phân cách `|`):** `so_cccd||ho_ten|ddmmyyyy|gioi_tinh|noi_thuong_tru|ddmmyyyy`. Phần thứ 2 để trống (số CMND cũ bỏ qua); phần cuối là ngày cấp. Đây là định dạng tạm theo báo cáo, sẽ đối chiếu lại khi làm G3.05. Đã kiểm tra: QR đọc được 4/4 ảnh `co_qr` và 4/4 ảnh `nghieng`, nội dung giải mã khớp nhãn.
- **Một nửa số ảnh** có thêm dòng "Có giá trị đến" (`ngay_het_han`), nửa còn lại không có (`ngay_het_han` để trống trong nhãn).

### `data/samples/labels.csv` (G1.06)

File UTF-8 có BOM để mở bằng Excel đúng tiếng Việt, gồm **30 dòng** (mỗi ảnh mẫu một dòng; không gồm các file lỗi trong `loi/`), các cột:

| Cột | Ý nghĩa |
|---|---|
| `ten_file` | Đường dẫn tương đối từ `data/samples/`, ví dụ `co_qr/co_qr_01.jpg` |
| `nhom` | Tên nhóm chất lượng (`ro_net`, `mo`, `nghieng`, `choi`, `toi`, `co_qr`, `khong_qr`, `thieu_goc`) |
| `co_qr` | `1` nếu QR còn nguyên và nhìn thấy được, `0` nếu không |
| `so_cccd`, `ho_ten`, `ngay_sinh`, `gioi_tinh`, `que_quan`, `noi_thuong_tru`, `ngay_cap`, `ngay_het_han` | Đáp án đúng của thẻ giả in trên ảnh (cột trống nghĩa là không có/không in) |
| `canh_bao_anh_mong_doi` | Cảnh báo ảnh mong đợi theo `CLASSIFICATION_RULES.md`: `mo` cho nhóm `mo`, `qua_sang` cho nhóm `choi`, `qua_toi` cho nhóm `toi`, còn lại để trống |
| `ghi_chu` | Ghi chú cách tạo ảnh (ảnh mờ nhẹ/nặng, góc xoay, chói sáng, quá tối, bị cắt góc, có/không QR) |

### Script và cách chạy thử (G1.06, G1.07)

#### 1. `scripts/tao_anh_mau.py` — tạo cấu trúc thư mục, 30 ảnh giả, file lỗi mẫu và `labels.csv`

Script tự tạo `data/samples/` cùng 8 thư mục con (`ro_net`, `mo`, `nghieng`, `choi`, `co_qr`, `khong_qr`, `thieu_goc`, `toi`), sinh ảnh theo đúng từng dòng chú thích tiếng Việt, tạo thư mục `loi/` gồm 3 file lỗi mẫu + `README.md`, rồi ghi `labels.csv`. Hạt giống ngẫu nhiên cố định nên chạy lại cho cùng kết quả.

```powershell
.\venv\Scripts\python.exe -X utf8 scripts\tao_anh_mau.py
```

**Kết quả mong đợi:**

```text
Đã sinh 30 ảnh mẫu giả trong: D:\LAPTRINHs\Tools\IDScanCheck\data\samples
Đã tạo 3 file lỗi mẫu trong: D:\LAPTRINHs\Tools\IDScanCheck\data\samples\loi
Đã ghi file nhãn: D:\LAPTRINHs\Tools\IDScanCheck\data\samples\labels.csv
```

Trong `data/samples/` sẽ có 8 thư mục ảnh (7 thư mục 4 file `<nhóm>_01.jpg`, `_02.png`, `_03.jpg`, `_04.png`; riêng `toi/` có 2 file `toi_01.jpg`, `toi_02.png`), thư mục `loi/` gồm 3 file lỗi + `README.md`, và file `labels.csv` 30 dòng.

#### 2. `scripts/thong_ke_anh_mau.py` — đọc `labels.csv`, in số ảnh mỗi nhóm chất lượng

```powershell
.\venv\Scripts\python.exe -X utf8 scripts\thong_ke_anh_mau.py
```

**Kết quả mong đợi:**

```text
Tổng số ảnh mẫu: 30

Nhóm chất lượng   Số ảnh  Có QR
---------------------------------
ro_net                 4      0
mo                     4      0
nghieng                4      4
choi                   4      0
toi                    2      0
co_qr                  4      4
khong_qr               4      0
thieu_goc              4      0
---------------------------------
Tổng cộng             30      8

Số ảnh kỳ vọng có cảnh báo ảnh (cột canh_bao_anh_mong_doi):
  - mo: 4 ảnh
  - qua_sang: 4 ảnh
  - qua_toi: 2 ảnh

Đã kiểm tra: đủ 30 file ảnh tồn tại trong D:\LAPTRINHs\Tools\IDScanCheck\data\samples

File lỗi mẫu trong D:\LAPTRINHs\Tools\IDScanCheck\data\samples\loi (không tính vào ảnh mẫu): 3 file
  - anh_qua_nho.jpg
  - file_hong.jpg
  - sai_dinh_dang.bmp
```
