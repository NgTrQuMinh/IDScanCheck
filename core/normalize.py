# -*- coding: utf-8 -*-
"""Chuẩn hóa giới tính và họ tên CCCD (G7.03–G7.04).

Gồm 2 hàm chính (theo docs/CLASSIFICATION_RULES.md mục 4 và mục 7):
- chuan_hoa_gioi_tinh(chuoi) -> (gia_tri, ly_do):
    - Chuẩn hóa Unicode NFC, bỏ khoảng trắng thừa, không phân biệt hoa/thường.
    - Nhận: Nam, Male, M -> "Nam"; Nữ, Nu, Female, F -> "Nữ".
    - None/chuỗi rỗng/toàn khoảng trắng -> (None, []) để phần thiếu trường tự
      sinh L01 nếu trường này bắt buộc (hiện gioi_tinh chưa bắt buộc).
    - Giá trị không nhận ra -> (None, ["Không nhận ra giới tính (...)"])
      để dùng cho mã L01/kiểm tra phía sau.
- chuan_hoa_ho_ten(chuoi) -> (ten_da_chuan_hoa, ly_do):
    - None/chuỗi rỗng/toàn khoảng trắng -> (None, []) để phần thiếu trường
      tự sinh L01.
    - Chuẩn hóa Unicode NFC, bỏ khoảng trắng đầu/cuối, gộp nhiều khoảng trắng
      thành một, viết hoa chữ cái đầu mỗi từ và viết thường các chữ còn lại
      (giữ nguyên dấu tiếng Việt).
    - Ký tự hợp lệ theo L11: chữ cái, khoảng trắng, dấu gạch ngang "-", dấu chấm ".".
    - Có chữ số -> thêm lý do "Họ tên có chữ số".
    - Có ký tự khác ngoài tập hợp trên -> thêm lý do "Họ tên có ký tự lạ".
    - Vẫn trả tên đã chuẩn hóa kèm lý do để người dùng thấy và sửa, không xóa dữ liệu.
- Cả 2 hàm đều trả danh sách lý do (list[str], rỗng nếu không có lỗi/thiếu dữ liệu)
  để đồng bộ với kiem_tra_so_cccd/kiem_tra_ngay_sinh ở G7.01–G7.02; đầu vào
  không phải chuỗi trả (None, [lý do]) và không làm sập chương trình.

Cách chạy thử (tự kiểm tra offline, không đọc ảnh, không gọi mạng):
    .\\venv\\Scripts\\python.exe -X utf8 core\\normalize.py

Kết quả mong đợi:
- In các dòng "[OK] ..." cho từng ca kiểm tra giới tính và họ tên.
- Dòng cuối: "Tất cả kiểm tra G7.03–G7.04: OK", mã thoát 0.
"""

import sys
import unicodedata
from typing import Optional

# Bảng quy đổi giới tính sau khi đã chuẩn hóa khoảng trắng và chữ thường (casefold)
BANG_GIOI_TINH = {
    # Các cách ghi nam theo đặc tả mục 7
    "nam": "Nam",
    "male": "Nam",
    "m": "Nam",
    # Các cách ghi nữ theo đặc tả mục 7 (đã gồm cả "nữ" có dấu và "nu" không dấu)
    "nữ": "Nữ",
    "nu": "Nữ",
    "female": "Nữ",
    "f": "Nữ",
}

# Câu báo lỗi khi giá trị giới tính không nhận ra
THONG_BAO_GIOI_TINH_LA = "Không nhận ra giới tính (chỉ nhận Nam hoặc Nữ)"


