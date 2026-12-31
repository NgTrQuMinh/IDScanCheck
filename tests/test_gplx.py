# -*- coding: utf-8 -*-
"""Kiểm thử tách trường giấy phép lái xe (G13.04) bằng pytest.

Phạm vi: hàm thuần tach_truong_gplx trong core/ocr.py (chưa nối pipeline).
- Chỉ dùng dòng OCR GIẢ, số giấy phép và họ tên đều bịa rõ ràng:
  số "GIA-000001", họ tên "NGUYEN VAN GIA", "TRAN THI MAU".
- Bộ nhãn GPLX trong core/ocr.py là GIẢ ĐỊNH, chưa đối chiếu mẫu/bố cục
  giấy phép lái xe thật; test chỉ kiểm tra logic với bộ nhãn đó.
- Không đọc ảnh, không gọi mạng, không tạo dữ liệu trong data/samples/.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_gplx.py

Kết quả mong đợi: tất cả test passed.
"""

# Import hằng số và hàm cần kiểm thử từ core/ocr.py
from core.ocr import NHAN_GPLX, TRUONG_GPLX, tach_truong_gplx

# 5 khóa trường GPLX luôn có trong kết quả
CAC_TRUONG_GPLX = (
    "so_giay_phep",
    "ho_ten",
    "ngay_sinh",
    "hang",
    "ngay_het_han",
)

# 5 dòng OCR giả đầy đủ, nhãn tiếng Việt, độ tin cậy đều trên ngưỡng 0.8
DONG_GPLX_DAY_DU = [
    # Số giấy phép giả, không theo quy tắc thật nào
    {"text": "Số giấy phép: GIA-000001", "do_tin_cay": 0.95},
    # Họ tên giả
    {"text": "Họ tên: NGUYEN VAN GIA", "do_tin_cay": 0.94},
    # Ngày sinh giả
    {"text": "Ngày sinh: 01/02/1990", "do_tin_cay": 0.93},
    # Hạng giả định
    {"text": "Hạng: B2", "do_tin_cay": 0.92},
    # Ngày hết hạn giả
    {"text": "Ngày hết hạn: 01/02/2032", "do_tin_cay": 0.91},
]


# Hàm tiện ích tạo một dòng OCR giả với độ tin cậy cho trước
def _dong(text, diem=0.95):
    """Trả dict một dòng OCR giả theo cấu trúc của sap_xep_dong."""
    # Nếu không truyền độ tin cậy thì bỏ hẳn khóa để thử trường hợp thiếu
    if diem is None:
        # Dòng chỉ có chữ
        return {"text": text}
    # Dòng có đủ chữ và độ tin cậy
    return {"text": text, "do_tin_cay": diem}


# ======================= Ca đầy đủ và hợp lệ =======================

# Ca đúng: đủ 5 trường, đúng dạng chung, đủ tin cậy -> không có trường chưa chắc
def test_du_5_truong_hop_le_tra_dict_day_du():
    """5 dòng giả hợp lệ phải trả đúng 5 giá trị và không có cảnh báo."""
    # Gọi hàm tách trường với danh sách dòng giả
    ket_qua = tach_truong_gplx(DONG_GPLX_DAY_DU)

    # Giá trị từng trường đúng như dòng OCR (khoảng trắng đã gộp, hạng in hoa)
    assert ket_qua["so_giay_phep"] == "GIA-000001"
    assert ket_qua["ho_ten"] == "NGUYEN VAN GIA"
    assert ket_qua["ngay_sinh"] == "01/02/1990"
    assert ket_qua["hang"] == "B2"
    assert ket_qua["ngay_het_han"] == "01/02/2032"
    # Không trường nào bị coi là chưa chắc
    assert ket_qua["truong_chua_chac"] == []
    # Không có cảnh báo nào
    assert ket_qua["canh_bao"] == []
    # Độ tin cậy từng trường được lưu đúng
    assert ket_qua["do_tin_cay_truong"] == {
        "so_giay_phep": 0.95,
        "ho_ten": 0.94,
        "ngay_sinh": 0.93,
        "hang": 0.92,
        "ngay_het_han": 0.91,
    }


