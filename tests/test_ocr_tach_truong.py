# -*- coding: utf-8 -*-
"""Kiểm thử tách trường CCCD từ dòng OCR giả (sửa gộp địa chỉ và ngày hết hạn).

Phạm vi: hàm thuần tach_truong_tu_ocr trong core/ocr.py.
- Chỉ dùng dòng OCR GIẢ với dữ liệu bịa rõ ràng, không đọc ảnh thật.
- Không đưa ảnh mẫu 123.jpg vào repo hay test.
- Không gọi mạng, không ghi file.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_ocr_tach_truong.py
"""

# Import hàm cần kiểm thử từ core/ocr.py
from core.ocr import tach_truong_tu_ocr

# Địa chỉ giả dùng lại trong nhiều test
DIA_CHI_MAU = "123 Đường Mẫu, Phường Mẫu, Quận Mẫu, Thành phố Mẫu"


# Hàm tiện ích tạo một dòng OCR giả với độ tin cậy cho trước
def _dong(text, diem=0.95):
    """Trả dict một dòng OCR giả theo cấu trúc của sap_xep_dong."""
    # Dòng có đủ chữ và độ tin cậy
    return {"text": text, "do_tin_cay": diem}


# ======================= Gộp địa chỉ: dừng đúng chỗ =======================

def test_dia_chi_dung_khi_gap_10_dong_chi_ngay():
    """10 dòng nối tiếp chỉ chứa ngày không được gộp vào nơi thường trú."""
    # Dòng nhãn địa chỉ giả
    dong = [_dong(f"Nơi thường trú / Place of residence: {DIA_CHI_MAU}", 0.95)]
    # 10 dòng tiếp theo chỉ là ngày (cả dạng có phân cách và 8 chữ số liền)
    for i in range(10):
        # Xen kẽ hai kiểu ngày
        ngay = f"{i + 1:02d}/08/2030" if i % 2 == 0 else f"{i + 1:02d}082030"
        # Thêm dòng ngày giả
        dong.append(_dong(ngay, 0.80))
    # Tách trường từ các dòng giả
    ban_ghi = tach_truong_tu_ocr(dong)
    # Địa chỉ chỉ còn đúng dòng nhãn, không dính dòng ngày nào
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU
    # Vẫn giữ đúng độ tin cậy của dòng nhãn
    assert ban_ghi.do_tin_cay_truong["noi_thuong_tru"] == 0.95


