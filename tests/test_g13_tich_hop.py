# -*- coding: utf-8 -*-
"""Kiểm thử tích hợp G13.03 (MRZ hộ chiếu) và G13.04 (GPLX) vào pipeline.

Chỉ dùng dữ liệu giả/công khai, mock toàn bộ đọc ảnh/QR/OCR, không gọi mạng,
không đọc ảnh thật, không sửa config.py.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_g13_tich_hop.py

Kết quả mong đợi: tất cả test passed.
"""

import csv
import io

from openpyxl import load_workbook

import app.app as app_module
from app.app import (
    _ap_dung_gia_tri_form,
    _chuan_hoa_gia_tri_truong,
    _hien_thi_gia_tri_truong,
    _lay_truong_bat_buoc_theo_loai,
    _nhap_tay_ban_ghi_chua_ro,
    _tao_bang_chac_chan,
)
from config import CAU_HINH
from core import pipeline
from core.classifier import phan_loai, thu_thap_ly_do
from core.exporter import CAC_COT_DU_LIEU, _tao_gia_tri_du_lieu, tao_bytes_csv, tao_bytes_excel
from core.models import BanGhi, tao_ly_do

# Hai dòng MRZ hộ chiếu mẫu ICAO 9303 (TD3) đã công khai, không phải người thật
MRZ_MAU = [
    "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<",
    "L898902C36UTO7408122F1204159ZE184226B<<<<<10",
]

# 5 dòng OCR GIẢ đầy đủ cho GPLX (số giấy phép/họ tên đều bịa)
DONG_GPLX_DAY_DU = [
    {"text": "Số giấy phép: GIA-000001", "do_tin_cay": 0.95},
    {"text": "Họ tên: NGUYEN VAN GIA", "do_tin_cay": 0.94},
    {"text": "Ngày sinh: 01/02/1990", "do_tin_cay": 0.93},
    {"text": "Hạng: B2", "do_tin_cay": 0.92},
    {"text": "Ngày hết hạn: 01/02/2032", "do_tin_cay": 0.91},
]


# Cài mock để _xu_ly_anh_da_doc đi thẳng nhánh OCR với các dòng cho trước
def _chuan_bi_ocr_gia(monkeypatch, cac_dong):
    """Mock QR thất bại, không dò được thẻ, OCR trả đúng danh sách dòng giả."""
    # Ảnh giả không có cảnh báo chất lượng
    monkeypatch.setattr(pipeline, "danh_gia_anh", lambda anh: [])
    # Không đọc được QR để đi nhánh OCR
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (None, None))
    # Không dò được thẻ nào để dùng đường ảnh gốc
    monkeypatch.setattr(pipeline, "phat_hien_cac_the", lambda anh, cau_hinh=None: [])
    # Tiền xử lý trả ảnh giả và không có cảnh báo
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (object(), []))
    # OCR trả danh sách dòng giả cố định
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: list(cac_dong))
    # Sắp xếp dòng giữ nguyên thứ tự danh sách
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))


# Dựng bản ghi hộ chiếu giả hợp lệ để kiểm thử classifier
def _ban_ghi_ho_chieu(**thay_doi):
    """Trả BanGhi loai_giay_to='ho_chieu' đủ trường bắt buộc, cho phép ghi đè."""
    # Bộ dữ liệu giả tối thiểu
    du_lieu = {
        "ten_file": "ho_chieu_gia.jpg",
        "loai_giay_to": "ho_chieu",
        "so_ho_chieu": "GIA123456",
        "ho_ten": "Nguyen Van Gia",
        "ngay_sinh": "01/02/1990",
        "ngay_het_han": "01/02/2032",
        "gioi_tinh": "Nam",
        "nguon": "ocr",
        "do_tin_cay": 0.95,
    }
    # Ghi đè các trường cần thử
    du_lieu.update(thay_doi)
    # Trả bản ghi thật
    return BanGhi(**du_lieu)


# Dựng bản ghi GPLX giả hợp lệ để kiểm thử classifier
def _ban_ghi_gplx(**thay_doi):
    """Trả BanGhi loai_giay_to='gplx' đủ 5 trường bắt buộc, cho phép ghi đè."""
    # Bộ dữ liệu giả tối thiểu
    du_lieu = {
        "ten_file": "gplx_gia.jpg",
        "loai_giay_to": "gplx",
        "so_giay_phep": "GIA-000001",
        "ho_ten": "Nguyen Van Gia",
        "ngay_sinh": "01/02/1990",
        "hang": "B2",
        "ngay_het_han": "01/02/2032",
        "nguon": "ocr",
        "do_tin_cay": 0.92,
    }
    # Ghi đè các trường cần thử
    du_lieu.update(thay_doi)
    # Trả bản ghi thật
    return BanGhi(**du_lieu)


# ======================= G13.03: pipeline MRZ hộ chiếu =======================