# Ca đúng: đầu vào là tuple thay vì list vẫn được chấp nhận
def test_dau_vao_tuple_van_tach_duoc():
    """Tuple các dòng OCR giả phải cho kết quả giống list."""
    # Đổi danh sách mẫu thành tuple
    ket_qua = tach_truong_gplx(tuple(DONG_GPLX_DAY_DU))

    # Vẫn tách đủ 5 trường
    assert ket_qua["so_giay_phep"] == "GIA-000001"
    assert ket_qua["hang"] == "B2"
    # Không có trường chưa chắc
    assert ket_qua["truong_chua_chac"] == []


# Ca đúng: nhãn tiếng Anh, ngày dạng -, ., thiếu số 0 đầu, hạng chữ thường
def test_nhan_tieng_anh_va_dinh_dang_ngay_khac():
    """Nhãn tiếng Anh và định dạng ngày -, . phải được chuẩn hóa về dd/mm/yyyy."""
    # Các dòng OCR giả với nhãn khác và định dạng khác
    cac_dong = [
        # Nhãn "No." viết tắt
        _dong("No. GIA/000001"),
        # Nhãn "Full name"
        _dong("Full name: TRAN THI MAU"),
        # Ngày sinh dạng 1-2-1990 (thiếu số 0 và dùng gạch nối)
        _dong("DOB: 1-2-1990"),
        # Hạng viết chữ thường
        _dong("Class: c1"),
        # Ngày hết hạn dạng 01.02.2032 (dùng dấu chấm)
        _dong("Valid until: 01.02.2032"),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Ngày được đưa về dạng dd/mm/yyyy
    assert ket_qua["ngay_sinh"] == "01/02/1990"
    assert ket_qua["ngay_het_han"] == "01/02/2032"
    # Hạng được đổi sang chữ in hoa
    assert ket_qua["hang"] == "C1"
    # Họ tên và số giấy phép giữ nguyên nội dung sau nhãn
    assert ket_qua["ho_ten"] == "TRAN THI MAU"
    assert ket_qua["so_giay_phep"] == "GIA/000001"
    # Không còn trường chưa chắc
    assert ket_qua["truong_chua_chac"] == []


# Ca đúng: nhãn không dấu, viết thường, khoảng trắng thừa vẫn nhận diện
def test_nhan_khong_dau_khoang_trang_thua_van_doc_duoc():
    """Nhãn không dấu/chữ thường và khoảng trắng thừa phải được chuẩn hóa."""
    # Các dòng OCR giả thiếu dấu và thừa khoảng trắng
    cac_dong = [
        _dong("  so   giay   phep :  GIA-000002  "),
        _dong("  ho   ten :  NGUYEN   VAN   GIA  "),
        _dong("  ngay   sinh :  02/03/1991  "),
        _dong("  hang :  b1  "),
        _dong("  ngay   het   han :  02/03/2033  "),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Khoảng trắng giữa chữ được gộp còn một khoảng trắng
    assert ket_qua["so_giay_phep"] == "GIA-000002"
    assert ket_qua["ho_ten"] == "NGUYEN VAN GIA"
    # Hạng chữ thường đổi thành chữ in hoa
    assert ket_qua["hang"] == "B1"
    # Không trường nào chưa chắc
    assert ket_qua["truong_chua_chac"] == []


# Ca đúng: ngày 29/02 năm nhuận hợp lệ
def test_ngay_29_02_nam_nhuan_hop_le():
    """Ngày 29/02/2024 (năm nhuận) phải được chấp nhận."""
    # Chỉ cần dòng ngày sinh, các trường khác thiếu sẽ vào chua_chac
    ket_qua = tach_truong_gplx([_dong("Ngày sinh: 29/02/2024")])

    # Ngày hợp lệ được giữ đúng dạng
    assert ket_qua["ngay_sinh"] == "29/02/2024"
    # Trường ngày sinh không nằm trong danh sách chưa chắc
    assert "ngay_sinh" not in ket_qua["truong_chua_chac"]


# Ca nhãn bị dính chữ/thiếu dấu hoặc có cả tiếng Anh vẫn nhận diện đúng
def test_nhan_dinh_chu_va_song_ngu_van_tach_duoc():
    """Nhãn dính chữ (Hoten, Ngaysinh, Hang/Class...) vẫn tách đủ 5 trường."""
    # Các dòng giả lập OCR dính chữ và nhãn song ngữ
    cac_dong = [
        _dong("So/No: GIA-000003"),
        _dong("Hoten: NGUYEN VAN GIA"),
        _dong("Ngaysinh: 03/04/1992"),
        _dong("Hang/Class: b2"),
        _dong("Ngayht/Han/Expiration date: 03.04.2032"),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)
    # Giá trị được chuẩn hóa đúng
    assert ket_qua["so_giay_phep"] == "GIA-000003"
    assert ket_qua["ho_ten"] == "NGUYEN VAN GIA"
    assert ket_qua["ngay_sinh"] == "03/04/1992"
    assert ket_qua["hang"] == "B2"
    assert ket_qua["ngay_het_han"] == "03/04/2032"
    # Không trường nào bị coi là chưa chắc
    assert ket_qua["truong_chua_chac"] == []


# Ca nhãn khác trên thẻ (Ngày cấp, Nơi cư trú, Quốc tịch) không bị nhận nhầm
def test_nhan_khac_tren_the_khong_bi_nham_sang_truong_gplx():
    """Ngày cấp/Date of issue, Nơi cư trú, Quốc tịch không sinh giá trị GPLX."""
    # Các dòng chỉ có nhãn không thuộc 5 trường GPLX
    cac_dong = [
        _dong("Ngày cấp/Date of issue: 05/06/2020"),
        _dong("Nơi cư trú/Address: GIA"),
        _dong("Quốc tịch/Nationality: GIA"),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)
    # Không trường nào bị nhận nhầm, đặc biệt ngày cấp không thành ngày hết hạn
    assert all(ket_qua[ten_truong] is None for ten_truong in CAC_TRUONG_GPLX)
    assert "ngay_het_han" in ket_qua["truong_chua_chac"]


# Ca chữ "Số" trong "Số lượng" không bị nhận nhầm là nhãn số giấy phép
def test_tu_so_trong_cau_khac_khong_bi_nhan_la_so_giay_phep():
    """Chỉ nhãn Số/No đứng đầu hoặc Số giấy phép mới là nhãn số giấy phép."""
    # Gọi hàm tách trường với dòng "Số lượng: 02"
    ket_qua = tach_truong_gplx([_dong("Số lượng: 02")])
    # Không nhận nhầm thành số giấy phép
    assert ket_qua["so_giay_phep"] is None
    assert "so_giay_phep" in ket_qua["truong_chua_chac"]


# ======================= Thiếu trường và độ tin cậy =======================

# Ca thiếu trường: trường vắng mặt phải None và nằm trong truong_chua_chac
def test_thieu_truong_de_none_va_ghi_truong_chua_chac():
    """Chỉ có 2 trường thì 3 trường còn lại phải None + cảnh báo thiếu."""
    # Chỉ cung cấp số giấy phép và hạng
    cac_dong = [
        _dong("Số giấy phép: GIA-000001"),
        _dong("Hạng: B2"),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Hai trường có mặt được tách
    assert ket_qua["so_giay_phep"] == "GIA-000001"
    assert ket_qua["hang"] == "B2"
    # Ba trường thiếu phải để None
    assert ket_qua["ho_ten"] is None
    assert ket_qua["ngay_sinh"] is None
    assert ket_qua["ngay_het_han"] is None
    # Và phải được ghi vào danh sách trường chưa chắc
    assert ket_qua["truong_chua_chac"] == ["ho_ten", "ngay_sinh", "ngay_het_han"]
    # Có cảnh báo cho từng trường thiếu
    assert len(ket_qua["canh_bao"]) == 3
    # Đều nói rõ không tìm thấy
    assert all("Không tìm thấy" in canh_bao for canh_bao in ket_qua["canh_bao"])


# Ca độ tin cậy dưới ngưỡng mặc định 0.8: để None, không đoán
def test_do_tin_cay_duoi_nguong_de_none_va_canh_bao():
    """Trường có độ tin cậy 0.79 dưới ngưỡng 0.8 phải để None kèm cảnh báo."""
    # Dòng họ tên có độ tin cậy thấp hơn ngưỡng mặc định
    cac_dong = list(DONG_GPLX_DAY_DU)
    # Gán lại độ tin cậy thấp cho dòng họ tên (dòng thứ hai)
    cac_dong[1] = {"text": "Họ tên: NGUYEN VAN GIA", "do_tin_cay": 0.79}
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Trường họ tên phải None
    assert ket_qua["ho_ten"] is None
    # Các trường khác vẫn tách bình thường
    assert ket_qua["so_giay_phep"] == "GIA-000001"
    assert ket_qua["hang"] == "B2"
    # Họ tên nằm trong danh sách chưa chắc
    assert ket_qua["truong_chua_chac"] == ["ho_ten"]
    # Cảnh báo nêu ngưỡng 0.80
    assert any("0.80" in canh_bao for canh_bao in ket_qua["canh_bao"])
    # Không lưu độ tin cậy cho trường đã để None
    assert "ho_ten" not in ket_qua["do_tin_cay_truong"]


# Ca thiếu độ tin cậy (không có khóa hoặc None): coi là không chắc
def test_thieu_do_tin_cay_de_none():
    """Dòng không có độ tin cậy hoặc độ tin cậy None phải để None."""
    # Dòng hạng thiếu hẳn khóa do_tin_cay, dòng ngày sinh có None
    cac_dong = list(DONG_GPLX_DAY_DU)
    # Bỏ khóa độ tin cậy ở dòng hạng (dòng thứ tư)
    cac_dong[3] = _dong("Hạng: B2", diem=None)
    # Đặt độ tin cậy None ở dòng ngày sinh (dòng thứ ba)
    cac_dong[2] = {"text": "Ngày sinh: 01/02/1990", "do_tin_cay": None}
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Cả hai trường không chắc phải None
    assert ket_qua["hang"] is None
    assert ket_qua["ngay_sinh"] is None
    # Và đều có trong danh sách trường chưa chắc
    assert ket_qua["truong_chua_chac"] == ["ngay_sinh", "hang"]


# Ca truyền ngưỡng khác qua tham số cau_hinh
def test_truyen_nguong_qua_cau_hinh():
    """Ngưỡng truyền qua cau_hinh được áp dụng thay cho mặc định 0.8."""
    # Dòng họ tên có độ tin cậy 0.6
    cac_dong = list(DONG_GPLX_DAY_DU)
    # Gán độ tin cậy 0.6 cho dòng họ tên
    cac_dong[1] = {"text": "Họ tên: NGUYEN VAN GIA", "do_tin_cay": 0.6}
    # Hạ ngưỡng xuống 0.5 thì 0.6 phải đủ tin cậy
    ket_qua = tach_truong_gplx(cac_dong, cau_hinh={"nguong_tin_cay_ocr": 0.5})

    # Họ tên được chấp nhận
    assert ket_qua["ho_ten"] == "NGUYEN VAN GIA"
    # Độ tin cậy lưu đúng giá trị đọc được
    assert ket_qua["do_tin_cay_truong"]["ho_ten"] == 0.6
    # Không còn trường chưa chắc
    assert ket_qua["truong_chua_chac"] == []


# Ca cau_hinh sai kiểu/giá trị: quay về ngưỡng mặc định trong config
def test_cau_hinh_khong_hop_le_quay_ve_mac_dinh():
    """cau_hinh sai kiểu hoặc ngưỡng ngoài 0..1 phải quay về mặc định."""
    # Dòng họ tên có độ tin cậy 0.79 (dưới mặc định 0.8)
    cac_dong = list(DONG_GPLX_DAY_DU)
    # Gán độ tin cậy 0.79 cho dòng họ tên
    cac_dong[1] = {"text": "Họ tên: NGUYEN VAN GIA", "do_tin_cay": 0.79}
    # Truyền cấu hình sai kiểu và ngưỡng vô lý
    ket_qua = tach_truong_gplx(cac_dong, cau_hinh={"nguong_tin_cay_ocr": 5})

    # Phải áp dụng lại ngưỡng mặc định 0.8 nên 0.79 bị loại
    assert ket_qua["ho_ten"] is None
    # Trường họ tên vào danh sách chưa chắc
    assert ket_qua["truong_chua_chac"] == ["ho_ten"]


# ======================= Dữ liệu sai dạng / không chắc =======================

# Ca ngày sinh và ngày hết hạn không có thật trên lịch
def test_ngay_khong_hop_le_de_none_va_canh_bao():
    """Ngày 31/02 và 29/02 năm không nhuận phải None kèm cảnh báo."""
    # Hai dòng ngày đều không hợp lệ
    cac_dong = [
        _dong("Ngày sinh: 31/02/1990"),
        _dong("Ngày hết hạn: 29/02/2029"),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Cả hai ngày phải để None
    assert ket_qua["ngay_sinh"] is None
    assert ket_qua["ngay_het_han"] is None
    # Hai trường đều nằm trong danh sách chưa chắc
    assert "ngay_sinh" in ket_qua["truong_chua_chac"]
    assert "ngay_het_han" in ket_qua["truong_chua_chac"]
    # Có cảnh báo nói rõ không phải ngày hợp lệ cho cả hai trường
    assert (
        sum("không phải ngày hợp lệ" in canh_bao for canh_bao in ket_qua["canh_bao"])
        == 2
    )


# Ca số giấy phép sai dạng chung (không có chữ số, hoặc có ký tự lạ)
def test_so_giay_phep_sai_dang_chung_de_none():
    """Số giấy phép không có chữ số hoặc chứa ký tự lạ phải để None."""
    # Trường hợp không có chữ số nào
    ket_qua_khong_so = tach_truong_gplx([_dong("Số giấy phép: GIA-KHONG-CO-SO")])
    # Phải để None và ghi chưa chắc
    assert ket_qua_khong_so["so_giay_phep"] is None
    assert "so_giay_phep" in ket_qua_khong_so["truong_chua_chac"]
    # Cảnh báo dạng chung
    assert any("không đúng dạng chung" in canh_bao for canh_bao in ket_qua_khong_so["canh_bao"])

    # Trường hợp có ký tự lạ ngoài chữ, số và vài dấu phân cách
    ket_qua_ky_tu_la = tach_truong_gplx([_dong("Số giấy phép: GIA@000001")])
    # Phải để None
    assert ket_qua_ky_tu_la["so_giay_phep"] is None
    # Và ghi chưa chắc
    assert "so_giay_phep" in ket_qua_ky_tu_la["truong_chua_chac"]


# Ca họ tên chứa chữ số hoặc ký tự lạ -> không chắc, để None
def test_ho_ten_sai_dang_chung_de_none():
    """Họ tên chứa chữ số hoặc ký tự lạ phải để None kèm cảnh báo."""
    # Họ tên giả cố tình có số và ký tự lạ
    ket_qua = tach_truong_gplx(
        [
            _dong("Họ tên: NGUYEN VAN 2"),
            _dong("Họ tên: NGUYEN @ GIA"),
        ]
    )

    # Không đoán giá trị nào, phải để None
    assert ket_qua["ho_ten"] is None
    # Có trong danh sách chưa chắc
    assert "ho_ten" in ket_qua["truong_chua_chac"]
    # Cảnh báo nêu dạng chung (và không bị mâu thuẫn vì cả hai đều sai dạng)
    assert any("không đúng dạng chung" in canh_bao for canh_bao in ket_qua["canh_bao"])


# Ca hạng sai dạng chung: để None + cảnh báo chưa đối chiếu danh sách chính thức
def test_hang_sai_dang_chung_de_none_va_ghi_chua_doi_chieu():
    """Hạng có ký tự lạ hoặc chỉ toàn số phải None kèm ghi chú chưa đối chiếu."""
    # "B2!!!" có ký tự lạ; "12345" toàn số
    ket_qua_ky_tu_la = tach_truong_gplx([_dong("Hạng: B2!!!")])
    # Phải None và có trong danh sách chưa chắc
    assert ket_qua_ky_tu_la["hang"] is None
    assert "hang" in ket_qua_ky_tu_la["truong_chua_chac"]
    # Cảnh báo nêu rõ chưa đối chiếu danh sách hạng chính thức
    assert any(
        "chưa đối chiếu danh sách hạng chính thức" in canh_bao
        for canh_bao in ket_qua_ky_tu_la["canh_bao"]
    )

    # Hạng toàn số cũng sai dạng chung
    ket_qua_toan_so = tach_truong_gplx([_dong("Hạng: 12345")])
    # Phải None
    assert ket_qua_toan_so["hang"] is None
    # Có trong danh sách chưa chắc
    assert "hang" in ket_qua_toan_so["truong_chua_chac"]


# Ca hạng lạ nhưng đúng dạng chung: không tự đoán danh sách hạng, giữ nguyên
def test_hang_dung_dang_chung_khong_tu_doan_danh_sach():
    """Hạng đúng dạng chung được giữ nguyên vì chưa có danh sách chính thức."""
    # "Z9" là hạng bịa, đúng dạng chung 1-4 ký tự chữ/số và có chữ cái
    ket_qua = tach_truong_gplx([_dong("Hạng: z9")])

    # Giữ nguyên (in hoa) và không tự bịa danh sách để loại
    assert ket_qua["hang"] == "Z9"
    # Không bị coi là chưa chắc
    assert "hang" not in ket_qua["truong_chua_chac"]


# Ca nhiều dòng cùng nhãn nhưng giá trị khác nhau -> mâu thuẫn, để None
def test_gia_tri_mau_thuan_hai_dong_de_none():
    """Hai dòng cùng nhãn nhưng khác giá trị phải để None, không chọn bừa."""
    # Hai dòng hạng khác nhau cùng đủ tin cậy
    cac_dong = [
        _dong("Hạng: B2"),
        _dong("Hạng: C1"),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Không đoán, để None
    assert ket_qua["hang"] is None
    # Ghi vào danh sách chưa chắc
    assert "hang" in ket_qua["truong_chua_chac"]
    # Cảnh báo mâu thuẫn
    assert any("nhiều giá trị khác nhau" in canh_bao for canh_bao in ket_qua["canh_bao"])


# Ca nhiều dòng cùng nhãn, cùng giá trị -> chấp nhận, lấy độ tin cậy nhỏ nhất
def test_trung_gia_tri_hai_dong_lay_diem_nho_nhat():
    """Hai dòng cùng giá trị hợp lệ được chấp nhận và lấy điểm nhỏ nhất."""
    # Hai dòng hạng cùng giá trị, độ tin cậy khác nhau
    cac_dong = [
        _dong("Hạng: B2", diem=0.96),
        _dong("Hạng: b2", diem=0.85),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Giá trị được chấp nhận
    assert ket_qua["hang"] == "B2"
    # Độ tin cậy lấy giá trị nhỏ nhất
    assert ket_qua["do_tin_cay_truong"]["hang"] == 0.85
    # Không có trong danh sách chưa chắc
    assert "hang" not in ket_qua["truong_chua_chac"]


# Ca có nhãn nhưng thiếu giá trị sau nhãn -> coi là không chắc
def test_nhan_nhung_thieu_gia_tri_de_none():
    """Dòng chỉ có nhãn mà không có giá trị phải để None kèm cảnh báo."""
    # Dòng hạng chỉ có nhãn và dấu hai chấm
    ket_qua = tach_truong_gplx([_dong("Hạng:")])

    # Không có giá trị nên None
    assert ket_qua["hang"] is None
    # Vào danh sách chưa chắc
    assert "hang" in ket_qua["truong_chua_chac"]


# ======================= Đầu vào lỗi và hằng số nhãn =======================

# Ca không có nhãn nào khớp -> tất cả 5 trường None và đều chưa chắc
def test_khong_co_nhan_nao_tra_none_va_canh_bao():
    """Dòng OCR không chứa nhãn GPLX phải trả toàn None và 5 cảnh báo."""
    # Hai dòng chữ giả không chứa nhãn nào trong NHAN_GPLX
    cac_dong = [
        _dong("Ghi chú: dữ liệu giả"),
        _dong("Dòng chữ khác"),
    ]
    # Gọi hàm tách trường
    ket_qua = tach_truong_gplx(cac_dong)

    # Cả 5 trường đều None
    assert all(ket_qua[ten_truong] is None for ten_truong in CAC_TRUONG_GPLX)
    # Cả 5 trường đều nằm trong danh sách chưa chắc
    assert ket_qua["truong_chua_chac"] == list(CAC_TRUONG_GPLX)
    # Có cảnh báo cho từng trường
    assert len(ket_qua["canh_bao"]) == 5


# Ca đầu vào None/sai kiểu/rỗng/phần tử lỗi: không ném ngoại lệ
def test_dau_vao_khong_hop_le_khong_nem_loi():
    """Đầu vào None, sai kiểu, rỗng hoặc phần tử lỗi đều không được ném lỗi."""
    # Các đầu vào lỗi cần thử
    cac_dau_vao = [
        None,
        "không phải danh sách",
        123,
        [],
        [123, "abc", None],
        [{"text": 456}, {"text": ""}, {"text": "   "}],
    ]
    # Mỗi đầu vào phải trả dict đủ khóa, không ném ngoại lệ
    for dau_vao in cac_dau_vao:
        # Gọi hàm tách trường
        ket_qua = tach_truong_gplx(dau_vao)
        # Luôn là dict đủ 5 trường + 3 khóa phụ
        assert isinstance(ket_qua, dict)
        assert set(ket_qua) == set(CAC_TRUONG_GPLX) | {
            "truong_chua_chac",
            "canh_bao",
            "do_tin_cay_truong",
        }
        # Tất cả trường đều None
        assert all(ket_qua[ten_truong] is None for ten_truong in CAC_TRUONG_GPLX)
        # Cả 5 trường đều chưa chắc
        assert ket_qua["truong_chua_chac"] == list(CAC_TRUONG_GPLX)
        # Độ tin cậy rỗng
        assert ket_qua["do_tin_cay_truong"] == {}

    # Đầu vào None hoặc sai kiểu có thêm cảnh báo đầu vào
    ket_qua_none = tach_truong_gplx(None)
    # Cảnh báo đầu vào đứng đầu danh sách
    assert ket_qua_none["canh_bao"][0] == "Đầu vào không phải danh sách dòng OCR"


# Ca hằng số nhãn GPLX có đủ 5 trường và mỗi trường có mẫu regex
def test_hang_nhan_gplx_du_5_truong_va_co_mau():
    """NHAN_GPLX phải có đủ 5 trường GPLX và mỗi trường có ít nhất một mẫu."""
    # TRUONG_GPLX khai báo đúng 5 trường theo thứ tự cố định
    assert TRUONG_GPLX == CAC_TRUONG_GPLX
    # Bộ nhãn có đúng các khóa trùng 5 trường
    assert set(NHAN_GPLX) == set(CAC_TRUONG_GPLX)
    # Mỗi trường có danh sách mẫu không rỗng
    for ten_truong in CAC_TRUONG_GPLX:
        # Phải là tuple/list và có ít nhất một mẫu
        assert isinstance(NHAN_GPLX[ten_truong], (tuple, list))
        assert len(NHAN_GPLX[ten_truong]) >= 1
