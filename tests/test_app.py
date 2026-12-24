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

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from streamlit.elements.progress import ProgressMixin
from streamlit.testing.v1 import AppTest

import app.app as app_module
from app.app import (
    COT_DU_LIEU_BANG,
    COT_MA_BAN_GHI,
    COT_TEN_FILE,
    KHOA_KET_QUA,
    KHOA_MA_BAN_GHI,
    KHOA_PHIEN_BAN_BANG,
    _ap_dung_sua_bang_chac_chan,
    _chuyen_nhom_trong_ket_qua,
    _dam_bao_ma_ban_ghi,
    _tao_bang_chac_chan,
    chuyen_nhom,
)
from core import pipeline
from core.models import BanGhi, tao_ly_do
from config import MAU_NHOM

# Đường dẫn tới file giao diện cần kiểm thử
DUONG_DAN_APP = str(Path(__file__).resolve().parents[1] / "app" / "app.py")

# Dung lượng tối đa theo config.py (5 MB) quy ra byte để tạo file biên
DUNG_LUONG_TOI_DA_BYTE = 5 * 1024 * 1024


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
    assert "chỉ nhận ảnh JPG, JPEG hoặc PNG" in canh_bao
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
    assert "chỉ nhận ảnh JPG, JPEG hoặc PNG" in canh_bao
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
    assert len(at.button) == 1
    assert at.button[0].label == "Bắt đầu trích xuất"
    assert at.button[0].disabled is True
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
    assert at.button[0].disabled is False
    # Ghi lại danh sách đường dẫn tạm mà app đã tạo
    ds_tam = [muc["duong_dan_tam"] for muc in at.session_state["anh_tam"]]

    # Bấm nút bắt đầu trích xuất rồi chạy lại ứng dụng
    at.button[0].click()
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
    assert at.button[0].disabled is True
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
    at.button[0].click()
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
    at.button[0].click()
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
    at.button[0].click()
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
    at.button[0].click()
    at.run(timeout=30)
    assert not at.exception
    # Có đúng hai khối cảnh báo: một cho ảnh xấu, một cho lỗi dữ liệu
    assert len(_ds_noi_dung_canh_bao(at)) == 2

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
    at.button[0].click()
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
    at.button[0].click()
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
    at.button[0].click()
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
    at.button[0].click()
    at.run(timeout=30)
    assert not at.exception
    # Phải có đúng 3 tab với nhãn kèm số lượng lấy từ session_state
    assert len(at.tabs) == 3
    assert [tab.label for tab in at.tabs] == [
        "Chắc chắn (1)",
        "Cần xem lại (2)",
        "Chưa rõ (1)",
    ]
    # Tab Chắc chắn không có cảnh báo nào
    assert len(at.tabs[0].warning) == 0
    # Tab Cần xem lại có đúng 2 cảnh báo ứng với 2 bản ghi
    assert len(at.tabs[1].warning) == 2
    # Cảnh báo lỗi số CCCD dùng câu kiểm tra và sửa tay
    noi_dung_canh_bao = [str(cb.value) for cb in at.tabs[1].warning]
    assert any("kiểm tra và sửa tay số CCCD" in noi_dung for noi_dung in noi_dung_canh_bao)
    # Cảnh báo thiếu họ tên dùng câu hướng dẫn nhập tay
    assert any("Thiếu họ tên" in noi_dung for noi_dung in noi_dung_canh_bao)
    # Tab Chưa rõ có đúng 1 cảnh báo ảnh mờ dùng câu chụp lại
    assert len(at.tabs[2].warning) == 1
    assert "chụp lại" in str(at.tabs[2].warning[0].value)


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
    at.button[0].click()
    at.run(timeout=30)
    assert not at.exception
    # Vẫn có 3 tab với số lượng 0
    assert [tab.label for tab in at.tabs] == [
        "Chắc chắn (0)",
        "Cần xem lại (0)",
        "Chưa rõ (0)",
    ]
    # Cả 3 tab đều có thông báo nhóm rỗng
    for tab in at.tabs:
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
    at.button[0].click()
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
    # Giá trị hiển thị đúng dữ liệu của bản ghi, giữ số 0 đầu của CCCD
    assert du_lieu.iloc[0]["Số CCCD"] == "001090000001"
    assert du_lieu.iloc[0]["Họ và tên"] == "Nguyễn Văn An"
    # Cột tên file hiển thị tên file gốc thân thiện với người dùng
    assert du_lieu.iloc[0][COT_TEN_FILE] == "anh_mot.jpg"
    # Hai cột mã bản ghi và tên file phải bị khóa không cho sửa
    # Đọc cấu hình cột đã serialize để kiểm tra hai cột bị khóa
    cau_hinh_cot = json.loads(bang.proto.columns)
    # Cột mã bản ghi phải bị khóa không cho sửa
    assert cau_hinh_cot[COT_MA_BAN_GHI].get("disabled") is True
    # Cột tên file phải bị khóa không cho sửa
    assert cau_hinh_cot[COT_TEN_FILE].get("disabled") is True
    # Các cột dữ liệu còn lại phải cho phép sửa
    for ten_cot in COT_DU_LIEU_BANG.values():
        # Không đặt disabled cho cột dữ liệu
        assert cau_hinh_cot[ten_cot].get("disabled") is not True
    # Tìm nút Lưu thay đổi nằm trong tab Chắc chắn
    ds_nut_luu = [
        nut for nut in at.tabs[0].button if nut.label == "Lưu thay đổi"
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
    at.button[0].click()
    at.run(timeout=30)
    assert not at.exception
    # Ban đầu thẻ và tab hiển thị 0, 1, 1
    assert [str(the.value) for the in at.metric] == ["0", "1", "1"]
    assert [tab.label for tab in at.tabs] == [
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
        "Chắc chắn (0)",
        "Cần xem lại (2)",
        "Chưa rõ (0)",
    ]