# Hàm dùng chung: chuẩn hóa Unicode NFC và gom khoảng trắng thừa
def _chuan_hoa_khoang_trang(chuoi: str) -> str:
    """Đưa chuỗi về NFC, bỏ khoảng trắng đầu/cuối và gộp khoảng trắng giữa."""
    # Chuẩn hóa tổ hợp dấu tiếng Việt về dạng dựng sẵn (NFC) để so khớp ổn định
    chuoi_nfc = unicodedata.normalize("NFC", chuoi)
    # split() tách theo mọi khoảng trắng (dấu cách, tab, xuống dòng) và bỏ phần rỗng
    cac_tu = chuoi_nfc.split()
    # Nối lại bằng đúng một dấu cách giữa các từ
    return " ".join(cac_tu)


# G7.03: chuẩn hóa giới tính, trả (Nam/Nữ/None, danh sách lý do)
def chuan_hoa_gioi_tinh(chuoi: Optional[str]) -> tuple[Optional[str], list[str]]:
    """Chuẩn hóa giới tính về 'Nam' hoặc 'Nữ'; không nhận ra trả None kèm lý do."""
    # None coi như chưa có dữ liệu, để phần kiểm tra trường bắt buộc xử lý L01
    if chuoi is None:
        # Không có lý do lỗi nào ở bước chuẩn hóa
        return None, []
    # Đầu vào không phải chuỗi thì báo lỗi rõ ràng, không gọi str() mù quáng
    if not isinstance(chuoi, str):
        # Trả None kèm lý do để không làm sập chương trình
        return None, ["Giới tính phải là chuỗi"]
    # Chuẩn hóa NFC và khoảng trắng trước khi so khớp
    da_chuan_hoa = _chuan_hoa_khoang_trang(chuoi)
    # Chuỗi rỗng hoặc toàn khoảng trắng cũng coi như thiếu dữ liệu
    if not da_chuan_hoa:
        # Trả None, không kèm lý do để phần thiếu trường tự sinh L01 nếu cần
        return None, []
    # Không phân biệt hoa/thường (casefold xử lý tốt chữ có dấu tiếng Việt)
    khoa = da_chuan_hoa.casefold()
    # Tra bảng quy đổi các cách ghi Nam/Nữ đã chốt trong đặc tả
    ket_qua = BANG_GIOI_TINH.get(khoa)
    # Không có trong bảng nghĩa là không nhận ra giới tính
    if ket_qua is None:
        # Trả None kèm câu lý do tiếng Việt dễ hiểu
        return None, [THONG_BAO_GIOI_TINH_LA]
    # Nhận ra giới tính: trả "Nam" hoặc "Nữ", không có lý do lỗi
    return ket_qua, []


