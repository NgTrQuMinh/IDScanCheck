# ĐẶC TẢ KIỂM TRA VÀ PHÂN LOẠI 3 NHÓM (BẢN DÀNH CHO AI ĐỌC)

- **Cập nhật:** 21/12/2026 — chốt 3 cờ cấu hình, bổ sung trường `BanGhi`, giới hạn đầu vào bản đầu, làm rõ `L02`/`L05`/`L09` và chuẩn hóa giới tính.
- **Phạm vi bản đầu:** chỉ CCCD; ảnh `jpg/jpeg/png`; tối đa **5 MB/ảnh**.
- **Thứ tự ưu tiên:** tài liệu này là nguồn chuẩn số 1 cho nghiệp vụ kiểm tra/phân loại. Nếu Excel lộ trình hoặc báo cáo phân tích ghi khác thì làm theo tài liệu này.

## 0. Hướng dẫn dành cho AI
- Đây là đặc tả bắt buộc. Khi viết code, làm đúng từng quy tắc: không thêm quy tắc, không bỏ quy tắc.
- 3 cờ trong `CAU_HINH` (mục 3) **đã chốt**. Không tự đổi giá trị của chúng khi chưa hỏi người dùng.
- Mọi tên biến, tên hàm, mã lý do dùng đúng như trong tài liệu này (tiếng Việt không dấu).
- Mỗi lần chỉ làm đúng phần người dùng yêu cầu. Code kèm chú thích từng dòng bằng tiếng Việt, giải thích cho người mới.

## 1. Nguyên tắc
1. **Mặc định nghi ngờ:** chỉ xếp `chac_chan` khi có bằng chứng rõ ràng (mục 5). Thiếu bằng chứng thì xếp `can_xem_lai`.
2. **Không bao giờ sập:** mọi lỗi bất ngờ phải được bắt lại và trả về bản ghi `chua_ro` kèm mã `L13`.
3. **Không đoán dữ liệu:** trường không đọc được thì để `None`, không tự điền.
4. **Ưu tiên QR:** khi QR đọc được thì dữ liệu từ QR là giá trị chính thức.

## 2. Tên biến thống nhất

### 2.1. Bản ghi `BanGhi`

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `ten_file` | str | Tên file ảnh gốc |
| `so_cccd` | str hoặc None | Chuỗi, không dùng số nguyên (tránh mất số 0 đầu) |
| `ho_ten` | str hoặc None | |
| `ngay_sinh` | str hoặc None | Định dạng `dd/mm/yyyy` |
| `gioi_tinh` | str hoặc None | `Nam` hoặc `Nữ` |
| `que_quan`, `noi_thuong_tru` | str hoặc None | |
| `ngay_cap`, `ngay_het_han` | str hoặc None | Định dạng `dd/mm/yyyy`, không bắt buộc |
| `nguon` | str | `qr`, `ocr`, `ai`, `tay` (nhập tay) |
| `do_tin_cay` | float hoặc None | 0 đến 1; chỉ có khi `nguon` là `ocr` hoặc `ai` |
| `do_tin_cay_truong` | dict[str, float] hoặc None | Độ tin cậy OCR theo từng trường (khóa là tên trường, ví dụ `{"so_cccd": 0.91}`); `None` khi không có (QR, nhập tay). Dùng để sinh `L05` theo từng trường |
| `truong_khac_qr_ocr` | list[str] | Danh sách trường QR và OCR khác nhau sau khi chuẩn hóa (chỉ có khi bật `bat_doi_chieu_qr_ocr`); dùng cho `L09` |
| `canh_bao_anh` | list[str] | Kết quả đánh giá ảnh: `mo`, `qua_toi`, `qua_sang`, `qua_nho` |
| `nhap_tay` | bool | `True` nếu có trường do người dùng nhập tay |
| `da_xac_nhan` | bool | `True` sau khi người dùng bấm "Xác nhận đúng" |
| `trang_thai` | str | `chac_chan`, `can_xem_lai`, `chua_ro` |
| `ly_do` | list[LyDo] | Danh sách lý do nghi ngờ (mục 2.2) |

### 2.2. Một phần tử `LyDo`
```python
# Mỗi lý do là một dictionary có 3 khóa
{
  "ma": "L06",                          # mã lý do chuẩn (mục 4)
  "truong": "so_cccd",                  # trường liên quan, None nếu lý do chung của cả bản ghi
  "thong_bao": "Số CCCD chỉ có 11 chữ số"  # câu tiếng Việt ngắn hiển thị cho người dùng
}
```
Giao diện dùng `truong` để tô vàng đúng ô nghi ngờ.

