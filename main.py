# -*- coding: utf-8 -*-
"""Chạy thử xử lý ảnh CCCD bằng dòng lệnh (G2.05, cập nhật ở G7.11).

Cách dùng:
    .\\venv\\Scripts\\python.exe -X utf8 main.py data\\samples\\co_qr\\co_qr_01.jpg
    .\\venv\\Scripts\\python.exe -X utf8 main.py anh1.jpg anh2.jpg anh3.png

Có thể truyền nhiều đường dẫn ảnh cùng lúc để xử lý theo lô:
- Hiển thị tiến độ [i/n] sau mỗi ảnh.
- Phát hiện trùng số CCCD trên cả lô (mã L10).
- In kết quả theo 3 nhóm: Chắc chắn, Cần xem lại, Chưa rõ.
"""

import sys
from pathlib import Path

from config import MAU_NHOM, TEN_NHOM
from core.logger import cau_hinh_logger
from core.pipeline import process_nhieu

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

# Thứ tự 3 nhóm khi in kết quả
CAC_NHOM_HIEN_THI = ("chac_chan", "can_xem_lai", "chua_ro")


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


# Hàm in bảng tổng kết số lượng ảnh theo 3 nhóm
def in_tong_ket(ket_qua):
    """In số lượng từng nhóm và toàn bộ bản ghi theo thứ tự 3 nhóm."""
    # Đường kẻ và tiêu đề tổng kết
    print("=" * 52)
    print("TỔNG KẾT XỬ LÝ LÔ ẢNH")
    print("=" * 52)

    # In số lượng từng nhóm
    for ma_nhom in CAC_NHOM_HIEN_THI:
        ten_nhom = TEN_NHOM.get(ma_nhom, ma_nhom)
        so_luong = len(ket_qua.get(ma_nhom, []))
        print(f"{ten_nhom:<16}: {so_luong} ảnh")
    print()

    # In chi tiết từng nhóm
    for ma_nhom in CAC_NHOM_HIEN_THI:
        danh_sach = ket_qua.get(ma_nhom, [])
        ten_nhom = TEN_NHOM.get(ma_nhom, ma_nhom)
        print(f"--- NHÓM: {ten_nhom.upper()} ({len(danh_sach)}) ---")
        # Nhóm rỗng thì chỉ báo không có ảnh
        if not danh_sach:
            print("(không có ảnh nào)")
            print()
            continue
        # In lần lượt từng bản ghi trong nhóm
        for ban_ghi in danh_sach:
            in_ban_ghi(ban_ghi)


# Hàm chính: đọc tham số dòng lệnh rồi xử lý cả lô ảnh
def main():
    """Nhận các đường dẫn ảnh từ tham số dòng lệnh và in kết quả theo 3 nhóm."""
    # Không truyền đường dẫn nào thì in hướng dẫn rồi thoát
    if len(sys.argv) < 2:
        print("Cách dùng: python main.py <đường dẫn ảnh> [<đường dẫn ảnh> ...]")
        print("Ví dụ:     python main.py data\\samples\\co_qr\\co_qr_01.jpg")
        sys.exit(1)

    # Khởi tạo logger ghi ra logs/app.log (số CCCD đầy đủ tự bị bộ lọc che)
    logger = cau_hinh_logger()

    # Danh sách ảnh tồn tại thật để đưa vào pipeline
    danh_sach = []
    # Lọc các đường dẫn không tồn tại giống hành vi cũ của main.py
    for duong_dan in sys.argv[1:]:
        # Báo lỗi và bỏ qua nếu không tìm thấy file
        if not Path(duong_dan).is_file():
            print(f"Không tìm thấy file ảnh: {duong_dan}")
            logger.warning("Không tìm thấy file ảnh: %s", duong_dan)
            continue
        # Ghi log bắt đầu xử lý (chỉ đường dẫn/tên file, không ghi dữ liệu nhạy cảm)
        logger.info("Bắt đầu xử lý ảnh: %s", duong_dan)
        # Thêm vào danh sách xử lý
        danh_sach.append(duong_dan)

    # Không còn ảnh hợp lệ nào để xử lý
    if not danh_sach:
        print("Không có ảnh hợp lệ để xử lý.")
        return

    # Hàm callback in tiến độ sau mỗi ảnh
    def bao_tien_do(da_xong, tong_so, ban_ghi):
        """In tiến độ [i/n] kèm tên file vừa xử lý."""
        print(f"[{da_xong}/{tong_so}] Đã xử lý: {ban_ghi.ten_file}")

    # Gọi pipeline xử lý cả lô (mặc định không dùng AI, có phát hiện trùng L10)
    ket_qua = process_nhieu(danh_sach, callback_tien_do=bao_tien_do)

    # Ghi log kết quả cuối cùng: chỉ tên file, trạng thái, mã lý do (không ghi số CCCD)
    for ma_nhom in CAC_NHOM_HIEN_THI:
        for ban_ghi in ket_qua.get(ma_nhom, []):
            logger.info(
                "Đã xử lý %s: trạng thái=%s, mã lý do=%s",
                ban_ghi.ten_file,
                ban_ghi.trang_thai,
                [ly_do["ma"] for ly_do in ban_ghi.ly_do],
            )

    # In tổng kết và chi tiết theo 3 nhóm
    print()
    in_tong_ket(ket_qua)


# Chỉ chạy hàm main khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    main()
