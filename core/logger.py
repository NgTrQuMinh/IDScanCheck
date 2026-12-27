# -*- coding: utf-8 -*-
"""Logger ghi ra file và tự động che số CCCD (G2.04).

Quy tắc bảo mật: KHÔNG BAO GIỜ ghi đủ 12 số CCCD vào log.
- Hàm che_so("001090000001") trả về "********0001" (8 dấu * + 4 số cuối).
- Bộ lọc BoLocCheSo tự động thay mọi chuỗi 12 chữ số trong tin nhắn log
  (kể cả giá trị truyền qua %s) thành dạng ********1234.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 core\\logger.py
"""

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Thư mục gốc dự án (cha của thư mục core)
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Đường dẫn file log mặc định (thư mục logs/ đã nằm trong .gitignore)
DUONG_DAN_LOG_MAC_DINH = GOC_DU_AN / "logs" / "app.log"

# Tên logger dùng chung trong dự án
TEN_LOGGER = "idscancheck"

# Mẫu tìm chuỗi 12 chữ số đứng riêng (không dính thêm chữ số trước/sau)
MAU_12_SO = re.compile(r"(?<!\d)(\d{12})(?!\d)")

# Mẫu nhận diện khóa có tiền tố phổ biến (sk-, xai-, AIza, gh..._); chỉ là lớp bảo vệ phụ
MAU_KHOA_TIEN_TO = re.compile(
    r"\b(?:sk-|xai-|AIza|gh[pousr]_|github_pat_|glpat-)[A-Za-z0-9_-]{8,}"
)

# Mẫu nhận diện token đứng sau chữ Bearer trong header Authorization
MAU_BEARER = re.compile(r"(?i)\b(Bearer)\s+[A-Za-z0-9._~+/=-]{8,}")

# Mẫu nhận diện phép gán cho tên biến chứa API_KEY/SECRET/TOKEN/PASSWORD
MAU_GAN_BI_MAT = re.compile(
    r"(?i)\b([A-Za-z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD)[A-Za-z0-9_]*)"
    r"\s*([:=])\s*['\"]?([^\s'\",;]+)"
)


# Hàm che token/khóa bí mật trong chuỗi trước khi ghi log
def che_bi_mat(van_ban: str) -> str:
    """Che token sau Bearer, khóa có tiền tố lạ và giá trị gán cho tên bí mật."""
    # Giá trị không phải chuỗi hoặc rỗng thì trả nguyên để không lỗi
    if not isinstance(van_ban, str) or not van_ban:
        # Trả lại giá trị gốc an toàn
        return van_ban
    # Che token đứng sau chữ Bearer, giữ lại chữ Bearer để đọc log dễ hiểu
    ket_qua = MAU_BEARER.sub(lambda khop: f"{khop.group(1)} ********", van_ban)
    # Che các khóa có tiền tố phổ biến (sk-, xai-, AIza, gh..._) bằng dấu sao
    ket_qua = MAU_KHOA_TIEN_TO.sub("********", ket_qua)
    # Che giá trị sau phép gán cho tên biến bí mật, giữ tên biến để đọc log
    ket_qua = MAU_GAN_BI_MAT.sub(
        lambda khop: f"{khop.group(1)}{khop.group(2)}********", ket_qua
    )
    # Trả chuỗi đã che bí mật
    return ket_qua


# Hàm che một số CCCD, chỉ giữ 4 ký tự cuối
def che_so(so_cccd) -> str:
    """Trả về chuỗi đã che, ví dụ "001090000001" -> "********0001"."""
    # Không có giá trị thì trả về dấu sao để không lộ gì
    if not so_cccd:
        return "********"
    # Đổi sang chuỗi và bỏ khoảng trắng thừa
    chuoi = str(so_cccd).strip()
    # Chuỗi ngắn (<= 4 ký tự) không cần che
    if len(chuoi) <= 4:
        return chuoi
    # Giữ đúng độ dài chuỗi, thay các ký tự đầu bằng * và giữ 4 ký tự cuối
    return "*" * (len(chuoi) - 4) + chuoi[-4:]


# Hàm che mọi chuỗi 12 chữ số xuất hiện trong một chuỗi văn bản
def che_chuoi_12_so(van_ban: str) -> str:
    """Thay mọi dãy 12 chữ số trong van_ban bằng dạng ********1234."""
    # Dùng regex thay thế từng chỗ khớp bằng 8 dấu * + 4 số cuối
    return MAU_12_SO.sub(lambda khop: "********" + khop.group(1)[-4:], van_ban)


# Hàm che một chuỗi vừa che bí mật vừa che dãy 12 chữ số
def _che_chuoi_log(van_ban: str) -> str:
    """Che API key/token rồi che mọi dãy 12 chữ số trong cùng một chuỗi."""
    # Che bí mật trước để không làm thay đổi dạng số CCCD
    da_che_bi_mat = che_bi_mat(van_ban)
    # Tiếp tục che mọi dãy 12 chữ số (số CCCD) như hành vi cũ
    return che_chuoi_12_so(da_che_bi_mat)


