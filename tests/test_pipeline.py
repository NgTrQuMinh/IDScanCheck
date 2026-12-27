# -*- coding: utf-8 -*-
"""Kiểm thử G7.10–G7.11 cho core/pipeline.py và main.py (pytest, offline).

Chỉ dùng dữ liệu giả; mock các bước đọc ảnh/QR/OCR/AI để không cần ảnh thật,
không gọi mạng, không sửa config.py.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -m pytest -q tests\\test_pipeline.py

Kết quả mong đợi: toàn bộ test pass.
"""

from pathlib import Path

import pytest

from config import SO_TRANG_PDF_TOI_DA
from core import pipeline
from core.models import BanGhi, tao_ly_do
from tests.pdf_gia import (
    tao_pdf_mat_khau,
    tao_pdf_nhieu_trang,
)

# Số CCCD giả hợp lệ: Nam sinh năm 1990 (chữ số thứ 4 là 0, 2 số cuối năm là 90)
SO_CCCD_MAU = "001090000001"

# Chuỗi QR CCCD giả đúng 7 phần tử: so_cccd | cmnd_cu | ho_ten | ngay_sinh | gioi_tinh | noi_thuong_tru | ngay_cap
QR_MAU = "001090000001||Nguyễn Văn An|15031990|Nam|Số 1 đường Mẫu, Hà Nội|01012021"


# Hàm tiện ích tạo BanGhi OCR giả hợp lệ, cho phép ghi đè trường cần thử
def _ban_ghi_ocr_mau(**thay_doi) -> BanGhi:
    """Tạo BanGhi nguồn OCR đầy đủ trường, tin cậy cao, dữ liệu giả."""
    # Bộ dữ liệu giả hợp lệ theo quy ước L08 (Nam sinh 1990)
    du_lieu_mau = {
        "so_cccd": SO_CCCD_MAU,
        "ho_ten": "Nguyễn Văn An",
        "ngay_sinh": "15/03/1990",
        "gioi_tinh": "Nam",
        "que_quan": "Hà Nội",
        "noi_thuong_tru": "Số 1 đường Mẫu, Hà Nội",
        "ngay_cap": "01/01/2021",
        "ngay_het_han": None,
        "nguon": "ocr",
        "do_tin_cay": 0.95,
        "do_tin_cay_truong": {
            "so_cccd": 0.95,
            "ho_ten": 0.95,
            "ngay_sinh": 0.95,
        },
    }
    # Ghi đè các trường cần thay đổi cho từng ca kiểm thử
    du_lieu_mau.update(thay_doi)
    # Tách ten_file khỏi bộ dữ liệu, mặc định là ảnh OCR giả
    ten_file = du_lieu_mau.pop("ten_file", "anh_ocr.jpg")
    # Trả về BanGhi thật để đưa vào pipeline
    return BanGhi(ten_file=ten_file, **du_lieu_mau)


# Hàm tiện ích tạo file giả trên đĩa tạm để pipeline kiểm tra tồn tại/đuôi/kích thước
def _tao_file(tmp_path, ten: str = "anh.jpg", noi_dung: bytes = b"anh gia"):
    """Tạo một file giả trong thư mục tạm và trả về đường dẫn Path."""
    # Đường dẫn file trong thư mục pytest cấp
    duong_dan = tmp_path / ten
    # Ghi nội dung giả (không phải ảnh thật)
    duong_dan.write_bytes(noi_dung)
    # Trả đường dẫn để gọi pipeline
    return duong_dan


# Hàm tiện ích cài mock bước đọc ảnh và đánh giá ảnh cho mọi ca thành công
def _chuan_bi_anh_gia(monkeypatch):
    """Mock doc_anh trả ảnh giả và danh_gia_anh trả rỗng; trả ảnh giả để so identity."""
    # Đối tượng ảnh giả đại diện cho ảnh BGR đã giải mã
    anh_gia = object()
    # Mọi đường dẫn đều trả cùng ảnh giả
    monkeypatch.setattr(pipeline, "doc_anh", lambda duong_dan: anh_gia)
    # Ảnh giả không có cảnh báo chất lượng
    monkeypatch.setattr(pipeline, "danh_gia_anh", lambda anh: [])
    # Trả ảnh giả để test kiểm tra QR đọc trên đúng ảnh gốc
    return anh_gia


# Hàm tiện ích cài mock nhánh OCR thành công (QR thất bại, preprocess + OCR có dữ liệu)
def _chuan_bi_ocr_thanh_cong(
    monkeypatch,
    ban_ghi_ocr: BanGhi = None,
    do_tin_cay_dong: float = 0.95,
):
    """Cài mock QR thất bại, preprocess/OCR/sap_xep/tach_truong trả dữ liệu giả."""
    # Nếu không truyền bản ghi thì dùng bản ghi OCR mẫu
    if ban_ghi_ocr is None:
        # Tạo bản ghi OCR mẫu
        ban_ghi_ocr = _ban_ghi_ocr_mau()
    # QR không đọc được -> đi nhánh OCR
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (None, None))
    # Tiền xử lý trả ảnh giả mới và không có cảnh báo phát sinh
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (object(), []))
    # OCR trả một dòng chữ giả có độ tin cậy theo tham số (không chứa dữ liệu thật)
    dong_tho = [
        {"text": "Họ tên: Nguyễn Văn An", "do_tin_cay": do_tin_cay_dong}
    ]
    # Hàm OCR giả trả danh sách dòng cố định
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: dong_tho)
    # Sắp xếp dòng giả giữ nguyên danh sách đầu vào
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))

    # Hàm tách trường giả trả bản ghi OCR đã chuẩn bị, cập nhật đúng tên file
    def _tach_gia(cac_dong, ten_file=""):
        # Gắn tên file thật từ pipeline truyền vào
        ban_ghi_ocr.ten_file = ten_file
        # Trả bản ghi OCR giả
        return ban_ghi_ocr

    # Gắn hàm tách trường giả vào module pipeline
    monkeypatch.setattr(pipeline, "tach_truong_tu_ocr", _tach_gia)
    # Trả bản ghi OCR để test thay đổi thêm nếu cần
    return ban_ghi_ocr


# --- G7.10: kiểm tra file đầu vào ---
def test_file_sai_duoi_tra_L03(tmp_path):
    """File .bmp không thuộc jpg/jpeg/png -> chua_ro + L03."""
    # Tạo file đuôi không được phép
    duong_dan = _tao_file(tmp_path, "anh.bmp")
    # Gọi pipeline không cần mock vì sẽ dừng ở bước kiểm tra đuôi
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp chua_ro
    assert ban_ghi.trang_thai == "chua_ro"
    # Chỉ có đúng một lý do L03
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]
    # Câu thông báo đúng mẫu đặc tả
    assert ban_ghi.ly_do[0]["thong_bao"] == "File hỏng, sai định dạng hoặc quá 5 MB"
    # Tên file giữ đúng tên gốc
    assert ban_ghi.ten_file == "anh.bmp"


def test_file_khong_ton_tai_tra_L03(tmp_path):
    """Đường dẫn không tồn tại -> chua_ro + L03."""
    # Đường dẫn file không hề tồn tại
    duong_dan = tmp_path / "khong_co.jpg"
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp chua_ro kèm L03
    assert ban_ghi.trang_thai == "chua_ro"
    # Kiểm tra mã lý do
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]


def test_file_hong_tra_L03(tmp_path, monkeypatch):
    """File đúng đuôi nhưng doc_anh trả None (hỏng/không giải mã được) -> L03."""
    # Tạo file .jpg giả
    duong_dan = _tao_file(tmp_path, "hong.jpg")
    # Giả lập giải mã ảnh thất bại
    monkeypatch.setattr(pipeline, "doc_anh", lambda duong_dan: None)
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải xếp chua_ro kèm L03
    assert ban_ghi.trang_thai == "chua_ro"
    # Kiểm tra mã lý do
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]


