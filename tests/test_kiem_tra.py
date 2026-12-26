# -*- coding: utf-8 -*-
"""Kiểm thử các hàm kiểm tra dữ liệu và chuẩn hóa cho G10.01 bằng pytest.

Phạm vi: kiem_tra_so_cccd, kiem_tra_ngay_sinh, chuan_hoa_gioi_tinh,
chuan_hoa_ho_ten theo docs/CLASSIFICATION_RULES.md và docs/HUONG_DAN_G7.md.
Mỗi hàm có đủ ca đúng, ca sai, ca biên và ca lạ.

Chỉ dùng dữ liệu giả; không đọc ảnh, không gọi mạng, không sửa config.py.
Riêng tuổi 14-120 là CẤU HÌNH THỬ truyền qua tham số cau_hinh, không phải
cấu hình mặc định; có thêm ca dùng cấu hình mặc định đọc từ config.py.

Lưu ý L08: quy ước ý nghĩa các chữ số trong số CCCD chưa được xác minh với
văn bản chính thức.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_kiem_tra.py

Kết quả mong đợi: 49 passed.
"""

# Thư viện chuẩn để tạo dạng Unicode tổ hợp (NFD) phục vụ ca kiểm thử
import unicodedata

# Kiểu ngày của thư viện chuẩn để cố định "hôm nay" khi kiểm tra ngày sinh
from datetime import date

# Đọc cấu hình mặc định thật từ config.py để có ca kiểm tra ngưỡng tuổi mặc định
from config import CAU_HINH

# Hai hàm chuẩn hóa giới tính và họ tên cần kiểm thử (G7.03-G7.04)
from core.normalize import chuan_hoa_gioi_tinh, chuan_hoa_ho_ten

# Hai hàm kiểm tra số CCCD và ngày sinh cần kiểm thử (G7.01-G7.02)
from core.validators import kiem_tra_ngay_sinh, kiem_tra_so_cccd

# Câu báo lỗi chuẩn khi giới tính không nhận ra (theo docs/HUONG_DAN_G7.md)
THONG_BAO_GIOI_TINH_LA = "Không nhận ra giới tính (chỉ nhận Nam hoặc Nữ)"

# Ngày giả cố định để kết quả kiểm tra ngày sinh không phụ thuộc ngày chạy máy
HOM_NAY_THU = date(2026, 12, 26)

# CẤU HÌNH THỬ tuổi 14-120: chỉ truyền vào tham số, KHÔNG sửa config.py
CAU_HINH_THU_TUOI_14_120 = {"tuoi_toi_thieu": 14, "tuoi_toi_da": 120}


# ======================= kiem_tra_so_cccd =======================

# Ca đúng: đủ 12 chữ số ASCII, giữ nguyên số 0 ở đầu
def test_kiem_tra_so_cccd_du_12_chu_so_hop_le():
    """Số CCCD giả 12 chữ số hợp lệ thì không có lý do lỗi."""
    # Số CCCD giả bắt đầu bằng 00 để thấy không bị mất số 0 đầu
    so_cccd = "001090000001"
    # Gọi hàm kiểm tra số CCCD
    ket_qua = kiem_tra_so_cccd(so_cccd)
    # Hợp lệ thì danh sách lý do phải rỗng
    assert ket_qua == []


# Ca đúng: khoảng trắng/xuống dòng ở hai đầu được bỏ trước khi kiểm tra
def test_kiem_tra_so_cccd_khoang_trang_hai_dau_van_hop_le():
    """Số CCCD đúng 12 chữ số nhưng có khoảng trắng thừa hai đầu vẫn hợp lệ."""
    # Bao số CCCD giả bằng khoảng trắng và ký tự xuống dòng
    so_cccd = "  001090000001 \n"
    # Gọi hàm kiểm tra số CCCD
    ket_qua = kiem_tra_so_cccd(so_cccd)
    # Sau khi bỏ khoảng trắng hai đầu, số vẫn đủ 12 chữ số nên hợp lệ
    assert ket_qua == []


# Ca sai: chỉ có 11 chữ số thì báo thiếu
def test_kiem_tra_so_cccd_11_chu_so_bao_thieu():
    """Số CCCD 11 chữ số phải báo đúng câu thiếu chữ số trong đặc tả."""
    # Số giả cố tình chỉ có 11 chữ số
    so_cccd = "12345678901"
    # Gọi hàm kiểm tra số CCCD
    ket_qua = kiem_tra_so_cccd(so_cccd)
    # So khớp đúng câu lý do mẫu trong docs/HUONG_DAN_G7.md
    assert ket_qua == ["Số CCCD chỉ có 11 chữ số"]