# G7.04: chuẩn hóa họ tên, trả (tên đã chuẩn hóa, danh sách lý do)
def chuan_hoa_ho_ten(chuoi: Optional[str]) -> tuple[Optional[str], list[str]]:
    """Chuẩn hóa họ tên (NFC, khoảng trắng, viết hoa đầu từ) và báo ký tự lạ."""
    # None coi như chưa có dữ liệu, để phần kiểm tra trường bắt buộc xử lý L01
    if chuoi is None:
        # Không có lý do lỗi nào ở bước chuẩn hóa
        return None, []
    # Đầu vào không phải chuỗi thì báo lỗi rõ ràng, không làm sập
    if not isinstance(chuoi, str):
        # Trả None kèm lý do để nơi gọi biết dữ liệu sai kiểu
        return None, ["Họ tên phải là chuỗi"]
    # Chuẩn hóa NFC, bỏ khoảng trắng thừa và gộp khoảng trắng giữa
    ten = _chuan_hoa_khoang_trang(chuoi)
    # Chuỗi rỗng hoặc toàn khoảng trắng coi như thiếu dữ liệu
    if not ten:
        # Trả None, không kèm lý do để phần thiếu trường tự sinh L01
        return None, []
    # Cờ ghi nhận có chữ số trong tên hay không
    co_chu_so = False
    # Cờ ghi nhận có ký tự lạ ngoài chữ cái, khoảng trắng, gạch ngang, dấu chấm
    co_ky_tu_la = False
    # Duyệt từng ký tự của tên sau khi đã chuẩn hóa NFC và khoảng trắng
    for ky_tu in ten:
        # Ký tự số (chữ số ASCII hoặc chữ số Unicode) được ghi nhận riêng
        if ky_tu.isdigit():
            # Đánh dấu tên có chữ số để sinh lý do tương ứng
            co_chu_so = True
        # Ký tự hợp lệ theo L11: chữ cái, khoảng trắng, dấu gạch ngang, dấu chấm
        elif ky_tu.isalpha() or ky_tu.isspace() or ky_tu in ("-", "."):
            # Ký tự hợp lệ thì không làm gì thêm
            continue
        # Còn lại là ký tự không được phép trong họ tên
        else:
            # Đánh dấu có ký tự lạ để sinh lý do tương ứng
            co_ky_tu_la = True
        # Nếu đã phát hiện đủ cả hai loại lỗi thì dừng vòng lặp cho nhanh
        if co_chu_so and co_ky_tu_la:
            # Không cần quét phần còn lại của tên nữa
            break
    # Danh sách lý do lỗi theo thứ tự cố định: chữ số trước, ký tự lạ sau
    ly_do: list[str] = []
    # Có chữ số thì thêm câu lý do tương ứng
    if co_chu_so:
        # Thêm lý do tên có chữ số
        ly_do.append("Họ tên có chữ số")
    # Có ký tự lạ thì thêm câu lý do tương ứng
    if co_ky_tu_la:
        # Thêm lý do tên có ký tự lạ
        ly_do.append("Họ tên có ký tự lạ")
    # Viết hoa chữ cái đầu mỗi từ, các chữ còn lại viết thường, giữ nguyên dấu
    ten_da_chuan_hoa = ten.title()
    # Trả tên đã chuẩn hóa kèm danh sách lý do (có thể rỗng nếu tên hợp lệ)
    return ten_da_chuan_hoa, ly_do


