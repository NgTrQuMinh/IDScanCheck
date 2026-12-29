# -*- coding: utf-8 -*-
"""Kiểm thử pipeline áp dụng Hướng B: OCR từng thẻ, chọn thẻ tốt nhất, đường lui ảnh gốc.

Chỉ dùng dữ liệu/ảnh giả và mock các bước dò thẻ/OCR, không đọc ảnh thật,
không gọi mạng, không sửa config.py.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_pipeline_ocr_the.py

Kết quả mong đợi: toàn bộ test pass.
"""

import pytest

from core import pipeline
from core.models import BanGhi

# Chuỗi QR CCCD giả hợp lệ 7 phần tử
QR_MAU = "001090000001||Nguyễn Văn An|15031990|Nam|Số 1 đường Mẫu, Hà Nội|01012021"


def _ban_ghi(**thay_doi):
    """Tạo BanGhi giả nguồn OCR, cho phép ghi đè trường cần thử."""
    # Dữ liệu mặc định tối thiểu để tạo BanGhi
    du_lieu = {"ten_file": "anh.jpg", "nguon": "ocr"}
    # Ghi đè các trường theo từng ca
    du_lieu.update(thay_doi)
    # Trả bản ghi thật
    return BanGhi(**du_lieu)


def test_chon_the_co_nhieu_truong_bat_buoc_nhat_khong_gop_the(monkeypatch):
    """Nhiều thẻ: OCR từng thẻ, chọn đúng thẻ nhiều trường bắt buộc nhất, không gộp."""
    # Hai ảnh thẻ giả khác nhau
    anh_the_1 = object()
    anh_the_2 = object()
    # Ảnh gốc giả
    anh_goc = object()
    # Danh sách tứ giác giả
    tu_1 = object()
    tu_2 = object()
    cac_tu_the = [tu_1, tu_2]

    # Giả lập dò ra 2 thẻ
    monkeypatch.setattr(
        pipeline, "phat_hien_cac_the", lambda anh, cau_hinh=None: cac_tu_the
    )
    # Giả lập nắn thẻ trả đúng ảnh thẻ theo tứ giác
    monkeypatch.setattr(
        pipeline,
        "nan_thang_the",
        lambda anh, tu_giac: anh_the_1 if tu_giac is tu_1 else anh_the_2,
    )
    # Ghi nhận các lần gọi preprocess
    cac_lan_preprocess = []

    # Giả lập tiền xử lý: trả nguyên ảnh thẻ và ghi lại tham số
    def _preprocess_gia(anh, *args, **kwargs):
        # Lưu ảnh và tham số
        cac_lan_preprocess.append((anh, args, kwargs))
        # Trả ảnh và không có cảnh báo
        return anh, []

    # Gắn mock preprocess
    monkeypatch.setattr(pipeline, "preprocess", _preprocess_gia)
    # Ghi nhận các lần gọi OCR
    cac_lan_ocr = []

    # Giả lập OCR trả dòng chữ khác nhau theo từng thẻ
    def _ocr_gia(anh):
        # Lưu ảnh đã OCR
        cac_lan_ocr.append(anh)
        # Trả về dòng có độ tin cậy cao
        return [{"text": "the_1" if anh is anh_the_1 else "the_2", "do_tin_cay": 0.95}]

    # Gắn mock OCR
    monkeypatch.setattr(pipeline, "ocr_anh", _ocr_gia)
    # Giữ nguyên thứ tự dòng
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))

    # Giả lập tách trường: thẻ 1 chỉ có ho_ten, thẻ 2 có 2 trường bắt buộc
    def _tach_gia(cac_dong, ten_file=""):
        # Thẻ 1: chỉ có ho_ten (1 trường bắt buộc)
        if cac_dong[0]["text"] == "the_1":
            # Trả bản ghi thiếu so_cccd/ngay_sinh
            return _ban_ghi(
                ten_file=ten_file, ho_ten="Nguyễn Văn An", nguon="ocr"
            )
        # Thẻ 2: có so_cccd + ngay_sinh (2 trường bắt buộc), không có ho_ten
        return _ban_ghi(
            ten_file=ten_file,
            so_cccd="001090000001",
            ngay_sinh="15/03/1990",
            nguon="ocr",
        )

    # Gắn mock tách trường
    monkeypatch.setattr(pipeline, "tach_truong_tu_ocr", _tach_gia)
    # Gọi thẳng _xu_ly_ocr để kiểm tra kết quả trả về
    ban_ghi, _cb_anh, _cb_ocr, _van_ban, ma_loi = pipeline._xu_ly_ocr(
        anh_goc, "anh.jpg", [], None
    )
    # Không có lỗi
    assert ma_loi is None
    # Chọn thẻ 2 vì có nhiều trường bắt buộc hơn
    assert ban_ghi.ho_ten is None
    assert ban_ghi.so_cccd == "001090000001"
    assert ban_ghi.ngay_sinh == "15/03/1990"
    # Đúng 1 bản ghi được trả về (không sinh thêm, không gộp)
    assert isinstance(ban_ghi, BanGhi)
    # OCR cả 2 thẻ
    assert len(cac_lan_ocr) == 2
    # Tiền xử lý từng thẻ với cờ tắt nắn lại/đánh giá lại
    assert len(cac_lan_preprocess) == 2
    for anh_the, _args, kwargs in cac_lan_preprocess:
        # Chỉ xử lý trên ảnh thẻ, không phải ảnh gốc
        assert anh_the in (anh_the_1, anh_the_2)
        assert kwargs.get("bat_nan_thang") is False
        assert kwargs.get("bat_danh_gia") is False