# Ca sai: có 13 chữ số thì báo thừa
def test_kiem_tra_so_cccd_13_chu_so_bao_thua():
    """Số CCCD 13 chữ số phải báo đúng câu thừa chữ số trong đặc tả."""
    # Số giả cố tình có 13 chữ số
    so_cccd = "1234567890123"
    # Gọi hàm kiểm tra số CCCD
    ket_qua = kiem_tra_so_cccd(so_cccd)
    # So khớp đúng câu lý do mẫu trong docs/HUONG_DAN_G7.md
    assert ket_qua == ["Số CCCD có 13 chữ số, cần đúng 12 chữ số"]


# Ca sai: vừa thiếu chữ số vừa có chữ cái thì trả đủ hai lý do
def test_kiem_tra_so_cccd_vua_thieu_chu_so_vua_co_chu_cai_tra_du_hai_ly_do():
    """Số CCCD có 11 chữ số và một chữ cái phải trả cả lý do thiếu lẫn ký tự lạ."""
    # Chuỗi giả gồm 11 chữ số và 1 chữ cái a
    so_cccd = "12345678901a"
    # Gọi hàm kiểm tra số CCCD
    ket_qua = kiem_tra_so_cccd(so_cccd)
    # Đủ 2 lý do theo đúng thứ tự trong đặc tả
    assert ket_qua == [
        "Số CCCD chỉ có 11 chữ số",
        "Số CCCD có ký tự không phải số",
    ]


# Ca sai: đủ 12 chữ số nhưng có khoảng trắng ở giữa
def test_kiem_tra_so_cccd_co_khoang_trang_giua_bao_ky_tu_khong_phai_so():
    """Khoảng trắng ở giữa không được chấp nhận dù vẫn đủ 12 chữ số."""
    # Chuỗi giả có 12 chữ số nhưng chèn khoảng trắng ở giữa
    so_cccd = "001 090 000 001"
    # Gọi hàm kiểm tra số CCCD
    ket_qua = kiem_tra_so_cccd(so_cccd)
    # Đủ 12 chữ số nên chỉ báo có ký tự không phải số
    assert ket_qua == ["Số CCCD có ký tự không phải số"]


# Ca sai: có dấu gạch ngang (ký tự lạ) dù đủ 12 chữ số
def test_kiem_tra_so_cccd_co_dau_gach_ngang_bao_ky_tu_khong_phai_so():
    """Dấu gạch ngang trong số CCCD bị coi là ký tự không phải số."""
    # Chuỗi giả có 12 chữ số nhưng chèn dấu gạch ngang
    so_cccd = "001-090-000-001"
    # Gọi hàm kiểm tra số CCCD
    ket_qua = kiem_tra_so_cccd(so_cccd)
    # Đủ 12 chữ số nên chỉ báo có ký tự không phải số
    assert ket_qua == ["Số CCCD có ký tự không phải số"]


# Ca lạ: chữ số Unicode toàn chiều rộng không phải chữ số ASCII 0-9
def test_kiem_tra_so_cccd_chu_so_unicode_khong_hop_le():
    """Chữ số Unicode không khớp regex ^[0-9]{12}$ nên phải bị báo lỗi."""
    # Đổi từng chữ số ASCII của số hợp lệ sang chữ số full-width Unicode
    so_unicode = "".join(chr(0xFF10 + int(chu_so)) for chu_so in "001090000001")
    # Gọi hàm kiểm tra số CCCD
    ket_qua = kiem_tra_so_cccd(so_unicode)
    # Phải có câu báo ký tự không phải số (không bắt buộc khớp số câu còn lại)
    assert "Số CCCD có ký tự không phải số" in ket_qua


# Ca biên: None nghĩa là thiếu dữ liệu, trả rỗng để L01 xử lý
def test_kiem_tra_so_cccd_none_tra_rong_de_L01_xu_ly():
    """None không phải là số sai mà là thiếu trường, nên trả danh sách rỗng."""
    # Gọi hàm với đầu vào None
    ket_qua = kiem_tra_so_cccd(None)
    # Trả rỗng để phần kiểm tra trường bắt buộc sinh L01
    assert ket_qua == []


