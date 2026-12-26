# -*- coding: utf-8 -*-
"""Kiểm thử offline cho 15 tình huống xấu (G10.05).

Phạm vi tự động hóa theo yêu cầu G10.05:
- Ca 1–7: file thiếu, file hỏng, sai đuôi/định dạng, quá 5 MB, ảnh trắng,
  ảnh quá nhỏ/không có chữ, ảnh không phải giấy tờ.
- Ca 9: ảnh QR xoay ngược 180° (kết quả thực tế: QR vẫn đọc được nên Chắc chắn,
  nguồn qr; ghi chú giới hạn: ảnh chỉ có OCR mà xoay ngược thì thực tế trả
  Chưa rõ + L02 do OCR đang tắt phân loại hướng — xem docs/HUONG_DAN_G10_05.md).
- Ca 11: ảnh bị che mất trường bắt buộc (số CCCD) -> L01, Chưa rõ.
- Ca 15: mất mạng / hết hạn mức API khi bật AI -> quay về OCR, không sập.
- Ca 14 (trùng số CCCD, L10) đã có test cũ, chỉ trỏ tới:
  tests/test_phan_loai.py::test_trung_cccd_sinh_L10_la_can_xem_lai và
  tests/test_pipeline.py::test_process_nhieu_trung_so_cccd_sinh_L10_va_goi_callback_dung_thu_tu.
- Ca 8, 10, 12, 13 là ca thủ công trong docs/HUONG_DAN_G10_05.md.

Quy ước:
- Ảnh được sinh trong bộ nhớ rồi ghi ra thư mục tạm của pytest (không sinh file
  ảnh vào thư mục dự án), dùng dữ liệu giả, không gọi mạng thật.
- Lưu ý L08: bảng mã chữ số thứ 4/5–6 của số CCCD là quy ước kỹ thuật kế thừa
  từ Thông tư 07/2016/TT-BCA và Thông tư 59/2021/TT-BCA (đã hết hiệu lực);
  chỉ dùng cho dữ liệu giả khi kiểm thử, không khẳng định giá trị pháp lý.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_tinh_huong_xau.py

Kết quả mong đợi: toàn bộ test pass (offline).
"""

# Path xử lý đường dẫn file tạm
from pathlib import Path

# cv2 tạo ảnh tổng hợp trong bộ nhớ và mã hóa thành PNG/JPEG
import cv2
# numpy tạo mảng ảnh tổng hợp
import numpy as np
# pytest cho tham số hóa ca 15
import pytest

# Module pipeline cần kiểm thử (không sửa core/)
from core import pipeline

# Dữ liệu giả hợp lệ theo quy ước L08 (Nam sinh 1990)
SO_CCCD_GIA = "001090000001"
# Chuỗi QR CCCD giả 7 phần (dùng ASCII để tránh khác biệt mã hóa khi tạo QR)
QR_GIA = (
    "001090000001||Nguyen Van An|15031990|Nam|"
    "So 1 duong Mau, Ha Noi|01012021"
)


# Hàm tạo ảnh tổng hợp rồi mã hóa vào thư mục tạm, trả đường dẫn Path
def _luu_anh_tu_bo_nho(tmp_path, ten, anh, duoi_ma_hoa=None):
    """Sinh ảnh trong bộ nhớ, ghi ra tmp_path và trả đường dẫn để test."""
    # Chọn đuôi mã hóa theo tên file nếu không truyền đuôi riêng
    duoi = duoi_ma_hoa or Path(ten).suffix or ".png"
    # Mã hóa mảng ảnh thành bytes theo định dạng mong muốn
    ok, bo_nho = cv2.imencode(duoi, anh)
    # Phải mã hóa thành công thì test mới tiếp tục
    assert ok
    # Đường dẫn file tạm trong thư mục pytest cấp
    duong_dan = tmp_path / ten
    # Ghi bytes ảnh ra file tạm
    duong_dan.write_bytes(bo_nho.tobytes())
    # Trả đường dẫn cho pipeline xử lý
    return duong_dan