### 2.3. Ba nhóm

| Giá trị `trang_thai` | Màu | Tên hiển thị | Ý nghĩa |
|---|---|---|---|
| `chac_chan` | Xanh | Chắc chắn | Có bằng chứng rõ ràng, không còn lý do nghi ngờ |
| `can_xem_lai` | Vàng | Cần xem lại | Có dữ liệu nhưng còn điểm nghi ngờ |
| `chua_ro` | Đỏ | Chưa rõ | Thiếu dữ liệu bắt buộc hoặc không xử lý được |

## 3. Cấu hình mặc định (đặt trong `config.py`)
```python
CAU_HINH = {
    "truong_bat_buoc": ["so_cccd", "ho_ten", "ngay_sinh"],  # thiếu trường nào trong đây là chua_ro
    "nguong_tin_cay_ocr": 0.8,       # dưới ngưỡng này thì L05
    "nguong_do_mo": 100.0,           # phương sai Laplacian dưới mức này là ảnh mờ (ước lượng, chỉnh theo ảnh mẫu)
    "nguong_do_sang_toi": 40,        # độ sáng trung bình dưới mức này là quá tối (ước lượng)
    "nguong_do_sang_sang": 220,      # độ sáng trung bình trên mức này là quá sáng (ước lượng)
    "canh_nho_toi_thieu": 600,       # cạnh dài của ảnh nhỏ hơn mức này (điểm ảnh) là quá nhỏ (ước lượng)
    "tuoi_toi_thieu": 0,             # tuổi nhỏ nhất chấp nhận được
    "tuoi_toi_da": 120,              # tuổi lớn nhất chấp nhận được
    "bat_L04_cho_qr": True,          # ĐÃ CHỐT: ảnh mờ/tối vẫn cảnh báo dù QR đọc được (thận trọng)
    "bat_L08": True,                 # ĐÃ CHỐT: bật đối chiếu số CCCD với giới tính/năm sinh (cần tự kiểm chứng quy ước chính thức)
    "bat_doi_chieu_qr_ocr": False,   # ĐÃ CHỐT: False để không chạy OCR khi QR đã thành công (tiết kiệm thời gian)
}
```

### 3.1. Giới hạn đầu vào bản đầu
- Chỉ nhận **CCCD**; định dạng ảnh `jpg`, `jpeg`, `png`; dung lượng tối đa **5 MB/ảnh**.
- File sai định dạng, quá 5 MB hoặc không giải mã được thành ảnh → `chua_ro` + `L03`, không làm sập chương trình.
- PDF nhiều trang, chụp camera, hộ chiếu, giấy phép lái xe: ngoài phạm vi bản đầu (để G13).

## 4. Bảng mã lý do chuẩn

Cột "Loại": **cứng** = bắt buộc sửa dữ liệu mới hết lý do; **mềm** = người dùng có thể xác nhận bỏ qua sau khi xem ảnh.

