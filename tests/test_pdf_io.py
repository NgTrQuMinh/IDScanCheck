# -*- coding: utf-8 -*-
"""Kiểm thử G13.01 cho core/pdf_io.py và ghi_anh_png (pytest, offline).

Chỉ dùng PDF giả tạo bằng Pillow/cấu trúc tối giản trong tests/pdf_gia.py:
- Nhiều trang, đúng thứ tự, ảnh BGR và 200 dpi.
- Trang khai báo kích thước cực lớn được giảm độ phân giải về giới hạn.
- Quá 10 trang, trang trắng, file hỏng/rỗng/không tồn tại/có mật khẩu.
- Log lỗi không chứa tên file.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_pdf_io.py
"""

import logging
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from config import CANH_DAI_TOI_DA_PDF, DPI_PDF, SO_TRANG_PDF_TOI_DA
from core.image_io import doc_anh, ghi_anh_png
from core.logger import cau_hinh_logger
from core.pdf_io import dem_trang_pdf, pdf_thanh_anh
from tests.pdf_gia import (
    tao_pdf_mat_khau,
    tao_pdf_nhieu_trang,
    tao_pdf_trang_khai_bao_lon,
    tao_pdf_tu_anh,
)


# Ghi lại các bản ghi log phát ra từ logger chung để kiểm tra nội dung
class _ThuLog(logging.Handler):
    """Handler giữ lại các thông điệp log đã định dạng."""

    def __init__(self):
        # Khởi tạo handler của logging
        super().__init__()
        # Danh sách thông điệp thu được
        self.thong_diep = []

    def emit(self, record):
        # Lưu thông điệp đã định dạng vào danh sách
        self.thong_diep.append(self.format(record))


