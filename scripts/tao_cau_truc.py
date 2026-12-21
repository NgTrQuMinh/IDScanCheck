# -*- coding: utf-8 -*-
"""Tạo cấu trúc thư mục và file rỗng cho dự án IDScanCheck (G2.01).

Cách chạy:
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\tao_cau_truc.py

Script chỉ tạo thứ còn thiếu, KHÔNG ghi đè file đã có nội dung.
Chạy lại nhiều lần vẫn an toàn.
"""

from pathlib import Path

# Thư mục gốc dự án (cha của thư mục scripts)
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Danh sách thư mục cần có, kèm vai trò của từng thư mục (mỗi thư mục một câu)
CAC_THU_MUC = {
    "app": "Giao diện web Streamlit cho người dùng (sẽ code ở G8).",
    "core": "Các module xử lý chính: đọc ảnh, QR, OCR, kiểm tra, phân loại, xuất file.",
    "data/samples": "Ảnh CCCD giả và file nhãn labels.csv để thử nghiệm.",
    "tests": "Các bài kiểm thử tự động bằng pytest (sẽ viết ở G10).",
    "output": "Nơi lưu file Excel/CSV xuất ra (không đưa lên Git, đã nằm trong .gitignore).",
    "logs": "Nơi ghi log chạy chương trình (không đưa lên Git, đã nằm trong .gitignore).",
}

# Danh sách file rỗng cần có; nếu file đã tồn tại thì giữ nguyên nội dung cũ
CAC_FILE = [
    # Gói giao diện
    "app/__init__.py",
    "app/app.py",
    # Gói xử lý chính
    "core/__init__.py",
    "core/models.py",       # G2.02: BanGhi, LyDo
    "core/normalize.py",    # G7.03–G7.04: chuẩn hóa dữ liệu
    "core/logger.py",       # G2.04: logging + che số CCCD
    "core/image_io.py",     # G3.02: đọc ảnh an toàn
    "core/qr_reader.py",    # G3.03–G3.07: đọc QR + tách chuỗi QR
    "core/preprocess.py",   # G4: đánh giá ảnh, nắn thẳng, tiền xử lý
    "core/ocr.py",          # G5: PaddleOCR + tách trường
    "core/validators.py",   # G7: kiểm tra dữ liệu, đối chiếu QR/OCR
    "core/classifier.py",   # G7: phân loại 3 nhóm, L10
    "core/pipeline.py",     # G7.10–G7.11: process_file, process_nhieu
    "core/exporter.py",     # G9: xuất Excel/CSV
    "core/ai_client.py",    # G6 (tùy chọn): gọi AI chuẩn hóa
    # Gói kiểm thử
    "tests/__init__.py",
    # File ở thư mục gốc dự án
    "config.py",            # G2.03: cấu hình CAU_HINH + hằng số
    "main.py",              # G2.05: chạy thử bằng dòng lệnh
]


# Hàm chính: tạo thư mục và file rỗng còn thiếu rồi in kết quả
def main():
    # Đếm số thư mục/file mới tạo để báo cho người dùng
    so_thu_muc_moi = 0
    so_file_moi = 0

    # Duyệt từng thư mục cần có
    for duong_dan_tuong_doi in CAC_THU_MUC:
        # Ghép đường dẫn tương đối vào thư mục gốc dự án
        duong_dan = GOC_DU_AN / duong_dan_tuong_doi
        # Chỉ tạo nếu thư mục chưa tồn tại
        if not duong_dan.exists():
            # parents=True: tạo cả thư mục cha (ví dụ data/ trước data/samples)
            duong_dan.mkdir(parents=True, exist_ok=True)
            print(f"Đã tạo thư mục: {duong_dan_tuong_doi}/")
            so_thu_muc_moi += 1

    # Duyệt từng file rỗng cần có
    for duong_dan_tuong_doi in CAC_FILE:
        # Ghép đường dẫn tương đối vào thư mục gốc dự án
        duong_dan = GOC_DU_AN / duong_dan_tuong_doi
        # Đảm bảo thư mục cha của file tồn tại
        duong_dan.parent.mkdir(parents=True, exist_ok=True)
        # Chỉ tạo file rỗng nếu file chưa tồn tại (không ghi đè nội dung cũ)
        if not duong_dan.exists():
            duong_dan.touch()
            print(f"Đã tạo file rỗng: {duong_dan_tuong_doi}")
            so_file_moi += 1

    # In tổng kết số thứ đã tạo
    print()
    print(f"Tổng kết: tạo mới {so_thu_muc_moi} thư mục, {so_file_moi} file rỗng.")
    if so_thu_muc_moi == 0 and so_file_moi == 0:
        print("Cấu trúc thư mục đã đầy đủ, file cũ được giữ nguyên.")

    # In vai trò từng thư mục trong một câu
    print()
    print("Vai trò các thư mục:")
    for thu_muc, vai_tro in CAC_THU_MUC.items():
        print(f"  - {thu_muc}/: {vai_tro}")


# Chỉ chạy hàm main khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    main()
