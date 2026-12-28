# -*- coding: utf-8 -*-
"""Đọc ảnh an toàn từ đường dẫn (G3.02).

- Hàm doc_anh(duong_dan) trả về ảnh numpy (màu BGR) nếu đọc được,
  hoặc None nếu file không tồn tại / hỏng / không giải mã được.
- Trên Windows, cv2.imread() có thể không đọc được đường dẫn có dấu tiếng Việt,
  nên ở đây dùng np.fromfile() đọc byte rồi cv2.imdecode() giải mã thành ảnh.
- Mọi lỗi được ghi rõ ràng vào log (logs/app.log), không làm chương trình sập.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 core\\image_io.py
"""

import sys
from pathlib import Path

import cv2
import numpy as np

# Khi chạy trực tiếp file này (python core\\image_io.py), thêm thư mục gốc
# dự án vào sys.path để import được core.logger; khi được import bình thường
# từ main.py/app thì điều kiện này không chạy.
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.logger import cau_hinh_logger


# Hàm đọc một file ảnh từ đường dẫn, trả về mảng numpy BGR hoặc None
def doc_anh(duong_dan):
    """Đọc ảnh từ đường dẫn an toàn, trả về ảnh numpy (BGR) hoặc None."""
    # Lấy logger chung để ghi lại lý do khi không đọc được ảnh
    logger = cau_hinh_logger()

    # Đổi đường dẫn truyền vào sang kiểu Path cho dễ kiểm tra
    duong_dan = Path(duong_dan)

    # Kiểm tra file có tồn tại thật trên đĩa không (không phải thư mục)
    if not duong_dan.is_file():
        # Ghi log cảnh báo ngắn gọn, không kèm đường dẫn/tên file (G11.01)
        logger.warning("Không tìm thấy file ảnh")
        # Trả về None để nơi gọi biết là không đọc được
        return None

    # Đọc toàn bộ byte của file thành mảng numpy 1 chiều (kiểu uint8)
    # Cách này đọc được đường dẫn có dấu tiếng Việt trên Windows
    try:
        mang_byte = np.fromfile(str(duong_dan), dtype=np.uint8)
    except OSError as loi:
        # Bắt lỗi hệ điều hành (ví dụ không có quyền đọc, file đang bị khóa)
        # G11.01: chỉ ghi loại lỗi, không ghi đường dẫn/tên file gốc
        logger.warning("Không đọc được file ảnh: %s", type(loi).__name__)
        return None

    # File rỗng (0 byte) chắc chắn không phải ảnh hợp lệ
    if mang_byte.size == 0:
        # Ghi log cảnh báo file rỗng, không kèm đường dẫn (G11.01)
        logger.warning("File ảnh rỗng (0 byte)")
        # Trả về None để nơi gọi xử lý như ảnh lỗi
        return None

    # Giải mã mảng byte thành ảnh màu 3 kênh BGR (IMREAD_COLOR)
    try:
        anh = cv2.imdecode(mang_byte, cv2.IMREAD_COLOR)
    except cv2.error as loi:
        # Bắt lỗi OpenCV nếu dữ liệu ảnh quá kỳ dị khiến thư viện báo lỗi
        # G11.01: chỉ ghi loại lỗi, không ghi đường dẫn/tên file gốc
        logger.warning("Lỗi giải mã ảnh: %s", type(loi).__name__)
        return None

    # cv2.imdecode trả về None khi file không phải ảnh hoặc ảnh bị hỏng
    if anh is None:
        # Ghi log cảnh báo khi file hỏng, không kèm đường dẫn (G11.01)
        logger.warning("File ảnh hỏng hoặc không giải mã được")
        # Trả về None để nơi gọi chuyển bản ghi sang nhóm Chưa rõ (L03)
        return None

    # Đọc thành công: trả về ảnh numpy có dạng (cao, rộng, 3)
    return anh