def test_dia_chi_dung_khi_gap_dong_giong_mrz_nhieu_dau_nho():
    """Dòng MRZ có nhiều dấu '<' phải dừng gộp địa chỉ."""
    # 3 dòng MRZ giả kiểu TD1 (chỉ để thử dừng gom, không phải dữ liệu thật)
    mrz = [
        "P<VNM0000000000000000000000<<<<<<<<<<<",
        "P<VNM0000000000000000000000<<<<<<<<<<<",
        "NGUYEN<<VAN<<MAU<<<<<<<<<<<<<<<<<<<<<<",
    ]
    # Dòng nhãn địa chỉ + 3 dòng MRZ giả
    dong = [_dong(f"Nơi thường trú / Place of residence: {DIA_CHI_MAU}")] + [
        _dong(x, 0.97) for x in mrz
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Địa chỉ không bị nối thêm dòng MRZ nào
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU
    # Không có dấu '<' lọt vào địa chỉ
    assert "<" not in ban_ghi.noi_thuong_tru


def test_dia_chi_dung_khi_gap_chu_so_dai_lien_khong_dau_nho():
    """Dòng chữ-số dài liền (MRZ mất dấu '<') phải dừng gộp địa chỉ."""
    # Dòng giả dài 30 ký tự liền có cả chữ và số, không khoảng trắng
    dong_mrz_khong_nho = "VNM123456789012345678901234567890"
    # Dòng nhãn địa chỉ + dòng giả MRZ
    dong = [
        _dong(f"Nơi thường trú / Place of residence: {DIA_CHI_MAU}"),
        _dong(dong_mrz_khong_nho, 0.96),
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Địa chỉ dừng trước dòng giống MRZ
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU


def test_dia_chi_dung_khi_gap_tieu_de_mat_sau():
    """Tiêu đề 'MẶT SAU' phải dừng gộp địa chỉ."""
    # Dòng nhãn địa chỉ, tiêu đề mặt sau và nội dung mặt sau giả
    dong = [
        _dong(f"Nơi thường trú / Place of residence: {DIA_CHI_MAU}"),
        _dong("MẶT SAU", 0.99),
        _dong("Đặc điểm nhận dạng: Sẹo mẫu", 0.95),
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Địa chỉ không gộp tiêu đề hay nội dung mặt sau
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU


def test_dia_chi_dung_khi_gap_nhan_truong_khac():
    """Nhãn trường khác (ví dụ ngày cấp) phải dừng gộp địa chỉ."""
    # Dòng nhãn địa chỉ + dòng ngày cấp giả
    dong = [
        _dong(f"Nơi thường trú / Place of residence: {DIA_CHI_MAU}"),
        _dong("Ngày cấp / Date of issue: 01/02/2024", 0.93),
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Địa chỉ không gộp dòng ngày cấp
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU
    # Ngày cấp vẫn tách được bình thường
    assert ban_ghi.ngay_cap == "01/02/2024"


def test_dia_chi_van_gop_dong_tiep_theo_hop_le():
    """Dòng nối tiếp là địa chỉ bình thường vẫn được gộp như cũ."""
    # Địa chỉ trải hai dòng giả
    dong = [
        _dong("Nơi thường trú / Place of residence: 123 Đường Mẫu", 0.95),
        _dong("Phường Mẫu, Quận Mẫu, Thành phố Mẫu", 0.90),
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Hai dòng được nối bằng dấu cách
    assert ban_ghi.noi_thuong_tru == "123 Đường Mẫu Phường Mẫu, Quận Mẫu, Thành phố Mẫu"
    # Độ tin cậy lấy theo dòng nhỏ nhất
    assert ban_ghi.do_tin_cay_truong["noi_thuong_tru"] == 0.90


def test_dia_chi_bo_tien_to_ngay_dinh_dau():
    """Ngày dính đầu giá trị địa chỉ phải bị bỏ, không lọt vào nơi thường trú."""
    # Dòng nhãn địa chỉ có tiền tố ngày hết hạn bị dính
    dong = [
        _dong(f"Nơi thường trú / Place of residence: 15/08/2030 {DIA_CHI_MAU}", 0.94),
        _dong("15/08/2031", 0.85),
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Địa chỉ sạch tiền tố ngày và không gộp dòng ngày tiếp theo
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU


def test_dia_chi_bo_tien_to_ngay_dinh_dau_dong_noi_tiep():
    """Dòng nối tiếp có ngày dính đầu vẫn bỏ ngày và giữ phần địa chỉ."""
    # Dòng nhãn + dòng nối tiếp bắt đầu bằng ngày rồi tới địa chỉ
    dong = [
        _dong("Nơi thường trú / Place of residence: 123 Đường Mẫu", 0.95),
        _dong("15/08/2030 Phường Mẫu, Quận Mẫu", 0.90),
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Ngày bị bỏ, phần địa chỉ được giữ
    assert ban_ghi.noi_thuong_tru == "123 Đường Mẫu Phường Mẫu, Quận Mẫu"


# ======================= Ngày hết hạn =======================

def test_ngay_het_han_uu_tien_co_gia_tri_den_khi_cung_dong():
    """Dòng có cả 'Ngày hết hạn' và 'Có giá trị đến' phải ưu tiên Có giá trị đến."""
    # Một dòng giả chứa hai nhãn ngày với hai ngày khác nhau
    dong = [_dong("Ngày hết hạn: 01/01/2029 Có giá trị đến: 15/08/2030", 0.95)]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Lấy đúng ngày sau nhãn Có giá trị đến
    assert ban_ghi.ngay_het_han == "15/08/2030"


def test_ngay_het_han_uu_tien_date_of_expiry():
    """Dòng có cả nhãn tiếng Việt và tiếng Anh phải lấy đúng vùng Date of expiry."""
    # Hai nhãn ngày hết hạn trên cùng dòng, ngày sau nhãn tiếng Anh
    dong = [_dong("Ngày hết hạn: 01/01/2029 Date of expiry: 15/08/2030", 0.95)]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Ưu tiên vùng sau nhãn Date of expiry
    assert ban_ghi.ngay_het_han == "15/08/2030"


def test_ngay_het_han_cung_dong_voi_nhan_dia_chi_dung_thu_tu():
    """Dòng có nhãn ngày hết hạn đứng trước nhãn địa chỉ vẫn tách đúng cả hai."""
    # Nhãn ngày hết hạn rồi tới nhãn nơi thường trú trên một dòng giả
    dong = [
        _dong(
            f"Có giá trị đến / Date of expiry: 15/08/2030 "
            f"Nơi thường trú / Place of residence: {DIA_CHI_MAU}",
            0.95,
        )
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Ngày hết hạn đúng
    assert ban_ghi.ngay_het_han == "15/08/2030"
    # Địa chỉ không dính nhãn hay ngày hết hạn
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU


def test_ngay_het_han_cung_dong_voi_nhan_dia_chi_nguoc_thu_tu():
    """Nhãn địa chỉ đứng trước rồi tới nhãn ngày hết hạn: tách đúng cả hai."""
    # Nhãn nơi thường trú rồi tới nhãn ngày hết hạn trên một dòng giả
    dong = [
        _dong(
            f"Nơi thường trú / Place of residence: {DIA_CHI_MAU} "
            "Có giá trị đến / Date of expiry: 15/08/2030",
            0.95,
        )
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Ngày hết hạn đúng
    assert ban_ghi.ngay_het_han == "15/08/2030"
    # Địa chỉ dừng trước nhãn ngày hết hạn, không dính nhãn
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU


def test_ngay_het_han_tach_khi_ngay_dinh_dau_gia_tri_dia_chi():
    """Dòng gộp nhãn mà ngày hết hạn bị dính đầu địa chỉ: tách được cả hai."""
    # Mô phỏng lỗi OCR: hai nhãn đứng chung trước dấu hai chấm, ngày đứng đầu giá trị
    dong = [
        _dong(
            "Nơi thường trú / Place of residence Có giá trị đến / Date of expiry: "
            f"15/08/2030 {DIA_CHI_MAU}",
            0.94,
        )
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Ngày hết hạn tách được từ đầu vùng giá trị chung
    assert ban_ghi.ngay_het_han == "15/08/2030"
    # Địa chỉ sạch, không dính ngày hết hạn
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU


def test_ngay_het_han_tach_khi_nhan_o_cuoi_dong():
    """Nhãn ngày hết hạn ở cuối dòng, ngày dính đầu địa chỉ vẫn tách được."""
    # Mô phỏng lỗi OCR: nhãn ngày hết hạn nằm cuối dòng, ngày lọt vào đầu địa chỉ
    dong = [
        _dong(
            "Nơi thường trú / Place of residence: 15/08/2030 "
            f"{DIA_CHI_MAU} Có giá trị đến / Date of expiry",
            0.94,
        )
    ]
    # Tách trường
    ban_ghi = tach_truong_tu_ocr(dong)
    # Ngày hết hạn vẫn lấy được từ tiền tố ngày của địa chỉ
    assert ban_ghi.ngay_het_han == "15/08/2030"
    # Địa chỉ đã bỏ ngày và nhãn ở cuối
    assert ban_ghi.noi_thuong_tru == DIA_CHI_MAU


def test_ngay_het_han_tach_dinh_dang_khac():
    """Ngày hết hạn dạng gạch ngang/chấm hoặc 8 chữ số vẫn tách đúng."""
    # Dòng nhãn ngày hết hạn dùng gạch ngang
    ban_ghi = tach_truong_tu_ocr(
        [_dong("Có giá trị đến: 15-08-2030", 0.95)]
    )
    # Chuẩn hóa về dd/mm/yyyy
    assert ban_ghi.ngay_het_han == "15/08/2030"
    # Dòng nhãn ngày hết hạn dùng 8 chữ số liền
    ban_ghi = tach_truong_tu_ocr(
        [_dong("Date of expiry: 15082030", 0.95)]
    )
    # Chuẩn hóa về dd/mm/yyyy
    assert ban_ghi.ngay_het_han == "15/08/2030"