def test_pipeline_mrz_hop_le_nhan_ho_chieu_va_khong_tu_chac_chan(monkeypatch):
    """MRZ TD3 hợp lệ (có khoảng trắng/chữ thường) -> hộ chiếu, OCR vẫn cần xem lại."""
    # Thêm khoảng trắng và chữ thường mô phỏng OCR đọc MRZ
    dong_1 = " " + " ".join(MRZ_MAU[0].lower()) + " "
    dong_2 = "  " + MRZ_MAU[1].lower() + "  "
    # Cài mock OCR trả 2 dòng MRZ
    _chuan_bi_ocr_gia(
        monkeypatch,
        [
            {"text": dong_1, "do_tin_cay": 0.95},
            {"text": dong_2, "do_tin_cay": 0.90},
        ],
    )
    # Chạy pipeline trong bộ nhớ
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "ho_chieu.jpg")
    # Nhận đúng loại giấy tờ hộ chiếu, nguồn OCR
    assert ban_ghi.loai_giay_to == "ho_chieu"
    assert ban_ghi.nguon == "ocr"
    # Các trường lấy từ MRZ đúng (họ tên được chuẩn hóa hoa đầu từ)
    assert ban_ghi.so_ho_chieu == "L898902C3"
    assert ban_ghi.ho_ten == "Eriksson Anna Maria"
    assert ban_ghi.ngay_sinh == "12/08/1974"
    assert ban_ghi.gioi_tinh == "Nữ"
    assert ban_ghi.ngay_het_han == "15/04/2012"
    assert ban_ghi.quoc_tich == "UTO"
    assert ban_ghi.nuoc_cap == "UTO"
    assert ban_ghi.so_ca_nhan == "ZE184226B"
    # Độ tin cậy lấy giá trị nhỏ hơn của 2 dòng
    assert ban_ghi.do_tin_cay == 0.90
    # Không có lý do nghi ngờ nhưng OCR không tự lên chac_chan
    assert ban_ghi.ly_do == []
    assert ban_ghi.trang_thai == "can_xem_lai"
    # Người dùng xác nhận mới lên chac_chan
    ban_ghi.da_xac_nhan = True
    assert phan_loai(ban_ghi) == "chac_chan"


def test_pipeline_mrz_sai_chu_so_kiem_tra_sinh_L05_canh_bao(monkeypatch):
    """Sai chữ số kiểm tra MRZ chỉ là cảnh báo, chuyển thành L05 (không thêm mã mới)."""
    # Đổi chữ số kiểm tra số hộ chiếu ở vị trí 10 (chỉ số 9) từ 6 thành 7
    dong_2_sai = MRZ_MAU[1][:9] + "7" + MRZ_MAU[1][10:]
    # Cài mock OCR
    _chuan_bi_ocr_gia(
        monkeypatch,
        [
            {"text": MRZ_MAU[0], "do_tin_cay": 0.95},
            {"text": dong_2_sai, "do_tin_cay": 0.95},
        ],
    )
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "ho_chieu_sai_kt.jpg")
    # Vẫn nhận hộ chiếu với đủ trường bắt buộc
    assert ban_ghi.loai_giay_to == "ho_chieu"
    assert ban_ghi.so_ho_chieu == "L898902C3"
    # Cảnh báo giữ nguyên câu gốc và nằm ở mã L05 (không có L14)
    ly_do_L05 = [ly for ly in ban_ghi.ly_do if ly["ma"] == "L05"]
    assert ly_do_L05, "Phải có lý do L05 cho cảnh báo MRZ"
    assert all(ly["truong"] is None for ly in ly_do_L05)
    assert any("Sai chữ số kiểm tra số hộ chiếu" in ly["thong_bao"] for ly in ly_do_L05)
    assert all(ly["ma"] != "L14" for ly in ban_ghi.ly_do)
    # Cảnh báo mềm nên vẫn Cần xem lại
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_pipeline_mrz_thieu_ngay_sinh_hop_le_thanh_chua_ro(monkeypatch):
    """MRZ có ngày sinh không hợp lệ -> thiếu trường bắt buộc, chua_ro (L01 + L05)."""
    # Đổi ngày sinh YYMMDD thành tháng 13 (không có trên lịch)
    dong_2_sai = MRZ_MAU[1][:13] + "741312" + MRZ_MAU[1][19:]
    # Cài mock OCR
    _chuan_bi_ocr_gia(
        monkeypatch,
        [
            {"text": MRZ_MAU[0], "do_tin_cay": 0.95},
            {"text": dong_2_sai, "do_tin_cay": 0.95},
        ],
    )
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "ho_chieu_sai_ngay.jpg")
    # Vẫn nhận hộ chiếu nhưng ngày sinh để trống
    assert ban_ghi.loai_giay_to == "ho_chieu"
    assert ban_ghi.ngay_sinh is None
    # Thiếu ngày sinh bắt buộc -> L01 chua_ro, kèm cảnh báo MRZ dạng L05
    ma_ly_do = [ly["ma"] for ly in ban_ghi.ly_do]
    assert "L01" in ma_ly_do
    assert any(ly["ma"] == "L01" and ly["truong"] == "ngay_sinh" for ly in ban_ghi.ly_do)
    assert "L05" in ma_ly_do
    assert ban_ghi.trang_thai == "chua_ro"