def test_file_qua_dung_luong_tra_L03(tmp_path, monkeypatch):
    """File lớn hơn giới hạn dung lượng -> L03 và không gọi doc_anh."""
    # Hạ giới hạn xuống 4 byte để không phải tạo file 5 MB thật
    monkeypatch.setattr(pipeline, "DUNG_LUONG_TOI_DA_BYTE", 4)
    # Tạo file 5 byte theo đuôi .jpg hợp lệ
    duong_dan = _tao_file(tmp_path, "to.jpg", b"12345")
    # Đánh dấu doc_anh có bị gọi hay không
    da_goi = []
    # Mock doc_anh ghi nhận nếu bị gọi
    monkeypatch.setattr(pipeline, "doc_anh", lambda duong_dan: da_goi.append(True))
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải trả L03, chua_ro
    assert ban_ghi.trang_thai == "chua_ro"
    # Kiểm tra mã lý do
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]
    # Không được đọc file vượt dung lượng
    assert da_goi == []


# --- G7.10: nhánh QR ---
def test_qr_hop_le_tra_chac_chan_va_khong_chay_ocr(tmp_path, monkeypatch):
    """QR hợp lệ, ảnh ổn -> nguon='qr', chac_chan, không chạy OCR."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "co_qr.jpg")
    # Mock đọc ảnh và đánh giá ảnh
    anh_gia = _chuan_bi_anh_gia(monkeypatch)
    # Ghi lại các bước OCR nếu bị gọi
    da_goi_ocr = []
    # QR đọc được trên đúng ảnh gốc
    def _doc_qr_gia(anh):
        # Chỉ trả QR khi nhận đúng ảnh gốc từ doc_anh
        if anh is anh_gia:
            # Trả chuỗi QR giả
            return QR_MAU, "goc"
        # Sai ảnh thì không đọc được
        return None, None

    # Gắn mock đọc QR
    monkeypatch.setattr(pipeline, "doc_qr", _doc_qr_gia)
    # Ghi nhận nếu preprocess bị gọi
    monkeypatch.setattr(
        pipeline, "preprocess", lambda *a, **k: da_goi_ocr.append("preprocess") or (object(), [])
    )
    # Ghi nhận nếu OCR bị gọi (không được gọi khi QR thành công)
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: da_goi_ocr.append("ocr") or [])
    # Gọi pipeline mặc định
    ban_ghi = pipeline.process_file(duong_dan)
    # Nguồn dữ liệu phải là QR
    assert ban_ghi.nguon == "qr"
    # Các trường lấy từ QR
    assert ban_ghi.so_cccd == SO_CCCD_MAU
    assert ban_ghi.ho_ten == "Nguyễn Văn An"
    assert ban_ghi.ngay_sinh == "15/03/1990"
    assert ban_ghi.ngay_cap == "01/01/2021"
    # Không có lý do nghi ngờ nên lên chac_chan
    assert ban_ghi.ly_do == []
    assert ban_ghi.trang_thai == "chac_chan"
    # Không chạy OCR khi QR đã thành công
    assert da_goi_ocr == []


def test_qr_anh_mo_sinh_L04_va_ton_trong_co_bat_L04(tmp_path, monkeypatch):
    """QR hợp lệ nhưng ảnh mờ: mặc định L04 + can_xem_lai; tắt cờ thì chac_chan."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "co_qr_mo.jpg")
    # Mock đọc ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Ảnh bị đánh giá là mờ
    monkeypatch.setattr(pipeline, "danh_gia_anh", lambda anh: ["mo"])
    # QR đọc thành công
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (QR_MAU, "goc"))
    # Mặc định bat_L04_cho_qr=True -> có L04, can_xem_lai
    ban_ghi = pipeline.process_file(duong_dan)
    # Lưu cảnh báo ảnh vào bản ghi
    assert ban_ghi.canh_bao_anh == ["mo"]
    # Có lý do L04 đúng câu thông báo
    assert any(
        ly["ma"] == "L04" and ly["thong_bao"] == "Ảnh hơi mờ, nên kiểm tra kỹ"
        for ly in ban_ghi.ly_do
    )
    # Có lý do mềm nên xếp can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"
    # Tắt cờ bat_L04_cho_qr qua cau_hinh (không sửa config.py)
    ban_ghi_tat_co = pipeline.process_file(
        duong_dan, cau_hinh={"bat_L04_cho_qr": False}
    )
    # Không còn L04
    assert [ly["ma"] for ly in ban_ghi_tat_co.ly_do] == []
    # QR hợp lệ không lý do -> chac_chan
    assert ban_ghi_tat_co.trang_thai == "chac_chan"


def test_bat_doi_chieu_qr_ocr_sinh_L09_va_giu_du_lieu_qr(tmp_path, monkeypatch):
    """Bật đối chiếu QR/OCR: OCR khác họ tên -> L09, vẫn giữ dữ liệu QR."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "co_qr.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # QR đọc thành công
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (QR_MAU, "goc"))
    # Chuẩn bị nhánh OCR đối chiếu với họ tên khác QR
    ban_ghi_ocr = _chuan_bi_ocr_thanh_cong(
        monkeypatch,
        _ban_ghi_ocr_mau(ho_ten="Trần Văn Bình", que_quan=None),
    )
    # Gắn lại doc_qr vì helper đã đặt QR thất bại
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (QR_MAU, "goc"))
    # Gọi pipeline với cờ đối chiếu bật qua cau_hinh
    ban_ghi = pipeline.process_file(
        duong_dan, cau_hinh={"bat_doi_chieu_qr_ocr": True}
    )
    # Dữ liệu chính thức vẫn là QR
    assert ban_ghi.nguon == "qr"
    assert ban_ghi.ho_ten == "Nguyễn Văn An"
    # Ghi nhận trường khác nhau giữa QR và OCR
    assert ban_ghi.truong_khac_qr_ocr == ["ho_ten"]
    # Có đúng một lý do L09 cho ho_ten (không nhân đôi)
    ly_do_L09 = [ly for ly in ban_ghi.ly_do if ly["ma"] == "L09"]
    assert ly_do_L09 == [
        {
            "ma": "L09",
            "truong": "ho_ten",
            "thong_bao": "QR và OCR khác nhau ở: ho_ten",
        }
    ]
    # Có lý do mềm nên xếp can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"
    # Bản ghi OCR phải là bản giả đã chuẩn bị
    assert ban_ghi_ocr.ten_file == "co_qr.jpg"


def test_qr_chuan_hoa_so_co_dau_cham_ngay_gach_ngang_va_gioi_tinh(tmp_path, monkeypatch):
    """QR có số CCCD dấu chấm, ngày gạch ngang, giới tính 'male' -> chuẩn hóa hợp lệ."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "qr_chuan_hoa.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Chuỗi QR giả có dữ liệu cần chuẩn hóa
    chuoi_qr = " 001.090.000.001 ||Nguyễn Văn An|15-03-1990|male|Số 1 đường Mẫu, Hà Nội|01012021"
    # Mock đọc QR trả chuỗi cần chuẩn hóa
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (chuoi_qr, "goc"))
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Số CCCD được bỏ khoảng trắng và dấu chấm
    assert ban_ghi.so_cccd == "001090000001"
    # Ngày được đổi về dd/mm/yyyy
    assert ban_ghi.ngay_sinh == "15/03/1990"
    # Giới tính 'male' đổi thành 'Nam'
    assert ban_ghi.gioi_tinh == "Nam"
    # Họ tên chuẩn hóa viết hoa đầu từ
    assert ban_ghi.ho_ten == "Nguyễn Văn An"
    # Dữ liệu hợp lệ hoàn toàn -> chac_chan
    assert ban_ghi.ly_do == []
    assert ban_ghi.trang_thai == "chac_chan"


