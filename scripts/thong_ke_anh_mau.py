# -*- coding: utf-8 -*-
"""Đọc file nhãn data/samples/labels.csv và in số ảnh theo từng nhóm chất lượng.

Cách chạy:
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\thong_ke_anh_mau.py
"""

import csv
from collections import Counter
from pathlib import Path

# Thư mục gốc dự án (cha của thư mục scripts)
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Thư mục chứa ảnh mẫu giả và file nhãn
THU_MUC_MAU = GOC_DU_AN / "data" / "samples"
DUONG_DAN_NHAN = THU_MUC_MAU / "labels.csv"

# Thư mục chứa các file lỗi mẫu (không tính vào 30 ảnh mẫu)
THU_MUC_LOI = THU_MUC_MAU / "loi"

# Thứ tự in các nhóm chất lượng cho dễ đọc
THU_TU_NHOM = ["ro_net", "mo", "nghieng", "choi", "toi", "co_qr", "khong_qr", "thieu_goc"]


# Hàm đọc toàn bộ các dòng trong labels.csv
def doc_nhan():
    """Trả về danh sách các dòng nhãn (mỗi dòng là một dict)."""
    # Kiểm tra file nhãn có tồn tại chưa, nếu chưa thì hướng dẫn chạy script tạo ảnh
    if not DUONG_DAN_NHAN.exists():
        raise SystemExit(
            f"Chưa có file nhãn: {DUONG_DAN_NHAN}\n"
            "Hãy chạy scripts/tao_anh_mau.py trước để sinh ảnh mẫu và labels.csv."
        )

    # Mở file bằng utf-8-sig để đọc đúng tiếng Việt (file có BOM)
    with DUONG_DAN_NHAN.open("r", encoding="utf-8-sig", newline="") as f:
        # DictReader lấy tên cột ở dòng đầu làm khóa cho từng dòng
        return list(csv.DictReader(f))


# Hàm chính: đọc nhãn, đếm số ảnh theo nhóm rồi in ra màn hình
def main():
    # Đọc tất cả dòng nhãn trong labels.csv
    cac_dong = doc_nhan()

    # Đếm số ảnh của từng nhóm chất lượng
    dem_nhom = Counter(d["nhom"] for d in cac_dong)

    # Đếm số ảnh có QR còn nhìn thấy được (cột co_qr bằng 1)
    dem_qr = Counter(d["nhom"] for d in cac_dong if d["co_qr"] == "1")

    # Đếm số ảnh kỳ vọng có cảnh báo ảnh (cột canh_bao_anh_mong_doi khác rỗng)
    dem_canh_bao = Counter(d["canh_bao_anh_mong_doi"] for d in cac_dong if d["canh_bao_anh_mong_doi"])

    # Kiểm tra mỗi ảnh ghi trong nhãn có file thật trong thư mục data/samples không
    thieu_file = [d["ten_file"] for d in cac_dong if not (THU_MUC_MAU / d["ten_file"]).exists()]

    # In tổng số ảnh mẫu
    print(f"Tổng số ảnh mẫu: {len(cac_dong)}")
    print()

    # In bảng số ảnh theo từng nhóm chất lượng
    print(f"{'Nhóm chất lượng':<16} {'Số ảnh':>7} {'Có QR':>6}")
    print("-" * 33)

    # Ghép các nhóm chuẩn trước, nhóm lạ (nếu có) xếp sau cùng
    cac_nhom = THU_TU_NHOM + sorted(n for n in dem_nhom if n not in THU_TU_NHOM)
    for nhom in cac_nhom:
        # Chỉ in nhóm có ít nhất 1 ảnh
        if dem_nhom.get(nhom, 0):
            print(f"{nhom:<16} {dem_nhom[nhom]:>7} {dem_qr.get(nhom, 0):>6}")

    # In dòng tổng cộng
    print("-" * 33)
    print(f"{'Tổng cộng':<16} {sum(dem_nhom.values()):>7} {sum(dem_qr.values()):>6}")
    print()

    # In số ảnh kỳ vọng có cảnh báo ảnh (mo, qua_sang, ...)
    if dem_canh_bao:
        print("Số ảnh kỳ vọng có cảnh báo ảnh (cột canh_bao_anh_mong_doi):")
        for ma, so in sorted(dem_canh_bao.items()):
            print(f"  - {ma}: {so} ảnh")
        print()

    # In kết quả kiểm tra file ảnh có đủ hay không
    if thieu_file:
        print("CẢNH BÁO - thiếu file ảnh so với labels.csv:")
        for ten in thieu_file:
            print("  -", ten)
    else:
        print(f"Đã kiểm tra: đủ {len(cac_dong)} file ảnh tồn tại trong {THU_MUC_MAU}")

    # Liệt kê các file lỗi mẫu trong data/samples/loi (không tính vào 30 ảnh mẫu)
    if THU_MUC_LOI.exists():
        # Chỉ lấy file thật, bỏ qua README.md hướng dẫn
        cac_file_loi = sorted(
            p.name for p in THU_MUC_LOI.iterdir() if p.is_file() and p.name != "README.md"
        )
        print()
        print(f"File lỗi mẫu trong {THU_MUC_LOI} (không tính vào ảnh mẫu): {len(cac_file_loi)} file")
        for ten in cac_file_loi:
            print("  -", ten)


# Chỉ chạy hàm main khi chạy file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    main()
