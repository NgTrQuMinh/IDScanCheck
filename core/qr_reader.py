# -*- coding: utf-8 -*-
"""Nhận diện và giải mã mã QR trên ảnh CCCD (G3.03 + G3.04).

- Hàm doc_qr(anh) nhận ảnh numpy BGR (kết quả của core.image_io.doc_anh).
- Trả về tuple (chuoi_qr, ten_bien_the):
  - Đọc thành công: chuoi_qr là nội dung QR, ten_bien_the là tên biến thể đã đọc được.
  - Không đọc được hoặc gặp lỗi: trả (None, None), không bao giờ làm sập chương trình.
- Ưu tiên chuỗi QR chứa ký tự '|' (định dạng QR CCCD). Chuỗi không có '|' chỉ giữ làm
  phương án dự phòng, chỉ trả về khi đã thử hết biến thể mà không ra chuỗi có '|'.
- Lưu ý: kiểu trả về tuple này đã đổi so với mô tả G3.03 gốc (chỉ trả chuỗi hoặc None)
  để trả thêm tên biến thể phục vụ ghi log (yêu cầu của G3.04).
- Các biến thể thử lại khi ảnh gốc không đọc được (hoặc chỉ ra chuỗi không có '|'):
  phóng to 1.5x, phóng to 2x, làm nét. Các biến thể ảnh xám, CLAHE, xoay 90 độ đã thử
  nhưng không cứu được ảnh nào nên đã bỏ cho gọn (chi tiết ở docs/HUONG_DAN_G3.md).

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 core\\qr_reader.py
"""

import logging
import sys
from pathlib import Path

import cv2
import numpy as np
from pyzbar.pyzbar import decode

# Khi chạy trực tiếp file này (python core\\qr_reader.py), thêm thư mục gốc dự án
# vào sys.path để import được core.logger; khi được import từ main.py/app thì
# điều kiện này không chạy.
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.logger import TEN_LOGGER, cau_hinh_logger

# Ký tự đặc trưng của chuỗi QR CCCD (các trường cách nhau bằng dấu |)
KY_TU_PHAN_CACH = "|"


# Hàm giải mã QR trên MỘT ảnh, tách rõ chuỗi có '|' và chuỗi dự phòng không có '|'
def _doc_qr_tren_anh(anh):
    """Giải mã QR trên một ảnh, trả về (chuoi_co_pipe, chuoi_du_phong)."""
    # Gọi pyzbar để tìm tất cả mã QR có trong ảnh
    cac_ma = decode(anh)

    # Biến lưu chuỗi đầu tiên không có '|' để làm phương án dự phòng
    chuoi_du_phong = None

    # Duyệt từng mã QR mà pyzbar tìm được
    for ma in cac_ma:
        # Lấy dữ liệu thô (bytes) của mã QR
        du_lieu = ma.data
        # Đổi bytes sang chuỗi tiếng Việt; bỏ ký tự hỏng nếu có
        if isinstance(du_lieu, (bytes, bytearray)):
            chuoi = du_lieu.decode("utf-8", errors="ignore")
        else:
            # Trường hợp dữ liệu không phải bytes thì đổi tạm sang chuỗi
            chuoi = str(du_lieu)

        # Bỏ qua chuỗi rỗng
        if not chuoi:
            continue

        # Nếu chuỗi có '|' thì đây là chuỗi QR CCCD ưu tiên: trả về ngay
        if KY_TU_PHAN_CACH in chuoi:
            return chuoi, None

        # Chuỗi không có '|' chỉ giữ làm dự phòng (nếu chưa có dự phòng nào)
        if chuoi_du_phong is None:
            chuoi_du_phong = chuoi

    # Không có chuỗi nào chứa '|', trả về chuỗi dự phòng (có thể là None)
    return None, chuoi_du_phong


# Hàm tạo biến thể phóng to ảnh lên 1.5 lần
def _phong_to_1_5(anh):
    """Phóng to ảnh 1.5 lần để QR nhỏ dễ đọc hơn."""
    # resize với tỉ lệ 1.5, nội suy BICUBIC cho ảnh mượt
    return cv2.resize(anh, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)


