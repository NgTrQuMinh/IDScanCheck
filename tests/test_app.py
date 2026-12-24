# -*- coding: utf-8 -*-
"""Kiểm thử G8.04–G8.05 cho app/app.py (pytest + AppTest, offline).

Chỉ dùng dữ liệu giả trong bộ nhớ; không gọi mạng, không dùng ảnh thật.
Các file tạm do ứng dụng tạo ra được dọn sạch sau mỗi test.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -m pytest -q tests\\test_app.py

Kết quả mong đợi: toàn bộ test pass.
"""

import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

# Đường dẫn tới file giao diện cần kiểm thử
DUONG_DAN_APP = str(Path(__file__).resolve().parents[1] / "app" / "app.py")

# Dung lượng tối đa theo config.py (5 MB) quy ra byte để tạo file biên
DUNG_LUONG_TOI_DA_BYTE = 5 * 1024 * 1024


# Kiểm tra một câu thông báo có xuất hiện trên giao diện hay không
def _co_thong_bao(at, noi_dung):
    """Tìm nội dung trong các khối markdown/info/success/warning của AppTest."""
    # Gom mọi khối có thể hiển thị thông báo cho người dùng
    cac_khoi = list(at.markdown) + list(at.info) + list(at.success) + list(at.warning)
    # Trả True nếu tìm thấy nội dung cần kiểm tra
    return any(noi_dung in str(khoi.value) for khoi in cac_khoi)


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