def test_nhieu_truong_bat_buoc_bang_nhau_chon_the_nhieu_truong_hon(monkeypatch):
    """Hòa số trường bắt buộc thì chọn thẻ có nhiều trường CCCD hơn."""
    # Hai ảnh thẻ giả
    anh_the_1 = object()
    anh_the_2 = object()
    # Hai tứ giác giả
    tu_1 = object()
    tu_2 = object()
    # Dò ra 2 thẻ
    monkeypatch.setattr(
        pipeline, "phat_hien_cac_the", lambda anh, cau_hinh=None: [tu_1, tu_2]
    )
    # Nắn thẻ theo tứ giác
    monkeypatch.setattr(
        pipeline,
        "nan_thang_the",
        lambda anh, tu_giac: anh_the_1 if tu_giac is tu_1 else anh_the_2,
    )
    # Tiền xử lý trả nguyên ảnh thẻ
    monkeypatch.setattr(pipeline, "preprocess", lambda anh, *a, **k: (anh, []))
    # OCR phân biệt 2 thẻ
    monkeypatch.setattr(
        pipeline,
        "ocr_anh",
        lambda anh: [{"text": "the_1" if anh is anh_the_1 else "the_2", "do_tin_cay": 0.9}],
    )
    # Giữ nguyên thứ tự dòng
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))

    # Tách trường: cả 2 thẻ có 1 trường bắt buộc, thẻ 2 có thêm trường CCCD
    def _tach_gia(cac_dong, ten_file=""):
        # Thẻ 1 chỉ có 1 trường bắt buộc
        if cac_dong[0]["text"] == "the_1":
            # Trả bản ghi chỉ có so_cccd
            return _ban_ghi(ten_file=ten_file, so_cccd="001090000001", nguon="ocr")
        # Thẻ 2 có 1 trường bắt buộc + 2 trường phụ
        return _ban_ghi(
            ten_file=ten_file,
            so_cccd="001090000002",
            gioi_tinh="Nam",
            ngay_cap="01/01/2021",
            nguon="ocr",
        )

    # Gắn mock tách trường
    monkeypatch.setattr(pipeline, "tach_truong_tu_ocr", _tach_gia)
    # Gọi _xu_ly_ocr
    ban_ghi, _cb_anh, _cb_ocr, _van_ban, ma_loi = pipeline._xu_ly_ocr(
        object(), "anh.jpg", [], None
    )
    # Phải chọn thẻ 2
    assert ma_loi is None
    assert ban_ghi.so_cccd == "001090000002"
    assert ban_ghi.gioi_tinh == "Nam"


