# -*- coding: utf-8 -*-
"""Kiểm thử G8.04–G8.10 cho app/app.py (pytest + AppTest, offline).

Chỉ dùng dữ liệu giả trong bộ nhớ; không gọi mạng, không dùng ảnh thật.
Pipeline được thay bằng hàm giả để kiểm tra nút trích xuất, tiến độ,
thông báo thân thiện, 3 thẻ thống kê, 3 tab và bảng sửa nhanh.
Các hàm thuần xử lý bảng được kiểm thử trực tiếp, không cần sửa ô trên UI.
Các file tạm do ứng dụng tạo ra được dọn sạch sau mỗi test.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -m pytest -q tests\\test_app.py

Kết quả mong đợi: toàn bộ test pass.
"""

import base64
import csv
import io
import json
import os
import re
import shutil
import time
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from openpyxl import load_workbook
import pandas as pd
import pytest
from streamlit.elements.progress import ProgressMixin
from streamlit.testing.v1 import AppTest

import app.app as app_module
from app.app import (
    COT_DU_LIEU_BANG,
    COT_MA_BAN_GHI,
    COT_TEN_FILE,
    KHOA_ANH_TAM,
    KHOA_KET_QUA,
    KHOA_MA_BAN_GHI,
    KHOA_PHIEN_BAN_BANG,
    KHOA_THAY_ANH_DANG_MO,
    PHAM_VI_XUAT_CAN_XEM_LAI,
    PHAM_VI_XUAT_CHAC_CHAN,
    PHAM_VI_XUAT_CHUA_RO,
    PHAM_VI_XUAT_TAT_CA,
    _ap_dung_form_can_xem_lai,
    _ap_dung_sua_bang_chac_chan,
    _chuyen_nhom_trong_ket_qua,
    _dam_bao_ma_ban_ghi,
    _don_thu_muc_tam_cu,
    _hien_thi_anh_an_toan,
    _nhap_tay_ban_ghi_chua_ro,
    _tao_bang_chac_chan,
    _tao_cau_canh_bao_xuat,
    _tao_cau_nhac_ngoai_pham_vi,
    _tao_dau_van_tay_xuat,
    _tao_du_lieu_tai,
    _tao_ten_file_tai,
    _tao_thong_tin_xuat,
    _thuc_hien_thay_anh,
    _xac_nhan_dung_trong_ket_qua,
    chuyen_nhom,
)
from core import exporter, pipeline
from core.classifier import phan_loai, thu_thap_ly_do
from core.image_io import doc_anh
from core.models import BanGhi, tao_ly_do
from core.preprocess import danh_gia_anh
from config import CAU_HINH, MAU_NHOM, SO_TRANG_PDF_TOI_DA
from tests.pdf_gia import tao_pdf_mat_khau, tao_pdf_nhieu_trang

# Đường dẫn tới file giao diện cần kiểm thử
DUONG_DAN_APP = str(Path(__file__).resolve().parents[1] / "app" / "app.py")

# Dung lượng tối đa theo config.py (5 MB) quy ra byte để tạo file biên
DUNG_LUONG_TOI_DA_BYTE = 5 * 1024 * 1024

# Ảnh PNG 1x1 tổng hợp nhỏ để st.image giải mã được, không phải ảnh CCCD thật
ANH_PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl2mN8AAAAASUVORK5CYII="
)


# Kiểm tra một câu thông báo có xuất hiện trên giao diện hay không
def _co_thong_bao(at, noi_dung):
    """Tìm nội dung trong các khối markdown/info/success/warning/error của AppTest."""
    # Gom mọi khối có thể hiển thị thông báo cho người dùng
    cac_khoi = (
        list(at.markdown)
        + list(at.info)
        + list(at.success)
        + list(at.warning)
        + list(at.error)
    )
    # Trả True nếu tìm thấy nội dung cần kiểm tra
    return any(noi_dung in str(khoi.value) for khoi in cac_khoi)


# G13.02: tìm nút bắt đầu trích xuất theo khóa thay vì theo thứ tự nút
def _nut_bat_dau(at):
    """Trả về nút 'Bắt đầu trích xuất' theo key cố định, tránh lệch do nút xóa ảnh."""
    # Tìm theo key ổn định của nút bắt đầu
    ds_nut = [b for b in at.button if (b.key or "") == "nut_bat_dau_trich_xuat"]
    # Phòng thủ nếu key đổi thì tìm theo nhãn
    if not ds_nut:
        # Tìm theo nhãn hiển thị
        ds_nut = [b for b in at.button if b.label == "Bắt đầu trích xuất"]
    # Trả về nút đầu tiên tìm được
    return ds_nut[0]


# G13.02: lấy 3 tab kết quả (bỏ qua 2 tab nhập ảnh phía trước)
def _tabs_ket_qua(at):
    """Trả về danh sách 3 tab kết quả của vùng hiển thị kết quả."""
    # Tab kết quả nằm sau 2 tab nhập ảnh
    return list(at.tabs[2:])


# Lấy toàn bộ nội dung các khối cảnh báo đang hiển thị
def _ds_noi_dung_canh_bao(at):
    """Trả về danh sách chuỗi của các khối st.warning trên giao diện."""
    # Mỗi khối cảnh báo tương ứng một chuỗi nội dung
    return [str(khoi.value) for khoi in at.warning]


# Tìm khối cảnh báo chứa đoạn văn cần kiểm tra
def _tim_canh_bao(at, doan_van):
    """Trả về nội dung cảnh báo đầu tiên có chứa đoạn văn; báo lỗi nếu không có."""
    # Duyệt từng khối cảnh báo đang hiển thị
    for noi_dung in _ds_noi_dung_canh_bao(at):
        # Trả về ngay khi gặp đoạn văn cần tìm
        if doan_van in noi_dung:
            return noi_dung
    # Không tìm thấy thì báo lỗi rõ ràng cho test
    raise AssertionError(f"Không tìm thấy cảnh báo chứa: {doan_van}")


# Tạo AppTest mới và tự động dọn thư mục tạm sau khi test xong
@pytest.fixture
def mo_app():
    """Trả về hàm mở ứng dụng; dọn sạch thư mục tạm sau mỗi test."""
    # Danh sách các AppTest đã mở trong test này
    ds_app = []

    # Hàm mở ứng dụng và chạy lần đầu
    def tao_app():
        # Tạo AppTest từ file app/app.py, không cần chạy server thật
        at = AppTest.from_file(DUONG_DAN_APP).run(timeout=30)
        # Ghi lại để dọn dẹp sau khi test kết thúc
        ds_app.append(at)
        # Trả về đối tượng AppTest cho test sử dụng
        return at

    # Cho test dùng hàm mở ứng dụng
    yield tao_app

    # Dọn thư mục tạm mà ứng dụng đã tạo trong từng phiên kiểm thử
    for at in ds_app:
        # Lấy đường dẫn thư mục tạm nếu có trong session_state
        try:
            thu_muc = at.session_state["thu_muc_tam"]
        except (KeyError, AttributeError):
            thu_muc = None
        # Xóa thư mục tạm nếu nó còn tồn tại
        if thu_muc:
            shutil.rmtree(thu_muc, ignore_errors=True)


# G8.04: lần đầu mở ứng dụng chưa có ảnh nào được chọn
def test_chua_chon_anh_hien_thong_bao(mo_app):
    """Kiểm tra ô tải ảnh cho phép chọn nhiều file và báo chưa chọn ảnh."""
    # Mở ứng dụng ở trạng thái ban đầu
    at = mo_app()
    # Không được có ngoại lệ khi dựng giao diện
    assert not at.exception
    # Có đúng một ô tải file và cho phép chọn nhiều file
    assert len(at.file_uploader) == 1
    assert at.file_uploader[0].accept_multiple_files is True
    # Không truyền type để Streamlit không tự lọc và báo lỗi tiếng Anh
    assert at.file_uploader[0].allowed_type == []
    # Dòng gợi ý nêu rõ định dạng và giới hạn 5 MB lấy từ config.py
    assert "JPG, JPEG, PNG" in at.file_uploader[0].proto.help
    assert "5 MB" in at.file_uploader[0].proto.help
    # Hiển thị thông báo chưa chọn ảnh nào
    assert at.info[0].value == "Chưa chọn ảnh nào."
    # Chưa có file tạm nào
    assert at.session_state["anh_tam"] == []


# G8.04: chọn nhiều ảnh hợp lệ thì hiển thị đúng số lượng và lưu tạm đủ nội dung
def test_chon_nhieu_anh_hop_le_luu_tam(mo_app):
    """Kiểm tra chọn 3 ảnh đúng định dạng thì lưu tạm đủ 3 file."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # Ba file giả với đuôi ảnh hợp lệ, nội dung khác nhau
    cac_file = [
        ("Anh.JPG", b"noi-dung-jpg", "image/jpeg"),
        ("hoa.jpeg", b"noi-dung-jpeg", "image/jpeg"),
        ("scan.png", b"noi-dung-png", "image/png"),
    ]
    # Đưa danh sách file vào ô tải lên
    at.file_uploader[0].set_value(cac_file)
    # Chạy lại ứng dụng để xử lý file vừa tải
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # Báo đủ 3 ảnh hợp lệ
    assert at.success[0].value == "Đã chọn 3 ảnh hợp lệ và lưu tạm xong."
    # Có đúng 3 file tạm được ghi nhận
    assert len(at.session_state["anh_tam"]) == 3
    # Kiểm tra nội dung từng file tạm khớp dữ liệu gốc
    thu_muc = Path(at.session_state["thu_muc_tam"])
    noi_dung_tam = sorted(
        Path(muc["duong_dan_tam"]).read_bytes()
        for muc in at.session_state["anh_tam"]
    )
    assert noi_dung_tam == [b"noi-dung-jpeg", b"noi-dung-jpg", b"noi-dung-png"]
    # Mọi file tạm đều nằm trong thư mục tạm của phiên
    for muc in at.session_state["anh_tam"]:
        assert Path(muc["duong_dan_tam"]).parent == thu_muc


# G8.04: hai file trùng tên không ghi đè lên nhau
def test_hai_file_trung_ten_luu_thanh_hai_file_rieng(mo_app):
    """Kiểm tra hai file cùng tên vẫn được lưu thành hai file tạm khác nhau."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # Hai file cùng tên nhưng nội dung khác nhau
    at.file_uploader[0].set_value(
        [
            ("trung.jpg", b"noi-dung-mot", "image/jpeg"),
            ("trung.jpg", b"noi-dung-hai", "image/jpeg"),
        ]
    )
    # Chạy lại ứng dụng
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # Có đủ hai file tạm với hai đường dẫn khác nhau
    ds_duong_dan = [muc["duong_dan_tam"] for muc in at.session_state["anh_tam"]]
    assert len(ds_duong_dan) == 2
    assert len(set(ds_duong_dan)) == 2
    # Nội dung cả hai file đều còn nguyên, không bị ghi đè
    noi_dung = {Path(duong_dan).read_bytes() for duong_dan in ds_duong_dan}
    assert noi_dung == {b"noi-dung-mot", b"noi-dung-hai"}


# G8.04: tên file chứa đường dẫn không được ghi ra ngoài thư mục tạm
def test_ten_file_chua_duong_dan_chi_luu_trong_thu_muc_tam(mo_app):
    """Kiểm tra tên file chứa ../ hoặc ..\\ không ghi ra ngoài thư mục tạm."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # Hai tên file cố tình chứa thành phần đường dẫn
    at.file_uploader[0].set_value(
        [
            ("../../ha.jpg", b"noi-dung-mot", "image/jpeg"),
            ("..\\..\\win.png", b"noi-dung-hai", "image/png"),
        ]
    )
    # Chạy lại ứng dụng
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # Lấy thư mục tạm chuẩn của phiên
    thu_muc = Path(at.session_state["thu_muc_tam"]).resolve()
    # Có đủ hai file tạm và đều nằm trực tiếp trong thư mục tạm
    assert len(at.session_state["anh_tam"]) == 2
    for muc in at.session_state["anh_tam"]:
        duong_dan = Path(muc["duong_dan_tam"]).resolve()
        assert duong_dan.parent == thu_muc
        assert duong_dan.exists()


# G8.04: xóa hết file thì thư mục tạm cũ được dọn và báo chưa chọn ảnh
def test_xoa_het_file_don_thu_muc_tam(mo_app):
    """Kiểm tra bỏ hết file đã chọn thì file tạm và thư mục tạm bị xóa."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # Chọn một ảnh hợp lệ
    at.file_uploader[0].set_value(
        [("anh.jpg", b"noi-dung-anh", "image/jpeg")]
    )
    # Chạy lại để lưu tạm
    at.run(timeout=30)
    # Ghi lại thư mục tạm trước khi xóa file
    thu_muc_cu = Path(at.session_state["thu_muc_tam"])
    assert thu_muc_cu.is_dir()
    # Xóa hết file trong ô tải lên
    at.file_uploader[0].clear()
    # Chạy lại ứng dụng
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # Hiển thị lại thông báo chưa chọn ảnh
    assert at.info[0].value == "Chưa chọn ảnh nào."
    # Không còn file tạm và thư mục tạm cũ đã bị xóa
    assert at.session_state["anh_tam"] == []
    assert not thu_muc_cu.exists()


# G8.04: rerun khi danh sách file không đổi thì không ghi lại file tạm
def test_rerun_khong_doi_danh_sach_khong_ghi_lai_file_tam(mo_app):
    """Kiểm tra chạy lại giao diện mà file không đổi thì không ghi đè file tạm."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # Chọn một ảnh hợp lệ
    at.file_uploader[0].set_value(
        [("anh.jpg", b"noi-dung-anh", "image/jpeg")]
    )
    # Chạy lại để lưu tạm
    at.run(timeout=30)
    # Ghi lại đường dẫn và thời điểm sửa đổi của file tạm
    duong_dan = Path(at.session_state["anh_tam"][0]["duong_dan_tam"])
    moc_cu = duong_dan.stat().st_mtime_ns
    # Chạy lại ứng dụng mà không thay đổi danh sách file
    at.run(timeout=30)
    # Không phát sinh lỗi và file tạm vẫn giữ nguyên, không bị ghi lại
    assert not at.exception
    assert duong_dan.exists()
    assert duong_dan.stat().st_mtime_ns == moc_cu


# G8.04: đổi danh sách file thì file tạm cũ bị xóa, chỉ còn file mới
def test_doi_danh_sach_cap_nhat_file_tam(mo_app):
    """Kiểm tra chọn danh sách mới thì file tạm cũ được thay bằng file mới."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # Chọn hai ảnh hợp lệ
    at.file_uploader[0].set_value(
        [
            ("mot.jpg", b"noi-dung-mot", "image/jpeg"),
            ("hai.jpg", b"noi-dung-hai", "image/jpeg"),
        ]
    )
    # Chạy lại để lưu tạm
    at.run(timeout=30)
    # Ghi lại thư mục tạm cũ
    thu_muc_cu = Path(at.session_state["thu_muc_tam"])
    # Đổi sang danh sách chỉ còn một ảnh mới
    at.file_uploader[0].set_value(
        [("ba.png", b"noi-dung-ba", "image/png")]
    )
    # Chạy lại ứng dụng
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # Chỉ còn đúng một file tạm mang nội dung mới
    assert len(at.session_state["anh_tam"]) == 1
    duong_dan_moi = Path(at.session_state["anh_tam"][0]["duong_dan_tam"])
    assert duong_dan_moi.read_bytes() == b"noi-dung-ba"
    # Thư mục tạm cũ đã bị xóa
    assert not thu_muc_cu.exists()


# G8.05: trộn file hợp lệ với file sai loại/quá dung lượng thì vẫn lưu file hợp lệ
def test_bo_qua_file_sai_loai_va_qua_dung_luong(mo_app):
    """Kiểm tra file sai loại/quá lớn bị bỏ qua nhưng file hợp lệ vẫn được lưu."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # Danh sách gồm 1 ảnh hợp lệ, 1 file sai loại và 1 file quá 5 MB
    at.file_uploader[0].set_value(
        [
            ("hop_le.jpg", b"noi-dung-hop-le", "image/jpeg"),
            ("sai_loai.txt", b"khong-phai-anh", "text/plain"),
            ("qua_5mb.jpg", b"0" * (DUNG_LUONG_TOI_DA_BYTE + 1), "image/jpeg"),
        ]
    )
    # Chạy lại ứng dụng
    at.run(timeout=30)
    # Không phát sinh lỗi và vẫn lưu được file hợp lệ
    assert not at.exception
    assert len(at.session_state["anh_tam"]) == 1
    assert Path(at.session_state["anh_tam"][0]["duong_dan_tam"]).read_bytes() == b"noi-dung-hop-le"
    # Thông báo nêu đúng tổng số ảnh, số hợp lệ và số bị bỏ qua
    assert _co_thong_bao(at, "Đã chọn 3 ảnh: 1 ảnh hợp lệ, 2 ảnh bị bỏ qua.")
    # Cảnh báo nêu đúng tên file và lý do bằng tiếng Việt
    assert len(at.warning) == 1
    canh_bao = at.warning[0].value
    assert "sai_loai.txt" in canh_bao
    assert "chỉ nhận ảnh JPG, JPEG, PNG hoặc PDF" in canh_bao
    assert "qua_5mb.jpg" in canh_bao
    assert "vượt quá 5 MB" in canh_bao
    # Chỉ có đúng một file tạm được tạo, file lỗi không được lưu
    thu_muc = Path(at.session_state["thu_muc_tam"])
    assert len(list(thu_muc.iterdir())) == 1


# G8.05: file vừa sai loại vừa quá dung lượng phải báo đủ cả hai lý do
def test_file_sai_loai_va_qua_lon_bao_ca_hai_ly_do(mo_app):
    """Kiểm tra một file vi phạm cả loại lẫn dung lượng nhận đủ hai lý do."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # File vừa sai đuôi vừa lớn hơn 5 MB một byte
    at.file_uploader[0].set_value(
        [("sai_va_lon.txt", b"0" * (DUNG_LUONG_TOI_DA_BYTE + 1), "text/plain")]
    )
    # Chạy lại ứng dụng
    at.run(timeout=30)
    # Không phát sinh lỗi và không có file tạm nào được lưu
    assert not at.exception
    assert at.session_state["anh_tam"] == []
    # Thông báo 0 ảnh hợp lệ, 1 ảnh bị bỏ qua
    assert _co_thong_bao(at, "Đã chọn 1 ảnh: 0 ảnh hợp lệ, 1 ảnh bị bỏ qua.")
    # Một cảnh báo chứa đủ tên file và cả hai lý do
    assert len(at.warning) == 1
    canh_bao = at.warning[0].value
    assert "sai_va_lon.txt" in canh_bao
    assert "chỉ nhận ảnh JPG, JPEG, PNG hoặc PDF" in canh_bao
    assert "5.00 MB vượt quá 5 MB" in canh_bao


# G8.05: đúng 5 MB được nhận, lớn hơn 1 byte bị từ chối
def test_bien_dung_luong_dung_5mb_nhan_va_hon_1_byte_tu_choi(mo_app):
    """Kiểm tra biên dung lượng: đúng 5 MB hợp lệ, 5 MB + 1 byte bị bỏ qua."""
    # Mở ứng dụng ban đầu
    at = mo_app()
    # Một file đúng 5 MB và một file lớn hơn đúng 1 byte
    at.file_uploader[0].set_value(
        [
            ("dung.jpg", b"a" * DUNG_LUONG_TOI_DA_BYTE, "image/jpeg"),
            ("hon.jpg", b"b" * (DUNG_LUONG_TOI_DA_BYTE + 1), "image/jpeg"),
        ]
    )
    # Chạy lại ứng dụng
    at.run(timeout=30)
    # Không phát sinh lỗi, đúng file 5 MB được lưu
    assert not at.exception
    assert len(at.session_state["anh_tam"]) == 1
    muc = at.session_state["anh_tam"][0]
    assert muc["ten_goc"] == "dung.jpg"
    assert muc["kich_thuoc"] == DUNG_LUONG_TOI_DA_BYTE
    # Thông báo 1 ảnh hợp lệ, 1 ảnh bị bỏ qua và cảnh báo đúng file lớn hơn
    assert _co_thong_bao(at, "Đã chọn 2 ảnh: 1 ảnh hợp lệ, 1 ảnh bị bỏ qua.")
    assert len(at.warning) == 1
    assert "hon.jpg" in at.warning[0].value
    assert "dung.jpg" not in at.warning[0].value
    assert "5.00 MB vượt quá 5 MB" in at.warning[0].value


# G8.06: nút trích xuất tồn tại và bị khóa khi chưa có ảnh hợp lệ
def test_g8_06_nut_trich_xuat_ton_tai_va_bi_khoa_khi_chua_co_anh(mo_app):
    """Kiểm tra nút 'Bắt đầu trích xuất' và thanh tiến độ ở trạng thái ban đầu."""
    # Mở ứng dụng lúc chưa chọn ảnh nào
    at = mo_app()
    # Không phát sinh lỗi khi dựng giao diện
    assert not at.exception
    # Có đúng một nút bắt đầu trích xuất và đang bị vô hiệu hóa
    # (sidebar có thêm nút Xóa tất cả nên lọc theo nhãn để không đếm nhầm)
    ds_nut_bat_dau = [b for b in at.button if b.label == "Bắt đầu trích xuất"]
    assert len(ds_nut_bat_dau) == 1
    assert ds_nut_bat_dau[0].label == "Bắt đầu trích xuất"
    assert ds_nut_bat_dau[0].disabled is True
    # Có đúng một thanh tiến độ đang ở 0% kèm dòng nhắc bắt đầu
    assert len(at.get("progress")) == 1
    thanh = at.get("progress")[0].proto
    assert thanh.value == 0
    assert thanh.text == "Chưa bắt đầu trích xuất."


# G8.06: bấm nút thì chạy pipeline giả, cập nhật tiến độ, lưu kết quả và không chạy lại khi rerun
def test_g8_06_bam_nut_cap_nhat_tien_do_luu_ket_qua_va_rerun_khong_chay_lai(
    mo_app, monkeypatch
):
    """Kiểm tra luồng trích xuất đầy đủ với pipeline giả, không gọi OCR/mạng."""
    # Ghi lại mọi lần gọi thanh tiến độ để kiểm tra dòng chữ trong lúc chạy
    cac_loi_goi_progress = []
    ham_progress_goc = ProgressMixin.progress

    # Hàm bọc ghi lại giá trị và dòng chữ rồi gọi lại hàm gốc của Streamlit
    def ghi_lai_progress(self, *args, **kwargs):
        # Lấy giá trị tiến độ từ tham số vị trí hoặc từ khóa
        gia_tri = args[0] if args else kwargs.get("value")
        # Lấy dòng chữ từ tham số từ khóa hoặc tham số vị trí thứ hai
        noi_dung = kwargs.get("text")
        if noi_dung is None and len(args) > 1:
            noi_dung = args[1]
        # Lưu lại một bản ghi để kiểm tra thứ tự cập nhật
        cac_loi_goi_progress.append((gia_tri, noi_dung))
        # Gọi hàm gốc để giao diện vẫn cập nhật bình thường
        return ham_progress_goc(self, *args, **kwargs)

    # Thay tạm phương thức progress bằng hàm ghi lại
    monkeypatch.setattr(ProgressMixin, "progress", ghi_lai_progress)

    # Danh sách ghi lại các lần pipeline giả được gọi
    cac_lan_goi = []

    # Pipeline giả: nhận danh sách đường dẫn, gọi callback từng ảnh và trả BanGhi giả
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Chuyển danh sách đường dẫn về list để ghi lại
        ds_duong_dan = list(danh_sach_duong_dan)
        # Lưu lại danh sách và cờ dung_ai để kiểm tra sau
        cac_lan_goi.append({"danh_sach": ds_duong_dan, "dung_ai": dung_ai})
        # Khởi tạo kết quả 3 nhóm rỗng
        ket_qua = {"chac_chan": [], "can_xem_lai": [], "chua_ro": []}
        # Tạo một bản ghi giả cho mỗi ảnh theo thứ tự đầu vào
        for vi_tri, duong_dan in enumerate(ds_duong_dan, start=1):
            # Bản ghi giả luôn thuộc nhóm chắc chắn để tổng kết dễ đối chiếu
            ban_ghi = BanGhi(
                ten_file=Path(duong_dan).name,
                trang_thai="chac_chan",
            )
            # Thêm bản ghi vào nhóm chắc chắn
            ket_qua["chac_chan"].append(ban_ghi)
            # Gọi callback tiến độ giống pipeline thật sau mỗi ảnh
            if callback_tien_do is not None:
                callback_tien_do(vi_tri, len(ds_duong_dan), ban_ghi)
        # Trả về kết quả 3 nhóm
        return ket_qua

    # Gắn pipeline giả vào module core.pipeline để app/app.py dùng khi chạy
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)

    # Mở ứng dụng và tải lên hai ảnh hợp lệ giả
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("mot.jpg", b"noi-dung-mot", "image/jpeg"),
            ("hai.jpg", b"noi-dung-hai", "image/jpeg"),
        ]
    )
    # Chạy lại để lưu tạm hai ảnh
    at.run(timeout=30)
    # Không phát sinh lỗi và nút bắt đầu được bật khi có ảnh hợp lệ
    assert not at.exception
    assert _nut_bat_dau(at).disabled is False
    # Ghi lại danh sách đường dẫn tạm mà app đã tạo
    ds_tam = [muc["duong_dan_tam"] for muc in at.session_state["anh_tam"]]

    # Bấm nút bắt đầu trích xuất rồi chạy lại ứng dụng
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    # Không có ngoại lệ lọt ra giao diện
    assert not at.exception
    # Pipeline giả được gọi đúng một lần, đúng danh sách ảnh tạm, không bật AI
    assert len(cac_lan_goi) == 1
    assert cac_lan_goi[0]["danh_sach"] == ds_tam
    assert cac_lan_goi[0]["dung_ai"] is False
    # Kết quả được lưu vào session_state với đúng 3 khóa và 2 bản ghi
    ket_qua = at.session_state["ket_qua"]
    assert isinstance(ket_qua, dict)
    assert set(ket_qua) == {"chac_chan", "can_xem_lai", "chua_ro"}
    assert len(ket_qua["chac_chan"]) == 2
    # Dòng tổng kết hiển thị đúng số lượng từng nhóm
    assert _co_thong_bao(
        at, "Đã xử lý xong 2 ảnh: Chắc chắn 2, Cần xem lại 0, Chưa rõ 0."
    )

    # Kiểm tra dòng tiến độ: đang chạy là 'Đang xử lý ảnh k/N', xong là 'Đã xử lý N/N ảnh'
    cac_dong = [noi_dung for _, noi_dung in cac_loi_goi_progress if noi_dung]
    assert "Đang xử lý ảnh 1/2" in cac_dong
    assert "Đang xử lý ảnh 2/2" in cac_dong
    assert "Đã xử lý 2/2 ảnh" in cac_dong
    assert (
        cac_dong.index("Đang xử lý ảnh 1/2")
        < cac_dong.index("Đang xử lý ảnh 2/2")
        < cac_dong.index("Đã xử lý 2/2 ảnh")
    )
    # Lần cập nhật hoàn tất dùng giá trị 1.0 và đúng dòng 'Đã xử lý 2/2 ảnh'
    lan_hoan_tat = [
        (gia_tri, noi_dung)
        for gia_tri, noi_dung in cac_loi_goi_progress
        if noi_dung == "Đã xử lý 2/2 ảnh"
    ]
    assert lan_hoan_tat
    assert lan_hoan_tat[-1][0] == 1.0
    # Thanh tiến độ cuối cùng đạt 100% và không còn hiển thị 'Đang xử lý'
    thanh = at.get("progress")[0].proto
    assert thanh.value == 100
    assert thanh.text == "Đã xử lý 2/2 ảnh"

    # Rerun không bấm lại: kết quả vẫn còn, pipeline không bị gọi lại
    at.run(timeout=30)
    assert not at.exception
    assert len(cac_lan_goi) == 1
    assert at.session_state["ket_qua"] is not None
    assert at.get("progress")[0].proto.value == 100
    assert at.get("progress")[0].proto.text == "Đã xử lý 2/2 ảnh"
    assert _co_thong_bao(
        at, "Đã xử lý xong 2 ảnh: Chắc chắn 2, Cần xem lại 0, Chưa rõ 0."
    )

    # Đổi danh sách ảnh: kết quả cũ bị xóa và thanh trở về trạng thái ban đầu
    at.file_uploader[0].set_value(
        [("ba.png", b"noi-dung-ba", "image/png")]
    )
    at.run(timeout=30)
    assert not at.exception
    assert at.session_state["ket_qua"] is None
    assert at.get("progress")[0].proto.value == 0
    assert at.get("progress")[0].proto.text == "Chưa bắt đầu trích xuất."
    assert not _co_thong_bao(at, "Đã xử lý xong")

    # Xóa hết ảnh: nút trích xuất bị khóa lại và không còn kết quả
    at.file_uploader[0].clear()
    at.run(timeout=30)
    assert not at.exception
    assert _nut_bat_dau(at).disabled is True
    assert at.session_state["ket_qua"] is None