# --- G7.10: nhánh OCR và AI ---
def test_ocr_thanh_cong_mac_dinh_can_xem_lai_du_tin_cay_cao(tmp_path, monkeypatch):
    """OCR tin cậy 0.95, mọi kiểm tra hợp lệ, chưa xác nhận -> can_xem_lai, không lý do."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Cài nhánh OCR thành công với dòng tin cậy 0.95
    _chuan_bi_ocr_thanh_cong(monkeypatch, do_tin_cay_dong=0.95)
    # Gọi pipeline mặc định (không AI)
    ban_ghi = pipeline.process_file(duong_dan)
    # Nguồn phải là OCR
    assert ban_ghi.nguon == "ocr"
    # Độ tin cậy lấy từ tach_truong_tu_ocr
    assert ban_ghi.do_tin_cay == 0.95
    # Không có lý do nào (tin cậy cao, dữ liệu hợp lệ)
    assert ban_ghi.ly_do == []
    # Theo quy tắc chốt, OCR không tự lên chac_chan khi chưa xác nhận
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_ocr_tin_cay_thap_sinh_L05(tmp_path, monkeypatch):
    """OCR có độ tin cậy thấp dưới ngưỡng -> sinh lý do L05, can_xem_lai."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_thap.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR có độ tin cậy thấp 0.7
    ban_ghi_thap = _ban_ghi_ocr_mau(
        do_tin_cay=0.7,
        do_tin_cay_truong={
            "so_cccd": 0.7,
            "ho_ten": 0.7,
            "ngay_sinh": 0.7,
        },
    )
    # Cài nhánh OCR thành công với dòng cũng tin cậy thấp
    _chuan_bi_ocr_thanh_cong(
        monkeypatch, ban_ghi_ocr=ban_ghi_thap, do_tin_cay_dong=0.7
    )
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải có lý do L05 cho ít nhất một trường
    assert any(
        ly["ma"] == "L05" and ly["truong"] == "so_cccd"
        for ly in ban_ghi.ly_do
    )
    # Vẫn là can_xem_lai (L05 là lý do mềm)
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_ocr_khong_co_dong_tra_L02_va_khong_goi_ai(tmp_path, monkeypatch):
    """OCR trả [] (không có chữ) -> L02, chua_ro; không gọi AI dù bật dung_ai."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "trang.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # QR thất bại
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (None, None))
    # Tiền xử lý thành công nhưng ảnh không có chữ
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (object(), []))
    # OCR trả danh sách rỗng
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: [])
    # Ghi nhận nếu AI bị gọi
    da_goi_ai = []
    # Mock AI ghi nhận lời gọi
    monkeypatch.setattr(
        pipeline, "chuan_hoa_bang_ai", lambda van_ban: da_goi_ai.append(van_ban)
    )
    # Gọi pipeline có bật AI
    ban_ghi = pipeline.process_file(duong_dan, dung_ai=True)
    # Phải trả L02, chua_ro
    assert ban_ghi.trang_thai == "chua_ro"
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L02"]
    # Không có văn bản OCR thì không gọi AI
    assert da_goi_ai == []


def test_ocr_tra_none_tra_L13(tmp_path, monkeypatch):
    """ocr_anh trả None (lỗi hệ thống) -> chua_ro + L13, khác với L02."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_loi.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # QR thất bại
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (None, None))
    # Tiền xử lý thành công
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (object(), []))
    # OCR lỗi hệ thống trả None
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: None)
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải trả L13, chua_ro
    assert ban_ghi.trang_thai == "chua_ro"
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L13"]
    # Câu thông báo đúng mẫu
    assert ban_ghi.ly_do[0]["thong_bao"] == "Lỗi xử lý ảnh, hãy thử lại hoặc nhập tay"


def test_ocr_khong_tach_duoc_truong_nao_tra_L02(tmp_path, monkeypatch):
    """OCR có chữ nhưng tách trường ra bản ghi rỗng -> L02, chua_ro."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "khong_truong.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR rỗng hoàn toàn (không trường nào)
    ban_ghi_rong = BanGhi(ten_file="khong_truong.jpg", nguon="ocr")
    # Cài nhánh OCR thành công nhưng trả bản ghi rỗng
    _chuan_bi_ocr_thanh_cong(monkeypatch, ban_ghi_ocr=ban_ghi_rong)
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải trả L02, chua_ro
    assert ban_ghi.trang_thai == "chua_ro"
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L02"]


def test_preprocess_tra_none_tra_L13(tmp_path, monkeypatch):
    """Ảnh đọc được nhưng preprocess không trả ảnh -> L13, chua_ro."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "pp_loi.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # QR thất bại
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (None, None))
    # Tiền xử lý thất bại trả None
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (None, []))
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Phải trả L13, chua_ro
    assert ban_ghi.trang_thai == "chua_ro"
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L13"]