def test_pipeline_mrz_bi_tach_nhieu_manh_van_nhan_ho_chieu(monkeypatch):
    """Dòng MRZ bị OCR tách thành nhiều mảnh vẫn ghép lại thành hộ chiếu đúng."""
    # Chia dòng 1 thành 3 mảnh và dòng 2 thành 2 mảnh, có thêm dòng chữ nhiễu phía trước
    manh_1 = [MRZ_MAU[0][:13], MRZ_MAU[0][13:30], MRZ_MAU[0][30:]]
    manh_2 = [MRZ_MAU[1][:20], MRZ_MAU[1][20:]]
    # Dòng nhiễu không thuộc MRZ (giả lập tiêu đề trên hộ chiếu)
    cac_dong = [
        {"text": "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "do_tin_cay": 0.99}
    ]
    # Thêm từng mảnh dòng 1 (chữ thường mô phỏng OCR)
    for manh in manh_1:
        cac_dong.append({"text": manh.lower(), "do_tin_cay": 0.96})
    # Thêm từng mảnh dòng 2
    for manh in manh_2:
        cac_dong.append({"text": manh, "do_tin_cay": 0.92})
    # Cài mock OCR trả các mảnh rời
    _chuan_bi_ocr_gia(monkeypatch, cac_dong)
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "ho_chieu_tach.jpg")
    # Vẫn nhận hộ chiếu và đúng dữ liệu MRZ
    assert ban_ghi.loai_giay_to == "ho_chieu"
    assert ban_ghi.so_ho_chieu == "L898902C3"
    assert ban_ghi.ho_ten == "Eriksson Anna Maria"
    # Độ tin cậy lấy giá trị nhỏ nhất trong các mảnh tạo nên 2 dòng MRZ
    assert ban_ghi.do_tin_cay == 0.92


def test_pipeline_mrz_bi_gop_trong_mot_dong_ocr_van_nhan_ho_chieu(monkeypatch):
    """Hai dòng MRZ bị gộp chung một dòng OCR (kèm chữ ngăn) vẫn tách được."""
    # Gộp 2 dòng MRZ sát nhau sau một đoạn chữ rác
    dong_gop = "MRZ: " + MRZ_MAU[0] + MRZ_MAU[1] + " (hết)"
    # Cài mock OCR chỉ trả một dòng gộp
    _chuan_bi_ocr_gia(monkeypatch, [{"text": dong_gop, "do_tin_cay": 0.93}])
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "ho_chieu_gop.jpg")
    # Vẫn nhận đúng hộ chiếu dù MRZ nằm chung dòng OCR
    assert ban_ghi.loai_giay_to == "ho_chieu"
    assert ban_ghi.so_ho_chieu == "L898902C3"
    assert ban_ghi.ho_ten == "Eriksson Anna Maria"
    # Độ tin cậy lấy từ dòng OCR chứa cả hai dòng MRZ
    assert ban_ghi.do_tin_cay == 0.93


def test_pipeline_mrz_gioi_tinh_khac_duoc_giu_nguyen(monkeypatch):
    """MRZ ghi X -> giới tính 'Khác', pipeline không đổi thành None."""
    # Đổi ký tự giới tính ở vị trí 21 (chỉ số 20) từ F sang X (không ảnh hưởng check digit)
    dong_2_khac = MRZ_MAU[1][:20] + "X" + MRZ_MAU[1][21:]
    # Cài mock OCR
    _chuan_bi_ocr_gia(
        monkeypatch,
        [
            {"text": MRZ_MAU[0], "do_tin_cay": 0.95},
            {"text": dong_2_khac, "do_tin_cay": 0.95},
        ],
    )
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "ho_chieu_khac.jpg")
    # Giữ nguyên giới tính Khác và không sinh L06/L08 của CCCD
    assert ban_ghi.loai_giay_to == "ho_chieu"
    assert ban_ghi.gioi_tinh == "Khác"
    ma_ly_do = [ly["ma"] for ly in ban_ghi.ly_do]
    assert "L06" not in ma_ly_do
    assert "L08" not in ma_ly_do
    assert ban_ghi.trang_thai == "can_xem_lai"


# ======================= G13.04: pipeline GPLX =======================