# G8.06: điều chỉnh 3 - dòng tiến độ đổi từ "Đang xử lý ảnh k/N" sang "Đã xử lý N/N ảnh"
def test_g8_06_dong_tien_do_chuyen_tu_dang_xu_ly_sang_da_xu_ly(
    mo_app, monkeypatch
):
    """Kiểm tra riêng dòng tiến độ khi đang chạy và sau khi xử lý xong."""
    # Ghi lại mọi lần cập nhật tiến độ dưới dạng (giá trị, dòng chữ)
    cac_cap_nhat = []
    # Lưu hàm gốc để gọi lại sau khi ghi nhận
    ham_progress_goc = ProgressMixin.progress

    # Hàm bọc ghi lại giá trị và dòng chữ rồi gọi lại hàm gốc của Streamlit
    def ghi_lai_progress(self, *args, **kwargs):
        # Lấy giá trị tiến độ từ tham số vị trí hoặc từ khóa
        gia_tri = args[0] if args else kwargs.get("value")
        # Lấy dòng chữ từ tham số từ khóa hoặc tham số vị trí thứ hai
        noi_dung = kwargs.get("text")
        if noi_dung is None and len(args) > 1:
            noi_dung = args[1]
        # Lưu lại một bản ghi để kiểm tra thứ tự cập nhật
        cac_cap_nhat.append((gia_tri, noi_dung))
        # Gọi hàm gốc để giao diện vẫn cập nhật bình thường
        return ham_progress_goc(self, *args, **kwargs)

    # Thay tạm phương thức progress bằng hàm ghi lại
    monkeypatch.setattr(ProgressMixin, "progress", ghi_lai_progress)

    # Pipeline giả: báo callback tiến độ cho từng ảnh rồi trả kết quả hợp lệ
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Chuyển danh sách đường dẫn về list để đếm tổng số ảnh
        ds_duong_dan = list(danh_sach_duong_dan)
        # Khởi tạo kết quả 3 nhóm rỗng
        ket_qua = {"chac_chan": [], "can_xem_lai": [], "chua_ro": []}
        # Tạo một bản ghi giả cho mỗi ảnh theo thứ tự đầu vào
        for vi_tri, duong_dan in enumerate(ds_duong_dan, start=1):
            # Bản ghi giả luôn thuộc nhóm chắc chắn
            ban_ghi = BanGhi(
                ten_file=Path(duong_dan).name,
                trang_thai="chac_chan",
            )
            # Thêm bản ghi vào nhóm chắc chắn
            ket_qua["chac_chan"].append(ban_ghi)
            # Gọi callback tiến độ giống pipeline thật sau mỗi ảnh
            if callback_tien_do is not None:
                callback_tien_do(vi_tri, len(ds_duong_dan), ban_ghi)
        # Trả về kết quả 3 nhóm
        return ket_qua

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)

    # Mở ứng dụng và tải lên ba ảnh hợp lệ giả
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("mot.jpg", b"noi-dung-mot", "image/jpeg"),
            ("hai.jpg", b"noi-dung-hai", "image/jpeg"),
            ("ba.jpg", b"noi-dung-ba", "image/jpeg"),
        ]
    )
    # Chạy lại để lưu tạm ba ảnh
    at.run(timeout=30)
    assert not at.exception
    # Xóa lịch sử cập nhật của lần dựng giao diện trước khi bấm nút
    cac_cap_nhat.clear()

    # Bấm nút bắt đầu trích xuất rồi chạy lại ứng dụng
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception

    # Lấy các dòng chữ tiến độ theo đúng thứ tự đã cập nhật
    cac_dong = [noi_dung for _, noi_dung in cac_cap_nhat if noi_dung]
    # Trong lúc chạy phải là "Đang xử lý ảnh k/N" theo đúng thứ tự từng ảnh
    assert "Đang xử lý ảnh 1/3" in cac_dong
    assert "Đang xử lý ảnh 2/3" in cac_dong
    assert "Đang xử lý ảnh 3/3" in cac_dong
    # Khi xong phải đổi thành "Đã xử lý N/N ảnh"
    assert "Đã xử lý 3/3 ảnh" in cac_dong
    assert (
        cac_dong.index("Đang xử lý ảnh 1/3")
        < cac_dong.index("Đang xử lý ảnh 2/3")
        < cac_dong.index("Đang xử lý ảnh 3/3")
        < cac_dong.index("Đã xử lý 3/3 ảnh")
    )
    # Lần cập nhật cuối cùng dùng giá trị 1.0 và dòng "Đã xử lý 3/3 ảnh"
    assert cac_cap_nhat[-1] == (1.0, "Đã xử lý 3/3 ảnh")
    # Thanh tiến độ cuối cùng đạt 100% và không còn dòng "Đang xử lý"
    thanh = at.get("progress")[0].proto
    assert thanh.value == 100
    assert thanh.text == "Đã xử lý 3/3 ảnh"


# G8.06: chỉ ảnh hợp lệ đã qua G8.05 mới được đưa vào pipeline
def test_g8_06_chi_dua_anh_hop_le_vao_pipeline(mo_app, monkeypatch):
    """Kiểm tra file sai loại/quá lớn không được đưa cho process_nhieu."""
    # Danh sách ghi lại các lần gọi pipeline giả
    cac_lan_goi = []

    # Pipeline giả ghi lại danh sách nhận được và trả bản ghi chắc chắn
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Chuyển danh sách đường dẫn về list và lưu lại
        ds_duong_dan = list(danh_sach_duong_dan)
        cac_lan_goi.append(ds_duong_dan)
        # Khởi tạo kết quả 3 nhóm rỗng
        ket_qua = {"chac_chan": [], "can_xem_lai": [], "chua_ro": []}
        # Tạo bản ghi giả cho từng ảnh nhận được
        for vi_tri, duong_dan in enumerate(ds_duong_dan, start=1):
            # Bản ghi giả thuộc nhóm chắc chắn
            ban_ghi = BanGhi(
                ten_file=Path(duong_dan).name, trang_thai="chac_chan"
            )
            # Thêm vào nhóm chắc chắn
            ket_qua["chac_chan"].append(ban_ghi)
            # Gọi callback tiến độ nếu có
            if callback_tien_do is not None:
                callback_tien_do(vi_tri, len(ds_duong_dan), ban_ghi)
        # Trả về kết quả 3 nhóm
        return ket_qua

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)

    # Mở ứng dụng và tải lên 1 ảnh hợp lệ cùng 2 file lỗi
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("hop_le.jpg", b"noi-dung-hop-le", "image/jpeg"),
            ("sai_loai.txt", b"khong-phai-anh", "text/plain"),
            ("qua_5mb.jpg", b"0" * (DUNG_LUONG_TOI_DA_BYTE + 1), "image/jpeg"),
        ]
    )
    # Chạy lại để lưu tạm đúng một ảnh hợp lệ
    at.run(timeout=30)
    assert not at.exception
    assert len(at.session_state["anh_tam"]) == 1
    # Ghi lại đường dẫn tạm của ảnh hợp lệ duy nhất
    ds_tam_hop_le = [at.session_state["anh_tam"][0]["duong_dan_tam"]]
    # Bấm nút trích xuất và chạy lại ứng dụng
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    # Pipeline chỉ nhận đúng một đường dẫn của ảnh hợp lệ
    assert not at.exception
    assert cac_lan_goi == [ds_tam_hop_le]


# G8.06: pipeline ném lỗi bất ngờ thì app báo câu thân thiện, không lưu kết quả
def test_g8_06_pipeline_loi_bao_than_thien_va_khong_luu_ket_qua(
    mo_app, monkeypatch
):
    """Kiểm tra lỗi pipeline bất ngờ không làm sập app và không lưu kết quả."""

    # Pipeline giả luôn ném lỗi bất ngờ
    def process_nhieu_loi(*args, **kwargs):
        # Ném lỗi để kiểm tra nhánh bắt lỗi của app
        raise RuntimeError("loi gia lap")

    # Gắn pipeline lỗi vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_loi)

    # Mở ứng dụng và tải lên một ảnh hợp lệ giả
    at = mo_app()
    at.file_uploader[0].set_value(
        [("anh.jpg", b"noi-dung-anh", "image/jpeg")]
    )
    at.run(timeout=30)
    # Bấm nút trích xuất rồi chạy lại ứng dụng
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    # App tự bắt lỗi nên không có ngoại lệ lọt ra giao diện
    assert not at.exception
    # Không lưu kết quả lỗi vào session_state
    assert at.session_state["ket_qua"] is None
    # Hiển thị đúng câu báo lỗi thân thiện, không lộ chi tiết kỹ thuật
    assert any(
        "Có lỗi khi xử lý ảnh, hãy thử lại hoặc nhập tay." in str(khoi.value)
        for khoi in at.error
    )
    assert not _co_thong_bao(at, "Đã xử lý xong")
    # Thanh tiến độ trở về trạng thái ban đầu
    thanh = at.get("progress")[0].proto
    assert thanh.value == 0
    assert thanh.text == "Chưa bắt đầu trích xuất."


# G8.07: tách lỗi chất lượng ảnh (chụp lại) với lỗi dữ liệu (kiểm tra và sửa tay)
def test_g8_07_tach_loi_chat_luong_anh_va_loi_du_lieu(mo_app, monkeypatch):
    """Kiểm tra câu hướng dẫn đúng nhóm và không lộ mã kỹ thuật/giá trị trường."""

    # Pipeline giả trả về 2 bản ghi: một ảnh xấu và một bản ghi lỗi dữ liệu
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm để app tự đổi lại tên file gốc khi hiển thị
        ds_duong_dan = list(danh_sach_duong_dan)
        # Bản ghi ảnh mờ/tối/chói/nhỏ kèm các lý do chất lượng ảnh
        ban_ghi_anh = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name,
            trang_thai="chua_ro",
            canh_bao_anh=["mo", "qua_toi", "qua_sang", "qua_nho"],
            ly_do=[
                tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh"),
                tao_ly_do("L03", None, "File hỏng, sai định dạng hoặc quá 5 MB"),
                tao_ly_do("L04", None, "Ảnh hơi mờ, nên kiểm tra kỹ"),
            ],
        )
        # Bản ghi lỗi dữ liệu kèm các lý do thuộc nhóm kiểm tra và sửa tay
        ban_ghi_du_lieu = BanGhi(
            ten_file=Path(ds_duong_dan[1]).name,
            trang_thai="can_xem_lai",
            so_cccd="000000000000",
            ho_ten="Tên Giả 123",
            ngay_sinh="31/02/2000",
            ly_do=[
                tao_ly_do("L05", "so_cccd", "Dòng 'so_cccd' đọc chưa chắc chắn"),
                tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số"),
                tao_ly_do("L07", "ngay_sinh", "Ngày sinh không hợp lệ"),
                tao_ly_do(
                    "L08", "so_cccd", "Số CCCD không khớp giới tính hoặc năm sinh"
                ),
                tao_ly_do("L09", "ho_ten", "QR và OCR khác nhau ở: ho_ten"),
                tao_ly_do("L10", "so_cccd", "Trùng số CCCD với ảnh khác"),
                tao_ly_do("L11", "ho_ten", "Họ tên có ký tự lạ"),
                tao_ly_do("L12", None, "Dữ liệu nhập tay, cần xác nhận"),
            ],
        )
        # Trả về đúng 3 nhóm với 2 bản ghi
        return {
            "chac_chan": [],
            "can_xem_lai": [ban_ghi_du_lieu],
            "chua_ro": [ban_ghi_anh],
        }

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)

    # Mở ứng dụng và tải lên hai ảnh hợp lệ giả
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("anh_mo.jpg", b"noi-dung-anh", "image/jpeg"),
            ("du_lieu.jpg", b"noi-dung-du-lieu", "image/jpeg"),
        ]
    )
    at.run(timeout=30)
    # Bấm nút trích xuất rồi chạy lại ứng dụng
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # Có 3 khối cảnh báo: ảnh xấu, lỗi dữ liệu và cảnh báo xuất file còn bản ghi nghi ngờ
    assert len(_ds_noi_dung_canh_bao(at)) == 3

    # Nhóm chất lượng ảnh: mọi dòng đều hướng dẫn chụp lại
    canh_bao_anh = _tim_canh_bao(at, "Ảnh hơi mờ")
    for cau in (
        "Ảnh hơi mờ, hãy chụp lại ở nơi đủ sáng.",
        "Ảnh quá tối, hãy chụp lại ở nơi đủ sáng.",
        "Ảnh bị chói sáng, hãy chụp lại tránh ánh sáng chiếu trực tiếp.",
        "Ảnh quá nhỏ, hãy chụp lại gần hơn để thấy rõ thẻ.",
        "Không đọc được thông tin trên thẻ, hãy chụp lại rõ hơn.",
        "File ảnh bị hỏng, sai định dạng hoặc quá 5 MB; "
        "hãy chọn ảnh JPG/PNG khác rồi chụp lại.",
    ):
        # Từng câu hướng dẫn chất lượng ảnh phải có trong cảnh báo
        assert cau in canh_bao_anh
    # Không lặp câu L04 chung khi đã có câu cảnh báo ảnh cụ thể
    assert "Ảnh chưa đủ rõ (mờ, tối, chói hoặc quá nhỏ), hãy chụp lại." not in canh_bao_anh
    # Mọi dòng của nhóm chất lượng ảnh đều dùng từ 'chụp lại'
    assert all(
        "chụp lại" in dong for dong in canh_bao_anh.splitlines()
    )

    # Nhóm lỗi dữ liệu: mọi dòng dùng 'kiểm tra và sửa tay', không bảo chụp lại
    canh_bao_du_lieu = _tim_canh_bao(at, "Hãy kiểm tra và sửa tay số CCCD")
    for cau in (
        "Hãy kiểm tra và sửa tay số CCCD vì chữ đọc chưa chắc chắn.",
        "Hãy kiểm tra và sửa tay số CCCD.",
        "Hãy kiểm tra và sửa tay ngày sinh.",
        "Số CCCD không khớp với giới tính hoặc năm sinh, hãy kiểm tra và sửa tay.",
        "Hãy kiểm tra và sửa tay họ tên vì QR và OCR khác nhau.",
        "Số CCCD bị trùng với ảnh khác trong lô, hãy kiểm tra và sửa tay nếu cần.",
        "Hãy kiểm tra và sửa tay họ tên vì có ký tự lạ.",
        "Dữ liệu nhập tay chưa được xác nhận, hãy kiểm tra và sửa tay nếu cần.",
    ):
        # Từng câu hướng dẫn lỗi dữ liệu phải có trong cảnh báo
        assert cau in canh_bao_du_lieu
    assert "chụp lại" not in canh_bao_du_lieu
    # Mọi dòng của nhóm lỗi dữ liệu đều dùng 'sửa tay'
    assert all(
        "sửa tay" in dong for dong in canh_bao_du_lieu.splitlines()
    )

    # Không hiển thị mã kỹ thuật thô hoặc giá trị trường (chỉ tên trường)
    tat_ca_canh_bao = " ".join(_ds_noi_dung_canh_bao(at))
    for ma in (
        "L02", "L03", "L04", "L05", "L06", "L07", "L08", "L09", "L10", "L11", "L12"
    ):
        # Mã lý do kỹ thuật không được lọt ra câu thân thiện
        assert ma not in tat_ca_canh_bao
    for gia_tri in ("000000000000", "Tên Giả 123", "31/02/2000"):
        # Giá trị trường giả không được hiển thị
        assert gia_tri not in tat_ca_canh_bao
    # Tên file gốc (không phải tên file tạm có số thứ tự) được hiển thị
    assert any(
        "anh_mo.jpg" in str(khoi.value) and "Chưa rõ" in str(khoi.value)
        for khoi in at.markdown
    )


# G8.07: ghép đúng tên trường tiếng Việt cho L01/L05/L06/L07/L09/L11 và bỏ trường lạ
def test_g8_07_ghep_ten_truong_tieng_viet_va_bo_qua_truong_la(mo_app, monkeypatch):
    """Kiểm tra câu hướng dẫn nêu đúng tên trường, trường lạ thì bỏ phần tên."""

    # Pipeline giả trả về một bản ghi can_xem_lai chứa đủ các mã gắn với trường
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm đầu vào để app đổi lại tên gốc khi hiển thị
        ds_duong_dan = list(danh_sach_duong_dan)
        # Bản ghi có cả trường hợp trường hợp lệ lẫn trường lạ
        ban_ghi = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name,
            trang_thai="can_xem_lai",
            so_cccd="111111111111",
            ho_ten="Tên Giả Không Hiện",
            ly_do=[
                tao_ly_do("L01", "ho_ten", "Thiếu ho_ten"),
                tao_ly_do("L05", "so_cccd", "Dòng 'so_cccd' đọc chưa chắc chắn"),
                tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số"),
                tao_ly_do("L07", "ngay_sinh", "Ngày sinh không hợp lệ"),
                tao_ly_do("L09", "ho_ten", "QR và OCR khác nhau ở: ho_ten"),
                tao_ly_do("L11", "ho_ten", "Họ tên có ký tự lạ"),
                tao_ly_do("L06", "truong_la", "Lý do trường lạ"),
                tao_ly_do("L05", "truong_la", "Lý do trường lạ"),
                tao_ly_do("L01", "truong_la", "Lý do trường lạ"),
            ],
        )
        # Trả về đúng 3 nhóm với 1 bản ghi
        return {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)

    # Mở ứng dụng và tải lên một ảnh hợp lệ giả
    at = mo_app()
    at.file_uploader[0].set_value(
        [("ho_so.jpg", b"noi-dung-ho-so", "image/jpeg")]
    )
    at.run(timeout=30)
    # Bấm nút trích xuất rồi chạy lại ứng dụng
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # Lấy cảnh báo chứa câu hướng dẫn đầu tiên
    canh_bao = _tim_canh_bao(at, "Thiếu họ tên")

    # Các mã gắn trường phải ghép tên trường tiếng Việt có dấu
    for cau in (
        "Thiếu họ tên, hãy kiểm tra và nhập tay.",
        "Hãy kiểm tra và sửa tay số CCCD vì chữ đọc chưa chắc chắn.",
        "Hãy kiểm tra và sửa tay số CCCD.",
        "Hãy kiểm tra và sửa tay ngày sinh.",
        "Hãy kiểm tra và sửa tay họ tên vì QR và OCR khác nhau.",
        "Hãy kiểm tra và sửa tay họ tên vì có ký tự lạ.",
        # Trường lạ thì dùng câu dự phòng, bỏ phần tên trường
        "Thông tin trên thẻ chưa đúng, hãy kiểm tra và sửa tay.",
        "Có thông tin đọc chưa chắc chắn, hãy kiểm tra và sửa tay.",
        "Thiếu thông tin bắt buộc, hãy kiểm tra và nhập tay.",
    ):
        # Từng câu mong đợi phải xuất hiện trong cảnh báo
        assert cau in canh_bao

    # Không lộ tên khóa trường lạ, không còn chỗ trống mẫu câu
    assert "truong_la" not in canh_bao
    assert "{truong}" not in canh_bao
    # Tuyệt đối không dùng giá trị trường để ghép câu
    assert "111111111111" not in canh_bao
    assert "Tên Giả Không Hiện" not in canh_bao


# G8.07: mã lạ dùng thông báo gốc nếu có, bản ghi không lý do vẫn có câu mặc định
def test_g8_07_ma_la_va_ban_ghi_khong_co_ly_do(mo_app, monkeypatch):
    """Kiểm tra fallback thân thiện với mã lạ và bản ghi không có lý do."""

    # Pipeline giả trả về một bản ghi mã lạ và một bản ghi chưa rõ không lý do
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm đầu vào
        ds_duong_dan = list(danh_sach_duong_dan)
        # Bản ghi có mã lạ nhưng kèm thông báo gốc
        ban_ghi_ma_la = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name,
            trang_thai="can_xem_lai",
            ly_do=[tao_ly_do("L99", None, "Thông báo gốc từ pipeline")],
        )
        # Bản ghi chưa rõ không có lý do nào
        ban_ghi_khong_ly_do = BanGhi(
            ten_file=Path(ds_duong_dan[1]).name,
            trang_thai="chua_ro",
            ly_do=[],
        )
        # Trả về đúng 3 nhóm với 2 bản ghi
        return {
            "chac_chan": [],
            "can_xem_lai": [ban_ghi_ma_la],
            "chua_ro": [ban_ghi_khong_ly_do],
        }

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)

    # Mở ứng dụng và tải lên hai ảnh hợp lệ giả
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("ma_la.jpg", b"noi-dung-ma-la", "image/jpeg"),
            ("khong_ly_do.jpg", b"noi-dung-khong-ly-do", "image/jpeg"),
        ]
    )
    at.run(timeout=30)
    # Bấm nút trích xuất rồi chạy lại ứng dụng
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # Mã lạ hiển thị thông báo gốc, không lộ mã kỹ thuật
    canh_bao_ma_la = _tim_canh_bao(at, "Thông báo gốc từ pipeline")
    assert "L99" not in canh_bao_ma_la
    # Bản ghi chưa rõ không có lý do vẫn có câu mặc định thân thiện
    assert _tim_canh_bao(at, "Cần kiểm tra lại kết quả này.")


# G8.08: 3 thẻ thống kê đúng nhãn, đúng số lượng và đúng màu theo từng nhóm
def test_g8_08_the_thong_ke_3_nhom_dung_nhan_so_luong_va_mau(mo_app, monkeypatch):
    """Kiểm tra 3 thẻ Chắc chắn/Cần xem lại/Chưa rõ có màu xanh, vàng, đỏ."""
    # Pipeline giả trả về 3 nhóm với số lượng khác nhau để dễ đối chiếu
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy danh sách đường dẫn ảnh tạm theo đúng thứ tự
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi giả cho nhóm Chắc chắn (1 bản ghi)
        ban_ghi_chac_chan = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name, trang_thai="chac_chan"
        )
        # Tạo 2 bản ghi giả cho nhóm Cần xem lại
        ban_ghi_xem_lai_1 = BanGhi(
            ten_file=Path(ds_duong_dan[1]).name,
            trang_thai="can_xem_lai",
            ly_do=[tao_ly_do("L06", "so_cccd", "Số CCCD sai")],
        )
        # Bản ghi Cần xem lại thứ hai có lý do khác
        ban_ghi_xem_lai_2 = BanGhi(
            ten_file=Path(ds_duong_dan[2]).name,
            trang_thai="can_xem_lai",
            ly_do=[tao_ly_do("L07", "ngay_sinh", "Ngày sinh sai")],
        )
        # Tạo 1 bản ghi giả cho nhóm Chưa rõ
        ban_ghi_chua_ro = BanGhi(
            ten_file=Path(ds_duong_dan[3]).name,
            trang_thai="chua_ro",
            ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ")],
        )
        # Trả về đúng cấu trúc 3 nhóm
        return {
            "chac_chan": [ban_ghi_chac_chan],
            "can_xem_lai": [ban_ghi_xem_lai_1, ban_ghi_xem_lai_2],
            "chua_ro": [ban_ghi_chua_ro],
        }

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và tải lên 4 ảnh giả hợp lệ
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("mot.jpg", b"noi-dung-mot", "image/jpeg"),
            ("hai.jpg", b"noi-dung-hai", "image/jpeg"),
            ("ba.jpg", b"noi-dung-ba", "image/jpeg"),
            ("bon.jpg", b"noi-dung-bon", "image/jpeg"),
        ]
    )
    at.run(timeout=30)
    # Bấm nút trích xuất và chạy lại giao diện
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # Phải có đúng 3 thẻ thống kê theo thứ tự Chắc chắn, Cần xem lại, Chưa rõ
    assert len(at.metric) == 3
    # Kiểm tra nhãn và số lượng hiển thị trên từng thẻ
    assert [the.label for the in at.metric] == ["Chắc chắn", "Cần xem lại", "Chưa rõ"]
    assert [str(the.value) for the in at.metric] == ["1", "2", "1"]
    # Gộp toàn bộ CSS đã chèn để kiểm tra đúng 3 màu lấy từ MAU_NHOM
    css = "\n".join(str(khoi.value) for khoi in at.markdown)
    # Màu xanh lá cho thẻ Chắc chắn
    assert MAU_NHOM["chac_chan"] in css
    # Màu vàng cam cho thẻ Cần xem lại
    assert MAU_NHOM["can_xem_lai"] in css
    # Màu đỏ cho thẻ Chưa rõ
    assert MAU_NHOM["chua_ro"] in css
    # CSS phải gắn đúng khóa container của từng thẻ
    assert "st-key-the_chac_chan" in css
    assert "st-key-the_can_xem_lai" in css
    assert "st-key-the_chua_ro" in css


# G8.08: chưa xử lý ảnh thì không dựng thẻ thống kê
def test_g8_08_chua_co_ket_qua_khong_hien_the_thong_ke(mo_app):
    """Kiểm tra khi chưa bấm trích xuất thì giao diện không có thẻ thống kê."""
    # Mở ứng dụng ở trạng thái ban đầu
    at = mo_app()
    assert not at.exception
    # Không có thẻ thống kê nào khi chưa có kết quả
    assert len(at.metric) == 0


# G8.09: tạo đúng 3 tab kèm số lượng và đặt cảnh báo vào đúng tab
def test_g8_09_ba_tab_kem_so_luong_va_canh_bao_dung_tab(mo_app, monkeypatch):
    """Kiểm tra tên 3 tab lấy từ kết quả và cảnh báo nằm trong tab tương ứng."""
    # Pipeline giả trả về 3 nhóm với số lượng 1, 2, 1
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy danh sách đường dẫn ảnh tạm theo đúng thứ tự
        ds_duong_dan = list(danh_sach_duong_dan)
        # Bản ghi Chắc chắn không có lý do
        ban_ghi_chac_chan = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name, trang_thai="chac_chan"
        )
        # Hai bản ghi Cần xem lại với lý do dữ liệu
        ban_ghi_xem_lai_1 = BanGhi(
            ten_file=Path(ds_duong_dan[1]).name,
            trang_thai="can_xem_lai",
            ly_do=[tao_ly_do("L06", "so_cccd", "Số CCCD sai")],
        )
        # Bản ghi Cần xem lại thứ hai thiếu họ tên
        ban_ghi_xem_lai_2 = BanGhi(
            ten_file=Path(ds_duong_dan[2]).name,
            trang_thai="can_xem_lai",
            ly_do=[tao_ly_do("L01", "ho_ten", "Thiếu ho_ten")],
        )
        # Một bản ghi Chưa rõ do ảnh mờ
        ban_ghi_chua_ro = BanGhi(
            ten_file=Path(ds_duong_dan[3]).name,
            trang_thai="chua_ro",
            canh_bao_anh=["mo"],
            ly_do=[tao_ly_do("L04", None, "Ảnh mờ")],
        )
        # Trả về đúng 3 khóa nhóm
        return {
            "chac_chan": [ban_ghi_chac_chan],
            "can_xem_lai": [ban_ghi_xem_lai_1, ban_ghi_xem_lai_2],
            "chua_ro": [ban_ghi_chua_ro],
        }

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và tải lên 4 ảnh giả hợp lệ
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("mot.jpg", b"noi-dung-mot", "image/jpeg"),
            ("hai.jpg", b"noi-dung-hai", "image/jpeg"),
            ("ba.jpg", b"noi-dung-ba", "image/jpeg"),
            ("bon.jpg", b"noi-dung-bon", "image/jpeg"),
        ]
    )
    at.run(timeout=30)
    # Bấm nút trích xuất rồi chạy lại giao diện
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # G13.02: có 2 tab nhập ảnh và đúng 3 tab kết quả với nhãn kèm số lượng
    assert len(at.tabs) == 5
    assert [tab.label for tab in at.tabs] == [
        "Tải ảnh/PDF",
        "Chụp ảnh",
        "Chắc chắn (1)",
        "Cần xem lại (2)",
        "Chưa rõ (1)",
    ]
    # Tab Chắc chắn không có cảnh báo nào
    assert len(at.tabs[2].warning) == 0
    # Tab Cần xem lại có đúng 2 cảnh báo ứng với 2 bản ghi
    assert len(at.tabs[3].warning) == 2
    # Cảnh báo lỗi số CCCD dùng câu kiểm tra và sửa tay
    noi_dung_canh_bao = [str(cb.value) for cb in at.tabs[3].warning]
    assert any("kiểm tra và sửa tay số CCCD" in noi_dung for noi_dung in noi_dung_canh_bao)
    # Cảnh báo thiếu họ tên dùng câu hướng dẫn nhập tay
    assert any("Thiếu họ tên" in noi_dung for noi_dung in noi_dung_canh_bao)
    # Tab Chưa rõ có đúng 1 cảnh báo ảnh mờ dùng câu chụp lại
    assert len(at.tabs[4].warning) == 1
    assert "chụp lại" in str(at.tabs[4].warning[0].value)


# G8.09: nhóm rỗng vẫn có tab kèm số 0 và thông báo không có bản ghi
def test_g8_09_nhom_rong_van_co_tab_va_thong_bao(mo_app, monkeypatch):
    """Kiểm tra kết quả rỗng vẫn hiển thị 3 tab ứng với số lượng 0."""
    # Pipeline giả trả về cả 3 nhóm đều rỗng
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Trả về 3 nhóm rỗng đúng cấu trúc
        return {"chac_chan": [], "can_xem_lai": [], "chua_ro": []}

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và tải lên 1 ảnh giả hợp lệ
    at = mo_app()
    at.file_uploader[0].set_value(
        [("rong.jpg", b"noi-dung-rong", "image/jpeg")]
    )
    at.run(timeout=30)
    # Bấm nút trích xuất rồi chạy lại giao diện
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # Vẫn có 3 tab kết quả với số lượng 0 (sau 2 tab nhập ảnh của G13.02)
    assert [tab.label for tab in at.tabs] == [
        "Tải ảnh/PDF",
        "Chụp ảnh",
        "Chắc chắn (0)",
        "Cần xem lại (0)",
        "Chưa rõ (0)",
    ]
    # Cả 3 tab kết quả đều có thông báo nhóm rỗng
    for tab in _tabs_ket_qua(at):
        assert any(
            "Chưa có bản ghi nào" in str(khoi.value) for khoi in tab.info
        )


# Tạo một bản ghi Chắc chắn hợp lệ bằng dữ liệu giả để kiểm thử G8.10
def _tao_ban_ghi_chac_chan_mau(
    ten_file="anh_mot.jpg",
    so_cccd="001090000001",
    ho_ten="Nguyễn Văn An",
):
    """Trả về BanGhi giả hợp lệ, nguồn QR, không có lý do nghi ngờ."""
    # Mọi trường bắt buộc đều hợp lệ theo bộ kiểm tra G7
    return BanGhi(
        ten_file=ten_file,
        so_cccd=so_cccd,
        ho_ten=ho_ten,
        ngay_sinh="15/03/1990",
        gioi_tinh="Nam",
        que_quan="Hà Nội",
        noi_thuong_tru="Số 1 đường Mẫu, Hà Nội",
        ngay_cap="01/01/2021",
        ngay_het_han="01/01/2031",
        nguon="qr",
        trang_thai="chac_chan",
        ly_do=[],
    )


