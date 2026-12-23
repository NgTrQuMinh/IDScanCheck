# -*- coding: utf-8 -*-
"""Kiểm tra dữ liệu CCCD cơ bản: số CCCD và ngày sinh (G7.01–G7.02).

Gồm 2 hàm chính (theo docs/CLASSIFICATION_RULES.md mục 4):
- kiem_tra_so_cccd(so) -> list[str]:
    Kiểm tra số CCCD đúng 12 chữ số (regex ^[0-9]{12}$). Hợp lệ trả [].
    Có lý do lỗi thì trả danh sách câu tiếng Việt cụ thể (dùng cho mã L06).
    None/chuỗi rỗng/toàn khoảng trắng trả [] để phần thiếu dữ liệu tự sinh L01.
    Lỗi thường gặp: "Số CCCD chỉ có 11 chữ số", "Số CCCD có ký tự không phải số".
- kiem_tra_ngay_sinh(chuoi, hom_nay=None, cau_hinh=None) -> list[str]:
    Kiểm tra ngày sinh theo thứ tự: đúng định dạng dd/mm/yyyy, ngày có tồn tại
    trong lịch, không ở tương lai, tuổi trong khoảng cho phép trong config.py
    (CAU_HINH["tuoi_toi_thieu"] đến CAU_HINH["tuoi_toi_da"]). Hợp lệ trả [].
    None/chuỗi rỗng/toàn khoảng trắng trả [] để phần thiếu dữ liệu tự sinh L01.
    Có lý do lỗi thì trả danh sách câu tiếng Việt cụ thể (dùng cho mã L07).

Lưu ý:
- Ngày/giờ hiện tại mặc định lấy theo date.today(); khi kiểm thử có thể truyền
  hom_nay (kiểu date) để kết quả ổn định, không phụ thuộc ngày chạy máy.
- Ngưỡng tuổi đọc từ config.py (hiện tại 0–120); có thể truyền cau_hinh riêng
  để kiểm thử mà không sửa config.py.
- Không dùng int() cho số CCCD để tránh mất các số 0 ở đầu.
- Mọi đầu vào lạ đều trả lý do lỗi dễ hiểu, không làm sập chương trình.

Cách chạy thử (tự kiểm tra offline, không đọc ảnh, không gọi mạng):
    .\\venv\\Scripts\\python.exe -X utf8 core\\validators.py

Kết quả mong đợi:
- In các dòng "[OK] ..." cho từng ca kiểm tra số CCCD và ngày sinh.
- Dòng cuối: "Tất cả kiểm tra G7.01–G7.02: OK", mã thoát 0.
"""

import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

# Khi chạy trực tiếp file này (python core\validators.py), thêm thư mục gốc dự án
# vào sys.path để import được config; khi được import từ nơi khác thì bỏ qua.
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Đọc ngưỡng tuổi và các cấu hình nghiệp vụ từ config.py (không hard-code)
from config import CAU_HINH

# Biểu thức chính quy số CCCD hợp lệ: đúng 12 chữ số ASCII 0-9
MAU_SO_CCCD = re.compile(r"^[0-9]{12}$")

# Biểu thức chính quy ngày sinh hợp lệ về hình thức: dd/mm/yyyy (2/2/4 chữ số)
MAU_NGAY_SINH = re.compile(r"^([0-9]{2})/([0-9]{2})/([0-9]{4})$")

# Tập chữ số ASCII để đếm/kiểm tra ký tự số mà không phụ thuộc chữ số Unicode
CHU_SO = "0123456789"