# Ca biên: chuỗi rỗng và toàn khoảng trắng cũng coi như thiếu dữ liệu
def test_kiem_tra_so_cccd_rong_hoac_toan_khoang_trang_tra_rong():
    """Chuỗi rỗng/toàn khoảng trắng trả rỗng để L01 xử lý, không báo L06."""
    # Kiểm tra lần lượt chuỗi rỗng và chuỗi toàn khoảng trắng
    for so_cccd in ("", "   \t\n"):
        # Gọi hàm kiểm tra số CCCD
        ket_qua = kiem_tra_so_cccd(so_cccd)
        # Cả hai trường hợp đều trả danh sách rỗng
        assert ket_qua == []


# Ca lạ: đầu vào kiểu số nguyên không được làm sập chương trình
def test_kiem_tra_so_cccd_khong_phai_chuoi_tra_loi_khong_sap():
    """Số CCCD kiểu số nguyên bị từ chối bằng câu lý do rõ ràng, không ném lỗi."""
    # Truyền số nguyên thay vì chuỗi (còn có thể làm mất số 0 đầu nếu tự đổi kiểu)
    ket_qua = kiem_tra_so_cccd(123456789012)
    # Phải báo đúng câu lý do dành cho đầu vào không phải chuỗi
    assert ket_qua == ["Số CCCD phải là chuỗi 12 chữ số"]


# ======================= kiem_tra_ngay_sinh =======================