# G8.10: sửa số CCCD thành 11 chữ số thì bản ghi rời tab Chắc chắn
def test_g8_10_sua_so_cccd_11_chu_so_roi_tab_chac_chan():
    """Kiểm tra bản ghi sửa CCCD sai bị kiểm tra lại và chuyển khỏi Chắc chắn."""
    # Bản ghi mục tiêu và bản ghi đối chứng không bị sửa
    ban_ghi_sua = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "001090000001")
    # Bản ghi thứ hai hợp lệ, sẽ giữ nguyên trong nhóm Chắc chắn
    ban_ghi_giu = _tao_ban_ghi_chac_chan_mau(
        "anh_hai.jpg", "001090000002", "Trần Văn Bình"
    )
    # Kết quả ban đầu chỉ có 2 bản ghi ở nhóm Chắc chắn
    ket_qua = {
        "chac_chan": [ban_ghi_sua, ban_ghi_giu],
        "can_xem_lai": [],
        "chua_ro": [],
    }
    # Cấp mã định danh duy nhất cho 2 bản ghi
    bang_ma = _dam_bao_ma_ban_ghi(ket_qua)
    # Hai bản ghi phải có mã khác nhau
    assert bang_ma[id(ban_ghi_sua)] != bang_ma[id(ban_ghi_giu)]
    # Tạo bảng hiển thị từ nhóm Chắc chắn
    bang = _tao_bang_chac_chan(ket_qua["chac_chan"], bang_ma)
    # Kiểm tra đủ cột tiếng Việt có dấu theo đúng thứ tự
    assert list(bang.columns) == [
        COT_MA_BAN_GHI,
        COT_TEN_FILE,
        *COT_DU_LIEU_BANG.values(),
    ]
    # Tìm đúng dòng của bản ghi mục tiêu theo mã định danh
    dieu_kien = bang[COT_MA_BAN_GHI] == bang_ma[id(ban_ghi_sua)]
    # Sửa số CCCD xuống còn 11 chữ số (sai định dạng)
    bang.loc[dieu_kien, "Số CCCD"] = "00109000001"
    # Áp dụng bảng đã sửa và chạy lại kiểm tra, phân loại theo G7
    ket_qua_moi, so_dong_da_sua = _ap_dung_sua_bang_chac_chan(
        ket_qua, bang, bang_ma
    )
    # Chỉ đúng 1 dòng thay đổi
    assert so_dong_da_sua == 1
    # Bản ghi sai CCCD phải rời khỏi tab Chắc chắn
    assert ban_ghi_sua not in ket_qua_moi["chac_chan"]
    # Và chuyển sang nhóm Cần xem lại do lỗi dữ liệu
    assert ban_ghi_sua in ket_qua_moi["can_xem_lai"]
    # Giá trị mới được lưu đúng trên bản ghi
    assert ban_ghi_sua.so_cccd == "00109000001"
    # Đánh dấu dữ liệu nhập tay và chưa được xác nhận
    assert ban_ghi_sua.nhap_tay is True
    assert ban_ghi_sua.da_xac_nhan is False
    # Có lý do L06 (sai CCCD) và L12 (dữ liệu nhập tay chưa xác nhận)
    ma_ly_do = {ly_do["ma"] for ly_do in ban_ghi_sua.ly_do}
    assert "L06" in ma_ly_do
    assert "L12" in ma_ly_do
    # Bản ghi còn lại vẫn nguyên trong nhóm Chắc chắn
    assert ban_ghi_giu in ket_qua_moi["chac_chan"]
    assert ban_ghi_giu not in ket_qua_moi["can_xem_lai"]
    # Dữ liệu và trạng thái của bản ghi còn lại không bị thay đổi
    assert ban_ghi_giu.ho_ten == "Trần Văn Bình"
    assert ban_ghi_giu.so_cccd == "001090000002"
    assert ban_ghi_giu.nhap_tay is False
    assert ban_ghi_giu.ly_do == []
    # Bảng mới của tab Chắc chắn chỉ còn bản ghi đối chứng, giữ đúng mã cũ
    bang_moi = _tao_bang_chac_chan(ket_qua_moi["chac_chan"], bang_ma)
    assert list(bang_moi[COT_MA_BAN_GHI]) == [bang_ma[id(ban_ghi_giu)]]


# G8.10: sửa họ tên hợp lệ thì chuyển sang Cần xem lại với lý do L12
def test_g8_10_sua_ho_ten_hop_le_chuyen_can_xem_lai_voi_L12():
    """Kiểm tra dữ liệu sửa tay hợp lệ vẫn chờ xác nhận nên sang Cần xem lại."""
    # Bản ghi mục tiêu cần sửa họ tên
    ban_ghi_sua = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "001090000001")
    # Bản ghi đối chứng giữ nguyên
    ban_ghi_giu = _tao_ban_ghi_chac_chan_mau(
        "anh_hai.jpg", "001090000002", "Trần Văn Bình"
    )
    # Kết quả ban đầu có 2 bản ghi Chắc chắn
    ket_qua = {
        "chac_chan": [ban_ghi_sua, ban_ghi_giu],
        "can_xem_lai": [],
        "chua_ro": [],
    }
    # Cấp mã định danh cho 2 bản ghi
    bang_ma = _dam_bao_ma_ban_ghi(ket_qua)
    # Tạo bảng sửa từ nhóm Chắc chắn
    bang = _tao_bang_chac_chan(ket_qua["chac_chan"], bang_ma)
    # Tìm dòng của bản ghi mục tiêu theo mã định danh
    dieu_kien = bang[COT_MA_BAN_GHI] == bang_ma[id(ban_ghi_sua)]
    # Sửa họ tên thành một họ tên tiếng Việt hợp lệ khác
    bang.loc[dieu_kien, "Họ và tên"] = "Nguyễn Văn Bình"
    # Lưu bảng và chạy lại kiểm tra, phân loại
    ket_qua_moi, so_dong_da_sua = _ap_dung_sua_bang_chac_chan(
        ket_qua, bang, bang_ma
    )
    # Đúng 1 dòng thay đổi
    assert so_dong_da_sua == 1
    # Họ tên mới được cập nhật vào bản ghi
    assert ban_ghi_sua.ho_ten == "Nguyễn Văn Bình"
    # Dữ liệu nhập tay chưa xác nhận nên bản ghi rời Chắc chắn
    assert ban_ghi_sua not in ket_qua_moi["chac_chan"]
    # Và nằm trong nhóm Cần xem lại
    assert ban_ghi_sua in ket_qua_moi["can_xem_lai"]
    # Có lý do L12, không có L11 hay L06
    ma_ly_do = {ly_do["ma"] for ly_do in ban_ghi_sua.ly_do}
    assert "L12" in ma_ly_do
    assert "L11" not in ma_ly_do
    assert "L06" not in ma_ly_do
    # Đánh dấu nhập tay và chưa xác nhận đúng quy tắc
    assert ban_ghi_sua.nhap_tay is True
    assert ban_ghi_sua.da_xac_nhan is False
    # Bản ghi không sửa vẫn nằm yên ở nhóm Chắc chắn
    assert ban_ghi_giu in ket_qua_moi["chac_chan"]
    assert ban_ghi_giu.nhap_tay is False
    assert ban_ghi_giu.ly_do == []


# G8.10: bảng bị đảo thứ tự dòng vẫn ghép đúng bản ghi theo mã định danh
def test_g8_10_bang_dao_thu_tu_dong_van_ghi_dung_ban_ghi():
    """Kiểm tra việc ghép dòng dựa trên mã định danh, không dựa thứ tự dòng."""
    # Hai bản ghi Chắc chắn hợp lệ khác nhau
    ban_ghi_mot = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "001090000001")
    # Bản ghi thứ hai có họ tên và số CCCD khác
    ban_ghi_hai = _tao_ban_ghi_chac_chan_mau(
        "anh_hai.jpg", "001090000002", "Trần Văn Bình"
    )
    # Kết quả ban đầu có 2 bản ghi Chắc chắn
    ket_qua = {
        "chac_chan": [ban_ghi_mot, ban_ghi_hai],
        "can_xem_lai": [],
        "chua_ro": [],
    }
    # Cấp mã định danh duy nhất cho từng bản ghi
    bang_ma = _dam_bao_ma_ban_ghi(ket_qua)
    # Tạo bảng hiển thị ban đầu
    bang = _tao_bang_chac_chan(ket_qua["chac_chan"], bang_ma)
    # Đảo ngược thứ tự dòng để mô phỏng người dùng sắp xếp lại bảng
    bang_dao = bang.iloc[::-1].reset_index(drop=True)
    # Dòng của bản ghi thứ hai giờ nằm trước, dòng bản ghi thứ nhất nằm sau
    assert bang_dao.iloc[0][COT_MA_BAN_GHI] == bang_ma[id(ban_ghi_hai)]
    assert bang_dao.iloc[1][COT_MA_BAN_GHI] == bang_ma[id(ban_ghi_mot)]
    # Sửa họ tên của bản ghi thứ nhất (đang ở dòng thứ hai sau khi đảo)
    dieu_kien_mot = bang_dao[COT_MA_BAN_GHI] == bang_ma[id(ban_ghi_mot)]
    bang_dao.loc[dieu_kien_mot, "Họ và tên"] = "Nguyễn Văn Anh"
    # Sửa số CCCD của bản ghi thứ hai thành 11 chữ số (đang ở dòng đầu)
    dieu_kien_hai = bang_dao[COT_MA_BAN_GHI] == bang_ma[id(ban_ghi_hai)]
    bang_dao.loc[dieu_kien_hai, "Số CCCD"] = "00109000002"
    # Lưu bảng đã đảo thứ tự và chạy lại kiểm tra, phân loại
    ket_qua_moi, so_dong_da_sua = _ap_dung_sua_bang_chac_chan(
        ket_qua, bang_dao, bang_ma
    )
    # Cả 2 bản ghi đều được ghi nhận là có thay đổi
    assert so_dong_da_sua == 2
    # Bản ghi thứ nhất nhận đúng họ tên mới, không bị ghi nhầm số CCCD
    assert ban_ghi_mot.ho_ten == "Nguyễn Văn Anh"
    assert ban_ghi_mot.so_cccd == "001090000001"
    # Bản ghi thứ hai nhận đúng số CCCD mới, không bị ghi nhầm họ tên
    assert ban_ghi_hai.so_cccd == "00109000002"
    assert ban_ghi_hai.ho_ten == "Trần Văn Bình"
    # Bản ghi thứ nhất chỉ có lý do L12, không có L06
    ma_ly_do_mot = {ly_do["ma"] for ly_do in ban_ghi_mot.ly_do}
    assert "L12" in ma_ly_do_mot
    assert "L06" not in ma_ly_do_mot
    # Bản ghi thứ hai có cả L06 và L12
    ma_ly_do_hai = {ly_do["ma"] for ly_do in ban_ghi_hai.ly_do}
    assert "L06" in ma_ly_do_hai
    assert "L12" in ma_ly_do_hai
    # Cả 2 đều rời nhóm Chắc chắn vì dữ liệu nhập tay chưa xác nhận
    assert ket_qua_moi["chac_chan"] == []
    assert len(ket_qua_moi["can_xem_lai"]) == 2
    # Mã định danh của từng bản ghi không đổi sau khi đổi nhóm
    assert bang_ma[id(ban_ghi_mot)] == "BG-0001"
    assert bang_ma[id(ban_ghi_hai)] == "BG-0002"


# G8.10: không sửa ô nào thì không thay đổi; xóa trắng trường thành None
def test_g8_10_khong_sua_gi_va_o_trong_thanh_none():
    """Kiểm tra bảng không đổi không chạy lại, còn ô trống lưu thành None."""
    # Bản ghi Chắc chắn mẫu
    ban_ghi = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "001090000001")
    # Kết quả ban đầu chỉ có 1 bản ghi Chắc chắn
    ket_qua = {"chac_chan": [ban_ghi], "can_xem_lai": [], "chua_ro": []}
    # Cấp mã định danh cho bản ghi
    bang_ma = _dam_bao_ma_ban_ghi(ket_qua)
    # Tạo bảng sửa từ bản ghi
    bang = _tao_bang_chac_chan(ket_qua["chac_chan"], bang_ma)
    # Lưu khi chưa sửa gì
    ket_qua_khong_doi, so_dong_khong_doi = _ap_dung_sua_bang_chac_chan(
        ket_qua, bang, bang_ma
    )
    # Không có dòng nào thay đổi và kết quả giữ nguyên
    assert so_dong_khong_doi == 0
    assert ket_qua_khong_doi is ket_qua
    assert ban_ghi.nhap_tay is False
    # Xóa trắng trường Quê quán (chỉ còn khoảng trắng)
    bang.loc[0, "Quê quán"] = "   "
    # Lưu bảng sau khi xóa trắng
    ket_qua_moi, so_dong_da_sua = _ap_dung_sua_bang_chac_chan(
        ket_qua, bang, bang_ma
    )
    # Đúng 1 dòng thay đổi
    assert so_dong_da_sua == 1
    # Ô toàn khoảng trắng được lưu thành None
    assert ban_ghi.que_quan is None
    # Bản ghi rời Chắc chắn vì dữ liệu nhập tay chưa xác nhận
    assert ban_ghi not in ket_qua_moi["chac_chan"]
    assert ban_ghi in ket_qua_moi["can_xem_lai"]


# G8.10: giao diện tab Chắc chắn có bảng sửa và nút lưu
def test_g8_10_tab_chac_chan_co_bang_sua_va_nut_luu(mo_app, monkeypatch):
    """Kiểm tra AppTest thấy bảng sửa tiếng Việt, cột khóa và nút Lưu thay đổi."""

    # Pipeline giả trả về 1 bản ghi hợp lệ ở nhóm Chắc chắn
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy danh sách đường dẫn ảnh tạm
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi giả hợp lệ với đầy đủ trường dữ liệu
        ban_ghi = _tao_ban_ghi_chac_chan_mau(
            ten_file=Path(ds_duong_dan[0]).name,
            so_cccd="001090000001",
            ho_ten="Nguyễn Văn An",
        )
        # Trả về đúng 3 nhóm, chỉ có 1 bản ghi Chắc chắn
        return {"chac_chan": [ban_ghi], "can_xem_lai": [], "chua_ro": []}

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và tải lên 1 ảnh giả hợp lệ
    at = mo_app()
    at.file_uploader[0].set_value(
        [("anh_mot.jpg", b"noi-dung-anh", "image/jpeg")]
    )
    at.run(timeout=30)
    # Bấm nút bắt đầu trích xuất rồi chạy lại giao diện
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # Tab Chắc chắn có đúng 1 bảng dữ liệu (st.data_editor)
    assert len(at.dataframe) == 1
    # Lấy phần tử bảng đầu tiên để kiểm tra cấu hình
    bang = at.dataframe[0]
    # Bảng phải ở chế độ sửa cố định số dòng (FIXED = 1)
    assert bang.proto.editing_mode == 1
    # Đọc dữ liệu bảng và kiểm tra đủ cột tiếng Việt có dấu
    du_lieu = bang.value
    assert list(du_lieu.columns) == [
        COT_MA_BAN_GHI,
        COT_TEN_FILE,
        *COT_DU_LIEU_BANG.values(),
    ]
    # Bản ghi phải có mã định danh duy nhất dạng BG-0001
    assert du_lieu.iloc[0][COT_MA_BAN_GHI] == "BG-0001"
    # G11.02: mặc định bảng che số CCCD, chỉ hiện 4 số cuối
    assert du_lieu.iloc[0]["Số CCCD"] == "********0001"
    assert du_lieu.iloc[0]["Họ và tên"] == "Nguyễn Văn An"
    # Cột tên file hiển thị tên file gốc thân thiện với người dùng
    assert du_lieu.iloc[0][COT_TEN_FILE] == "anh_mot.jpg"
    # G11.02: có đúng một tùy chọn che số CCCD và đang bật mặc định
    assert len(at.toggle) == 1
    assert at.toggle[0].value is True
    # Đọc cấu hình cột đã serialize để kiểm tra cột bị khóa
    cau_hinh_cot = json.loads(bang.proto.columns)
    # Cột mã bản ghi phải bị khóa không cho sửa
    assert cau_hinh_cot[COT_MA_BAN_GHI].get("disabled") is True
    # Cột tên file phải bị khóa không cho sửa
    assert cau_hinh_cot[COT_TEN_FILE].get("disabled") is True
    # G11.02: khi che thì cột Số CCCD cũng bị khóa để không ghi đè chuỗi đã che
    assert cau_hinh_cot[COT_DU_LIEU_BANG["so_cccd"]].get("disabled") is True
    # Các cột dữ liệu còn lại phải cho phép sửa
    for ten_cot in COT_DU_LIEU_BANG.values():
        # Bỏ qua cột Số CCCD đã kiểm tra ở trên
        if ten_cot == COT_DU_LIEU_BANG["so_cccd"]:
            continue
        # Không đặt disabled cho cột dữ liệu còn lại
        assert cau_hinh_cot[ten_cot].get("disabled") is not True
    # Tìm nút Lưu thay đổi nằm trong tab Chắc chắn
    ds_nut_luu = [
        nut for nut in at.tabs[2].button if nut.label == "Lưu thay đổi"
    ]
    # Phải có đúng 1 nút lưu
    assert len(ds_nut_luu) == 1
    # Bấm lưu khi chưa sửa ô nào thì báo không có thay đổi, không lỗi
    ds_nut_luu[0].click()
    at.run(timeout=30)
    # Giao diện không phát sinh ngoại lệ
    assert not at.exception
    # Có thông báo không có thay đổi để lưu
    assert _co_thong_bao(at, "Không có thay đổi nào để lưu.")
    # Kết quả vẫn giữ nguyên bản ghi ở nhóm Chắc chắn
    assert len(at.session_state["ket_qua"]["chac_chan"]) == 1


# G8.13: hàm thuần chuyển đúng bản ghi theo mã, giữ nguyên bản ghi khác và mã cũ
def test_g8_13_chuyen_nhom_trong_ket_qua_giu_nguyen_ban_ghi_khac():
    """Kiểm tra chuyển nhóm thuần cập nhật trạng thái, mã và thứ tự bản ghi khác."""
    # Ba bản ghi giả đại diện cho 3 nhóm khác nhau
    ban_ghi_a = _tao_ban_ghi_chac_chan_mau("a.jpg", "001090000001")
    # Bản ghi B đang cần xem lại
    ban_ghi_b = BanGhi(ten_file="b.jpg", trang_thai="can_xem_lai")
    # Bản ghi C đang chưa rõ
    ban_ghi_c = BanGhi(ten_file="c.jpg", trang_thai="chua_ro")
    # Kết quả ban đầu gồm đủ 3 nhóm
    ket_qua = {
        "chac_chan": [ban_ghi_a],
        "can_xem_lai": [ban_ghi_b],
        "chua_ro": [ban_ghi_c],
    }
    # Cấp mã định danh cho từng bản ghi
    bang_ma = _dam_bao_ma_ban_ghi(ket_qua)
    # Ghi lại mã của bản ghi B trước khi chuyển
    ma_b = bang_ma[id(ban_ghi_b)]
    # Chuyển B từ Cần xem lại sang Chắc chắn
    ket_qua_moi, da_chuyen = _chuyen_nhom_trong_ket_qua(
        ket_qua, ma_b, bang_ma, "chac_chan"
    )
    # Phải báo đã chuyển thành công
    assert da_chuyen is True
    # B được thêm vào nhóm Chắc chắn cùng đối tượng gốc, mã vẫn giữ nguyên
    assert ket_qua_moi["chac_chan"] == [ban_ghi_a, ban_ghi_b]
    assert ket_qua_moi["chac_chan"][1] is ban_ghi_b
    assert bang_ma[id(ban_ghi_b)] == ma_b
    # Nhóm cũ không còn B, bản ghi C vẫn yên ở Chưa rõ
    assert ket_qua_moi["can_xem_lai"] == []
    assert ket_qua_moi["chua_ro"] == [ban_ghi_c]
    # Trạng thái trên bản ghi B được cập nhật theo nhóm mới
    assert ban_ghi_b.trang_thai == "chac_chan"
    # Kết quả cũ vẫn giữ nguyên do hàm tạo danh sách mới
    assert ket_qua["can_xem_lai"] == [ban_ghi_b]
    # Mã lạ hoặc nhóm không hợp lệ không làm thay đổi gì
    ket_qua_khong_doi, da_chuyen_sai = _chuyen_nhom_trong_ket_qua(
        ket_qua, "BG-9999", bang_ma, "chac_chan"
    )
    assert da_chuyen_sai is False
    assert ket_qua_khong_doi is ket_qua
    # Nhóm đích sai cũng bị từ chối an toàn
    ket_qua_sai_nhom, da_chuyen_sai_nhom = _chuyen_nhom_trong_ket_qua(
        ket_qua, ma_b, bang_ma, "nhom_la"
    )
    assert da_chuyen_sai_nhom is False
    assert ket_qua_sai_nhom is ket_qua


# G8.13: chuyen_nhom cập nhật session_state và gọi st.rerun
def test_g8_13_chuyen_nhom_cap_nhat_session_state_va_goi_rerun(monkeypatch):
    """Kiểm tra wrapper ghi kết quả vào session_state trước khi gọi st.rerun."""
    # Hai bản ghi ở hai nhóm khác nhau
    ban_ghi_a = _tao_ban_ghi_chac_chan_mau("a.jpg", "001090000001")
    # Bản ghi B cần chuyển sang Chắc chắn
    ban_ghi_b = BanGhi(
        ten_file="b.jpg",
        so_cccd="001090000002",
        ho_ten="Trần Văn Bình",
        ngay_sinh="15/03/1990",
        nguon="qr",
        trang_thai="can_xem_lai",
        ly_do=[tao_ly_do("L12", None, "Dữ liệu nhập tay, cần xác nhận")],
    )
    # Kết quả giả lập trong phiên làm việc
    ket_qua = {
        "chac_chan": [ban_ghi_a],
        "can_xem_lai": [ban_ghi_b],
        "chua_ro": [],
    }
    # Cấp mã bản ghi
    bang_ma = _dam_bao_ma_ban_ghi(ket_qua)
    # Lưu mã B để gọi hàm chuyển nhóm
    ma_b = bang_ma[id(ban_ghi_b)]
    # Đếm số lần st.rerun được gọi
    cac_lan_rerun = []

    # Hàm rerun giả ghi lại lần gọi thay vì dừng chương trình
    def rerun_gia():
        # Ghi nhận đã gọi rerun
        cac_lan_rerun.append(True)

    # Tạo đối tượng st giả có session_state và rerun
    st_gia = SimpleNamespace(
        session_state={
            KHOA_KET_QUA: ket_qua,
            KHOA_MA_BAN_GHI: bang_ma,
            KHOA_PHIEN_BAN_BANG: 0,
        },
        rerun=rerun_gia,
    )
    # Gắn st giả vào module app.app để wrapper dùng
    monkeypatch.setattr(app_module, "st", st_gia)
    # Gọi hàm chuyển nhóm B sang Chắc chắn
    ket_qua_tra_ve = chuyen_nhom(ma_b, "chac_chan")
    # Trả về True, gọi rerun đúng một lần
    assert ket_qua_tra_ve is True
    assert cac_lan_rerun == [True]
    # Session_state đã được cập nhật trước khi rerun
    ket_qua_sau = st_gia.session_state[KHOA_KET_QUA]
    assert ket_qua_sau["chac_chan"] == [ban_ghi_a, ban_ghi_b]
    assert ket_qua_sau["can_xem_lai"] == []
    # Phiên bản bảng được tăng để bảng Chắc chắn làm mới
    assert st_gia.session_state[KHOA_PHIEN_BAN_BANG] == 1
    # Mã bản ghi không bị mất sau khi chuyển nhóm
    assert st_gia.session_state[KHOA_MA_BAN_GHI][id(ban_ghi_b)] == ma_b


# G8.13: kết quả sau khi chuyển nhóm làm thẻ thống kê và nhãn tab đổi số lượng
def test_g8_13_the_va_tab_cap_nhat_so_luong_sau_khi_chuyen_nhom(mo_app, monkeypatch):
    """Kiểm tra giao diện đọc session_state mới nên thẻ/tab đổi ngay sau rerun."""

    # Pipeline giả trả về 1 bản ghi Cần xem lại và 1 bản ghi Chưa rõ
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy danh sách đường dẫn ảnh tạm
        ds_duong_dan = list(danh_sach_duong_dan)
        # Bản ghi cần xem lại
        ban_ghi_xem_lai = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name,
            trang_thai="can_xem_lai",
            ly_do=[tao_ly_do("L12", None, "Dữ liệu nhập tay, cần xác nhận")],
        )
        # Bản ghi chưa rõ
        ban_ghi_chua_ro = BanGhi(
            ten_file=Path(ds_duong_dan[1]).name,
            trang_thai="chua_ro",
            ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
        )
        # Trả về đúng 3 nhóm
        return {
            "chac_chan": [],
            "can_xem_lai": [ban_ghi_xem_lai],
            "chua_ro": [ban_ghi_chua_ro],
        }

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và tải 2 ảnh giả
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("xem_lai.jpg", b"noi-dung-xem-lai", "image/jpeg"),
            ("chua_ro.jpg", b"noi-dung-chua-ro", "image/jpeg"),
        ]
    )
    at.run(timeout=30)
    # Bấm nút trích xuất
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # Ban đầu thẻ và tab hiển thị 0, 1, 1
    assert [str(the.value) for the in at.metric] == ["0", "1", "1"]
    assert [tab.label for tab in at.tabs] == [
        "Tải ảnh/PDF",
        "Chụp ảnh",
        "Chắc chắn (0)",
        "Cần xem lại (1)",
        "Chưa rõ (1)",
    ]
    # Lấy kết quả và bảng mã đang lưu trong phiên
    ket_qua = at.session_state["ket_qua"]
    bang_ma = at.session_state["ma_ban_ghi"]
    # Tìm mã bản ghi Chưa rõ để chuyển sang Cần xem lại
    ban_ghi_chua_ro = ket_qua["chua_ro"][0]
    ma_chua_ro = bang_ma[id(ban_ghi_chua_ro)]
    # Gọi hàm thuần giống thao tác chuyển nhóm
    ket_qua_moi, da_chuyen = _chuyen_nhom_trong_ket_qua(
        ket_qua, ma_chua_ro, bang_ma, "can_xem_lai"
    )
    assert da_chuyen is True
    # Ghi kết quả mới vào session_state rồi chạy lại giao diện
    at.session_state["ket_qua"] = ket_qua_moi
    at.run(timeout=30)
    assert not at.exception
    # Thẻ và tab phải cập nhật thành 0, 2, 0
    assert [str(the.value) for the in at.metric] == ["0", "2", "0"]
    assert [tab.label for tab in at.tabs] == [
        "Tải ảnh/PDF",
        "Chụp ảnh",
        "Chắc chắn (0)",
        "Cần xem lại (2)",
        "Chưa rõ (0)",
    ]


# G8.11: xác nhận đúng khi chỉ còn lý do mềm thì xóa lý do và lên Chắc chắn
def test_g8_11_xac_nhan_dung_chi_co_ly_do_mem_len_chac_chan():
    """Kiểm tra bản ghi chỉ còn lý do mềm được xác nhận và chuyển sang Chắc chắn."""
    # Bản ghi Cần xem lại có dữ liệu hợp lệ nhưng dữ liệu nhập tay chưa xác nhận
    ban_ghi = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "001090000001")
    # Nguồn OCR có độ tin cậy đủ cao để không sinh thêm L05
    ban_ghi.nguon = "ocr"
    # Độ tin cậy chung và theo trường đều đạt ngưỡng
    ban_ghi.do_tin_cay = 0.9
    # Đánh dấu dữ liệu do người dùng nhập tay
    ban_ghi.nhap_tay = True
    # Chưa được xác nhận nên có lý do mềm L12
    ban_ghi.da_xac_nhan = False
    # Đang nằm ở nhóm Cần xem lại
    ban_ghi.trang_thai = "can_xem_lai"
    # Danh sách lý do ban đầu chỉ có L12
    ban_ghi.ly_do = [tao_ly_do("L12", None, "Dữ liệu nhập tay, cần xác nhận")]
    # Bản ghi đối chứng ở nhóm Chắc chắn, không được đụng tới
    ban_ghi_giu = _tao_ban_ghi_chac_chan_mau(
        "anh_hai.jpg", "001090000002", "Trần Văn Bình"
    )
    # Kết quả ban đầu gồm hai bản ghi ở hai nhóm
    ket_qua = {
        "chac_chan": [ban_ghi_giu],
        "can_xem_lai": [ban_ghi],
        "chua_ro": [],
    }
    # Chạy xác nhận đúng theo đúng quy tắc mục 8
    ket_qua_moi, da_xac_nhan = _xac_nhan_dung_trong_ket_qua(ket_qua, ban_ghi)
    # Xác nhận thành công
    assert da_xac_nhan is True
    # Bản ghi chuyển sang nhóm Chắc chắn
    assert ban_ghi in ket_qua_moi["chac_chan"]
    # Không còn nằm ở nhóm Cần xem lại
    assert ban_ghi not in ket_qua_moi["can_xem_lai"]
    # Được đánh dấu đúng người dùng đã xác nhận
    assert ban_ghi.da_xac_nhan is True
    # Mọi lý do mềm bị xóa để đủ điều kiện lên Chắc chắn
    assert ban_ghi.ly_do == []
    # Trạng thái trên bản ghi cũng được cập nhật
    assert ban_ghi.trang_thai == "chac_chan"
    # Bản ghi đối chứng vẫn yên ở nhóm Chắc chắn
    assert ban_ghi_giu in ket_qua_moi["chac_chan"]
    # Không bị gắn thêm lý do nào
    assert ban_ghi_giu.ly_do == []


# G8.11: còn lý do cứng thì Xác nhận đúng giữ nguyên nhóm và lý do
def test_g8_11_xac_nhan_dung_con_ly_do_cung_giu_nhom():
    """Kiểm tra còn L06 thì không cho xác nhận lên Chắc chắn."""
    # Bản ghi có số CCCD chỉ 11 chữ số nên sinh lý do cứng L06
    ban_ghi = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "00109000001")
    # Đặt bản ghi vào nhóm Cần xem lại
    ban_ghi.trang_thai = "can_xem_lai"
    # Gắn sẵn lý do L06 để mô phỏng kết quả pipeline
    ban_ghi.ly_do = [tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số")]
    # Kết quả ban đầu chỉ có đúng bản ghi này
    ket_qua = {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}
    # Thử xác nhận đúng khi vẫn còn lỗi cứng
    ket_qua_moi, da_xac_nhan = _xac_nhan_dung_trong_ket_qua(ket_qua, ban_ghi)
    # Không được xác nhận thành công
    assert da_xac_nhan is False
    # Bản ghi vẫn ở nhóm Cần xem lại
    assert ban_ghi in ket_qua_moi["can_xem_lai"]
    # Không được lên nhóm Chắc chắn
    assert ban_ghi not in ket_qua_moi["chac_chan"]
    # Không đặt cờ đã xác nhận
    assert ban_ghi.da_xac_nhan is False
    # Lý do cứng L06 vẫn còn để người dùng sửa tiếp
    assert {ly_do["ma"] for ly_do in ban_ghi.ly_do} == {"L06"}


# G8.11: Xác nhận đúng áp dụng dữ liệu đang sửa trên form trước khi kiểm tra
def test_g8_11_xac_nhan_dung_ap_dung_sua_tren_form():
    """Kiểm tra sửa số CCCD trên form rồi Xác nhận đúng thì hết lỗi cứng."""
    # Bản ghi ban đầu sai số CCCD 11 chữ số
    ban_ghi = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "00109000001")
    # Đặt bản ghi vào nhóm Cần xem lại
    ban_ghi.trang_thai = "can_xem_lai"
    # Gắn lý do cứng L06 ban đầu
    ban_ghi.ly_do = [tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số")]
    # Kết quả ban đầu
    ket_qua = {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}
    # Người dùng sửa số CCCD thành 12 chữ số rồi bấm Xác nhận đúng
    ket_qua_moi, da_xac_nhan = _xac_nhan_dung_trong_ket_qua(
        ket_qua,
        ban_ghi,
        gia_tri_form={"so_cccd": "001090000001"},
    )
    # Đã hết lý do cứng nên xác nhận thành công
    assert da_xac_nhan is True
    # Số CCCD mới được ghi vào bản ghi
    assert ban_ghi.so_cccd == "001090000001"
    # Có chỉnh sửa tay nên đánh dấu nhập tay
    assert ban_ghi.nhap_tay is True
    # Được đánh dấu đã xác nhận và xóa lý do mềm L12 vừa sinh
    assert ban_ghi.da_xac_nhan is True
    # Không còn lý do nào
    assert ban_ghi.ly_do == []
    # Bản ghi lên đúng nhóm Chắc chắn
    assert ban_ghi in ket_qua_moi["chac_chan"]


# G8.11: Lưu thay đổi trên form không có thay đổi thì trả nguyên kết quả cũ
def test_g8_11_ap_dung_form_can_xem_lai_khong_doi_va_co_doi():
    """Kiểm tra hàm thuần lưu form chỉ kiểm tra lại khi thật sự có thay đổi."""
    # Bản ghi Cần xem lại do dữ liệu nhập tay chưa xác nhận
    ban_ghi = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "001090000002")
    # Nguồn dữ liệu là nhập tay
    ban_ghi.nguon = "tay"
    # Đánh dấu nhập tay và chưa xác nhận
    ban_ghi.nhap_tay = True
    ban_ghi.da_xac_nhan = False
    # Đang ở nhóm Cần xem lại
    ban_ghi.trang_thai = "can_xem_lai"
    # Chỉ có lý do mềm L12
    ban_ghi.ly_do = [tao_ly_do("L12", None, "Dữ liệu nhập tay, cần xác nhận")]
    # Kết quả ban đầu
    ket_qua = {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}
    # Giữ nguyên toàn bộ 8 giá trị hiện có trên form
    gia_tri_cu = {truong: getattr(ban_ghi, truong) for truong in COT_DU_LIEU_BANG}
    # Lưu khi chưa sửa gì phải trả nguyên kết quả cũ
    ket_qua_khong_doi, co_thay_doi = _ap_dung_form_can_xem_lai(
        ket_qua, ban_ghi, gia_tri_cu
    )
    # Báo không có thay đổi và giữ nguyên object kết quả
    assert co_thay_doi is False
    assert ket_qua_khong_doi is ket_qua
    # Sửa họ tên thành một giá trị hợp lệ khác
    gia_tri_moi = dict(gia_tri_cu)
    gia_tri_moi["ho_ten"] = "Nguyễn Văn Bình"
    # Lưu form sau khi sửa
    ket_qua_moi, co_thay_doi_sau = _ap_dung_form_can_xem_lai(
        ket_qua, ban_ghi, gia_tri_moi
    )
    # Có thay đổi nên trả kết quả mới
    assert co_thay_doi_sau is True
    # Họ tên mới được ghi đúng
    assert ban_ghi.ho_ten == "Nguyễn Văn Bình"
    # Dữ liệu sửa tay vẫn chờ xác nhận nên ở Cần xem lại
    assert ban_ghi in ket_qua_moi["can_xem_lai"]
    assert ban_ghi not in ket_qua_moi["chac_chan"]
    # Có lý do mềm L12, không có lý do cứng
    assert {ly_do["ma"] for ly_do in ban_ghi.ly_do} == {"L12"}
    # Cờ nhập tay bật, cờ xác nhận tắt
    assert ban_ghi.nhap_tay is True
    assert ban_ghi.da_xac_nhan is False