def test_pipeline_gplx_du_5_truong_nhan_gplx_va_can_xem_lai(monkeypatch):
    """OCR đủ 5 trường GPLX giả -> loai_giay_to='gplx', OCR vẫn can_xem_lai."""
    # Cài mock OCR trả 5 dòng GPLX giả
    _chuan_bi_ocr_gia(monkeypatch, DONG_GPLX_DAY_DU)
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "gplx.jpg")
    # Nhận đúng loại giấy tờ và nguồn OCR
    assert ban_ghi.loai_giay_to == "gplx"
    assert ban_ghi.nguon == "ocr"
    # 5 trường được gán đúng (họ tên chuẩn hóa hoa đầu từ, hạng giữ in hoa)
    assert ban_ghi.so_giay_phep == "GIA-000001"
    assert ban_ghi.ho_ten == "Nguyen Van Gia"
    assert ban_ghi.ngay_sinh == "01/02/1990"
    assert ban_ghi.hang == "B2"
    assert ban_ghi.ngay_het_han == "01/02/2032"
    # Không có trường CCCD riêng
    assert ban_ghi.so_cccd is None
    # Độ tin cậy chung = min 5 trường
    assert ban_ghi.do_tin_cay == 0.91
    # Không có lý do nhưng OCR không tự lên chac_chan
    assert ban_ghi.ly_do == []
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_pipeline_gplx_hang_khong_chac_sinh_L05_va_chua_ro(monkeypatch):
    """GPLX thiếu/sai hạng -> để trống, cảnh báo L05 gắn trường hang, L01 -> chua_ro."""
    # Đổi dòng hạng thành giá trị sai dạng chung
    cac_dong = [dict(dong) for dong in DONG_GPLX_DAY_DU]
    cac_dong[3]["text"] = "Hạng: ???"
    # Cài mock OCR
    _chuan_bi_ocr_gia(monkeypatch, cac_dong)
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "gplx_sai_hang.jpg")
    # Không đoán hạng sai
    assert ban_ghi.loai_giay_to == "gplx"
    assert ban_ghi.hang is None
    # Có L01 thiếu hạng và L05 cảnh báo gắn đúng trường hang
    assert any(ly["ma"] == "L01" and ly["truong"] == "hang" for ly in ban_ghi.ly_do)
    ly_do_L05 = [ly for ly in ban_ghi.ly_do if ly["ma"] == "L05"]
    assert any(ly["truong"] == "hang" for ly in ly_do_L05)
    assert any("chưa đối chiếu danh sách hạng chính thức" in ly["thong_bao"] for ly in ly_do_L05)
    assert ban_ghi.trang_thai == "chua_ro"


def test_pipeline_gplx_do_tin_cay_thap_khong_doan_va_sinh_L05(monkeypatch):
    """Dòng hạng có độ tin cậy dưới ngưỡng -> hạng None, cảnh báo L05, vẫn chua_ro."""
    # Hạ độ tin cậy dòng hạng xuống dưới ngưỡng 0.8
    cac_dong = [dict(dong) for dong in DONG_GPLX_DAY_DU]
    cac_dong[3]["do_tin_cay"] = 0.50
    # Cài mock OCR
    _chuan_bi_ocr_gia(monkeypatch, cac_dong)
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "gplx_tin_cay_thap.jpg")
    # Hạng để trống chứ không đoán
    assert ban_ghi.hang is None
    # Có lý do L05 gắn trường hang, câu nói độ tin cậy dưới ngưỡng
    ly_do_L05 = [ly for ly in ban_ghi.ly_do if ly["ma"] == "L05" and ly["truong"] == "hang"]
    assert ly_do_L05
    assert any("độ tin cậy OCR dưới ngưỡng" in ly["thong_bao"] for ly in ly_do_L05)
    # Thiếu hạng bắt buộc nên Chưa rõ
    assert ban_ghi.trang_thai == "chua_ro"


def test_pipeline_gplx_so_12_chu_so_khong_bi_nhan_nham_cccd(monkeypatch):
    """Số GPLX 12 chữ số giống số CCCD vẫn nhận là GPLX nhờ dấu hiệu đặc trưng."""
    # Số giấy phép giả cố tình có 12 chữ số giống số CCCD
    cac_dong = [dict(dong) for dong in DONG_GPLX_DAY_DU]
    cac_dong[0]["text"] = "Số giấy phép: 001090000001"
    # Cài mock OCR
    _chuan_bi_ocr_gia(monkeypatch, cac_dong)
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "gplx_12_so.jpg")
    # Ưu tiên GPLX, không đặt số đó vào so_cccd
    assert ban_ghi.loai_giay_to == "gplx"
    assert ban_ghi.so_giay_phep == "001090000001"
    assert ban_ghi.so_cccd is None
    # Không sinh lỗi L06 của CCCD
    assert all(ly["ma"] != "L06" for ly in ban_ghi.ly_do)