def test_ngoai_le_bat_ngo_tra_L13(tmp_path, monkeypatch):
    """Ngoại lệ bất ngờ trong xử lý -> chua_ro + L13, không làm sập chương trình."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "loi_bat_ngo.jpg")

    # Mock doc_anh ném ngoại lệ bất ngờ
    def _doc_anh_loi(duong_dan):
        # Ném lỗi giả lập sự cố ngoài dự kiến
        raise RuntimeError("loi gia lap")

    # Gắn mock gây lỗi
    monkeypatch.setattr(pipeline, "doc_anh", _doc_anh_loi)
    # Gọi pipeline phải trả bản ghi L13 thay vì ném lỗi
    ban_ghi = pipeline.process_file(duong_dan)
    # Kiểm tra trạng thái và mã lý do
    assert ban_ghi.trang_thai == "chua_ro"
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L13"]
    # Tên file vẫn được giữ
    assert ban_ghi.ten_file == "loi_bat_ngo.jpg"


def test_ocr_anh_mo_sinh_L04_va_giu_canh_bao_anh(tmp_path, monkeypatch):
    """OCR thành công nhưng ảnh bị đánh giá tối -> sinh L04, can_xem_lai."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_toi.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Ảnh bị đánh giá là quá tối
    monkeypatch.setattr(pipeline, "danh_gia_anh", lambda anh: ["qua_toi"])
    # Cài nhánh OCR thành công
    _chuan_bi_ocr_thanh_cong(monkeypatch)
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Cảnh báo ảnh được giữ lại trên bản ghi
    assert ban_ghi.canh_bao_anh == ["qua_toi"]
    # Có đúng lý do L04 với câu thông báo tương ứng
    assert any(
        ly["ma"] == "L04"
        and ly["thong_bao"] == "Ảnh quá tối, nên kiểm tra kỹ"
        for ly in ban_ghi.ly_do
    )
    # Có lý do mềm nên xếp can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_canh_bao_anh_ban_dau_va_preprocess_duoc_gop_khong_trung(tmp_path, monkeypatch):
    """Cảnh báo ảnh ban đầu và cảnh báo preprocess bị trùng thì chỉ giữ một lần."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_gop.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Cảnh báo ban đầu là mờ
    monkeypatch.setattr(pipeline, "danh_gia_anh", lambda anh: ["mo"])
    # Cài nhánh OCR thành công rồi ghi đè preprocess trả cảnh báo trùng + mới
    _chuan_bi_ocr_thanh_cong(monkeypatch)
    monkeypatch.setattr(
        pipeline, "preprocess", lambda anh, *a, **k: (object(), ["mo", "qua_sang"])
    )
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Danh sách cảnh báo gộp không trùng theo thứ tự xuất hiện
    assert ban_ghi.canh_bao_anh == ["mo", "qua_sang"]
    # Mỗi cảnh báo chỉ sinh một lý do L04
    ly_do_L04 = [ly for ly in ban_ghi.ly_do if ly["ma"] == "L04"]
    assert len(ly_do_L04) == 2
    # Vẫn xếp can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_ocr_chuan_hoa_so_ngay_gioi_tinh_ho_ten(tmp_path, monkeypatch):
    """OCR có dữ liệu cần chuẩn hóa (chấm/khoảng trắng/ngày 8 số/male) -> hợp lệ."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_chuan_hoa.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR có dữ liệu chưa chuẩn hóa
    ban_ghi_ocr = _ban_ghi_ocr_mau(
        so_cccd=" 001.090.000.001 ",
        ho_ten="  nguyễn   văn an ",
        ngay_sinh="15031990",
        gioi_tinh="male",
    )
    # Cài nhánh OCR thành công với bản ghi trên
    _chuan_bi_ocr_thanh_cong(monkeypatch, ban_ghi_ocr=ban_ghi_ocr)
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Số CCCD bỏ khoảng trắng và dấu chấm
    assert ban_ghi.so_cccd == SO_CCCD_MAU
    # Ngày 8 số đổi sang dd/mm/yyyy
    assert ban_ghi.ngay_sinh == "15/03/1990"
    # Giới tính male đổi thành Nam
    assert ban_ghi.gioi_tinh == "Nam"
    # Họ tên gộp khoảng trắng và viết hoa đầu từ
    assert ban_ghi.ho_ten == "Nguyễn Văn An"
    # Dữ liệu hợp lệ, chưa có lý do nào
    assert ban_ghi.ly_do == []
    # OCR chưa xác nhận nên vẫn can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_ocr_ngay_dinh_dang_khac_duoc_doi_ve_dd_mm_yyyy(tmp_path, monkeypatch):
    """OCR ngày dạng dd-mm-yyyy hoặc dd.mm.yyyy được đổi về dd/mm/yyyy."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_ngay.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR có ngày gạch ngang và dấu chấm
    ban_ghi_ocr = _ban_ghi_ocr_mau(
        ngay_sinh="15-03-1990", ngay_cap="01.01.2021"
    )
    # Cài nhánh OCR thành công
    _chuan_bi_ocr_thanh_cong(monkeypatch, ban_ghi_ocr=ban_ghi_ocr)
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Các ngày đều được đổi về dạng dd/mm/yyyy
    assert ban_ghi.ngay_sinh == "15/03/1990"
    assert ban_ghi.ngay_cap == "01/01/2021"


def test_ocr_so_cccd_gach_ngang_giu_nguyen_va_sinh_L06(tmp_path, monkeypatch):
    """Số CCCD có gạch ngang không bị xóa -> L06, dữ liệu giữ nguyên."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_gach_ngang.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR có số CCCD chứa dấu gạch ngang
    ban_ghi_ocr = _ban_ghi_ocr_mau(so_cccd="001-090-000-001")
    # Cài nhánh OCR thành công
    _chuan_bi_ocr_thanh_cong(monkeypatch, ban_ghi_ocr=ban_ghi_ocr)
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Dấu gạch ngang được giữ nguyên để L06 phát hiện
    assert ban_ghi.so_cccd == "001-090-000-001"
    # Có lý do L06 cho so_cccd
    assert any(
        ly["ma"] == "L06" and ly["truong"] == "so_cccd" for ly in ban_ghi.ly_do
    )
    # L06 là lý do mềm nên vẫn can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_qr_ngay_sai_dinh_dang_giu_goc_va_sinh_L07(tmp_path, monkeypatch):
    """QR có ngày sinh không đổi được -> giữ nguyên chuỗi để L07 phát hiện."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "qr_ngay_sai.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Chuỗi QR có ngày sinh chỉ là năm "1990"
    chuoi_qr = "001090000001||Nguyễn Văn An|1990|Nam|Số 1 đường Mẫu, Hà Nội|01012021"
    # Mock QR đọc được chuỗi trên
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (chuoi_qr, "goc"))
    # Gọi pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # Ngày sai định dạng được giữ nguyên
    assert ban_ghi.ngay_sinh == "1990"
    # Có lý do L07 cho ngay_sinh
    assert any(
        ly["ma"] == "L07" and ly["truong"] == "ngay_sinh" for ly in ban_ghi.ly_do
    )
    # Có lý do mềm -> can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_cau_hinh_truyen_vao_duoc_dung_cho_nguong_tin_cay_ocr(tmp_path, monkeypatch):
    """cau_hinh hạ ngưỡng tin cậy OCR -> không còn L05 cho các trường 0.7."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_nguong.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR có độ tin cậy 0.7 ở cả chung và các trường
    ban_ghi_thap = _ban_ghi_ocr_mau(
        do_tin_cay=0.7,
        do_tin_cay_truong={"so_cccd": 0.7, "ho_ten": 0.7, "ngay_sinh": 0.7},
    )
    # Cài nhánh OCR thành công (dòng OCR vẫn 0.95 nên không sinh cảnh báo OCR chung)
    _chuan_bi_ocr_thanh_cong(monkeypatch, ban_ghi_ocr=ban_ghi_thap)
    # Gọi pipeline với ngưỡng 0.6 truyền qua cau_hinh (không sửa config.py)
    ban_ghi = pipeline.process_file(
        duong_dan, cau_hinh={"nguong_tin_cay_ocr": 0.6}
    )
    # Không còn lý do L05 vì 0.7 >= 0.6
    assert [ly for ly in ban_ghi.ly_do if ly["ma"] == "L05"] == []
    # OCR chưa xác nhận nên vẫn can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


# --- G7.10: nhánh AI tùy chọn ---
def test_khong_bat_dung_ai_thi_khong_goi_ai(tmp_path, monkeypatch):
    """Mặc định dung_ai=False: không gọi AI, nguồn vẫn là ocr."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_khong_ai.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Cài nhánh OCR thành công
    _chuan_bi_ocr_thanh_cong(monkeypatch)
    # Ghi nhận nếu AI bị gọi
    da_goi_ai = []
    # Mock AI ghi nhận lời gọi
    monkeypatch.setattr(
        pipeline, "chuan_hoa_bang_ai", lambda van_ban: da_goi_ai.append(van_ban)
    )
    # Gọi pipeline mặc định
    ban_ghi = pipeline.process_file(duong_dan)
    # AI không được gọi
    assert da_goi_ai == []
    # Nguồn dữ liệu là OCR
    assert ban_ghi.nguon == "ocr"


def test_bat_dung_ai_thanh_cong_dung_du_lieu_ai_va_giu_tin_cay_ocr(tmp_path, monkeypatch):
    """dung_ai=True và AI thành công -> nguon='ai', độ tin cậy lấy theo OCR."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_ai.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR mẫu có độ tin cậy 0.95
    ban_ghi_ocr = _ban_ghi_ocr_mau()
    # Cài nhánh OCR thành công
    _chuan_bi_ocr_thanh_cong(monkeypatch, ban_ghi_ocr=ban_ghi_ocr)
    # Văn bản AI nhận được và số lần gọi
    da_goi = []

    # AI giả trả dữ liệu đầy đủ 8 trường
    def _ai_gia(van_ban):
        # Ghi lại văn bản OCR truyền sang AI
        da_goi.append(van_ban)
        # Trả dữ liệu AI giả (đủ 8 trường) kèm lý do giả
        return (
            {
                "so_cccd": SO_CCCD_MAU,
                "ho_ten": "Nguyễn Văn An",
                "ngay_sinh": "15/03/1990",
                "gioi_tinh": "Nam",
                "que_quan": "Hà Nội",
                "noi_thuong_tru": "Số 1 đường Mẫu, Hà Nội",
                "ngay_cap": "01/01/2021",
                "ngay_het_han": None,
            },
            "thanh cong",
        )

    # Gắn mock AI
    monkeypatch.setattr(pipeline, "chuan_hoa_bang_ai", _ai_gia)
    # Gọi pipeline có bật AI
    ban_ghi = pipeline.process_file(duong_dan, dung_ai=True)
    # AI được gọi đúng một lần với văn bản ghép từ dòng OCR
    assert da_goi == ["Họ tên: Nguyễn Văn An"]
    # Nguồn dữ liệu chuyển sang ai
    assert ban_ghi.nguon == "ai"
    # Dữ liệu lấy từ AI
    assert ban_ghi.so_cccd == SO_CCCD_MAU
    assert ban_ghi.ho_ten == "Nguyễn Văn An"
    # Độ tin cậy chung và theo trường lấy theo OCR
    assert ban_ghi.do_tin_cay == 0.95
    assert ban_ghi.do_tin_cay_truong["so_cccd"] == 0.95
    # Không có lý do nghi ngờ
    assert ban_ghi.ly_do == []
    # AI chưa được xác nhận nên không tự lên chac_chan
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_bat_dung_ai_loi_thi_quay_ve_ocr_va_reset_bo_dem_mot_lan(tmp_path, monkeypatch):
    """AI trả None -> fallback OCR; bộ đếm AI được đặt lại đúng một lần."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_ai_loi.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Cài nhánh OCR thành công
    _chuan_bi_ocr_thanh_cong(monkeypatch)
    # Đếm số lần đặt lại bộ đếm AI
    so_lan_reset = []
    # Mock bộ đếm AI ghi nhận
    monkeypatch.setattr(
        pipeline, "dat_lai_bo_dem_ai", lambda: so_lan_reset.append(1)
    )
    # AI giả lỗi trả (None, lý do)
    monkeypatch.setattr(
        pipeline, "chuan_hoa_bang_ai", lambda van_ban: (None, "loi gia lap")
    )
    # Gọi pipeline có bật AI
    ban_ghi = pipeline.process_file(duong_dan, dung_ai=True)
    # Bộ đếm AI được đặt lại đúng một lần
    assert so_lan_reset == [1]
    # Quay về dữ liệu OCR
    assert ban_ghi.nguon == "ocr"
    assert ban_ghi.so_cccd == SO_CCCD_MAU
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_bat_dung_ai_cuu_ban_ghi_ocr_khong_tach_duoc_truong(tmp_path, monkeypatch):
    """OCR có chữ nhưng không tách được trường nào; AI thành công -> dùng AI, không L02."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_rong_ai.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR rỗng hoàn toàn
    ban_ghi_rong = BanGhi(ten_file="ocr_rong_ai.jpg", nguon="ocr")
    # Cài nhánh OCR thành công nhưng trả bản ghi rỗng
    _chuan_bi_ocr_thanh_cong(monkeypatch, ban_ghi_ocr=ban_ghi_rong)
    # AI giả trả đủ dữ liệu
    monkeypatch.setattr(
        pipeline,
        "chuan_hoa_bang_ai",
        lambda van_ban: (
            {
                "so_cccd": SO_CCCD_MAU,
                "ho_ten": "Nguyễn Văn An",
                "ngay_sinh": "15/03/1990",
                "gioi_tinh": "Nam",
                "que_quan": "Hà Nội",
                "noi_thuong_tru": "Số 1 đường Mẫu, Hà Nội",
                "ngay_cap": "01/01/2021",
                "ngay_het_han": None,
            },
            "thanh cong",
        ),
    )
    # Gọi pipeline có bật AI
    ban_ghi = pipeline.process_file(duong_dan, dung_ai=True)
    # Dùng kết quả AI, không phải L02
    assert ban_ghi.nguon == "ai"
    assert ban_ghi.so_cccd == SO_CCCD_MAU
    assert [ly for ly in ban_ghi.ly_do if ly["ma"] == "L02"] == []
    # OCR không có độ tin cậy nên AI cũng thiếu tin cậy -> có L05 cho trường bắt buộc
    assert any(
        ly["ma"] == "L05" and ly["truong"] == "so_cccd" for ly in ban_ghi.ly_do
    )
    # Có lý do mềm nên can_xem_lai
    assert ban_ghi.trang_thai == "can_xem_lai"


