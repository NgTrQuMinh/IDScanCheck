# -*- coding: utf-8 -*-
"""Phát hiện từng thẻ CCCD trong ảnh và nắn thẳng từng thẻ để OCR theo thẻ.

- phat_hien_cac_the(anh, cau_hinh=None): trả danh sách tứ giác 4x2 theo thứ tự
  trên-trái, trên-phải, dưới-phải, dưới-trái (toạ độ ảnh gốc), sắp theo diện
  tích giảm dần. Trả [] nếu ảnh không hợp lệ hoặc không tìm thấy thẻ hợp lệ.
- nan_thang_the(anh, tu_giac, rong=None, cao=None): nắn thẻ về khung chữ nhật
  chuẩn (mặc định 1000x630) để đưa sang OCR; lỗi trả None.

Quy tắc lọc thẻ (theo yêu cầu Hướng B):
- Vùng thẻ phải có diện tích >= CAU_HINH["ti_le_dien_tich_the_ocr_toi_thieu"]
  của ảnh (mặc định 0.04). Nhỏ hơn coi như không dò được thẻ.
- Tỉ lệ cạnh dài / cạnh ngắn phải nằm trong
  [CAU_HINH["ti_le_the_toi_thieu"], CAU_HINH["ti_le_the_toi_da"]] (1.3 - 1.9).
- Tứ giác phải lồi và contour phải lấp đầy tối thiểu 75% tứ giác.
Ảnh không có thẻ hợp lệ trả [] để pipeline dùng đường lui ảnh gốc như cũ.

Không sửa ảnh gốc, không đọc/ghi file, không gọi mạng.
"""

import sys
from pathlib import Path

import cv2
import numpy as np

# Khi chạy trực tiếp file này, thêm thư mục gốc dự án để import config/core
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import CAU_HINH
from core.logger import cau_hinh_logger

# Số thẻ tối đa xử lý trong một ảnh (tránh ảnh nhiễu sinh quá nhiều vùng)
SO_THE_TOI_DA = 4


def _lay_gia_tri_cau_hinh(cau_hinh, khoa):
    """Đọc một khóa cấu hình: ưu tiên cau_hinh truyền vào, thiếu thì lấy CAU_HINH."""
    # Chỉ dùng cau_hinh khi là dict và có đúng khóa cần đọc
    if isinstance(cau_hinh, dict) and khoa in cau_hinh:
        # Trả giá trị người gọi truyền vào (tiện test, không sửa config)
        return cau_hinh[khoa]
    # Mặc định lấy từ cấu hình chuẩn của dự án
    return CAU_HINH[khoa]


def _sap_xep_4_diem(diem):
    """Sắp 4 đỉnh về thứ tự trên-trái, trên-phải, dưới-phải, dưới-trái."""
    # Chuẩn hóa đầu vào thành mảng 4x2 số thực
    diem = np.asarray(diem, dtype=np.float32).reshape(4, 2)
    # Tổng x+y: nhỏ nhất là trên-trái, lớn nhất là dưới-phải
    tong = diem.sum(axis=1)
    # Hiệu y-x: nhỏ nhất là trên-phải, lớn nhất là dưới-trái
    hieu = np.diff(diem, axis=1).reshape(-1)
    # Lấy đủ 4 đỉnh theo thứ tự chuẩn
    tren_trai = diem[np.argmin(tong)]
    duoi_phai = diem[np.argmax(tong)]
    tren_phai = diem[np.argmin(hieu)]
    duoi_trai = diem[np.argmax(hieu)]
    # Trả mảng 4x2 đúng thứ tự
    return np.array([tren_trai, tren_phai, duoi_phai, duoi_trai], dtype=np.float32)


def _ti_le_canh(tu_giac):
    """Trả tỉ lệ cạnh dài / cạnh ngắn của tứ giác; không tính được trả None."""
    # Sắp xếp lại 4 đỉnh cho chắc trước khi tính độ dài cạnh
    diem = _sap_xep_4_diem(tu_giac)
    # Tính độ dài 4 cạnh liên tiếp
    cac_canh = [
        float(np.linalg.norm(diem[i] - diem[(i + 1) % 4]))
        for i in range(4)
    ]
    # Cạnh ngắn phải dương mới chia được
    canh_ngan = min(cac_canh)
    if canh_ngan <= 1e-6:
        # Không phải tứ giác hợp lệ
        return None
    # Tỉ lệ cạnh dài / cạnh ngắn
    return max(cac_canh) / canh_ngan


