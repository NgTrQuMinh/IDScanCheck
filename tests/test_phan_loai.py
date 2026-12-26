# -*- coding: utf-8 -*-
"""Kiểm thử phân loại 3 nhóm cho G10.03 bằng pytest.

Phạm vi: phan_loai (và gọi thu_thap_ly_do, doi_chieu_qr_ocr, phat_hien_trung
để sinh lý do) theo docs/CLASSIFICATION_RULES.md mục 4, 5, 9.
Mỗi nhóm kết quả (chac_chan, can_xem_lai, chua_ro) có ít nhất 4 ca.
Mọi ca nghi ngờ đều khẳng định KHÔNG rơi vào chac_chan.

Lưu ý L08: quy ước ý nghĩa các chữ số trong số CCCD chưa được xác minh với
văn bản chính thức.

Chỉ dùng dữ liệu giả; không đọc ảnh, không gọi mạng, không sửa config.py.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_phan_loai.py

Kết quả mong đợi: 27 passed.
"""

# Các hàm phân loại, thu thập lý do và phát hiện trùng cần dùng
from core.classifier import phan_loai, phat_hien_trung, thu_thap_ly_do

# Mô hình bản ghi và hàm tạo một lý do chuẩn 3 khóa
from core.models import BanGhi, tao_ly_do

# Hàm đối chiếu QR/OCR để sinh danh sách trường khác nhau và lý do L09
from core.validators import doi_chieu_qr_ocr


# Hàm tiện ích tạo BanGhi giả hợp lệ đầy đủ trường (Nam sinh 15/03/1990)
def _ban_ghi_mau(**thay_doi) -> BanGhi:
    """Tạo bản ghi QR hợp lệ theo quy ước G7.05; thay_doi ghi đè trường cần thử."""
    # Bộ dữ liệu giả hợp lệ: CCCD 001090000001 khớp Nam sinh năm 1990
    du_lieu_mau = {
        # Số CCCD 12 chữ số đúng quy ước đang dùng (giả định, xem lưu ý L08 ở đầu file)
        "so_cccd": "001090000001",
        # Họ tên chỉ có chữ cái và khoảng trắng (không sinh L11)
        "ho_ten": "Nguyễn Văn An",
        # Ngày sinh đúng định dạng dd/mm/yyyy và có thật trong lịch
        "ngay_sinh": "15/03/1990",
        # Giới tính Nam khớp chữ số thứ 4 là "0" theo quy ước đang dùng
        "gioi_tinh": "Nam",
        # Quê quán chỉ là dữ liệu giả minh họa
        "que_quan": "Hà Nội",
        # Nơi thường trú chỉ là dữ liệu giả minh họa
        "noi_thuong_tru": "Số 1 đường Mẫu, Hà Nội",
        # Ngày cấp đúng định dạng dd/mm/yyyy
        "ngay_cap": "01/01/2021",
        # Ngày hết hạn không bắt buộc nên để None
        "ngay_het_han": None,
        # Nguồn mặc định là QR (tự lên chac_chan nếu không còn lý do)
        "nguon": "qr",
    }
    # Ghi đè các trường cần thay đổi cho từng ca kiểm thử
    du_lieu_mau.update(thay_doi)
    # Tách ten_file khỏi bộ dữ liệu, mặc định "mau.jpg" nếu ca không truyền
    ten_file = du_lieu_mau.pop("ten_file", "mau.jpg")
    # Trả về BanGhi thật để kiểm thử hàm phân loại
    return BanGhi(ten_file=ten_file, **du_lieu_mau)


# ======================= nhóm chac_chan =======================

