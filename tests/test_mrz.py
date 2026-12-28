# -*- coding: utf-8 -*-
"""Kiểm thử đọc MRZ hộ chiếu (G13.03) bằng pytest.

Chỉ dùng dữ liệu giả/công khai, không đọc ảnh, không gọi mạng.
Ví dụ chuẩn dùng trong test là hộ chiếu mẫu của ICAO 9303 (TD3), đối chiếu từ:
https://github.com/Arg0s1080/mrz (README, mục "Passport generator example
(ICAO9303 Specimen)"), truy cập ngày 28/12/2026:
    P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<
    L898902C36UTO7408122F1204159ZE184226B<<<<<10

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_mrz.py

Kết quả mong đợi: tất cả test passed.
"""

# Import hằng số và hàm cần kiểm thử từ module thuần core/mrz.py
from core.mrz import (
    THE_KY_NGAY_HET_HAN,
    doc_mrz,
    tinh_chu_so_kiem_tra,
)

# Hai dòng MRZ của hộ chiếu mẫu ICAO (dữ liệu công khai, không phải người thật)
MRZ_MAU = [
    # Dòng 1: loại P<, nước UTO, họ ERIKSSON, tên ANNA MARIA
    "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<",
    # Dòng 2: đủ 5 chữ số kiểm tra hợp lệ (6, 2, 9, 1, 0)
    "L898902C36UTO7408122F1204159ZE184226B<<<<<10",
]


# Hàm tiện ích dựng dòng 2 MRZ hợp lệ cho các ca biên (tự tính check digit)
def _tao_dong_2(
    so_ho_chieu: str = "AB1234567",
    quoc_tich: str = "UTO",
    ngay_sinh: str = "900101",
    gioi_tinh: str = "M",
    ngay_het_han: str = "300101",
    so_ca_nhan: str = "",
    kt_ca_nhan: str | None = None,
) -> str:
    """Dựng dòng 2 dài 44 ký tự có chữ số kiểm tra tính đúng theo chuẩn."""
    # Vùng số hộ chiếu 9 ký tự, thiếu thì điền '<'
    vung_so = so_ho_chieu.ljust(9, "<")[:9]
    # Chữ số kiểm tra số hộ chiếu
    kt_so = tinh_chu_so_kiem_tra(vung_so)
    # Chữ số kiểm tra ngày sinh
    kt_sinh = tinh_chu_so_kiem_tra(ngay_sinh)
    # Chữ số kiểm tra ngày hết hạn
    kt_het_han = tinh_chu_so_kiem_tra(ngay_het_han)
    # Vùng số cá nhân 14 ký tự, thiếu thì điền '<'
    vung_ca_nhan = so_ca_nhan.ljust(14, "<")[:14]
    # Chữ số kiểm tra số cá nhân (mặc định tính theo chuẩn)
    if kt_ca_nhan is None:
        # Tính bình thường
        kt_ca_nhan = tinh_chu_so_kiem_tra(vung_ca_nhan)
    # Chuỗi dùng tính chữ số kiểm tra tổng hợp (vị trí 1-10, 14-20, 22-43)
    # Lưu ý: KHÔNG gồm quốc tịch (11-13) và giới tính (21)
    phan_tong = (
        vung_so
        + kt_so
        + ngay_sinh
        + kt_sinh
        + ngay_het_han
        + kt_het_han
        + vung_ca_nhan
        + kt_ca_nhan
    )
    # Tính chữ số kiểm tra tổng hợp (vị trí 44)
    kt_tong = tinh_chu_so_kiem_tra(phan_tong)
    # Ghép đủ dòng 2 dài 44 ký tự theo đúng thứ tự các vị trí
    return (
        vung_so
        + kt_so
        + quoc_tich
        + ngay_sinh
        + kt_sinh
        + gioi_tinh
        + ngay_het_han
        + kt_het_han
        + vung_ca_nhan
        + kt_ca_nhan
        + kt_tong
    )