def _dien_tich_tu_giac(tu_giac):
    """Tính diện tích tứ giác từ 4 đỉnh (số thực, >= 0)."""
    # Dùng contourArea của OpenCV sau khi đổi sang mảng (4,1,2)
    mang = np.asarray(tu_giac, dtype=np.float32).reshape(-1, 1, 2)
    # Trả diện tích tuyệt đối
    return abs(float(cv2.contourArea(mang)))


def _tu_giac_hop_le(tu_giac, kich_thuoc_anh, cau_hinh):
    """Kiểm tra tứ giác có đạt diện tích, tỉ lệ cạnh và độ lồi hay không."""
    # Tứ giác phải có đúng 4 đỉnh toạ độ hữu hạn
    try:
        # Đổi về mảng 4x2 số thực
        diem = np.asarray(tu_giac, dtype=np.float32).reshape(4, 2)
    # Sai kích thước hoặc kiểu dữ liệu thì không hợp lệ
    except Exception:
        # Báo không hợp lệ
        return False
    # Toạ độ phải đều hữu hạn
    if not np.all(np.isfinite(diem)):
        # Báo không hợp lệ
        return False
    # Tứ giác phải là đa giác lồi
    if not cv2.isContourConvex(diem.reshape(-1, 1, 2)):
        # Báo không hợp lệ
        return False
    # Diện tích ảnh để tính tỉ lệ
    cao, rong = kich_thuoc_anh
    # Tránh chia cho 0
    if cao <= 0 or rong <= 0:
        # Báo không hợp lệ
        return False
    # Diện tích tứ giác và tỉ lệ so với ảnh
    dien_tich = _dien_tich_tu_giac(diem)
    ti_le_dien_tich = dien_tich / float(cao * rong)
    # Ngưỡng diện tích tối thiểu lấy từ config
    nguong_dien_tich = float(
        _lay_gia_tri_cau_hinh(cau_hinh, "ti_le_dien_tich_the_ocr_toi_thieu")
    )
    # Vùng cắt quá nhỏ hoặc gần kín cả ảnh đều không dùng
    if ti_le_dien_tich < nguong_dien_tich or ti_le_dien_tich > 0.98:
        # Báo không hợp lệ
        return False
    # Tỉ lệ cạnh phải nằm trong khoảng tỉ lệ thẻ CCCD (~1.585)
    ti_le = _ti_le_canh(diem)
    if ti_le is None:
        # Báo không hợp lệ
        return False
    ti_le_min = float(_lay_gia_tri_cau_hinh(cau_hinh, "ti_le_the_toi_thieu"))
    ti_le_max = float(_lay_gia_tri_cau_hinh(cau_hinh, "ti_le_the_toi_da"))
    # Lệch ngoài khoảng tỉ lệ thẻ thì không dùng
    if ti_le < ti_le_min or ti_le > ti_le_max:
        # Báo không hợp lệ
        return False
    # Đạt mọi điều kiện
    return True