# Tạo PDF nhiều trang, kiểm tra số trang, thứ tự, kích thước và màu BGR
def test_pdf_nhieu_trang_render_thanh_anh_bgr_dung_thu_tu(tmp_path):
    """PDF 3 trang -> 3 ảnh BGR đúng thứ tự, kích thước ~200 dpi và màu BGR."""
    # Ba trang có kích thước/màu khác nhau để nhận biết thứ tự
    cac_trang = [
        Image.new("RGB", (200, 100), (255, 0, 0)),
        Image.new("RGB", (100, 200), (0, 255, 0)),
        Image.new("RGB", (150, 150), (0, 0, 255)),
    ]
    # Lưu thành một file PDF 3 trang
    duong_dan = tao_pdf_tu_anh(tmp_path / "nhieu_trang.pdf", cac_trang)
    # Đếm nhanh số trang không cần render
    so_trang, ma_loi_dem = dem_trang_pdf(duong_dan)
    assert so_trang == 3
    assert ma_loi_dem is None
    # Chuyển toàn bộ trang thành ảnh BGR
    ds_anh, ma_loi = pdf_thanh_anh(duong_dan)
    assert ma_loi is None
    assert len(ds_anh) == 3
    # Tỷ lệ 200/72 làm chiều rộng/cao mỗi trang to ra tương ứng
    ty_le = DPI_PDF / 72.0
    for anh, trang in zip(ds_anh, cac_trang):
        # Ảnh phải là mảng numpy 3 kênh BGR
        assert isinstance(anh, np.ndarray)
        assert anh.ndim == 3 and anh.shape[2] == 3
        assert anh.dtype == np.uint8
        # Kích thước đúng theo dpi (sai số làm tròn 1-2 điểm ảnh)
        assert abs(anh.shape[1] - round(trang.width * ty_le)) <= 2
        assert abs(anh.shape[0] - round(trang.height * ty_le)) <= 2
    # Kênh màu đúng thứ tự BGR: trang đỏ có B cao, G thấp; trang lục có G cao; trang lam có B cao
    do = ds_anh[0][ds_anh[0].shape[0] // 2, ds_anh[0].shape[1] // 2]
    luc = ds_anh[1][ds_anh[1].shape[0] // 2, ds_anh[1].shape[1] // 2]
    lam = ds_anh[2][ds_anh[2].shape[0] // 2, ds_anh[2].shape[1] // 2]
    assert do[2] > 200 and do[0] < 50
    assert luc[1] > 200 and luc[0] < 50 and luc[2] < 50
    assert lam[0] > 200 and lam[2] < 50


# Trang khai báo kích thước rất lớn phải bị giảm độ phân giải cho vừa giới hạn
def test_pdf_trang_khai_bao_rat_lon_duoc_giam_do_phan_giai(tmp_path):
    """MediaBox 20000x10000 point -> cạnh dài không vượt CANH_DAI_TOI_DA_PDF."""
    # PDF một trang khai báo khổ khổng lồ
    duong_dan = tao_pdf_trang_khai_bao_lon(
        tmp_path / "khong_lo.pdf", rong_point=20000, cao_point=10000
    )
    # Vẫn đếm được số trang
    so_trang, ma_loi_dem = dem_trang_pdf(duong_dan)
    assert so_trang == 1
    assert ma_loi_dem is None
    # Render phải thành công, không lỗi
    ds_anh, ma_loi = pdf_thanh_anh(duong_dan)
    assert ma_loi is None
    assert len(ds_anh) == 1
    # Cạnh dài bị giới hạn đúng bằng CANH_DAI_TOI_DA_PDF (giảm từ 200 dpi)
    anh = ds_anh[0]
    assert max(anh.shape[0], anh.shape[1]) <= CANH_DAI_TOI_DA_PDF
    assert max(anh.shape[0], anh.shape[1]) == CANH_DAI_TOI_DA_PDF
    # Giữ đúng tỷ lệ khung hình 2:1
    assert anh.shape[1] == 5000
    assert anh.shape[0] == 2500


# Quá 10 trang: cả đếm trang lẫn render đều báo qua_so_trang và không render
def test_pdf_qua_so_trang_bao_qua_so_trang(tmp_path, monkeypatch):
    """PDF 11 trang -> dem_trang_pdf và pdf_thanh_anh báo qua_so_trang."""
    # PDF 11 trang trắng nhỏ
    duong_dan = tao_pdf_nhieu_trang(
        tmp_path / "qua_trang.pdf", SO_TRANG_PDF_TOI_DA + 1
    )
    # Đếm trang báo quá giới hạn
    so_trang, ma_loi_dem = dem_trang_pdf(duong_dan)
    assert so_trang == SO_TRANG_PDF_TOI_DA + 1
    assert ma_loi_dem == "qua_so_trang"
    # Không được render bất kỳ trang nào khi đã biết quá số trang
    so_lan_render = []
    # Bọc hàm render của pypdfium2 để đếm số lần gọi
    import pypdfium2 as pdfium

    # Hàm giả ghi nhận nếu bị gọi
    def _render_bi_cam(*args, **kwargs):
        # Ghi nhận lời gọi
        so_lan_render.append(1)
        # Không cần trả gì thật
        raise AssertionError("không được render trang khi quá số trang")

    # Gắn hàm chặn vào lớp trang
    monkeypatch.setattr(pdfium.PdfPage, "render", _render_bi_cam)
    # Gọi chuyển PDF
    ds_anh, ma_loi = pdf_thanh_anh(duong_dan)
    assert ds_anh == []
    assert ma_loi == "qua_so_trang"
    assert so_lan_render == []


# File không tồn tại / hỏng / rỗng / có mật khẩu đều báo không đọc được
@pytest.mark.parametrize(
    "loai_file",
    ["khong_ton_tai", "hong", "rong", "mat_khau"],
)
def test_pdf_khong_doc_duoc_tra_ma_loi_va_khong_ghi_ten_file_log(
    tmp_path, loai_file
):
    """PDF thiếu/hỏng/rỗng/mật khẩu -> khong_doc_duoc; log không lộ tên file."""
    # Tên file chứa dấu hiệu dễ nhận biết để kiểm tra log không in ra
    ten_file = "bi_mat_khach_hang.pdf"
    # Đường dẫn file trong thư mục tạm của test
    duong_dan = tmp_path / ten_file
    if loai_file == "hong":
        # Nội dung rác không phải PDF
        duong_dan.write_bytes(b"day khong phai file pdf")
    elif loai_file == "rong":
        # File PDF rỗng 0 byte
        duong_dan.write_bytes(b"")
    elif loai_file == "mat_khau":
        # PDF có mật khẩu người dùng, không truyền mật khẩu khi mở
        tao_pdf_mat_khau(duong_dan, mat_khau="matkhau")
    # loai_file == "khong_ton_tai": cố ý không tạo file
    # Gắn handler thu log vào logger chung
    logger = cau_hinh_logger()
    thu_log = _ThuLog()
    logger.addHandler(thu_log)
    try:
        # Đếm trang và render đều phải báo lỗi đọc
        assert dem_trang_pdf(duong_dan) == (0, "khong_doc_duoc")
        assert pdf_thanh_anh(duong_dan) == ([], "khong_doc_duoc")
    finally:
        # Luôn gỡ handler thu log
        logger.removeHandler(thu_log)
    # Có ít nhất một dòng log cảnh báo
    assert thu_log.thong_diep
    # Không dòng log nào chứa tên file hay đường dẫn gốc
    assert all(ten_file not in dong for dong in thu_log.thong_diep)
    assert all(str(tmp_path) not in dong for dong in thu_log.thong_diep)
    # Module PDF không tự tạo thêm file tạm nào trong thư mục
    assert sorted(p.name for p in tmp_path.iterdir()) == (
        [ten_file] if loai_file != "khong_ton_tai" else []
    )


# PDF mật khẩu mở đúng bằng mật khẩu (xác nhận PDF mẫu hợp lệ thật sự có mật khẩu)
def test_pdf_mat_khau_mau_mo_duoc_khi_co_mat_khau(tmp_path):
    """Xác nhận PDF mật khẩu tạo bởi helper thực sự mở được với mật khẩu đúng."""
    # Tạo PDF có mật khẩu
    duong_dan = tao_pdf_mat_khau(tmp_path / "co_mat_khau.pdf", mat_khau="matkhau")
    # Mở bằng pypdfium2 với mật khẩu đúng
    import pypdfium2 as pdfium

    # G13.02: gán mật khẩu giả vào biến để tránh công cụ quét bí mật báo nhầm
    mat_khau_mo = "matkhau"
    tai_lieu = pdfium.PdfDocument(str(duong_dan), password=mat_khau_mo)
    try:
        # Có đúng 1 trang như khai báo
        assert len(tai_lieu) == 1
    finally:
        # Đóng tài liệu
        tai_lieu.close()


# Trang trắng vẫn render bình thường thành ảnh trắng (không lỗi, không sập)
def test_pdf_trang_trang_render_thanh_anh_trang_khong_loi(tmp_path):
    """PDF chỉ có trang trắng -> render ra ảnh gần như trắng, không lỗi."""
    # PDF 1 trang trắng
    duong_dan = tao_pdf_tu_anh(
        tmp_path / "trang_trang.pdf", [Image.new("RGB", (120, 80), (255, 255, 255))]
    )
    # Render thành ảnh
    ds_anh, ma_loi = pdf_thanh_anh(duong_dan)
    assert ma_loi is None
    assert len(ds_anh) == 1
    # Ảnh trang trắng có giá trị trung bình rất sáng, không phải mảng rỗng
    anh = ds_anh[0]
    assert anh.size > 0
    assert float(anh.mean()) > 240


# ghi_anh_png ghi được ảnh BGR đọc lại đúng kích thước/màu, trả False khi lỗi
def test_ghi_anh_png_thanh_cong_va_that_bai(tmp_path):
    """ghi_anh_png ghi PNG đọc lại được; ảnh None/đường dẫn lỗi trả False."""
    # Ảnh BGR giả: một khối màu xanh lam (B=255) kích thước 8x6
    anh = np.zeros((6, 8, 3), dtype=np.uint8)
    anh[:, :, 0] = 255
    # Ghi ra file PNG
    duong_dan = tmp_path / "anh_ghi.png"
    assert ghi_anh_png(duong_dan, anh) is True
    assert duong_dan.is_file()
    # Đọc lại bằng doc_anh: giữ đúng kích thước và kênh B
    anh_doc = doc_anh(duong_dan)
    assert anh_doc is not None
    assert anh_doc.shape == (6, 8, 3)
    assert int(anh_doc[3, 4, 0]) == 255
    # Ảnh None -> trả False, không tạo file
    duong_dan_none = tmp_path / "khong_ghi.png"
    assert ghi_anh_png(duong_dan_none, None) is False
    assert not duong_dan_none.exists()
    # Đường dẫn là thư mục (không ghi được) -> trả False, không ném lỗi
    assert ghi_anh_png(tmp_path, anh) is False