# Hàm tiện ích dựng dòng 1 MRZ chuẩn dài 44 ký tự
def _tao_dong_1(ho_ten: str = "NGUYEN<<VAN<AN", loai: str = "P<", nuoc: str = "UTO") -> str:
    """Dựng dòng 1 gồm loại giấy tờ + mã nước + họ tên điền '<' đến 44 ký tự."""
    # Phần họ tên dài 39 ký tự (vị trí 6-44)
    vung_ten = ho_ten.ljust(39, "<")[:39]
    # Ghép loại giấy tờ (2) + mã nước (3) + họ tên (39) = 44
    return loai + nuoc + vung_ten


# Hàm tiện ích thay một ký tự trong một dòng và trả về bản sao mới
def _thay_ky_tu(dong: str, vi_tri: int, ky_tu: str) -> str:
    """Thay ký tự tại vị trí vi_tri (tính từ 0) trong dòng MRZ."""
    # Cắt dòng thành 3 phần rồi ghép lại với ký tự mới
    return dong[:vi_tri] + ky_tu + dong[vi_tri + 1 :]


# Ca 1: hộ chiếu mẫu ICAO hợp lệ phải đọc đúng mọi trường và mọi check digit
def test_vi_du_icao_chuan_doc_dung_moi_truong():
    """Đối chiếu ví dụ công khai của ICAO: dữ liệu và 5 chữ số kiểm tra."""
    # Gọi hàm đọc với 2 dòng mẫu
    ket_qua = doc_mrz(MRZ_MAU)
    # Kết quả tổng thể phải hợp lệ và chắc chắn
    assert ket_qua["hop_le"] is True
    # Trạng thái cuối cùng là chac_chan
    assert ket_qua["trang_thai"] == "chac_chan"
    # Không có cảnh báo nào
    assert ket_qua["canh_bao"] == []
    # Loại giấy tờ là P<
    assert ket_qua["loai_giay_to"] == "P<"
    # Nước cấp
    assert ket_qua["nuoc_cap"] == "UTO"
    # Họ tách đúng
    assert ket_qua["ho"] == "ERIKSSON"
    # Tên gồm nhiều từ cách nhau bởi '<'
    assert ket_qua["ten"] == "ANNA MARIA"
    # Họ tên đầy đủ
    assert ket_qua["ho_ten"] == "ERIKSSON ANNA MARIA"
    # Số hộ chiếu
    assert ket_qua["so_ho_chieu"] == "L898902C3"
    # Quốc tịch
    assert ket_qua["quoc_tich"] == "UTO"
    # Ngày sinh YYMMDD 740812 -> 12/08/1974
    assert ket_qua["ngay_sinh"] == "12/08/1974"
    # Giới tính F -> Nữ
    assert ket_qua["gioi_tinh"] == "Nữ"
    # Ngày hết hạn 120415 -> 15/04/2012 theo hằng số thế kỷ 21
    assert ket_qua["ngay_het_han"] == "15/04/2012"
    # Số cá nhân
    assert ket_qua["so_ca_nhan"] == "ZE184226B"
    # Đủ 5 chữ số kiểm tra và đều hợp lệ
    assert ket_qua["kiem_tra"]["so_ho_chieu"] == {
        "mong_doi": "6",
        "thuc_te": "6",
        "hop_le": True,
    }
    # Chữ số kiểm tra ngày sinh
    assert ket_qua["kiem_tra"]["ngay_sinh"]["hop_le"] is True
    # Chữ số kiểm tra ngày hết hạn
    assert ket_qua["kiem_tra"]["ngay_het_han"]["hop_le"] is True
    # Chữ số kiểm tra số cá nhân
    assert ket_qua["kiem_tra"]["so_ca_nhan"]["hop_le"] is True
    # Chữ số kiểm tra tổng hợp
    assert ket_qua["kiem_tra"]["tong_hop"]["hop_le"] is True