def test_bat_dung_ai_loi_va_ocr_rong_thi_tra_L02(tmp_path, monkeypatch):
    """AI lỗi fallback về OCR rỗng (không trường CCCD nào) -> L02, chua_ro."""
    # Tạo file ảnh giả
    duong_dan = _tao_file(tmp_path, "ocr_rong_fallback.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Bản ghi OCR rỗng
    ban_ghi_rong = BanGhi(ten_file="ocr_rong_fallback.jpg", nguon="ocr")
    # Cài nhánh OCR thành công với bản ghi rỗng
    _chuan_bi_ocr_thanh_cong(monkeypatch, ban_ghi_ocr=ban_ghi_rong)
    # Mock AI lỗi
    monkeypatch.setattr(
        pipeline, "chuan_hoa_bang_ai", lambda van_ban: (None, "loi gia lap")
    )
    # Gọi pipeline có bật AI
    ban_ghi = pipeline.process_file(duong_dan, dung_ai=True)
    # Phải trả L02, chua_ro
    assert ban_ghi.trang_thai == "chua_ro"
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L02"]


# --- G7.11: process_nhieu ---
def test_process_nhieu_input_rong_hoac_sai_kieu_tra_dict_rong_moi_lan():
    """Đầu vào không phải list/tuple hoặc rỗng -> dict 3 list rỗng mới mỗi lần gọi."""
    # Các đầu vào không hợp lệ cần trả rỗng an toàn
    for dau_vao in (None, "abc", 123, [], ()):
        # Gọi process_nhieu với đầu vào cần thử
        ket_qua = pipeline.process_nhieu(dau_vao)
        # Phải có đủ 3 khóa đúng thứ tự
        assert list(ket_qua.keys()) == ["chac_chan", "can_xem_lai", "chua_ro"]
        # Cả 3 nhóm đều rỗng
        assert ket_qua == {"chac_chan": [], "can_xem_lai": [], "chua_ro": []}
    # Gọi hai lần để chắc chắn không dùng chung tham chiếu list
    ket_qua_1 = pipeline.process_nhieu([])
    ket_qua_2 = pipeline.process_nhieu(())
    # Dict và 3 list đều là đối tượng mới
    assert ket_qua_1 is not ket_qua_2
    assert ket_qua_1["chac_chan"] is not ket_qua_2["chac_chan"]
    assert ket_qua_1["can_xem_lai"] is not ket_qua_2["can_xem_lai"]
    assert ket_qua_1["chua_ro"] is not ket_qua_2["chua_ro"]


def test_process_nhieu_trung_so_cccd_sinh_L10_va_goi_callback_dung_thu_tu(
    tmp_path, monkeypatch
):
    """Hai ảnh QR cùng số CCCD: cả hai bị L10, chuyển can_xem_lai, callback đúng thứ tự."""
    # Tạo hai file ảnh giả
    file_1 = _tao_file(tmp_path, "mot.jpg")
    file_2 = _tao_file(tmp_path, "hai.jpg")
    # Mock đọc ảnh/đánh giá ảnh cho cả hai
    _chuan_bi_anh_gia(monkeypatch)
    # Cả hai đọc được cùng một QR hợp lệ
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (QR_MAU, "goc"))
    # Ghi lại các lần callback được gọi
    cac_lan_goi = []

    # Callback ghi (số đã xong, tổng số, tên file)
    def _callback(da_xong, tong_so, ban_ghi):
        # Lưu lại thông tin tiến độ
        cac_lan_goi.append((da_xong, tong_so, ban_ghi.ten_file))

    # Gọi process_nhieu với hai ảnh
    ket_qua = pipeline.process_nhieu(
        [file_1, file_2], callback_tien_do=_callback
    )
    # Callback được gọi đúng thứ tự sau mỗi ảnh
    assert cac_lan_goi == [(1, 2, "mot.jpg"), (2, 2, "hai.jpg")]
    # Không còn bản ghi nào ở nhóm chac_chan hay chua_ro
    assert ket_qua["chac_chan"] == []
    assert ket_qua["chua_ro"] == []
    # Cả hai bản ghi chuyển sang can_xem_lai theo đúng thứ tự đầu vào
    assert [bg.ten_file for bg in ket_qua["can_xem_lai"]] == ["mot.jpg", "hai.jpg"]
    # Mỗi bản ghi có đúng một lý do L10 nhắc tên file còn lại
    for ban_ghi, ten_file_kia in zip(
        ket_qua["can_xem_lai"], ["hai.jpg", "mot.jpg"]
    ):
        # Trạng thái cuối cùng là can_xem_lai
        assert ban_ghi.trang_thai == "can_xem_lai"
        # Lý do L10 đúng thông báo theo tên file kia
        assert ban_ghi.ly_do == [
            {
                "ma": "L10",
                "truong": "so_cccd",
                "thong_bao": f"Trùng số CCCD với ảnh {ten_file_kia}",
            }
        ]


