# -*- coding: utf-8 -*-
"""Chạy thử xử lý ảnh bằng dòng lệnh (G2.05).

Cách dùng:
    .\\venv\\Scripts\\python.exe -X utf8 main.py data\\samples\\co_qr\\co_qr_01.jpg

Có thể truyền nhiều đường dẫn ảnh cùng lúc để xử lý lần lượt.
Hiện process_file() còn trả dữ liệu giả; sang G7 sẽ thay bằng xử lý thật.
"""

import sys
from pathlib import Path

from config import MAU_NHOM, TEN_NHOM
from core.logger import cau_hinh_logger
from core.pipeline import process_file

# Danh sách trường hiển thị theo thứ tự, kèm nhãn tiếng Việt có dấu
CAC_TRUONG_HIEN_THI = [
    ("so_cccd", "Số CCCD"),
    ("ho_ten", "Họ tên"),
    ("ngay_sinh", "Ngày sinh"),
    ("gioi_tinh", "Giới tính"),
    ("que_quan", "Quê quán"),
    ("noi_thuong_tru", "Nơi thường trú"),
    ("ngay_cap", "Ngày cấp"),
    ("ngay_het_han", "Có giá trị đến"),
]


# Hàm in kết quả một bản ghi ra màn hình cho dễ đọc
def in_ban_ghi(ban_ghi):
    """In đầy đủ trường dữ liệu, trạng thái và lý do của một BanGhi."""
    # Đường kẻ ngang cho đẹp
    print("=" * 52)
    print(f"KẾT QUẢ XỬ LÝ: {ban_ghi.ten_file}")
    print("=" * 52)

    # In từng trường dữ liệu; trường None hiển thị "(không có)"
    for ten_truong, nhan in CAC_TRUONG_HIEN_THI:
        gia_tri = getattr(ban_ghi, ten_truong)
        print(f"{nhan:<16}: {gia_tri if gia_tri is not None else '(không có)'}")

    # In nguồn dữ liệu và độ tin cậy (nếu có)
    print(f"{'Nguồn dữ liệu':<16}: {ban_ghi.nguon}")
    if ban_ghi.do_tin_cay is not None:
        print(f"{'Độ tin cậy':<16}: {ban_ghi.do_tin_cay}")

    # In nhóm kết quả kèm tên tiếng Việt và mã màu
    ten_nhom = TEN_NHOM.get(ban_ghi.trang_thai, ban_ghi.trang_thai)
    mau_nhom = MAU_NHOM.get(ban_ghi.trang_thai, "")
    print(f"{'Trạng thái':<16}: {ten_nhom} ({ban_ghi.trang_thai}, {mau_nhom})")

    # In danh sách lý do nghi ngờ (nếu có)
    if ban_ghi.ly_do:
        print("Lý do:")
        for ly_do in ban_ghi.ly_do:
            print(f"  - [{ly_do['ma']}] {ly_do['thong_bao']} (trường: {ly_do['truong']})")
    else:
        print("Lý do          : (không có)")
    print()


# Hàm chính: đọc tham số dòng lệnh rồi xử lý từng ảnh
def main():
    """Nhận đường dẫn ảnh từ tham số dòng lệnh và in kết quả."""
    # Không truyền đường dẫn nào thì in hướng dẫn rồi thoát
    if len(sys.argv) < 2:
        print("Cách dùng: python main.py <đường dẫn ảnh> [<đường dẫn ảnh> ...]")
        print("Ví dụ:     python main.py data\\samples\\co_qr\\co_qr_01.jpg")
        sys.exit(1)

    # Khởi tạo logger ghi ra logs/app.log (số CCCD đầy đủ tự bị bộ lọc che)
    logger = cau_hinh_logger()

    # Lặp qua từng đường dẫn ảnh người dùng truyền vào
    for duong_dan in sys.argv[1:]:
        # Kiểm tra file ảnh có tồn tại thật trên đĩa không trước khi xử lý
        if not Path(duong_dan).is_file():
            print(f"Không tìm thấy file ảnh: {duong_dan}")
            logger.warning("Không tìm thấy file ảnh: %s", duong_dan)
            continue

        # Ghi log bắt đầu xử lý (chỉ tên file, không ghi dữ liệu nhạy cảm)
        logger.info("Bắt đầu xử lý ảnh: %s", duong_dan)

        # Gọi hàm xử lý (hiện là bản giả) và in kết quả
        ban_ghi = process_file(duong_dan)
        in_ban_ghi(ban_ghi)

        # Ghi log kết quả: tên file, trạng thái, mã lý do (không ghi số CCCD)
        logger.info(
            "Đã xử lý %s: trạng thái=%s, mã lý do=%s",
            ban_ghi.ten_file,
            ban_ghi.trang_thai,
            [ly_do["ma"] for ly_do in ban_ghi.ly_do],
        )


# Chỉ chạy hàm main khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    main()