def test_pipeline_cccd_cu_van_giu_duong_cccd(monkeypatch):
    """Dòng OCR CCCD thường (không có dấu hiệu GPLX/MRZ) vẫn đi đường CCCD cũ."""
    # 3 dòng CCCD giả đủ trường bắt buộc
    cac_dong = [
        {"text": "Số CCCD: 001090000001", "do_tin_cay": 0.95},
        {"text": "Họ tên: Nguyễn Văn An", "do_tin_cay": 0.95},
        {"text": "Ngày sinh: 15/03/1990", "do_tin_cay": 0.95},
    ]
    # Cài mock OCR
    _chuan_bi_ocr_gia(monkeypatch, cac_dong)
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "cccd.jpg")
    # Giữ đúng loại CCCD mặc định và dữ liệu đọc được
    assert ban_ghi.loai_giay_to == "cccd"
    assert ban_ghi.so_cccd == "001090000001"
    assert ban_ghi.ho_ten == "Nguyễn Văn An"
    assert ban_ghi.ngay_sinh == "15/03/1990"
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_pipeline_l02_giu_loai_giay_to_gplx_khi_chua_tach_duoc_truong(monkeypatch):
    """Có dấu hiệu GPLX nhưng không tách được trường nào -> L02 vẫn giữ loại GPLX."""
    # Chỉ có dòng chứa từ khóa GPLX, không có nhãn kèm giá trị
    _chuan_bi_ocr_gia(
        monkeypatch,
        [{"text": "GIẤY PHÉP LÁI XE", "do_tin_cay": 0.95}],
    )
    # Chạy pipeline
    ban_ghi = pipeline._xu_ly_anh_da_doc(object(), "gplx_trong.jpg")
    # Giữ loại GPLX, trạng thái chua_ro và đúng một lý do L02
    assert ban_ghi.loai_giay_to == "gplx"
    assert ban_ghi.trang_thai == "chua_ro"
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L02"]
    # Không tự đoán trường nào khi không có giá trị
    assert ban_ghi.so_giay_phep is None
    assert ban_ghi.ho_ten is None
    # Hàm tạo bản ghi lỗi cũng giữ được loại giấy tờ truyền vào (ví dụ hộ chiếu)
    ban_ghi_ho_chieu = pipeline._tao_ban_ghi_loi(
        "ho_chieu_trong.jpg", "L02", loai_giay_to="ho_chieu"
    )
    assert ban_ghi_ho_chieu.loai_giay_to == "ho_chieu"


# ======================= Classifier theo loại giấy tờ =======================

def test_classifier_ho_chieu_bo_qua_L06_L08_va_theo_trang_thai():
    """Hộ chiếu không bị L06/L08 CCCD; đủ trường OCR -> can_xem_lai, xác nhận -> chac_chan."""
    # Gắn thêm số CCCD sai và giới tính Khác để chắc chắn L06/L08 không chạy
    ban_ghi = _ban_ghi_ho_chieu(so_cccd="123", gioi_tinh="Khác")
    # Gom lý do với cờ L08 bật
    cac_ly_do = thu_thap_ly_do(ban_ghi, cau_hinh={"bat_L08": True})
    # Không có lý do của CCCD
    assert all(ly["ma"] not in ("L06", "L08") for ly in cac_ly_do)
    # OCR đủ trường chưa xác nhận -> can_xem_lai
    assert phan_loai(ban_ghi) == "can_xem_lai"
    # Xác nhận của người dùng -> chac_chan
    ban_ghi.da_xac_nhan = True
    assert phan_loai(ban_ghi) == "chac_chan"


def test_classifier_ho_chieu_thieu_ngay_het_han_sinh_L01_va_chua_ro():
    """Hộ chiếu thiếu ngày hết hạn -> L01 đúng trường, chua_ro."""
    # Bỏ trống ngày hết hạn
    ban_ghi = _ban_ghi_ho_chieu(ngay_het_han=None)
    # Gom lý do
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    # Có đúng L01 cho ngay_het_han
    assert any(ly["ma"] == "L01" and ly["truong"] == "ngay_het_han" for ly in cac_ly_do)
    # Thiếu trường bắt buộc -> chua_ro
    assert phan_loai(ban_ghi) == "chua_ro"


def test_classifier_gplx_thieu_hang_la_chua_ro_va_cau_hinh_theo_loai():
    """GPLX thiếu hạng -> L01/chua_ro; cấu hình theo loại bỏ bắt buộc hạng -> can_xem_lai."""
    # Bản ghi thiếu hạng
    ban_ghi = _ban_ghi_gplx(hang=None)
    # Mặc định hạng là bắt buộc của GPLX
    cac_ly_do = thu_thap_ly_do(ban_ghi)
    assert any(ly["ma"] == "L01" and ly["truong"] == "hang" for ly in cac_ly_do)
    assert phan_loai(ban_ghi) == "chua_ro"
    # Bản ghi mới cũng thiếu hạng nhưng cấu hình riêng không bắt buộc hạng
    ban_ghi_khac = _ban_ghi_gplx(hang=None)
    cau_hinh = {
        "truong_bat_buoc_theo_loai": {
            "gplx": ["so_giay_phep", "ho_ten", "ngay_sinh", "ngay_het_han"]
        }
    }
    cac_ly_do_khac = thu_thap_ly_do(ban_ghi_khac, cau_hinh=cau_hinh)
    assert all(ly["ma"] != "L01" for ly in cac_ly_do_khac)
    assert phan_loai(ban_ghi_khac, cau_hinh=cau_hinh) == "can_xem_lai"