# Ca đúng: ngày sinh hợp lệ khi dùng CẤU HÌNH THỬ tuổi 14-120
def test_kiem_tra_ngay_sinh_hop_le_voi_cau_hinh_thu_14_120():
    """Ngày sinh 15/03/1990 hợp lệ với CẤU HÌNH THỬ tuổi 14-120."""
    # Gọi hàm kiểm tra với ngày giả cố định và cấu hình thử
    ket_qua = kiem_tra_ngay_sinh("15/03/1990", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Hợp lệ nên không có lý do lỗi
    assert ket_qua == []


# Ca đúng: ngày 29/02 của năm nhuận là ngày có thật
def test_kiem_tra_ngay_sinh_29_02_nam_nhuan_hop_le():
    """Ngày 29/02/1996 tồn tại vì 1996 là năm nhuận."""
    # Gọi hàm kiểm tra ngày nhuận hợp lệ
    ket_qua = kiem_tra_ngay_sinh("29/02/1996", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Hợp lệ nên không có lý do lỗi
    assert ket_qua == []


# Ca sai: 29/02 của năm không nhuận không tồn tại
def test_kiem_tra_ngay_sinh_29_02_nam_khong_nhuan_bao_khong_ton_tai():
    """Ngày 29/02/2023 không tồn tại vì 2023 không chia hết cho 4."""
    # Gọi hàm kiểm tra ngày không có thật
    ket_qua = kiem_tra_ngay_sinh("29/02/2023", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo đúng câu ngày không tồn tại trong lịch
    assert ket_qua == ["Ngày sinh không tồn tại trong lịch"]


# Ca sai: ngày 31/02 không tồn tại
def test_kiem_tra_ngay_sinh_31_02_bao_khong_ton_tai():
    """Ngày 31/02/2000 không tồn tại trong lịch dù năm 2000 là năm nhuận."""
    # Gọi hàm kiểm tra ngày 31 tháng 2
    ket_qua = kiem_tra_ngay_sinh("31/02/2000", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo ngày không tồn tại trong lịch
    assert ket_qua == ["Ngày sinh không tồn tại trong lịch"]


# Ca sai: tháng 13 không tồn tại
def test_kiem_tra_ngay_sinh_thang_13_bao_khong_ton_tai():
    """Tháng 13 vượt khỏi khoảng 1-12 nên ngày không tồn tại."""
    # Gọi hàm kiểm tra ngày có tháng 13
    ket_qua = kiem_tra_ngay_sinh("15/13/1990", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo ngày không tồn tại trong lịch
    assert ket_qua == ["Ngày sinh không tồn tại trong lịch"]


# Ca sai: sai định dạng yyyy-mm-dd
def test_kiem_tra_ngay_sinh_sai_dinh_dang_yyyy_mm_dd():
    """Chuỗi theo định dạng yyyy-mm-dd không đúng dd/mm/yyyy."""
    # Gọi hàm với chuỗi sai định dạng
    ket_qua = kiem_tra_ngay_sinh("1990-03-15", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo đúng câu sai định dạng
    assert ket_qua == ["Ngày sinh không đúng định dạng dd/mm/yyyy"]


# Ca sai: thiếu số 0 ở đầu ngày/tháng
def test_kiem_tra_ngay_sinh_sai_dinh_dang_thieu_so_0_dau():
    """Chuỗi 1/3/1990 không đủ 2 chữ số cho ngày và tháng."""
    # Gọi hàm với chuỗi thiếu số 0 ở đầu
    ket_qua = kiem_tra_ngay_sinh("1/3/1990", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo đúng câu sai định dạng
    assert ket_qua == ["Ngày sinh không đúng định dạng dd/mm/yyyy"]


# Ca lạ: chữ số Unicode (Ả Rập) không phải chữ số ASCII
def test_kiem_tra_ngay_sinh_chu_so_unicode_bao_sai_dinh_dang():
    """Chữ số Unicode không khớp regex chữ số ASCII nên bị coi là sai định dạng."""
    # Chuỗi giả dùng chữ số Ả Rập biểu diễn ngày 15/03/1990
    ngay_unicode = "١٥/٠٣/١٩٩٠"
    # Gọi hàm kiểm tra ngày sinh
    ket_qua = kiem_tra_ngay_sinh(ngay_unicode, HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo sai định dạng dd/mm/yyyy
    assert ket_qua == ["Ngày sinh không đúng định dạng dd/mm/yyyy"]


# Ca sai: ngày sinh ở tương lai so với ngày giả cố định
def test_kiem_tra_ngay_sinh_tuong_lai_bi_tu_choi():
    """Ngày sau HOM_NAY_THU một ngày bị coi là ở tương lai."""
    # Sinh ngày 27/12/2026 trong khi hôm nay giả định là 26/12/2026
    ket_qua = kiem_tra_ngay_sinh("27/12/2026", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo đúng câu ngày sinh ở tương lai
    assert ket_qua == ["Ngày sinh ở tương lai"]


# Ca biên với CẤU HÌNH THỬ 14-120: vừa tròn 14 tuổi vào đúng sinh nhật
def test_kiem_tra_ngay_sinh_bien_14_tuoi_dung_sinh_nhat_hop_le():
    """Sinh ngày 26/12/2012 thì đến 26/12/2026 vừa đủ 14 tuổi, hợp lệ."""
    # Gọi hàm với ngày vừa đủ tuổi tối thiểu 14 của cấu hình thử
    ket_qua = kiem_tra_ngay_sinh("26/12/2012", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Đúng biên tối thiểu nên hợp lệ
    assert ket_qua == []


# Ca biên với CẤU HÌNH THỬ 14-120: chưa tới sinh nhật 14 tuổi
def test_kiem_tra_ngay_sinh_bien_13_tuoi_chua_sinh_nhat_bi_tu_choi():
    """Sinh ngày 27/12/2012 thì đến 26/12/2026 mới 13 tuổi, bị từ chối."""
    # Gọi hàm với ngày chỉ thiếu 1 ngày nữa mới đủ 14 tuổi
    ket_qua = kiem_tra_ngay_sinh("27/12/2012", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo tuổi 13 nằm ngoài khoảng 14-120 của cấu hình thử
    assert ket_qua == ["Tuổi 13 nằm ngoài khoảng cho phép (14 đến 120)"]


# Ca biên với CẤU HÌNH THỬ 14-120: đúng 120 tuổi
def test_kiem_tra_ngay_sinh_bien_120_tuoi_hop_le():
    """Sinh ngày 26/12/1906 thì đến 26/12/2026 vừa đủ 120 tuổi, hợp lệ."""
    # Gọi hàm với ngày đúng biên tối đa 120 của cấu hình thử
    ket_qua = kiem_tra_ngay_sinh("26/12/1906", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Đúng biên tối đa nên hợp lệ
    assert ket_qua == []


# Ca biên với CẤU HÌNH THỬ 14-120: 121 tuổi thì vượt tối đa
def test_kiem_tra_ngay_sinh_bien_121_tuoi_bi_tu_choi():
    """Sinh ngày 25/12/1905 thì đến 26/12/2026 đã 121 tuổi, bị từ chối."""
    # Gọi hàm với ngày vượt tuổi tối đa 120 đúng 1 tuổi
    ket_qua = kiem_tra_ngay_sinh("25/12/1905", HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải báo tuổi 121 nằm ngoài khoảng 14-120 của cấu hình thử
    assert ket_qua == ["Tuổi 121 nằm ngoài khoảng cho phép (14 đến 120)"]


# Ca dùng CẤU HÌNH MẶC ĐỊNH đọc từ config.py (không truyền cau_hinh)
def test_kiem_tra_ngay_sinh_bien_theo_cau_hinh_mac_dinh_doc_tu_config():
    """Không truyền cau_hinh thì hàm lấy ngưỡng tuổi mặc định từ config.py."""
    # Lấy tuổi tối thiểu mặc định từ CAU_HINH vừa import từ config.py
    tuoi_toi_thieu = CAU_HINH["tuoi_toi_thieu"]
    # Lấy tuổi tối đa mặc định từ CAU_HINH vừa import từ config.py
    tuoi_toi_da = CAU_HINH["tuoi_toi_da"]
    # Tạo ngày sinh có tuổi đúng bằng biên tối thiểu mặc định tại HOM_NAY_THU
    ngay_dung_min = date(
        HOM_NAY_THU.year - tuoi_toi_thieu, HOM_NAY_THU.month, HOM_NAY_THU.day
    )
    # Tạo ngày sinh có tuổi đúng bằng biên tối đa mặc định tại HOM_NAY_THU
    ngay_dung_max = date(
        HOM_NAY_THU.year - tuoi_toi_da, HOM_NAY_THU.month, HOM_NAY_THU.day
    )
    # Tạo ngày sinh vượt tuổi tối đa mặc định đúng 1 tuổi
    ngay_vuot_max = date(
        HOM_NAY_THU.year - tuoi_toi_da - 1, HOM_NAY_THU.month, HOM_NAY_THU.day
    )
    # Không truyền cau_hinh để hàm tự đọc CAU_HINH trong config.py
    assert kiem_tra_ngay_sinh(ngay_dung_min.strftime("%d/%m/%Y"), HOM_NAY_THU) == []
    # Ngày đúng biên tối đa mặc định cũng phải hợp lệ
    assert kiem_tra_ngay_sinh(ngay_dung_max.strftime("%d/%m/%Y"), HOM_NAY_THU) == []
    # Ngày vượt tối đa 1 tuổi phải báo đúng câu theo ngưỡng mặc định trong config.py
    assert kiem_tra_ngay_sinh(ngay_vuot_max.strftime("%d/%m/%Y"), HOM_NAY_THU) == [
        f"Tuổi {tuoi_toi_da + 1} nằm ngoài khoảng cho phép "
        f"({tuoi_toi_thieu} đến {tuoi_toi_da})"
    ]


# Ca biên: None, rỗng, toàn khoảng trắng là thiếu dữ liệu, không phải L07
def test_kiem_tra_ngay_sinh_none_rong_toan_khoang_trang_tra_rong():
    """Ngày sinh chưa có giá trị thì trả rỗng để phần thiếu trường sinh L01."""
    # Kiểm tra lần lượt None, chuỗi rỗng và chuỗi toàn khoảng trắng
    for ngay_sinh in (None, "", "   \t\n"):
        # Gọi hàm kiểm tra ngày sinh
        ket_qua = kiem_tra_ngay_sinh(ngay_sinh, HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
        # Cả ba trường hợp đều trả danh sách rỗng
        assert ket_qua == []


# Ca lạ: đầu vào kiểu số nguyên bị coi là sai định dạng, không làm sập
def test_kiem_tra_ngay_sinh_kieu_so_bao_sai_dinh_dang():
    """Ngày sinh kiểu số nguyên không phải chuỗi nên báo sai định dạng."""
    # Truyền số nguyên 15031990 thay vì chuỗi dd/mm/yyyy
    ket_qua = kiem_tra_ngay_sinh(15031990, HOM_NAY_THU, CAU_HINH_THU_TUOI_14_120)
    # Phải trả câu sai định dạng, không ném ngoại lệ
    assert ket_qua == ["Ngày sinh không đúng định dạng dd/mm/yyyy"]


# ======================= chuan_hoa_gioi_tinh =======================

# Ca đúng: Nam viết hoa/thường hoặc có khoảng trắng thừa vẫn nhận đúng
def test_chuan_hoa_gioi_tinh_nam_va_cac_bien_the_dac_ta():
    """Các biến thể hoa/thường và khoảng trắng của Nam đều trả về Nam."""
    # Chỉ thử các biến thể của chính chữ Nam, không thử bí danh ngoài yêu cầu
    cac_cach_ghi_nam = ("Nam", "nam", "NAM", "  nam  ")
    # Kiểm tra lần lượt từng cách ghi
    for chuoi in cac_cach_ghi_nam:
        # Gọi hàm chuẩn hóa giới tính
        ket_qua = chuan_hoa_gioi_tinh(chuoi)
        # Mọi cách ghi đều phải trả "Nam" và không có lý do lỗi
        assert ket_qua == ("Nam", [])


# Ca đúng: Nữ viết hoa/thường hoặc có khoảng trắng thừa vẫn nhận đúng
def test_chuan_hoa_gioi_tinh_nu_va_cac_bien_the_dac_ta():
    """Các biến thể hoa/thường và khoảng trắng của Nữ đều trả về Nữ."""
    # Chỉ thử các biến thể của chính chữ Nữ, không thử bí danh ngoài yêu cầu
    cac_cach_ghi_nu = ("Nữ", "nữ", "NỮ", "  nữ  ")
    # Kiểm tra lần lượt từng cách ghi
    for chuoi in cac_cach_ghi_nu:
        # Gọi hàm chuẩn hóa giới tính
        ket_qua = chuan_hoa_gioi_tinh(chuoi)
        # Mọi cách ghi đều phải trả "Nữ" và không có lý do lỗi
        assert ket_qua == ("Nữ", [])


# Ca biên: chữ Nữ ở dạng Unicode tổ hợp (NFD) phải được chuẩn hóa về NFC
def test_chuan_hoa_gioi_tinh_nu_dang_nfd_duoc_chuan_hoa():
    """Chuỗi Nữ dạng tổ hợp (NFD) phải chuẩn hóa về NFC rồi nhận ra là Nữ."""
    # Tạo chuỗi Nữ dạng tổ hợp bằng thư viện chuẩn unicodedata
    chuoi_nfd = unicodedata.normalize("NFD", "Nữ")
    # Gọi hàm chuẩn hóa giới tính
    ket_qua = chuan_hoa_gioi_tinh(chuoi_nfd)
    # Phải trả "Nữ" dạng dựng sẵn và không có lý do lỗi
    assert ket_qua == ("Nữ", [])


# Ca sai: giá trị "Khác" không nhận ra
def test_chuan_hoa_gioi_tinh_gia_tri_khac_khong_nhan_ra():
    """Giá trị Khác không nằm trong tập Nam/Nữ nên trả None kèm lý do."""
    # Gọi hàm với giá trị không nhận ra
    ket_qua = chuan_hoa_gioi_tinh("Khác")
    # Phải trả None và đúng câu báo lỗi in hoa/thường như đặc tả
    assert ket_qua == (None, [THONG_BAO_GIOI_TINH_LA])


# Ca lạ: chuỗi "Nam Nữ" cùng lúc không nhận ra
def test_chuan_hoa_gioi_tinh_nam_nu_cung_luc_khong_nhan_ra():
    """Chuỗi chứa cả Nam lẫn Nữ không phải giá trị hợp lệ."""
    # Gọi hàm với chuỗi mơ hồ
    ket_qua = chuan_hoa_gioi_tinh("Nam Nữ")
    # Phải trả None kèm đúng câu báo lỗi
    assert ket_qua == (None, [THONG_BAO_GIOI_TINH_LA])


# Ca lạ: chuỗi chữ số không nhận ra
def test_chuan_hoa_gioi_tinh_chuoi_so_khong_nhan_ra():
    """Chuỗi toàn chữ số không nhận ra là giới tính."""
    # Gọi hàm với chuỗi "123"
    ket_qua = chuan_hoa_gioi_tinh("123")
    # Phải trả None kèm đúng câu báo lỗi
    assert ket_qua == (None, [THONG_BAO_GIOI_TINH_LA])


# Ca biên: None, rỗng, toàn khoảng trắng là thiếu dữ liệu
def test_chuan_hoa_gioi_tinh_none_rong_toan_khoang_trang_tra_rong():
    """Thiếu giới tính thì trả (None, []) để phần thiếu trường xử lý L01."""
    # Kiểm tra lần lượt None, chuỗi rỗng và chuỗi toàn khoảng trắng
    for gioi_tinh in (None, "", "  \t\n "):
        # Gọi hàm chuẩn hóa giới tính
        ket_qua = chuan_hoa_gioi_tinh(gioi_tinh)
        # Cả ba trường hợp đều trả None và không có lý do lỗi
        assert ket_qua == (None, [])


# Ca lạ: đầu vào không phải chuỗi báo lỗi rõ ràng, không làm sập
def test_chuan_hoa_gioi_tinh_khong_phai_chuoi_tra_loi_khong_sap():
    """Giới tính kiểu số nguyên bị từ chối bằng câu báo lỗi riêng."""
    # Truyền số nguyên 123 thay vì chuỗi
    ket_qua = chuan_hoa_gioi_tinh(123)
    # Phải trả None kèm câu "Giới tính phải là chuỗi"
    assert ket_qua == (None, ["Giới tính phải là chuỗi"])


# ======================= chuan_hoa_ho_ten =======================

# Ca đúng: bỏ khoảng trắng thừa và viết hoa chữ cái đầu mỗi từ
def test_chuan_hoa_ho_ten_bo_khoang_trang_thua_va_viet_hoa_dau_tu():
    """Họ tên thường được đưa về dạng chuẩn Nguyễn Văn An."""
    # Chuỗi giả có khoảng trắng thừa ở đầu, giữa và cuối
    ho_ten = "  nguyễn   văn   an "
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Tên đã chuẩn hóa và không có lý do lỗi
    assert ket_qua == ("Nguyễn Văn An", [])


# Ca đúng: tên viết hoa toàn bộ được đưa về đúng dạng
def test_chuan_hoa_ho_ten_chu_hoa_toan_bo_dua_ve_dung_dang():
    """Tên viết hoa toàn bộ có dấu tiếng Việt được đưa về viết hoa đầu từ."""
    # Chuỗi giả viết hoa toàn bộ
    ho_ten = "NGUYỄN VĂN AN"
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Kết quả đúng dạng và không có lý do lỗi
    assert ket_qua == ("Nguyễn Văn An", [])


# Ca biên: tên dạng Unicode tổ hợp (NFD) phải được chuẩn hóa về NFC
def test_chuan_hoa_ho_ten_dang_nfd_dua_ve_nfc():
    """Tên dạng tổ hợp (NFD) phải trả về dạng dựng sẵn (NFC) giữ nguyên dấu."""
    # Tạo tên dạng NFD bằng thư viện chuẩn unicodedata
    ho_ten_nfd = unicodedata.normalize("NFD", "Nguyễn Văn An")
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten_nfd)
    # Kết quả phải là chuỗi NFC "Nguyễn Văn An" và không có lý do lỗi
    assert ket_qua == ("Nguyễn Văn An", [])


# Ca biên: tab và xuống dòng giữa các từ được gộp thành một dấu cách
def test_chuan_hoa_ho_ten_tab_xuong_dong_gop_thanh_mot_dau_cach():
    """Khoảng trắng, tab, xuống dòng thừa đều được gộp thành một dấu cách."""
    # Chuỗi giả trộn tab, xuống dòng và nhiều dấu cách
    ho_ten = "\tNguyễn\n Văn  An "
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Tên gọn đúng dạng và không có lý do lỗi
    assert ket_qua == ("Nguyễn Văn An", [])


# Ca đúng: giữ nguyên dấu tiếng Việt và chữ đ
def test_chuan_hoa_ho_ten_giu_dau_tieng_viet_chu_d():
    """Chữ đ và các dấu tiếng Việt phải được giữ nguyên, không bị mất dấu."""
    # Tên giả viết thường có chữ đ ở đầu họ
    ho_ten = "đặng thị hà"
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Kết quả viết hoa đầu từ, giữ nguyên dấu, không có lý do lỗi
    assert ket_qua == ("Đặng Thị Hà", [])


# Ca đúng: dấu gạch ngang là ký tự hợp lệ trong họ tên
def test_chuan_hoa_ho_ten_chap_nhan_dau_gach_ngang():
    """Dấu gạch ngang nằm trong tập ký tự hợp lệ theo L11."""
    # Tên giả có dấu gạch ngang
    ho_ten = "lê-thị hoa"
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Viết hoa đầu từ sau gạch ngang và không báo lý do lỗi
    assert ket_qua == ("Lê-Thị Hoa", [])


# Ca đúng: dấu chấm là ký tự hợp lệ trong họ tên
def test_chuan_hoa_ho_ten_chap_nhan_dau_cham():
    """Dấu chấm nằm trong tập ký tự hợp lệ theo L11."""
    # Tên giả có dấu chấm ở cuối
    ho_ten = "Nguyễn Văn A."
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Giữ dấu chấm, đúng dạng và không có lý do lỗi
    assert ket_qua == ("Nguyễn Văn A.", [])


# Ca sai mềm: tên có chữ số sinh lý do nhưng vẫn trả tên đã chuẩn hóa
def test_chuan_hoa_ho_ten_co_chu_so_tra_ly_do_va_van_giu_ten():
    """Họ tên có chữ số vẫn trả tên để người dùng thấy và sửa, kèm lý do."""
    # Tên giả lấy từ bộ ca bắt buộc của đặc tả
    ho_ten = "NGUYEN VAN A1"
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Trả tên đã viết hoa đầu từ kèm đúng lý do có chữ số
    assert ket_qua == ("Nguyen Van A1", ["Họ tên có chữ số"])


# Ca sai mềm: tên có ký tự lạ @ sinh lý do nhưng vẫn trả tên
def test_chuan_hoa_ho_ten_co_ky_tu_la_tra_ly_do_va_van_giu_ten():
    """Họ tên có ký tự @ vẫn trả tên đã chuẩn hóa kèm lý do ký tự lạ."""
    # Tên giả có ký tự @ và khoảng trắng thừa
    ho_ten = "  nguyễn   văn   @an "
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Kết quả đúng ví dụ mẫu trong docs/HUONG_DAN_G7.md
    assert ket_qua == ("Nguyễn Văn @An", ["Họ tên có ký tự lạ"])


# Ca sai mềm: dấu gạch dưới là ký tự lạ
def test_chuan_hoa_ho_ten_co_gach_duoi_bao_ky_tu_la():
    """Dấu gạch dưới không nằm trong tập ký tự hợp lệ nên báo ký tự lạ."""
    # Tên giả nối các từ bằng dấu gạch dưới
    ho_ten = "Nguyễn_Văn_An"
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Giữ nguyên tên để người dùng sửa và báo đúng lý do ký tự lạ
    assert ket_qua == ("Nguyễn_Văn_An", ["Họ tên có ký tự lạ"])


# Ca sai mềm: vừa có chữ số vừa có ký tự lạ thì trả đủ hai lý do
def test_chuan_hoa_ho_ten_vua_chu_so_vua_ky_tu_la_tra_du_hai_ly_do():
    """Thứ tự lý do cố định: chữ số trước, ký tự lạ sau."""
    # Tên giả lấy từ ví dụ mẫu trong docs/HUONG_DAN_G7.md
    ho_ten = "nguyễn văn a1!"
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Tên đã chuẩn hóa kèm đủ hai lý do đúng thứ tự
    assert ket_qua == ("Nguyễn Văn A1!", ["Họ tên có chữ số", "Họ tên có ký tự lạ"])


# Ca lạ: emoji là ký tự lạ ngoài tập chữ cái/gạch ngang/dấu chấm
def test_chuan_hoa_ho_ten_co_emoji_bao_ky_tu_la():
    """Emoji không phải chữ cái nên bị báo là ký tự lạ, không làm sập."""
    # Tên giả có một emoji
    ho_ten = "Nguyễn Văn 😀"
    # Gọi hàm chuẩn hóa họ tên
    ket_qua = chuan_hoa_ho_ten(ho_ten)
    # Vẫn trả tên đã chuẩn hóa kèm lý do ký tự lạ
    assert ket_qua == ("Nguyễn Văn 😀", ["Họ tên có ký tự lạ"])


# Ca biên: None, rỗng, toàn khoảng trắng là thiếu dữ liệu
def test_chuan_hoa_ho_ten_none_rong_toan_khoang_trang_tra_rong():
    """Thiếu họ tên thì trả (None, []) để phần thiếu trường sinh L01."""
    # Kiểm tra lần lượt None, chuỗi rỗng và chuỗi toàn khoảng trắng
    for ho_ten in (None, "", "   \t\n"):
        # Gọi hàm chuẩn hóa họ tên
        ket_qua = chuan_hoa_ho_ten(ho_ten)
        # Cả ba trường hợp đều trả None và không có lý do lỗi
        assert ket_qua == (None, [])


# Ca lạ: đầu vào không phải chuỗi báo lỗi rõ ràng, không làm sập
def test_chuan_hoa_ho_ten_khong_phai_chuoi_tra_loi_khong_sap():
    """Họ tên kiểu số nguyên bị từ chối bằng câu báo lỗi riêng."""
    # Truyền số nguyên 123 thay vì chuỗi
    ket_qua = chuan_hoa_ho_ten(123)
    # Phải trả None kèm câu "Họ tên phải là chuỗi"
    assert ket_qua == (None, ["Họ tên phải là chuỗi"])