# Ca 2: kiểm tra trực tiếp hàm tính chữ số kiểm tra với giá trị đã biết
def test_tinh_chu_so_kiem_tra_gia_tri_da_biet():
    """Hàm thuần phải cho đúng các chữ số kiểm tra của ví dụ ICAO."""
    # Số hộ chiếu L898902C3 -> 6
    assert tinh_chu_so_kiem_tra("L898902C3") == "6"
    # Ngày sinh 740812 -> 2
    assert tinh_chu_so_kiem_tra("740812") == "2"
    # Ngày hết hạn 120415 -> 9
    assert tinh_chu_so_kiem_tra("120415") == "9"
    # Chuỗi toàn ký tự điền -> 0
    assert tinh_chu_so_kiem_tra("<<<") == "0"


# Ca 3: sai chữ số kiểm tra số hộ chiếu -> Cần xem lại
def test_sai_kiem_tra_so_ho_chieu_can_xem_lai():
    """Đổi chữ số kiểm tra số hộ chiếu phải bị cảnh báo và Cần xem lại."""
    # Dòng 2 mới: vị trí 10 (chỉ số 9) đổi từ '6' thành '5'
    dong_2 = _thay_ky_tu(MRZ_MAU[1], 9, "5")
    # Đọc MRZ với dòng 2 đã sửa
    ket_qua = doc_mrz([MRZ_MAU[0], dong_2])
    # Trạng thái phải là can_xem_lai (không phải chua_ro)
    assert ket_qua["trang_thai"] == "can_xem_lai"
    # Chi tiết chữ số kiểm tra số hộ chiếu báo sai
    assert ket_qua["kiem_tra"]["so_ho_chieu"]["hop_le"] is False
    # Phải có cảnh báo
    assert any("số hộ chiếu" in cau for cau in ket_qua["canh_bao"])


# Ca 4: sai chữ số kiểm tra ngày sinh -> Cần xem lại
def test_sai_kiem_tra_ngay_sinh_can_xem_lai():
    """Đổi chữ số kiểm tra ngày sinh phải bị cảnh báo và Cần xem lại."""
    # Vị trí 20 trên dòng 2 (chỉ số 19) đổi từ '2' thành '3'
    dong_2 = _thay_ky_tu(MRZ_MAU[1], 19, "3")
    # Đọc MRZ
    ket_qua = doc_mrz([MRZ_MAU[0], dong_2])
    # Xếp vào Cần xem lại
    assert ket_qua["trang_thai"] == "can_xem_lai"
    # Chi tiết ngày sinh báo sai
    assert ket_qua["kiem_tra"]["ngay_sinh"]["hop_le"] is False


# Ca 5: sai chữ số kiểm tra ngày hết hạn -> Cần xem lại
def test_sai_kiem_tra_ngay_het_han_can_xem_lai():
    """Đổi chữ số kiểm tra ngày hết hạn phải bị cảnh báo và Cần xem lại."""
    # Vị trí 28 trên dòng 2 (chỉ số 27) đổi từ '9' thành '8'
    dong_2 = _thay_ky_tu(MRZ_MAU[1], 27, "8")
    # Đọc MRZ
    ket_qua = doc_mrz([MRZ_MAU[0], dong_2])
    # Xếp vào Cần xem lại
    assert ket_qua["trang_thai"] == "can_xem_lai"
    # Chi tiết ngày hết hạn báo sai
    assert ket_qua["kiem_tra"]["ngay_het_han"]["hop_le"] is False


# Ca 6: sai chữ số kiểm tra số cá nhân -> Cần xem lại
def test_sai_kiem_tra_so_ca_nhan_can_xem_lai():
    """Đổi chữ số kiểm tra số cá nhân phải bị cảnh báo và Cần xem lại."""
    # Vị trí 43 trên dòng 2 (chỉ số 42) đổi từ '1' thành '2'
    dong_2 = _thay_ky_tu(MRZ_MAU[1], 42, "2")
    # Đọc MRZ
    ket_qua = doc_mrz([MRZ_MAU[0], dong_2])
    # Xếp vào Cần xem lại
    assert ket_qua["trang_thai"] == "can_xem_lai"
    # Chi tiết số cá nhân báo sai
    assert ket_qua["kiem_tra"]["so_ca_nhan"]["hop_le"] is False