def test_classifier_gplx_day_du_khong_sinh_L06_L08():
    """GPLX đủ 5 trường, có số CCCD rác cũng không sinh L06/L08."""
    # Gắn số CCCD sai để kiểm chứng bước kiểm CCCD bị bỏ qua
    ban_ghi = _ban_ghi_gplx(so_cccd="abc")
    # Gom lý do với cờ L08 bật
    cac_ly_do = thu_thap_ly_do(ban_ghi, cau_hinh={"bat_L08": True})
    # Không có lý do CCCD, OCR chưa xác nhận -> can_xem_lai
    assert all(ly["ma"] not in ("L06", "L08") for ly in cac_ly_do)
    assert phan_loai(ban_ghi) == "can_xem_lai"
    # Xác nhận -> chac_chan
    ban_ghi.da_xac_nhan = True
    assert phan_loai(ban_ghi) == "chac_chan"


# ======================= Exporter: cột mới + nhãn loại giấy tờ =======================

def test_exporter_du_lieu_ho_chieu_gplx_dung_cot_va_nhan():
    """Dữ liệu hộ chiếu/GPLX đi đúng cột mới, cột loại giấy tờ xuất nhãn tiếng Việt."""
    # Bản ghi hộ chiếu giả và GPLX giả
    ban_ghi_ho_chieu = _ban_ghi_ho_chieu(
        ten_file="ho_chieu.jpg",
        so_ho_chieu="GIA123456",
        quoc_tich="VNM",
        nuoc_cap="VNM",
        so_ca_nhan="GIA000001",
        gioi_tinh="Khác",
        trang_thai="can_xem_lai",
    )
    ban_ghi_gplx = _ban_ghi_gplx(
        ten_file="gplx.jpg",
        so_giay_phep="GIA-000001",
        hang="B2",
        trang_thai="can_xem_lai",
    )
    # Lấy danh sách giá trị theo đúng thứ tự cột dữ liệu
    ds_khoa = [khoa for khoa, _ in CAC_COT_DU_LIEU]
    # Đổi sang dict cho dễ kiểm tra
    du_lieu_ho_chieu = dict(zip(ds_khoa, _tao_gia_tri_du_lieu(ban_ghi_ho_chieu)))
    du_lieu_gplx = dict(zip(ds_khoa, _tao_gia_tri_du_lieu(ban_ghi_gplx)))
    # Hộ chiếu: nhãn tiếng Việt và đúng các trường riêng
    assert du_lieu_ho_chieu["loai_giay_to"] == "Hộ chiếu"
    assert du_lieu_ho_chieu["so_ho_chieu"] == "GIA123456"
    assert du_lieu_ho_chieu["quoc_tich"] == "VNM"
    assert du_lieu_ho_chieu["nuoc_cap"] == "VNM"
    assert du_lieu_ho_chieu["so_ca_nhan"] == "GIA000001"
    assert du_lieu_ho_chieu["so_giay_phep"] is None
    assert du_lieu_ho_chieu["hang"] is None
    assert du_lieu_ho_chieu["so_cccd"] is None
    # GPLX: nhãn tiếng Việt và đúng các trường riêng
    assert du_lieu_gplx["loai_giay_to"] == "Giấy phép lái xe"
    assert du_lieu_gplx["so_giay_phep"] == "GIA-000001"
    assert du_lieu_gplx["hang"] == "B2"
    assert du_lieu_gplx["so_ho_chieu"] is None