def test_process_nhieu_callback_loi_va_anh_loi_khong_dung_ca_lo(tmp_path, monkeypatch):
    """Callback ném lỗi và có ảnh sai định dạng: lô vẫn chạy tiếp, ảnh lỗi có L03."""
    # Một file sai định dạng và một file ảnh hợp lệ
    file_loi = _tao_file(tmp_path, "anh_loi.bmp", b"khong phai anh")
    file_ok = _tao_file(tmp_path, "anh_ok.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # Ảnh hợp lệ đọc được QR
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (QR_MAU, "goc"))
    # Đếm số lần callback được gọi trước khi ném lỗi
    so_lan_goi = []

    # Callback luôn ném lỗi để kiểm tra pipeline bỏ qua
    def _callback_loi(da_xong, tong_so, ban_ghi):
        # Ghi nhận lần gọi
        so_lan_goi.append(da_xong)
        # Ném lỗi giả lập callback hỏng
        raise RuntimeError("loi callback gia lap")

    # Gọi process_nhieu: không được văng ngoại lệ
    ket_qua = pipeline.process_nhieu(
        [file_loi, file_ok], callback_tien_do=_callback_loi
    )
    # Callback vẫn được gọi cho cả hai ảnh dù lần đầu ném lỗi
    assert so_lan_goi == [1, 2]
    # Ảnh sai định dạng nằm ở chua_ro với L03
    assert [bg.ten_file for bg in ket_qua["chua_ro"]] == ["anh_loi.bmp"]
    assert [ly["ma"] for ly in ket_qua["chua_ro"][0].ly_do] == ["L03"]
    # Ảnh hợp lệ vẫn xử lý thành công ở chac_chan
    assert [bg.ten_file for bg in ket_qua["chac_chan"]] == ["anh_ok.jpg"]
    # Không có bản ghi ngoài dự kiến ở can_xem_lai
    assert ket_qua["can_xem_lai"] == []


def test_process_nhieu_giu_thu_tu_va_gom_dung_3_nhom(tmp_path, monkeypatch):
    """Lô 3 ảnh (QR rõ, QR mờ, file lỗi) gom đúng 3 nhóm và giữ thứ tự ở mỗi nhóm."""
    # Ba file theo thứ tự đầu vào: ảnh QR rõ, file lỗi, ảnh QR mờ
    file_qr_ro = _tao_file(tmp_path, "ro.jpg")
    file_loi = _tao_file(tmp_path, "loi.bmp")
    file_qr_mo = _tao_file(tmp_path, "mo.jpg")

    # Hai ảnh giả mới cho hai lần gọi doc_anh hợp lệ
    anh_da_tao = []

    # doc_anh trả ảnh giả theo thứ tự gọi (file lỗi không gọi doc_anh)
    def _doc_anh_gia(duong_dan):
        # Tạo object ảnh giả mới
        anh_moi = object()
        # Lưu lại để doc_qr nhận diện
        anh_da_tao.append(anh_moi)
        # Trả ảnh giả
        return anh_moi

    # Gắn mock đọc ảnh
    monkeypatch.setattr(pipeline, "doc_anh", _doc_anh_gia)
    # Ảnh đọc được: ảnh đầu rõ, ảnh sau mờ
    monkeypatch.setattr(
        pipeline,
        "danh_gia_anh",
        lambda anh: ["mo"] if anh is anh_da_tao[1] else [],
    )
    # Chuỗi QR cho ảnh thứ hai với số CCCD khác để không bị L10
    qr_2 = "002095000002||Nguyễn Văn Bình|20051995|Nam|Số 2 đường Mẫu, Hà Nội|02022022"

    # doc_qr trả QR khác nhau theo ảnh
    def _doc_qr_gia(anh):
        # Ảnh đầu tiên trả QR mẫu
        if anh is anh_da_tao[0]:
            # Trả QR số 1
            return QR_MAU, "goc"
        # Ảnh thứ hai trả QR số 2
        return qr_2, "goc"

    # Gắn mock đọc QR
    monkeypatch.setattr(pipeline, "doc_qr", _doc_qr_gia)
    # Gọi process_nhieu với danh sách là tuple để kiểm tra chấp nhận tuple
    ket_qua = pipeline.process_nhieu((file_qr_ro, file_loi, file_qr_mo))
    # Ảnh QR rõ nằm ở chac_chan
    assert [bg.ten_file for bg in ket_qua["chac_chan"]] == ["ro.jpg"]
    # Ảnh QR mờ sinh L04 nên nằm ở can_xem_lai
    assert [bg.ten_file for bg in ket_qua["can_xem_lai"]] == ["mo.jpg"]
    assert [ly["ma"] for ly in ket_qua["can_xem_lai"][0].ly_do] == ["L04"]
    # File lỗi nằm ở chua_ro với L03
    assert [bg.ten_file for bg in ket_qua["chua_ro"]] == ["loi.bmp"]
    assert [ly["ma"] for ly in ket_qua["chua_ro"][0].ly_do] == ["L03"]


def test_process_nhieu_bat_ai_reset_bo_dem_mot_lan_va_goi_ai_moi_anh(tmp_path, monkeypatch):
    """dung_ai=True trong process_nhieu: reset bộ đếm đúng 1 lần, AI gọi cho từng ảnh OCR."""
    # Hai file ảnh giả
    file_1 = _tao_file(tmp_path, "ai_mot.jpg")
    file_2 = _tao_file(tmp_path, "ai_hai.jpg")
    # Mock đọc ảnh/đánh giá ảnh
    _chuan_bi_anh_gia(monkeypatch)
    # QR thất bại ở cả hai ảnh
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (None, None))
    # Tiền xử lý thành công
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (object(), []))
    # OCR trả một dòng chữ giả
    monkeypatch.setattr(
        pipeline,
        "ocr_anh",
        lambda anh: [{"text": "Họ tên: Nguyễn Văn An", "do_tin_cay": 0.95}],
    )
    # Sắp xếp dòng giữ nguyên
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))
    # Hai bản ghi OCR khác số CCCD để không bị L10
    hai_ban_ghi = [
        _ban_ghi_ocr_mau(ten_file="ai_mot.jpg"),
        _ban_ghi_ocr_mau(
            ten_file="ai_hai.jpg",
            so_cccd="002095000002",
            ngay_sinh="20/05/1995",
        ),
    ]

    # tach_truong_tu_ocr trả lần lượt hai bản ghi theo thứ tự gọi
    def _tach_gia(cac_dong, ten_file=""):
        # Lấy bản ghi kế tiếp trong danh sách
        ban_ghi = hai_ban_ghi.pop(0)
        # Gắn đúng tên file pipeline truyền vào
        ban_ghi.ten_file = ten_file
        # Trả bản ghi OCR
        return ban_ghi

    # Gắn mock tách trường
    monkeypatch.setattr(pipeline, "tach_truong_tu_ocr", _tach_gia)
    # Đếm số lần reset bộ đếm AI và số lần gọi AI
    so_lan_reset = []
    so_lan_goi_ai = []
    # Mock bộ đếm AI
    monkeypatch.setattr(
        pipeline, "dat_lai_bo_dem_ai", lambda: so_lan_reset.append(1)
    )

    # AI giả lỗi để fallback OCR và đếm số lần gọi
    def _ai_gia(van_ban):
        # Ghi nhận lời gọi AI
        so_lan_goi_ai.append(van_ban)
        # Trả lỗi giả lập
        return None, "loi gia lap"

    # Gắn mock AI
    monkeypatch.setattr(pipeline, "chuan_hoa_bang_ai", _ai_gia)
    # Gọi process_nhieu có bật AI
    ket_qua = pipeline.process_nhieu([file_1, file_2], dung_ai=True)
    # Bộ đếm AI chỉ đặt lại đúng một lần cho cả lô
    assert so_lan_reset == [1]
    # AI được gọi một lần cho mỗi ảnh không phải QR
    assert len(so_lan_goi_ai) == 2
    # Cả hai bản ghi fallback về OCR và nằm ở can_xem_lai theo thứ tự
    assert [bg.ten_file for bg in ket_qua["can_xem_lai"]] == [
        "ai_mot.jpg",
        "ai_hai.jpg",
    ]
    assert all(bg.nguon == "ocr" for bg in ket_qua["can_xem_lai"])
    # Không có bản ghi nào ở nhóm khác
    assert ket_qua["chac_chan"] == []
    assert ket_qua["chua_ro"] == []