| Mã | Điều kiện chính xác | `truong` | Nhóm đích | Loại | Áp dụng khi `nguon` | `thong_bao` mẫu |
|---|---|---|---|---|---|---|
| `L01` | Có ít nhất 1 trường trong `truong_bat_buoc` là `None` hoặc chuỗi rỗng sau khi chuẩn hóa. Một lý do cho mỗi trường thiếu | trường thiếu | `chua_ro` | cứng | mọi nguồn | "Thiếu {tên trường}" |
| `L02` | Không có QR đọc được và thuộc một trong các trường hợp: OCR không trả ra dòng chữ nào; OCR có chữ nhưng không tách được trường CCCD nào; không tìm thấy giấy tờ trong ảnh | `None` | `chua_ro` | cứng | mọi nguồn | "Không đọc được giấy tờ trong ảnh" |
| `L03` | File không giải mã được thành ảnh, hoặc sai loại file cho phép (`jpg/jpeg/png`), hoặc lớn hơn 5 MB | `None` | `chua_ro` | cứng | mọi nguồn | "File hỏng, sai định dạng hoặc quá 5 MB" |
| `L04` | `canh_bao_anh` không rỗng (mờ, quá tối, quá sáng, quá nhỏ). Bỏ qua khi `nguon == "qr"` và `bat_L04_cho_qr == False` | `None` | `can_xem_lai` | mềm | `ocr`, `ai` (và `qr` khi `bat_L04_cho_qr == True`) | "Ảnh hơi mờ, nên kiểm tra kỹ" |
| `L05` | Với mỗi trường bắt buộc lấy từ OCR: lấy độ tin cậy của trường là `do_tin_cay_truong[trường]` nếu có, ngược lại dùng `do_tin_cay`. Nếu độ tin cậy này nhỏ hơn `nguong_tin_cay_ocr`, hoặc cả hai đều là `None`, thì sinh một lý do cho trường đó | trường liên quan | `can_xem_lai` | mềm | `ocr`, `ai` | "Dòng '{tên trường}' đọc chưa chắc chắn" |
| `L06` | `so_cccd` có giá trị nhưng không khớp `^\d{12}$` | `so_cccd` | `can_xem_lai` | cứng | mọi nguồn | "Số CCCD chỉ có {n} chữ số" hoặc "Số CCCD có ký tự lạ" |
| `L07` | `ngay_sinh` có giá trị nhưng: không đúng `dd/mm/yyyy`, hoặc ngày không tồn tại, hoặc ở tương lai, hoặc tuổi ngoài khoảng `tuoi_toi_thieu` đến `tuoi_toi_da` | `ngay_sinh` | `can_xem_lai` | cứng | mọi nguồn | "Ngày sinh không hợp lệ" |
| `L08` | Chỉ chạy khi `bat_L08 == True` và đã qua L06, L07 và có `gioi_tinh`. Chữ số thứ 4 của số CCCD không khớp `gioi_tinh` và thế kỷ sinh, hoặc chữ số thứ 5 và 6 không khớp 2 số cuối năm sinh | `so_cccd` | `can_xem_lai` | mềm | mọi nguồn | "Số CCCD không khớp giới tính hoặc năm sinh" |
| `L09` | Chỉ chạy khi `bat_doi_chieu_qr_ocr == True` và có cả kết quả QR lẫn OCR. Mỗi trường trong `truong_khac_qr_ocr` (khác nhau sau khi chuẩn hóa) là một lý do. Giá trị giữ lại là của QR | trường khác nhau | `can_xem_lai` | mềm | `qr` + `ocr` | "QR và OCR khác nhau ở {tên trường}" |
| `L10` | Cùng một `so_cccd` hợp lệ xuất hiện ở từ 2 bản ghi trở lên trong cùng một lô. Gắn cho tất cả bản ghi trùng | `so_cccd` | `can_xem_lai` | mềm | mọi nguồn | "Trùng số CCCD với ảnh {ten_file}" |
| `L11` | `ho_ten` có chữ số hoặc ký tự không phải chữ cái, khoảng trắng, dấu gạch ngang, dấu chấm | `ho_ten` | `can_xem_lai` | mềm | mọi nguồn | "Họ tên có ký tự lạ" |
| `L12` | `nhap_tay == True` và `da_xac_nhan == False` | `None` | `can_xem_lai` | mềm | `tay` | "Dữ liệu nhập tay, cần xác nhận" |
| `L13` | Có ngoại lệ (exception) không lường trước trong quá trình xử lý | `None` | `chua_ro` | cứng | mọi nguồn | "Lỗi xử lý ảnh, hãy thử lại hoặc nhập tay" |

Ghi chú:
- Giá trị "có giá trị" nghĩa là khác `None` và khác chuỗi rỗng sau khi `strip()`.
- **Thiếu** (L01) và **có nhưng sai** (L06, L07) là hai trường hợp khác nhau. Ví dụ `so_cccd = "12345678901"` (11 số) là L06, không phải L01.
- Với cấu hình mặc định `bat_L04_cho_qr = True`: ảnh QR mờ/tối vẫn sinh `L04` → `can_xem_lai`. Chỉ bỏ qua `L04` cho QR khi cờ này được đặt `False`.
- `bat_L08 = True` nhưng quy ước số CCCD vẫn phải tự kiểm chứng với nguồn chính thức trước khi dùng dữ liệu thật; nếu chưa chắc, tắt cờ này trong cấu hình khi làm việc với dữ liệu thật.

## 5. Quy tắc xếp nhóm (theo thứ tự ưu tiên, dừng ở quy tắc đầu tiên đúng)

1. Có bất kỳ lý do mã `L01`, `L02`, `L03` hoặc `L13` thì `chua_ro`.
2. Còn bất kỳ lý do nào khác thì `can_xem_lai`.
3. Không còn lý do nào, xét bằng chứng:
   - `nguon == "qr"` thì `chac_chan`.
   - `nguon` là `ocr` hoặc `ai` và `do_tin_cay >= nguong_tin_cay_ocr` thì `chac_chan`.
   - `da_xac_nhan == True` thì `chac_chan`.
4. Còn lại (thiếu bằng chứng) thì `can_xem_lai`.