def test_exporter_excel_va_csv_co_cot_moi_cho_ho_chieu_gplx():
    """File Excel/CSV có đủ cột mới và ghi đúng nhãn loại giấy tờ."""
    # Hai bản ghi giả nguồn OCR
    ban_ghi_ho_chieu = _ban_ghi_ho_chieu(ten_file="ho_chieu.jpg", trang_thai="can_xem_lai")
    ban_ghi_gplx = _ban_ghi_gplx(ten_file="gplx.jpg", trang_thai="can_xem_lai")
    # Xuất Excel trong bộ nhớ rồi đọc lại
    wb = load_workbook(io.BytesIO(tao_bytes_excel([], [ban_ghi_ho_chieu, ban_ghi_gplx], [])))
    # Đọc sheet Cần xem lại
    ws = wb["Cần xem lại"]
    # Tiêu đề phải khớp bộ cột dữ liệu mới
    tieu_de = [o.value for o in ws[1]]
    for _, ten_cot in CAC_COT_DU_LIEU:
        assert ten_cot in tieu_de
    # Dòng 2 là hộ chiếu, dòng 3 là GPLX
    dong_ho_chieu = {
        tieu_de[cot - 1]: ws.cell(row=2, column=cot).value
        for cot in range(1, len(tieu_de) + 1)
    }
    dong_gplx = {
        tieu_de[cot - 1]: ws.cell(row=3, column=cot).value
        for cot in range(1, len(tieu_de) + 1)
    }
    # Giá trị cột mới trong Excel
    assert dong_ho_chieu["Loại giấy tờ"] == "Hộ chiếu"
    assert dong_ho_chieu["Số hộ chiếu"] == "GIA123456"
    assert dong_gplx["Loại giấy tờ"] == "Giấy phép lái xe"
    assert dong_gplx["Số giấy phép"] == "GIA-000001"
    assert dong_gplx["Hạng"] == "B2"
    # Đóng workbook
    wb.close()
    # Xuất CSV trong bộ nhớ rồi đọc lại
    van_ban_csv = tao_bytes_csv([ban_ghi_ho_chieu, ban_ghi_gplx]).decode("utf-8-sig")
    cac_dong_csv = list(csv.DictReader(io.StringIO(van_ban_csv), delimiter=";"))
    # Đủ 2 dòng và đúng nhãn loại giấy tờ
    assert len(cac_dong_csv) == 2
    assert cac_dong_csv[0]["Loại giấy tờ"] == "Hộ chiếu"
    assert cac_dong_csv[0]["Số hộ chiếu"] == "GIA123456"
    assert cac_dong_csv[1]["Loại giấy tờ"] == "Giấy phép lái xe"
    assert cac_dong_csv[1]["Số giấy phép"] == "GIA-000001"
    assert cac_dong_csv[1]["Hạng"] == "B2"


# ======================= App: hiển thị/sửa loại + form nhập tay =======================

def test_app_hien_thi_va_chuan_hoa_loai_giay_to():
    """Nhãn loại giấy tờ hiển thị tiếng Việt và nhập lại không dấu vẫn về mã chuẩn."""
    # Hiển thị mã kỹ thuật thành nhãn tiếng Việt
    assert _hien_thi_gia_tri_truong("loai_giay_to", "ho_chieu") == "Hộ chiếu"
    assert _hien_thi_gia_tri_truong("loai_giay_to", "gplx") == "Giấy phép lái xe"
    assert _hien_thi_gia_tri_truong("loai_giay_to", "cccd") == "CCCD"
    # Nhập nhãn có dấu/không dấu đều chuẩn hóa về mã chuẩn
    assert _chuan_hoa_gia_tri_truong("loai_giay_to", "Hộ chiếu") == "ho_chieu"
    assert _chuan_hoa_gia_tri_truong("loai_giay_to", "ho chieu") == "ho_chieu"
    assert _chuan_hoa_gia_tri_truong("loai_giay_to", "Giấy phép lái xe") == "gplx"
    # Trường thường không bị đổi ngoài chuẩn hóa khoảng trắng
    assert _chuan_hoa_gia_tri_truong("hang", "  B2 ") == "B2"


def test_app_danh_sach_truong_bat_buoc_theo_loai():
    """Trường bắt buộc lấy đúng theo loại, CCCD vẫn tương thích khóa truong_bat_buoc."""
    # Theo cấu hình mặc định
    assert _lay_truong_bat_buoc_theo_loai(CAU_HINH, "cccd") == [
        "so_cccd",
        "ho_ten",
        "ngay_sinh",
    ]
    assert _lay_truong_bat_buoc_theo_loai(CAU_HINH, "ho_chieu") == [
        "so_ho_chieu",
        "ho_ten",
        "ngay_sinh",
        "ngay_het_han",
    ]
    assert _lay_truong_bat_buoc_theo_loai(CAU_HINH, "gplx") == [
        "so_giay_phep",
        "ho_ten",
        "ngay_sinh",
        "hang",
        "ngay_het_han",
    ]
    # Loại lạ quay về CCCD
    assert _lay_truong_bat_buoc_theo_loai(CAU_HINH, "khac") == [
        "so_cccd",
        "ho_ten",
        "ngay_sinh",
    ]
    # Cấu hình cũ truyền riêng truong_bat_buoc cho CCCD vẫn được tôn trọng
    assert _lay_truong_bat_buoc_theo_loai(
        {"truong_bat_buoc": ["ho_ten"]}, "cccd"
    ) == ["ho_ten"]