# Hàm che một giá trị bất kỳ (chuỗi, số, dict, tuple) có thể chứa số CCCD/bí mật
def _che_gia_tri(gia_tri):
    """Trả về giá trị đã che nếu là chuỗi/số chứa 12 chữ số hoặc bí mật."""
    # Chuỗi: che bí mật và che 12 chữ số trực tiếp
    if isinstance(gia_tri, str):
        return _che_chuoi_log(gia_tri)
    # Số nguyên: chuyển tạm sang chuỗi rồi che (12 số không bị đổi thành float)
    if isinstance(gia_tri, int):
        return che_chuoi_12_so(str(gia_tri))
    # Tuple: che từng phần tử
    if isinstance(gia_tri, tuple):
        return tuple(_che_gia_tri(x) for x in gia_tri)
    # Dictionary: che từng giá trị, giữ nguyên khóa
    if isinstance(gia_tri, dict):
        return {k: _che_gia_tri(v) for k, v in gia_tri.items()}
    # Các kiểu khác (float, None, ...) giữ nguyên
    return gia_tri


class BoLocCheSo(logging.Filter):
    """Bộ lọc logging tự động che chuỗi 12 chữ số và API key trong mọi dòng log."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Chuẩn bị nội dung log trước khi ghi ra file; luôn trả True để ghi."""
        # Che phần tin nhắn chính (record.msg)
        if isinstance(record.msg, str):
            record.msg = _che_chuoi_log(record.msg)
        # Che các tham số truyền vào %s (record.args)
        if record.args:
            record.args = _che_gia_tri(record.args)
        # Giữ lại dòng log
        return True


# Hàm cấu hình logger ghi ra file, gắn bộ lọc che số CCCD
def cau_hinh_logger(
    duong_dan_file=None,
    muc_do: int = logging.INFO,
) -> logging.Logger:
    """Tạo (hoặc lấy lại) logger chung, ghi ra file UTF-8 và tự che số CCCD."""
    # Lấy logger theo tên chung; gọi nhiều lần vẫn là cùng một đối tượng
    logger = logging.getLogger(TEN_LOGGER)
    # Đặt mức log tối thiểu (INFO: bỏ qua DEBUG)
    logger.setLevel(muc_do)
    # Không đẩy log lên logger gốc để tránh in trùng
    logger.propagate = False

    # Nếu đã cấu hình handler rồi thì không thêm lần nữa
    if logger.handlers:
        return logger

    # Xác định đường dẫn file log (mặc định logs/app.log)
    duong_dan = Path(duong_dan_file) if duong_dan_file else DUONG_DAN_LOG_MAC_DINH
    # Tạo thư mục cha (ví dụ logs/) nếu chưa có
    duong_dan.parent.mkdir(parents=True, exist_ok=True)

    # Handler ghi file, tự xoay file khi vượt ~1 MB, giữ tối đa 3 file cũ
    handler = RotatingFileHandler(
        duong_dan,
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    # Định dạng mỗi dòng log: thời gian | mức | logger | nội dung
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    # Gắn bộ lọc che số CCCD vào logger để MỌI handler sau này đều nhận bản ghi đã che
    bo_loc = BoLocCheSo()
    logger.addFilter(bo_loc)

    # Gắn bộ lọc che số CCCD vào handler để MỌI dòng ghi ra file đều được lọc
    handler.addFilter(bo_loc)

    # Gắn handler vào logger
    logger.addHandler(handler)
    return logger


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # 1. Thử hàm che_so với số CCCD giả
    print("Thử che_so('001090000001'):", che_so("001090000001"))
    print("Thử che_so(None):", che_so(None))

    # 2. Ghi vài dòng log có chứa số CCCD giả để xem bộ lọc hoạt động
    logger = cau_hinh_logger()
    logger.info("Bắt đầu xử lý ảnh mẫu, so_cccd=%s", "001090000001")
    logger.warning("Chuỗi 12 số lọt vào tin nhắn: 079099001234")
    logger.info("Nhiều tham số: file=%s, ma=%s", "co_qr_01.jpg", 123456789012)

    # 3. Đọc lại 3 dòng cuối trong file log để chứng minh đã được che
    print("Đã ghi log vào:", DUONG_DAN_LOG_MAC_DINH)
    if DUONG_DAN_LOG_MAC_DINH.exists():
        cac_dong = DUONG_DAN_LOG_MAC_DINH.read_text(encoding="utf-8").splitlines()
        print("3 dòng log cuối (số CCCD đã bị che):")
        for dong in cac_dong[-3:]:
            print(" ", dong)