# G8.11: L10 chỉ gắn bản ghi vừa sửa, không đụng bản ghi đã xác nhận
def test_g8_11_l10_khong_dung_ban_ghi_da_xac_nhan():
    """Kiểm tra bản ghi đã xác nhận giữ nguyên khi bản ghi khác trùng số CCCD."""
    # Bản ghi đã xác nhận ở nhóm Chắc chắn
    ban_ghi_da_xac_nhan = _tao_ban_ghi_chac_chan_mau(
        "da_xac_nhan.jpg", "001090000001"
    )
    # Đặt cờ đã xác nhận và không có lý do
    ban_ghi_da_xac_nhan.da_xac_nhan = True
    ban_ghi_da_xac_nhan.ly_do = []
    # Bản ghi chưa xác nhận ở nhóm Cần xem lại
    ban_ghi_chua = _tao_ban_ghi_chac_chan_mau(
        "chua_xac_nhan.jpg", "001090000002", "Trần Văn Bình"
    )
    # Nguồn nhập tay và chưa xác nhận
    ban_ghi_chua.nguon = "tay"
    ban_ghi_chua.nhap_tay = True
    ban_ghi_chua.da_xac_nhan = False
    # Đang ở nhóm Cần xem lại với lý do L12
    ban_ghi_chua.trang_thai = "can_xem_lai"
    ban_ghi_chua.ly_do = [tao_ly_do("L12", None, "Dữ liệu nhập tay, cần xác nhận")]
    # Kết quả ban đầu
    ket_qua = {
        "chac_chan": [ban_ghi_da_xac_nhan],
        "can_xem_lai": [ban_ghi_chua],
        "chua_ro": [],
    }
    # Người dùng sửa số CCCD của bản ghi chưa xác nhận thành trùng bản đã xác nhận
    ket_qua_moi, co_thay_doi = _ap_dung_form_can_xem_lai(
        ket_qua, ban_ghi_chua, {"so_cccd": "001090000001"}
    )
    # Có thay đổi
    assert co_thay_doi is True
    # Bản ghi vừa sửa nhận L10 và vẫn còn L12
    ma_ly_do_chua = {ly_do["ma"] for ly_do in ban_ghi_chua.ly_do}
    assert "L10" in ma_ly_do_chua
    assert "L12" in ma_ly_do_chua
    # Thông báo L10 nêu tên file của bản ghi trùng
    assert any(
        "da_xac_nhan.jpg" in ly_do["thong_bao"]
        for ly_do in ban_ghi_chua.ly_do
        if ly_do["ma"] == "L10"
    )
    # Bản ghi vừa sửa vẫn ở nhóm Cần xem lại
    assert ban_ghi_chua in ket_qua_moi["can_xem_lai"]
    # Bản ghi đã xác nhận không bị gắn L10 và vẫn ở Chắc chắn
    assert ban_ghi_da_xac_nhan in ket_qua_moi["chac_chan"]
    assert ban_ghi_da_xac_nhan.ly_do == []
    # Số CCCD của bản ghi đã xác nhận không bị đổi
    assert ban_ghi_da_xac_nhan.so_cccd == "001090000001"
    # Sửa bản ghi chưa xác nhận trở lại số riêng thì L10 bị gỡ
    ket_qua_sau, co_thay_doi_sau = _ap_dung_form_can_xem_lai(
        ket_qua_moi, ban_ghi_chua, {"so_cccd": "001090000002"}
    )
    # Có thay đổi lần hai
    assert co_thay_doi_sau is True
    # L10 không còn nhưng L12 vẫn còn do dữ liệu sửa tay chưa xác nhận
    ma_ly_do_sau = {ly_do["ma"] for ly_do in ban_ghi_chua.ly_do}
    assert "L10" not in ma_ly_do_sau
    assert "L12" in ma_ly_do_sau
    # Bản ghi đã xác nhận vẫn không bị đụng
    assert ban_ghi_da_xac_nhan in ket_qua_sau["chac_chan"]
    assert ban_ghi_da_xac_nhan.ly_do == []


# G8.11: hết trùng thì gỡ L10 và phân loại lại bản ghi chưa xác nhận còn lại
def test_g8_11_l10_go_khoi_ban_ghi_chua_xac_nhan_khi_het_trung():
    """Kiểm tra bản ghi khác cũng được gỡ L10 và xếp lại nhóm khi hết trùng."""
    # Bản ghi thứ nhất chưa xác nhận, đang trùng số CCCD
    ban_ghi_mot = _tao_ban_ghi_chac_chan_mau("anh_mot.jpg", "001090000001")
    # Bản ghi thứ hai cũng chưa xác nhận và trùng số CCCD
    ban_ghi_hai = _tao_ban_ghi_chac_chan_mau(
        "anh_hai.jpg", "001090000001", "Trần Văn Bình"
    )
    # Cả hai đều nguồn QR, chưa xác nhận, chỉ có lý do L10
    for ban_ghi in (ban_ghi_mot, ban_ghi_hai):
        # Đặt trạng thái và lý do đúng nhóm Cần xem lại
        ban_ghi.trang_thai = "can_xem_lai"
        # Đặt cờ chưa xác nhận
        ban_ghi.da_xac_nhan = False
        # Chỉ có lý do L10 do trùng số
        ban_ghi.ly_do = [
            tao_ly_do("L10", "so_cccd", "Trùng số CCCD với ảnh khác trong lô")
        ]
    # Kết quả ban đầu có hai bản ghi trùng số ở nhóm Cần xem lại
    ket_qua = {
        "chac_chan": [],
        "can_xem_lai": [ban_ghi_mot, ban_ghi_hai],
        "chua_ro": [],
    }
    # Sửa số CCCD của bản ghi thứ nhất thành số khác không trùng
    ket_qua_moi, co_thay_doi = _ap_dung_form_can_xem_lai(
        ket_qua, ban_ghi_mot, {"so_cccd": "001090000002"}
    )
    # Có thay đổi
    assert co_thay_doi is True
    # Bản ghi thứ nhất không còn L10 nhưng có L12 do sửa tay
    assert {ly_do["ma"] for ly_do in ban_ghi_mot.ly_do} == {"L12"}
    # Bản ghi thứ hai được gỡ L10
    assert ban_ghi_hai.ly_do == []
    # Bản ghi thứ hai nguồn QR, hết lý do nên lên Chắc chắn
    assert ban_ghi_hai in ket_qua_moi["chac_chan"]
    # Trạng thái trên bản ghi thứ hai cũng đổi theo
    assert ban_ghi_hai.trang_thai == "chac_chan"
    # Bản ghi thứ nhất vẫn chờ xác nhận ở Cần xem lại
    assert ban_ghi_mot in ket_qua_moi["can_xem_lai"]


# G8.11: A và B trùng số CCCD, xác nhận A rồi thao tác trên C thì A vẫn ở Chắc chắn
def test_g8_11_l10_xac_nhan_a_roi_thao_tac_c_khong_doi_a():
    """Kiểm tra A đã xác nhận không bị ảnh hưởng khi sửa dữ liệu bản ghi C khác."""
    # Bản ghi A trùng số CCCD với B, đang chờ xử lý trùng
    ban_ghi_a = _tao_ban_ghi_chac_chan_mau("anh_a.jpg", "001090000001")
    # Bản ghi B cũng đang chờ xử lý trùng với A
    ban_ghi_b = _tao_ban_ghi_chac_chan_mau(
        "anh_b.jpg", "001090000001", "Trần Văn Bình"
    )
    # Đặt A và B vào nhóm Cần xem lại với đúng lý do L10 tham chiếu nhau
    for ban_ghi, ten_file_khac in (
        (ban_ghi_a, ban_ghi_b.ten_file),
        (ban_ghi_b, ban_ghi_a.ten_file),
    ):
        # Bản ghi đang chờ người dùng xác nhận
        ban_ghi.trang_thai = "can_xem_lai"
        # Chưa xác nhận
        ban_ghi.da_xac_nhan = False
        # Chỉ có lý do L10 do trùng số CCCD
        ban_ghi.ly_do = [
            tao_ly_do("L10", "so_cccd", f"Trùng số CCCD với ảnh {ten_file_khac}")
        ]
    # Bản ghi C độc lập, không trùng số CCCD với ai
    ban_ghi_c = _tao_ban_ghi_chac_chan_mau(
        "anh_c.jpg", "001090000003", "Lê Văn Cường"
    )
    # Kết quả ban đầu: C ở Chắc chắn, A và B ở Cần xem lại
    ket_qua = {
        "chac_chan": [ban_ghi_c],
        "can_xem_lai": [ban_ghi_a, ban_ghi_b],
        "chua_ro": [],
    }
    # Xác nhận đúng cho A
    ket_qua_sau_a, da_xac_nhan = _xac_nhan_dung_trong_ket_qua(ket_qua, ban_ghi_a)
    # A đã được xác nhận thành công
    assert da_xac_nhan is True
    # A lên nhóm Chắc chắn
    assert ban_ghi_a in ket_qua_sau_a["chac_chan"]
    # A không còn lý do L10
    assert ban_ghi_a.ly_do == []
    # B vẫn chờ ở Cần xem lại với L10 vì trùng A
    assert ban_ghi_b in ket_qua_sau_a["can_xem_lai"]
    # B vẫn có lý do L10
    assert [ly_do["ma"] for ly_do in ban_ghi_b.ly_do] == ["L10"]
    # Cấp mã bản ghi cho cả 3 để dựng bảng Chắc chắn
    bang_ma = _dam_bao_ma_ban_ghi(ket_qua_sau_a)
    # Tạo bảng sửa nhanh của nhóm Chắc chắn gồm C và A
    bang = _tao_bang_chac_chan(ket_qua_sau_a["chac_chan"], bang_ma)
    # Tìm đúng dòng của bản ghi C theo mã bản ghi
    dieu_kien_c = bang[COT_MA_BAN_GHI] == bang_ma[id(ban_ghi_c)]
    # Sửa họ tên hợp lệ của C trên bảng
    bang.loc[dieu_kien_c, COT_DU_LIEU_BANG["ho_ten"]] = "Lê Văn Cường Mới"
    # Lưu bảng Chắc chắn để kiểm tra lại C
    ket_qua_sau_c, so_dong_da_sua = _ap_dung_sua_bang_chac_chan(
        ket_qua_sau_a, bang, bang_ma
    )
    # Chỉ đúng dòng C thay đổi
    assert so_dong_da_sua == 1
    # C đã đổi dữ liệu đúng giá trị mới
    assert ban_ghi_c.ho_ten == "Lê Văn Cường Mới"
    # C chuyển khỏi nhóm Chắc chắn
    assert ban_ghi_c not in ket_qua_sau_c["chac_chan"]
    # C sang nhóm Cần xem lại
    assert ban_ghi_c in ket_qua_sau_c["can_xem_lai"]
    # A vẫn ở nhóm Chắc chắn sau thao tác trên C
    assert ban_ghi_a in ket_qua_sau_c["chac_chan"]
    # A không bị chuyển lại Cần xem lại
    assert ban_ghi_a not in ket_qua_sau_c["can_xem_lai"]
    # A vẫn giữ cờ đã xác nhận
    assert ban_ghi_a.da_xac_nhan is True
    # A không bị gắn lại L10
    assert ban_ghi_a.ly_do == []
    # Số CCCD của A không bị đổi
    assert ban_ghi_a.so_cccd == "001090000001"
    # B vẫn ở Cần xem lại và vẫn mang L10
    assert ban_ghi_b in ket_qua_sau_c["can_xem_lai"]
    assert [ly_do["ma"] for ly_do in ban_ghi_b.ly_do] == ["L10"]


# G8.11: sửa số CCCD của B thì L10 được gỡ và A đã xác nhận giữ nguyên
def test_g8_11_l10_sua_so_cccd_b_go_l10_giu_nguyen_a_da_xac_nhan():
    """Kiểm tra sửa số CCCD của B gỡ L10 khỏi B mà không đụng A đã xác nhận."""
    # Bản ghi A trùng số CCCD với B
    ban_ghi_a = _tao_ban_ghi_chac_chan_mau("anh_a.jpg", "001090000001")
    # Bản ghi B trùng số CCCD với A
    ban_ghi_b = _tao_ban_ghi_chac_chan_mau(
        "anh_b.jpg", "001090000001", "Trần Văn Bình"
    )
    # Gắn L10 ban đầu cho A và B đúng theo tên file của nhau
    for ban_ghi, ten_file_khac in (
        (ban_ghi_a, ban_ghi_b.ten_file),
        (ban_ghi_b, ban_ghi_a.ten_file),
    ):
        # Cả hai đang ở nhóm Cần xem lại
        ban_ghi.trang_thai = "can_xem_lai"
        # Chưa xác nhận
        ban_ghi.da_xac_nhan = False
        # Chỉ có lý do trùng số CCCD
        ban_ghi.ly_do = [
            tao_ly_do("L10", "so_cccd", f"Trùng số CCCD với ảnh {ten_file_khac}")
        ]
    # Kết quả ban đầu có A và B ở nhóm Cần xem lại
    ket_qua = {
        "chac_chan": [],
        "can_xem_lai": [ban_ghi_a, ban_ghi_b],
        "chua_ro": [],
    }
    # Xác nhận đúng cho A để A lên Chắc chắn
    ket_qua_sau_a, da_xac_nhan = _xac_nhan_dung_trong_ket_qua(ket_qua, ban_ghi_a)
    # Xác nhận A thành công
    assert da_xac_nhan is True
    # A đã ở Chắc chắn, không còn lý do
    assert ban_ghi_a in ket_qua_sau_a["chac_chan"]
    assert ban_ghi_a.da_xac_nhan is True
    assert ban_ghi_a.ly_do == []
    # B vẫn ở Cần xem lại kèm L10
    assert ban_ghi_b in ket_qua_sau_a["can_xem_lai"]
    assert [ly_do["ma"] for ly_do in ban_ghi_b.ly_do] == ["L10"]
    # Người dùng sửa số CCCD của B thành số mới không trùng ai
    ket_qua_sau_b, co_thay_doi = _ap_dung_form_can_xem_lai(
        ket_qua_sau_a, ban_ghi_b, {"so_cccd": "001090000009"}
    )
    # Có thay đổi dữ liệu
    assert co_thay_doi is True
    # Số CCCD mới được ghi vào B
    assert ban_ghi_b.so_cccd == "001090000009"
    # B không còn lý do L10 vì hết trùng
    assert "L10" not in {ly_do["ma"] for ly_do in ban_ghi_b.ly_do}
    # B chỉ còn L12 do dữ liệu sửa tay chưa xác nhận
    assert {ly_do["ma"] for ly_do in ban_ghi_b.ly_do} == {"L12"}
    # B vẫn ở Cần xem lại, chưa lên Chắc chắn
    assert ban_ghi_b in ket_qua_sau_b["can_xem_lai"]
    assert ban_ghi_b not in ket_qua_sau_b["chac_chan"]
    # A vẫn ở Chắc chắn sau khi B đổi số
    assert ban_ghi_a in ket_qua_sau_b["chac_chan"]
    # A vẫn giữ cờ xác nhận và không bị gắn lý do
    assert ban_ghi_a.da_xac_nhan is True
    assert ban_ghi_a.ly_do == []
    # Số CCCD của A giữ nguyên
    assert ban_ghi_a.so_cccd == "001090000001"


# G8.11: AppTest tab Cần xem lại có ảnh, form 8 trường, tô vàng và nút thao tác
def test_g8_11_tab_can_xem_lai_anh_form_to_vang_va_xac_nhan(mo_app, monkeypatch):
    """Kiểm tra luồng Lưu thay đổi và Xác nhận đúng trên giao diện AppTest."""

    # Pipeline giả trả về một bản ghi Cần xem lại lỗi số CCCD
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm đầu vào
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi hợp lệ rồi cố ý đặt số CCCD 11 chữ số
        ban_ghi = _tao_ban_ghi_chac_chan_mau(
            ten_file=Path(ds_duong_dan[0]).name,
            so_cccd="00109000001",
            ho_ten="Nguyễn Văn An",
        )
        # Đặt vào nhóm Cần xem lại kèm lý do cứng L06
        ban_ghi.trang_thai = "can_xem_lai"
        # Gắn lý do L06 đúng mẫu
        ban_ghi.ly_do = [
            tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số")
        ]
        # Trả về đúng 3 nhóm
        return {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}

    # Gắn pipeline giả để AppTest chạy offline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và tải ảnh PNG tổng hợp hợp lệ
    at = mo_app()
    # Đưa ảnh PNG 1x1 vào ô tải lên
    at.file_uploader[0].set_value([("anh_xem_lai.png", ANH_PNG_1X1, "image/png")])
    # Chạy lại để lưu tạm ảnh
    at.run(timeout=30)
    # Bấm nút bắt đầu trích xuất
    _nut_bat_dau(at).click()
    # Chạy lại để nhận kết quả
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # Lấy tab Cần xem lại
    tab = at.tabs[3]
    # Tab có hiển thị ảnh gốc bên trái
    assert len(tab.image) == 1
    # Form bên phải có đủ số ô nhập theo danh sách trường
    assert len(tab.text_input) == len(COT_DU_LIEU_BANG)
    # Nhãn các ô khớp tên cột tiếng Việt có dấu
    assert [o.label for o in tab.text_input] == list(COT_DU_LIEU_BANG.values())
    # Ô số CCCD đang hiển thị đúng giá trị lỗi 11 chữ số
    o_so_cccd = [o for o in tab.text_input if (o.key or "").endswith("_so_cccd")][0]
    # Kiểm tra giá trị hiển thị
    assert o_so_cccd.value == "00109000001"
    # Lý do nghi ngờ hiển thị bằng khối màu vàng, câu thân thiện
    assert len(tab.warning) == 1
    # Câu cảnh báo nêu rõ cần sửa số CCCD, không lộ mã kỹ thuật
    assert "Hãy kiểm tra và sửa tay số CCCD." in tab.warning[0].value
    # Không lộ mã L06 ra giao diện
    assert "L06" not in tab.warning[0].value
    # CSS tô vàng đúng ô số CCCD đang nghi ngờ (khóa đã thay dấu gạch bằng gạch dưới)
    assert any(
        "st-key-o_nghi_ngo_BG_0001_so_cccd" in m.value and "#FFF3CD" in m.value
        for m in at.markdown
    ), "Thiếu CSS tô vàng trường số CCCD"
    # Có hai nút thao tác đúng nhãn
    nhan_nut = [b.label for b in tab.button]
    # Nút lưu thay đổi có mặt
    assert "Lưu thay đổi" in nhan_nut
    # Nút xác nhận đúng có mặt
    assert "Xác nhận đúng" in nhan_nut
    # Sửa họ tên trên form rồi bấm Lưu thay đổi
    o_ho_ten = [o for o in tab.text_input if (o.key or "").endswith("_ho_ten")][0]
    # Đặt họ tên hợp lệ khác
    o_ho_ten.set_value("Nguyễn Văn Bình")
    # Tìm nút Lưu thay đổi của bản ghi
    nut_luu = [b for b in tab.button if "nut_luu_xem_lai" in (b.key or "")][0]
    # Bấm lưu
    nut_luu.click()
    # Chạy lại giao diện
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # Có thông báo đã lưu thay đổi
    assert _co_thong_bao(at, "Đã lưu thay đổi.")
    # Lấy bản ghi từ session_state
    ban_ghi = at.session_state["ket_qua"]["can_xem_lai"][0]
    # Họ tên mới được lưu vào bản ghi
    assert ban_ghi.ho_ten == "Nguyễn Văn Bình"
    # Vẫn còn lỗi cứng L06 nên ở lại Cần xem lại
    assert {ly_do["ma"] for ly_do in ban_ghi.ly_do} >= {"L06"}
    # Vẫn chưa được xác nhận
    assert ban_ghi.da_xac_nhan is False
    # Lấy lại tab và ô nhập sau khi form đổi phiên bản
    tab = at.tabs[3]
    # Sửa số CCCD thành 12 chữ số hợp lệ
    o_so_cccd = [o for o in tab.text_input if (o.key or "").endswith("_so_cccd")][0]
    # Đặt số CCCD đúng 12 chữ số
    o_so_cccd.set_value("001090000001")
    # Tìm nút xác nhận đúng
    nut_xac_nhan = [b for b in tab.button if "nut_xac_nhan" in (b.key or "")][0]
    # Bấm xác nhận đúng
    nut_xac_nhan.click()
    # Chạy lại giao diện
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # Bản ghi đã lên nhóm Chắc chắn
    ket_qua_sau = at.session_state["ket_qua"]
    # Nhóm Cần xem lại trống
    assert ket_qua_sau["can_xem_lai"] == []
    # Nhóm Chắc chắn có một bản ghi
    assert len(ket_qua_sau["chac_chan"]) == 1
    # Bản ghi có số CCCD đã sửa
    ban_ghi_sau = ket_qua_sau["chac_chan"][0]
    # Số CCCD đúng 12 chữ số
    assert ban_ghi_sau.so_cccd == "001090000001"
    # Đã được xác nhận và không còn lý do
    assert ban_ghi_sau.da_xac_nhan is True
    # Lý do mềm bị xóa sạch
    assert ban_ghi_sau.ly_do == []
    # Thẻ và tab cập nhật số lượng ngay
    assert [str(the.value) for the in at.metric] == ["1", "0", "0"]
    # Nhãn tab đổi đúng số
    assert [t.label for t in at.tabs] == [
        "Tải ảnh/PDF",
        "Chụp ảnh",
        "Chắc chắn (1)",
        "Cần xem lại (0)",
        "Chưa rõ (0)",
    ]
    # Có thông báo xác nhận thành công
    assert _co_thong_bao(at, "Đã xác nhận đúng và chuyển sang nhóm Chắc chắn.")


# G8.11: AppTest bấm Xác nhận đúng khi còn lỗi cứng vẫn giữ nhóm và báo lý do
def test_g8_11_apptest_xac_nhan_dung_con_loi_cung_giu_nhom(mo_app, monkeypatch):
    """Kiểm tra bấm Xác nhận đúng với số CCCD sai vẫn ở Cần xem lại."""

    # Pipeline giả trả về bản ghi lỗi L06
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy đường dẫn đầu vào
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi lỗi số CCCD 11 chữ số
        ban_ghi = _tao_ban_ghi_chac_chan_mau(
            ten_file=Path(ds_duong_dan[0]).name,
            so_cccd="00109000001",
        )
        # Gán nhóm và lý do L06
        ban_ghi.trang_thai = "can_xem_lai"
        # Gắn lý do cứng
        ban_ghi.ly_do = [
            tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số")
        ]
        # Trả về kết quả
        return {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}

    # Gắn pipeline giả
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và xử lý một ảnh PNG
    at = mo_app()
    # Tải ảnh hợp lệ
    at.file_uploader[0].set_value([("anh_loi.png", ANH_PNG_1X1, "image/png")])
    # Chạy lại để lưu tạm
    at.run(timeout=30)
    # Bắt đầu trích xuất
    _nut_bat_dau(at).click()
    # Nhận kết quả
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Bấm Xác nhận đúng khi chưa sửa gì
    nut_xac_nhan = [
        b for b in at.tabs[3].button if "nut_xac_nhan" in (b.key or "")
    ][0]
    # Thực hiện bấm
    nut_xac_nhan.click()
    # Chạy lại
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Vẫn ở nhóm Cần xem lại
    assert len(at.session_state["ket_qua"]["can_xem_lai"]) == 1
    # Không lên nhóm Chắc chắn
    assert at.session_state["ket_qua"]["chac_chan"] == []
    # Có cảnh báo chưa thể xác nhận
    assert _co_thong_bao(
        at, "Chưa thể xác nhận vì còn lý do cần xử lý."
    )
    # Lý do cứng vẫn còn trên bản ghi
    ban_ghi = at.session_state["ket_qua"]["can_xem_lai"][0]
    # Bản ghi chưa được xác nhận
    assert ban_ghi.da_xac_nhan is False
    # Vẫn có L06
    assert "L06" in {ly_do["ma"] for ly_do in ban_ghi.ly_do}
    # Thẻ vẫn hiển thị 0, 1, 0
    assert [str(the.value) for the in at.metric] == ["0", "1", "0"]


# G8.12: nhập tay đủ trường bắt buộc chỉ chuyển sang Cần xem lại kèm L12
def test_g8_12_nhap_tay_du_truong_chi_len_can_xem_lai_kem_L12():
    """Kiểm tra nhập tay hợp lệ không bao giờ lên thẳng Chắc chắn."""
    # Bản ghi Chưa rõ do không đọc được giấy tờ
    ban_ghi = BanGhi(
        ten_file="anh_mot.jpg",
        nguon="ocr",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
    )
    # Bản ghi đối chứng ở nhóm Chắc chắn
    ban_ghi_giu = _tao_ban_ghi_chac_chan_mau(
        "anh_hai.jpg", "001090000002", "Trần Văn Bình"
    )
    # Kết quả ban đầu
    ket_qua = {
        "chac_chan": [ban_ghi_giu],
        "can_xem_lai": [],
        "chua_ro": [ban_ghi],
    }
    # Người dùng nhập đủ 3 trường bắt buộc hợp lệ
    gia_tri_form = {
        "so_cccd": "001090000001",
        "ho_ten": "Nguyễn Văn An",
        "ngay_sinh": "15/03/1990",
    }
    # Lưu dữ liệu nhập tay và kiểm tra lại theo G7
    ket_qua_moi = _nhap_tay_ban_ghi_chua_ro(ket_qua, ban_ghi, gia_tri_form)
    # Bản ghi chuyển sang nhóm Cần xem lại
    assert ban_ghi in ket_qua_moi["can_xem_lai"]
    # Không nằm ở Chưa rõ nữa
    assert ban_ghi not in ket_qua_moi["chua_ro"]
    # Không lên thẳng Chắc chắn
    assert ban_ghi not in ket_qua_moi["chac_chan"]
    # Nguồn dữ liệu đổi thành nhập tay
    assert ban_ghi.nguon == "tay"
    # Đánh dấu nhập tay và chưa xác nhận
    assert ban_ghi.nhap_tay is True
    assert ban_ghi.da_xac_nhan is False
    # Lý do cũ L02 bị xóa, chỉ còn đúng lý do mềm L12
    assert [ly_do["ma"] for ly_do in ban_ghi.ly_do] == ["L12"]
    # Dữ liệu nhập được ghi đúng vào bản ghi
    assert ban_ghi.so_cccd == "001090000001"
    assert ban_ghi.ho_ten == "Nguyễn Văn An"
    assert ban_ghi.ngay_sinh == "15/03/1990"
    # Trạng thái trên bản ghi là Cần xem lại
    assert ban_ghi.trang_thai == "can_xem_lai"
    # Bản ghi đối chứng vẫn ở Chắc chắn
    assert ban_ghi_giu in ket_qua_moi["chac_chan"]
    assert ban_ghi_giu.ly_do == []


