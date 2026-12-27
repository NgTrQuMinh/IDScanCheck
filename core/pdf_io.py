# -*- coding: utf-8 -*-
"""Chuyển file PDF thành ảnh từng trang trong bộ nhớ (G13.01).

- dem_trang_pdf(duong_dan) -> (so_trang, ma_loi): đọc nhanh số trang để lên kế
  hoạch tiến độ; mã lỗi None / "khong_doc_duoc" / "qua_so_trang".
- pdf_thanh_anh(duong_dan) -> (danh_sach_anh_BGR, ma_loi): render từng trang ở
  200 dpi, giảm độ phân giải nếu cạnh dài vượt CANH_DAI_TOI_DA_PDF; mã lỗi
  None / "khong_doc_duoc" / "qua_so_trang".
- Mọi lỗi chỉ ghi loại lỗi vào log, không ghi tên file hay nội dung (G11.01).

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 core\\pdf_io.py
"""

import sys
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium

# Khi chạy trực tiếp file này, thêm thư mục gốc dự án vào sys.path
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import CANH_DAI_TOI_DA_PDF, DPI_PDF, SO_TRANG_PDF_TOI_DA
from core.logger import cau_hinh_logger

# Tỷ lệ điểm ảnh/point tiêu chuẩn của PDF (72 dpi)
DIEM_ANH_MOI_POINT = 72.0


# Đóng tài nguyên PDF an toàn, bỏ qua mọi lỗi khi đóng
def _dong_an_toan(doi_tuong):
    """Gọi close() nếu có, bỏ qua lỗi để không làm sập luồng xử lý."""
    # Không có đối tượng thì không làm gì
    if doi_tuong is None:
        # Kết thúc sớm
        return
    # Bọc try/except vì đóng tài nguyên chỉ là bước dọn dẹp
    try:
        # Đóng đối tượng pypdfium2
        doi_tuong.close()
    # Bỏ qua mọi lỗi khi đóng
    except Exception:
        # Không làm gì thêm
        pass


# Đọc nhanh số trang PDF; trả (so_trang, ma_loi)
def dem_trang_pdf(duong_dan):
    """Trả (số trang, mã lỗi) của file PDF mà không render trang nào."""
    # Logger chung, chỉ ghi loại lỗi không ghi tên file (G11.01)
    logger = cau_hinh_logger()
    # Đổi đường dẫn sang Path; đường dẫn sai kiểu coi như không đọc được
    try:
        # Tạo Path từ đường dẫn truyền vào
        duong_dan_path = Path(duong_dan)
        # File phải tồn tại thật và là file thường
        if not duong_dan_path.is_file():
            # Ghi log cảnh báo không kèm đường dẫn
            logger.warning("Không tìm thấy file PDF")
            # Báo không đọc được
            return 0, "khong_doc_duoc"
    # Đường dẫn không hợp lệ (None, kiểu lạ, ...)
    except Exception as loi:
        # Chỉ ghi loại lỗi
        logger.warning("Đường dẫn PDF không hợp lệ: %s", type(loi).__name__)
        # Báo không đọc được
        return 0, "khong_doc_duoc"
    # Tài liệu PDF sẽ được đóng trong finally
    tai_lieu = None
    # Số trang mặc định 0
    so_trang = 0
    # Mở tài liệu và đếm số trang; lỗi hỏng/mật khẩu -> không đọc được
    try:
        # Mở PDF không truyền mật khẩu (PDF có mật khẩu sẽ báo lỗi)
        tai_lieu = pdfium.PdfDocument(str(duong_dan_path))
        # Đếm số trang của tài liệu
        so_trang = len(tai_lieu)
    # Bắt mọi lỗi đọc PDF (file hỏng, rỗng, có mật khẩu, ...)
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi tên file/nội dung
        logger.warning("Không đọc được file PDF: %s", type(loi).__name__)
        # Báo không đọc được
        return 0, "khong_doc_duoc"
    # Luôn đóng tài liệu sau khi đếm
    finally:
        # Đóng an toàn nếu đã mở được
        _dong_an_toan(tai_lieu)
    # PDF không có trang nào coi như không đọc được
    if so_trang <= 0:
        # Ghi log ngắn gọn
        logger.warning("File PDF không có trang nào")
        # Báo không đọc được
        return so_trang, "khong_doc_duoc"
    # Quá số trang cho phép thì dừng trước khi render
    if so_trang > SO_TRANG_PDF_TOI_DA:
        # Ghi log không kèm tên file
        logger.warning("File PDF vượt quá số trang cho phép")
        # Báo quá số trang
        return so_trang, "qua_so_trang"
    # Hợp lệ: trả số trang và không có lỗi
    return so_trang, None