# --- G7.11: main.py in kết quả theo 3 nhóm ---
def test_main_in_tong_ket_theo_thu_tu_3_nhom(capsys):
    """in_tong_ket in đủ 3 nhóm theo thứ tự chac_chan -> can_xem_lai -> chua_ro."""
    # Import main (không chạy main vì đã có if __name__)
    import main

    # Bản ghi nhóm chắc chắn
    ban_ghi_chac = BanGhi(
        ten_file="chac.jpg",
        so_cccd=SO_CCCD_MAU,
        ho_ten="Nguyễn Văn An",
        ngay_sinh="15/03/1990",
        nguon="qr",
        trang_thai="chac_chan",
    )
    # Bản ghi nhóm cần xem lại có lý do L10
    ban_ghi_xem = BanGhi(
        ten_file="xem.jpg",
        so_cccd=SO_CCCD_MAU,
        ho_ten="Nguyễn Văn An",
        ngay_sinh="15/03/1990",
        nguon="qr",
        trang_thai="can_xem_lai",
        ly_do=[tao_ly_do("L10", "so_cccd", "Trùng số CCCD với ảnh chac.jpg")],
    )
    # Bản ghi nhóm chưa rõ có lý do L03
    ban_ghi_ro = BanGhi(
        ten_file="ro.bmp",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L03", None, "File hỏng, sai định dạng hoặc quá 5 MB")],
    )
    # Gọi hàm in tổng kết với dict 3 nhóm
    main.in_tong_ket(
        {
            "chac_chan": [ban_ghi_chac],
            "can_xem_lai": [ban_ghi_xem],
            "chua_ro": [ban_ghi_ro],
        }
    )
    # Lấy nội dung đã in ra
    out = capsys.readouterr().out
    # Đủ tên 3 nhóm tiếng Việt có dấu
    assert "Chắc chắn" in out
    assert "Cần xem lại" in out
    assert "Chưa rõ" in out
    # Thứ tự in nhóm đúng quy ước
    assert out.index("Chắc chắn") < out.index("Cần xem lại") < out.index("Chưa rõ")
    # Chi tiết bản ghi và mã lý do được in ra
    assert "chac.jpg" in out
    assert "xem.jpg" in out
    assert "[L10]" in out
    assert "ro.bmp" in out
    assert "[L03]" in out

# G11.02: main.py mặc định che số CCCD, chỉ hiện đầy đủ khi truyền che_so_cccd=False
def test_g11_02_main_mac_dinh_che_cccd_va_cho_hien_day_du(capsys):
    """Kiểm tra in_ban_ghi và in_tong_ket che số CCCD mặc định, có cờ mở đầy đủ."""
    # Import main (không chạy main vì đã có if __name__)
    import main

    # Bản ghi giả hợp lệ có số CCCD mẫu
    ban_ghi = BanGhi(
        ten_file="anh_mau.jpg",
        so_cccd=SO_CCCD_MAU,
        ho_ten="Nguyễn Văn An",
        nguon="qr",
        trang_thai="chac_chan",
    )
    # Mặc định in một bản ghi thì che số CCCD, chỉ còn 4 số cuối
    main.in_ban_ghi(ban_ghi)
    out_che = capsys.readouterr().out
    assert "********0001" in out_che
    assert SO_CCCD_MAU not in out_che
    # Truyền che_so_cccd=False thì in đầy đủ số CCCD
    main.in_ban_ghi(ban_ghi, che_so_cccd=False)
    out_day_du = capsys.readouterr().out
    assert SO_CCCD_MAU in out_day_du
    # Bảng tổng kết cũng che mặc định
    ket_qua_mau = {
        "chac_chan": [ban_ghi],
        "can_xem_lai": [],
        "chua_ro": [],
    }
    main.in_tong_ket(ket_qua_mau)
    out_tong_ket_che = capsys.readouterr().out
    assert "********0001" in out_tong_ket_che
    assert SO_CCCD_MAU not in out_tong_ket_che
    # Bảng tổng kết hiện đầy đủ khi tắt cờ che
    main.in_tong_ket(ket_qua_mau, che_so_cccd=False)
    out_tong_ket_day_du = capsys.readouterr().out
    assert SO_CCCD_MAU in out_tong_ket_day_du


# G11.02: tách cờ --hien-day-du khỏi danh sách đường dẫn ảnh trước khi xử lý
def test_g11_02_tach_co_hien_day_du_khoi_danh_sach_duong_dan():
    """Kiểm tra cờ --hien-day-du được nhận đúng vị trí và bỏ khỏi danh sách ảnh."""
    # Import main để gọi hàm tách tham số thuần
    import main

    # Không có cờ thì giữ nguyên danh sách ảnh và trạng thái che
    assert main._tach_tham_so(["anh1.jpg", "anh2.png"]) == (
        ["anh1.jpg", "anh2.png"],
        False,
    )
    # Cờ đứng giữa danh sách vẫn được nhận và bỏ khỏi danh sách ảnh
    assert main._tach_tham_so(["anh1.jpg", "--hien-day-du", "anh2.png"]) == (
        ["anh1.jpg", "anh2.png"],
        True,
    )
    # Chỉ truyền mỗi cờ thì danh sách ảnh rỗng, main sẽ in hướng dẫn
    assert main._tach_tham_so(["--hien-day-du"]) == ([], True)

# G13.01: PDF nhiều trang -> mỗi trang một bản ghi, tiến độ tính theo trang
def test_g13_01_process_nhieu_pdf_nhieu_trang_va_anh_giu_thu_tu_tien_do(
    tmp_path, monkeypatch
):
    """Lô 1 ảnh + PDF 2 trang: 3 bản ghi đúng thứ tự, callback tiến độ theo trang."""
    # Ảnh đầu vào và PDF 2 trang trắng giả
    file_anh = _tao_file(tmp_path, "anh.jpg")
    file_pdf = tao_pdf_nhieu_trang(tmp_path / "ho_so.pdf", 2)
    # Mock đọc ảnh/đánh giá ảnh cho cả ảnh thường lẫn trang PDF
    _chuan_bi_anh_gia(monkeypatch)
    # QR khác số CCCD giữa ảnh và trang 1; trang 2 không có QR -> nhánh OCR
    qr_2 = "002095000002||Nguyễn Văn Bình|20051995|Nam|Số 2 đường Mẫu, Hà Nội|02022022"
    # Lần lượt kết quả doc_qr theo thứ tự: ảnh, trang 1, trang 2
    ds_qr = iter([(QR_MAU, "goc"), (qr_2, "goc"), (None, None)])
    # Gắn mock đọc QR theo kịch bản
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: next(ds_qr))
    # Mock nhánh OCR thành công cho trang 2, số CCCD khác để không bị L10
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (object(), []))
    monkeypatch.setattr(
        pipeline,
        "ocr_anh",
        lambda anh: [{"text": "Họ tên: Nguyễn Văn An", "do_tin_cay": 0.95}],
    )
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))

    # Hàm tách trường giả trả bản ghi OCR khác số CCCD với QR
    def _tach_gia(cac_dong, ten_file=""):
        # Tạo bản ghi OCR với số CCCD khác, hợp lệ theo giới tính/năm sinh
        return _ban_ghi_ocr_mau(
            ten_file=ten_file,
            so_cccd="003097000003",
            ngay_sinh="20/05/1997",
        )

    monkeypatch.setattr(pipeline, "tach_truong_tu_ocr", _tach_gia)
    # Ghi lại các lần callback
    cac_lan_goi = []

    # Callback ghi (số đã xong, tổng số đơn vị theo trang, tên file)
    def _callback(da_xong, tong_so, ban_ghi):
        cac_lan_goi.append((da_xong, tong_so, ban_ghi.ten_file))

    # Chạy cả lô theo thứ tự ảnh trước, PDF sau
    ket_qua = pipeline.process_nhieu(
        [file_anh, file_pdf], callback_tien_do=_callback
    )
    # Tổng đơn vị tiến độ = 1 ảnh + 2 trang PDF
    assert cac_lan_goi == [
        (1, 3, "anh.jpg"),
        (2, 3, "ho_so.pdf - trang 1"),
        (3, 3, "ho_so.pdf - trang 2"),
    ]
    # Bản ghi QR rõ ở chac_chan, bản ghi OCR ở can_xem_lai
    assert [bg.ten_file for bg in ket_qua["chac_chan"]] == [
        "anh.jpg",
        "ho_so.pdf - trang 1",
    ]
    assert [bg.ten_file for bg in ket_qua["can_xem_lai"]] == [
        "ho_so.pdf - trang 2"
    ]
    assert ket_qua["chua_ro"] == []