# G8.12: nhập tay thiếu trường vẫn Chưa rõ, nhập số sai vẫn không lên Chắc chắn
def test_g8_12_nhap_tay_thieu_hoac_sai_khong_len_chac_chan():
    """Kiểm tra dữ liệu nhập tay chưa đạt vẫn bị giữ ở nhóm phù hợp."""
    # Trường hợp thiếu số CCCD bắt buộc
    ban_ghi_thieu = BanGhi(
        ten_file="anh_mot.jpg",
        nguon="ocr",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
    )
    # Kết quả chỉ có bản ghi thiếu
    ket_qua_thieu = {
        "chac_chan": [],
        "can_xem_lai": [],
        "chua_ro": [ban_ghi_thieu],
    }
    # Chỉ nhập họ tên, bỏ trống số CCCD và ngày sinh
    ket_qua_sau_thieu = _nhap_tay_ban_ghi_chua_ro(
        ket_qua_thieu, ban_ghi_thieu, {"ho_ten": "Nguyễn Văn An"}
    )
    # Vẫn ở nhóm Chưa rõ do thiếu trường bắt buộc L01
    assert ban_ghi_thieu in ket_qua_sau_thieu["chua_ro"]
    # Không lên Cần xem lại hay Chắc chắn
    assert ban_ghi_thieu not in ket_qua_sau_thieu["can_xem_lai"]
    assert ban_ghi_thieu not in ket_qua_sau_thieu["chac_chan"]
    # Có đủ L01 và L12 trong lý do
    ma_ly_do_thieu = {ly_do["ma"] for ly_do in ban_ghi_thieu.ly_do}
    # Thiếu trường bắt buộc
    assert "L01" in ma_ly_do_thieu
    # Dữ liệu nhập tay chưa xác nhận
    assert "L12" in ma_ly_do_thieu
    # Trường hợp nhập đủ nhưng số CCCD sai 11 chữ số
    ban_ghi_sai = BanGhi(
        ten_file="anh_hai.jpg",
        nguon="ocr",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
    )
    # Kết quả chỉ có bản ghi sai số CCCD
    ket_qua_sai = {
        "chac_chan": [],
        "can_xem_lai": [],
        "chua_ro": [ban_ghi_sai],
    }
    # Nhập đủ 3 trường nhưng số CCCD chỉ 11 chữ số
    ket_qua_sau_sai = _nhap_tay_ban_ghi_chua_ro(
        ket_qua_sai,
        ban_ghi_sai,
        {
            "so_cccd": "00109000001",
            "ho_ten": "Nguyễn Văn An",
            "ngay_sinh": "15/03/1990",
        },
    )
    # Số sai là lỗi dữ liệu nên sang Cần xem lại
    assert ban_ghi_sai in ket_qua_sau_sai["can_xem_lai"]
    # Tuyệt đối không lên thẳng Chắc chắn
    assert ban_ghi_sai not in ket_qua_sau_sai["chac_chan"]
    # Có cả L06 và L12
    ma_ly_do_sai = {ly_do["ma"] for ly_do in ban_ghi_sai.ly_do}
    # Thiếu định dạng 12 chữ số
    assert "L06" in ma_ly_do_sai
    # Chờ xác nhận
    assert "L12" in ma_ly_do_sai


# G8.12: thay ảnh thành công giữ nguyên Mã bản ghi, xóa file cũ và thay ảnh tạm
def test_g8_12_thuc_hien_thay_anh_thanh_cong_va_thay_lan_hai(tmp_path, monkeypatch):
    """Kiểm tra hàm thay ảnh chạy pipeline, đổi bản ghi và dọn đúng file tạm."""
    # Thư mục tạm của phiên giả lập
    thu_muc = tmp_path / "phien"
    # Tạo thư mục tạm trước
    thu_muc.mkdir()
    # File ảnh cũ nằm trong thư mục tạm của phiên
    duong_dan_cu = thu_muc / "001_anh_cu.png"
    # Ghi nội dung ảnh cũ tổng hợp
    duong_dan_cu.write_bytes(ANH_PNG_1X1)
    # Bản ghi Chưa rõ cũ đang gắn với ảnh cũ
    ban_ghi_cu = BanGhi(
        ten_file=duong_dan_cu.name,
        ho_ten="Dữ liệu nhập tay cũ",
        nguon="ocr",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
    )
    # Danh sách ảnh tạm ban đầu
    ds_anh_tam = [
        {
            "ten_goc": "anh_cu.png",
            "duong_dan_tam": str(duong_dan_cu),
            "kich_thuoc": len(ANH_PNG_1X1),
        }
    ]
    # Kết quả ban đầu có đúng bản ghi cũ ở Chưa rõ
    ket_qua = {"chac_chan": [], "can_xem_lai": [], "chua_ro": [ban_ghi_cu]}
    # Các lần pipeline giả được gọi
    cac_lan_goi = []

    # Pipeline giả trả về một bản ghi QR hợp lệ mới
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Ghi lại đường dẫn và cờ dùng AI
        cac_lan_goi.append(
            {"danh_sach": list(danh_sach_duong_dan), "dung_ai": dung_ai}
        )
        # Tạo bản ghi mới hợp lệ với số CCCD khác số cũ
        ban_ghi_moi = _tao_ban_ghi_chac_chan_mau(
            ten_file=Path(danh_sach_duong_dan[0]).name,
            so_cccd="001090000002",
            ho_ten="Trần Văn Bình",
        )
        # Trả về đúng 3 nhóm, bản ghi mới ở Chắc chắn
        return {"chac_chan": [ban_ghi_moi], "can_xem_lai": [], "chua_ro": []}

    # Gắn pipeline giả vào module app để hàm thuần dùng
    monkeypatch.setattr(app_module, "process_nhieu", process_nhieu_gia)
    # File ảnh mới do người dùng tải lên
    tep_moi = SimpleNamespace(
        name="anh_moi.png",
        size=len(ANH_PNG_1X1),
        getvalue=lambda: ANH_PNG_1X1,
    )
    # Thực hiện thay ảnh lần đầu
    (
        thanh_cong,
        ket_qua_moi,
        ds_anh_tam_moi,
        ban_ghi_moi,
        thong_bao_loi,
    ) = _thuc_hien_thay_anh(
        ket_qua,
        ban_ghi_cu,
        "BG-0001",
        tep_moi,
        ds_anh_tam,
        str(thu_muc),
    )
    # Thay thành công và không có lỗi
    assert thanh_cong is True
    assert thong_bao_loi == ""
    # Pipeline được gọi đúng một lần với ảnh mới trong thư mục tạm phiên
    assert len(cac_lan_goi) == 1
    # Không bật AI theo yêu cầu
    assert cac_lan_goi[0]["dung_ai"] is False
    # Đường dẫn đưa vào pipeline nằm trong thư mục tạm của phiên
    assert Path(cac_lan_goi[0]["danh_sach"][0]).parent == thu_muc
    # File tạm mới được đặt tên gắn mã bản ghi và số thứ tự (khóa an toàn đổi gạch thành gạch dưới)
    duong_dan_moi = Path(ds_anh_tam_moi[0]["duong_dan_tam"])
    # Tên file mới đúng mẫu
    assert duong_dan_moi.name == "thay_BG_0001_001_anh_moi.png"
    # File mới tồn tại và nội dung đúng
    assert duong_dan_moi.is_file()
    assert duong_dan_moi.read_bytes() == ANH_PNG_1X1
    # File mới nằm trực tiếp trong thư mục tạm phiên
    assert duong_dan_moi.parent == thu_muc
    # File ảnh cũ bị xóa sau khi thay thành công
    assert not duong_dan_cu.exists()
    # Danh sách ảnh tạm vẫn có đúng một mục được thay
    assert len(ds_anh_tam_moi) == 1
    # Tên gốc cập nhật theo ảnh mới
    assert ds_anh_tam_moi[0]["ten_goc"] == "anh_moi.png"
    # Dung lượng ghi đúng kích thước nội dung mới
    assert ds_anh_tam_moi[0]["kich_thuoc"] == len(ANH_PNG_1X1)
    # Bản ghi mới trỏ đúng tên file tạm mới
    assert ban_ghi_moi.ten_file == duong_dan_moi.name
    # Dữ liệu cũ bị thay hoàn toàn bằng dữ liệu mới
    assert ban_ghi_moi.ho_ten == "Trần Văn Bình"
    # Bản ghi mới nằm trong kết quả ở nhóm Chắc chắn
    assert ban_ghi_moi in ket_qua_moi["chac_chan"]
    # Bản ghi cũ không còn ở bất kỳ nhóm nào
    for ds_nhom in ket_qua_moi.values():
        # Không chứa bản ghi cũ
        assert ban_ghi_cu not in ds_nhom
    # Thay ảnh lần thứ hai cho chính bản ghi mới, dùng lại tên file gốc cũ để thử tránh ghi đè
    tep_moi_hai = SimpleNamespace(
        name="anh_moi.png",
        size=len(ANH_PNG_1X1),
        getvalue=lambda: ANH_PNG_1X1,
    )
    # Gọi lại hàm thay ảnh với bản ghi mới làm bản ghi cũ
    (
        thanh_cong_hai,
        ket_qua_hai,
        ds_anh_tam_hai,
        ban_ghi_hai,
        thong_bao_loi_hai,
    ) = _thuc_hien_thay_anh(
        ket_qua_moi,
        ban_ghi_moi,
        "BG-0001",
        tep_moi_hai,
        ds_anh_tam_moi,
        str(thu_muc),
    )
    # Lần hai cũng thành công
    assert thanh_cong_hai is True
    assert thong_bao_loi_hai == ""
    # Pipeline được gọi thêm một lần, vẫn không dùng AI
    assert len(cac_lan_goi) == 2
    assert cac_lan_goi[1]["dung_ai"] is False
    # Tên file mới tăng số thứ tự lên 002 để không ghi đè file cũ
    duong_dan_moi_hai = Path(ds_anh_tam_hai[0]["duong_dan_tam"])
    # Đúng mẫu tên file của lần thay thứ hai
    assert duong_dan_moi_hai.name == "thay_BG_0001_002_anh_moi.png"
    # File của lần thay thứ nhất bị xóa
    assert not duong_dan_moi.exists()
    # File của lần thay thứ hai tồn tại
    assert duong_dan_moi_hai.is_file()
    # Danh sách ảnh tạm vẫn chỉ còn một mục
    assert len(ds_anh_tam_hai) == 1
    # Tên gốc vẫn là tên file vừa chọn
    assert ds_anh_tam_hai[0]["ten_goc"] == "anh_moi.png"
    # Bản ghi lần hai trỏ đúng file mới và nằm ở Chắc chắn
    assert ban_ghi_hai.ten_file == duong_dan_moi_hai.name
    assert ban_ghi_hai in ket_qua_hai["chac_chan"]


# G8.12: thay ảnh lỗi hoặc pipeline lỗi thì giữ nguyên dữ liệu cũ, không để file rác
def test_g8_12_thuc_hien_thay_anh_loi_giu_nguyen_du_lieu(tmp_path, monkeypatch):
    """Kiểm tra các nhánh lỗi của thay ảnh không làm mất bản ghi cũ."""
    # Thư mục tạm của phiên giả lập
    thu_muc = tmp_path / "phien_loi"
    # Tạo thư mục tạm
    thu_muc.mkdir()
    # File ảnh cũ trong thư mục tạm
    duong_dan_cu = thu_muc / "001_anh_cu.png"
    # Ghi nội dung ảnh cũ
    duong_dan_cu.write_bytes(ANH_PNG_1X1)
    # Bản ghi Chưa rõ cũ
    ban_ghi_cu = BanGhi(
        ten_file=duong_dan_cu.name,
        nguon="ocr",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
    )
    # Danh sách ảnh tạm ban đầu
    ds_anh_tam = [
        {
            "ten_goc": "anh_cu.png",
            "duong_dan_tam": str(duong_dan_cu),
            "kich_thuoc": len(ANH_PNG_1X1),
        }
    ]
    # Kết quả ban đầu
    ket_qua = {"chac_chan": [], "can_xem_lai": [], "chua_ro": [ban_ghi_cu]}
    # Pipeline giả luôn ném lỗi để kiểm nhánh dọn file
    def process_nhieu_loi(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Ném lỗi bất ngờ khi xử lý ảnh mới
        raise RuntimeError("loi gia lap")

    # Gắn pipeline lỗi vào module app
    monkeypatch.setattr(app_module, "process_nhieu", process_nhieu_loi)
    # Gọi thay ảnh không có file
    thanh_cong, ket_qua_a, ds_a, ban_ghi_a, loi_a = _thuc_hien_thay_anh(
        ket_qua, ban_ghi_cu, "BG-0001", None, ds_anh_tam, str(thu_muc)
    )
    # Báo thất bại và giữ nguyên dữ liệu
    assert thanh_cong is False
    assert ket_qua_a is ket_qua
    assert ds_a is ds_anh_tam
    assert ban_ghi_a is None
    # Câu lỗi thân thiện nhắc chọn ảnh
    assert "Hãy chọn ảnh mới" in loi_a
    # File ảnh cũ vẫn còn
    assert duong_dan_cu.is_file()
    # Thư mục tạm không có thêm file rác
    assert list(thu_muc.iterdir()) == [duong_dan_cu]
    # File sai loại
    tep_sai_loai = SimpleNamespace(
        name="anh_sai.txt", size=4, getvalue=lambda: b"abcd"
    )
    # Gọi thay ảnh với file sai loại
    thanh_cong, ket_qua_a, ds_a, ban_ghi_a, loi_a = _thuc_hien_thay_anh(
        ket_qua,
        ban_ghi_cu,
        "BG-0001",
        tep_sai_loai,
        ds_anh_tam,
        str(thu_muc),
    )
    # Báo thất bại, giữ nguyên dữ liệu
    assert thanh_cong is False
    assert ket_qua_a is ket_qua
    assert "chỉ nhận ảnh JPG" in loi_a
    # File cũ vẫn còn, không có file mới
    assert duong_dan_cu.is_file()
    assert list(thu_muc.iterdir()) == [duong_dan_cu]
    # File quá dung lượng tối đa
    tep_qua_lon = SimpleNamespace(
        name="qua_lon.png",
        size=DUNG_LUONG_TOI_DA_BYTE + 1,
        getvalue=lambda: b"",
    )
    # Gọi thay ảnh với file quá lớn
    thanh_cong, ket_qua_a, ds_a, ban_ghi_a, loi_a = _thuc_hien_thay_anh(
        ket_qua,
        ban_ghi_cu,
        "BG-0001",
        tep_qua_lon,
        ds_anh_tam,
        str(thu_muc),
    )
    # Báo thất bại và nêu rõ vượt dung lượng
    assert thanh_cong is False
    assert "vượt quá 5 MB" in loi_a
    # Không có file rác
    assert list(thu_muc.iterdir()) == [duong_dan_cu]
    # File hợp lệ nhưng pipeline ném lỗi
    tep_hop_le = SimpleNamespace(
        name="anh_moi.png",
        size=len(ANH_PNG_1X1),
        getvalue=lambda: ANH_PNG_1X1,
    )
    # Gọi thay ảnh khi pipeline lỗi
    thanh_cong, ket_qua_a, ds_a, ban_ghi_a, loi_a = _thuc_hien_thay_anh(
        ket_qua,
        ban_ghi_cu,
        "BG-0001",
        tep_hop_le,
        ds_anh_tam,
        str(thu_muc),
    )
    # Báo lỗi thân thiện, giữ nguyên kết quả và ảnh tạm cũ
    assert thanh_cong is False
    assert ket_qua_a is ket_qua
    assert ds_a is ds_anh_tam
    assert "Có lỗi khi xử lý ảnh mới" in loi_a
    # File mới vừa ghi bị xóa, chỉ còn ảnh cũ
    assert duong_dan_cu.is_file()
    assert list(thu_muc.iterdir()) == [duong_dan_cu]

    # Pipeline trả về không đúng một bản ghi
    def process_nhieu_hai(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Trả về hai bản ghi cho một ảnh là bất thường
        ban_ghi_mot = _tao_ban_ghi_chac_chan_mau("mot.jpg", "001090000002")
        # Bản ghi thứ hai khác số
        ban_ghi_hai = _tao_ban_ghi_chac_chan_mau("hai.jpg", "001090000003")
        # Trả về đủ 2 bản ghi
        return {
            "chac_chan": [ban_ghi_mot, ban_ghi_hai],
            "can_xem_lai": [],
            "chua_ro": [],
        }

    # Gắn pipeline giả trả về hai bản ghi
    monkeypatch.setattr(app_module, "process_nhieu", process_nhieu_hai)
    # Gọi thay ảnh với kết quả bất thường
    thanh_cong, ket_qua_a, ds_a, ban_ghi_a, loi_a = _thuc_hien_thay_anh(
        ket_qua,
        ban_ghi_cu,
        "BG-0001",
        tep_hop_le,
        ds_anh_tam,
        str(thu_muc),
    )
    # Báo lỗi, giữ nguyên dữ liệu, không để file mới
    assert thanh_cong is False
    assert ket_qua_a is ket_qua
    assert ds_a is ds_anh_tam
    assert "Không đọc được kết quả xử lý ảnh mới" in loi_a
    # Chỉ còn file ảnh cũ
    assert list(thu_muc.iterdir()) == [duong_dan_cu]


# G8.12: AppTest tab Chưa rõ có ảnh, lý do, form nhập tay và chuyển được sang Cần xem lại
def test_g8_12_apptest_nhap_tay_tu_tab_chua_ro(mo_app, monkeypatch):
    """Kiểm tra giao diện tab Chưa rõ và luồng lưu dữ liệu nhập tay."""

    # Pipeline giả trả về bản ghi Chưa rõ không đọc được giấy tờ
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm đầu vào
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi Chưa rõ với lý do L02
        ban_ghi = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name,
            nguon="ocr",
            trang_thai="chua_ro",
            ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
        )
        # Trả về đúng 3 nhóm
        return {"chac_chan": [], "can_xem_lai": [], "chua_ro": [ban_ghi]}

    # Gắn pipeline giả
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng
    at = mo_app()
    # Tải ảnh PNG hợp lệ
    at.file_uploader[0].set_value([("anh_chua_ro.png", ANH_PNG_1X1, "image/png")])
    # Lưu tạm ảnh
    at.run(timeout=30)
    # Bắt đầu trích xuất
    _nut_bat_dau(at).click()
    # Chạy lại để nhận kết quả
    at.run(timeout=30)
    # Không có lỗi giao diện
    assert not at.exception
    # Lấy tab Chưa rõ
    tab = at.tabs[4]
    # Có hiển thị ảnh gốc
    assert len(tab.image) == 1
    # Lý do không đọc được hiển thị màu vàng
    assert any("Không đọc được thông tin trên thẻ" in w.value for w in tab.warning)
    # Form chỉ có 3 trường bắt buộc
    assert [o.label for o in tab.text_input] == ["Số CCCD", "Họ và tên", "Ngày sinh"]
    # Nhập đủ 3 trường bắt buộc
    gia_tri_nhap = {
        "so_cccd": "001090000001",
        "ho_ten": "Nguyễn Văn An",
        "ngay_sinh": "15/03/1990",
    }
    # Gán giá trị cho từng ô theo mã trường ở cuối key
    for o in tab.text_input:
        # Duyệt từng cặp trường và giá trị
        for truong, gia_tri in gia_tri_nhap.items():
            # Khớp đúng ô của trường này
            if (o.key or "").endswith("_" + truong):
                # Điền giá trị cần nhập
                o.set_value(gia_tri)
    # Tìm nút lưu dữ liệu nhập tay
    nut_nhap = [b for b in tab.button if "nut_nhap_tay" in (b.key or "")][0]
    # Bấm lưu dữ liệu nhập tay
    nut_nhap.click()
    # Chạy lại giao diện
    at.run(timeout=30)
    # Không có lỗi giao diện
    assert not at.exception
    # Thẻ cập nhật bản ghi sang Cần xem lại
    assert [str(the.value) for the in at.metric] == ["0", "1", "0"]
    # Nhãn tab cập nhật đúng
    assert [t.label for t in at.tabs] == [
        "Tải ảnh/PDF",
        "Chụp ảnh",
        "Chắc chắn (0)",
        "Cần xem lại (1)",
        "Chưa rõ (0)",
    ]
    # Có thông báo đã chuyển sang Cần xem lại để xác nhận
    assert _co_thong_bao(
        at, "Đã lưu dữ liệu nhập tay và chuyển sang nhóm Cần xem lại để xác nhận."
    )
    # Kiểm tra bản ghi sau khi nhập tay
    ket_qua = at.session_state["ket_qua"]
    # Bản ghi nằm ở Cần xem lại, không lên Chắc chắn
    assert len(ket_qua["can_xem_lai"]) == 1
    # Không có bản ghi nào ở Chắc chắn
    assert ket_qua["chac_chan"] == []
    # Lấy bản ghi vừa nhập
    ban_ghi = ket_qua["can_xem_lai"][0]
    # Nguồn tay, nhập tay, chưa xác nhận
    assert ban_ghi.nguon == "tay"
    assert ban_ghi.nhap_tay is True
    assert ban_ghi.da_xac_nhan is False
    # Chỉ còn lý do L12
    assert {ly_do["ma"] for ly_do in ban_ghi.ly_do} == {"L12"}


# G8.12: AppTest Thay ảnh khác cảnh báo mất dữ liệu tay, hủy, lỗi file, thành công và Xóa tất cả
def test_g8_12_apptest_thay_anh_giu_ma_va_xoa_ca_anh_thay(mo_app, monkeypatch):
    """Kiểm tra luồng thay ảnh khác trên giao diện, kể cả khi xóa tất cả ảnh."""
    # Danh sách các lần pipeline giả được gọi
    cac_lan_goi = []

    # Pipeline giả: lần đầu trả bản ghi Chưa rõ, lần sau trả bản ghi hợp lệ
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Ghi lại danh sách đường dẫn và cờ dùng AI
        cac_lan_goi.append(
            {"danh_sach": list(danh_sach_duong_dan), "dung_ai": dung_ai}
        )
        # Lần xử lý đầu tiên là lúc bấm Bắt đầu trích xuất
        if len(cac_lan_goi) == 1:
            # Tạo bản ghi Chưa rõ
            ban_ghi = BanGhi(
                ten_file=Path(danh_sach_duong_dan[0]).name,
                nguon="ocr",
                trang_thai="chua_ro",
                ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
            )
            # Trả về nhóm Chưa rõ
            return {"chac_chan": [], "can_xem_lai": [], "chua_ro": [ban_ghi]}
        # Các lần sau là xử lý ảnh thay thế
        ban_ghi_moi = _tao_ban_ghi_chac_chan_mau(
            ten_file=Path(danh_sach_duong_dan[0]).name,
            so_cccd="001090000002",
            ho_ten="Trần Văn Bình",
        )
        # Trả về bản ghi mới hợp lệ ở Chắc chắn
        return {"chac_chan": [ban_ghi_moi], "can_xem_lai": [], "chua_ro": []}

    # Gắn pipeline giả
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng
    at = mo_app()
    # Tải ảnh cũ hợp lệ
    at.file_uploader[0].set_value([("anh_cu.png", ANH_PNG_1X1, "image/png")])
    # Lưu tạm ảnh cũ
    at.run(timeout=30)
    # Bấm Bắt đầu trích xuất
    _nut_bat_dau(at).click()
    # Nhận kết quả ban đầu
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Ghi lại đường dẫn file ảnh tạm cũ
    duong_dan_cu = Path(at.session_state[KHOA_ANH_TAM][0]["duong_dan_tam"])
    # Lấy bản ghi cũ và mã bản ghi của nó
    ban_ghi_cu = at.session_state["ket_qua"]["chua_ro"][0]
    # Mã bản ghi ban đầu phải là BG-0001
    ma_cu = at.session_state[KHOA_MA_BAN_GHI][id(ban_ghi_cu)]
    # File ảnh cũ tồn tại
    assert duong_dan_cu.is_file()
    # Bấm nút Thay ảnh khác
    nut_thay = [
        b for b in at.tabs[4].button if "nut_thay_anh" in (b.key or "")
    ][0]
    # Mở khu vực thay ảnh
    nut_thay.click()
    # Chạy lại
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Có cảnh báo trước rằng dữ liệu nhập tay cũ sẽ mất
    assert any(
        "dữ liệu nhập tay cũ của ảnh này sẽ mất" in w.value for w in at.warning
    )
    # Có thêm ô tải ảnh thay thế
    assert len(at.file_uploader) == 2
    # Có nút xác nhận thay ảnh và nút hủy
    nhan_nut = [b.label for b in at.tabs[4].button]
    # Nút xác nhận thay ảnh có mặt
    assert "Xác nhận thay ảnh" in nhan_nut
    # Nút hủy có mặt
    assert "Hủy" in nhan_nut
    # Chưa chạy lại pipeline khi mới mở khu vực
    assert len(cac_lan_goi) == 1
    # File cũ vẫn còn nguyên
    assert duong_dan_cu.is_file()
    # Bấm Hủy để đóng khu vực thay ảnh
    nut_huy = [b for b in at.tabs[4].button if "nut_huy_thay" in (b.key or "")][0]
    # Thực hiện hủy
    nut_huy.click()
    # Chạy lại
    at.run(timeout=30)
    # Không lỗi, khu vực thay ảnh đóng lại
    assert not at.exception
    assert len(at.file_uploader) == 1
    assert at.session_state[KHOA_THAY_ANH_DANG_MO] is None
    # File cũ vẫn còn và dữ liệu cũ không đổi
    assert duong_dan_cu.is_file()
    # Mở lại khu vực thay ảnh
    at.tabs[4].button[
        [b.label for b in at.tabs[4].button].index("Thay ảnh khác")
    ].click()
    # Chạy lại
    at.run(timeout=30)
    # Tải file sai loại vào ô thay ảnh
    at.file_uploader[1].set_value(("anh_sai.txt", b"khong-phai-anh", "text/plain"))
    # Bấm xác nhận thay ảnh để kiểm tra bị từ chối
    nut_xac_nhan_thay = [
        b for b in at.tabs[4].button if "nut_xac_nhan_thay" in (b.key or "")
    ][0]
    # Thực hiện xác nhận
    nut_xac_nhan_thay.click()
    # Chạy lại
    at.run(timeout=30)
    # Không lỗi ngoài dự kiến
    assert not at.exception
    # Có báo lỗi đúng loại file
    assert any("chỉ nhận ảnh JPG" in e.value for e in at.error)
    # Pipeline chưa bị gọi thêm, dữ liệu và file cũ giữ nguyên
    assert len(cac_lan_goi) == 1
    assert at.session_state["ket_qua"]["chua_ro"] == [ban_ghi_cu]
    assert duong_dan_cu.is_file()
    # Chỉ có đúng một file tạm cũ trong thư mục tạm
    thu_muc_tam = Path(at.session_state["thu_muc_tam"])
    # Không có file rác từ lần lỗi
    assert list(thu_muc_tam.iterdir()) == [duong_dan_cu]
    # Tải ảnh PNG hợp lệ mới
    at.file_uploader[1].set_value(("anh_moi.png", ANH_PNG_1X1, "image/png"))
    # Bấm xác nhận thay ảnh
    nut_xac_nhan_thay = [
        b for b in at.tabs[4].button if "nut_xac_nhan_thay" in (b.key or "")
    ][0]
    # Thực hiện xác nhận thay ảnh
    nut_xac_nhan_thay.click()
    # Chạy lại
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Pipeline được gọi thêm một lần với cờ dùng AI tắt
    assert len(cac_lan_goi) == 2
    assert cac_lan_goi[1]["dung_ai"] is False
    # Có thông báo đã thay ảnh
    assert _co_thong_bao(at, "Đã thay ảnh và cập nhật kết quả.")
    # Kết quả mới có một bản ghi ở Chắc chắn
    assert [str(the.value) for the in at.metric] == ["1", "0", "0"]
    # File ảnh cũ bị xóa
    assert not duong_dan_cu.exists()
    # Danh sách ảnh tạm còn đúng một mục là ảnh mới
    assert len(at.session_state[KHOA_ANH_TAM]) == 1
    # Lấy đường dẫn ảnh tạm mới
    muc_moi = at.session_state[KHOA_ANH_TAM][0]
    # Tên gốc đúng ảnh mới
    assert muc_moi["ten_goc"] == "anh_moi.png"
    # File mới nằm trong thư mục tạm của phiên
    duong_dan_moi = Path(muc_moi["duong_dan_tam"])
    # Đường dẫn cha phải là thư mục tạm phiên
    assert duong_dan_moi.parent == thu_muc_tam
    # File mới tồn tại, nội dung đúng
    assert duong_dan_moi.read_bytes() == ANH_PNG_1X1
    # Tên file gắn mã cũ (đã an toàn hóa) và số thứ tự 001
    assert duong_dan_moi.name == "thay_BG_0001_001_anh_moi.png"
    # Bản ghi mới nằm ở Chắc chắn
    ban_ghi_moi = at.session_state["ket_qua"]["chac_chan"][0]
    # Tên file của bản ghi mới trỏ đúng file tạm mới
    assert ban_ghi_moi.ten_file == duong_dan_moi.name
    # Mã bản ghi được giữ nguyên BG-0001 cho bản ghi mới
    assert at.session_state[KHOA_MA_BAN_GHI][id(ban_ghi_moi)] == ma_cu
    # Mã cũ không còn gắn với bản ghi cũ đã bị thay
    assert id(ban_ghi_cu) not in at.session_state[KHOA_MA_BAN_GHI]
    # Khu vực thay ảnh đã đóng
    assert at.session_state[KHOA_THAY_ANH_DANG_MO] is None
    # Xóa tất cả ảnh ở ô tải lên chính
    at.file_uploader[0].clear()
    # Chạy lại để dọn toàn bộ
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Ảnh thay thế trong thư mục tạm phiên cũng bị xóa
    assert not duong_dan_moi.exists()
    # Thư mục tạm phiên bị xóa
    assert not thu_muc_tam.exists()
    # Danh sách ảnh tạm và kết quả được xóa sạch
    assert at.session_state[KHOA_ANH_TAM] == []
    assert at.session_state[KHOA_KET_QUA] is None


# G8.14: hiển thị ảnh an toàn trả False và báo nhẹ khi ảnh lỗi
def test_g8_14_hien_thi_anh_an_toan_xu_ly_anh_hong(monkeypatch):
    """Kiểm tra helper bắt lỗi giải mã ảnh và báo thông điệp thân thiện."""
    # Danh sách thông báo mà st.info giả nhận được
    cac_thong_bao = []

    # Hàm image giả luôn ném lỗi giải mã
    def image_loi(*args, **kwargs):
        # Ném lỗi giống thư viện ảnh khi file hỏng
        raise ValueError("anh hong")

    # st giả chỉ cần image và info
    st_gia = SimpleNamespace(
        image=image_loi,
        info=lambda noi_dung: cac_thong_bao.append(noi_dung),
    )
    # Gắn st giả vào module app
    monkeypatch.setattr(app_module, "st", st_gia)
    # Gọi helper với đường dẫn bất kỳ, lỗi sẽ được bắt bên trong
    ket_qua = _hien_thi_anh_an_toan("anh_hong.png")
    # Trả False để không gắn nút phóng to
    assert ket_qua is False
    # Có đúng một thông báo thân thiện
    assert cac_thong_bao == ["Không hiển thị được ảnh này."]


# G8.14: AppTest nút Phóng to ảnh mở dialog có thanh trượt và khung cuộn
def test_g8_14_apptest_mo_dialog_phong_to_anh(mo_app, monkeypatch):
    """Kiểm tra dialog phóng to ảnh, thanh trượt và thông báo khi ảnh bị mất."""

    # Pipeline giả trả về bản ghi Cần xem lại có ảnh
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm đầu vào
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi lỗi số CCCD để hiện ở Cần xem lại
        ban_ghi = _tao_ban_ghi_chac_chan_mau(
            ten_file=Path(ds_duong_dan[0]).name,
            so_cccd="00109000001",
        )
        # Gán nhóm và lý do L06
        ban_ghi.trang_thai = "can_xem_lai"
        # Gắn lý do cứng
        ban_ghi.ly_do = [
            tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số")
        ]
        # Trả về kết quả
        return {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}

    # Gắn pipeline giả
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng
    at = mo_app()
    # Tải ảnh PNG 1x1 hợp lệ để st.image hiển thị được
    at.file_uploader[0].set_value([("anh_zoom.png", ANH_PNG_1X1, "image/png")])
    # Lưu tạm ảnh
    at.run(timeout=30)
    # Bắt đầu trích xuất
    _nut_bat_dau(at).click()
    # Nhận kết quả
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Tab Cần xem lại có nút Phóng to ảnh
    nut_phong_to = [
        b for b in at.tabs[3].button if b.label == "Phóng to ảnh"
    ]
    # Đúng một nút phóng to cho bản ghi
    assert len(nut_phong_to) == 1
    # Bấm mở dialog phóng to
    nut_phong_to[0].click()
    # Chạy lại để dialog được gọi
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Dialog có đúng một thanh trượt phóng to (sidebar có thêm thanh trượt ngưỡng OCR)
    ds_thanh_truot_zoom = [s for s in at.slider if s.label == "Mức phóng to"]
    assert len(ds_thanh_truot_zoom) == 1
    # Thanh trượt đúng nhãn, giá trị mặc định và giới hạn
    thanh_truot = ds_thanh_truot_zoom[0]
    # Kiểm tra các thuộc tính của thanh trượt
    assert thanh_truot.label == "Mức phóng to"
    assert thanh_truot.value == 1.5
    assert thanh_truot.min == 1.0
    assert thanh_truot.max == 3.0
    assert thanh_truot.step == 0.25
    # Có CSS khung ảnh lớn cho phép kéo giãn và cuộn
    assert any(
        "resize: both" in m.value
        and "overflow: auto" in m.value
        and "st-key-khung_anh_lon_BG_0001" in m.value
        for m in at.markdown
    ), "Thiếu CSS khung ảnh lớn trong dialog"
    # Dialog có thêm ảnh phóng to nên tổng số ảnh là 2
    assert len(at.image) == 2
    # Có chú thích tên ảnh trong dialog
    assert any("Ảnh: anh_zoom.png" in c.value for c in at.caption)
    # Kéo thanh trượt lên 2.5 rồi chạy lại, không được phát sinh lỗi
    thanh_truot.set_value(2.5)
    # Chạy lại giao diện
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Xóa file ảnh gốc khỏi thư mục tạm để mô phỏng ảnh bị thiếu
    duong_dan_anh = Path(at.session_state[KHOA_ANH_TAM][0]["duong_dan_tam"])
    # Xóa file ảnh tạm
    duong_dan_anh.unlink()
    # Chạy lại giao diện
    at.run(timeout=30)
    # Không lỗi giao diện
    assert not at.exception
    # Báo thân thiện khi không tìm thấy ảnh gốc
    assert _co_thong_bao(at, "Không tìm thấy ảnh gốc của bản ghi này.")
    # Không còn nút Phóng to ảnh khi ảnh mất
    assert not [
        b for b in at.tabs[3].button if b.label == "Phóng to ảnh"
    ]


# G8.14: ảnh hỏng không làm sập giao diện và không có nút phóng to
def test_g8_14_apptest_anh_hong_bao_nhe_va_khong_co_nut_phong_to(
    mo_app, monkeypatch
):
    """Kiểm tra ảnh hỏng hiển thị thông báo thân thiện, không có nút phóng to."""

    # Pipeline giả trả về bản ghi Cần xem lại
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm đầu vào
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi Cần xem lại
        ban_ghi = _tao_ban_ghi_chac_chan_mau(
            ten_file=Path(ds_duong_dan[0]).name,
            so_cccd="00109000001",
        )
        # Gán nhóm và lý do L06
        ban_ghi.trang_thai = "can_xem_lai"
        # Gắn lý do L06
        ban_ghi.ly_do = [
            tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số")
        ]
        # Trả về kết quả
        return {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}

    # Gắn pipeline giả
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng
    at = mo_app()
    # Tải file đuôi PNG nhưng nội dung không phải ảnh hợp lệ
    at.file_uploader[0].set_value(
        [("anh_hong.png", b"khong-phai-du-lieu-anh", "image/png")]
    )
    # Lưu tạm file
    at.run(timeout=30)
    # Bắt đầu trích xuất
    _nut_bat_dau(at).click()
    # Nhận kết quả
    at.run(timeout=30)
    # Không sập giao diện dù ảnh hỏng
    assert not at.exception
    # Có thông báo thân thiện không hiển thị được ảnh
    assert _co_thong_bao(at, "Không hiển thị được ảnh này.")
    # Không có nút phóng to cho ảnh hỏng
    assert not [
        b for b in at.tabs[3].button if b.label == "Phóng to ảnh"
    ]


# Tìm các nút trong sidebar theo đúng nhãn hiển thị
def _tim_nut_sidebar(at, nhan):
    """Trả danh sách nút trong sidebar có nhãn cần tìm."""
    # Lọc theo nhãn để không phụ thuộc thứ tự nút
    return [nut for nut in at.sidebar.button if nut.label == nhan]


# G8.15: nút Xóa tất cả và làm lại có xác nhận 2 bước, giữ giá trị thanh trượt
def test_g8_15_xoa_tat_ca_xac_nhan_huy_xoa_sach_va_giu_thanh_truot(
    mo_app, monkeypatch
):
    """Kiểm tra hủy giữ dữ liệu, xác nhận xóa ảnh tạm/phiên và giữ thanh trượt."""
    # Pipeline giả trả về một bản ghi Cần xem lại để có kết quả/thẻ/tab trên giao diện
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy đường dẫn ảnh tạm đầu vào
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi giả Cần xem lại gắn đúng tên file tạm
        ban_ghi = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name,
            nguon="ocr",
            trang_thai="can_xem_lai",
            ly_do=[tao_ly_do("L06", "so_cccd", "Số CCCD sai")],
        )
        # Trả đúng cấu trúc 3 nhóm
        return {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}

    # Gắn pipeline giả trước khi mở app
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng
    at = mo_app()
    assert not at.exception
    # Có đúng một nút xóa tất cả trong sidebar
    assert len(_tim_nut_sidebar(at, "Xóa tất cả và làm lại")) == 1
    # Chưa bấm xóa thì không hiện cảnh báo xác nhận
    assert not any("không thể hoàn tác" in str(w.value) for w in at.warning)
    # Đặt thanh trượt khác mặc định để kiểm tra giữ nguyên sau khi xóa
    ds_slider = [s for s in at.sidebar.slider if s.label == "Độ khắt khe OCR"]
    assert len(ds_slider) == 1
    ds_slider[0].set_value(0.95)
    # Chọn một ảnh hợp lệ
    at.file_uploader[0].set_value([("anh.jpg", b"noi-dung-anh", "image/jpeg")])
    at.run(timeout=30)
    # Bấm Bắt đầu trích xuất để có kết quả và thẻ thống kê
    [b for b in at.button if b.label == "Bắt đầu trích xuất"][0].click()
    at.run(timeout=30)
    assert not at.exception
    assert len(at.metric) == 3
    # Ghi lại thư mục tạm và file ảnh tạm trên đĩa
    thu_muc_tam = Path(at.session_state["thu_muc_tam"])
    duong_dan_anh = Path(at.session_state["anh_tam"][0]["duong_dan_tam"])
    assert thu_muc_tam.exists() and duong_dan_anh.exists()
    assert at.session_state["ket_qua"] is not None
    # Bước 1: bấm Xóa tất cả thì chỉ hiện xác nhận, chưa xóa gì
    _tim_nut_sidebar(at, "Xóa tất cả và làm lại")[0].click()
    at.run(timeout=30)
    assert not at.exception
    # Có cảnh báo và 2 nút xác nhận/hủy
    assert any("không thể hoàn tác" in str(w.value) for w in at.warning)
    assert len(_tim_nut_sidebar(at, "Xác nhận xóa tất cả")) == 1
    assert len(_tim_nut_sidebar(at, "Hủy")) == 1
    # Chưa xóa dữ liệu hay file tạm
    assert thu_muc_tam.exists() and duong_dan_anh.exists()
    assert len(at.session_state["anh_tam"]) == 1
    assert at.session_state["ket_qua"] is not None
    # Bấm Hủy thì cảnh báo biến mất, dữ liệu và thanh trượt giữ nguyên
    _tim_nut_sidebar(at, "Hủy")[0].click()
    at.run(timeout=30)
    assert not at.exception
    assert not any("không thể hoàn tác" in str(w.value) for w in at.warning)
    assert thu_muc_tam.exists() and duong_dan_anh.exists()
    assert len(at.session_state["anh_tam"]) == 1
    assert at.session_state["nguong_tin_cay_ocr"] == 0.95
    assert len(at.metric) == 3
    # Bước 2: bấm Xóa tất cả rồi bấm Xác nhận xóa tất cả
    _tim_nut_sidebar(at, "Xóa tất cả và làm lại")[0].click()
    at.run(timeout=30)
    _tim_nut_sidebar(at, "Xác nhận xóa tất cả")[0].click()
    at.run(timeout=30)
    assert not at.exception
    # File và thư mục ảnh tạm trên đĩa đã bị xóa
    assert not thu_muc_tam.exists()
    assert not duong_dan_anh.exists()
    # Dữ liệu phiên bị xóa sạch: ảnh tạm, kết quả, thông báo, form, ô tải ảnh
    assert at.session_state["anh_tam"] == []
    assert at.session_state["thu_muc_tam"] is None
    assert at.session_state["ket_qua"] is None
    assert at.session_state["thay_anh_dang_mo"] is None
    assert at.session_state["thong_bao_luu"] is None
    assert at.session_state["thong_bao_xem_lai"] is None
    assert at.session_state["thong_bao_chua_ro"] is None
    assert "phieu_ban_form" not in list(at.session_state.keys())
    assert [u.value for u in at.file_uploader] == [[]]
    # Giao diện về trạng thái ban đầu, không còn thẻ/tab/cảnh báo xác nhận
    assert len(at.metric) == 0
    # G13.02: chỉ còn 2 tab nhập ảnh, không còn tab kết quả
    assert len(at.tabs) == 2
    assert at.info[0].value == "Chưa chọn ảnh nào."
    assert not any("không thể hoàn tác" in str(w.value) for w in at.warning)
    assert len(_tim_nut_sidebar(at, "Xác nhận xóa tất cả")) == 0
    # Thanh trượt độ khắt khe OCR giữ nguyên giá trị người dùng đang chọn
    ds_slider_sau = [s for s in at.sidebar.slider if s.label == "Độ khắt khe OCR"]
    assert len(ds_slider_sau) == 1
    assert ds_slider_sau[0].value == 0.95