# Hàm tạo ảnh thẻ giả đơn giản (nền sáng + khung màu) trong bộ nhớ
def _tao_anh_the_gia():
    """Trả mảng BGR giả lập thẻ CCCD, không phải ảnh thật."""
    # Nền xám sáng kích thước chuẩn 1000x630
    anh = np.full((630, 1000, 3), 225, dtype=np.uint8)
    # Vẽ một khung chữ nhật giả lập vùng thẻ
    cv2.rectangle(anh, (40, 40), (960, 590), (200, 215, 230), -1)
    # Trả ảnh tổng hợp
    return anh


# Hàm tạo ảnh có mã QR giả trên nền xám, kích thước 1000x630
def _tao_anh_qr_gia():
    """Trả mảng BGR chứa mã QR giả (dùng cho ca 9 xoay ngược)."""
    # Bộ sinh mã QR của OpenCV
    bo_ma = cv2.QRCodeEncoder_create()
    # Sinh ma trận QR từ chuỗi dữ liệu giả
    ma_tran = bo_ma.encode(QR_GIA)
    # Phóng to ma trận bằng lặp điểm ảnh để giữ cạnh sắc nét
    ma_tran = cv2.resize(
        ma_tran, (ma_tran.shape[1] * 10, ma_tran.shape[0] * 10),
        interpolation=cv2.INTER_NEAREST,
    )
    # Thêm viền trắng (vùng yên tĩnh) quanh mã QR
    ma_tran = cv2.copyMakeBorder(ma_tran, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    # Đổi ma trận xám sang ảnh BGR 3 kênh
    ma_qr = cv2.cvtColor(ma_tran, cv2.COLOR_GRAY2BGR)
    # Nền xám trung bình để không bị cảnh báo quá sáng/quá tối
    nen = np.full((630, 1000, 3), 140, dtype=np.uint8)
    # Chiều cao/rộng mã QR sau thêm viền
    cao, rong = ma_qr.shape[:2]
    # Tỉ lệ thu nhỏ để mã QR vừa khung nền
    ti_le = min(500 / cao, 500 / rong)
    # Thu nhỏ mã QR cho vừa nền
    ma_qr = cv2.resize(
        ma_qr, (int(rong * ti_le), int(cao * ti_le)), interpolation=cv2.INTER_AREA
    )
    # Cập nhật kích thước sau thu nhỏ
    cao, rong = ma_qr.shape[:2]
    # Tọa độ đặt mã QR giữa nền
    y = (630 - cao) // 2
    # Tọa độ ngang đặt mã QR giữa nền
    x = (1000 - rong) // 2
    # Chép mã QR vào giữa nền
    nen[y:y + cao, x:x + rong] = ma_qr
    # Trả ảnh hoàn chỉnh
    return nen


# --- Ca 1: file không tồn tại ---
def test_ca_01_file_khong_ton_tai_tra_L03_chua_ro(tmp_path):
    """File thiếu -> chua_ro + L03, không sập."""
    # Đường dẫn không tồn tại trong thư mục tạm
    duong_dan = tmp_path / "khong_ton_tai.jpg"
    # Gọi pipeline thật, mặc định không dùng AI
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp nhóm Chưa rõ, tuyệt đối không vào Chắc chắn
    assert ban_ghi.trang_thai == "chua_ro"
    # Chỉ có đúng lý do L03
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]


# --- Ca 2: file hỏng (nội dung không giải mã được) ---
def test_ca_02_file_hong_tra_L03_chua_ro(tmp_path):
    """File đuôi .jpg nhưng nội dung rác -> chua_ro + L03, không sập."""
    # Tạo file rác với đuôi ảnh hợp lệ
    duong_dan = tmp_path / "hong.jpg"
    # Ghi nội dung bytes không phải ảnh
    duong_dan.write_bytes(b"day khong phai du lieu anh jpeg")
    # Gọi pipeline thật
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp Chưa rõ
    assert ban_ghi.trang_thai == "chua_ro"
    # Chỉ có lý do L03
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]


