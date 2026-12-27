# -*- coding: utf-8 -*-
"""Chạy thử xử lý ảnh CCCD/PDF bằng dòng lệnh (G2.05, cập nhật ở G7.11, G13.01).

Cách dùng:
    .\\venv\\Scripts\\python.exe -X utf8 main.py data\\samples\\co_qr\\co_qr_01.jpg
    .\\venv\\Scripts\\python.exe -X utf8 main.py anh1.jpg anh2.jpg anh3.png
    .\\venv\\Scripts\\python.exe -X utf8 main.py ho_so.pdf

Tùy chọn:
    --hien-day-du   Hiện đầy đủ số CCCD khi in kết quả (mặc định chỉ hiện 4 số cuối).

Có thể truyền nhiều đường dẫn ảnh/PDF cùng lúc để xử lý theo lô:
- PDF được chuyển từng trang thành ảnh trong bộ nhớ (tối đa 10 trang, 200 dpi),
  mỗi trang là một bản ghi tên dạng "tên.pdf - trang k".
- Hiển thị tiến độ [i/n] sau mỗi ảnh/trang (PDF tính theo số trang).
- Phát hiện trùng số CCCD trên cả lô (mã L10).
- In kết quả theo 3 nhóm: Chắc chắn, Cần xem lại, Chưa rõ.
- Mặc định che số CCCD trên màn hình; log chỉ ghi số thứ tự, không ghi tên file gốc.
"""

import sys
from pathlib import Path

from config import MAU_NHOM, TEN_NHOM
from core.logger import cau_hinh_logger, che_so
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
def in_ban_ghi(ban_ghi, che_so_cccd=True):
    """In đủ trường dữ liệu, trạng thái và lý do; mặc định che số CCCD."""
    # Đường kẻ ngang cho đẹp
    print("=" * 52)
    print(f"KẾT QUẢ XỬ LÝ: {ban_ghi.ten_file}")
    print("=" * 52)

    # In từng trường dữ liệu; trường None hiển thị "(không có)"
    for ten_truong, nhan in CAC_TRUONG_HIEN_THI:
        # Lấy giá trị gốc của trường trên bản ghi
        gia_tri = getattr(ban_ghi, ten_truong)
        # Mặc định che số CCCD, chỉ giữ 4 số cuối; cờ tắt thì giữ đầy đủ
        if ten_truong == "so_cccd" and che_so_cccd and gia_tri:
            # Đổi số CCCD sang dạng ********1234 trước khi in
            gia_tri = che_so(gia_tri)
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
def in_tong_ket(ket_qua, che_so_cccd=True):
    """In số lượng từng nhóm và toàn bộ bản ghi theo thứ tự 3 nhóm."""
    # Cờ che số CCCD khi in chi tiết; mặc định bật theo yêu cầu bảo mật
    # (giá trị nhận vào có thể là False khi người dùng dùng --hien-day-du)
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
            # Truyền cờ che số CCCD xuống hàm in chi tiết
            in_ban_ghi(ban_ghi, che_so_cccd=che_so_cccd)


# Tách cờ --hien-day-du khỏi danh sách đường dẫn ảnh
def _tach_tham_so(ds_tham_so):
    """Trả (danh sách đường dẫn, có hiện đầy đủ số CCCD hay không)."""
    # Đổi về danh sách chuỗi để duyệt an toàn
    cac_tham_so = [str(x) for x in ds_tham_so]
    # Cờ hiện đầy đủ chỉ bật khi người dùng gõ đúng --hien-day-du
    hien_day_du = "--hien-day-du" in cac_tham_so
    # Bỏ cờ khỏi danh sách để phần còn lại đều là đường dẫn ảnh
    ds_duong_dan = [x for x in cac_tham_so if x != "--hien-day-du"]
    # Trả danh sách đường dẫn và trạng thái che số CCCD
    return ds_duong_dan, hien_day_du


# Hàm chính: đọc tham số dòng lệnh rồi xử lý cả lô ảnh
def main():
    """Nhận các đường dẫn ảnh từ tham số dòng lệnh và in kết quả theo 3 nhóm."""
    # Tách cờ --hien-day-du; mặc định che số CCCD khi hiển thị
    ds_tham_so, hien_day_du = _tach_tham_so(sys.argv[1:])
    # Không truyền đường dẫn nào thì in hướng dẫn rồi thoát
    if not ds_tham_so:
        print(
            "Cách dùng: python main.py [--hien-day-du] "
            "<đường dẫn ảnh hoặc PDF> [<đường dẫn ảnh hoặc PDF> ...]"
        )
        print("Ví dụ:     python main.py data\\samples\\co_qr\\co_qr_01.jpg")
        sys.exit(1)

    # Khởi tạo logger ghi ra logs/app.log (số CCCD đầy đủ tự bị bộ lọc che)
    logger = cau_hinh_logger()

    # Danh sách ảnh tồn tại thật để đưa vào pipeline
    danh_sach = []
    # Lọc các đường dẫn không tồn tại giống hành vi cũ của main.py
    for so_thu_tu, duong_dan in enumerate(ds_tham_so, start=1):
        # Báo lỗi và bỏ qua nếu không tìm thấy file
        if not Path(duong_dan).is_file():
            print(f"Không tìm thấy file ảnh hoặc PDF: {duong_dan}")
            # Ghi log bằng số thứ tự, không ghi tên file để tránh lộ dữ liệu cá nhân
            logger.warning("Không tìm thấy file ảnh hoặc PDF thứ %d", so_thu_tu)
            continue
        # Ghi log bắt đầu xử lý bằng số thứ tự ảnh, không ghi đường dẫn gốc
        logger.info("Bắt đầu xử lý ảnh thứ %d", so_thu_tu)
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

    # Ghi log kết quả cuối cùng: chỉ số thứ tự, trạng thái, mã lý do (không ghi tên/số CCCD)
    # Đếm số thứ tự bản ghi theo thứ tự xuất hiện trong kết quả
    so_thu_tu_ban_ghi = 0
    for ma_nhom in CAC_NHOM_HIEN_THI:
        for ban_ghi in ket_qua.get(ma_nhom, []):
            # Tăng số thứ tự trước khi ghi log
            so_thu_tu_ban_ghi += 1
            # Ghi log bằng số thứ tự thay cho tên file gốc
            logger.info(
                "Đã xử lý bản ghi thứ %d: trạng thái=%s, mã lý do=%s",
                so_thu_tu_ban_ghi,
                ban_ghi.trang_thai,
                [ly_do["ma"] for ly_do in ban_ghi.ly_do],
            )

    # In tổng kết và chi tiết theo 3 nhóm; chỉ hiện đủ số CCCD khi có cờ
    print()
    in_tong_ket(ket_qua, che_so_cccd=not hien_day_du)


# Chỉ chạy hàm main khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    main()