# G8.15: chỉ dọn thư mục tạm cũ đúng tiền tố ứng dụng, cũ hơn 24 giờ
def test_g8_15_don_thu_muc_tam_cu_dung_tien_to_va_do_tuoi(tmp_path):
    """Kiểm tra xóa thư mục idscancheck_ cũ, giữ thư mục mới/lạ/phiên hiện tại."""
    # Thư mục giả lập cũ 25 giờ, đúng tiền tố -> phải bị xóa
    thu_muc_cu = tmp_path / "idscancheck_cu"
    thu_muc_cu.mkdir()
    # Có file ảnh giả bên trong để chắc xóa cả cây thư mục
    (thu_muc_cu / "anh_tam.png").write_bytes(b"du-lieu-gia")
    # Thư mục đúng tiền tố nhưng còn mới -> giữ lại
    thu_muc_moi = tmp_path / "idscancheck_moi"
    thu_muc_moi.mkdir()
    # Thư mục đúng tiền tố nhưng là phiên đang chạy -> luôn giữ
    thu_muc_hien_tai = tmp_path / "idscancheck_hien_tai"
    thu_muc_hien_tai.mkdir()
    # Thư mục không có tiền tố ứng dụng -> tuyệt đối không xóa
    thu_muc_khac = tmp_path / "thu_muc_cua_ung_dung_khac"
    thu_muc_khac.mkdir()
    # File (không phải thư mục) trùng tiền tố -> không xóa
    tep_trung_tien_to = tmp_path / "idscancheck_tep.txt"
    tep_trung_tien_to.write_text("du-lieu-gia", encoding="utf-8")
    # Đặt thời điểm sửa đổi cũ 25 giờ cho các mục cần thử
    moc_cu = time.time() - 25 * 60 * 60
    for duong_dan in (thu_muc_cu, thu_muc_hien_tai, thu_muc_khac, tep_trung_tien_to):
        os.utime(duong_dan, (moc_cu, moc_cu))
    # Gọi hàm dọn với thư mục gốc giả và bảo vệ phiên hiện tại
    _don_thu_muc_tam_cu(
        thu_muc_goc=tmp_path,
        thoi_gian_giu_giay=24 * 60 * 60,
        thu_muc_hien_tai=thu_muc_hien_tai,
    )
    # Thư mục cũ đúng tiền tố bị xóa cả file bên trong
    assert not thu_muc_cu.exists()
    # Thư mục mới, phiên hiện tại, thư mục lạ và file đều được giữ nguyên
    assert thu_muc_moi.exists()
    assert thu_muc_hien_tai.exists()
    assert thu_muc_khac.exists()
    assert tep_trung_tien_to.exists()


# G8.15: khi mở ứng dụng sẽ tự dọn thư mục tạm cũ trong thư mục tạm hệ thống
def test_g8_15_khoi_dong_ung_dung_tu_don_thu_muc_tam_cu(
    mo_app, tmp_path, monkeypatch
):
    """Kiểm tra mở app lần đầu thì dọn thư mục cũ đúng tiền tố, giữ thư mục lạ."""
    # Giả lập thư mục tạm hệ thống bằng tmp_path
    import tempfile

    # Thư mục cũ đúng tiền tố ứng dụng -> cần bị xóa khi app khởi động
    thu_muc_cu = tmp_path / "idscancheck_cu"
    thu_muc_cu.mkdir()
    # Thư mục cũ nhưng không có tiền tố -> phải giữ
    thu_muc_khac = tmp_path / "khong_phai_cua_app"
    thu_muc_khac.mkdir()
    # Đặt mtime cũ hơn 24 giờ
    moc_cu = time.time() - 25 * 60 * 60
    for duong_dan in (thu_muc_cu, thu_muc_khac):
        os.utime(duong_dan, (moc_cu, moc_cu))
    # Trỏ tempfile.gettempdir về thư mục giả trước khi mở app
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    # Mở ứng dụng
    at = mo_app()
    assert not at.exception
    # Thư mục cũ đúng tiền tố đã bị dọn, thư mục lạ vẫn còn
    assert not thu_muc_cu.exists()
    assert thu_muc_khac.exists()


# G8.16: CSS giao diện dùng chung màu nhóm, bo góc và giữ nguyên nội dung chính
def test_g8_16_css_giao_dien_dung_mau_nhom_va_giu_noi_dung(mo_app):
    """Kiểm tra CSS trang trí đủ màu/selector, có bo góc và tab theo vị trí."""
    # Mở ứng dụng ở trạng thái ban đầu
    at = mo_app()
    assert not at.exception
    # Gộp toàn bộ CSS/markdown đang hiển thị
    css = "\n".join(str(khoi.value) for khoi in at.markdown)
    # Ba màu nhóm lấy đúng từ MAU_NHOM và gắn đúng khóa 3 thẻ
    for ma_nhom in ("chac_chan", "can_xem_lai", "chua_ro"):
        assert MAU_NHOM[ma_nhom] in css
        assert f"div.st-key-the_{ma_nhom}" in css
    # Có bo góc, viền ô kéo thả và ẩn menu mặc định
    assert "border-radius" in css
    assert "stFileUploaderDropzone" in css
    assert "#MainMenu" in css
    # Tab trang trí theo vị trí (chỉ là trang trí, không ảnh hưởng logic)
    assert 'button[data-baseweb="tab"]:nth-of-type(1)' in css
    assert 'button[data-baseweb="tab"]:nth-of-type(2)' in css
    assert 'button[data-baseweb="tab"]:nth-of-type(3)' in css
    # Nội dung chính và 3 bước hướng dẫn vẫn giữ nguyên
    assert at.title[0].value == "IDScanCheck"
    assert any(
        "Chắc chắn, Cần xem lại và Chưa rõ" in str(c.value)
        for c in at.caption
    )
    assert any("### 1. Tải ảnh" in str(m.value) for m in at.markdown)
    assert any("### 2. Kiểm tra kết quả" in str(m.value) for m in at.markdown)
    assert any("### 3. Tải kết quả" in str(m.value) for m in at.markdown)


# G8.17: thanh trượt ngưỡng tin cậy OCR ở sidebar đúng khoảng, mặc định và chú thích
def test_g8_17_thanh_truot_nguong_ocr_dung_khoang_va_chu_thich(mo_app):
    """Kiểm tra slider 0.5-0.95, mặc định 0.8, bước 0.05 và dòng chú thích."""
    # Mở ứng dụng ở trạng thái ban đầu
    at = mo_app()
    assert not at.exception
    # Tìm thanh trượt theo nhãn trong sidebar
    ds_slider = [s for s in at.sidebar.slider if s.label == "Độ khắt khe OCR"]
    assert len(ds_slider) == 1
    thanh_truot = ds_slider[0]
    # Kiểm tra khoảng, mặc định và bước nhảy đúng yêu cầu
    assert thanh_truot.min == 0.5
    assert thanh_truot.max == 0.95
    assert thanh_truot.value == 0.8
    assert thanh_truot.step == 0.05
    # Dòng chú thích phạm vi áp dụng nằm dưới thanh trượt
    assert any(
        str(c.value)
        == "Áp dụng cho lần trích xuất tiếp theo và các lần kiểm tra lại, không đổi kết quả đã có."
        for c in at.caption
    )


# G8.17: giá trị thanh trượt truyền vào pipeline, đổi thanh trượt không tự chạy lại
def test_g8_17_nguong_truyen_vao_pipeline_va_khong_doi_ket_qua_da_co(
    mo_app, monkeypatch
):
    """Kiểm tra ngưỡng đang chọn được truyền vào pipeline và kết quả cũ không đổi."""
    # Ghi lại các lần gọi pipeline để kiểm tra cấu hình nhận được
    ds_lan_goi = []

    # Pipeline giả ghi lại cấu hình và trả về một bản ghi Cần xem lại
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Ghi bản sao cấu hình và cờ AI của lần gọi
        ds_lan_goi.append(
            {
                "cau_hinh": dict(cau_hinh) if isinstance(cau_hinh, dict) else None,
                "dung_ai": dung_ai,
            }
        )
        # Lấy danh sách đường dẫn
        ds_duong_dan = list(danh_sach_duong_dan)
        # Tạo bản ghi giả Cần xem lại
        ban_ghi = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name,
            nguon="ocr",
            trang_thai="can_xem_lai",
            ly_do=[tao_ly_do("L06", "so_cccd", "Số CCCD sai")],
        )
        # Trả kết quả 3 nhóm
        return {"chac_chan": [], "can_xem_lai": [ban_ghi], "chua_ro": []}

    # Gắn pipeline giả trước khi mở ứng dụng
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng
    at = mo_app()
    # Đặt ngưỡng 0.95 rồi chọn ảnh và chạy trích xuất
    [s for s in at.sidebar.slider if s.label == "Độ khắt khe OCR"][0].set_value(0.95)
    at.file_uploader[0].set_value([("anh.jpg", b"noi-dung-anh", "image/jpeg")])
    at.run(timeout=30)
    [b for b in at.button if b.label == "Bắt đầu trích xuất"][0].click()
    at.run(timeout=30)
    assert not at.exception
    # Pipeline chỉ chạy 1 lần với đúng ngưỡng 0.95 và luôn tắt AI
    assert len(ds_lan_goi) == 1
    assert ds_lan_goi[0]["cau_hinh"]["nguong_tin_cay_ocr"] == pytest.approx(0.95)
    assert ds_lan_goi[0]["dung_ai"] is False
    # Lưu kết quả hiện có, kiểm tra số liệu 3 thẻ trước khi đổi thanh trượt
    ket_qua_truoc = at.session_state["ket_qua"]
    assert [str(m.value) for m in at.metric] == ["0", "1", "0"]
    # Kéo thanh trượt xuống 0.5 rồi chạy lại giao diện
    [s for s in at.sidebar.slider if s.label == "Độ khắt khe OCR"][0].set_value(0.5)
    at.run(timeout=30)
    assert not at.exception
    # Không tự chạy lại pipeline và không đổi kết quả đã có
    assert len(ds_lan_goi) == 1
    assert at.session_state["ket_qua"] is ket_qua_truoc
    assert [str(m.value) for m in at.metric] == ["0", "1", "0"]


# G8.17: ngưỡng OCR ảnh hưởng lý do L05 và phân loại khi kiểm tra lại
def test_g8_17_nguong_ocr_anh_huong_l05_va_kiem_tra_lai():
    """Ngưỡng cao sinh L05 cho OCR; cờ bat_ocr_tu_chac_chan=False vẫn giữ Cần xem lại."""
    # Hàm tạo bản ghi OCR hợp lệ, độ tin cậy 0.85
    def tao_ban_ghi_ocr():
        return BanGhi(
            ten_file="anh_ocr.jpg",
            so_cccd="001090000001",
            ho_ten="Nguyễn Văn An",
            ngay_sinh="15/03/1990",
            gioi_tinh="Nam",
            que_quan="Hà Nội",
            noi_thuong_tru="Số 1 đường Mẫu, Hà Nội",
            ngay_cap="01/01/2021",
            nguon="ocr",
            do_tin_cay=0.85,
            trang_thai="can_xem_lai",
        )

    # Ngưỡng 0.8 thấp hơn 0.85 nên không sinh L05
    ban_ghi_thap = tao_ban_ghi_ocr()
    ly_do_thap = thu_thap_ly_do(
        ban_ghi_thap, cau_hinh={**CAU_HINH, "nguong_tin_cay_ocr": 0.8}
    )
    assert not any(ly_do["ma"] == "L05" for ly_do in ly_do_thap)
    # Ngưỡng 0.95 cao hơn 0.85 nên sinh L05 cho các trường bắt buộc
    ban_ghi_cao = tao_ban_ghi_ocr()
    ly_do_cao = thu_thap_ly_do(
        ban_ghi_cao, cau_hinh={**CAU_HINH, "nguong_tin_cay_ocr": 0.95}
    )
    assert any(ly_do["ma"] == "L05" for ly_do in ly_do_cao)
    # Với cờ đã chốt bat_ocr_tu_chac_chan=False: OCR đạt ngưỡng vẫn Cần xem lại
    ban_ghi_co_dinh = tao_ban_ghi_ocr()
    cau_hinh_thap = {**CAU_HINH, "nguong_tin_cay_ocr": 0.5}
    thu_thap_ly_do(ban_ghi_co_dinh, cau_hinh=cau_hinh_thap)
    assert phan_loai(ban_ghi_co_dinh, cau_hinh=cau_hinh_thap) == "can_xem_lai"
    # Khi bật thử cờ trong cấu hình truyền vào: ngưỡng thấp lên Chắc chắn
    ban_ghi_mo = tao_ban_ghi_ocr()
    cau_hinh_mo = {
        **CAU_HINH,
        "nguong_tin_cay_ocr": 0.8,
        "bat_ocr_tu_chac_chan": True,
    }
    thu_thap_ly_do(ban_ghi_mo, cau_hinh=cau_hinh_mo)
    assert phan_loai(ban_ghi_mo, cau_hinh=cau_hinh_mo) == "chac_chan"
    # Cùng bản ghi nhưng ngưỡng cao 0.95 thì bị L05 và về Cần xem lại
    ban_ghi_kho = tao_ban_ghi_ocr()
    cau_hinh_kho = {
        **CAU_HINH,
        "nguong_tin_cay_ocr": 0.95,
        "bat_ocr_tu_chac_chan": True,
    }
    thu_thap_ly_do(ban_ghi_kho, cau_hinh=cau_hinh_kho)
    assert phan_loai(ban_ghi_kho, cau_hinh=cau_hinh_kho) == "can_xem_lai"
    # Kiểm tra lại qua app dùng đúng ngưỡng truyền vào: sửa form với ngưỡng 0.95 sinh L05
    ban_ghi_sua = tao_ban_ghi_ocr()
    ket_qua = {"chac_chan": [], "can_xem_lai": [ban_ghi_sua], "chua_ro": []}
    ket_qua_moi, co_doi = _ap_dung_form_can_xem_lai(
        ket_qua,
        ban_ghi_sua,
        {"ho_ten": "Nguyễn Văn Bình"},
        cau_hinh={**CAU_HINH, "nguong_tin_cay_ocr": 0.95},
    )
    assert co_doi is True
    assert any(ly_do["ma"] == "L05" for ly_do in ban_ghi_sua.ly_do)
    # Bản ghi vẫn ở nhóm Cần xem lại do còn lý do
    assert ban_ghi_sua in ket_qua_moi["can_xem_lai"]


# Tạo kết quả giả đủ 3 nhóm với tên file lấy đúng từ danh sách đường dẫn tạm
def _tao_ket_qua_gia_ba_nhom(ds_duong_dan):
    """Trả dict 3 nhóm: 1 Chắc chắn, 1 Cần xem lại và 1 Chưa rõ."""
    # Lấy danh sách đường dẫn tạm theo đúng thứ tự đầu vào
    ds = list(ds_duong_dan)
    # Bản ghi Chắc chắn dùng bộ dữ liệu mẫu hợp lệ
    ban_ghi_chac_chan = _tao_ban_ghi_chac_chan_mau(ten_file=Path(ds[0]).name)
    # Bản ghi Cần xem lại nguồn OCR, có lý do sai số CCCD
    ban_ghi_can_xem_lai = BanGhi(
        ten_file=Path(ds[1]).name,
        so_cccd="001090000002",
        ho_ten="Trần Thị Bình",
        ngay_sinh="02/02/1992",
        gioi_tinh="Nữ",
        que_quan="Thừa Thiên Huế",
        noi_thuong_tru="Số 2 đường Mẫu",
        ngay_cap="02/02/2022",
        ngay_het_han="02/02/2032",
        nguon="ocr",
        trang_thai="can_xem_lai",
        ly_do=[tao_ly_do("L06", "so_cccd", "Số CCCD sai")],
    )
    # Bản ghi Chưa rõ nguồn nhập tay, có lý do ảnh không đọc được
    ban_ghi_chua_ro = BanGhi(
        ten_file=Path(ds[2]).name,
        nguon="tay",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L02", None, "Không đọc được thông tin trên thẻ")],
    )
    # Trả về đúng cấu trúc 3 nhóm
    return {
        "chac_chan": [ban_ghi_chac_chan],
        "can_xem_lai": [ban_ghi_can_xem_lai],
        "chua_ro": [ban_ghi_chua_ro],
    }


# Pipeline giả trả về đúng kết quả mẫu 3 nhóm cho các ca G9.06–G9.07
def _pipeline_gia_ba_nhom(
    danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
):
    """Trả kết quả 3 nhóm với tên file tạm do app truyền vào."""
    # Gọi helper dùng chung, không đụng mạng hay dữ liệu thật
    return _tao_ket_qua_gia_ba_nhom(danh_sach_duong_dan)


# Tải lên số ảnh giả cần thiết rồi bấm nút trích xuất trong AppTest
def _tai_anh_gia_va_trich_xuat(at, so_anh=3):
    """Chọn ảnh giả, bấm Bắt đầu trích xuất và chạy lại giao diện."""
    # Tạo danh sách ảnh giả đúng số lượng pipeline giả cần
    ds_file = [
        (f"anh_gia_{so_thu}.jpg", f"noi-dung-{so_thu}".encode(), "image/jpeg")
        for so_thu in range(1, so_anh + 1)
    ]
    # Đưa ảnh vào ô tải lên rồi chạy lại để lưu tạm
    at.file_uploader[0].set_value(ds_file)
    at.run(timeout=30)
    # Tìm đúng nút bắt đầu trích xuất theo nhãn
    ds_nut = [b for b in at.button if b.label == "Bắt đầu trích xuất"]
    assert len(ds_nut) == 1
    # Bấm nút rồi chạy lại giao diện
    ds_nut[0].click()
    at.run(timeout=30)
    assert not at.exception


# Gom toàn bộ nội dung các dòng caption đang hiển thị để kiểm tra
def _ds_noi_dung_caption(at):
    """Trả danh sách chuỗi của các khối st.caption trên giao diện."""
    # Mỗi dòng caption tương ứng một chuỗi
    return [str(khoi.value) for khoi in at.caption]


# G9.06: giao diện có đủ chọn phạm vi, 2 nút tải và dòng lưu ý CSV đúng nguyên văn
def test_g9_06_giao_dien_co_chon_pham_vi_va_hai_nut_tai(mo_app, monkeypatch):
    """Kiểm tra 4 lựa chọn phạm vi, nút Excel/CSV và dòng lưu ý CSV."""
    # Gắn pipeline giả trả về đủ 3 nhóm
    monkeypatch.setattr(pipeline, "process_nhieu", _pipeline_gia_ba_nhom)
    # Mở app và chạy trích xuất với 3 ảnh giả
    at = mo_app()
    _tai_anh_gia_va_trich_xuat(at)
    # Có đúng một nhóm radio chọn phạm vi xuất
    assert len(at.radio) == 1
    assert at.radio[0].label == "Nhóm muốn xuất"
    # Đúng 4 lựa chọn theo thứ tự đã chốt
    assert at.radio[0].options == [
        "Tất cả các nhóm",
        "Chỉ Chắc chắn",
        "Chỉ Cần xem lại",
        "Chỉ Chưa rõ",
    ]
    # Có đúng 2 nút tải theo thứ tự Excel rồi CSV
    assert len(at.download_button) == 2
    assert [d.label for d in at.download_button] == [
        "Tải file Excel",
        "Tải file CSV",
    ]
    # Dòng lưu ý CSV nằm trong caption đúng nguyên văn yêu cầu
    assert (
        "CSV dùng để nhập vào phần mềm khác. Mở trực tiếp bằng Excel có thể "
        "mất số 0 đầu của số CCCD, nên dùng file Excel nếu cần xem."
    ) in _ds_noi_dung_caption(at)
    # Đang xuất cả 3 nhóm nên có cảnh báo bản ghi nghi ngờ
    assert any(
        "File sắp tải còn bản ghi chưa kiểm tra xong" in noi_dung
        for noi_dung in _ds_noi_dung_canh_bao(at)
    )
    # Chưa tick xác nhận thì cả 2 nút tải đều bị khóa
    assert [d.proto.disabled for d in at.download_button] == [True, True]