# Hàm tạo biến thể phóng to ảnh lên 2 lần
def _phong_to_2_0(anh):
    """Phóng to ảnh 2 lần để QR nhỏ dễ đọc hơn."""
    # resize với tỉ lệ 2.0, nội suy BICUBIC cho ảnh mượt
    return cv2.resize(anh, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)


# Hàm tạo biến thể làm nét ảnh để QR bị mờ dễ đọc hơn
def _lam_net(anh):
    """Làm nét ảnh bằng bộ lọc kernel dạng sharpen."""
    # Kernel làm nét: giữ tâm trọng số 5, trừ 4 ô xung quanh
    kernel = np.array(
        [[0, -1, 0],
         [-1, 5, -1],
         [0, -1, 0]],
        dtype=np.float32,
    )
    # Áp kernel lên toàn ảnh để tăng độ sắc nét cạnh
    return cv2.filter2D(anh, -1, kernel)


# Danh sách biến thể theo đúng thứ tự sẽ thử, kèm tên để trả về/log
CAC_BIEN_THE = [
    ("phong_to_1_5", _phong_to_1_5),  # Phóng to 1.5 lần
    ("phong_to_2_0", _phong_to_2_0),  # Phóng to 2 lần
    ("lam_net", _lam_net),            # Làm nét ảnh
]