```python
def phan_loai(ban_ghi, cau_hinh):
    # Lấy tập hợp các mã lý do hiện có của bản ghi
    cac_ma = {ly_do["ma"] for ly_do in ban_ghi.ly_do}

    # Quy tắc 1: có lý do nặng (thiếu dữ liệu hoặc xử lý hỏng) thì chưa rõ
    if cac_ma & {"L01", "L02", "L03", "L13"}:
        return "chua_ro"

    # Quy tắc 2: còn bất kỳ lý do nào khác thì cần xem lại
    if ban_ghi.ly_do:
        return "can_xem_lai"

    # Quy tắc 3a: dữ liệu từ QR và không còn lý do nào thì chắc chắn
    if ban_ghi.nguon == "qr":
        return "chac_chan"

    # Quy tắc 3b: OCR hoặc AI có độ tin cậy đạt ngưỡng thì chắc chắn
    if ban_ghi.nguon in ("ocr", "ai") and ban_ghi.do_tin_cay is not None \
            and ban_ghi.do_tin_cay >= cau_hinh["nguong_tin_cay_ocr"]:
        return "chac_chan"

    # Quy tắc 3c: người dùng đã xác nhận và không còn lý do nào thì chắc chắn
    if ban_ghi.da_xac_nhan:
        return "chac_chan"

    # Quy tắc 4: thiếu bằng chứng thì mặc định nghi ngờ
    return "can_xem_lai"
```

## 6. Quy trình xử lý một lô ảnh (thứ tự bắt buộc)

Với mỗi ảnh (bọc toàn bộ trong `try/except`, lỗi thì tạo bản ghi rỗng có `L13`):
1. Đọc ảnh. Không giải mã được, sai loại file hoặc quá 5 MB thì `L03`, dừng.
2. Đánh giá ảnh, ghi `canh_bao_anh`.
3. Thử đọc QR. Thành công thì `nguon = "qr"`, tách trường. Nếu `bat_doi_chieu_qr_ocr == True` thì vẫn chạy OCR để đối chiếu và ghi `truong_khac_qr_ocr` (dữ liệu chính thức vẫn là của QR), sau đó sang bước 6.
4. QR thất bại thì tiền xử lý, OCR. Không có dòng chữ nào, hoặc có chữ nhưng không tách được trường CCCD nào thì `L02`, dừng.
5. Tách trường từ OCR, `nguon = "ocr"`, ghi `do_tin_cay` và `do_tin_cay_truong`. (Nếu bật AI thì `nguon = "ai"`.)
6. Chuẩn hóa dữ liệu (mục 7).
7. Chạy các kiểm tra theo bảng mục 4: `L01`, `L06`, `L07`, `L08` (nếu bật), `L11`, `L05`, `L04`, và `L09` nếu bật.
8. Xếp nhóm tạm bằng `phan_loai`.

Sau khi xử lý xong **toàn bộ lô**:
9. Kiểm tra `L10` (trùng số CCCD) trên cả lô, gắn lý do cho các bản ghi trùng.
10. Xếp nhóm lại bằng `phan_loai` cho mọi bản ghi.

## 7. Quy tắc chuẩn hóa (chạy trước khi kiểm tra)
- Mọi chuỗi: bỏ khoảng trắng đầu cuối, gộp nhiều khoảng trắng thành một, chuẩn hóa Unicode về NFC.
- `so_cccd`: chỉ bỏ khoảng trắng và dấu chấm. Giữ nguyên dấu gạch ngang `-` và ký tự khác để L06 phát hiện.
- `ngay_sinh`, `ngay_cap`, `ngay_het_han`: nếu đọc được từ `ddmmyyyy`, `dd-mm-yyyy`, `dd.mm.yyyy` thì đổi về `dd/mm/yyyy`. Không đổi được thì giữ nguyên chuỗi để L07 phát hiện.
- `gioi_tinh`: đổi về `Nam` hoặc `Nữ` (không phân biệt hoa/thường): `Nam`, `Male`, `M` → `Nam`; `Nữ`, `Nu`, `Female`, `F` → `Nữ`. Không nhận ra thì `None` (và nếu cần thì tạo `L01` khi trường này bắt buộc).
- `ho_ten`: viết hoa chữ cái đầu mỗi từ, giữ nguyên dấu tiếng Việt.

## 8. Thao tác của người dùng trên giao diện (chuyển trạng thái)