# G9.07: tick xác nhận mở khóa; đổi phạm vi tự bỏ tick và khóa nút lại
def test_g9_07_tick_xac_nhan_va_doi_pham_vi_tu_bo_tick(mo_app, monkeypatch):
    """Kiểm tra checkbox xác nhận và reset khi đổi phạm vi xuất."""
    # Gắn pipeline giả trả về đủ 3 nhóm
    monkeypatch.setattr(pipeline, "process_nhieu", _pipeline_gia_ba_nhom)
    # Mở app và chạy trích xuất với 3 ảnh giả
    at = mo_app()
    _tai_anh_gia_va_trich_xuat(at)
    # Ban đầu có checkbox xác nhận chưa tick và nút tải bị khóa
    assert len(at.checkbox) == 1
    assert at.checkbox[0].value is False
    assert [d.proto.disabled for d in at.download_button] == [True, True]
    # Tick xác nhận thì 2 nút tải được mở khóa
    at.checkbox[0].check()
    at.run(timeout=30)
    assert not at.exception
    assert at.checkbox[0].value is True
    assert [d.proto.disabled for d in at.download_button] == [False, False]
    # Đổi sang phạm vi Chỉ Cần xem lại thì checkbox tự bỏ tick và nút khóa lại
    at.radio[0].set_value("Chỉ Cần xem lại")
    at.run(timeout=30)
    assert not at.exception
    assert len(at.checkbox) == 1
    assert at.checkbox[0].value is False
    assert [d.proto.disabled for d in at.download_button] == [True, True]
    # Tick lại rồi đổi về Tất cả các nhóm cũng phải bỏ tick và khóa nút lại
    at.checkbox[0].check()
    at.run(timeout=30)
    assert [d.proto.disabled for d in at.download_button] == [False, False]
    at.radio[0].set_value("Tất cả các nhóm")
    at.run(timeout=30)
    assert not at.exception
    assert at.checkbox[0].value is False
    assert [d.proto.disabled for d in at.download_button] == [True, True]


# G9.07: đổi dữ liệu kết quả thì checkbox tự bỏ tick và nút tải khóa lại
def test_g9_07_doi_du_lieu_tu_bo_tick_va_khoa_nut(mo_app, monkeypatch):
    """Kiểm tra dấu vân tay dữ liệu reset xác nhận khi nội dung thay đổi."""
    # Gắn pipeline giả trả về đủ 3 nhóm
    monkeypatch.setattr(pipeline, "process_nhieu", _pipeline_gia_ba_nhom)
    # Mở app, chạy trích xuất và tick xác nhận để mở khóa nút tải
    at = mo_app()
    _tai_anh_gia_va_trich_xuat(at)
    at.checkbox[0].check()
    at.run(timeout=30)
    assert [d.proto.disabled for d in at.download_button] == [False, False]
    # Thay đổi dữ liệu của một bản ghi đang lưu trong kết quả
    ket_qua = at.session_state[KHOA_KET_QUA]
    ket_qua["can_xem_lai"][0].ho_ten = "Nguyễn Văn Đã Đổi"
    at.run(timeout=30)
    assert not at.exception
    # Vẫn còn bản ghi nghi ngờ nên checkbox còn hiện nhưng đã bị bỏ tick
    assert len(at.checkbox) == 1
    assert at.checkbox[0].value is False
    # Cả 2 nút tải bị khóa lại cho tới khi người dùng tick lại
    assert [d.proto.disabled for d in at.download_button] == [True, True]


# G9.07: cảnh báo/xác nhận chỉ tính dữ liệu xuất, nhóm khác chỉ nhắc nhẹ
def test_g9_07_canh_bao_va_nhac_nhe_tinh_dung_pham_vi_xuat(mo_app, monkeypatch):
    """Kiểm tra cảnh báo chặn, dòng nhắc nhẹ và phạm vi Chắc chắn sạch."""
    # Gắn pipeline giả trả về đủ 3 nhóm
    monkeypatch.setattr(pipeline, "process_nhieu", _pipeline_gia_ba_nhom)
    # Mở app và chạy trích xuất với 3 ảnh giả
    at = mo_app()
    _tai_anh_gia_va_trich_xuat(at)
    # Chọn Chỉ Cần xem lại: cảnh báo chỉ nêu Cần xem lại, không nêu Chưa rõ
    at.radio[0].set_value("Chỉ Cần xem lại")
    at.run(timeout=30)
    assert not at.exception
    ds_canh_bao = [
        noi_dung
        for noi_dung in _ds_noi_dung_canh_bao(at)
        if "File sắp tải" in noi_dung
    ]
    assert len(ds_canh_bao) == 1
    assert "Cần xem lại (1)" in ds_canh_bao[0]
    assert "Chưa rõ (1)" not in ds_canh_bao[0]
    # Nhóm Chưa rõ nằm ngoài file chỉ hiện dòng nhắc nhẹ
    ds_nhac_nhe = [
        noi_dung
        for noi_dung in _ds_noi_dung_caption(at)
        if noi_dung.startswith("Lưu ý: vẫn còn bản ghi")
    ]
    assert len(ds_nhac_nhe) == 1
    assert "Chưa rõ (1)" in ds_nhac_nhe[0]
    assert "Cần xem lại (1)" not in ds_nhac_nhe[0]
    # Có bản ghi nghi ngờ trong file nên vẫn phải tick mới tải được
    assert at.checkbox[0].value is False
    assert [d.proto.disabled for d in at.download_button] == [True, True]
    at.checkbox[0].check()
    at.run(timeout=30)
    assert [d.proto.disabled for d in at.download_button] == [False, False]
    # Chọn Chỉ Chưa rõ: cảnh báo chỉ nêu Chưa rõ, nhắc nhẹ chỉ nêu Cần xem lại
    at.radio[0].set_value("Chỉ Chưa rõ")
    at.run(timeout=30)
    assert not at.exception
    assert at.checkbox[0].value is False
    assert [d.proto.disabled for d in at.download_button] == [True, True]
    ds_canh_bao = [
        noi_dung
        for noi_dung in _ds_noi_dung_canh_bao(at)
        if "File sắp tải" in noi_dung
    ]
    assert len(ds_canh_bao) == 1
    assert "Chưa rõ (1)" in ds_canh_bao[0]
    assert "Cần xem lại (1)" not in ds_canh_bao[0]
    ds_nhac_nhe = [
        noi_dung
        for noi_dung in _ds_noi_dung_caption(at)
        if noi_dung.startswith("Lưu ý: vẫn còn bản ghi")
    ]
    assert len(ds_nhac_nhe) == 1
    assert "Cần xem lại (1)" in ds_nhac_nhe[0]
    assert "Chưa rõ (1)" not in ds_nhac_nhe[0]
    # Chọn Chỉ Chắc chắn: dữ liệu sạch nên không cảnh báo, không cần checkbox
    at.radio[0].set_value("Chỉ Chắc chắn")
    at.run(timeout=30)
    assert not at.exception
    assert len(at.checkbox) == 0
    assert not any(
        "File sắp tải" in noi_dung for noi_dung in _ds_noi_dung_canh_bao(at)
    )
    assert [d.proto.disabled for d in at.download_button] == [False, False]
    # Nhóm còn lại ngoài phạm vi vẫn được nhắc nhẹ nhưng không chặn tải
    ds_nhac_nhe = [
        noi_dung
        for noi_dung in _ds_noi_dung_caption(at)
        if noi_dung.startswith("Lưu ý: vẫn còn bản ghi")
    ]
    assert len(ds_nhac_nhe) == 1
    assert "Cần xem lại (1)" in ds_nhac_nhe[0]
    assert "Chưa rõ (1)" in ds_nhac_nhe[0]


# G9.07: phạm vi rỗng báo rõ và khóa cả 2 nút tải
def test_g9_07_pham_vi_rong_bao_va_khoa_nut(mo_app, monkeypatch):
    """Kiểm tra chọn nhóm không có bản ghi thì báo và khóa nút tải."""

    # Pipeline giả chỉ trả về một bản ghi Chắc chắn, hai nhóm còn lại rỗng
    def pipeline_chi_chac_chan(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy đường dẫn ảnh tạm đầu tiên
        ds = list(danh_sach_duong_dan)
        # Tạo đúng một bản ghi Chắc chắn gắn với tên file tạm
        ban_ghi = _tao_ban_ghi_chac_chan_mau(ten_file=Path(ds[0]).name)
        # Trả đúng 3 khóa nhóm, chỉ nhóm Chắc chắn có dữ liệu
        return {"chac_chan": [ban_ghi], "can_xem_lai": [], "chua_ro": []}

    # Gắn pipeline chỉ có Chắc chắn vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", pipeline_chi_chac_chan)
    # Mở app và trích xuất 1 ảnh giả
    at = mo_app()
    _tai_anh_gia_va_trich_xuat(at, so_anh=1)
    # Chỉ có Chắc chắn nên không cần xác nhận, không checkbox và tải được ngay
    assert len(at.checkbox) == 0
    assert [d.proto.disabled for d in at.download_button] == [False, False]
    assert not any(
        "File sắp tải" in noi_dung for noi_dung in _ds_noi_dung_canh_bao(at)
    )
    # Chọn nhóm Cần xem lại đang rỗng: báo đúng câu và khóa nút tải
    at.radio[0].set_value("Chỉ Cần xem lại")
    at.run(timeout=30)
    assert not at.exception
    assert any(
        "Chưa có bản ghi nào trong phạm vi đã chọn để xuất." in str(khoi.value)
        for khoi in at.info
    )
    assert len(at.checkbox) == 0
    assert [d.proto.disabled for d in at.download_button] == [True, True]
    # Không còn bản ghi nghi ngờ nào ngoài phạm vi nên không hiện nhắc nhẹ
    assert not any(
        noi_dung.startswith("Lưu ý: vẫn còn bản ghi")
        for noi_dung in _ds_noi_dung_caption(at)
    )
    # Chọn lại Tất cả các nhóm thì thông báo rỗng biến mất và tải được
    at.radio[0].set_value("Tất cả các nhóm")
    at.run(timeout=30)
    assert not at.exception
    assert [d.proto.disabled for d in at.download_button] == [False, False]
    assert not any(
        "Chưa có bản ghi nào trong phạm vi đã chọn để xuất." in str(khoi.value)
        for khoi in at.info
    )


# G9.06: xuất riêng một nhóm vẫn đủ 4 sheet và Tổng hợp chỉ đếm dữ liệu thực xuất
def test_g9_06_xuat_rieng_nhom_du_4_sheet_va_csv_theo_pham_vi():
    """Kiểm tra bytes Excel/CSV theo phạm vi Chỉ Cần xem lại."""
    # Chuẩn bị kết quả giả đủ 3 nhóm
    ket_qua = {
        "chac_chan": [_tao_ban_ghi_chac_chan_mau(ten_file="anh_cc.jpg")],
        "can_xem_lai": [
            BanGhi(
                ten_file="anh_cxl.jpg",
                so_cccd="001090000002",
                ho_ten="Trần Thị Bình",
                ngay_sinh="02/02/1992",
                gioi_tinh="Nữ",
                que_quan="Thừa Thiên Huế",
                noi_thuong_tru="Số 2 đường Mẫu",
                ngay_cap="02/02/2022",
                ngay_het_han="02/02/2032",
                nguon="ocr",
                trang_thai="can_xem_lai",
                ly_do=[tao_ly_do("L06", "so_cccd", "Số CCCD sai")],
            )
        ],
        "chua_ro": [
            BanGhi(
                ten_file="anh_cr.jpg",
                nguon="tay",
                trang_thai="chua_ro",
                ly_do=[tao_ly_do("L02", None, "Không đọc được")],
            )
        ],
    }
    # Tạo nội dung Excel chỉ cho phạm vi Cần xem lại
    du_lieu_excel = _tao_du_lieu_tai(
        ket_qua, PHAM_VI_XUAT_CAN_XEM_LAI, "excel"
    )
    # Đọc lại trực tiếp từ bộ nhớ, không ghi file ra đĩa
    wb = load_workbook(io.BytesIO(du_lieu_excel))
    # Vẫn đủ 4 sheet đúng thứ tự
    assert wb.sheetnames == ["Tổng hợp", "Chắc chắn", "Cần xem lại", "Chưa rõ"]
    # Đọc bảng Tổng hợp: chỉ đếm dữ liệu thực xuất
    cac_dong_tong_hop = [
        [o.value for o in dong]
        for dong in wb["Tổng hợp"].iter_rows(min_row=2, max_row=5, max_col=2)
    ]
    assert cac_dong_tong_hop == [
        ["Chắc chắn", 0],
        ["Cần xem lại", 1],
        ["Chưa rõ", 0],
        ["Tổng cộng", 1],
    ]
    # Hai sheet nhóm không chọn chỉ có dòng tiêu đề
    assert wb["Chắc chắn"].max_row == 1
    assert wb["Chưa rõ"].max_row == 1
    # Sheet Cần xem lại có đúng 1 dòng dữ liệu của bản ghi được chọn
    assert wb["Cần xem lại"].max_row == 2
    # Cột 1 là Loại giấy tờ, cột 2 là Số CCCD, cột 3 là Họ và tên
    assert wb["Cần xem lại"].cell(row=2, column=1).value == "CCCD"
    assert wb["Cần xem lại"].cell(row=2, column=2).value == "001090000002"
    assert wb["Cần xem lại"].cell(row=2, column=3).value == "Trần Thị Bình"
    wb.close()
    # Tạo nội dung CSV cùng phạm vi: có BOM và chỉ chứa đúng nhóm Cần xem lại
    du_lieu_csv = _tao_du_lieu_tai(ket_qua, PHAM_VI_XUAT_CAN_XEM_LAI, "csv")
    assert du_lieu_csv[:3] == b"\xef\xbb\xbf"
    cac_dong_csv = list(
        csv.DictReader(
            io.StringIO(du_lieu_csv.decode("utf-8-sig")), delimiter=";"
        )
    )
    assert len(cac_dong_csv) == 1
    assert cac_dong_csv[0]["Nhóm"] == "Cần xem lại"
    assert cac_dong_csv[0]["Họ và tên"] == "Trần Thị Bình"
    assert cac_dong_csv[0]["Ngày sinh"] == "02/02/1992"


# G9.06: tên file tải đúng mẫu ket_qua_YYYYMMDD_HHMMSS.xlsx/.csv
def test_g9_06_ten_file_tai_dung_mau_ngay_gio():
    """Kiểm tra tên file Excel/CSV theo mốc thời gian đến từng giây."""
    # Mốc giả cố định ngày 25/12/2026 giờ 10:11:12
    moc = "20261225_101112"
    # Tên Excel đúng mẫu
    assert _tao_ten_file_tai(".xlsx", moc) == "ket_qua_20261225_101112.xlsx"
    # Tên CSV đúng mẫu, tự thêm dấu chấm nếu thiếu
    assert _tao_ten_file_tai("csv", moc) == "ket_qua_20261225_101112.csv"
    # Không truyền mốc thời gian vẫn đúng mẫu ngày giờ hiện tại
    assert re.fullmatch(
        r"ket_qua_\d{8}_\d{6}\.xlsx", _tao_ten_file_tai()
    )


# G9.06: lỗi tạo file báo câu thân thiện, không làm sập app và khóa nút lỗi
def test_g9_06_loi_tao_file_bao_than_thien_va_khoa_nut(mo_app, monkeypatch):
    """Kiểm tra lỗi tạo Excel/CSV không lộ chi tiết kỹ thuật và khóa nút."""

    # Hàm tạo Excel giả luôn ném lỗi có chi tiết kỹ thuật
    def tao_bytes_excel_loi(*args, **kwargs):
        # Ném lỗi chứa chuỗi kỹ thuật để kiểm tra app không hiển thị ra
        raise RuntimeError("chi_tiet_ky_thuat_excel")

    # Hàm tạo CSV giả luôn ném lỗi có chi tiết kỹ thuật
    def tao_bytes_csv_loi(*args, **kwargs):
        # Ném lỗi chứa chuỗi kỹ thuật để kiểm tra app không hiển thị ra
        raise RuntimeError("chi_tiet_ky_thuat_csv")

    # Thay 2 hàm tạo bytes trong core.exporter bằng bản luôn lỗi
    monkeypatch.setattr(exporter, "tao_bytes_excel", tao_bytes_excel_loi)
    monkeypatch.setattr(exporter, "tao_bytes_csv", tao_bytes_csv_loi)
    # Gắn pipeline giả trả về đủ 3 nhóm
    monkeypatch.setattr(pipeline, "process_nhieu", _pipeline_gia_ba_nhom)
    # Mở app, trích xuất rồi tick xác nhận để kích hoạt tạo file
    at = mo_app()
    _tai_anh_gia_va_trich_xuat(at)
    at.checkbox[0].check()
    at.run(timeout=30)
    # Lỗi được app tự bắt nên không có ngoại lệ lọt ra giao diện
    assert not at.exception
    # Hai thông báo lỗi thân thiện xuất hiện tương ứng từng loại file
    ds_loi = [str(khoi.value) for khoi in at.error]
    assert "Có lỗi khi tạo file Excel để tải, hãy thử lại." in ds_loi
    assert "Có lỗi khi tạo file CSV để tải, hãy thử lại." in ds_loi
    # Không lộ chi tiết kỹ thuật trong thông báo lỗi
    assert not any("chi_tiet_ky_thuat" in noi_dung for noi_dung in ds_loi)
    # Cả 2 nút tải bị khóa vì không tạo được file
    assert [d.proto.disabled for d in at.download_button] == [True, True]

# G11.01: file không hợp lệ không để lại thư mục tạm rỗng trên ổ đĩa
def test_g11_01_file_khong_hop_le_xoa_thu_muc_tam_rong(mo_app):
    """Kiểm tra chọn toàn file sai loại thì thư mục tạm vừa tạo bị xóa ngay."""
    # Mở ứng dụng ở trạng thái ban đầu
    at = mo_app()
    # Chọn một file sai loại duy nhất
    at.file_uploader[0].set_value([("sai.txt", b"abc", "text/plain")])
    # Chạy lại để xử lý danh sách file
    at.run(timeout=30)
    # Không phát sinh lỗi giao diện
    assert not at.exception
    # Không có ảnh tạm nào được chấp nhận
    assert at.session_state["anh_tam"] == []
    # Thư mục tạm rỗng đã bị xóa và bỏ tham chiếu khỏi phiên
    assert at.session_state["thu_muc_tam"] is None


# G11.01: phiên đang mở cập nhật mtime thư mục tạm để tab khác không dọn nhầm
def test_g11_01_rerun_cap_nhat_mtime_thu_muc_tam_dang_dung(mo_app):
    """Kiểm tra mỗi lần rerun thì mtime thư mục tạm được làm mới."""
    # Mở ứng dụng và lưu tạm một ảnh hợp lệ
    at = mo_app()
    at.file_uploader[0].set_value([("anh.jpg", b"noi-dung", "image/jpeg")])
    at.run(timeout=30)
    # Lấy thư mục tạm của phiên
    thu_muc = Path(at.session_state["thu_muc_tam"])
    assert thu_muc.is_dir()
    # Giả lập thư mục tạm đã cũ 30 giờ (quá mốc 24 giờ)
    moc_cu = time.time() - 30 * 60 * 60
    os.utime(thu_muc, (moc_cu, moc_cu))
    # Chạy lại giao diện mà không đổi danh sách file
    at.run(timeout=30)
    # Không phát sinh lỗi
    assert not at.exception
    # mtime được làm mới về thời điểm hiện tại để không bị tab khác xóa nhầm
    assert thu_muc.stat().st_mtime > moc_cu + 60 * 60


# G11.02: bảng đang che không bao giờ ghi đè số CCCD thật kể cả khi sắp xếp
def test_g11_02_bang_che_khong_ghi_de_cccd_khi_sap_xep_va_sua_truong_khac():
    """Kiểm tra sửa cột khác trên bảng đã che, kể cả bảng bị đảo dòng."""
    # Hai bản ghi Chắc chắn giả với số CCCD khác nhau
    ban_ghi_a = _tao_ban_ghi_chac_chan_mau(
        "anh_mot.jpg", "001090000001", "Nguyễn Văn An"
    )
    ban_ghi_b = _tao_ban_ghi_chac_chan_mau(
        "anh_hai.jpg", "001090000002", "Trần Văn Bình"
    )
    # Kết quả ban đầu có 2 bản ghi ở nhóm Chắc chắn
    ket_qua = {
        "chac_chan": [ban_ghi_a, ban_ghi_b],
        "can_xem_lai": [],
        "chua_ro": [],
    }
    # Cấp mã định danh cho từng bản ghi
    bang_ma = _dam_bao_ma_ban_ghi(ket_qua)
    # Tạo bảng ở chế độ đang che số CCCD
    bang_che = _tao_bang_chac_chan(
        ket_qua["chac_chan"], bang_ma, che_so_cccd=True
    )
    # Cột Số CCCD chỉ còn 4 số cuối, các cột khác giữ nguyên
    assert list(bang_che["Số CCCD"]) == ["********0001", "********0002"]
    assert list(bang_che["Họ và tên"]) == ["Nguyễn Văn An", "Trần Văn Bình"]
    # Đảo thứ tự dòng (mô phỏng người dùng sắp xếp bảng) nhưng không sửa gì
    bang_dao = bang_che.iloc[::-1].reset_index(drop=True)
    ket_qua_dao, so_dong_dao = _ap_dung_sua_bang_chac_chan(
        ket_qua, bang_dao, bang_ma, che_so_cccd=True
    )
    # Không có thay đổi nào và CCCD thật không bị ghi đè bởi chuỗi đã che
    assert so_dong_dao == 0
    assert ket_qua_dao is ket_qua
    assert ban_ghi_a.so_cccd == "001090000001"
    assert ban_ghi_b.so_cccd == "001090000002"
    # Đảo dòng, sửa họ tên của A và cố tình gửi giá trị lạ vào cột Số CCCD
    bang_sua = bang_che.iloc[::-1].reset_index(drop=True).copy()
    ma_a = bang_ma[id(ban_ghi_a)]
    dong_a = bang_sua.index[bang_sua[COT_MA_BAN_GHI] == ma_a][0]
    bang_sua.loc[dong_a, "Họ và tên"] = "Nguyễn Văn An Sửa"
    bang_sua["Số CCCD"] = "999999999999"
    # Áp dụng sửa trong trạng thái bảng đang che
    ket_qua_moi, so_dong = _ap_dung_sua_bang_chac_chan(
        ket_qua, bang_sua, bang_ma, che_so_cccd=True
    )
    # Đúng 1 bản ghi đổi, ghép theo mã chứ không theo vị trí dòng
    assert so_dong == 1
    assert ban_ghi_a.ho_ten == "Nguyễn Văn An Sửa"
    assert ban_ghi_b.ho_ten == "Trần Văn Bình"
    # Số CCCD thật của cả 2 bản ghi vẫn nguyên vẹn
    assert ban_ghi_a.so_cccd == "001090000001"
    assert ban_ghi_b.so_cccd == "001090000002"
    # A rời Chắc chắn do dữ liệu sửa tay chưa xác nhận, B vẫn ở Chắc chắn
    assert ban_ghi_a not in ket_qua_moi["chac_chan"]
    assert ban_ghi_b in ket_qua_moi["chac_chan"]
    # Phòng thủ thêm: dù cờ che tắt, giá trị chứa dấu * cũng không ghi đè CCCD
    # Tạo lại bảng từ dữ liệu hiện tại để không lẫn thay đổi họ tên vừa lưu ở trên
    bang_sao = _tao_bang_chac_chan(
        ket_qua["chac_chan"], bang_ma, che_so_cccd=True
    )
    ket_qua_sao, so_dong_sao = _ap_dung_sua_bang_chac_chan(
        ket_qua, bang_sao, bang_ma
    )
    assert so_dong_sao == 0
    assert ket_qua_sao is ket_qua
    assert ban_ghi_a.so_cccd == "001090000001"
    assert ban_ghi_b.so_cccd == "001090000002"


# G11.02: AppTest mặc định che bảng Chắc chắn, toggle xem đầy đủ và form vẫn đủ
def test_g11_02_apptest_toggle_che_bang_va_form_van_hien_day_du(
    mo_app, monkeypatch
):
    """Kiểm tra bảng Chắc chắn che mặc định, mở khóa xem đủ bằng toggle."""

    # Pipeline giả trả về đủ 3 nhóm, mỗi nhóm một bản ghi
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy danh sách đường dẫn ảnh tạm
        ds_duong_dan = list(danh_sach_duong_dan)
        # Bản ghi Chắc chắn hợp lệ
        ban_ghi_chac = _tao_ban_ghi_chac_chan_mau(
            Path(ds_duong_dan[0]).name, "001090000001", "Nguyễn Văn An"
        )
        # Bản ghi Cần xem lại do lỗi mềm số CCCD
        ban_ghi_xem = _tao_ban_ghi_chac_chan_mau(
            Path(ds_duong_dan[1]).name, "001090000002", "Trần Thị Bình"
        )
        ban_ghi_xem.trang_thai = "can_xem_lai"
        ban_ghi_xem.ly_do = [
            tao_ly_do("L06", "so_cccd", "Số CCCD chưa chắc chắn")
        ]
        # Bản ghi Chưa rõ không đọc được thông tin
        ban_ghi_ro = BanGhi(
            ten_file=Path(ds_duong_dan[2]).name,
            so_cccd="001090000003",
            ho_ten="Lê Văn Cường",
            ngay_sinh="02/02/1992",
            trang_thai="chua_ro",
            ly_do=[tao_ly_do("L02", None, "Không đọc được thông tin trên thẻ")],
        )
        # Trả về đúng 3 nhóm
        return {
            "chac_chan": [ban_ghi_chac],
            "can_xem_lai": [ban_ghi_xem],
            "chua_ro": [ban_ghi_ro],
        }

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở app, tải 3 ảnh giả và bắt đầu trích xuất
    at = mo_app()
    _tai_anh_gia_va_trich_xuat(at)
    # Không phát sinh lỗi giao diện
    assert not at.exception
    # Có đúng một toggle che số CCCD, đang bật mặc định
    assert len(at.toggle) == 1
    assert at.toggle[0].label == "Che số CCCD trên bảng (chỉ hiện 4 số cuối)"
    assert at.toggle[0].value is True
    # Bảng Chắc chắn đang che, chỉ còn 4 số cuối của CCCD
    bang = at.dataframe[0]
    assert bang.value.iloc[0]["Số CCCD"] == "********0001"
    # Cột Số CCCD đang bị khóa khi che
    cau_hinh_cot = json.loads(bang.proto.columns)
    assert cau_hinh_cot[COT_DU_LIEU_BANG["so_cccd"]].get("disabled") is True
    # Form Cần xem lại vẫn hiển thị đầy đủ số CCCD
    o_so_cccd_xem = [
        o for o in at.tabs[3].text_input if (o.key or "").endswith("_so_cccd")
    ][0]
    assert o_so_cccd_xem.value == "001090000002"
    # Form Chưa rõ vẫn hiển thị đầy đủ số CCCD
    o_so_cccd_ro = [
        o for o in at.tabs[4].text_input if o.label == "Số CCCD"
    ][0]
    assert o_so_cccd_ro.value == "001090000003"
    # Người dùng bỏ chọn toggle để xem đầy đủ số CCCD trên cả bảng
    at.toggle[0].set_value(False)
    at.run(timeout=30)
    # Không phát sinh lỗi giao diện
    assert not at.exception
    # Toggle đang tắt và bảng hiện đầy đủ số CCCD
    assert at.toggle[0].value is False
    bang_mo = at.dataframe[0]
    assert bang_mo.value.iloc[0]["Số CCCD"] == "001090000001"
    # Cột Số CCCD được mở khóa để có thể sửa khi xem đầy đủ
    cau_hinh_mo = json.loads(bang_mo.proto.columns)
    assert cau_hinh_mo[COT_DU_LIEU_BANG["so_cccd"]].get("disabled") is not True
    # Form Cần xem lại và Chưa rõ vẫn giữ số CCCD đầy đủ
    o_so_cccd_xem = [
        o for o in at.tabs[3].text_input if (o.key or "").endswith("_so_cccd")
    ][0]
    assert o_so_cccd_xem.value == "001090000002"
    o_so_cccd_ro = [
        o for o in at.tabs[4].text_input if o.label == "Số CCCD"
    ][0]
    assert o_so_cccd_ro.value == "001090000003"
    # Bật lại toggle thì bảng quay về trạng thái che
    at.toggle[0].set_value(True)
    at.run(timeout=30)
    assert not at.exception
    assert at.dataframe[0].value.iloc[0]["Số CCCD"] == "********0001"


# G11.02: bắt đầu lô mới hoặc đổi danh sách ảnh thì mặc định che lại
def test_g11_02_apptest_lo_moi_mac_dinh_che_lai(mo_app, monkeypatch):
    """Kiểm tra toggle xem đầy đủ tự bật lại chế độ che khi bắt đầu lô mới."""

    # Pipeline giả luôn trả về một bản ghi Chắc chắn với dữ liệu giả
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm đầu tiên
        ten_file = Path(list(danh_sach_duong_dan)[0]).name
        # Tạo bản ghi Chắc chắn hợp lệ
        ban_ghi = _tao_ban_ghi_chac_chan_mau(ten_file)
        # Trả về nhóm Chắc chắn
        return {"chac_chan": [ban_ghi], "can_xem_lai": [], "chua_ro": []}

    # Gắn pipeline giả vào module core.pipeline
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và tải ảnh đầu tiên
    at = mo_app()
    at.file_uploader[0].set_value([("anh_mot.jpg", b"noi-dung", "image/jpeg")])
    at.run(timeout=30)
    # Bấm bắt đầu trích xuất rồi chạy lại
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    # Không phát sinh lỗi và bảng đang che mặc định
    assert not at.exception
    assert at.toggle[0].value is True
    assert at.dataframe[0].value.iloc[0]["Số CCCD"] == "********0001"
    # Người dùng bỏ che để xem đầy đủ
    at.toggle[0].set_value(False)
    at.run(timeout=30)
    assert at.toggle[0].value is False
    # Bấm Bắt đầu trích xuất lần nữa trên cùng danh sách: coi như lô mới
    [b for b in at.button if b.label == "Bắt đầu trích xuất"][0].click()
    at.run(timeout=30)
    # Không phát sinh lỗi và bảng tự quay về che mặc định
    assert not at.exception
    assert at.toggle[0].value is True
    assert at.dataframe[0].value.iloc[0]["Số CCCD"] == "********0001"
    # Lại bỏ che rồi đổi sang danh sách ảnh khác
    at.toggle[0].set_value(False)
    at.run(timeout=30)
    assert at.toggle[0].value is False
    at.file_uploader[0].set_value([("anh_hai.png", b"noi-dung-2", "image/png")])
    at.run(timeout=30)
    # Bắt đầu trích xuất lô ảnh mới
    [b for b in at.button if b.label == "Bắt đầu trích xuất"][0].click()
    at.run(timeout=30)
    # Không phát sinh lỗi và bảng lại che số CCCD
    assert not at.exception
    assert at.toggle[0].value is True
    assert at.dataframe[0].value.iloc[0]["Số CCCD"] == "********0001"


# G13.01: chỉ ô tải nhiều file nhận PDF; Thay ảnh vẫn chỉ nhận ảnh
def test_g13_01_kiem_tra_file_cho_phep_pdf_chi_o_upload_nhieu():
    """_kiem_tra_file cho phép PDF khi bật cờ, mặc định vẫn từ chối PDF."""
    # Luồng Thay ảnh (mặc định): PDF bị từ chối với câu cũ
    assert app_module._kiem_tra_file("ho_so.pdf", 100) == [
        "chỉ nhận ảnh JPG, JPEG hoặc PNG"
    ]
    # Ô tải nhiều file: PDF hợp lệ (không phân biệt hoa/thường đuôi)
    assert app_module._kiem_tra_file("ho_so.pdf", 100, cho_phep_pdf=True) == []
    assert app_module._kiem_tra_file("HO_SO.PDF", 100, cho_phep_pdf=True) == []
    # Ảnh vẫn hợp lệ bình thường khi bật cờ PDF
    assert app_module._kiem_tra_file("anh.jpg", 100, cho_phep_pdf=True) == []
    # File sai định dạng báo đúng câu mới của ô tải nhiều file
    assert app_module._kiem_tra_file("sai.txt", 100, cho_phep_pdf=True) == [
        "chỉ nhận ảnh JPG, JPEG, PNG hoặc PDF"
    ]
    # PDF quá dung lượng vẫn bị từ chối kèm lý do MB
    ly_do = app_module._kiem_tra_file(
        "ho_so.pdf", DUNG_LUONG_TOI_DA_BYTE + 1, cho_phep_pdf=True
    )
    assert len(ly_do) == 1
    assert "vượt quá 5 MB" in ly_do[0]


# G13.01: tải PDF nhiều trang -> mỗi trang thành PNG tạm, tên gốc có số trang
def test_g13_01_tai_pdf_nhieu_trang_luu_thanh_cac_trang_png_tam(mo_app, tmp_path):
    """Upload PDF 2 trang: lưu 2 PNG tạm, tên gốc dạng 'tên.pdf - trang k'."""
    # Tạo PDF 2 trang giả
    pdf_bytes = tao_pdf_nhieu_trang(tmp_path / "nguon.pdf", 2).read_bytes()
    # Mở ứng dụng và kiểm tra gợi ý ô tải file nêu PDF, giới hạn trang và thời gian
    at = mo_app()
    help_upload = at.file_uploader[0].proto.help
    assert "JPG, JPEG, PNG hoặc PDF" in help_upload
    assert f"tối đa {SO_TRANG_PDF_TOI_DA} trang" in help_upload
    assert "7–8 giây" in help_upload
    # Tải PDF lên ô tải nhiều file
    at.file_uploader[0].set_value(
        [("ho_so.pdf", pdf_bytes, "application/pdf")]
    )
    at.run(timeout=30)
    assert not at.exception
    # Báo đủ 2 trang hợp lệ
    assert at.success[0].value == "Đã chọn 2 ảnh hợp lệ và lưu tạm xong."
    ds_muc = at.session_state["anh_tam"]
    # Mỗi trang là một mục với tên gốc kèm số trang
    assert [muc["ten_goc"] for muc in ds_muc] == [
        "ho_so.pdf - trang 1",
        "ho_so.pdf - trang 2",
    ]
    # Thư mục tạm chỉ chứa 2 file PNG, không còn file PDF gốc
    thu_muc = Path(at.session_state["thu_muc_tam"])
    ds_file_tam = sorted(thu_muc.iterdir())
    assert sorted(Path(muc["duong_dan_tam"]).name for muc in ds_muc) == [
        p.name for p in ds_file_tam
    ]
    assert len(ds_file_tam) == 2
    for duong_dan_png in ds_file_tam:
        assert duong_dan_png.suffix.lower() == ".png"
        assert duong_dan_png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    for muc in ds_muc:
        assert muc["kich_thuoc"] > 0


# G13.01: PDF hỏng/có mật khẩu/quá trang bị bỏ qua kèm cảnh báo tiếng Việt
def test_g13_01_tai_pdf_loi_bao_tieng_viet_va_khong_de_file_tam(
    mo_app, tmp_path
):
    """PDF hỏng, mật khẩu, quá 10 trang: bỏ qua, cảnh báo rõ, không để file tạm."""
    # Nội dung PDF hỏng và PDF có mật khẩu/quá số trang giả
    pdf_hong = b"day khong phai file pdf"
    pdf_mat_khau = tao_pdf_mat_khau(
        tmp_path / "nguon_mat_khau.pdf", mat_khau="matkhau"
    ).read_bytes()
    pdf_qua_trang = tao_pdf_nhieu_trang(
        tmp_path / "nguon_qua_trang.pdf", SO_TRANG_PDF_TOI_DA + 1
    ).read_bytes()
    # Mở ứng dụng và tải cả 3 file lỗi cùng lúc
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("hong.pdf", pdf_hong, "application/pdf"),
            ("mat_khau.pdf", pdf_mat_khau, "application/pdf"),
            ("qua_trang.pdf", pdf_qua_trang, "application/pdf"),
        ]
    )
    at.run(timeout=30)
    assert not at.exception
    # Không có file tạm nào được lưu và thư mục tạm được dọn
    assert at.session_state["anh_tam"] == []
    assert at.session_state["thu_muc_tam"] is None
    # Thông báo tổng: 0 hợp lệ, 3 bị bỏ qua
    assert _co_thong_bao(at, "Đã chọn 3 ảnh: 0 ảnh hợp lệ, 3 ảnh bị bỏ qua.")
    # Cảnh báo tiếng Việt rõ từng file, không lộ chi tiết kỹ thuật
    assert len(at.warning) == 1
    canh_bao = at.warning[0].value
    assert "hong.pdf: không đọc được file PDF" in canh_bao
    assert "mat_khau.pdf: không đọc được file PDF" in canh_bao
    assert (
        f"qua_trang.pdf: file PDF có nhiều hơn {SO_TRANG_PDF_TOI_DA} trang"
        in canh_bao
    )
    assert "PdfiumError" not in canh_bao