def phat_hien_cac_the(anh, cau_hinh=None):
    """Tìm các thẻ CCCD hợp lệ trong ảnh BGR/xám; trả list tứ giác 4x2 (có thể rỗng)."""
    # Bọc try/except để lỗi bất ngờ không làm sập pipeline
    try:
        # Ảnh None / không phải mảng numpy / rỗng / không đủ 2 chiều
        if (
            anh is None
            or not isinstance(anh, np.ndarray)
            or anh.size == 0
            or anh.ndim not in (2, 3)
        ):
            # Không có thẻ để trả
            return []
        # Ảnh 3 kênh phải đúng 3 hoặc 4 kênh; còn lại không xử lý
        if anh.ndim == 3 and anh.shape[2] not in (3, 4):
            # Không có thẻ để trả
            return []
        # Chuyển sang xám nếu ảnh màu
        if anh.ndim == 3 and anh.shape[2] == 3:
            # BGR -> xám
            anh_xam = cv2.cvtColor(anh, cv2.COLOR_BGR2GRAY)
        elif anh.ndim == 3 and anh.shape[2] == 4:
            # BGRA -> xám
            anh_xam = cv2.cvtColor(anh, cv2.COLOR_BGRA2GRAY)
        else:
            # Ảnh đã là xám
            anh_xam = anh
        # Kích thước ảnh gốc để đưa toạ độ về đúng và tính tỉ lệ diện tích
        cao_goc, rong_goc = anh_xam.shape[:2]
        # Thu nhỏ ảnh lớn để dò nhanh hơn (cạnh dài tối đa 900)
        ti_le_thu = 900.0 / float(max(cao_goc, rong_goc))
        if ti_le_thu < 1.0:
            # Thu nhỏ giữ tỉ lệ
            anh_nho = cv2.resize(
                anh_xam, None, fx=ti_le_thu, fy=ti_le_thu,
                interpolation=cv2.INTER_AREA,
            )
        else:
            # Ảnh đã đủ nhỏ thì giữ nguyên
            anh_nho = anh_xam
            # Hệ số thu = 1 để đổi toạ độ về ảnh gốc cho đúng
            ti_le_thu = 1.0
        # Kích thước ảnh dùng để dò
        cao_nho, rong_nho = anh_nho.shape[:2]
        # Làm mờ nhẹ giảm nhiễu rồi nhị phân Otsu tách thẻ khỏi nền
        anh_mo = cv2.GaussianBlur(anh_nho, (5, 5), 0)
        _nguong, ban_do = cv2.threshold(
            anh_mo, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        # Kích thước kernel theo cạnh ngắn ảnh (khoảng 2.5%, tối thiểu 3, số lẻ)
        co_kernel = max(3, int(round(min(cao_nho, rong_nho) * 0.025)))
        if co_kernel % 2 == 0:
            # Đảm bảo kernel vuông số lẻ
            co_kernel += 1
        # Kernel cho đóng/r mở vùng thẻ
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (co_kernel, co_kernel))
        # Đóng lỗ hổng bên trong thẻ rồi mở bỏ nhiễu nhỏ
        ban_do = cv2.morphologyEx(ban_do, cv2.MORPH_CLOSE, kernel, iterations=2)
        ban_do = cv2.morphologyEx(ban_do, cv2.MORPH_OPEN, kernel, iterations=1)
        # Tìm đường bao ngoài cùng của các vùng sáng
        cac_contour, _ = cv2.findContours(
            ban_do, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        # Tổng diện tích ảnh nhỏ để lọc thô trước khi xấp xỉ
        dien_tich_anh_nho = float(cao_nho * rong_nho)
        # Ngưỡng diện tích tối thiểu (dùng chung với bước kiểm tra tứ giác)
        nguong_dien_tich = float(
            _lay_gia_tri_cau_hinh(cau_hinh, "ti_le_dien_tich_the_ocr_toi_thieu")
        )
        # Danh sách ứng viên (diện tích, tứ giác toạ độ ảnh gốc)
        ung_vien = []
        # Duyệt từng đường bao
        for contour in cac_contour:
            # Diện tích contour trên ảnh nhỏ
            dien_tich = float(cv2.contourArea(contour))
            # Bỏ vùng quá nhỏ so với ngưỡng config hoặc gần kín cả ảnh
            if (
                dien_tich < nguong_dien_tich * dien_tich_anh_nho
                or dien_tich > 0.98 * dien_tich_anh_nho
            ):
                # Xét contour kế tiếp
                continue
            # Chu vi để xấp xỉ đa giác
            chu_vi = float(cv2.arcLength(contour, True))
            if chu_vi <= 0:
                # Bỏ contour suy biến
                continue
            # Xấp xỉ contour thành đa giác ít đỉnh
            da_giac = cv2.approxPolyDP(contour, 0.02 * chu_vi, True)
            # Nếu đúng 4 đỉnh lồi thì dùng luôn, ngược lại lấy hình chữ nhật xoay
            if len(da_giac) == 4 and cv2.isContourConvex(da_giac):
                # Tứ giác 4 đỉnh đã sắp xếp theo thứ tự chuẩn
                tu_giac_nho = _sap_xep_4_diem(da_giac.reshape(4, 2))
            else:
                # Hình chữ nhật xoay nhỏ nhất bao contour
                hop = cv2.minAreaRect(contour)
                # Bỏ hình suy biến
                if hop[1][0] <= 0 or hop[1][1] <= 0:
                    # Xét contour kế tiếp
                    continue
                # 4 đỉnh hình chữ nhật xoay đã sắp xếp
                tu_giac_nho = _sap_xep_4_diem(cv2.boxPoints(hop))
            # Contour phải lấp đầy tối thiểu 75% tứ giác (tránh vùng méo)
            dien_tich_tu_giac = _dien_tich_tu_giac(tu_giac_nho)
            if dien_tich_tu_giac <= 0 or dien_tich / dien_tich_tu_giac < 0.75:
                # Xét contour kế tiếp
                continue
            # Đưa 4 đỉnh về toạ độ ảnh gốc
            tu_giac = tu_giac_nho / ti_le_thu
            # Kiểm tra đủ diện tích, tỉ lệ cạnh thẻ và độ lồi trên ảnh gốc
            if not _tu_giac_hop_le(tu_giac, (cao_goc, rong_goc), cau_hinh):
                # Không đạt thì bỏ qua thẻ này (coi như không dò được)
                continue
            # Lưu ứng viên kèm diện tích để sắp xếp và chống trùng
            ung_vien.append((dien_tich_tu_giac / (ti_le_thu * ti_le_thu), tu_giac))
        # Sắp xếp thẻ lớn nhất trước
        ung_vien.sort(key=lambda phan_tu: phan_tu[0], reverse=True)
        # Lọc trùng theo khoảng cách tâm và giới hạn số thẻ
        ket_qua = []
        # Cạnh dài ảnh gốc để tính ngưỡng trùng tâm
        canh_dai_goc = float(max(cao_goc, rong_goc))
        for dien_tich, tu_giac in ung_vien:
            # Tâm tứ giác hiện tại
            tam = tu_giac.mean(axis=0)
            # Đã có thẻ khác cùng vùng thì bỏ
            if any(
                float(np.linalg.norm(tam - da_co.mean(axis=0)))
                < 0.15 * canh_dai_goc
                for da_co in ket_qua
            ):
                # Sang ứng viên kế tiếp
                continue
            # Thêm thẻ hợp lệ
            ket_qua.append(tu_giac.astype(np.float32))
            # Đủ số thẻ tối đa thì dừng
            if len(ket_qua) >= SO_THE_TOI_DA:
                # Dừng vòng lặp
                break
        # Trả danh sách tứ giác hợp lệ
        return ket_qua
    # Bắt mọi lỗi bất ngờ để pipeline quay về ảnh gốc
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi dữ liệu ảnh
        cau_hinh_logger().warning(
            "Lỗi khi phát hiện thẻ: %s", type(loi).__name__
        )
        # Không có thẻ hợp lệ
        return []


def nan_thang_the(anh, tu_giac, rong=None, cao=None):
    """Nắn tứ giác thẻ về khung chữ nhật rong x cao; lỗi trả None."""
    # Bọc try/except để trả None thay vì làm sập pipeline
    try:
        # Ảnh đầu vào phải hợp lệ
        if (
            anh is None
            or not isinstance(anh, np.ndarray)
            or anh.size == 0
            or anh.ndim not in (2, 3)
        ):
            # Không nắn được
            return None
        # Kích thước đích mặc định theo config nếu không truyền
        if rong is None:
            # Lấy chiều rộng chuẩn của thẻ
            rong = int(_lay_gia_tri_cau_hinh(None, "the_rong_chuan"))
        if cao is None:
            # Lấy chiều cao chuẩn của thẻ
            cao = int(_lay_gia_tri_cau_hinh(None, "the_cao_chuan"))
        # Kích thước đích phải là số nguyên dương
        rong = int(rong)
        cao = int(cao)
        if rong <= 0 or cao <= 0:
            # Không nắn được
            return None
        # Sắp xếp 4 đỉnh nguồn đúng thứ tự
        nguon = _sap_xep_4_diem(tu_giac)
        # 4 đỉnh đích tương ứng trên khung chữ nhật
        dich = np.array(
            [[0, 0], [rong - 1, 0], [rong - 1, cao - 1], [0, cao - 1]],
            dtype=np.float32,
        )
        # Ma trận biến đổi phối cảnh
        ma_tran = cv2.getPerspectiveTransform(nguon, dich)
        # Nắn ảnh về khung đích
        ket_qua = cv2.warpPerspective(
            anh, ma_tran, (rong, cao), flags=cv2.INTER_CUBIC
        )
        # Kiểm tra kết quả không rỗng
        if ket_qua is None or ket_qua.size == 0:
            # Nắn thất bại
            return None
        # Trả ảnh thẻ đã nắn
        return ket_qua
    # Lỗi bất ngờ -> trả None để pipeline dùng đường lui
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi dữ liệu ảnh
        cau_hinh_logger().warning(
            "Lỗi khi nắn thẳng thẻ: %s", type(loi).__name__
        )
        # Không nắn được
        return None