@pytest.mark.parametrize("che_do_loi", ["khong_co_the", "nem_loi"])
def test_duong_lui_anh_goc_khi_detector_that_bai(monkeypatch, che_do_loi):
    """Không dò được thẻ hoặc detector ném lỗi thì dùng ảnh gốc như hiện tại."""
    # Ảnh gốc giả
    anh_goc = object()
    # Ảnh sau tiền xử lý giả
    anh_sau_xl = object()

    # Giả lập detector rỗng hoặc ném lỗi
    if che_do_loi == "khong_co_the":
        # Không dò được thẻ
        monkeypatch.setattr(
            pipeline, "phat_hien_cac_the", lambda anh, cau_hinh=None: []
        )
    else:
        # Detector ném lỗi bất ngờ
        def _nem_loi(anh, cau_hinh=None):
            # Ném lỗi để pipeline phải bắt
            raise RuntimeError("loi do the")

        # Gắn detector gây lỗi
        monkeypatch.setattr(pipeline, "phat_hien_cac_the", _nem_loi)

    # Ghi nhận ảnh truyền vào preprocess
    anh_dua_vao = []

    # Giả lập tiền xử lý ảnh gốc
    def _preprocess_gia(anh, *args, **kwargs):
        # Ghi lại ảnh đầu vào
        anh_dua_vao.append(anh)
        # Trả ảnh sau xử lý
        return anh_sau_xl, []

    # Gắn mock preprocess
    monkeypatch.setattr(pipeline, "preprocess", _preprocess_gia)
    # OCR trả một dòng chữ giả
    monkeypatch.setattr(
        pipeline, "ocr_anh", lambda anh: [{"text": "Họ tên: Nguyễn Văn An", "do_tin_cay": 0.95}]
    )
    # Giữ nguyên dòng
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))
    # Tách trường trả bản ghi giả
    monkeypatch.setattr(
        pipeline,
        "tach_truong_tu_ocr",
        lambda cac_dong, ten_file="": _ban_ghi(
            ten_file=ten_file, ho_ten="Nguyễn Văn An", nguon="ocr"
        ),
    )
    # Gọi _xu_ly_ocr
    ban_ghi, _cb_anh, _cb_ocr, _van_ban, ma_loi = pipeline._xu_ly_ocr(
        anh_goc, "anh.jpg", [], None
    )
    # Đi đường lui ảnh gốc: preprocess nhận đúng ảnh gốc
    assert anh_dua_vao == [anh_goc]
    # OCR chạy trên ảnh gốc đã tiền xử lý
    assert ma_loi is None
    assert ban_ghi.ho_ten == "Nguyễn Văn An"