# G13.01: trang PDF trắng/mặt sau không sập, ra chua_ro + L02 như dự kiến
def test_g13_01_process_nhieu_pdf_trang_trang_ra_chua_ro_L02(tmp_path, monkeypatch):
    """PDF 2 trang trắng: không sập, mỗi trang một bản ghi chua_ro kèm L02."""
    # PDF gồm 2 trang trắng
    file_pdf = tao_pdf_nhieu_trang(tmp_path / "trang_trang.pdf", 2)
    # Ảnh trang trắng không có cảnh báo chất lượng và không có QR
    monkeypatch.setattr(pipeline, "danh_gia_anh", lambda anh: [])
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (None, None))
    # Tiền xử lý vẫn ra ảnh nhưng OCR không đọc được dòng chữ nào
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (object(), []))
    monkeypatch.setattr(pipeline, "ocr_anh", lambda anh: [])
    # Chạy pipeline không được văng ngoại lệ
    ket_qua = pipeline.process_nhieu([file_pdf])
    # Cả hai trang nằm ở chua_ro với L02, giữ thứ tự trang
    assert ket_qua["chac_chan"] == []
    assert ket_qua["can_xem_lai"] == []
    assert [bg.ten_file for bg in ket_qua["chua_ro"]] == [
        "trang_trang.pdf - trang 1",
        "trang_trang.pdf - trang 2",
    ]
    for ban_ghi in ket_qua["chua_ro"]:
        # Trạng thái chua_ro và đúng một lý do L02
        assert ban_ghi.trang_thai == "chua_ro"
        assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L02"]
        assert ban_ghi.ly_do[0]["thong_bao"] == pipeline.THONG_BAO_L02


# G13.01: L10 vẫn chạy trên toàn lô gồm nhiều trang PDF
def test_g13_01_process_nhieu_pdf_trung_cccd_giua_cac_trang_sinh_L10(
    tmp_path, monkeypatch
):
    """Hai trang PDF cùng số CCCD: cả hai bị L10 và chuyển can_xem_lai."""
    # PDF 2 trang
    file_pdf = tao_pdf_nhieu_trang(tmp_path / "trung.pdf", 2)
    # Không có cảnh báo chất lượng; cả hai trang đọc cùng một QR
    monkeypatch.setattr(pipeline, "danh_gia_anh", lambda anh: [])
    monkeypatch.setattr(pipeline, "doc_qr", lambda anh: (QR_MAU, "goc"))
    # Chạy pipeline
    ket_qua = pipeline.process_nhieu([file_pdf])
    # Cả hai bản ghi chuyển sang can_xem_lai theo thứ tự trang
    assert ket_qua["chac_chan"] == []
    assert ket_qua["chua_ro"] == []
    assert [bg.ten_file for bg in ket_qua["can_xem_lai"]] == [
        "trung.pdf - trang 1",
        "trung.pdf - trang 2",
    ]
    # Mỗi bản ghi có L10 nhắc tới trang còn lại
    for ban_ghi, ten_kia in zip(
        ket_qua["can_xem_lai"],
        ["trung.pdf - trang 2", "trung.pdf - trang 1"],
    ):
        assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L10"]
        assert ten_kia in ban_ghi.ly_do[0]["thong_bao"]


# G13.01: PDF quá số trang / hỏng / có mật khẩu / không tồn tại -> chua_ro + L03
def test_g13_01_process_nhieu_pdf_loi_qua_trang_hong_mat_khau_khong_ton_tai(
    tmp_path, monkeypatch
):
    """Các loại PDF lỗi trả một bản ghi chua_ro + L03 với thông báo tiếng Việt rõ."""
    # PDF vượt quá số trang cho phép
    file_qua_trang = tao_pdf_nhieu_trang(
        tmp_path / "qua_trang.pdf", SO_TRANG_PDF_TOI_DA + 1
    )
    # PDF hỏng (nội dung rác)
    file_hong = _tao_file(tmp_path, "hong.pdf", b"khong phai pdf")
    # PDF có mật khẩu người dùng
    file_mat_khau = tao_pdf_mat_khau(tmp_path / "mat_khau.pdf", mat_khau="matkhau")
    # Đường dẫn PDF không tồn tại
    file_khong_co = tmp_path / "khong_co.pdf"
    # Ghi lại callback tiến độ để kiểm tra không bị treo
    cac_lan_goi = []
    # Chạy cả lô lỗi
    ket_qua = pipeline.process_nhieu(
        [file_qua_trang, file_hong, file_mat_khau, file_khong_co],
        callback_tien_do=lambda da_xong, tong_so, ban_ghi: cac_lan_goi.append(
            (da_xong, tong_so, ban_ghi.ten_file)
        ),
    )
    # Không có bản ghi nào ở nhóm khác
    assert ket_qua["chac_chan"] == []
    assert ket_qua["can_xem_lai"] == []
    # Đủ 4 bản ghi lỗi theo đúng thứ tự
    assert [bg.ten_file for bg in ket_qua["chua_ro"]] == [
        "qua_trang.pdf",
        "hong.pdf",
        "mat_khau.pdf",
        "khong_co.pdf",
    ]
    # Mọi bản ghi chua_ro kèm đúng một lý do L03
    for ban_ghi in ket_qua["chua_ro"]:
        assert ban_ghi.trang_thai == "chua_ro"
        assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]
    # Quá trang và PDF hỏng/mật khẩu có thông báo chuyên biệt tiếng Việt
    assert ket_qua["chua_ro"][0].ly_do[0]["thong_bao"] == (
        pipeline.THONG_BAO_PDF_QUA_TRANG
    )
    assert ket_qua["chua_ro"][1].ly_do[0]["thong_bao"] == pipeline.THONG_BAO_PDF_LOI
    assert ket_qua["chua_ro"][2].ly_do[0]["thong_bao"] == pipeline.THONG_BAO_PDF_LOI
    # PDF không tồn tại dùng thông báo đầu vào chuẩn như ảnh thiếu file
    assert ket_qua["chua_ro"][3].ly_do[0]["thong_bao"] == pipeline.THONG_BAO_L03
    # Callback vẫn được gọi đủ 4 lần cho 4 file lỗi
    assert [x[0] for x in cac_lan_goi] == [1, 2, 3, 4]
    assert all(x[1] == 4 for x in cac_lan_goi)


# G13.01: lỗi bất ngờ khi render PDF giữa chừng không để file rác, không sập lô
def test_g13_01_process_nhieu_pdf_render_loi_giua_chung_khong_de_file_rac(
    tmp_path, monkeypatch
):
    """pdf_thanh_anh ném lỗi giữa chừng -> chua_ro + L03, không tạo file tạm."""
    # PDF hợp lệ để vượt bước đếm trang
    file_pdf = tao_pdf_nhieu_trang(tmp_path / "loi_giua.pdf", 2)
    # Danh sách file trong thư mục trước khi chạy
    truoc = sorted(p.name for p in tmp_path.iterdir())

    # Hàm render giả lập lỗi bất ngờ giữa chừng
    def _render_loi(duong_dan):
        raise RuntimeError("loi render gia lap")

    monkeypatch.setattr(pipeline, "pdf_thanh_anh", _render_loi)
    # Chạy pipeline không được văng ngoại lệ
    ket_qua = pipeline.process_nhieu([file_pdf])
    # Một bản ghi lỗi duy nhất với thông báo PDF chung
    assert len(ket_qua["chua_ro"]) == 1
    ban_ghi = ket_qua["chua_ro"][0]
    assert ban_ghi.ten_file == "loi_giua.pdf"
    assert [ly["ma"] for ly in ban_ghi.ly_do] == ["L03"]
    assert ban_ghi.ly_do[0]["thong_bao"] == pipeline.THONG_BAO_PDF_LOI
    # Không phát sinh thêm file nào trong thư mục
    assert sorted(p.name for p in tmp_path.iterdir()) == truoc