# Render toàn bộ trang PDF thành danh sách ảnh BGR trong bộ nhớ
def pdf_thanh_anh(duong_dan):
    """Trả (danh sách ảnh BGR từng trang, mã lỗi) cho file PDF."""
    # Logger chung, chỉ ghi loại lỗi không ghi tên file (G11.01)
    logger = cau_hinh_logger()
    # Đổi đường dẫn sang Path; đường dẫn sai kiểu coi như không đọc được
    try:
        # Tạo Path từ đường dẫn truyền vào
        duong_dan_path = Path(duong_dan)
        # File phải tồn tại thật và là file thường
        if not duong_dan_path.is_file():
            # Ghi log cảnh báo không kèm đường dẫn
            logger.warning("Không tìm thấy file PDF")
            # Báo không đọc được
            return [], "khong_doc_duoc"
    # Đường dẫn không hợp lệ (None, kiểu lạ, ...)
    except Exception as loi:
        # Chỉ ghi loại lỗi
        logger.warning("Đường dẫn PDF không hợp lệ: %s", type(loi).__name__)
        # Báo không đọc được
        return [], "khong_doc_duoc"
    # Tài liệu PDF sẽ được đóng trong finally
    tai_lieu = None
    # Bọc toàn bộ quá trình mở/render để mọi lỗi trả mã lỗi thay vì ném ra
    try:
        # Mở PDF không truyền mật khẩu (PDF có mật khẩu sẽ báo lỗi)
        tai_lieu = pdfium.PdfDocument(str(duong_dan_path))
        # Đếm số trang trước khi render
        so_trang = len(tai_lieu)
        # PDF không có trang nào coi như không đọc được
        if so_trang <= 0:
            # Ghi log ngắn gọn
            logger.warning("File PDF không có trang nào")
            # Báo không đọc được
            return [], "khong_doc_duoc"
        # Kiểm tra số trang trước khi render bất kỳ trang nào
        if so_trang > SO_TRANG_PDF_TOI_DA:
            # Ghi log không kèm tên file
            logger.warning("File PDF vượt quá số trang cho phép")
            # Báo quá số trang
            return [], "qua_so_trang"
        # Danh sách ảnh BGR theo thứ tự trang
        ds_anh = []
        # Render lần lượt từng trang
        for chi_so_trang in range(so_trang):
            # Trang và bitmap sẽ được đóng trong finally của vòng lặp
            trang = None
            bitmap = None
            # Bọc riêng từng trang để luôn giải phóng tài nguyên
            try:
                # Lấy trang theo chỉ số 0-based
                trang = tai_lieu[chi_so_trang]
                # Kích thước trang theo point (72 point = 1 inch)
                rong_point, cao_point = trang.get_size()
                # Cạnh dài nhất của trang theo point
                canh_dai_point = max(float(rong_point), float(cao_point))
                # Tỷ lệ scale mặc định để đạt DPI_PDF
                scale = DPI_PDF / DIEM_ANH_MOI_POINT
                # Giảm độ phân giải nếu trang khai báo quá lớn để cạnh dài vừa giới hạn
                if canh_dai_point > 0:
                    # Không cho cạnh dài vượt CANH_DAI_TOI_DA_PDF điểm ảnh
                    scale = min(scale, CANH_DAI_TOI_DA_PDF / canh_dai_point)
                # Render trang thành bitmap theo tỷ lệ đã tính
                bitmap = trang.render(scale=scale)
                # Chuyển bitmap thành mảng numpy BGR và sao chép để không phụ thuộc bitmap
                anh = np.array(bitmap.to_numpy(), copy=True)
                # Thêm ảnh trang vào danh sách kết quả
                ds_anh.append(anh)
            # Luôn đóng bitmap và trang dù render thành công hay lỗi
            finally:
                # Đóng bitmap trước
                _dong_an_toan(bitmap)
                # Sau đó đóng trang
                _dong_an_toan(trang)
        # Thiếu trang so với số đã đếm coi như không đọc được
        if len(ds_anh) != so_trang:
            # Ghi log ngắn gọn
            logger.warning("Không render đủ số trang PDF")
            # Báo không đọc được
            return [], "khong_doc_duoc"
        # Render thành công toàn bộ trang
        return ds_anh, None
    # Bắt mọi lỗi khi mở/render PDF (hỏng, mật khẩu, lỗi bộ nhớ, ...)
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi tên file/nội dung
        logger.warning("Không chuyển được PDF thành ảnh: %s", type(loi).__name__)
        # Báo không đọc được
        return [], "khong_doc_duoc"
    # Luôn đóng tài liệu PDF sau khi render xong hoặc gặp lỗi
    finally:
        # Đóng an toàn nếu đã mở được
        _dong_an_toan(tai_lieu)


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Thư mục gốc dự án để tìm file PDF mẫu
    goc = Path(__file__).resolve().parent.parent
    # Đường dẫn PDF mẫu nếu có
    duong_dan_mau = goc / "data" / "samples" / "mau.pdf"
    # Đếm trang thử
    so_trang, ma_loi = dem_trang_pdf(duong_dan_mau)
    print(f"Số trang PDF mẫu: {so_trang}, mã lỗi: {ma_loi}")
    # Render thử
    ds_anh, ma_loi = pdf_thanh_anh(duong_dan_mau)
    print(f"Số ảnh render được: {len(ds_anh)}, mã lỗi: {ma_loi}")
