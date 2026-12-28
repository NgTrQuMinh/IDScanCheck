# -*- coding: utf-8 -*-
"""Kiểm thử hàm thuần đánh giá ảnh và kiểm tra ảnh chụp G13.02 (offline).

Chỉ dùng ảnh tổng hợp trong bộ nhớ, không đọc ảnh thật, không gọi mạng.
Kiểm tra:
- danh_gia_anh(anh) vẫn tương thích cách gọi 1 tham số như trước.
- danh_gia_anh(anh, cau_hinh=...) dùng ngưỡng truyền vào thay vì CAU_HINH.
- kiem_tra_anh_chup(anh, cau_hinh=...) trả đúng cờ 'ro', độ nét, ngưỡng mờ
  lấy từ cấu hình và danh sách cảnh báo.
- doc_anh_tu_bytes giải mã đúng bytes ảnh, trả None với dữ liệu rỗng/hỏng.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -m pytest -q tests\\test_preprocess.py

Kết quả mong đợi: toàn bộ test pass.
"""

import cv2
import numpy as np

from core import preprocess
from core.image_io import doc_anh_tu_bytes
from core.preprocess import danh_gia_anh, kiem_tra_anh_chup
from config import CAU_HINH


# Tạo ảnh màu ngẫu nhiên (nhiều cạnh sắc) để có độ nét cao
def _anh_nhieu_canh(cao=800, rong=1200):
    """Trả ảnh BGR tổng hợp có nhiều chi tiết, đủ rõ để không bị báo mờ."""
    # Sinh số ngẫu nhiên cố định để kết quả test lặp lại được
    rng = np.random.default_rng(42)
    # Ảnh 3 kênh uint8 có biên độ mạnh nên phương sai Laplacian rất lớn
    return rng.integers(0, 256, size=(cao, rong, 3), dtype=np.uint8)


# Tạo ảnh một màu (không có cạnh) để chắc chắn bị báo mờ
def _anh_mot_mau(mau=128, cao=800, rong=1200):
    """Trả ảnh BGR một màu đều, độ nét bằng 0."""
    # Ảnh hằng số cùng giá trị ở mọi pixel
    return np.full((cao, rong, 3), mau, dtype=np.uint8)


# Kiểm tra hàm thuần kiểm tra ảnh chụp với ảnh rõ
def test_g13_02_kiem_tra_anh_chup_anh_ro():
    """Ảnh nhiều cạnh phải được coi là rõ và không có cảnh báo."""
    # Gọi hàm thuần với ảnh tổng hợp rõ nét
    ket_qua = kiem_tra_anh_chup(_anh_nhieu_canh())
    # Ảnh đủ rõ
    assert ket_qua["ro"] is True
    # Độ nét đo được là số thực không âm
    assert isinstance(ket_qua["do_net"], float)
    assert ket_qua["do_net"] >= ket_qua["nguong_do_mo"]
    # Ngưỡng mờ lấy đúng từ CAU_HINH trong config.py, không hard-code
    assert ket_qua["nguong_do_mo"] == float(CAU_HINH["nguong_do_mo"])
    # Không có cảnh báo nào
    assert ket_qua["canh_bao"] == []


# Kiểm tra ảnh một màu bị chặn vì mờ
def test_g13_02_kiem_tra_anh_chup_anh_mo():
    """Ảnh một màu bị coi là mờ, cờ rõ là False và có cảnh báo 'mo'."""
    # Ảnh một màu xám ở giữa ngưỡng sáng/tối, đủ kích thước
    ket_qua = kiem_tra_anh_chup(_anh_mot_mau(128))
    # Bị chặn vì mờ
    assert ket_qua["ro"] is False
    # Độ nét bằng 0
    assert ket_qua["do_net"] == 0.0
    # Danh sách cảnh báo chỉ có 'mo'
    assert ket_qua["canh_bao"] == ["mo"]


# Kiểm tra ảnh lỗi (None) không làm sập và bị coi là không rõ
def test_g13_02_kiem_tra_anh_chup_anh_none():
    """Ảnh None/không hợp lệ trả ro=False, do_net None, cảnh báo rỗng."""
    # Gọi hàm với ảnh không hợp lệ
    ket_qua = kiem_tra_anh_chup(None)
    # Không được coi là rõ
    assert ket_qua["ro"] is False
    # Không đo được độ nét
    assert ket_qua["do_net"] is None
    # Không sinh cảnh báo giả
    assert ket_qua["canh_bao"] == []
    # Ngưỡng vẫn lấy từ cấu hình
    assert ket_qua["nguong_do_mo"] == float(CAU_HINH["nguong_do_mo"])


