# -*- coding: utf-8 -*-
"""Kiểm thử 10 ca phân loại 3 nhóm cho G7.08 bằng pytest.

Chỉ dùng dữ liệu giả, không đọc ảnh, không gọi mạng, không sửa config.py.
Mỗi ca gọi phan_loai(ban_ghi) và kiểm tra cả giá trị trả về lẫn
ban_ghi.trang_thai được gán.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -m pytest -q tests\\test_classifier.py

Kết quả mong đợi: 10 passed.
"""

# Các hàm cần kiểm thử: gom lý do (G7.07) và phân loại (G7.08)
from core.classifier import phan_loai, thu_thap_ly_do

# Mô hình bản ghi và hàm tạo một lý do chuẩn 3 khóa
from core.models import BanGhi, tao_ly_do


# Hàm tiện ích tạo BanGhi giả hợp lệ đầy đủ trường (Nam sinh 15/03/1990)
def _ban_ghi_mau(**thay_doi) -> BanGhi:
    """Tạo bản ghi QR hợp lệ theo quy ước G7.05; thay_doi ghi đè trường cần thử."""
    # Bộ dữ liệu giả hợp lệ: CCCD 001090000001 khớp Nam sinh năm 1990
    du_lieu_mau = {
        # Số CCCD 12 chữ số đúng quy ước đang dùng
        "so_cccd": "001090000001",
        # Họ tên chỉ có chữ cái và khoảng trắng (không sinh L11)
        "ho_ten": "Nguyễn Văn An",
        # Ngày sinh đúng định dạng dd/mm/yyyy và có thật trong lịch
        "ngay_sinh": "15/03/1990",
        # Giới tính Nam khớp chữ số thứ 4 là "0"
        "gioi_tinh": "Nam",
        # Quê quán chỉ là dữ liệu giả minh họa
        "que_quan": "Hà Nội",
        # Nơi thường trú chỉ là dữ liệu giả minh họa
        "noi_thuong_tru": "Số 1 đường Mẫu, Hà Nội",
        # Ngày cấp đúng định dạng dd/mm/yyyy
        "ngay_cap": "01/01/2021",
        # Ngày hết hạn không bắt buộc nên để None
        "ngay_het_han": None,
        # Nguồn mặc định là QR (dữ liệu QR tự lên chac_chan nếu không có lý do)
        "nguon": "qr",
    }
    # Ghi đè các trường cần thay đổi cho từng ca kiểm thử
    du_lieu_mau.update(thay_doi)
    # Tách ten_file khỏi bộ dữ liệu, mặc định "mau.jpg" nếu ca không truyền
    ten_file = du_lieu_mau.pop("ten_file", "mau.jpg")
    # Trả về BanGhi thật để kiểm thử hàm phân loại
    return BanGhi(ten_file=ten_file, **du_lieu_mau)


# Ca 1: QR đủ dữ liệu, không còn lý do nghi ngờ nào -> chac_chan
def test_qr_hop_le_khong_co_ly_do_la_chac_chan():
    """QR hợp lệ, đủ trường, không lý do thì gán và trả chac_chan."""
    # Tạo bản ghi QR giả hợp lệ đầy đủ
    ban_ghi = _ban_ghi_mau()
    # Gọi phân loại và nhận trạng thái trả về
    ket_qua = phan_loai(ban_ghi)
    # Kiểm tra hàm trả về đúng nhóm chac_chan
    assert ket_qua == "chac_chan"
    # Kiểm tra trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chac_chan"


# Ca 2: QR thiếu ho_ten, gom lý do L01 rồi phân loại -> chua_ro
def test_qr_thieu_ho_ten_co_L01_la_chua_ro():
    """Thiếu trường bắt buộc ho_ten sinh L01 và xếp chua_ro."""
    # Tạo bản ghi QR giả nhưng cố tình bỏ trống họ tên
    ban_ghi = _ban_ghi_mau(ho_ten=None)
    # Gom lý do từ các bước kiểm tra (L01 cho ho_ten)
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Kiểm tra có đúng một lý do L01 gắn với ho_ten
    assert any(
        # Lọc lý do có mã L01 và trường ho_ten
        ly_do["ma"] == "L01" and ly_do["truong"] == "ho_ten"
        # Duyệt toàn bộ danh sách lý do vừa gom
        for ly_do in cac_ly_do
    )
    # Gọi phân loại sau khi đã gom lý do
    ket_qua = phan_loai(ban_ghi)
    # Thiếu trường bắt buộc nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Trạng thái trên bản ghi cũng phải là chua_ro
    assert ban_ghi.trang_thai == "chua_ro"


# Ca 3: QR thiếu ho_ten nhưng ly_do rỗng -> phan_loai vẫn tự kiểm tra trường
def test_qr_thieu_ho_ten_khong_co_ly_do_van_la_chua_ro():
    """Dù chưa gom L01, phan_loai vẫn thấy thiếu trường bắt buộc -> chua_ro."""
    # Tạo bản ghi QR bị thiếu ho_ten, ly_do vẫn rỗng
    ban_ghi = _ban_ghi_mau(ho_ten=None)
    # Gọi thẳng phân loại mà không gọi thu_thap_ly_do trước
    ket_qua = phan_loai(ban_ghi)
    # Hàm phải tự kiểm tra trường bắt buộc theo cấu hình
    assert ket_qua == "chua_ro"
    # Trạng thái trên bản ghi cũng phải là chua_ro
    assert ban_ghi.trang_thai == "chua_ro"