# Ca 7: chỉ sai chữ số kiểm tra tổng hợp -> Cần xem lại
def test_sai_kiem_tra_tong_hop_can_xem_lai():
    """Đổi chữ số kiểm tra tổng hợp cuối dòng 2 phải vào Cần xem lại."""
    # Vị trí 44 trên dòng 2 (chỉ số 43) đổi từ '0' thành '1'
    dong_2 = _thay_ky_tu(MRZ_MAU[1], 43, "1")
    # Đọc MRZ
    ket_qua = doc_mrz([MRZ_MAU[0], dong_2])
    # Xếp vào Cần xem lại
    assert ket_qua["trang_thai"] == "can_xem_lai"
    # Bốn chữ số đầu vẫn đúng, chỉ chữ số tổng hợp sai
    assert ket_qua["kiem_tra"]["tong_hop"]["hop_le"] is False
    # Kiểm tra số hộ chiếu vẫn đúng
    assert ket_qua["kiem_tra"]["so_ho_chieu"]["hop_le"] is True


# Ca 8: số cá nhân để trống, chữ số kiểm tra có thể là '<' hoặc '0'
def test_so_ca_nhan_rong_chap_nhan_kiem_tra_rong_hoac_khong():
    """Số cá nhân toàn '<' chấp nhận chữ số kiểm tra '<' hoặc '0'."""
    # Dựng dòng 2 không có số cá nhân và chữ số kiểm tra là '<'
    dong_2_rong = _tao_dong_2(so_ca_nhan="", kt_ca_nhan="<")
    # Ghép với dòng 1 chuẩn
    ket_qua = doc_mrz([_tao_dong_1(), dong_2_rong])
    # Vẫn hợp lệ và chắc chắn
    assert ket_qua["trang_thai"] == "chac_chan"
    # Số cá nhân trả None khi rỗng
    assert ket_qua["so_ca_nhan"] is None
    # Chi tiết chữ số kiểm tra số cá nhân hợp lệ
    assert ket_qua["kiem_tra"]["so_ca_nhan"]["hop_le"] is True
    # Dựng dòng 2 không có số cá nhân và chữ số kiểm tra là '0'
    dong_2_khong = _tao_dong_2(so_ca_nhan="", kt_ca_nhan="0")
    # Đọc thử
    ket_qua_khong = doc_mrz([_tao_dong_1(), dong_2_khong])
    # Cũng phải hợp lệ
    assert ket_qua_khong["trang_thai"] == "chac_chan"


# Ca 9: các ký tự giới tính M/F/X/< quy đổi đúng tiếng Việt
def test_quy_doi_gioi_tinh_m_f_x_rong():
    """Thay ký tự giới tính (vị trí 21) phải đổi đúng Nam/Nữ/Khác/None."""
    # Bảng kỳ vọng: ký tự MRZ -> nhãn tiếng Việt (None nếu '<')
    bang_ky_vong = {"M": "Nam", "F": "Nữ", "X": "Khác", "<": None}
    # Lặp qua từng cặp ký tự và nhãn
    for ky_tu, nhan in bang_ky_vong.items():
        # Chỉ đổi giới tính, không ảnh hưởng chữ số kiểm tra (giới tính không tham gia)
        dong_2 = _thay_ky_tu(MRZ_MAU[1], 20, ky_tu)
        # Đọc MRZ
        ket_qua = doc_mrz([MRZ_MAU[0], dong_2])
        # Nhãn giới tính phải khớp
        assert ket_qua["gioi_tinh"] == nhan
        # Vẫn hợp lệ vì giới tính không nằm trong chữ số kiểm tra
        assert ket_qua["trang_thai"] == "chac_chan"