# Kiểm tra ngưỡng truyền vào tham số cau_hinh được ưu tiên dùng
def test_g13_02_kiem_tra_anh_chup_dung_nguong_tu_tham_so():
    """Truyền ngưỡng mờ rất cao thì ảnh rõ cũng bị coi là mờ."""
    # Ảnh nhiều cạnh rõ nét
    anh = _anh_nhieu_canh()
    # Ngưỡng cao bất thường để chắc chắn vượt quá độ nét thật
    cau_hinh = {"nguong_do_mo": 10**9}
    # Gọi hàm với cấu hình tùy biến
    ket_qua = kiem_tra_anh_chup(anh, cau_hinh=cau_hinh)
    # Ngưỡng trả về đúng bằng tham số truyền vào
    assert ket_qua["nguong_do_mo"] == 10**9
    # Ảnh bị coi là mờ theo ngưỡng mới
    assert ket_qua["ro"] is False
    # Có cảnh báo 'mo'
    assert "mo" in ket_qua["canh_bao"]


# Kiểm tra ngưỡng mờ đọc từ config.CAU_HINH (không phải số 100 hard-code)
def test_g13_02_kiem_tra_anh_chup_doc_nguong_tu_config(monkeypatch):
    """Đổi CAU_HINH['nguong_do_mo'] thì kết quả kiểm tra đổi theo."""
    # Đổi tạm ngưỡng mờ trong config lên rất cao
    monkeypatch.setitem(preprocess.CAU_HINH, "nguong_do_mo", 10**9)
    # Gọi hàm không truyền cau_hinh để dùng config
    ket_qua = kiem_tra_anh_chup(_anh_nhieu_canh())
    # Ngưỡng lấy theo config vừa đổi
    assert ket_qua["nguong_do_mo"] == 10**9
    # Ảnh rõ cũng bị coi là mờ vì ngưỡng quá cao
    assert ket_qua["ro"] is False


# Kiểm tra các cảnh báo phụ: quá tối, quá sáng, quá nhỏ chỉ cảnh báo
def test_g13_02_canh_bao_tot_sang_nho():
    """Ảnh tối/sáng/nhỏ sinh đúng mã cảnh báo tương ứng."""
    # Ảnh đen tuyền đủ lớn: vừa mờ vừa tối
    ket_qua_toi = kiem_tra_anh_chup(_anh_mot_mau(0))
    # Có cảnh báo quá tối
    assert "qua_toi" in ket_qua_toi["canh_bao"]
    # Ảnh trắng tuyền đủ lớn: vừa mờ vừa sáng
    ket_qua_sang = kiem_tra_anh_chup(_anh_mot_mau(255))
    # Có cảnh báo quá sáng
    assert "qua_sang" in ket_qua_sang["canh_bao"]
    # Ảnh nhiều cạnh nhưng nhỏ (100x100) thì vẫn rõ nhưng báo nhỏ
    ket_qua_nho = kiem_tra_anh_chup(_anh_nhieu_canh(100, 100))
    # Có cảnh báo quá nhỏ
    assert "qua_nho" in ket_qua_nho["canh_bao"]
    # Ảnh nhỏ nhưng nhiều cạnh vẫn đủ rõ nên không bị chặn
    assert ket_qua_nho["ro"] is True
    # Không có cảnh báo mờ
    assert "mo" not in ket_qua_nho["canh_bao"]


# Kiểm tra tương thích ngược hàm danh_gia_anh gọi 1 tham số
def test_g13_02_danh_gia_anh_tuong_thich_va_nhan_cau_hinh():
    """danh_gia_anh vẫn gọi được 1 tham số và nhận cấu hình tùy chọn."""
    # Cách gọi cũ chỉ truyền ảnh
    assert danh_gia_anh(_anh_mot_mau(128)) == ["mo"]
    # Cách gọi mới truyền ngưỡng rất thấp thì ảnh một màu không còn bị báo mờ
    assert danh_gia_anh(_anh_mot_mau(128), cau_hinh={"nguong_do_mo": 0}) == []
    # Ảnh None vẫn trả danh sách rỗng
    assert danh_gia_anh(None) == []


# Kiểm tra giải mã ảnh từ bytes trong bộ nhớ
def test_g13_02_doc_anh_tu_bytes_hop_le_va_hong():
    """Bytes PNG hợp lệ giải mã ra ảnh; bytes rỗng/hỏng trả None."""
    # Mã hóa ảnh tổng hợp thành PNG trong bộ nhớ
    anh_goc = _anh_nhieu_canh(60, 80)
    # cv2.imencode trả (ok, mảng byte)
    ok, mang_png = cv2.imencode(".png", anh_goc)
    # Phải mã hóa được
    assert ok is True
    # Giải mã lại từ bytes
    anh_doc = doc_anh_tu_bytes(mang_png.tobytes())
    # Ảnh giải mã phải có cùng kích thước
    assert anh_doc is not None
    assert anh_doc.shape == anh_goc.shape
    # Bytes rỗng trả None
    assert doc_anh_tu_bytes(b"") is None
    # Bytes không phải ảnh trả None
    assert doc_anh_tu_bytes(b"khong-phai-anh") is None