| Tình huống | Hành động | Kết quả |
|---|---|---|
| `chua_ro`, người dùng nhập đủ trường bắt buộc | Chạy lại toàn bộ kiểm tra. Đặt `nguon = "tay"`, `nhap_tay = True` | Gắn `L12`, vào `can_xem_lai`. **Không bao giờ lên thẳng `chac_chan`** |
| `can_xem_lai`, người dùng bấm "Xác nhận đúng" | Chạy lại kiểm tra. Nếu còn lý do **cứng** thì giữ nguyên nhóm và hiện lý do. Nếu chỉ còn lý do **mềm** thì đặt `da_xac_nhan = True`, xóa các lý do mềm | Lên `chac_chan` |
| Bất kỳ nhóm nào, người dùng **sửa** một trường | Đặt `da_xac_nhan = False`, chạy lại toàn bộ kiểm tra, kể cả `L10` cho cả lô | Xếp lại nhóm theo mục 5 |
| `chac_chan`, người dùng sửa và phát sinh lý do | Như dòng trước | Tự động chuyển về `can_xem_lai` hoặc `chua_ro` |

Sau mỗi thao tác phải cập nhật số lượng trên thẻ thống kê và tên các tab.

## 9. Bộ ca kiểm thử bắt buộc (dùng dữ liệu giả để viết pytest)

| # | Mô tả ca | Nhóm mong đợi | Mã lý do mong đợi |
|---|---|---|---|
| 1 | QR, đủ trường, mọi kiểm tra hợp lệ | `chac_chan` | (rỗng) |
| 2 | QR, `so_cccd` có 11 chữ số | `can_xem_lai` | `L06` |
| 3 | QR, thiếu `ho_ten` | `chua_ro` | `L01` |
| 4 | OCR, độ tin cậy 0.92, mọi kiểm tra hợp lệ | `chac_chan` | (rỗng) |
| 5 | OCR, độ tin cậy 0.75, mọi kiểm tra hợp lệ | `can_xem_lai` | `L05` |
| 6 | OCR, `do_tin_cay = None` | `can_xem_lai` | `L05` |
| 7 | `ngay_sinh = "31/02/2000"` | `can_xem_lai` | `L07` |
| 8 | `ngay_sinh` ở tương lai | `can_xem_lai` | `L07` |
| 9 | Hai bản ghi hợp lệ cùng `so_cccd` | cả hai `can_xem_lai` | `L10` |
| 10 | Thiếu `ho_ten` và `so_cccd` 11 chữ số cùng lúc | `chua_ro` | `L01`, `L06` |
| 11 | File hỏng | `chua_ro` | `L03` |
| 12 | Ngoại lệ bất ngờ trong xử lý | `chua_ro` | `L13` |
| 13 | Nhập tay đủ trường từ `chua_ro` | `can_xem_lai` | `L12` |
| 14 | OCR có `L05`, người dùng bấm "Xác nhận đúng" | `chac_chan` | (rỗng) |
| 15 | Có `L06`, người dùng bấm "Xác nhận đúng" | `can_xem_lai` (vẫn) | `L06` |
| 16 | `ho_ten = "NGUYEN VAN A1"` | `can_xem_lai` | `L11` |
| 17 | QR hợp lệ nhưng ảnh mờ, với cấu hình `bat_L04_cho_qr = False` | `chac_chan` | (rỗng) |
| 18 | `chac_chan`, người dùng sửa `so_cccd` thành 11 chữ số | `can_xem_lai` | `L06` |

Ghi chú:
- Ca 17 kiểm tra nhánh cấu hình `bat_L04_cho_qr = False`; khi test phải truyền/ghi đè cấu hình này thay vì dùng mặc định (`True`).
- Với cấu hình mặc định `bat_L04_cho_qr = True`, ca tương tự phải cho `can_xem_lai` + `L04`; nên có thêm test riêng cho trường hợp này.
- Ca 5 và ca 6: với `do_tin_cay = 0.75` hoặc `None`, các trường bắt buộc lấy từ OCR phải sinh `L05`. Nếu có `do_tin_cay_truong`, độ tin cậy của từng trường được ưu tiên dùng; thiếu khóa của trường nào thì quay về `do_tin_cay`.

## 10. Những điều AI không được làm
- Không đưa bản ghi vào `chac_chan` khi còn bất kỳ lý do nào, trừ trường hợp mục 8 (người dùng xác nhận và chỉ còn lý do mềm).
- Không tự điền trường không đọc được.
- Không để chương trình sập vì ảnh hoặc dữ liệu xấu.
- Không ghi số CCCD đầy đủ vào log (chỉ giữ 4 số cuối).
- Không tự thay đổi ngưỡng hoặc 3 cờ trong `CAU_HINH`; chỉ đọc từ cấu hình.