# Ca 10: biên năm sinh 00 và 99 theo quy tắc thế kỷ
def test_bien_nam_sinh_00_va_99():
    """Năm sinh 00 -> 2000, 99 -> 1999 khi năm hiện tại là 2026."""
    # Năm sinh 00/01/01 với năm hiện tại 2026 -> 01/01/2000
    dong_2_00 = _tao_dong_2(ngay_sinh="000101")
    # Đọc MRZ truyền năm hiện tại cố định để test không phụ thuộc ngày chạy
    ket_qua_00 = doc_mrz([_tao_dong_1(), dong_2_00], nam_hien_tai=2026)
    # Ngày sinh quy đổi đúng thế kỷ 21
    assert ket_qua_00["ngay_sinh"] == "01/01/2000"
    # Năm sinh 99/12/31 lớn hơn 26 -> thế kỷ trước (1999)
    dong_2_99 = _tao_dong_2(ngay_sinh="991231")
    # Đọc MRZ với cùng năm hiện tại
    ket_qua_99 = doc_mrz([_tao_dong_1(), dong_2_99], nam_hien_tai=2026)
    # Ngày sinh phải là 31/12/1999
    assert ket_qua_99["ngay_sinh"] == "31/12/1999"


# Ca 11: biên năm hết hạn 00 và 99 theo hằng số THE_KY_NGAY_HET_HAN
def test_bien_nam_het_han_00_va_99():
    """Ngày hết hạn luôn dùng hằng số THE_KY_NGAY_HET_HAN (2000 + YY)."""
    # Xác nhận hằng số có tên rõ ràng đúng 2000
    assert THE_KY_NGAY_HET_HAN == 2000
    # Ngày hết hạn 00/01/01 -> năm 2000
    dong_2_00 = _tao_dong_2(ngay_sinh="900101", ngay_het_han="000101")
    # Đọc MRZ
    ket_qua_00 = doc_mrz([_tao_dong_1(), dong_2_00])
    # Đúng ngày 01/01/2000
    assert ket_qua_00["ngay_het_han"] == "01/01/2000"
    # Ngày hết hạn 99/12/31 -> năm 2099
    dong_2_99 = _tao_dong_2(ngay_sinh="900101", ngay_het_han="991231")
    # Đọc MRZ
    ket_qua_99 = doc_mrz([_tao_dong_1(), dong_2_99])
    # Đúng ngày 31/12/2099
    assert ket_qua_99["ngay_het_han"] == "31/12/2099"


# Ca 12: ngày sinh không có trên lịch -> chua_ro
def test_ngay_sinh_khong_hop_le_chua_ro():
    """Tháng 13 hoặc ngày 32 phải báo lỗi và xếp chua_ro."""
    # Đổi ngày sinh trên dòng 2 mẫu thành tháng 13 (741332)
    dong_2 = MRZ_MAU[1][:13] + "741332" + MRZ_MAU[1][19:]
    # Đọc MRZ
    ket_qua = doc_mrz([MRZ_MAU[0], dong_2])
    # Xếp vào chưa rõ
    assert ket_qua["trang_thai"] == "chua_ro"
    # Không quy đổi được ngày sinh
    assert ket_qua["ngay_sinh"] is None
    # Có cảnh báo về ngày sinh
    assert any("Ngày sinh" in cau for cau in ket_qua["canh_bao"])


# Ca 13: ngày hết hạn không có trên lịch -> chua_ro
def test_ngay_het_han_khong_hop_le_chua_ro():
    """Ngày hết hạn tháng 00 phải báo lỗi và xếp chua_ro."""
    # Đổi ngày hết hạn thành 120015 (tháng 00)
    dong_2 = MRZ_MAU[1][:21] + "120015" + MRZ_MAU[1][27:]
    # Đọc MRZ
    ket_qua = doc_mrz([MRZ_MAU[0], dong_2])
    # Xếp vào chưa rõ
    assert ket_qua["trang_thai"] == "chua_ro"
    # Không quy đổi được ngày hết hạn
    assert ket_qua["ngay_het_han"] is None


# Ca 14: sai độ dài dòng -> chua_ro, không ném ngoại lệ
def test_sai_do_dai_dong_chua_ro():
    """Dòng ngắn hơn 44 ký tự phải trả lỗi cấu trúc, không ném ngoại lệ."""
    # Bỏ 1 ký tự cuối của dòng 2
    ket_qua = doc_mrz([MRZ_MAU[0], MRZ_MAU[1][:-1]])
    # Không hợp lệ
    assert ket_qua["hop_le"] is False
    # Xếp vào chưa rõ
    assert ket_qua["trang_thai"] == "chua_ro"
    # Không có dữ liệu đọc được
    assert ket_qua["so_ho_chieu"] is None
    # Có cảnh báo độ dài
    assert any("44" in cau for cau in ket_qua["canh_bao"])