# G7.01: kiểm tra số CCCD, trả danh sách lý do lỗi (rỗng nếu hợp lệ)
def kiem_tra_so_cccd(so: Optional[str]) -> list[str]:
    """Kiểm tra số CCCD đủ 12 chữ số; trả danh sách câu lý do lỗi."""
    # None coi như chưa có dữ liệu: để L01 xử lý thiếu trường, không báo L06
    if so is None:
        # Không có lý do lỗi L06 khi trường chưa có giá trị
        return []
    # Nếu dữ liệu không phải chuỗi (và không phải None) thì báo lỗi định dạng
    if not isinstance(so, str):
        # Không gọi str(so) để tránh biến số thành chuỗi rồi kiểm tra sai ngữ cảnh
        return ["Số CCCD phải là chuỗi 12 chữ số"]
    # Bỏ khoảng trắng thừa ở hai đầu; khoảng trắng ở giữa vẫn bị coi là ký tự lạ
    so = so.strip()
    # Chuỗi rỗng sau khi bỏ khoảng trắng cũng coi như thiếu dữ liệu (L01)
    if not so:
        # Trả rỗng để phần kiểm tra trường bắt buộc sinh L01
        return []
    # Danh sách lý do lỗi sẽ trả về cho người dùng
    ly_do: list[str] = []
    # Đếm số ký tự là chữ số ASCII 0-9 có trong chuỗi
    so_chu_so = sum(1 for ky_tu in so if ky_tu in CHU_SO)
    # Nếu chuỗi không khớp regex 12 chữ số thì lần lượt tìm lý do cụ thể
    if not MAU_SO_CCCD.match(so):
        # Nếu số lượng chữ số không đúng 12 thì báo thiếu hoặc thừa chữ số
        if so_chu_so != 12:
            # Phân biệt ít hơn 12 chữ số và nhiều hơn 12 chữ số để báo lỗi cụ thể
            if so_chu_so < 12:
                # Ví dụ số có 11 chữ số: "Số CCCD chỉ có 11 chữ số"
                ly_do.append(f"Số CCCD chỉ có {so_chu_so} chữ số")
            # Trường hợp có nhiều hơn 12 chữ số
            else:
                # Nêu rõ số chữ số hiện có và yêu cầu đúng 12
                ly_do.append(f"Số CCCD có {so_chu_so} chữ số, cần đúng 12 chữ số")
        # Nếu có ký tự ngoài 0-9 (chữ cái, dấu gạch, khoảng trắng giữa, ...) thì báo thêm
        if so_chu_so != len(so):
            # Câu lý do theo mẫu yêu cầu, không in lại toàn bộ số CCCD
            ly_do.append("Số CCCD có ký tự không phải số")
    # Trả danh sách lý do (rỗng nếu hợp lệ)
    return ly_do


