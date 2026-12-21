# -*- coding: utf-8 -*-
"""Pipeline xử lý ảnh (G2.05 - bản tạm).

Hiện tại chỉ có hàm process_file() trả về dữ liệu giả theo BanGhi để thử
main.py và giao diện in kết quả. Sang G7.10 sẽ thay bằng pipeline thật:
đọc ảnh -> QR/OCR -> chuẩn hóa -> kiểm tra -> phân loại.
"""

from pathlib import Path

from core.models import BanGhi, tao_ly_do


# Hàm xử lý một ảnh (bản tạm: không đọc ảnh, trả dữ liệu giả)
def process_file(duong_dan) -> BanGhi:
    """Nhận đường dẫn ảnh, tạm trả về một BanGhi giả để chạy thử."""
    # Lấy tên file từ đường dẫn để hiển thị (kể cả đường dẫn tương đối)
    ten_file = Path(duong_dan).name

    # Dữ liệu giả: số CCCD hợp lệ theo quy ước L08 (Nam, sinh năm 1990)
    return BanGhi(
        ten_file=ten_file,
        so_cccd="001090000001",
        ho_ten="Nguyễn Văn An",
        ngay_sinh="15/03/1990",
        gioi_tinh="Nam",
        que_quan="Hà Nội",
        noi_thuong_tru="Số 1 đường Mẫu, Hà Nội",
        ngay_cap="01/01/2021",
        ngay_het_han=None,
        nguon="ocr",
        do_tin_cay=0.75,
        do_tin_cay_truong={"so_cccd": 0.72, "ho_ten": 0.90, "ngay_sinh": 0.88},
        trang_thai="can_xem_lai",
        # Lý do giả để kiểm tra cách hiển thị phần "Lý do"
        ly_do=[tao_ly_do("L05", "so_cccd", "Dòng 'so_cccd' đọc chưa chắc chắn")],
    )