# Dữ liệu sạch ca 1: QR hợp lệ, không lý do -> chac_chan
def test_du_lieu_sach_qr_hop_le_khong_ly_do_la_chac_chan():
    """QR đủ dữ liệu, mọi kiểm tra hợp lệ, không lý do thì xếp chac_chan."""
    # Tạo bản ghi QR giả hợp lệ đầy đủ trường
    ban_ghi = _ban_ghi_mau()
    # Gom lý do từ mọi kiểm tra với dữ liệu sạch
    cac_ly_do = thu_thap_ly_do(ban_ghi, [], [])
    # Dữ liệu sạch nên không sinh lý do nào
    assert cac_ly_do == []
    # Gọi phân loại và nhận trạng thái trả về
    ket_qua = phan_loai(ban_ghi)
    # Không còn lý do và nguồn QR nên phải là chac_chan
    assert ket_qua == "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chac_chan"


# Dữ liệu sạch ca 2: OCR tin cậy cao đã được người dùng xác nhận -> chac_chan
def test_du_lieu_sach_ocr_tin_cay_cao_da_xac_nhan_la_chac_chan():
    """OCR độ tin cậy 0.92, đã xác nhận, không lý do thì được chac_chan."""
    # Tạo bản ghi OCR tin cậy 0.92 đã được xác nhận
    ban_ghi = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.92, da_xac_nhan=True)
    # Gom lý do: tin cậy trên ngưỡng 0.8 nên không có L05
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Không còn lý do nghi ngờ nào
    assert cac_ly_do == []
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Người dùng đã xác nhận nên lên chac_chan
    assert ket_qua == "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chac_chan"


# Dữ liệu sạch ca 3: nguồn AI đã được người dùng xác nhận -> chac_chan
def test_du_lieu_sach_ai_da_xac_nhan_la_chac_chan():
    """Dữ liệu AI đủ tin cậy, đã xác nhận, không lý do thì được chac_chan."""
    # Tạo bản ghi nguồn AI tin cậy 0.95 đã được xác nhận
    ban_ghi = _ban_ghi_mau(nguon="ai", do_tin_cay=0.95, da_xac_nhan=True)
    # Gom lý do: nguồn AI cũng xét L05 như OCR nhưng 0.95 đạt ngưỡng
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Không còn lý do nghi ngờ nào
    assert cac_ly_do == []
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Đã xác nhận nên được chac_chan
    assert ket_qua == "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chac_chan"


# Dữ liệu sạch ca 4: OCR đủ tin cậy với cấu hình bật cờ cho tự chac_chan
def test_du_lieu_sach_ocr_du_tin_cay_voi_cau_hinh_bat_co_tu_chac_chan_la_chac_chan():
    """OCR 0.92 chưa xác nhận chỉ lên chac_chan khi bật bat_ocr_tu_chac_chan."""
    # Tạo bản ghi OCR tin cậy 0.92, chưa xác nhận
    ban_ghi = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.92)
    # Gom lý do theo cấu hình mặc định: 0.92 đạt ngưỡng nên không có L05
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Không còn lý do nghi ngờ nào
    assert cac_ly_do == []
    # Cấu hình THỬ chủ động bật cờ cho OCR tự lên chac_chan
    cau_hinh_bat_co = {"bat_ocr_tu_chac_chan": True}
    # Gọi phân loại với cấu hình thử đó
    ket_qua = phan_loai(ban_ghi, cau_hinh_bat_co)
    # Đủ tin cậy và cờ bật nên được chac_chan
    assert ket_qua == "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chac_chan"


# Dữ liệu sạch ca 5: QR hợp lệ nhưng ảnh mờ khi tắt L04 cho QR -> chac_chan
def test_du_lieu_sach_qr_anh_mo_voi_cau_hinh_tat_L04_cho_qr_la_chac_chan():
    """QR hợp lệ, ảnh mờ, cấu hình bat_L04_cho_qr=False thì bỏ L04 và chac_chan."""
    # Tạo bản ghi QR hợp lệ
    ban_ghi = _ban_ghi_mau()
    # Cấu hình THỬ tắt cảnh báo ảnh cho QR (không sửa config.py)
    cau_hinh_tat_L04 = {"bat_L04_cho_qr": False}
    # Gom lý do với cảnh báo ảnh mờ và cấu hình tắt L04 cho QR
    cac_ly_do = thu_thap_ly_do(ban_ghi, ["mo"], [], cau_hinh_tat_L04)
    # Cảnh báo ảnh bị bỏ qua nên không sinh lý do L04
    assert cac_ly_do == []
    # Gọi phân loại với cùng cấu hình thử
    ket_qua = phan_loai(ban_ghi, cau_hinh_tat_L04)
    # Không còn lý do và nguồn QR nên được chac_chan
    assert ket_qua == "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chac_chan"