# G7.02: kiểm tra ngày sinh, trả danh sách lý do lỗi (rỗng nếu hợp lệ)
def kiem_tra_ngay_sinh(
    chuoi: Optional[str],
    hom_nay: Optional[date] = None,
    cau_hinh: Optional[dict] = None,
) -> list[str]:
    """Kiểm tra ngày sinh dd/mm/yyyy hợp lệ theo lịch, không tương lai, đúng tuổi."""
    # None coi như chưa có dữ liệu: để L01 xử lý thiếu trường, không báo L07
    if chuoi is None:
        # Không có lý do lỗi L07 khi trường chưa có giá trị
        return []
    # Nếu dữ liệu không phải chuỗi thì chắc chắn sai định dạng ngày
    if not isinstance(chuoi, str):
        # Trả lý do định dạng để không làm sập chương trình
        return ["Ngày sinh không đúng định dạng dd/mm/yyyy"]
    # Bỏ khoảng trắng thừa ở hai đầu trước khi kiểm tra
    chuoi = chuoi.strip()
    # Chuỗi rỗng sau khi bỏ khoảng trắng coi như thiếu dữ liệu (L01)
    if not chuoi:
        # Trả rỗng để phần kiểm tra trường bắt buộc sinh L01
        return []
    # Đối chiếu hình thức dd/mm/yyyy bằng regex (đúng 2/2/4 chữ số ASCII)
    ket_qua_mau = MAU_NGAY_SINH.match(chuoi)
    # Sai định dạng thì dừng luôn, không cố đoán ngày
    if ket_qua_mau is None:
        # Câu lý do rõ ràng cho người dùng biết định dạng đúng
        return ["Ngày sinh không đúng định dạng dd/mm/yyyy"]
    # Tách ngày, tháng, năm từ kết quả regex (đã chắc chắn là chữ số)
    ngay, thang, nam = (int(phan) for phan in ket_qua_mau.groups())
    # Thử tạo đối tượng date để kiểm tra ngày có tồn tại trong lịch không
    try:
        # date() tự kiểm tra tháng 1-12, ngày đúng số ngày của tháng, năm nhuận
        ngay_sinh = date(nam, thang, ngay)
    # ValueError xảy ra khi ngày/tháng/năm không tồn tại (ví dụ 31/02, 29/02 năm thường)
    except ValueError:
        # Báo ngày không tồn tại, dừng tại đây vì không có ngày hợp lệ để tính tiếp
        return ["Ngày sinh không tồn tại trong lịch"]
    # Lấy ngày hôm nay nếu nơi gọi không truyền vào (tiện cho chạy thật)
    if hom_nay is None:
        # Dùng ngày hiện tại của máy
        hom_nay = date.today()
    # Nếu nơi gọi truyền datetime thì đổi về date để so sánh cho thống nhất
    elif isinstance(hom_nay, datetime):
        # Chỉ lấy phần ngày, bỏ giờ/phút/giây
        hom_nay = hom_nay.date()
    # Ngày sinh sau ngày hôm nay là dữ liệu vô lý
    if ngay_sinh > hom_nay:
        # Báo riêng lỗi tương lai, không tính tuổi âm gây thêm lỗi trùng
        return ["Ngày sinh ở tương lai"]
    # Lấy cấu hình nghiệp vụ: nếu nơi gọi không truyền thì đọc từ config.py
    if cau_hinh is None:
        # Dùng nguyên CAU_HINH trong config.py
        cau_hinh = CAU_HINH
    # Ngưỡng tuổi nhỏ nhất cho phép; thiếu khóa thì quay về giá trị config.py
    tuoi_toi_thieu = cau_hinh.get("tuoi_toi_thieu", CAU_HINH["tuoi_toi_thieu"])
    # Ngưỡng tuổi lớn nhất cho phép; thiếu khóa thì quay về giá trị config.py
    tuoi_toi_da = cau_hinh.get("tuoi_toi_da", CAU_HINH["tuoi_toi_da"])
    # Tính tuổi đủ năm (tuổi thực) theo năm/tháng/ngày sinh so với hôm nay
    tuoi = hom_nay.year - ngay_sinh.year
    # Nếu chưa tới ngày sinh trong năm nay (tháng/ngày hôm nay nhỏ hơn sinh nhật)
    if (hom_nay.month, hom_nay.day) < (ngay_sinh.month, ngay_sinh.day):
        # Trừ đi 1 tuổi vì chưa qua sinh nhật năm nay
        tuoi -= 1
    # Tuổi ngoài khoảng cấu hình (nhỏ hơn tối thiểu hoặc lớn hơn tối đa)
    if tuoi < tuoi_toi_thieu or tuoi > tuoi_toi_da:
        # Báo rõ tuổi tính được và khoảng cho phép trong config
        return [
            f"Tuổi {tuoi} nằm ngoài khoảng cho phép "
            f"({tuoi_toi_thieu} đến {tuoi_toi_da})"
        ]
    # Đã qua mọi kiểm tra: hợp lệ, không có lý do lỗi
    return []


