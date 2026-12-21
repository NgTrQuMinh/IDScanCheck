# THIẾT KẾ G1 — YÊU CẦU, DỮ LIỆU MẪU VÀ GIAO DIỆN

- **Cập nhật:** 21/12/2026 (G1.01–G1.04).
- **Nguồn chuẩn nghiệp vụ:** `docs/CLASSIFICATION_RULES.md` (nếu tài liệu này ghi khác thì làm theo `CLASSIFICATION_RULES.md`).
- **Phạm vi:** chốt yêu cầu bản đầu, danh sách trường, quy tắc 3 nhóm, phác thảo giao diện và mô tả bộ ảnh mẫu giả (`data/samples/`).

## G1.01. Loại giấy tờ hỗ trợ ở bản đầu

| Hạng mục | Đã chốt |
|---|---|
| Loại giấy tờ | **Chỉ CCCD** (Căn cước công dân gắn chip) |
| Định dạng ảnh | `jpg`, `jpeg`, `png` |
| Dung lượng | Tối đa **5 MB/ảnh** (đặt `maxUploadSize = 5` trong `.streamlit/config.toml` ở G8) |
| Số ảnh mỗi lần | Nhiều ảnh (xử lý theo lô) |
| Ngoài phạm vi (để G13) | CCCD cũ/CMND không chip, Hộ chiếu, Bằng lái xe, PDF nhiều trang, chụp camera trực tiếp |

- File sai định dạng, quá 5 MB hoặc không giải mã được thành ảnh → bản ghi `chua_ro` + lý do `L03`, không làm sập chương trình.
- Lý do chọn CCCD trước: có QR chuẩn hóa để đối chiếu, cấu trúc trường rõ ràng, dễ tạo ảnh mẫu giả (không cần dùng giấy tờ thật).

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

## G1.03. Quy tắc phân 3 nhóm (tóm tắt — chi tiết theo `CLASSIFICATION_RULES.md`)

| Nhóm (`trang_thai`) | Màu | Tên hiển thị | Khi nào |
|---|---|---|---|
| `chac_chan` | Xanh | Chắc chắn | Không còn lý do nào và có bằng chứng rõ ràng: nguồn `qr`, hoặc `ocr`/`ai` có `do_tin_cay >= nguong_tin_cay_ocr`, hoặc `da_xac_nhan == True` |
| `can_xem_lai` | Vàng | Cần xem lại | Còn ít nhất 1 lý do (trừ L01/L02/L03/L13), hoặc thiếu bằng chứng |
| `chua_ro` | Đỏ | Chưa rõ | Có lý do `L01`, `L02`, `L03` hoặc `L13` |

- Thứ tự xếp nhóm: (1) có L01/L02/L03/L13 → `chua_ro`; (2) còn lý do khác → `can_xem_lai`; (3) xét bằng chứng như bảng trên; (4) còn lại → `can_xem_lai`.
- 13 mã lý do `L01`–`L13`, loại cứng/mềm và bộ 18 ca kiểm thử bắt buộc: xem `CLASSIFICATION_RULES.md` mục 4, 5, 9.
- Thao tác người dùng trên giao diện (nhập tay, "Xác nhận đúng", sửa trường): xem `CLASSIFICATION_RULES.md` mục 8. Đặc biệt: nhập tay đủ trường từ `chua_ro` chỉ lên `can_xem_lai` + `L12`, **không bao giờ lên thẳng `chac_chan`**.

## G1.04. Phác thảo giao diện (Streamlit — sẽ code ở G8)

