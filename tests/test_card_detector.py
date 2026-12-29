# -*- coding: utf-8 -*-
"""Kiểm thử phát hiện thẻ và nắn thẳng thẻ (Hướng B - G14.01).

Chỉ dùng ảnh giả sinh bằng OpenCV trong bộ nhớ, không đọc ảnh thật, không gọi
mạng, không sửa file code.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_card_detector.py

Kết quả mong đợi: toàn bộ test pass.
"""

import cv2
import numpy as np

from core.card_detector import nan_thang_the, phat_hien_cac_the


def _anh_nen(cao=800, rong=1200):
    """Tạo ảnh nền tối BGR giả để vẽ thẻ."""
    # Nền xám tối đồng đều
    return np.full((cao, rong, 3), 30, dtype=np.uint8)


def _ve_the(anh, x0, y0, rong_the, cao_the):
    """Vẽ một thẻ giả màu sáng kèm vài dòng chữ tối bên trong."""
    # Viền thẻ sáng
    cv2.rectangle(
        anh, (x0, y0), (x0 + rong_the, y0 + cao_the), (230, 230, 230), -1
    )
    # Thêm vài dòng chữ tối để giống thẻ có nội dung
    for i in range(4):
        # Vị trí dòng thứ i
        y = y0 + int(cao_the * (0.22 + i * 0.16))
        # Vẽ dòng chữ ngang
        cv2.line(
            anh,
            (x0 + int(rong_the * 0.12), y),
            (x0 + int(rong_the * 0.88), y),
            (40, 40, 40),
            8,
        )


def test_phat_hien_mot_the_hop_le():
    """Ảnh có một thẻ đúng tỉ lệ ~1.585 thì dò ra đúng 1 tứ giác."""
    # Tạo nền và vẽ 1 thẻ kích thước 800x505 (~1.584)
    anh = _anh_nen()
    # Vẽ thẻ ở giữa ảnh
    _ve_the(anh, 200, 150, 800, 505)
    # Dò thẻ
    cac_the = phat_hien_cac_the(anh)
    # Phải dò được đúng 1 thẻ
    assert len(cac_the) == 1
    # Tứ giác có dạng 4x2
    assert cac_the[0].shape == (4, 2)


def test_phat_hien_hai_the_trong_mot_anh():
    """Ảnh có 2 thẻ thì dò ra 2 tứ giác, thẻ lớn hơn đứng trước."""
    # Tạo ảnh rộng hơn để đặt 2 thẻ cạnh nhau
    anh = _anh_nen(cao=800, rong=1400)
    # Vẽ thẻ bên trái và thẻ bên phải
    _ve_the(anh, 60, 200, 540, 340)
    _ve_the(anh, 740, 180, 550, 347)
    # Dò thẻ
    cac_the = phat_hien_cac_the(anh)
    # Phải dò được cả 2 thẻ
    assert len(cac_the) == 2


def test_bo_qua_vung_qua_nho_duoi_nguong_dien_tich():
    """Vùng sáng nhỏ hơn ngưỡng diện tích tối thiểu trong config bị bỏ qua."""
    # Tạo nền và vẽ thẻ rất nhỏ (diện tích << 4% ảnh)
    anh = _anh_nen()
    # Thẻ nhỏ 120x76
    _ve_the(anh, 100, 100, 120, 76)
    # Không được nhận là thẻ
    assert phat_hien_cac_the(anh) == []


def test_bo_qua_vung_sai_ti_le_canh():
    """Vùng sáng hình vuông (tỉ lệ cạnh lệch xa thẻ) bị bỏ qua."""
    # Tạo nền và vẽ hình vuông lớn
    anh = _anh_nen()
    # Hình vuông 600x600 (tỉ lệ 1.0 ngoài khoảng 1.3-1.9)
    cv2.rectangle(anh, (200, 100), (800, 700), (230, 230, 230), -1)
    # Không được nhận là thẻ
    assert phat_hien_cac_the(anh) == []


def test_nguong_dien_tich_doc_tu_cau_hinh_truyen_vao():
    """Ngưỡng diện tích tối thiểu đọc được từ cau_hinh truyền vào."""
    # Tạo ảnh có thẻ chiếm khoảng 42% diện tích
    anh = _anh_nen()
    # Vẽ thẻ 800x505
    _ve_the(anh, 200, 150, 800, 505)
    # Với ngưỡng mặc định 0.04 thì dò được
    assert len(phat_hien_cac_the(anh)) == 1
    # Nâng ngưỡng lên 0.9 thì vùng thẻ nhỏ hơn ngưỡng -> bỏ qua
    assert phat_hien_cac_the(
        anh, cau_hinh={"ti_le_dien_tich_the_ocr_toi_thieu": 0.9}
    ) == []


def test_anh_khong_hop_le_tra_danh_sach_rong():
    """Ảnh None, mảng rỗng hoặc sai số kênh trả [] an toàn."""
    # Các đầu vào không hợp lệ
    assert phat_hien_cac_the(None) == []
    assert phat_hien_cac_the(np.array([])) == []
    # Ảnh 3 kênh nhưng chỉ có 2 kênh màu
    assert phat_hien_cac_the(np.zeros((100, 100, 2), dtype=np.uint8)) == []


def test_nan_thang_the_tra_dung_kich_thuoc_chuan():
    """Nắn thẻ hợp lệ về khung chuẩn 1000x630 (hoặc kích thước truyền vào)."""
    # Tạo ảnh và thẻ giả
    anh = _anh_nen()
    # Vẽ thẻ
    _ve_the(anh, 200, 150, 800, 505)
    # Dò thẻ
    tu_giac = phat_hien_cac_the(anh)[0]
    # Nắn về kích thước mặc định
    the = nan_thang_the(anh, tu_giac)
    # Đúng kích thước chuẩn 630x1000x3
    assert the is not None
    assert the.shape == (630, 1000, 3)
    # Nắn với kích thước truyền vào
    the_nho = nan_thang_the(anh, tu_giac, rong=200, cao=126)
    # Đúng kích thước yêu cầu
    assert the_nho is not None
    assert the_nho.shape == (126, 200, 3)


def test_nan_thang_the_loi_tra_none():
    """Ảnh/tứ giác không hợp lệ thì nắn thẻ trả None, không ném lỗi."""
    # Ảnh None
    assert nan_thang_the(None, np.zeros((4, 2))) is None
    # Ảnh hợp lệ nhưng kích thước đích không hợp lệ
    anh = _anh_nen()
    # Tứ giác giả
    tu_giac = np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.float32)
    # Kích thước đích âm -> không nắn được
    assert nan_thang_the(anh, tu_giac, rong=-1, cao=10) is None