def test_duong_lui_anh_goc_khi_ocr_the_that_bai(monkeypatch):
    """Dò được thẻ nhưng OCR thẻ lỗi hết thì quay về ảnh gốc như hiện tại."""
    # Ảnh gốc và ảnh thẻ giả
    anh_goc = object()
    anh_the = object()
    # Tứ giác giả
    tu_giac = object()
    # Dò được 1 thẻ
    monkeypatch.setattr(
        pipeline, "phat_hien_cac_the", lambda anh, cau_hinh=None: [tu_giac]
    )
    # Nắn ra ảnh thẻ
    monkeypatch.setattr(pipeline, "nan_thang_the", lambda anh, tu: anh_the)
    # Ghi nhận preprocess nhận ảnh nào
    cac_anh_preprocess = []

    # Tiền xử lý trả nguyên ảnh đầu vào
    def _preprocess_gia(anh, *args, **kwargs):
        # Ghi lại ảnh
        cac_anh_preprocess.append(anh)
        # Trả ảnh và không cảnh báo
        return anh, []

    # Gắn mock preprocess
    monkeypatch.setattr(pipeline, "preprocess", _preprocess_gia)

    # OCR thẻ trả None (lỗi), nhưng ảnh gốc trả dòng chữ bình thường
    def _ocr_gia(anh):
        # Lỗi hệ thống khi OCR thẻ
        if anh is anh_the:
            # Trả None để mô phỏng lỗi OCR
            return None
        # Ảnh gốc trả dòng chữ
        return [{"text": "the_goc", "do_tin_cay": 0.9}]

    # Gắn mock OCR
    monkeypatch.setattr(pipeline, "ocr_anh", _ocr_gia)
    # Giữ nguyên dòng
    monkeypatch.setattr(pipeline, "sap_xep_dong", lambda ket_qua: list(ket_qua))
    # Tách trường giả
    monkeypatch.setattr(
        pipeline,
        "tach_truong_tu_ocr",
        lambda cac_dong, ten_file="": _ban_ghi(
            ten_file=ten_file, ho_ten="Nguyễn Văn An", nguon="ocr"
        ),
    )
    # Gọi _xu_ly_ocr
    ban_ghi, _cb_anh, _cb_ocr, _van_ban, ma_loi = pipeline._xu_ly_ocr(
        anh_goc, "anh.jpg", [], None
    )
    # Đã thử tiền xử lý ảnh thẻ rồi quay lại ảnh gốc
    assert cac_anh_preprocess == [anh_the, anh_goc]
    # Kết quả lấy từ ảnh gốc
    assert ma_loi is None
    assert ban_ghi.ho_ten == "Nguyễn Văn An"


def test_qr_thanh_cong_khong_goi_do_the(monkeypatch, tmp_path):
    """QR đọc được trên ảnh gốc thì không chạy dò thẻ/OCR."""
    # Tạo file giả đủ điều kiện kiểm tra đầu vào
    duong_dan = tmp_path / "anh.jpg"
    # Ghi nội dung giả
    duong_dan.write_bytes(b"anh gia")
    # Ảnh giả đại diện ảnh BGR đã giải mã
    anh_gia = object()
    # Mock đọc ảnh và đánh giá ảnh
    monkeypatch.setattr(pipeline, "doc_anh", lambda duong_dan: anh_gia)
    monkeypatch.setattr(pipeline, "danh_gia_anh", lambda anh: [])
    # Ghi nhận ảnh truyền vào doc_qr để chắc QR đọc trên ảnh gốc
    anh_dua_vao_qr = []

    # Giả lập QR đọc thành công trên ảnh gốc
    def _doc_qr_gia(anh):
        # Ghi lại ảnh
        anh_dua_vao_qr.append(anh)
        # Trả chuỗi QR hợp lệ
        return QR_MAU, "goc"

    # Gắn mock doc_qr
    monkeypatch.setattr(pipeline, "doc_qr", _doc_qr_gia)

    # Nếu detector thẻ bị gọi thì báo lỗi
    def _detector_khong_duoc_goi(anh, cau_hinh=None):
        # Không được dò thẻ khi QR đã thành công
        raise AssertionError("Không được dò thẻ khi QR đã đọc được")

    # Gắn detector gây lỗi nếu bị gọi
    monkeypatch.setattr(pipeline, "phat_hien_cac_the", _detector_khong_duoc_goi)
    # Chạy pipeline
    ban_ghi = pipeline.process_file(duong_dan)
    # QR thật trên ảnh gốc được dùng
    assert ban_ghi.nguon == "qr"
    assert anh_dua_vao_qr == [anh_gia]
    # Phân loại QR vẫn như cũ
    assert ban_ghi.trang_thai == "chac_chan"