# --- Ca 3: sai đuôi/định dạng không được hỗ trợ ---
def test_ca_03_sai_dinh_dang_tra_L03_chua_ro(tmp_path):
    """Ảnh PNG nhưng đặt đuôi .bmp -> chua_ro + L03, không sập."""
    # Ảnh thẻ giả sinh trong bộ nhớ
    anh = _tao_anh_the_gia()
    # Lưu nội dung PNG dưới tên đuôi .bmp (đuôi không được phép)
    duong_dan = tmp_path / "sai_dinh_dang.bmp"
    # Mã hóa theo PNG nhưng ghi vào file .bmp
    ok, bo_nho = cv2.imencode(".png", anh)
    # Phải mã hóa thành công
    assert ok
    # Ghi bytes vào file .bmp
    duong_dan.write_bytes(bo_nho.tobytes())
    # Gọi pipeline thật
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp Chưa rõ do kiểm tra đuôi trước khi giải mã
    assert ban_ghi.trang_thai == "chua_ro"
    # Chỉ có lý do L03
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]


# --- Ca 4: file quá 5 MB ---
def test_ca_04_file_qua_5mb_tra_L03_chua_ro(tmp_path):
    """File lớn hơn 5 MB -> chua_ro + L03, không đọc ảnh."""
    # Tạo file .jpg vượt quá giới hạn đúng 1 byte
    duong_dan = tmp_path / "qua_5mb.jpg"
    # Ghi chuỗi byte rỗng vừa bằng giới hạn + 1
    duong_dan.write_bytes(b"0" * (pipeline.DUNG_LUONG_TOI_DA_BYTE + 1))
    # Gọi pipeline thật
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp Chưa rõ
    assert ban_ghi.trang_thai == "chua_ro"
    # Chỉ có lý do L03
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]


# --- Ca 5: ảnh trắng không có chữ ---
def test_ca_05_anh_trang_tra_L02_chua_ro(tmp_path, monkeypatch):
    """Ảnh trắng, OCR không có dòng chữ -> chua_ro + L02, không sập."""
    # Ảnh trắng 1000x630 sinh trong bộ nhớ
    anh_trang = np.full((630, 1000, 3), 255, dtype=np.uint8)
    # Ghi ảnh PNG vào thư mục tạm
    duong_dan = _luu_anh_tu_bo_nho(tmp_path, "anh_trang.png", anh_trang)
    # Mock OCR trả rỗng (ảnh trắng không có chữ), không tải model nặng
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: [])
    # Gọi pipeline thật
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp Chưa rõ
    assert ban_ghi.trang_thai == "chua_ro"
    # Có lý do L02
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L02"]


# --- Ca 6: ảnh quá nhỏ/không có chữ ---
def test_ca_06_anh_qua_nho_khong_co_chu_tra_L02_chua_ro(tmp_path, monkeypatch):
    """Ảnh rất nhỏ (30x20), không có chữ -> chua_ro + L02, không sập."""
    # Ảnh nhỏ 30x20 sinh trong bộ nhớ
    anh_nho = np.full((20, 30, 3), 180, dtype=np.uint8)
    # Ghi ảnh PNG vào thư mục tạm
    duong_dan = _luu_anh_tu_bo_nho(tmp_path, "anh_qua_nho.png", anh_nho)
    # Mock OCR trả rỗng vì ảnh quá nhỏ không đọc được chữ
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: [])
    # Gọi pipeline thật
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp Chưa rõ, không vào Chắc chắn
    assert ban_ghi.trang_thai == "chua_ro"
    # Có lý do L02
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L02"]