# Chạy thử tự kiểm tra khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Danh sách các ca kiểm tra số CCCD: (tên ca, đầu vào, hàm kiểm tra kết quả)
    cac_ca_so_cccd = [
        (
            "số CCCD đủ 12 chữ số hợp lệ",
            "001090000001",
            lambda kq: kq == [],
        ),
        (
            "số CCCD 11 chữ số báo thiếu 1 chữ số",
            "12345678901",
            lambda kq: kq == ["Số CCCD chỉ có 11 chữ số"],
        ),
        (
            "số CCCD 13 chữ số báo thừa chữ số",
            "1234567890123",
            lambda kq: len(kq) == 1 and "13 chữ số" in kq[0] and "12" in kq[0],
        ),
        (
            "số CCCD có chữ cái báo ký tự không phải số",
            "12345678901a",
            lambda kq: any("không phải số" in cau for cau in kq),
        ),
        (
            "số CCCD có dấu gạch ngang báo ký tự không phải số",
            "123-456-78901",
            lambda kq: any("không phải số" in cau for cau in kq),
        ),
        (
            "số CCCD có khoảng trắng ở giữa báo ký tự không phải số",
            "001 090 000 001",
            lambda kq: any("không phải số" in cau for cau in kq),
        ),
        (
            "số CCCD None trả rỗng (để L01 xử lý)",
            None,
            lambda kq: kq == [],
        ),
        (
            "số CCCD rỗng hoặc toàn khoảng trắng trả rỗng",
            "   ",
            lambda kq: kq == [],
        ),
        (
            "số CCCD kiểu số không làm sập chương trình",
            123456789012,
            lambda kq: len(kq) == 1 and "chuỗi" in kq[0],
        ),
    ]
    # Ngày giả cố định để các ca ngày sinh không phụ thuộc ngày chạy thật
    hom_nay_thu = date(2026, 12, 23)
    # Cấu hình tuổi 14-120 dùng để thử biên và ca ngoài khoảng (không sửa config.py)
    cau_hinh_thu = {"tuoi_toi_thieu": 14, "tuoi_toi_da": 120}
    # Danh sách các ca kiểm tra ngày sinh: (tên ca, đầu vào, kỳ vọng)
    cac_ca_ngay_sinh = [
        (
            "ngày sinh hợp lệ 15/03/1990",
            "15/03/1990",
            lambda kq: kq == [],
        ),
        (
            "ngày nhuận 29/02/1996 hợp lệ",
            "29/02/1996",
            lambda kq: kq == [],
        ),
        (
            "ngày 29/02/2023 không tồn tại (năm không nhuận)",
            "29/02/2023",
            lambda kq: kq == ["Ngày sinh không tồn tại trong lịch"],
        ),
        (
            "ngày 31/02/2000 không tồn tại",
            "31/02/2000",
            lambda kq: kq == ["Ngày sinh không tồn tại trong lịch"],
        ),
        (
            "sai định dạng yyyy-mm-dd",
            "1990-03-15",
            lambda kq: kq == ["Ngày sinh không đúng định dạng dd/mm/yyyy"],
        ),
        (
            "sai định dạng thiếu số 0 ở đầu",
            "1/3/1990",
            lambda kq: kq == ["Ngày sinh không đúng định dạng dd/mm/yyyy"],
        ),
        (
            "ngày sinh ở tương lai",
            "24/12/2026",
            lambda kq: kq == ["Ngày sinh ở tương lai"],
        ),
        (
            "tuổi dưới tối thiểu 14 (mới 13 tuổi)",
            "24/12/2012",
            lambda kq: len(kq) == 1 and "Tuổi 13" in kq[0] and "14" in kq[0],
        ),
        (
            "tuổi đúng biên tối thiểu 14 (vừa sinh nhật)",
            "23/12/2012",
            lambda kq: kq == [],
        ),
        (
            "tuổi đúng biên tối đa 120",
            "23/12/1906",
            lambda kq: kq == [],
        ),
        (
            "tuổi trên tối đa 120 (121 tuổi)",
            "22/12/1905",
            lambda kq: len(kq) == 1 and "Tuổi 121" in kq[0] and "120" in kq[0],
        ),
        (
            "ngày sinh None trả rỗng (để L01 xử lý)",
            None,
            lambda kq: kq == [],
        ),
        (
            "ngày sinh rỗng hoặc toàn khoảng trắng trả rỗng",
            "   ",
            lambda kq: kq == [],
        ),
        (
            "ngày sinh kiểu số không làm sập chương trình",
            15031990,
            lambda kq: kq == ["Ngày sinh không đúng định dạng dd/mm/yyyy"],
        ),
    ]
    # Đếm số ca thất bại để cuối cùng báo kết quả chính xác
    so_ca_loi = 0
    # Chạy lần lượt từng ca kiểm tra số CCCD
    for ten_ca, dau_vao, kiem_tra in cac_ca_so_cccd:
        # Gọi hàm thật với đầu vào của ca
        ket_qua = kiem_tra_so_cccd(dau_vao)
        # Đánh giá kỳ vọng của ca
        dat = kiem_tra(ket_qua)
        # In kết quả từng ca cho người mới theo dõi
        print(f"[{'OK' if dat else 'FAIL'}] {ten_ca}")
        # Cộng dồn nếu ca này không đạt
        if not dat:
            # Tăng bộ đếm lỗi
            so_ca_loi += 1
            # In kết quả thực tế để dễ sửa sai
            print(f"       kết quả thực tế: {ket_qua!r}")
    # Chạy lần lượt từng ca kiểm tra ngày sinh với ngày giả cố định và cấu hình 14-120
    for ten_ca, dau_vao, kiem_tra in cac_ca_ngay_sinh:
        # Gọi hàm thật với hom_nay giả và cấu hình tuổi riêng
        ket_qua = kiem_tra_ngay_sinh(dau_vao, hom_nay_thu, cau_hinh_thu)
        # Đánh giá kỳ vọng của ca
        dat = kiem_tra(ket_qua)
        # In kết quả từng ca
        print(f"[{'OK' if dat else 'FAIL'}] {ten_ca}")
        # Cộng dồn nếu ca này không đạt
        if not dat:
            # Tăng bộ đếm lỗi
            so_ca_loi += 1
            # In kết quả thực tế để dễ sửa sai
            print(f"       kết quả thực tế: {ket_qua!r}")
    # Các ca dùng cấu hình mặc định từ config.py (hiện tại 0-120 tuổi)
    cac_ca_mac_dinh = [
        ("ngày sinh 15/03/1990 hợp lệ với ngưỡng mặc định", "15/03/1990"),
        ("ngày nhuận 29/02/2024 hợp lệ với ngưỡng mặc định", "29/02/2024"),
        ("ngày sinh hôm nay: tuổi 0 nằm trong khoảng 0-120 mặc định", "23/12/2026"),
    ]
    # Chạy từng ca dùng cấu hình mặc định
    for ten_ca, dau_vao in cac_ca_mac_dinh:
        # Không truyền cau_hinh để hàm tự đọc CAU_HINH trong config.py
        ket_qua_mac_dinh = kiem_tra_ngay_sinh(dau_vao, hom_nay_thu)
        # Ca đạt khi không có lý do lỗi nào
        dat_mac_dinh = ket_qua_mac_dinh == []
        # In kết quả ca dùng cấu hình mặc định
        print(f"[{'OK' if dat_mac_dinh else 'FAIL'}] {ten_ca}")
        # Cộng dồn nếu ca mặc định không đạt
        if not dat_mac_dinh:
            # Tăng bộ đếm lỗi
            so_ca_loi += 1
            # In kết quả thực tế
            print(f"       kết quả thực tế: {ket_qua_mac_dinh!r}")
    # In kết luận cuối cùng và thoát mã 1 nếu có ca lỗi
    if so_ca_loi == 0:
        # Tất cả ca đều đạt
        print("Tất cả kiểm tra G7.01–G7.02: OK")
    else:
        # Báo số ca lỗi để dễ chẩn đoán
        print(f"Có {so_ca_loi} ca kiểm tra thất bại!")
        # Thoát với mã lỗi để CI/người dùng phát hiện
        sys.exit(1)