def test_app_ap_dung_gia_tri_form_doi_loai_giay_to_theo_nhan():
    """Sửa loại giấy tờ bằng nhãn tiếng Việt trên form -> ghi mã chuẩn vào BanGhi."""
    # Bản ghi GPLX giả
    ban_ghi = _ban_ghi_gplx()
    # Đổi loại giấy tờ sang Hộ chiếu bằng nhãn tiếng Việt
    tap_doi = _ap_dung_gia_tri_form(ban_ghi, {"loai_giay_to": "Hộ chiếu"})
    # Có thay đổi và lưu mã chuẩn
    assert "loai_giay_to" in tap_doi
    assert ban_ghi.loai_giay_to == "ho_chieu"
    # Nhập lại đúng nhãn hiện tại thì không tính thay đổi
    tap_doi_lan_hai = _ap_dung_gia_tri_form(ban_ghi, {"loai_giay_to": "ho chieu"})
    assert tap_doi_lan_hai == set()


def test_app_bang_chac_chan_hien_nhan_va_du_truong_moi():
    """Bảng Chắc chắn hiển thị nhãn loại giấy tờ và các trường mới."""
    # Bản ghi hộ chiếu giả
    ban_ghi = _ban_ghi_ho_chieu(so_ho_chieu="GIA123456", quoc_tich="VNM", trang_thai="chac_chan")
    # Tạo bảng với mã bản ghi
    bang = _tao_bang_chac_chan([ban_ghi], {id(ban_ghi): "BG-0001"})
    # Dòng đầu hiển thị nhãn và các trường hộ chiếu
    dong = bang.iloc[0]
    assert dong["Loại giấy tờ"] == "Hộ chiếu"
    assert dong["Số hộ chiếu"] == "GIA123456"
    assert dong["Số CCCD"] == ""
    assert dong["Quốc tịch"] == "VNM"


def test_app_nhap_tay_gplx_du_5_truong_chi_len_can_xem_lai():
    """Form nhập tay GPLX đủ 5 trường bắt buộc -> Cần xem lại kèm L12, không lên Chắc chắn."""
    # Bản ghi GPLX Chưa rõ do không đọc được
    ban_ghi = BanGhi(
        ten_file="gplx.jpg",
        loai_giay_to="gplx",
        nguon="ocr",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
    )
    # Kết quả ban đầu
    ket_qua = {"chac_chan": [], "can_xem_lai": [], "chua_ro": [ban_ghi]}
    # Người dùng nhập đủ 5 trường bắt buộc của GPLX
    gia_tri_form = {
        "so_giay_phep": "GIA-000001",
        "ho_ten": "Nguyen Van Gia",
        "ngay_sinh": "01/02/1990",
        "hang": "B2",
        "ngay_het_han": "01/02/2032",
    }
    # Lưu dữ liệu nhập tay
    ket_qua_moi = _nhap_tay_ban_ghi_chua_ro(ket_qua, ban_ghi, gia_tri_form)
    # Sang Cần xem lại, không lên Chắc chắn
    assert ban_ghi in ket_qua_moi["can_xem_lai"]
    assert ban_ghi not in ket_qua_moi["chac_chan"]
    # Đúng nguồn tay, nhập tay, chưa xác nhận
    assert ban_ghi.nguon == "tay"
    assert ban_ghi.nhap_tay is True
    assert ban_ghi.da_xac_nhan is False
    # Chỉ còn lý do L12
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L12"]
    # Dữ liệu ghi đúng vào bản ghi
    assert ban_ghi.so_giay_phep == "GIA-000001"
    assert ban_ghi.hang == "B2"
    assert ban_ghi.ngay_het_han == "01/02/2032"


def test_app_nhap_tay_ho_chieu_thieu_ngay_het_han_van_chua_ro():
    """Nhập tay hộ chiếu thiếu ngày hết hạn -> vẫn Chưa rõ với L01 + L12."""
    # Bản ghi hộ chiếu Chưa rõ
    ban_ghi = BanGhi(
        ten_file="ho_chieu.jpg",
        loai_giay_to="ho_chieu",
        nguon="ocr",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
    )
    # Kết quả ban đầu
    ket_qua = {"chac_chan": [], "can_xem_lai": [], "chua_ro": [ban_ghi]}
    # Chỉ nhập 3/4 trường bắt buộc, bỏ trống ngày hết hạn
    gia_tri_form = {
        "so_ho_chieu": "GIA123456",
        "ho_ten": "Nguyen Van Gia",
        "ngay_sinh": "01/02/1990",
        "ngay_het_han": "",
    }
    # Lưu dữ liệu nhập tay
    ket_qua_moi = _nhap_tay_ban_ghi_chua_ro(ket_qua, ban_ghi, gia_tri_form)
    # Vẫn ở Chưa rõ, không lên Cần xem lại/Chắc chắn
    assert ban_ghi in ket_qua_moi["chua_ro"]
    assert ban_ghi not in ket_qua_moi["can_xem_lai"]
    assert ban_ghi not in ket_qua_moi["chac_chan"]
    # Có L01 ngay_het_han và L12
    assert any(ly["ma"] == "L01" and ly["truong"] == "ngay_het_han" for ly in ban_ghi.ly_do)
    assert any(ly["ma"] == "L12" for ly in ban_ghi.ly_do)