# --- Ca 7: ảnh không phải giấy tờ ---
def test_ca_07_khong_phai_giay_to_tra_L02_chua_ro(tmp_path, monkeypatch):
    """Ảnh phong cảnh/đồ vật, OCR có chữ thường không phải CCCD -> L02, Chưa rõ."""
    # Tạo ảnh nhiễu màu giả lập ảnh không phải giấy tờ
    bo_tao = np.random.default_rng(7)
    # Ảnh ngẫu nhiên 630x1000 BGR
    anh_phong_canh = bo_tao.integers(0, 255, size=(630, 1000, 3), dtype=np.uint8)
    # Ghi ảnh JPEG vào thư mục tạm
    duong_dan = _luu_anh_tu_bo_nho(tmp_path, "phong_canh.jpg", anh_phong_canh)
    # Các dòng chữ OCR giả không chứa định dạng CCCD
    dong_chu = [
        {"text": "MENU", "do_tin_cay": 0.95},
        {"text": "Gia: 20000", "do_tin_cay": 0.95},
    ]
    # Mock OCR trả các dòng chữ thường
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: dong_chu)
    # Bỏ bước sắp xếp theo bbox vì dòng giả không có tọa độ
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))
    # Gọi pipeline thật (tách trường theo quy tắc thật)
    ban_ghi = pipeline.process_file(duong_dan)
    # Không tách được trường CCCD nào nên Chưa rõ + L02
    assert ban_ghi.trang_thai == "chua_ro"
    # Có lý do L02
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L02"]


# --- Ca 9: ảnh xoay ngược 180° ---
def test_ca_09_anh_qr_xoay_nguoc_van_chac_chan_nguon_qr(tmp_path):
    """QR hợp lệ bị xoay 180° vẫn đọc được -> Chắc chắn, nguồn qr, không lý do."""
    # Ảnh QR giả sinh trong bộ nhớ
    anh_qr = _tao_anh_qr_gia()
    # Xoay ngược 180 độ trong bộ nhớ
    anh_nguoc = cv2.rotate(anh_qr, cv2.ROTATE_180)
    # Ghi ảnh xoay ngược ra thư mục tạm
    duong_dan = _luu_anh_tu_bo_nho(tmp_path, "qr_xoay_nguoc.png", anh_nguoc)
    # Gọi pipeline thật (QR đọc bằng pyzbar/OpenCV, không cần OCR)
    ban_ghi = pipeline.process_file(duong_dan)
    # Kỳ vọng theo đặc tả QR xử lý được hướng xoay: vào Chắc chắn
    assert ban_ghi.trang_thai == "chac_chan"
    # Nguồn dữ liệu phải là QR
    assert ban_ghi.nguon == "qr"
    # Không có lý do nghi ngờ nào
    assert ban_ghi.ly_do == []
    # Dữ liệu QR giải mã đúng sau khi xoay (số CCCD giả)
    assert ban_ghi.so_cccd == SO_CCCD_GIA


# --- Ca 11: ảnh bị che mất trường bắt buộc ---
def test_ca_11_bi_che_truong_bat_buoc_tra_L01_chua_ro(tmp_path, monkeypatch):
    """Che mất số CCCD trên thẻ: OCR chỉ còn họ tên/ngày sinh/giới tính -> L01, Chưa rõ."""
    # Ảnh thẻ giả sinh trong bộ nhớ
    anh_the = _tao_anh_the_gia()
    # Ghi ảnh PNG vào thư mục tạm
    duong_dan = _luu_anh_tu_bo_nho(tmp_path, "bi_che_so_cccd.png", anh_the)
    # Dòng OCR giả lập vùng số CCCD bị che nên không có chữ số CCCD
    dong_chu = [
        {"text": "Ho ten: Nguyen Van An", "do_tin_cay": 0.95},
        {"text": "Ngay sinh: 15/03/1990", "do_tin_cay": 0.95},
        {"text": "Gioi tinh: Nam", "do_tin_cay": 0.95},
    ]
    # Mock OCR trả các dòng còn đọc được
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: dong_chu)
    # Bỏ bước sắp xếp theo bbox vì dòng giả không có tọa độ
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))
    # Gọi pipeline thật
    ban_ghi = pipeline.process_file(duong_dan)
    # Thiếu trường bắt buộc -> Chưa rõ, tuyệt đối không Chắc chắn
    assert ban_ghi.trang_thai == "chua_ro"
    # Phải có lý do L01 gắn đúng trường so_cccd
    assert any(
        ly["ma"] == "L01" and ly["truong"] == "so_cccd" for ly in ban_ghi.ly_do
    )