# G13.01: trộn ảnh hợp lệ với PDF hỏng vẫn giữ ảnh, không để lại file PDF tạm
def test_g13_01_tron_anh_hop_le_voi_pdf_hong_khong_de_pdf_tam(mo_app):
    """Upload ảnh hợp lệ + PDF hỏng: chỉ lưu ảnh, thư mục tạm không có file PDF."""
    # Mở ứng dụng và tải 1 ảnh hợp lệ cùng 1 PDF hỏng
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("ok.jpg", b"noi-dung-anh", "image/jpeg"),
            ("hong.pdf", b"khong phai pdf", "application/pdf"),
        ]
    )
    at.run(timeout=30)
    assert not at.exception
    # Chỉ ảnh hợp lệ được lưu tạm với tên gốc ban đầu
    ds_muc = at.session_state["anh_tam"]
    assert len(ds_muc) == 1
    assert ds_muc[0]["ten_goc"] == "ok.jpg"
    # Cảnh báo nêu đúng PDF bị bỏ qua
    canh_bao = at.warning[0].value
    assert "hong.pdf: không đọc được file PDF" in canh_bao
    # Thư mục tạm chỉ còn đúng file ảnh, không có PDF/PNG tạm nào khác
    thu_muc = Path(at.session_state["thu_muc_tam"])
    assert [p.name for p in thu_muc.iterdir()] == ["001_ok.jpg"]


# G13.01: render PDF ném lỗi bất ngờ thì finally vẫn xóa PDF gốc tạm
def test_g13_01_pdf_render_loi_bat_ngo_van_xoa_pdf_tam(mo_app, tmp_path, monkeypatch):
    """pdf_thanh_anh ném lỗi: vẫn dọn PDF tạm, ảnh hợp lệ khác không bị ảnh hưởng."""
    # Nội dung PDF 2 trang giả
    pdf_bytes = tao_pdf_nhieu_trang(tmp_path / "nguon.pdf", 2).read_bytes()

    # Hàm chuyển PDF giả lập ném lỗi bất ngờ
    def _render_loi(duong_dan):
        raise RuntimeError("loi render gia lap")

    # Gắn hàm chuyển PDF lỗi vào module gốc để app dùng khi chạy lại script
    from core import pdf_io

    monkeypatch.setattr(pdf_io, "pdf_thanh_anh", _render_loi)
    # Mở ứng dụng, tải ảnh hợp lệ trước rồi PDF lỗi
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("ok.jpg", b"noi-dung-anh", "image/jpeg"),
            ("loi.pdf", pdf_bytes, "application/pdf"),
        ]
    )
    at.run(timeout=30)
    assert not at.exception
    # Ảnh hợp lệ vẫn được lưu, PDF lỗi bị bỏ qua kèm cảnh báo
    assert [muc["ten_goc"] for muc in at.session_state["anh_tam"]] == ["ok.jpg"]
    assert "loi.pdf: không đọc được file PDF" in at.warning[0].value
    # PDF tạm đã bị xóa trong finally: thư mục chỉ còn file ảnh
    thu_muc = Path(at.session_state["thu_muc_tam"])
    assert [p.name for p in thu_muc.iterdir()] == ["001_ok.jpg"]


# G13.01: ghi PNG trang PDF lỗi giữa chừng -> dọn các trang đã ghi dở
def test_g13_01_ghi_png_loi_giua_chung_don_trang_do_dang(
    mo_app, tmp_path, monkeypatch
):
    """Trang 1 ghi được, trang 2 lỗi: xóa trang 1 đã ghi, không để file rác."""
    # PDF 2 trang giả
    pdf_bytes = tao_pdf_nhieu_trang(tmp_path / "ba_trang.pdf", 2).read_bytes()
    # Hàm ghi PNG gốc và bộ đếm số lần gọi
    ghi_png_goc = app_module.ghi_anh_png
    cac_lan_ghi = []
    thu_muc_pdf = []

    # Hàm ghi giả: lần đầu ghi thật, từ lần hai trả False
    def _ghi_loi_trang_hai(duong_dan, anh):
        # Ghi nhận lời gọi và thư mục chứa PNG tạm
        cac_lan_ghi.append(Path(duong_dan))
        if not thu_muc_pdf:
            thu_muc_pdf.append(Path(duong_dan).parent)
        # Trang thứ hai trở đi giả lập ghi thất bại
        if len(cac_lan_ghi) >= 2:
            return False
        # Trang đầu ghi bình thường bằng hàm gốc
        return ghi_png_goc(duong_dan, anh)

    # Gắn hàm ghi PNG giả vào module gốc để app dùng khi chạy lại script
    from core import image_io

    monkeypatch.setattr(image_io, "ghi_anh_png", _ghi_loi_trang_hai)
    # Mở ứng dụng, tải ảnh hợp lệ trước rồi PDF 2 trang
    at = mo_app()
    at.file_uploader[0].set_value(
        [
            ("ok.jpg", b"noi-dung-anh", "image/jpeg"),
            ("ba_trang.pdf", pdf_bytes, "application/pdf"),
        ]
    )
    at.run(timeout=30)
    assert not at.exception
    # Chỉ ảnh hợp lệ được giữ; PDF bị bỏ qua kèm cảnh báo rõ
    assert [muc["ten_goc"] for muc in at.session_state["anh_tam"]] == ["ok.jpg"]
    assert "ba_trang.pdf: không lưu được ảnh tạm từ PDF" in at.warning[0].value
    # Đã thử ghi trang 1 rồi thất bại ở trang 2
    assert len(cac_lan_ghi) == 2
    # Trang 1 đã ghi dở bị xóa: thư mục chỉ còn file ảnh
    thu_muc = Path(at.session_state["thu_muc_tam"])
    assert thu_muc == thu_muc_pdf[0]
    assert [p.name for p in thu_muc.iterdir()] == ["001_ok.jpg"]


# G13.01: giao diện hiển thị đúng tên trang PDF và tiến độ theo trang
def test_g13_01_tai_pdf_hien_thi_ten_trang_va_tien_do_theo_trang(
    mo_app, tmp_path, monkeypatch
):
    """PDF 2 trang chạy pipeline giả: bảng hiển thị 'tên.pdf - trang k', tiến độ 2/2."""
    # PDF 2 trang giả
    pdf_bytes = tao_pdf_nhieu_trang(tmp_path / "ho_so.pdf", 2).read_bytes()
    # Các lần callback tiến độ nhận được
    cac_lan_goi = []

    # Pipeline giả trả một bản ghi cho mỗi file tạm (là mỗi trang PDF)
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Danh sách đường dẫn PNG tạm của 2 trang
        ds_duong_dan = list(danh_sach_duong_dan)
        # Kết quả 3 nhóm rỗng
        ket_qua = {"chac_chan": [], "can_xem_lai": [], "chua_ro": []}
        # Tạo bản ghi giả theo thứ tự trang
        for vi_tri, duong_dan in enumerate(ds_duong_dan, start=1):
            # Bản ghi nhóm chắc chắn, tên file tạm (app sẽ đổi lại tên gốc)
            ban_ghi = BanGhi(
                ten_file=Path(duong_dan).name, trang_thai="chac_chan"
            )
            ket_qua["chac_chan"].append(ban_ghi)
            if callback_tien_do is not None:
                # Gọi callback theo tiến độ từng trang
                callback_tien_do(vi_tri, len(ds_duong_dan), ban_ghi)
                cac_lan_goi.append(vi_tri)
        return ket_qua

    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng, tải PDF 2 trang rồi bấm bắt đầu trích xuất
    at = mo_app()
    at.file_uploader[0].set_value(
        [("ho_so.pdf", pdf_bytes, "application/pdf")]
    )
    at.run(timeout=30)
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    # Pipeline nhận đủ 2 đường dẫn PNG tạm (mỗi trang một ảnh)
    assert cac_lan_goi == [1, 2]
    # Bảng kết quả hiển thị tên gốc theo trang thay cho tên file tạm
    du_lieu = at.dataframe[0].value
    assert list(du_lieu[COT_TEN_FILE]) == [
        "ho_so.pdf - trang 1",
        "ho_so.pdf - trang 2",
    ]
    # Thanh tiến độ báo xử lý xong cả 2 trang
    assert "Đã xử lý 2/2 ảnh" in at.get("progress")[0].proto.text

# ===================== G13.02: tab Chụp ảnh và kiểm tra ảnh chụp =====================


# Tạo bytes PNG tổng hợp trong bộ nhớ để giả lập ảnh camera
def _tao_png_bytes(mau=128, cao=800, rong=1200, nhieu=False):
    """Trả bytes PNG của ảnh một màu (mờ) hoặc ảnh nhiều cạnh (rõ)."""
    # Ảnh nhiều cạnh ngẫu nhiên cố định để có độ nét cao
    if nhieu:
        # Sinh ảnh ngẫu nhiên 3 kênh
        anh = np.random.default_rng(42).integers(
            0, 256, size=(cao, rong, 3), dtype=np.uint8
        )
    else:
        # Ảnh hằng số một màu, độ nét bằng 0
        anh = np.full((cao, rong, 3), mau, dtype=np.uint8)
    # Mã hóa thành PNG trong bộ nhớ (không ghi đĩa)
    ok, mang = cv2.imencode(".png", anh)
    # Chắc chắn mã hóa được
    assert ok is True
    # Trả về bytes PNG
    return mang.tobytes()


# Tìm nút trên vùng chính theo nhãn hiển thị
def _nut_theo_nhan(at, nhan):
    """Trả nút đầu tiên có nhãn đúng bằng nhan."""
    # Lọc danh sách nút theo nhãn
    ds_nut = [b for b in at.button if b.label == nhan]
    # Phải tìm thấy ít nhất một nút
    assert ds_nut, f"Không tìm thấy nút: {nhan}"
    # Trả nút đầu tiên
    return ds_nut[0]


# Tạo một mục ảnh chụp mờ đang chờ trong session_state (không ghi đĩa)
def _muc_anh_chup_cho(ma="ma-mo-1", noi_dung=None):
    """Trả dict mục ảnh chụp mờ đang chờ đúng cấu trúc app.py dùng."""
    # Dùng ảnh một màu nếu test không truyền ảnh riêng
    if noi_dung is None:
        # Ảnh PNG mờ tổng hợp
        noi_dung = _tao_png_bytes(128)
    # Trả mục chờ gồm mã, bytes ảnh, cảnh báo và ngưỡng
    return {
        "ma": ma,
        "noi_dung": noi_dung,
        "canh_bao": ["mo"],
        "do_net": 0.0,
        "nguong_do_mo": float(CAU_HINH["nguong_do_mo"]),
    }


# G13.02: giao diện có 2 tab nhập ảnh, camera và hướng dẫn ngắn, không lỗi
def test_g13_02_giao_dien_co_hai_tab_nhap_anh_va_huong_dan_chup(mo_app):
    """Mở app không ngoại lệ; có tab Tải ảnh/PDF, tab Chụp ảnh và hướng dẫn."""
    # Mở ứng dụng lần đầu
    at = mo_app()
    # Không phát sinh ngoại lệ
    assert not at.exception
    # 2 tab nhập ảnh đứng trước các tab kết quả
    assert [tab.label for tab in at.tabs] == ["Tải ảnh/PDF", "Chụp ảnh"]
    # Có đúng 1 widget camera_input (AppTest chỉ tạo được phần tử, không chụp thật)
    assert len(at.get("camera_input")) == 1
    # Có hướng dẫn khung chụp ngắn gọn
    assert _co_thong_bao(at, "Hướng dẫn chụp")
    # Ghi chú nằm trong các khối caption của giao diện
    chu_thich = [str(c.value) for c in at.caption]
    # Có ghi chú camera chỉ chạy trên localhost/HTTPS
    assert any("localhost hoặc HTTPS" in cau for cau in chu_thich)
    # Có ghi chú chỉ chụp giấy tờ giả hoặc đã che khi thử nghiệm
    assert any("giấy tờ giả" in cau for cau in chu_thich)
    # Chưa có ảnh nào vẫn giữ thông báo cũ
    assert at.info[0].value == "Chưa chọn ảnh nào."


# G13.02: ảnh mờ chỉ giữ trong bộ nhớ, chưa ghi đĩa cho tới khi bấm "Vẫn dùng ảnh này"
def test_g13_02_anh_chup_mo_cho_trong_bo_nho_va_nut_van_dung(mo_app):
    """Ảnh mờ chưa lưu đĩa; bấm 'Vẫn dùng ảnh này' mới ghi PNG và giữ cảnh báo mờ."""
    # Mở ứng dụng
    at = mo_app()
    # Đặt sẵn một ảnh chụp mờ đang chờ trong bộ nhớ (giả lập camera vừa chụp)
    at.session_state["anh_chup_cho"] = [_muc_anh_chup_cho()]
    # Chạy lại giao diện
    at.run(timeout=30)
    # Không có ngoại lệ
    assert not at.exception
    # Ảnh mờ chưa được thêm vào danh sách chung
    assert at.session_state["anh_tam"] == []
    # Chưa tạo thư mục tạm hay file ảnh nào
    assert at.session_state["thu_muc_tam"] is None
    # Có cảnh báo ảnh đang chờ vì chưa đủ rõ
    assert _co_thong_bao(at, "chưa đủ rõ")
    # Có nút "Vẫn dùng ảnh này" và "Bỏ ảnh này"
    _nut_theo_nhan(at, "Vẫn dùng ảnh này")
    _nut_theo_nhan(at, "Bỏ ảnh này")
    # Bấm "Vẫn dùng ảnh này" rồi chạy lại
    _nut_theo_nhan(at, "Vẫn dùng ảnh này").click()
    at.run(timeout=30)
    # Không có ngoại lệ
    assert not at.exception
    # Ảnh đã được thêm vào danh sách chung với nguồn camera
    assert len(at.session_state["anh_tam"]) == 1
    muc_anh = at.session_state["anh_tam"][0]
    assert muc_anh["nguon"] == "camera"
    # Ảnh chờ đã được xóa khỏi bộ nhớ
    assert at.session_state["anh_chup_cho"] == []
    # File PNG tạm đã được ghi trong thư mục tạm
    duong_dan_anh = Path(muc_anh["duong_dan_tam"])
    assert duong_dan_anh.exists()
    assert duong_dan_anh.suffix == ".png"
    # Ảnh lưu giữ nguyên pixel mờ nên khi trích xuất vẫn sinh cảnh báo 'mo' (L04)
    anh_da_luu = doc_anh(str(duong_dan_anh))
    assert anh_da_luu is not None
    assert "mo" in danh_gia_anh(anh_da_luu)
    # Có thông báo ảnh sẽ vào Cần xem lại khi trích xuất
    assert _co_thong_bao(at, "Cần xem lại")
    # Danh sách chung hiển thị ảnh chụp kèm nguồn
    assert _co_thong_bao(at, "ảnh chụp")
    # Bấm nút xóa từng ảnh trong danh sách chung
    _nut_theo_nhan(at, "Xóa ảnh này").click()
    at.run(timeout=30)
    # Không có ngoại lệ
    assert not at.exception
    # Danh sách trống, file tạm và thư mục tạm đã được dọn
    assert at.session_state["anh_tam"] == []
    assert not duong_dan_anh.exists()
    assert at.session_state["thu_muc_tam"] is None
    # Quay lại thông báo chưa chọn ảnh
    assert at.info[0].value == "Chưa chọn ảnh nào."


# G13.02: nút "Bỏ ảnh này" chỉ xóa ảnh chờ trong bộ nhớ, không tạo file
def test_g13_02_bo_anh_chup_cho_khong_ghi_dia(mo_app):
    """Bấm 'Bỏ ảnh này' xóa ảnh chờ khỏi bộ nhớ và không ghi đĩa."""
    # Mở ứng dụng
    at = mo_app()
    # Đặt sẵn ảnh chụp mờ đang chờ
    at.session_state["anh_chup_cho"] = [_muc_anh_chup_cho()]
    at.run(timeout=30)
    # Bấm "Bỏ ảnh này"
    _nut_theo_nhan(at, "Bỏ ảnh này").click()
    at.run(timeout=30)
    # Không có ngoại lệ
    assert not at.exception
    # Ảnh chờ bị xóa khỏi bộ nhớ
    assert at.session_state["anh_chup_cho"] == []
    # Không có ảnh nào được lưu và chưa tạo thư mục tạm
    assert at.session_state["anh_tam"] == []
    assert at.session_state["thu_muc_tam"] is None
    # Có thông báo ngắn đã bỏ ảnh
    assert _co_thong_bao(at, "Đã bỏ ảnh chụp đang chờ.")


# G13.02: ảnh tải lên và ảnh chụp chung một danh sách, cùng một lô trích xuất
def test_g13_02_anh_tai_len_va_anh_chup_cung_danh_sach_cung_lo(mo_app, monkeypatch):
    """Ảnh chụp và ảnh tải lên nằm chung danh sách, cùng gửi vào một lần trích xuất."""
    # Danh sách đường dẫn mà pipeline giả nhận được
    cac_duong_dan_nhan = []

    # Pipeline giả ghi lại danh sách đường dẫn rồi trả 3 nhóm rỗng
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Ghi lại đúng danh sách nhận được
        cac_duong_dan_nhan.extend(danh_sach_duong_dan)
        # Trả kết quả rỗng đúng cấu trúc
        return {"chac_chan": [], "can_xem_lai": [], "chua_ro": []}

    # Thay pipeline thật bằng pipeline giả
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng và chấp nhận một ảnh chụp mờ để có ảnh camera
    at = mo_app()
    at.session_state["anh_chup_cho"] = [_muc_anh_chup_cho()]
    at.run(timeout=30)
    _nut_theo_nhan(at, "Vẫn dùng ảnh này").click()
    at.run(timeout=30)
    # Tải thêm một ảnh tải lên thường
    at.file_uploader[0].set_value(
        [("anh_tai_len.jpg", b"noi-dung-anh", "image/jpeg")]
    )
    at.run(timeout=30)
    # Không có ngoại lệ
    assert not at.exception
    # Danh sách chung có đủ 2 ảnh: ảnh tải lên trước, ảnh chụp sau
    ds_anh = at.session_state["anh_tam"]
    assert [muc["nguon"] for muc in ds_anh] == ["tai_len", "camera"]
    # Cả 2 file tạm nằm trong cùng một thư mục tạm
    thu_muc_tam = at.session_state["thu_muc_tam"]
    assert thu_muc_tam is not None
    assert all(Path(muc["duong_dan_tam"]).parent == Path(thu_muc_tam) for muc in ds_anh)
    # Bấm bắt đầu trích xuất: pipeline nhận cả 2 đường dẫn trong cùng một lô
    _nut_bat_dau(at).click()
    at.run(timeout=30)
    assert not at.exception
    assert cac_duong_dan_nhan == [muc["duong_dan_tam"] for muc in ds_anh]
    # Xóa ô tải lên: chỉ ảnh tải lên bị xóa, ảnh chụp cảm biến vẫn được giữ
    at.file_uploader[0].clear()
    at.run(timeout=30)
    assert not at.exception
    ds_con_lai = at.session_state["anh_tam"]
    assert len(ds_con_lai) == 1
    assert ds_con_lai[0]["nguon"] == "camera"
    assert Path(ds_con_lai[0]["duong_dan_tam"]).exists()
    # Kết quả trích xuất cũ bị xóa vì danh sách ảnh đã thay đổi
    assert at.session_state["ket_qua"] is None


# G13.02: xử lý ảnh camera trong session (rõ thì lưu, mờ thì giữ chờ, không ghi đĩa)
def test_g13_02_xu_ly_anh_chup_trong_bo_nho_va_tren_dia(mo_app):
    """Gọi trực tiếp _xu_ly_anh_chup qua AppTest nhỏ: mờ giữ bộ nhớ, rõ ghi tạm."""
    # Bytes ảnh mờ và ảnh rõ tổng hợp
    png_mo = _tao_png_bytes(128)
    png_ro = _tao_png_bytes(nhieu=True)
    # Đoạn script Streamlit nhỏ gọi thẳng hàm xử lý ảnh chụp của app
    ma_script = f"""
import streamlit as st
import app.app as _app
_ket_qua_mo = _app._xu_ly_anh_chup(bytes.fromhex("{png_mo.hex()}"), "ma-mo")
st.session_state["ket_qua_mo"] = _ket_qua_mo
_ket_qua_ro = _app._xu_ly_anh_chup(bytes.fromhex("{png_ro.hex()}"), "ma-ro")
st.session_state["ket_qua_ro"] = _ket_qua_ro
"""
    # Chạy script nhỏ trong AppTest riêng
    at = AppTest.from_string(ma_script).run(timeout=30)
    # Không có ngoại lệ
    assert not at.exception
    # Ảnh mờ: trả cảnh báo, giữ trong danh sách chờ, chưa thêm vào danh sách chung
    ket_qua_mo = at.session_state["ket_qua_mo"]
    assert ket_qua_mo["loai"] == "warning"
    assert "chờ" not in ket_qua_mo["noi_dung"]
    assert "mờ" in ket_qua_mo["noi_dung"]
    # Ảnh rõ: trả thành công và thêm vào danh sách chung
    ket_qua_ro = at.session_state["ket_qua_ro"]
    assert ket_qua_ro["loai"] == "success"
    ds_anh = at.session_state["anh_tam"]
    assert len(ds_anh) == 1
    assert ds_anh[0]["nguon"] == "camera"
    # File ảnh rõ đã được ghi tạm; dọn thư mục tạm sau test
    duong_dan_ro = Path(ds_anh[0]["duong_dan_tam"])
    thu_muc_tam = Path(at.session_state["thu_muc_tam"])
    assert duong_dan_ro.exists()
    shutil.rmtree(thu_muc_tam, ignore_errors=True)


# G13.04: AppTest tab Chưa rõ của GPLX chỉ hiện 5 trường bắt buộc theo loại
def test_g13_04_apptest_form_chua_ro_gplx_theo_loai(mo_app, monkeypatch):
    """Form nhập tay GPLX hiện đúng 5 trường bắt buộc và lưu được sang Cần xem lại."""

    # Pipeline giả trả về bản ghi GPLX Chưa rõ không đọc được
    def process_nhieu_gia(
        danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None, dung_ai=False
    ):
        # Lấy tên file tạm đầu vào
        ds_duong_dan = list(danh_sach_duong_dan)
        # Bản ghi GPLX Chưa rõ với lý do L02, không có dữ liệu trường
        ban_ghi = BanGhi(
            ten_file=Path(ds_duong_dan[0]).name,
            loai_giay_to="gplx",
            nguon="ocr",
            trang_thai="chua_ro",
            ly_do=[tao_ly_do("L02", None, "Không đọc được giấy tờ trong ảnh")],
        )
        # Trả về đúng 3 nhóm
        return {"chac_chan": [], "can_xem_lai": [], "chua_ro": [ban_ghi]}

    # Gắn pipeline giả
    monkeypatch.setattr(pipeline, "process_nhieu", process_nhieu_gia)
    # Mở ứng dụng
    at = mo_app()
    # Tải ảnh PNG hợp lệ
    at.file_uploader[0].set_value([("gplx_chua_ro.png", ANH_PNG_1X1, "image/png")])
    # Lưu tạm ảnh
    at.run(timeout=30)
    # Bắt đầu trích xuất
    _nut_bat_dau(at).click()
    # Chạy lại để nhận kết quả
    at.run(timeout=30)
    # Không có lỗi giao diện
    assert not at.exception
    # Lấy tab Chưa rõ
    tab = at.tabs[4]
    # Form chỉ hiện 5 trường bắt buộc của GPLX
    assert [o.label for o in tab.text_input] == [
        "Số giấy phép",
        "Họ và tên",
        "Ngày sinh",
        "Hạng",
        "Ngày hết hạn",
    ]
    # Nhập đủ 5 trường bắt buộc (dữ liệu giả)
    gia_tri_nhap = {
        "so_giay_phep": "GIA-000001",
        "ho_ten": "Nguyen Van Gia",
        "ngay_sinh": "01/02/1990",
        "hang": "B2",
        "ngay_het_han": "01/02/2032",
    }
    # Gán giá trị cho từng ô theo mã trường ở cuối key
    for o in tab.text_input:
        # Duyệt từng cặp trường và giá trị
        for truong, gia_tri in gia_tri_nhap.items():
            # Khớp đúng ô của trường này
            if (o.key or "").endswith("_" + truong):
                # Điền giá trị cần nhập
                o.set_value(gia_tri)
    # Tìm nút lưu dữ liệu nhập tay
    nut_nhap = [b for b in tab.button if "nut_nhap_tay" in (b.key or "")][0]
    # Bấm lưu dữ liệu nhập tay
    nut_nhap.click()
    # Chạy lại giao diện
    at.run(timeout=30)
    # Không có lỗi giao diện
    assert not at.exception
    # Bản ghi chuyển sang Cần xem lại, không lên Chắc chắn
    ket_qua = at.session_state["ket_qua"]
    assert len(ket_qua["can_xem_lai"]) == 1
    assert ket_qua["chac_chan"] == []
    # Kiểm tra bản ghi sau khi nhập tay
    ban_ghi = ket_qua["can_xem_lai"][0]
    assert ban_ghi.loai_giay_to == "gplx"
    assert ban_ghi.nguon == "tay"
    assert ban_ghi.nhap_tay is True
    assert {ly_do["ma"] for ly_do in ban_ghi.ly_do} == {"L12"}
    assert ban_ghi.so_giay_phep == "GIA-000001"
    assert ban_ghi.hang == "B2"