# Ca 15: sai số dòng -> chua_ro
def test_sai_so_dong_chua_ro():
    """Chỉ có 1 dòng hoặc 3 dòng phải báo lỗi cấu trúc."""
    # Chỉ truyền 1 dòng
    ket_qua_mot = doc_mrz([MRZ_MAU[0]])
    # Xếp vào chưa rõ
    assert ket_qua_mot["trang_thai"] == "chua_ro"
    # Không hợp lệ
    assert ket_qua_mot["hop_le"] is False
    # Truyền 3 dòng
    ket_qua_ba = doc_mrz(MRZ_MAU + [MRZ_MAU[0]])
    # Xếp vào chưa rõ
    assert ket_qua_ba["trang_thai"] == "chua_ro"


# Ca 16: ký tự lạ trong MRZ -> chua_ro
def test_ky_tu_khong_hop_le_chua_ro():
    """Ký tự '*' ngoài A-Z, 0-9, '<' phải bị từ chối."""
    # Chèn ký tự '*' vào cuối dòng 1
    dong_1 = MRZ_MAU[0][:-1] + "*"
    # Đọc MRZ
    ket_qua = doc_mrz([dong_1, MRZ_MAU[1]])
    # Xếp vào chưa rõ
    assert ket_qua["trang_thai"] == "chua_ro"
    # Không hợp lệ
    assert ket_qua["hop_le"] is False


# Ca 17: đầu vào rỗng/None/sai kiểu không làm chương trình sập
def test_dau_vao_rong_hoac_sai_kieu_chua_ro():
    """None, rỗng, số nguyên phải trả chua_ro thay vì ném ngoại lệ."""
    # Lặp qua các đầu vào không hợp lệ
    for dau_vao in (None, [], "", 123):
        # Gọi hàm đọc
        ket_qua = doc_mrz(dau_vao)
        # Luôn trả trạng thái chưa rõ
        assert ket_qua["trang_thai"] == "chua_ro"
        # Không hợp lệ
        assert ket_qua["hop_le"] is False
        # Có cảnh báo để hiển thị
        assert ket_qua["canh_bao"]


# Ca 18: loại giấy tờ không phải P -> chua_ro
def test_loai_giay_to_khong_phai_p_chua_ro():
    """Đổi ký tự đầu dòng 1 thành 'I' phải báo không phải hộ chiếu."""
    # Đổi ký tự đầu từ 'P' thành 'I'
    dong_1 = _thay_ky_tu(MRZ_MAU[0], 0, "I")
    # Đọc MRZ
    ket_qua = doc_mrz([dong_1, MRZ_MAU[1]])
    # Xếp vào chưa rõ
    assert ket_qua["trang_thai"] == "chua_ro"
    # Không hợp lệ
    assert ket_qua["hop_le"] is False
    # Có cảnh báo loại giấy tờ
    assert any("P" in cau for cau in ket_qua["canh_bao"])


# Ca 19: nhận chuỗi 2 dòng cách nhau xuống dòng, chữ thường, có khoảng trắng
def test_nhan_chuoi_nhieu_dong_va_chuan_hoa_chu_thuong():
    """Chuỗi 2 dòng, chữ thường và khoảng trắng thừa vẫn đọc đúng."""
    # Ghép 2 dòng mẫu thành một chuỗi, cố ý viết thường và thêm khoảng trắng
    chuoi = "  " + MRZ_MAU[0].lower() + "  \n  " + MRZ_MAU[1].lower() + " \n"
    # Đọc MRZ từ chuỗi
    ket_qua = doc_mrz(chuoi)
    # Vẫn đọc đúng và chắc chắn
    assert ket_qua["trang_thai"] == "chac_chan"
    # Số hộ chiếu vẫn đúng
    assert ket_qua["so_ho_chieu"] == "L898902C3"