# --- Ca 15: mất mạng / hết hạn mức API khi bật AI ---
# Hai thông báo lỗi AI giả lập (mất mạng và hết hạn mức HTTP 429)
@pytest.mark.parametrize(
    "ly_do_ai",
    [
        "Không kết nối được tới máy chủ AI (mất mạng hoặc DNS lỗi).",
        "AI báo hết hạn mức hoặc giới hạn tần suất gọi (HTTP 429); thử lại sau.",
    ],
)
def test_ca_15_mat_mang_hoac_het_han_muc_api_quay_ve_ocr(
    tmp_path, monkeypatch, ly_do_ai
):
    """AI lỗi mạng/hết hạn mức -> quay về OCR, không sập, không tự Chắc chắn."""
    # Ảnh thẻ giả sinh trong bộ nhớ
    anh_the = _tao_anh_the_gia()
    # Ghi ảnh PNG vào thư mục tạm
    duong_dan = _luu_anh_tu_bo_nho(tmp_path, "loi_ai.png", anh_the)
    # Dòng OCR giả đầy đủ trường hợp lệ để OCR dự phòng xử lý được
    dong_chu = [
        {"text": "So / No.: 001090000001", "do_tin_cay": 0.95},
        {"text": "Ho ten: Nguyen Van An", "do_tin_cay": 0.95},
        {"text": "Ngay sinh: 15/03/1990", "do_tin_cay": 0.95},
        {"text": "Gioi tinh: Nam", "do_tin_cay": 0.95},
    ]
    # Mock OCR trả dữ liệu giả
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: dong_chu)
    # Bỏ bước sắp xếp theo bbox vì dòng giả không có tọa độ
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))
    # Danh sách ghi nhận các lần gọi AI giả lập
    cac_lan_goi_ai = []

    # Hàm AI giả lập: chỉ ghi nhận lần gọi rồi trả lỗi, không gọi mạng thật
    def _ai_loi(van_ban):
        """Ghi nhận văn bản OCR được gửi rồi trả (None, lý do lỗi)."""
        # Lưu cờ đã gọi AI (không lưu nội dung để tránh log dữ liệu)
        cac_lan_goi_ai.append(bool(van_ban))
        # Trả lỗi AI theo tham số ca test
        return None, ly_do_ai

    # Gắn hàm AI giả vào pipeline để chắc chắn không gọi mạng
    monkeypatch.setattr(pipeline, "chuan_hoa_bang_ai", _ai_loi)
    # Gọi pipeline với dung_ai=True
    ban_ghi = pipeline.process_file(duong_dan, dung_ai=True)
    # AI phải được gọi đúng một lần với văn bản OCR không rỗng
    assert cac_lan_goi_ai == [True]
    # AI lỗi thì quay về dữ liệu OCR
    assert ban_ghi.nguon == "ocr"
    # Dữ liệu OCR dự phòng vẫn được giữ
    assert ban_ghi.so_cccd == SO_CCCD_GIA
    # Không sập và không tự vào Chắc chắn khi nguồn OCR (chưa xác nhận)
    assert ban_ghi.trang_thai == "can_xem_lai"
    # Không sinh lỗi hệ thống L13/L02
    assert not any(ly["ma"] in ("L02", "L13") for ly in ban_ghi.ly_do)