# G13.02: giải mã ảnh trực tiếp từ bytes trong bộ nhớ (ảnh camera chưa ghi đĩa)
def doc_anh_tu_bytes(noi_dung):
    """Giải mã bytes ảnh thành mảng BGR; trả None nếu rỗng/hỏng/không phải ảnh."""
    # Lấy logger chung để ghi loại lỗi ngắn gọn, không ghi nội dung ảnh
    logger = cau_hinh_logger()
    # Không có dữ liệu thì không thể giải mã
    if not noi_dung:
        # Trả None để nơi gọi biết ảnh rỗng
        return None
    # Bọc lỗi numpy/OpenCV để không làm sập ứng dụng
    try:
        # Đổi bytes thành mảng uint8 1 chiều để cv2.imdecode đọc
        mang_byte = np.frombuffer(noi_dung, dtype=np.uint8)
        # Giải mã thành ảnh màu BGR 3 kênh
        anh = cv2.imdecode(mang_byte, cv2.IMREAD_COLOR)
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi dữ liệu ảnh
        logger.warning("Không giải mã được ảnh từ bộ nhớ: %s", type(loi).__name__)
        # Trả None để nơi gọi xử lý an toàn
        return None
    # Dữ liệu rỗng hoặc không phải ảnh thì cv2.imdecode trả None
    if anh is None:
        # Ghi log ngắn gọn
        logger.warning("Dữ liệu ảnh trong bộ nhớ rỗng hoặc hỏng")
        # Trả None để nơi gọi báo lỗi thân thiện
        return None
    # Trả ảnh BGR đã giải mã
    return anh


# Ghi một mảng ảnh BGR ra file PNG (dùng cho trang PDF tạm của G13.01)
def ghi_anh_png(duong_dan, anh):
    """Ghi ảnh BGR ra file PNG; trả True nếu thành công, False nếu lỗi."""
    # Không có ảnh thì coi như ghi thất bại
    if anh is None:
        # Trả False để nơi gọi biết không ghi được
        return False
    # Lấy logger chung để ghi loại lỗi, không ghi tên file (G11.01)
    logger = cau_hinh_logger()
    # Bọc các lỗi mã hóa/ghi file để không làm sập ứng dụng
    try:
        # Mã hóa ảnh BGR thành bộ đệm PNG trong bộ nhớ
        thanh_cong, bo_nho_png = cv2.imencode(".png", anh)
        # Không mã hóa được thì coi như thất bại
        if not thanh_cong:
            # Ghi log ngắn gọn, không kèm tên file
            logger.warning("Không mã hóa được ảnh PNG")
            # Báo thất bại
            return False
        # Ghi bytes PNG ra đĩa (an toàn với đường dẫn có dấu tiếng Việt)
        Path(duong_dan).write_bytes(bo_nho_png.tobytes())
        # Ghi thành công
        return True
    # Bắt mọi lỗi bất ngờ khi mã hóa/ghi file
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi đường dẫn/tên file (G11.01)
        logger.warning("Không ghi được file ảnh PNG: %s", type(loi).__name__)
        # Báo thất bại cho nơi gọi
        return False


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Thư mục gốc dự án để tạo đường dẫn ảnh mẫu cho gọn
    goc = Path(__file__).resolve().parent.parent

    # 1. Ảnh hợp lệ có QR mẫu
    duong_dan_hop_le = goc / "data" / "samples" / "co_qr" / "co_qr_01.jpg"
    anh = doc_anh(duong_dan_hop_le)
    if anh is None:
        print("Ảnh hợp lệ: KHÔNG đọc được (không đúng mong đợi)")
    else:
        print(f"Ảnh hợp lệ: đọc được, kích thước (cao, rộng, kênh) = {anh.shape}")

    # 2. File ảnh hỏng mẫu (nội dung chữ thường, không phải ảnh)
    duong_dan_hong = goc / "data" / "samples" / "loi" / "file_hong.jpg"
    anh_hong = doc_anh(duong_dan_hong)
    print(f"File ảnh hỏng: kết quả = {anh_hong} (mong đợi None)")

    # 3. File không tồn tại
    duong_dan_khong_co = goc / "data" / "samples" / "khong_co.jpg"
    anh_khong_co = doc_anh(duong_dan_khong_co)
    print(f"File không tồn tại: kết quả = {anh_khong_co} (mong đợi None)")

    # 4. Đường dẫn có dấu tiếng Việt: chép tạm 1 ảnh mẫu ra output rồi đọc thử
    thu_muc_tam = goc / "output"
    thu_muc_tam.mkdir(parents=True, exist_ok=True)
    duong_dan_co_dau = thu_muc_tam / "thử ảnh cccd có dấu.jpg"
    # Chép nội dung file ảnh mẫu sang đường dẫn có dấu tiếng Việt
    duong_dan_co_dau.write_bytes(duong_dan_hop_le.read_bytes())
    anh_co_dau = doc_anh(duong_dan_co_dau)
    if anh_co_dau is None:
        print("Đường dẫn có dấu tiếng Việt: KHÔNG đọc được (không đúng mong đợi)")
    else:
        print(f"Đường dẫn có dấu tiếng Việt: đọc được, kích thước = {anh_co_dau.shape}")
    # Xóa file tạm để không để lại rác trong thư mục output
    duong_dan_co_dau.unlink()