# Hàm chính: đọc QR từ ảnh, thử thêm các biến thể nếu ảnh gốc chưa ra chuỗi có '|'
def doc_qr(anh):
    """Trả về (chuoi_qr, ten_bien_the), hoặc (None, None) nếu không đọc được."""
    # Mọi lỗi bất ngờ đều được bắt để luôn trả (None, None), không làm sập chương trình
    try:
        # Lấy logger chung để ghi lại các lỗi khi thử biến thể
        logger = cau_hinh_logger()

        # Ảnh None thì không thể đọc QR
        if anh is None:
            # Ghi log ngắn gọn để biết đã bỏ qua vì ảnh rỗng
            logger.warning("Không đọc QR: ảnh đầu vào là None")
            # Trả thất bại theo đúng quy ước
            return None, None

        # Kiểm tra ảnh phải là mảng numpy có dữ liệu (không phải mảng rỗng)
        if not isinstance(anh, np.ndarray) or anh.size == 0:
            # Ghi log khi ảnh sai kiểu hoặc rỗng
            logger.warning("Không đọc QR: ảnh đầu vào không hợp lệ hoặc rỗng")
            # Trả thất bại theo đúng quy ước
            return None, None

        # Đảm bảo mảng nằm liên tục trong bộ nhớ để pyzbar đọc ổn định
        anh = np.ascontiguousarray(anh)

        # Thử đọc QR trên ảnh gốc trước
        chuoi_co_pipe, chuoi_du_phong_goc = _doc_qr_tren_anh(anh)

        # Nếu ảnh gốc ra chuỗi có '|' thì dừng ngay và trả về biến thể "goc"
        if chuoi_co_pipe is not None:
            return chuoi_co_pipe, "goc"

        # Chuẩn bị chỗ lưu phương án dự phòng (chuỗi không có '|') nếu có
        phuong_an_du_phong = None

        # Ảnh gốc có chuỗi không '|' thì giữ làm dự phòng, vẫn tiếp tục thử biến thể
        if chuoi_du_phong_goc is not None:
            phuong_an_du_phong = (chuoi_du_phong_goc, "goc")

        # Thử lần lượt từng biến thể cho tới khi gặp chuỗi có '|'
        for ten_bien_the, ham_tao_anh in CAC_BIEN_THE:
            # Bọc riêng từng biến thể để lỗi một biến thể không dừng cả quá trình
            try:
                # Tạo ảnh biến thể từ ảnh gốc
                anh_bien_the = ham_tao_anh(anh)

                # Bỏ qua nếu biến thể tạo ra ảnh rỗng/None
                if anh_bien_the is None or anh_bien_the.size == 0:
                    continue

                # Đọc QR trên ảnh biến thể
                chuoi_co_pipe, chuoi_du_phong = _doc_qr_tren_anh(anh_bien_the)
            except Exception as loi:
                # Ghi log tên biến thể bị lỗi (không ghi nội dung QR)
                logger.warning(
                    "Lỗi khi thử biến thể QR %s: %s",
                    ten_bien_the,
                    type(loi).__name__,
                )
                # Thử tiếp biến thể kế tiếp
                continue

            # Nếu biến thể ra chuỗi có '|' thì dừng ngay và trả về tên biến thể này
            if chuoi_co_pipe is not None:
                return chuoi_co_pipe, ten_bien_the

            # Nếu chưa có dự phòng và biến thể này ra chuỗi không có '|' thì lưu lại
            if phuong_an_du_phong is None and chuoi_du_phong is not None:
                phuong_an_du_phong = (chuoi_du_phong, ten_bien_the)

        # Đã thử hết biến thể mà không có chuỗi nào chứa '|'
        if phuong_an_du_phong is not None:
            # Trả về chuỗi dự phòng không có '|' (kèm tên biến thể đã đọc được)
            return phuong_an_du_phong

        # Không đọc được chuỗi QR nào ở mọi biến thể
        return None, None

    except Exception as loi:
        # Nếu có lỗi bất ngờ ngoài dự kiến, cố ghi log rồi vẫn trả (None, None)
        try:
            # Lấy logger cơ bản để ghi loại lỗi (không ghi dữ liệu nhạy cảm)
            logging.getLogger(TEN_LOGGER).warning(
                "Lỗi bất ngờ khi đọc QR: %s", type(loi).__name__
            )
        except Exception:
            # Ghi log cũng lỗi thì bỏ qua, không để sập chương trình
            pass
        # Luôn trả thất bại theo đúng quy ước
        return None, None


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    from core.image_io import doc_anh

    # Thư mục gốc dự án để tạo đường dẫn ảnh mẫu cho gọn
    goc = Path(__file__).resolve().parent.parent

    # 1. Thử vài ca minh họa: có QR, không QR, thiếu góc, ảnh None
    cac_ca_minh_hoa = [
        ("co_qr/co_qr_01.jpg", goc / "data" / "samples" / "co_qr" / "co_qr_01.jpg"),
        ("nghieng/nghieng_01.jpg", goc / "data" / "samples" / "nghieng" / "nghieng_01.jpg"),
        ("ro_net/ro_net_01.jpg", goc / "data" / "samples" / "ro_net" / "ro_net_01.jpg"),
        ("thieu_goc/thieu_goc_01.jpg", goc / "data" / "samples" / "thieu_goc" / "thieu_goc_01.jpg"),
    ]

    # Duyệt từng ca minh họa
    for nhan, duong_dan in cac_ca_minh_hoa:
        # Đọc ảnh an toàn (có thể trả None nếu lỗi)
        anh = doc_anh(duong_dan)
        # Đọc QR từ ảnh vừa đọc
        chuoi_qr, ten_bien_the = doc_qr(anh)
        # In kết quả gọn gàng
        if chuoi_qr is None:
            print(f"{nhan}: ({chuoi_qr}, {ten_bien_the})")
        else:
            print(f"{nhan}: biến thể={ten_bien_the}, nội dung={chuoi_qr}")

    # Thử ảnh None: phải trả (None, None), không sập
    print(f"anh=None: {doc_qr(None)}")

    # 2. Thử toàn bộ 8 ảnh QR mẫu (4 ảnh co_qr + 4 ảnh nghieng)
    print()
    print("Kiểm tra 8 ảnh QR mẫu:")
    # Lặp qua 2 nhóm ảnh có QR trong bộ mẫu
    for ten_nhom in ("co_qr", "nghieng"):
        # Lấy tất cả file ảnh trong nhóm, sắp xếp theo tên
        for duong_dan in sorted((goc / "data" / "samples" / ten_nhom).iterdir()):
            # Chỉ xử lý file ảnh jpg/jpeg/png (bỏ qua thư mục, file lạ nếu có)
            if duong_dan.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            # Đọc ảnh rồi đọc QR
            anh = doc_anh(duong_dan)
            chuoi_qr, ten_bien_the = doc_qr(anh)
            # Đánh dấu có chuỗi chứa '|' đúng định dạng QR CCCD hay không
            co_pipe = chuoi_qr is not None and KY_TU_PHAN_CACH in chuoi_qr
            # In tên file, biến thể đã đọc được và kết quả có '|' hay không
            print(
                f"  - {ten_nhom}/{duong_dan.name}: "
                f"biến thể={ten_bien_the}, có '|'={co_pipe}"
            )