# Dữ liệu sạch ca 6: nhập tay đã được người dùng xác nhận -> chac_chan
def test_du_lieu_sach_nhap_tay_da_xac_nhan_la_chac_chan():
    """Dữ liệu nhập tay đủ trường, đã xác nhận, không lý do thì được chac_chan."""
    # Tạo bản ghi nguồn nhập tay và đã xác nhận
    ban_ghi = _ban_ghi_mau(nguon="tay", nhap_tay=True, da_xac_nhan=True)
    # Gom lý do: đã xác nhận nên không sinh L12
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Không còn lý do nghi ngờ nào
    assert cac_ly_do == []
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Đã xác nhận nên được chac_chan
    assert ket_qua == "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chac_chan"


# ======================= nhóm can_xem_lai =======================

# Cần xem lại ca 1: QR hợp lệ nhưng ảnh mờ, cấu hình mặc định -> L04
def test_anh_mo_qr_mac_dinh_sinh_L04_la_can_xem_lai():
    """Ảnh mờ với QR và cấu hình mặc định bat_L04_cho_qr=True sinh L04."""
    # Tạo bản ghi QR hợp lệ
    ban_ghi = _ban_ghi_mau()
    # Gom lý do với cảnh báo ảnh mờ theo cấu hình mặc định
    cac_ly_do = thu_thap_ly_do(ban_ghi, ["mo"], [])
    # Phải có lý do L04 cho cảnh báo ảnh mờ
    assert any(ly_do["ma"] == "L04" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L04 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 2: OCR có ảnh mờ -> L04
def test_anh_mo_ocr_sinh_L04_la_can_xem_lai():
    """Ảnh mờ với nguồn OCR luôn sinh L04 nên xếp can_xem_lai."""
    # Tạo bản ghi OCR tin cậy cao để không sinh L05
    ban_ghi = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.95)
    # Gom lý do với cảnh báo ảnh mờ
    cac_ly_do = thu_thap_ly_do(ban_ghi, ["mo"], [])
    # Phải có lý do L04 cho cảnh báo ảnh mờ
    assert any(ly_do["ma"] == "L04" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L04 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 3: QR và OCR khác nhau -> L09
def test_qr_va_ocr_khac_nhau_sinh_L09_la_can_xem_lai():
    """QR và OCR khác họ tên sinh L09, giữ liệu QR, xếp can_xem_lai."""
    # Tạo bản ghi QR hợp lệ làm dữ liệu chính thức
    ban_ghi_qr = _ban_ghi_mau(ten_file="qr.jpg")
    # Tạo bản ghi OCR hợp lệ nhưng khác họ tên so với QR
    ban_ghi_ocr = _ban_ghi_mau(
        ten_file="ocr.jpg", nguon="ocr", do_tin_cay=0.95, ho_ten="Nguyễn Văn Bình"
    )
    # Đối chiếu QR/OCR để ghi nhận trường khác nhau và thêm lý do L09
    truong_khac = doi_chieu_qr_ocr(ban_ghi_qr, ban_ghi_ocr)
    # Chỉ khác đúng trường họ tên
    assert truong_khac == ["ho_ten"]
    # Cấu hình THỬ bật đối chiếu QR/OCR để thu thập lý do L09
    cau_hinh_doi_chieu = {"bat_doi_chieu_qr_ocr": True}
    # Gom lý do với cờ đối chiếu bật (L09 đã có sẵn không bị nhân đôi)
    cac_ly_do = thu_thap_ly_do(ban_ghi_qr, [], [], cau_hinh_doi_chieu)
    # Có đúng một lý do L09 gắn với trường ho_ten
    assert sum(
        1 for ly_do in cac_ly_do if ly_do["ma"] == "L09" and ly_do["truong"] == "ho_ten"
    ) == 1
    # Gọi phân loại với cùng cấu hình thử
    ket_qua = phan_loai(ban_ghi_qr, cau_hinh_doi_chieu)
    # Còn lý do L09 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi QR
    assert ban_ghi_qr.trang_thai == "can_xem_lai"


# Cần xem lại ca 4: trùng số CCCD trong cùng lô -> L10 cho tất cả bản ghi trùng
def test_trung_cccd_sinh_L10_la_can_xem_lai():
    """Hai bản ghi sạch trùng số CCCD đều nhận L10 và cùng chuyển can_xem_lai."""
    # Tạo bản ghi thứ nhất là QR hợp lệ
    ban_ghi_1 = _ban_ghi_mau(ten_file="anh_1.jpg")
    # Tạo bản ghi thứ hai cũng là QR hợp lệ, cùng số CCCD nhưng khác tên file
    ban_ghi_2 = _ban_ghi_mau(ten_file="anh_2.jpg")
    # Phát hiện trùng số CCCD trên cả lô 2 bản ghi
    cac_ban_ghi_trung = phat_hien_trung([ban_ghi_1, ban_ghi_2])
    # Cả hai bản ghi đều bị đánh dấu trùng
    assert cac_ban_ghi_trung == [ban_ghi_1, ban_ghi_2]
    # Gom lý do cho bản ghi thứ nhất sau bước kiểm tra L10 toàn lô
    thu_thap_ly_do(ban_ghi_1)
    # Gom lý do cho bản ghi thứ hai sau bước kiểm tra L10 toàn lô
    thu_thap_ly_do(ban_ghi_2)
    # Phân loại bản ghi thứ nhất
    ket_qua_1 = phan_loai(ban_ghi_1)
    # Phân loại bản ghi thứ hai
    ket_qua_2 = phan_loai(ban_ghi_2)
    # Bản ghi thứ nhất còn L10 nên xếp can_xem_lai
    assert ket_qua_1 == "can_xem_lai"
    # Bản ghi thứ hai cũng còn L10 nên xếp can_xem_lai
    assert ket_qua_2 == "can_xem_lai"
    # Khẳng định rõ cả hai ca nghi ngờ không rơi vào chac_chan
    assert ket_qua_1 != "chac_chan"
    # Bản ghi thứ hai cũng không được rơi vào chac_chan
    assert ket_qua_2 != "chac_chan"
    # Trạng thái lưu trên từng bản ghi đúng can_xem_lai
    assert ban_ghi_1.trang_thai == "can_xem_lai"
    # Bản ghi thứ hai cũng đúng can_xem_lai
    assert ban_ghi_2.trang_thai == "can_xem_lai"


# Cần xem lại ca 5: OCR tin cậy thấp 0.75 -> L05
def test_ocr_tin_cay_thap_sinh_L05_la_can_xem_lai():
    """OCR độ tin cậy 0.75 dưới ngưỡng 0.8 sinh L05 nên xếp can_xem_lai."""
    # Tạo bản ghi OCR độ tin cậy thấp 0.75
    ban_ghi = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.75)
    # Gom lý do: các trường bắt buộc lấy độ tin cậy 0.75 < 0.8 nên sinh L05
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải có lý do L05
    assert any(ly_do["ma"] == "L05" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L05 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 6: OCR không có độ tin cậy (None) -> L05
def test_ocr_khong_co_do_tin_cay_sinh_L05_la_can_xem_lai():
    """OCR có do_tin_cay=None vẫn sinh L05 và xếp can_xem_lai."""
    # Tạo bản ghi OCR không có độ tin cậy
    ban_ghi = _ban_ghi_mau(nguon="ocr", do_tin_cay=None)
    # Gom lý do: thiếu độ tin cậy cũng bị coi là chưa chắc chắn
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải có lý do L05 cho các trường bắt buộc
    assert any(ly_do["ma"] == "L05" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L05 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 7: số CCCD chỉ có 11 chữ số -> L06
def test_so_cccd_11_chu_so_sinh_L06_la_can_xem_lai():
    """Số CCCD 11 chữ số sinh L06 và xếp can_xem_lai dù dữ liệu từ QR."""
    # Tạo bản ghi QR có số CCCD chỉ 11 chữ số
    ban_ghi = _ban_ghi_mau(so_cccd="00109000001")
    # Gom lý do: kiểm tra số CCCD sinh L06
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải có lý do L06
    assert any(ly_do["ma"] == "L06" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L06 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 8: ngày sinh 31/02 không tồn tại -> L07
def test_ngay_sinh_khong_ton_tai_sinh_L07_la_can_xem_lai():
    """Ngày sinh 31/02/2000 không tồn tại sinh L07 nên xếp can_xem_lai."""
    # Tạo bản ghi QR có ngày sinh không có thật
    ban_ghi = _ban_ghi_mau(ngay_sinh="31/02/2000")
    # Gom lý do: kiểm tra ngày sinh sinh L07
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải có lý do L07
    assert any(ly_do["ma"] == "L07" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L07 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 9: số CCCD không khớp giới tính -> L08
def test_cccd_khong_khop_gioi_tinh_sinh_L08_la_can_xem_lai():
    """CCCD Nam sinh 1990 nhưng ghi giới tính Nữ sinh L08 (quy ước chưa xác minh)."""
    # Tạo bản ghi QR hợp lệ nhưng đổi giới tính thành Nữ để lệch chữ số thứ 4
    ban_ghi = _ban_ghi_mau(gioi_tinh="Nữ")
    # Gom lý do theo cấu hình mặc định (bat_L08=True)
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải có lý do L08 do chữ số thứ 4 không khớp giới tính/thế kỷ
    assert any(ly_do["ma"] == "L08" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L08 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 10: họ tên có chữ số -> L11
def test_ho_ten_co_chu_so_sinh_L11_la_can_xem_lai():
    """Họ tên NGUYEN VAN A1 có chữ số sinh L11 nên xếp can_xem_lai."""
    # Tạo bản ghi QR có họ tên chứa chữ số
    ban_ghi = _ban_ghi_mau(ho_ten="NGUYEN VAN A1")
    # Gom lý do: chuẩn hóa họ tên sinh lý do L11
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải có lý do L11
    assert any(ly_do["ma"] == "L11" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L11 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 11: dữ liệu nhập tay chưa xác nhận -> L12
def test_nhap_tay_chua_xac_nhan_sinh_L12_la_can_xem_lai():
    """Dữ liệu nhập tay đủ trường nhưng chưa xác nhận sinh L12, xếp can_xem_lai."""
    # Tạo bản ghi nguồn tay, có nhập tay và chưa xác nhận
    ban_ghi = _ban_ghi_mau(nguon="tay", nhap_tay=True, da_xac_nhan=False)
    # Gom lý do: nhập tay chưa xác nhận sinh L12
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải có lý do L12
    assert any(ly_do["ma"] == "L12" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L12 nên phải xếp can_xem_lai
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# Cần xem lại ca 12: còn lý do cứng L06 thì xác nhận vẫn giữ can_xem_lai
def test_ly_do_cung_L06_van_can_xem_lai_du_da_xac_nhan():
    """Người dùng bấm xác nhận nhưng còn lý do cứng L06 thì vẫn can_xem_lai."""
    # Tạo bản ghi có số CCCD 11 chữ số nhưng đánh dấu đã xác nhận
    ban_ghi = _ban_ghi_mau(so_cccd="00109000001", da_xac_nhan=True)
    # Gom lý do: L06 là lý do cứng, phải sửa dữ liệu mới hết
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Phải còn lý do L06
    assert any(ly_do["ma"] == "L06" for ly_do in cac_ly_do)
    # Gọi phân loại theo cấu hình mặc định
    ket_qua = phan_loai(ban_ghi)
    # Còn lý do L06 thì không được lên chac_chan dù đã xác nhận
    assert ket_qua == "can_xem_lai"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "can_xem_lai"


# ======================= nhóm chua_ro =======================

# Chưa rõ ca 1: thiếu trường bắt buộc ho_ten, gom lý do sinh L01
def test_thieu_ho_ten_bat_buoc_sinh_L01_la_chua_ro():
    """Thiếu ho_ten là trường bắt buộc nên sinh L01 và xếp chua_ro."""
    # Tạo bản ghi QR giả nhưng cố tình bỏ trống họ tên
    ban_ghi = _ban_ghi_mau(ho_ten=None)
    # Gom lý do từ các bước kiểm tra (L01 cho ho_ten)
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Có đúng lý do L01 gắn với trường ho_ten
    assert any(
        ly_do["ma"] == "L01" and ly_do["truong"] == "ho_ten" for ly_do in cac_ly_do
    )
    # Gọi phân loại sau khi đã gom lý do
    ket_qua = phan_loai(ban_ghi)
    # Thiếu trường bắt buộc nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chua_ro"


# Chưa rõ ca 2: thiếu trường bắt buộc dù chưa gom lý do, phan_loai vẫn tự kiểm tra
def test_thieu_truong_bat_buoc_khong_co_ly_do_van_la_chua_ro():
    """Dù ly_do rỗng, phan_loai vẫn thấy thiếu trường bắt buộc và xếp chua_ro."""
    # Tạo bản ghi QR bị thiếu ho_ten, ly_do vẫn rỗng
    ban_ghi = _ban_ghi_mau(ho_ten="   ")
    # Gọi thẳng phân loại mà không gọi thu_thap_ly_do trước
    ket_qua = phan_loai(ban_ghi)
    # Hàm phải tự phát hiện trường bắt buộc là chuỗi toàn khoảng trắng
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chua_ro"


# Chưa rõ ca 3: thiếu so_cccd và ho_ten cùng lúc -> L01 cho cả hai trường
def test_thieu_so_cccd_va_ho_ten_cung_luc_la_chua_ro():
    """Thiếu hai trường bắt buộc so_cccd và ho_ten sinh hai lý do L01, xếp chua_ro."""
    # Tạo bản ghi thiếu ho_ten và so_cccd chỉ là khoảng trắng
    ban_ghi = _ban_ghi_mau(so_cccd="   ", ho_ten=None)
    # Gom lý do từ các bước kiểm tra
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Lấy tập tên trường của các lý do L01
    truong_L01 = {
        ly_do["truong"] for ly_do in cac_ly_do if ly_do["ma"] == "L01"
    }
    # Phải có đúng L01 cho cả so_cccd và ho_ten
    assert truong_L01 == {"so_cccd", "ho_ten"}
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # Thiếu trường bắt buộc nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chua_ro"


# Chưa rõ ca 4: thiếu ho_ten và so_cccd 11 chữ số -> ưu tiên chua_ro
def test_thieu_ho_ten_va_cccd_11_chu_so_uu_tien_chua_ro():
    """Có cả L01 và L06 thì quy tắc ưu tiên 1 phải xếp chua_ro."""
    # Tạo bản ghi thiếu ho_ten đồng thời số CCCD chỉ có 11 chữ số
    ban_ghi = _ban_ghi_mau(ho_ten=None, so_cccd="00109000001")
    # Gom lý do từ các bước kiểm tra
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Lấy tập mã lý do hiện có
    cac_ma = {ly_do["ma"] for ly_do in cac_ly_do}
    # Phải có cả L01 (thiếu trường) và L06 (số CCCD sai)
    assert {"L01", "L06"} <= cac_ma
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # L01 là lý do nặng nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chua_ro"


# Chưa rõ ca 5: bản ghi rỗng hoàn toàn không có dữ liệu nào
def test_ban_ghi_khong_co_du_lieu_nao_la_chua_ro():
    """Bản ghi không có dữ liệu ở bất kỳ trường nào thì xếp chua_ro."""
    # Tạo bản ghi chỉ có tên file, mọi trường dữ liệu đều None
    ban_ghi = BanGhi(ten_file="rong.jpg")
    # Gom lý do để kiểm tra L01 cho đủ 3 trường bắt buộc
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Lấy tập tên trường của các lý do L01
    truong_L01 = {
        ly_do["truong"] for ly_do in cac_ly_do if ly_do["ma"] == "L01"
    }
    # Cả 3 trường bắt buộc mặc định đều thiếu nên đều có L01
    assert truong_L01 == {"so_cccd", "ho_ten", "ngay_sinh"}
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # Không có dữ liệu nào nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chua_ro"


# Chưa rõ ca 6: file hỏng/sai định dạng/quá dung lượng -> L03
def test_ly_do_L03_file_hong_la_chua_ro():
    """Lý do L03 từ bước đọc file là lý do nặng nên xếp chua_ro."""
    # Tạo bản ghi đã có sẵn lý do L03 từ bước đọc file
    ban_ghi = _ban_ghi_mau(
        ly_do=[tao_ly_do("L03", None, "File hỏng, sai định dạng hoặc quá 5 MB")]
    )
    # Gom lý do: phải giữ nguyên lý do L03 cũ, không xóa
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # L03 vẫn còn trong danh sách lý do
    assert any(ly_do["ma"] == "L03" for ly_do in cac_ly_do)
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # L03 là lý do nặng nên phải xếp chua_ro dù dữ liệu khác hợp lệ
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chua_ro"


# Chưa rõ ca 7: không đọc được giấy tờ trong ảnh -> L02
def test_ly_do_L02_khong_doc_duoc_giay_to_la_chua_ro():
    """Lý do L02 từ bước đọc OCR là lý do nặng nên xếp chua_ro."""
    # Tạo bản ghi đã có sẵn lý do L02 từ bước đọc ảnh/OCR
    ban_ghi = _ban_ghi_mau(
        ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")]
    )
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # L02 là lý do nặng nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chua_ro"


# Chưa rõ ca 8: có ngoại lệ bất ngờ trong xử lý -> L13
def test_ly_do_L13_loi_xu_ly_la_chua_ro():
    """Lý do L13 do ngoại lệ bất ngờ là lý do nặng nên xếp chua_ro."""
    # Tạo bản ghi đã có sẵn lý do L13 từ bước xử lý ảnh
    ban_ghi = _ban_ghi_mau(
        ly_do=[tao_ly_do("L13", None, "Lỗi xử lý ảnh, hãy thử lại hoặc nhập tay")]
    )
    # Gọi phân loại
    ket_qua = phan_loai(ban_ghi)
    # L13 là lý do nặng nên phải xếp chua_ro
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
    # Trạng thái cũng được gán vào bản ghi
    assert ban_ghi.trang_thai == "chua_ro"


# Chưa rõ ca 9: đầu vào None không được làm sập, trả chua_ro an toàn
def test_phan_loai_none_tra_chua_ro_khong_sap():
    """phan_loai(None) trả chua_ro theo mặc định nghi ngờ, không ném lỗi."""
    # Gọi phân loại với bản ghi None
    ket_qua = phan_loai(None)
    # Không thể phân loại thì trả mặc định chua_ro
    assert ket_qua == "chua_ro"
    # Khẳng định rõ ca nghi ngờ không được rơi vào chac_chan
    assert ket_qua != "chac_chan"