```
┌────────────────────────────────────────────────────────────────────┐
│ IDScanCheck — Trích xuất CCCD từ ảnh                              │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Kéo thả ảnh vào đây (jpg/jpeg/png, tối đa 5 MB/ảnh,         │  │
│  │  chọn được nhiều ảnh)                                        │  │
│  └──────────────────────────────────────────────────────────────┘  │
│  [ Bắt đầu xử lý ]                     [ Xóa tất cả và làm lại ]  │
│  Tiến độ: [████████████░░░░░░░░] 12/24 ảnh                         │
├──────────────────────┬──────────────────────┬──────────────────────┤
│  🟢 Chắc chắn        │  🟡 Cần xem lại      │  🔴 Chưa rõ          │
│       15             │        6             │        3             │
├──────────────────────┴──────────────────────┴──────────────────────┤
│  Tab: [ Chắc chắn (15) ] [ Cần xem lại (6) ] [ Chưa rõ (3) ]       │
│                                                                    │
│  Ảnh thu nhỏ  │  Bảng trường (sửa được)     │  Lý do (mã + câu)   │
│  [thumbnail] │  so_cccd  : 001090000001     │  (trống)            │
│              │  ho_ten   : Nguyễn Văn An    │                     │
│              │  ngay_sinh: 15/03/1990       │                     │
│              │  gioi_tinh: Nam              │                     │
│              │  que_quan : ...              │                     │
│              │  noi_thuong_tru: ...         │                     │
│              │  ngay_cap : ...              │                     │
│              │  [ Xác nhận đúng ]  [ Nhập tay ]                   │
├────────────────────────────────────────────────────────────────────┤
│  [ Xuất Excel ]      [ Xuất CSV ]                                  │
└────────────────────────────────────────────────────────────────────┘
```

### Mô tả từng thành phần

1. **Vùng tải ảnh:** `st.file_uploader` nhận nhiều file `jpg/jpeg/png`; giới hạn 5 MB/ảnh. File lỗi vẫn hiện trong danh sách ở tab `Chưa rõ` với lý do `L03`, không làm sập app.
2. **Nút "Bắt đầu xử lý"** + **thanh tiến độ** theo số ảnh đã xong; nút **"Xóa tất cả và làm lại"** xóa ảnh tạm, kết quả và bộ nhớ đệm.
3. **3 thẻ thống kê** xanh/vàng/đỏ luôn hiển thị đúng số lượng của 3 nhóm; **tên tab** có kèm số lượng `(n)`. Sau mỗi thao tác (sửa, xác nhận, nhập tay) phải cập nhật lại cả thẻ lẫn tên tab.
4. **Mỗi tab là một bảng / danh sách bản ghi:**
   - Ảnh thu nhỏ để người dùng đối chiếu.
   - Các trường dữ liệu sửa được; trường đang có lý do được tô vàng (viền vàng).
   - Cột lý do hiển thị mã (`L05`, `L06`, ...) và câu thông báo tiếng Việt có dấu.
5. **Nút thao tác trên từng bản ghi:**
   - `can_xem_lai`: có nút **"Xác nhận đúng"** — nếu còn lý do cứng thì giữ nguyên nhóm và hiện lý do; nếu chỉ còn lý do mềm thì bản ghi lên `chac_chan`.
   - `chua_ro`: người dùng **nhập tay** đủ trường bắt buộc → chạy lại kiểm tra, đặt `nguon = "tay"`, `nhap_tay = True`, gắn `L12` → vào `can_xem_lai` (không bao giờ lên thẳng `chac_chan`).
   - Bất kỳ nhóm nào: sửa một trường → đặt `da_xac_nhan = False`, chạy lại toàn bộ kiểm tra kể cả `L10` cho cả lô.
6. **Khu vực xuất dữ liệu:** nút **Xuất Excel** và **Xuất CSV** ở cuối trang (định dạng file chốt ở G9; CSV ghi `utf-8-sig`, cột số CCCD lưu dạng văn bản để giữ số `0` đầu).
7. **Màu sắc & thông báo:** xanh `#2E7D32`, vàng `#F9A825`, đỏ `#C62828`; mọi thông báo lỗi/hướng dẫn bằng tiếng Việt có dấu; lỗi bất ngờ được bắt và hiển thị `L13` thay vì sập trang.

## G1.05–G1.07. Bộ dữ liệu mẫu giả

> **Không dùng ảnh CCCD thật.** Toàn bộ ảnh mẫu là ảnh giả được sinh bằng `scripts/tao_anh_mau.py` (Pillow + OpenCV tạo mã QR), tên/ngày/địa chỉ/số CCCD đều là dữ liệu giả. Ảnh mẫu và `labels.csv` được phép commit theo `.gitignore`.