# Ca 4: QR có lý do L06 (số CCCD sai) -> can_xem_lai
def test_qr_co_L06_la_can_xem_lai():
    """Còn lý do L06 thì dữ liệu QR không tự lên chac_chan mà can_xem_lai."""
    # Tạo bản ghi QR hợp lệ nhưng gắn sẵn lý do L06 giả
    ban_ghi = _ban_ghi_mau(
        # Gắn sẵn lý do L06 đúng cấu trúc LyDo
        ly_do=[tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số")]
    )
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L06 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Trạng thái trên bản ghi cũng phải là can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


# Ca 5: QR có lý do L03 (file hỏng) -> chua_ro
def test_qr_co_L03_la_chua_ro():
    """Lý do nặng L03 luôn xếp chua_ro theo quy tắc ưu tiên 1."""
    # Tạo bản ghi QR có sẵn lý do L03 (file hỏng/sai định dạng/quá 5 MB)
    ban_ghi = _ban_ghi_mau(
        # Gắn sẵn lý do L03 đúng cấu trúc LyDo
        ly_do=[tao_ly_do("L03", None, "File hỏng, sai định dạng hoặc quá 5 MB")]
    )
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # L03 là lý do nặng nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Trạng thái trên bản ghi cũng phải là chua_ro
    assert ban_ghi.trang_thai == "chua_ro"


# Ca 6: OCR tin cậy 0.92, chưa xác nhận, cờ mặc định tắt -> can_xem_lai
def test_ocr_tin_cay_cao_chua_xac_nhan_mac_dinh_la_can_xem_lai():
    """OCR độ tin cậy 0.92 nhưng chưa xác nhận vẫn không tự lên chac_chan."""
    # Tạo bản ghi nguồn OCR điểm tin cậy 0.92, chưa xác nhận
    ban_ghi = _ban_ghi_mau(
        # Nguồn dữ liệu là OCR (không phải QR)
        nguon="ocr",
        # Độ tin cậy chung cao hơn ngưỡng 0.8
        do_tin_cay=0.92,
    )
    # Gọi phân loại theo cấu hình mặc định (bat_ocr_tu_chac_chan = False)
    ket_qua = phan_loai(ban_ghi)
    # Mặc định nghi ngờ: OCR chưa xác nhận thì can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Trạng thái trên bản ghi cũng phải là can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


# Ca 7: OCR tin cậy 0.92, người dùng đã xác nhận -> chac_chan
def test_ocr_da_xac_nhan_la_chac_chan():
    """OCR đã được người dùng bấm xác nhận thì lên chac_chan khi không còn lý do."""
    # Tạo bản ghi OCR điểm tin cậy 0.92 và đã được xác nhận
    ban_ghi = _ban_ghi_mau(
        # Nguồn dữ liệu là OCR
        nguon="ocr",
        # Độ tin cậy chung 0.92
        do_tin_cay=0.92,
        # Người dùng đã xác nhận dữ liệu đúng
        da_xac_nhan=True,
    )
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # Đã xác nhận và không còn lý do nên được xếp chac_chan
    assert ket_qua == "chac_chan"
    # Trạng thái trên bản ghi cũng phải là chac_chan
    assert ban_ghi.trang_thai == "chac_chan"


# Ca 8: OCR tin cậy 0.75 sinh L05 -> can_xem_lai
def test_ocr_tin_cay_thap_sinh_L05_la_can_xem_lai():
    """OCR độ tin cậy 0.75 dưới ngưỡng sinh L05 nên xếp can_xem_lai."""
    # Tạo bản ghi OCR độ tin cậy thấp 0.75
    ban_ghi = _ban_ghi_mau(
        # Nguồn dữ liệu là OCR
        nguon="ocr",
        # Độ tin cậy dưới ngưỡng 0.8 của cấu hình
        do_tin_cay=0.75,
    )
    # Gom lý do kiểm tra để sinh các lý do L05 cho trường bắt buộc
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải có ít nhất một lý do L05
    assert any(ly_do["ma"] == "L05" for ly_do in cac_ly_do)
    # Gọi phân loại sau khi đã gom lý do
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do nghi ngờ L05 nên xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Trạng thái trên bản ghi cũng phải là can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


# Ca 9: OCR tin cậy 0.92, bật cờ cho phép OCR tự chac_chan -> chac_chan
def test_ocr_tin_cay_cao_bat_co_tu_chac_chan_la_chac_chan():
    """Chỉ khi bật bat_ocr_tu_chac_chan=True thì OCR đủ tin cậy mới tự chac_chan."""
    # Tạo bản ghi OCR điểm tin cậy 0.92, chưa xác nhận
    ban_ghi = _ban_ghi_mau(
        # Nguồn dữ liệu là OCR
        nguon="ocr",
        # Độ tin cậy cao hơn ngưỡng 0.8
        do_tin_cay=0.92,
    )
    # Gọi phân loại với cấu hình tạm bật cờ (không sửa config.py)
    ket_qua = phan_loai(ban_ghi, {"bat_ocr_tu_chac_chan": True})
    # Cờ cho phép và đủ tin cậy nên xếp chac_chan
    assert ket_qua == "chac_chan"
    # Trạng thái trên bản ghi cũng phải là chac_chan
    assert ban_ghi.trang_thai == "chac_chan"


# Ca 10: bản ghi rỗng hoàn toàn -> chua_ro
def test_ban_ghi_khong_co_du_lieu_nao_la_chua_ro():
    """Bản ghi không có dữ liệu ở bất kỳ trường nào thì xếp chua_ro."""
    # Tạo bản ghi chỉ có tên file, mọi trường dữ liệu đều None
    ban_ghi = BanGhi(ten_file="rong.jpg")
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # Không có dữ liệu nào nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Trạng thái trên bản ghi cũng phải là chua_ro
    assert ban_ghi.trang_thai == "chua_ro"
