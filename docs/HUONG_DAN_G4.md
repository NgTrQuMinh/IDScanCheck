# HƯỚNG DẪN G4 — TIỀN XỬ LÝ ẢNH (G4.01–G4.06)

- **Ngày:** 22/12/2026
- **Nhánh:** `feat/g4-tien-xu-ly-anh` cho G4.01–G4.02 (đã gộp vào `main` qua PR #8); `feat/g4-chuan-hoa-anh` cho G4.03–G4.04 (PR #9); `feat/g4-tim-goc-nan-thang` cho G4.05–G4.06.
- **Việc đã làm:** G4.01 (`do_mo()`, `danh_gia_anh()`), G4.02 (`sang_xam()`), G4.03 (`doi_kich_thuoc()`), G4.04 (`tang_tuong_phan()`), G4.05 (`tim_4_goc()`, `ve_4_goc()`), G4.06 (`nan_thang()`) trong `core/preprocess.py`.
- **Không đổi ngưỡng cũ trong `config.py`** — các hàm chỉ đọc ngưỡng từ `CAU_HINH`. Bổ sung 3 khóa cho G4.03–G4.04: `canh_dai_chuan = 1600`, `clahe_gioi_han_cat = 2.0`, `clahe_luoi = (8, 8)`; và 8 khóa cho G4.05–G4.06: `canny_nguong_thap = 50`, `canny_nguong_cao = 150`, `ti_le_dien_tich_the = 0.10`, `sai_lech_da_giac = 0.02`, `ti_le_the_toi_thieu = 1.3`, `ti_le_the_toi_da = 1.9`, `the_rong_chuan = 1000`, `the_cao_chuan = 630`.

---

## G4.01. Đánh giá chất lượng ảnh

### `do_mo(anh)`

- Nhận ảnh numpy (màu BGR, BGRA hoặc xám); ảnh màu được chuyển sang xám bằng `sang_xam()`.
- Tính **phương sai Laplacian** bằng `cv2.Laplacian(anh_xam, cv2.CV_64F).var()`; giá trị càng nhỏ ảnh càng mờ.
- Trả về `float` (số đo độ nét) hoặc `None` nếu ảnh `None`/rỗng/sai kiểu/lỗi bất ngờ (không sập, có ghi log cảnh báo).

### `danh_gia_anh(anh)`

- Trả về `list[str]` gồm các mã cảnh báo theo đúng thứ tự trong `docs/CLASSIFICATION_RULES.md`: `mo`, `qua_toi`, `qua_sang`, `qua_nho`.
- Ngưỡng đọc từ `config.CAU_HINH`:
  - `mo`: `do_mo(anh) < nguong_do_mo` (100.0)
  - `qua_toi`: độ sáng trung bình `< nguong_do_sang_toi` (40)
  - `qua_sang`: độ sáng trung bình `> nguong_do_sang_sang` (220)
  - `qua_nho`: **cạnh dài** `max(cao, rong) < canh_nho_toi_thieu` (600)
- Ảnh `None`/rỗng/sai kiểu → trả `[]` (không sập). Hàm chỉ trả cảnh báo chất lượng; việc tạo `LyDo` `L04`/xếp nhóm do G7 làm.

## G4.02. Chuyển ảnh sang thang xám

### `sang_xam(anh)`

- `None`/mảng rỗng/sai kiểu → `None` (có ghi log cảnh báo).
- Ảnh đã xám (`ndim == 2`) → giữ nguyên mảng ban đầu.
- Ảnh màu BGR 3 kênh → `cv2.cvtColor(..., cv2.COLOR_BGR2GRAY)` (kết quả 2 chiều).
- Ảnh BGRA 4 kênh → `cv2.cvtColor(..., cv2.COLOR_BGRA2GRAY)`.
- Ảnh 1 kênh dạng `(cao, rộng, 1)` → bỏ chiều kênh thừa thành `(cao, rộng)`.
- Dạng khác hoặc lỗi bất ngờ → `None`.

## G4.03. Resize về kích thước hợp lý

### `doi_kich_thuoc(anh, canh_dai=None)`

- Đưa **cạnh dài** của ảnh về đúng `canh_dai` (mặc định lấy `CAU_HINH["canh_dai_chuan"] = 1600`), giữ nguyên tỉ lệ khung hình.
- Ảnh nhỏ hơn thì phóng to, lớn hơn thì thu nhỏ; cạnh còn lại tính theo tỉ lệ và làm tròn, tối thiểu 1 điểm ảnh; cạnh dài được ép đúng bằng `canh_dai` (không lệch do làm tròn).
- Nội suy: **`cv2.INTER_AREA`** khi thu nhỏ (giữ chi tiết, ít răng cưa), **`cv2.INTER_CUBIC`** khi phóng to (mượt hơn).
- **Không sửa ảnh gốc**: luôn trả về mảng mới (nếu đã đúng kích thước thì trả `anh.copy()`).
- `None`/không phải numpy/rỗng/không đủ 2 chiều/canh_dai sai (0, âm, bool, số lẻ, chuỗi) → `None` (có log cảnh báo).

## G4.04. Tăng tương phản (CLAHE)

### `tang_tuong_phan(anh, gioi_han_cat=None, luoi=None)`

- Luôn chạy trên ảnh xám qua `sang_xam(anh)` trước (ảnh màu tự chuyển xám); trả **ảnh xám mới** hoặc `None` nếu ảnh lỗi/tham số sai.
- Dùng `cv2.createCLAHE(clipLimit=..., tileGridSize=...).apply(anh_xam)`.
- Mặc định lấy `CAU_HINH["clahe_gioi_han_cat"] = 2.0` và `CAU_HINH["clahe_luoi"] = (8, 8)`; có thể truyền tham số riêng khi gọi.
- Giải thích 2 tham số bằng ngôn ngữ đơn giản:
  - **`clipLimit`** (`gioi_han_cat`): mức kéo tương phản tối đa cho mỗi ô. Số lớn → tương phản mạnh, chữ đậm hơn nhưng dễ **nổi hạt/nhiễu**; số nhỏ → nhẹ nhàng, an toàn. Gợi ý thử: `1.5` (nhẹ), `2.0` (vừa, mặc định), `3.0` (mạnh).
  - **`tileGridSize`** (`luoi`): chia ảnh thành lưới `(số cột, số dòng)` để cân bằng sáng theo từng vùng nhỏ. Lưới mịn hơn `(4, 4)` → theo chi tiết tốt hơn nhưng dễ không đều; lưới thô hơn `(16, 16)` → mượt hơn. Gợi ý thử: `(8, 8)` (mặc định).
- `None`/rỗng/sai kiểu/`gioi_han_cat <= 0`/`luoi` không phải 2 số dương → `None` (có log cảnh báo).

## G4.05. Tìm 4 góc của thẻ

### `tim_4_goc(anh)`

- Mục đích: tìm khung hình chữ nhật của thẻ CCCD trong ảnh và trả về 4 góc đã sắp xếp theo thứ tự **trên-trái, trên-phải, dưới-phải, dưới-trái** (mảng numpy shape `(4, 2)`, kiểu `float32`), hoặc `None` nếu không tìm thấy.
- Các bước xử lý (đúng như trong code, chú thích từng dòng):
  1. Chuyển ảnh sang xám bằng `sang_xam(anh)`.
  2. Làm mờ nhẹ bằng `cv2.GaussianBlur(xám, (5, 5), 0)` để giảm nhiễu.
  3. Dò cạnh bằng `cv2.Canny` với 2 ngưỡng `canny_nguong_thap = 50`, `canny_nguong_cao = 150`.
  4. Lấy các đường bao ngoài cùng bằng `cv2.findContours(..., cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)`.
  5. Sắp xếp đường bao theo diện tích giảm dần; bỏ đường bao có diện tích `< ti_le_dien_tich_the × diện tích ảnh` (mặc định 10%).
  6. Xấp xỉ đường bao thành đa giác ít đỉnh bằng `cv2.approxPolyDP(đường_bao, sai_lech_da_giac × chu_vi, True)` (epsilon = 2% chu vi).
  7. Chỉ nhận đa giác có **đúng 4 đỉnh** và **là tứ giác lồi** (`cv2.isContourConvex`).
  8. **Lọc theo tỉ lệ hình dạng thẻ:** thẻ CCCD chuẩn có tỉ lệ cạnh dài / cạnh ngắn ≈ 85,6 / 54 ≈ 1,585. Khung nào có tỉ lệ ngoài khoảng `[ti_le_the_toi_thieu, ti_le_the_toi_da] = [1.3, 1.9]` thì **bỏ và xét khung tiếp theo** (tránh nhận nhầm mặt bàn, tờ giấy...).
  9. Đạt điều kiện thì trả về 4 góc.
- Hàm phụ trợ:
  - `_sap_xep_4_diem(cac_diem)`: tổng `x + y` nhỏ nhất → trên-trái, lớn nhất → dưới-phải; hiệu `y - x` nhỏ nhất → trên-phải, lớn nhất → dưới-trái.
  - `_kich_thuoc_khung(cac_diem)`: chiều rộng thực = trung bình 2 cạnh ngang (trên, dưới); chiều cao thực = trung bình 2 cạnh dọc (phải, trái).
  - `_ti_le_khung(cac_diem)`: `max(rộng, cao) / min(rộng, cao)`; cạnh ngắn `<= 0` → `None`.
- Ảnh `None`/không phải numpy/rỗng/không đủ 2 chiều/lỗi bất ngờ → `None` (không sập, có ghi log cảnh báo).

> **Quy tắc cho bước ghép sau (G4.09):** khi `tim_4_goc(anh)` trả `None` thì **giữ nguyên ảnh gốc để đi tiếp, không coi là lỗi**. Ảnh tối/chói/thiếu góc vẫn được xử lý và có cảnh báo chất lượng ở nơi khác (G4.01–G4.02, G7).

### `ve_4_goc(anh, cac_goc)`

- Vẽ đường viền xanh nối 4 góc, chấm tròn đỏ tại mỗi góc và số thứ tự `0–3` (0 = trên-trái) lên **bản sao** ảnh để kiểm tra bằng mắt.
- Trả về ảnh mới (không sửa ảnh gốc); ảnh xám/BGRA được đổi sang BGR để vẽ; đầu vào lỗi/`cac_goc is None` → `None`.
- Khối `__main__` lưu ảnh vẽ góc vào `output/goc/` (không commit).

## G4.06. Nắn thẳng thẻ (perspective transform)

### `nan_thang(anh, cac_goc)`

- Mục đích: nắn phẳng thẻ theo 4 góc về khung chữ nhật chuẩn `the_rong_chuan × the_cao_chuan = 1000 × 630` (tỉ lệ 85,6 × 54 mm).
- Kiểm tra đầu vào: ảnh hợp lệ, `cac_goc` không `None`, đủ 4 điểm (8 số), diện tích khung `> 0`; nếu không → `None` (có log cảnh báo).
- Chuẩn hóa thứ tự 4 góc bằng `_sap_xep_4_diem` (kể cả khi truyền vào sai thứ tự).
- **Thẻ chụp dọc:** tính chiều rộng thực và chiều cao thực từ 4 góc (`_kich_thuoc_khung`). Nếu **chiều cao > chiều rộng** thì nắn sang khung dọc `630 × 1000` rồi xoay kết quả **90° theo chiều kim đồng hồ** bằng `cv2.rotate(..., cv2.ROTATE_90_CLOCKWISE)` để về khung ngang `1000 × 630`, tránh kéo méo thẻ. Nếu ảnh thật chụp ngược chiều thì đổi sang `ROTATE_90_COUNTERCLOCKWISE`.
- Biến đổi: `cv2.getPerspectiveTransform(4_góc, 4_điểm_đích)` → `cv2.warpPerspective(anh, ma_trận, (rộng, cao), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)`.
- **Không sửa ảnh gốc**: luôn trả ảnh mới (giữ màu nếu ảnh màu, xám nếu ảnh xám); lỗi bất ngờ → `None`.

---

## Cách chạy thử

```powershell
.\venv\Scripts\python.exe -X utf8 core\preprocess.py
```

**Kết quả mong đợi:**

```text
Kiểm tra sang_xam:
  - Ảnh màu BGR (730, 1100, 3) -> xám (730, 1100) (mong đợi 2 chiều)
  - Ảnh đã xám giữ nguyên, kích thước = (730, 1100)
  - Ảnh None -> None (mong đợi None)

Kiểm tra do_mo và danh_gia_anh trên vài ảnh mẫu:
  - ro_net/ro_net_01.jpg (ảnh rõ): độ nét=1459.75, độ sáng=191.31, cảnh báo=[]
  - mo/mo_01.jpg (mờ nhẹ): độ nét=12.61, độ sáng=191.33, cảnh báo=['mo']
  - mo/mo_03.jpg (mờ nặng): độ nét=0.62, độ sáng=191.21, cảnh báo=['mo']
  - toi/toi_01.jpg (bị làm tối): độ nét=40.21, độ sáng=30.26, cảnh báo=['mo', 'qua_toi']
  - choi/choi_01.jpg (bị chói sáng): độ nét=1376.92, độ sáng=222.80, cảnh báo=['qua_sang']
  - loi/anh_qua_nho.jpg (ảnh nhỏ 400x265): độ nét=2109.81, độ sáng=191.33, cảnh báo=['qua_nho']
  - Ảnh None: do_mo=None, danh_gia_anh=[]

Kiểm tra doi_kich_thuoc (canh_dai chuẩn lấy từ config):
  - ro_net/ro_net_01.jpg: (730, 1100) -> (1062, 1600) (chuẩn), (398, 600) (canh_dai=600); ảnh gốc vẫn (730, 1100)
  - nghieng/nghieng_01.jpg: (876, 1192) -> (1176, 1600) (chuẩn), (441, 600) (canh_dai=600); ảnh gốc vẫn (876, 1192)
  - loi/anh_qua_nho.jpg: (265, 400) -> (1060, 1600) (chuẩn), (398, 600) (canh_dai=600); ảnh gốc vẫn (265, 400)
  - Ảnh None -> None (mong đợi None)
  - canh_dai=0 -> None (mong đợi None)

Kiểm tra tang_tuong_phan và lưu ảnh trước/sau vào output/clahe/:
  - toi/toi_01.jpg (ảnh tối): std trước=5.27 -> sau=11.35; lưu toi_01_truoc.png, toi_01_sau.png
  - choi/choi_01.jpg (ảnh chói): std trước=37.89 -> sau=42.74; lưu choi_01_truoc.png, choi_01_sau.png
  - mo/mo_01.jpg (ảnh mờ): std trước=26.46 -> sau=32.75; lưu mo_01_truoc.png, mo_01_sau.png
  - Đã lưu ảnh minh họa trong: D:\LAPTRINHs\Tools\IDScanCheck\output\clahe
  - Ảnh None -> None (mong đợi None)
  - luoi=(0, 8) -> None (mong đợi None)

Kiểm tra tim_4_goc và lưu ảnh vẽ góc vào output/goc/:
  - ro_net/ro_net_01.jpg (ảnh rõ, thẳng): 4 góc = (56,63), (1037,56), (1044,667), (63,674)
  - nghieng/nghieng_01.jpg (ảnh nghiêng 8 độ): 4 góc = (73,198), (1045,72), (1119,678), (148,805)
  - nghieng/nghieng_04.png (ảnh nghiêng -14 độ): 4 góc = (216,75), (1171,308), (1028,901), (71,666)
  - choi/choi_01.jpg (ảnh chói (dự kiến không thấy)): không tìm thấy 4 góc
  - thieu_goc/thieu_goc_01.jpg (ảnh thiếu góc (dự kiến không thấy)): không tìm thấy 4 góc
  - Đã lưu ảnh vẽ góc trong: ...\output\goc
  - Ảnh None -> None (mong đợi None)

Tỉ lệ tìm thấy 4 góc theo nhóm ảnh mẫu:
Nhóm           Tìm thấy   Tổng
ro_net                4      4
mo                    2      4
nghieng               4      4
choi                  0      4
co_qr                 4      4
khong_qr              4      4
thieu_goc             0      4
toi                   0      2

Kiểm tra nan_thang và lưu ảnh nắn vào output/nan_thang/:
  - ro_net/ro_net_01.jpg (ảnh rõ, thẳng): (730, 1100) -> (630, 1000); lưu ro_net_01_nan_thang.png
  - nghieng/nghieng_01.jpg (ảnh nghiêng 8 độ): (876, 1192) -> (630, 1000); lưu nghieng_01_nan_thang.png
  - nghieng/nghieng_02.png (ảnh nghiêng -10 độ): (910, 1212) -> (630, 1000); lưu nghieng_02_nan_thang.png
  - nghieng/nghieng_03.jpg (ảnh nghiêng 12 độ): (944, 1228) -> (630, 1000); lưu nghieng_03_nan_thang.png
  - nghieng/nghieng_04.png (ảnh nghiêng -14 độ): (976, 1244) -> (630, 1000); lưu nghieng_04_nan_thang.png
  - Thẻ chụp dọc (xoay 90 độ trong bộ nhớ): (1100, 730) -> (630, 1000); lưu the_chup_doc_nan_thang.png, the_chup_doc_goc.png
  - Đã lưu ảnh nắn thẳng trong: ...\output\nan_thang
  - Ảnh None -> None (mong đợi None)
  - 4 góc None -> None (mong đợi None)

Ngưỡng hiện tại trong config.py (CAU_HINH):
  nguong_do_mo=100.0, nguong_do_sang_toi=40, nguong_do_sang_sang=220, canh_nho_toi_thieu=600
  canh_dai_chuan=1600, clahe_gioi_han_cat=2.0, clahe_luoi=(8, 8)
  canny_nguong_thap=50, canny_nguong_cao=150, ti_le_dien_tich_the=0.1, sai_lech_da_giac=0.02
  ti_le_the_toi_thieu=1.3, ti_le_the_toi_da=1.9, the_rong_chuan=1000, the_cao_chuan=630

Bảng số đo theo nhóm ảnh mẫu:
Nhóm         Số ảnh    Nét min    Nét max   Sáng min   Sáng max
ro_net            4    1459.75    1564.40     191.10     191.32
mo                4       0.51      12.61     190.90     191.33
nghieng           4    1433.32    1605.78     176.53     180.55
choi              4    1361.42    1469.12     222.67     222.86
co_qr             4    3046.66    3229.03     188.49     189.03
khong_qr          4    1467.28    1647.94     184.53     184.84
thieu_goc         4    1991.36    2148.05     190.97     191.28
toi               2      40.21      41.35      30.24      30.26
```

### Xem kết quả CLAHE bằng mắt (G4.04)

- Ảnh trước/sau được lưu vào `output/clahe/` (thư mục `output/` đã nằm trong `.gitignore`, **không commit**):
  `toi_01_truoc.png` / `toi_01_sau.png`, `choi_01_truoc.png` / `choi_01_sau.png`, `mo_01_truoc.png` / `mo_01_sau.png`.
- Mở cặp ảnh `_truoc` và `_sau` để xem chữ có rõ hơn không.
- Quan sát với bộ mẫu (22/12/2026): ảnh tối std 5.27 → 11.35 (tăng tương phản rõ), ảnh chói 37.89 → 42.74, ảnh mờ 26.46 → 32.75.
- Nếu ảnh tối bị **nổi hạt**, giảm `clahe_gioi_han_cat` trong `config.py` xuống khoảng `1.5`; nếu vẫn nhạt, tăng lên `3.0`.

### Xem kết quả tìm 4 góc và nắn thẳng bằng mắt (G4.05–G4.06)

- Ảnh vẽ 4 góc lưu vào `output/goc/` (không commit): `ro_net_01_goc.png`, `nghieng_01_goc.png`, `nghieng_04_goc.png`, `the_chup_doc_goc.png` — mỗi ảnh có đường viền xanh, 4 chấm đỏ và số thứ tự `0–3` (0 = trên-trái).
- Ảnh thẻ sau khi nắn lưu vào `output/nan_thang/` (không commit): `ro_net_01_nan_thang.png`, `nghieng_01_nan_thang.png`, `nghieng_02_nan_thang.png`, `nghieng_03_nan_thang.png`, `nghieng_04_nan_thang.png`, `the_chup_doc_nan_thang.png`.
- Đã kiểm tra bằng mắt với bộ mẫu (22/12/2026): cả 4 chấm đỏ nằm đúng 4 góc thẻ (kể cả ảnh nghiêng ±8°/±12°/±14° và ảnh thẻ xoay dọc); thẻ sau khi nắn thẳng, không méo, đúng kích thước `1000 × 630`; ảnh thẻ chụp dọc sau khi xoay 90° khớp với ảnh thẻ ngang.
- **Quan sát tỉ lệ tìm thấy 4 góc:** `ro_net`, `nghieng`, `co_qr`, `khong_qr` đạt 4/4; `mo` 2/4 (2 ảnh mờ nhẹ OK, 2 ảnh mờ nặng → `None`); `choi` 0/4 (vệt chói trắng cắt đứt viền thẻ nên Canny không tạo đường bao kín); `toi` 0/2 (quá tối, ngưỡng Canny 50/150 không thấy cạnh); `thieu_goc` 0/4 (thẻ bị cắt mất góc → `None`, đúng mong đợi). Các ca `None` đều là ảnh đã có cảnh báo chất lượng hoặc thiếu góc nên bước ghép G4.09 giữ nguyên ảnh gốc đi tiếp.
- **Khi nào chỉnh ngưỡng:** nếu ảnh chụp thật bị tối/chói mà không tìm thấy 4 góc, thử giảm `canny_nguong_thap`/`canny_nguong_cao` (ví dụ `20/60`); nếu ảnh chụp thẻ bị lệch góc nhiều (tỉ lệ khung khác 1,585), nới `ti_le_the_toi_da` (ví dụ `2.0`) hoặc `ti_le_the_toi_thieu` (ví dụ `1.2`). Nếu lọc nhầm mặt bàn/tờ giấy thì thu hẹp khoảng tỉ lệ quanh `1.585` (ví dụ `1.4–1.8`).

### Ghi chú quan sát ngưỡng (chưa sửa `config.py`)

- `mo`: độ nét 0.51–12.61, đều nhỏ hơn ngưỡng 100 rất xa; nhóm nét (`ro_net`, `nghieng`, `choi`, `co_qr`, `khong_qr`, `thieu_goc`) đều > 1360 → ngưỡng 100 phân tách tốt với bộ mẫu.
- `choi`: độ sáng 222.67–222.86, trên ngưỡng 220 khá sát (chỉ hơn ~2.7–2.9); ảnh thường 176–191.
- `toi`: độ sáng 30.24–30.26 < 40 → có `qua_toi`; đồng thời độ nét 40.21–41.35 < 100 nên cũng bị cảnh báo `mo` (cảnh báo `['mo', 'qua_toi']`). Nếu bạn muốn ảnh tối không bị báo mờ kèm thì cần cân nhắc ngưỡng `nguong_do_mo` (mình không tự sửa).
- `qua_nho`: ảnh mẫu `loi/anh_qua_nho.jpg` 400×265 có cạnh dài 400 < 600 → `qua_nho`.

## Kiểm tra thêm (script tạm, không lưu trong dự án — tất cả đạt)

- `sang_xam`: `None`, mảng rỗng, sai kiểu, 2 kênh, 4 chiều → `None`; ảnh xám giữ nguyên cùng đối tượng mảng; BGR/BGRA/1 kênh → đúng shape 2 chiều.
- `do_mo`: `None`/rỗng/sai kiểu → `None`; ảnh đặc màu → `0.0`; ảnh màu và ảnh xám cùng nội dung cho cùng số đo.
- `danh_gia_anh`: `None`/rỗng/sai kiểu → `[]`; các ca biên: cạnh dài đúng 600 → không `qua_nho`; bàn cờ tối/sáng chỉ báo `qua_toi`/`qua_sang`; ảnh đen/trắng đặc báo `['mo', 'qua_toi']` / `['mo', 'qua_sang']`; ảnh nhỏ đen báo `['mo', 'qua_toi', 'qua_nho']` đúng thứ tự; ảnh làm mờ Gaussian có `mo`.
- `doi_kich_thuoc`: `None`/chuỗi/mảng rỗng/1 chiều/`canh_dai` 0, âm, `True`, `1.5`, `"1600"` → `None`; ảnh ngang 200×100 → 400×200, ảnh dọc 100×200 → 200×400; ảnh lớn 2000×1000 thu nhỏ còn 500×250 (giữ tỉ lệ); ảnh đúng 1600 trả mảng mới (`is not`) cùng nội dung; ảnh gốc không đổi (so `np.array_equal`); mặc định lấy từ `CAU_HINH`.
- `tang_tuong_phan`: `None`/rỗng/sai kiểu/`gioi_han_cat` 0, âm, `True`, `"2"`/`luoi` `(0,8)`, `(8,)`, `(8,8,8)`, `"sai"`, `8` → `None`; ảnh màu ra ảnh xám 2 chiều `uint8`, ảnh gốc không đổi; ảnh tương phản thấp có std sau ≥ trước; tham số tùy chọn `1.5`, `(4,4)` chạy được; đổi tạm `CAU_HINH` thấy mặc định thay đổi theo rồi trả lại.
- `tim_4_goc`: `None`/chuỗi/mảng rỗng/1 chiều → `None`; ảnh tổng hợp có thẻ ngang tỉ lệ 1,585 → tìm đúng 4 góc theo thứ tự trên-trái, trên-phải, dưới-phải, dưới-trái; hình vuông (tỉ lệ 1,0) và hình chữ nhật quá dài (tỉ lệ 3,0) → `None`; ảnh có khung vuông lớn không đạt tỉ lệ + thẻ nhỏ đạt tỉ lệ → bỏ khung vuông, lấy đúng thẻ; thẻ nghiêng → tìm đúng; đổi tạm `CAU_HINH` thu hẹp khoảng tỉ lệ thì khung bị lọc (rồi trả lại).
- `nan_thang`: `None`/chuỗi/4 góc `None`/thiếu góc/4 góc trùng nhau → `None`; ảnh thẻ ngang → `(630, 1000, 3)`; ảnh gốc không đổi (`np.array_equal`); truyền 4 góc sai thứ tự vẫn ra cùng kết quả; thẻ chụp dọc (xoay 90° trong bộ nhớ) → `(630, 1000, 3)` và khớp ảnh ngang sau khi nắn (lệch trung bình 6.57 mức xám do nội suy); ảnh xám → `(630, 1000)`.
- `ve_4_goc`: `None`/thiếu góc → `None`; trả bản sao cùng kích thước, ảnh gốc không đổi; ảnh xám vẫn vẽ được (đổi sang BGR 3 kênh).

## Kiểm tra tổng hợp

```powershell
.\venv\Scripts\python.exe -m compileall -q config.py core app main.py scripts tests
```

Không có thông báo lỗi nghĩa là toàn bộ file Python biên dịch được (mã thoát 0).