- **Số lượng:** 24 ảnh = 6 nhóm × 4 ảnh (đạt yêu cầu 20–30 ảnh).
- **Thư mục `data/samples/<nhóm>/`:**

| Nhóm | Số ảnh | Có QR | Đặc điểm | Mục đích |
|---|---|---|---|---|
| `ro_net` | 4 | Không | Rõ nét, chụp thẳng, nền sạch | Luồng OCR ở điều kiện lý tưởng |
| `mo` | 4 | Không | Làm mờ Gaussian (bán kính 4.5) | Kiểm tra cảnh báo ảnh mờ (`mo`) / `L04` |
| `nghieng` | 4 | Có | Xoay 8–14° (cả hai chiều) | Kiểm tra QR/tiền xử lý ảnh nghiêng |
| `co_qr` | 4 | Có | Rõ nét, chụp thẳng | Luồng QR thành công (nguồn `qr`) |
| `khong_qr` | 4 | Không | Rõ nét, nền hơi xám/tối nhẹ | Luồng OCR khi ảnh không có QR |
| `thieu_goc` | 4 | Bị cắt mất | Cắt mất góc phải trên (mất cả QR) | Ảnh thiếu góc, QR không đọc được |

- **Định dạng file:** xen kẽ `.jpg` và `.png`; kích thước chữ đủ lớn để OCR đọc được.
- **Quy ước số CCCD trong ảnh giả:** `mã tỉnh (3) + chữ số giới tính/thế kỷ (1) + 2 số cuối năm sinh (2) + 6 số ngẫu nhiên`. Chữ số thứ 4: `0` = Nam (1900–1999), `1` = Nữ (1900–1999), `2` = Nam (2000–2099), `3` = Nữ (2000–2099) — khớp quy ước đang dùng cho `L08` (vẫn cần tự kiểm chứng với nguồn chính thức khi dùng dữ liệu thật). Các ảnh trong bộ có số CCCD **không trùng nhau** để đánh giá từng ảnh độc lập; ca trùng `L10` sẽ tạo riêng khi viết pytest.
- **Chuỗi QR giả (7 phần, phân cách `|`):** `so_cccd||ho_ten|ddmmyyyy|gioi_tinh|noi_thuong_tru|ddmmyyyy`. Phần thứ 2 để trống (số CMND cũ bỏ qua); phần cuối là ngày cấp. Đây là định dạng tạm theo báo cáo, sẽ đối chiếu lại khi làm G3.05.
- **Một nửa số ảnh** có thêm dòng "Có giá trị đến" (`ngay_het_han`), nửa còn lại không có (`ngay_het_han` để trống trong nhãn).
- **`data/samples/labels.csv`** (UTF-8 có BOM để mở bằng Excel đúng tiếng Việt), các cột:

| Cột | Ý nghĩa |
|---|---|
| `ten_file` | Đường dẫn tương đối từ `data/samples/`, ví dụ `co_qr/co_qr_01.jpg` |
| `nhom` | Tên nhóm (`ro_net`, `mo`, `nghieng`, `co_qr`, `khong_qr`, `thieu_goc`) |
| `co_qr` | `1` nếu QR còn nguyên và nhìn thấy được, `0` nếu không |
| `so_cccd`, `ho_ten`, `ngay_sinh`, `gioi_tinh`, `que_quan`, `noi_thuong_tru`, `ngay_cap`, `ngay_het_han` | Đáp án đúng của thẻ giả in trên ảnh (cột trống nghĩa là không có/không in) |
| `canh_bao_anh_mong_doi` | Cảnh báo ảnh mong đợi theo `CLASSIFICATION_RULES.md` (`mo` cho nhóm `mo`; còn lại để trống) |
| `ghi_chu` | Ghi chú cách tạo ảnh (ảnh mờ, góc xoay, bị cắt góc, có/không QR) |

- **Cách tạo lại bộ ảnh:**

```powershell
.\venv\Scripts\python.exe -X utf8 scripts\tao_anh_mau.py
```

Script dùng hạt giống ngẫu nhiên cố định nên chạy lại cho cùng kết quả.