# Chạy thử tự kiểm tra khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Các ca kiểm tra giới tính: (tên ca, đầu vào, kết quả mong đợi)
    cac_ca_gioi_tinh = [
        ("Nam viết hoa đúng", "Nam", ("Nam", [])),
        ("nam có khoảng trắng thừa", "  nam  ", ("Nam", [])),
        ("MALE viết hoa", "MALE", ("Nam", [])),
        ("M viết tắt", "m", ("Nam", [])),
        ("Nữ có dấu", "Nữ", ("Nữ", [])),
        ("nữ có khoảng trắng thừa", "  nữ  ", ("Nữ", [])),
        ("NU không dấu", "NU", ("Nữ", [])),
        ("Female", "Female", ("Nữ", [])),
        ("F viết tắt", "f", ("Nữ", [])),
        ("Nữ dạng Unicode tổ hợp (NFD)", unicodedata.normalize("NFD", "Nữ"), ("Nữ", [])),
        ("giá trị Khác không nhận ra", "Khác", (None, [THONG_BAO_GIOI_TINH_LA])),
        ("Nam Nữ cùng lúc không nhận ra", "Nam Nữ", (None, [THONG_BAO_GIOI_TINH_LA])),
        ("giá trị số không nhận ra", "123", (None, [THONG_BAO_GIOI_TINH_LA])),
        ("None trả rỗng (để L01 xử lý)", None, (None, [])),
        ("chuỗi rỗng trả rỗng", "", (None, [])),
        ("toàn khoảng trắng trả rỗng", "  \t\n ", (None, [])),
        ("đầu vào kiểu số không làm sập", 123, (None, ["Giới tính phải là chuỗi"])),
    ]
    # Các ca kiểm tra họ tên: (tên ca, đầu vào, kết quả mong đợi)
    cac_ca_ho_ten = [
        ("bỏ khoảng trắng thừa và viết hoa đầu từ", "  nguyễn   văn   an ", ("Nguyễn Văn An", [])),
        ("tên viết hoa toàn bộ đưa về đúng dạng", "NGUYỄN VĂN AN", ("Nguyễn Văn An", [])),
        ("tên dạng Unicode tổ hợp (NFD)", unicodedata.normalize("NFD", "Nguyễn Văn An"), ("Nguyễn Văn An", [])),
        ("tên có gạch ngang hợp lệ", "lê-thị hoa", ("Lê-Thị Hoa", [])),
        ("tên có dấu chấm hợp lệ", "Nguyễn Văn A.", ("Nguyễn Văn A.", [])),
        ("tên có chữ đ tiếng Việt", "đặng thị hà", ("Đặng Thị Hà", [])),
        ("khoảng trắng tab/xuống dòng", "\tNguyễn\n Văn  An ", ("Nguyễn Văn An", [])),
        ("tên có chữ số báo lý do", "NGUYEN VAN A1", ("Nguyen Van A1", ["Họ tên có chữ số"])),
        ("tên có ký tự lạ @ báo lý do", "  nguyễn   văn   @an ", ("Nguyễn Văn @An", ["Họ tên có ký tự lạ"])),
        ("tên có gạch dưới báo ký tự lạ", "Nguyễn_Văn_An", ("Nguyễn_Văn_An", ["Họ tên có ký tự lạ"])),
        (
            "tên vừa có số vừa có ký tự lạ báo cả hai",
            "nguyễn văn a1!",
            ("Nguyễn Văn A1!", ["Họ tên có chữ số", "Họ tên có ký tự lạ"]),
        ),
        ("None trả rỗng (để L01 xử lý)", None, (None, [])),
        ("chuỗi rỗng trả rỗng", "", (None, [])),
        ("toàn khoảng trắng trả rỗng", "   ", (None, [])),
        ("đầu vào kiểu số không làm sập", 123, (None, ["Họ tên phải là chuỗi"])),
    ]
    # Đếm số ca thất bại để cuối cùng báo kết quả chính xác
    so_ca_loi = 0
    # Chạy lần lượt từng ca kiểm tra giới tính
    for ten_ca, dau_vao, mong_doi in cac_ca_gioi_tinh:
        # Gọi hàm thật với đầu vào của ca
        ket_qua = chuan_hoa_gioi_tinh(dau_vao)
        # So sánh kết quả thật với kết quả mong đợi
        dat = ket_qua == mong_doi
        # In kết quả từng ca cho người mới theo dõi
        print(f"[{'OK' if dat else 'FAIL'}] {ten_ca}")
        # Xử lý khi ca không đạt
        if not dat:
            # Tăng bộ đếm lỗi
            so_ca_loi += 1
            # In kết quả thật và mong đợi để dễ sửa sai
            print(f"       thực tế: {ket_qua!r} | mong đợi: {mong_doi!r}")
    # Chạy lần lượt từng ca kiểm tra họ tên
    for ten_ca, dau_vao, mong_doi in cac_ca_ho_ten:
        # Gọi hàm thật với đầu vào của ca
        ket_qua = chuan_hoa_ho_ten(dau_vao)
        # So sánh kết quả thật với kết quả mong đợi
        dat = ket_qua == mong_doi
        # In kết quả từng ca cho người mới theo dõi
        print(f"[{'OK' if dat else 'FAIL'}] {ten_ca}")
        # Xử lý khi ca không đạt
        if not dat:
            # Tăng bộ đếm lỗi
            so_ca_loi += 1
            # In kết quả thật và mong đợi để dễ sửa sai
            print(f"       thực tế: {ket_qua!r} | mong đợi: {mong_doi!r}")
    # In kết luận cuối cùng và thoát mã 1 nếu có ca lỗi
    if so_ca_loi == 0:
        # Tất cả ca đều đạt
        print("Tất cả kiểm tra G7.03–G7.04: OK")
    else:
        # Báo số ca lỗi để dễ chẩn đoán
        print(f"Có {so_ca_loi} ca kiểm tra thất bại!")
        # Thoát với mã lỗi để CI/người dùng phát hiện
        sys.exit(1)
