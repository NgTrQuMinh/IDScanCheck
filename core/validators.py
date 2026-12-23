# -*- coding: utf-8 -*-
"""Kiểm tra dữ liệu CCCD: số CCCD, ngày sinh, đối chiếu CCCD và QR/OCR (G7.01–G7.02, G7.05–G7.06).

Gồm 4 hàm chính (theo docs/CLASSIFICATION_RULES.md mục 4 và mục 7):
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
- doi_chieu_so_cccd(so_cccd, gioi_tinh, ngay_sinh) -> list[str]:
    Đối chiếu chữ số thứ 4 (giới tính + thế kỷ sinh) và chữ số thứ 5–6 (2 số cuối
    năm sinh) của số CCCD 12 chữ số với giới tính và năm sinh. Hợp lệ trả [] (dùng
    cho mã L08). Bỏ qua (trả []) khi số CCCD/ngày sinh chưa hợp lệ hoặc thiếu
    giới tính để các mã L06/L07/L01 tự xử lý.
    QUY ƯỚC ĐÃ ĐỐI CHIẾU VỚI NGUỒN PHÁP LÝ (Phụ lục 3 Thông tư 07/2016/TT-BCA;
    Thông tư 59/2021/TT-BCA dẫn chiếu Phụ lục III cùng bảng mã, nhưng đã hết hiệu
    lực từ 01/07/2024 và các văn bản mới hơn chưa quy định lại bảng mã này):
        3 số đầu: mã tỉnh; chữ số thứ 4: 0 = Nam 1900–1999, 1 = Nữ 1900–1999,
        2 = Nam 2000–2099, 3 = Nữ 2000–2099, 4 = Nam 2100–2199, 5 = Nữ 2100–2199,
        6 = Nam 2200–2299, 7 = Nữ 2200–2299, 8 = Nam 2300–2399, 9 = Nữ 2300–2399;
        chữ số thứ 5–6: 2 số cuối năm sinh.
    Chỉ đối chiếu năm sinh trong 1900–2399; ngoài khoảng này trả [].
    Không áp dụng cho số CMND 9 số (ngoài phạm vi CCCD 12 chữ số của L06/L08).
- doi_chieu_qr_ocr(ban_ghi_qr, ban_ghi_ocr) -> list[str]:
    So sánh từng trường QR với OCR sau khi chuẩn hóa nhẹ (NFC, bỏ/gộp khoảng
    trắng; None và rỗng coi như nhau). Trả danh sách tên trường khác nhau theo
    thứ tự cố định (dùng cho mã L09). Giữ nguyên giá trị QR, ghi danh sách trường
    khác vào ban_ghi_qr.truong_khac_qr_ocr và thêm mỗi trường một lý do L09 dạng
    "QR và OCR khác nhau ở: ho_ten". Không tự xét cờ bat_doi_chieu_qr_ocr và
    không chạy OCR; pipeline sẽ quyết định khi nào gọi hàm.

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
- In các dòng "[OK] ..." cho từng ca kiểm tra số CCCD, ngày sinh, đối chiếu CCCD
  và đối chiếu QR/OCR.
- Dòng cuối: "Tất cả kiểm tra G7.01–G7.02, G7.05–G7.06: OK", mã thoát 0.
"""

import re
import sys
import unicodedata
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

# Dùng lại hàm chuẩn hóa giới tính của G7.03 để nhận cả Nam/Male/M, Nữ/Nu/Female/F
from core.normalize import chuan_hoa_gioi_tinh

# Mô hình bản ghi và hàm tạo lý do chuẩn (LyDo 3 khóa: ma, truong, thong_bao)
from core.models import BanGhi, tao_ly_do

# Biểu thức chính quy số CCCD hợp lệ: đúng 12 chữ số ASCII 0-9
MAU_SO_CCCD = re.compile(r"^[0-9]{12}$")

# Biểu thức chính quy ngày sinh hợp lệ về hình thức: dd/mm/yyyy (2/2/4 chữ số)
MAU_NGAY_SINH = re.compile(r"^([0-9]{2})/([0-9]{2})/([0-9]{4})$")

# Tập chữ số ASCII để đếm/kiểm tra ký tự số mà không phụ thuộc chữ số Unicode
CHU_SO = "0123456789"

# Quy ước chữ số thứ 4 của số CCCD: (giới tính, năm đầu thế kỷ) -> chữ số cần có
# Theo bảng "Mã thế kỷ sinh, mã giới tính" tại Phụ lục 3 Thông tư 07/2016/TT-BCA
# và Phụ lục III Thông tư 59/2021/TT-BCA (Thông tư 59/2021 đã hết hiệu lực từ
# 01/07/2024; các văn bản hiện hành đã kiểm tra không quy định lại bảng mã này).
MA_THE_KY_GIOI_TINH = {
    # Nam sinh trong khoảng 1900-1999 (thế kỷ 20)
    ("Nam", 1900): "0",
    # Nữ sinh trong khoảng 1900-1999 (thế kỷ 20)
    ("Nữ", 1900): "1",
    # Nam sinh trong khoảng 2000-2099 (thế kỷ 21)
    ("Nam", 2000): "2",
    # Nữ sinh trong khoảng 2000-2099 (thế kỷ 21)
    ("Nữ", 2000): "3",
    # Nam sinh trong khoảng 2100-2199 (thế kỷ 22)
    ("Nam", 2100): "4",
    # Nữ sinh trong khoảng 2100-2199 (thế kỷ 22)
    ("Nữ", 2100): "5",
    # Nam sinh trong khoảng 2200-2299 (thế kỷ 23)
    ("Nam", 2200): "6",
    # Nữ sinh trong khoảng 2200-2299 (thế kỷ 23)
    ("Nữ", 2200): "7",
    # Nam sinh trong khoảng 2300-2399 (thế kỷ 24)
    ("Nam", 2300): "8",
    # Nữ sinh trong khoảng 2300-2399 (thế kỷ 24)
    ("Nữ", 2300): "9",
}

# Thứ tự cố định các trường cần so sánh giữa bản ghi QR và bản ghi OCR (G7.06)
CAC_TRUONG_SO_SANH_QR_OCR = (
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
    "ngay_het_han",
)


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


# G7.05: đối chiếu số CCCD với giới tính và năm sinh, trả danh sách lý do lỗi
def doi_chieu_so_cccd(
    so_cccd: Optional[str],
    gioi_tinh: Optional[str],
    ngay_sinh: Optional[str],
) -> list[str]:
    """Đối chiếu chữ số thứ 4 (giới tính/thế kỷ) và chữ số thứ 5–6 (năm sinh) cho năm 1900–2399."""
    # Chỉ đối chiếu khi số CCCD là chuỗi đúng 12 chữ số ASCII; sai thì để L06 xử lý
    if not isinstance(so_cccd, str) or MAU_SO_CCCD.fullmatch(so_cccd) is None:
        # Trả rỗng để không sinh thêm lý do L08 khi L06 đã báo số CCCD sai
        return []
    # Ngày sinh phải là chuỗi; kiểu khác coi như chưa có ngày hợp lệ để L07 xử lý
    if not isinstance(ngay_sinh, str):
        # Không đối chiếu khi thiếu ngày sinh hợp lệ
        return []
    # Bỏ khoảng trắng thừa ở hai đầu trước khi kiểm tra hình thức dd/mm/yyyy
    ngay_sinh_sach = ngay_sinh.strip()
    # Kiểm tra đúng định dạng dd/mm/yyyy bằng regex; sai thì để L07 xử lý
    ket_qua_mau = MAU_NGAY_SINH.fullmatch(ngay_sinh_sach)
    # Sai định dạng thì dừng, không cố đoán năm sinh
    if ket_qua_mau is None:
        # Trả rỗng để không sinh lý do L08 khi ngày sinh sai định dạng
        return []
    # Tách ngày, tháng, năm từ kết quả regex (đã chắc chắn là chữ số)
    ngay, thang, nam = (int(phan) for phan in ket_qua_mau.groups())
    # Thử tạo date để chắc chắn ngày sinh tồn tại trong lịch
    try:
        # date() tự kiểm tra tháng 1-12, số ngày từng tháng và năm nhuận
        ngay_sinh_date = date(nam, thang, ngay)
    # Ngày không tồn tại (ví dụ 31/02, 29/02 năm thường) thì để L07 xử lý
    except ValueError:
        # Trả rỗng để không sinh lý do L08 khi ngày sinh không hợp lệ
        return []
    # Chuẩn hóa giới tính bằng hàm G7.03 để nhận cả Nam/Male/M và Nữ/Nu/Female/F
    gioi_tinh_chuan, _ = chuan_hoa_gioi_tinh(gioi_tinh)
    # Thiếu giới tính hoặc không nhận ra giới tính thì bỏ qua, để L01/kiểm tra khác xử lý
    if gioi_tinh_chuan is None:
        # Không có giới tính hợp lệ để đối chiếu
        return []
    # Lấy năm sinh thực tế từ ngày đã kiểm tra hợp lệ
    nam_sinh = ngay_sinh_date.year
    # Quy ước bảng mã áp dụng cho năm sinh 1900-2399 (các thế kỷ 20-24)
    if nam_sinh < 1900 or nam_sinh > 2399:
        # Ngoài phạm vi bảng mã thì trả rỗng, không tự bịa quy ước
        return []
    # Xác định năm đầu của thế kỷ sinh: 1900, 2000, 2100, 2200 hoặc 2300
    the_ky = (nam_sinh // 100) * 100
    # Tra chữ số thứ 4 cần có theo giới tính và thế kỷ sinh
    ma_mong_doi = MA_THE_KY_GIOI_TINH[(gioi_tinh_chuan, the_ky)]
    # Lấy chữ số thứ 4 thực tế của số CCCD (vị trí 3 vì Python đếm từ 0)
    chu_so_thu_4 = so_cccd[3]
    # Lấy 2 chữ số cuối năm sinh thực tế (vị trí 4-5 của số CCCD)
    hai_so_cuoi_cccd = so_cccd[4:6]
    # Tính 2 chữ số cuối năm sinh mong đợi, luôn đủ 2 chữ số (ví dụ 2005 -> "05")
    hai_so_cuoi_nam_sinh = f"{nam_sinh % 100:02d}"
    # Danh sách lý do lỗi sẽ trả về cho người dùng
    ly_do: list[str] = []
    # Nếu chữ số thứ 4 không khớp giới tính và thế kỷ sinh thì thêm lý do
    if chu_so_thu_4 != ma_mong_doi:
        # Nêu rõ chữ số thực tế, chữ số cần có, giới tính và năm sinh; không in cả số CCCD
        ly_do.append(
            f"Số CCCD không khớp giới tính hoặc thế kỷ sinh "
            f"(chữ số thứ 4 là '{chu_so_thu_4}', cần '{ma_mong_doi}' "
            f"cho {gioi_tinh_chuan} sinh năm {nam_sinh})"
        )
    # Nếu 2 chữ số cuối năm sinh không khớp năm sinh thật thì thêm lý do
    if hai_so_cuoi_cccd != hai_so_cuoi_nam_sinh:
        # Nêu rõ 2 chữ số thực tế và 2 chữ số cần có
        ly_do.append(
            f"Số CCCD không khớp 2 số cuối năm sinh "
            f"(chữ số thứ 5–6 là '{hai_so_cuoi_cccd}', cần '{hai_so_cuoi_nam_sinh}')"
        )
    # Trả danh sách lý do (rỗng nếu cả chữ số thứ 4 và 5-6 đều khớp)
    return ly_do


# Hàm dùng chung cho G7.06: chuẩn hóa nhẹ một giá trị trước khi so sánh QR/OCR
def _chuan_hoa_so_sanh(gia_tri) -> str:
    """Đưa giá trị về NFC, bỏ khoảng trắng thừa; None/rỗng đều thành chuỗi rỗng."""
    # None coi như chưa có dữ liệu, tương đương chuỗi rỗng khi so sánh
    if gia_tri is None:
        # Trả chuỗi rỗng để None và "" được coi là bằng nhau
        return ""
    # Phòng khi dữ liệu không phải chuỗi: đổi sang chuỗi để không làm sập
    if not isinstance(gia_tri, str):
        # Chuyển về chuỗi để so sánh an toàn
        gia_tri = str(gia_tri)
    # Chuẩn hóa tổ hợp dấu tiếng Việt về dạng dựng sẵn (NFC) để so sánh ổn định
    chuoi_nfc = unicodedata.normalize("NFC", gia_tri)
    # Tách theo mọi khoảng trắng (dấu cách, tab, xuống dòng), bỏ phần rỗng
    cac_tu = chuoi_nfc.split()
    # Nối lại bằng đúng một dấu cách giữa các từ
    return " ".join(cac_tu)


# G7.06: đối chiếu bản ghi QR với bản ghi OCR, trả danh sách trường khác nhau
def doi_chieu_qr_ocr(
    ban_ghi_qr: Optional[BanGhi],
    ban_ghi_ocr: Optional[BanGhi],
) -> list[str]:
    """So sánh QR/OCR sau chuẩn hóa; giữ giá trị QR và thêm lý do L09 nếu khác."""
    # Thiếu một trong hai bản ghi thì không có gì để đối chiếu, không làm sập
    if ban_ghi_qr is None or ban_ghi_ocr is None:
        # Trả rỗng vì không đủ cả QR lẫn OCR
        return []
    # Danh sách tên trường khác nhau, đi theo thứ tự cố định
    truong_khac: list[str] = []
    # Duyệt lần lượt từng trường cần so sánh
    for ten_truong in CAC_TRUONG_SO_SANH_QR_OCR:
        # Đọc giá trị của trường ở bản ghi QR (thiếu thuộc tính thì coi như None)
        gia_tri_qr = getattr(ban_ghi_qr, ten_truong, None)
        # Đọc giá trị của trường ở bản ghi OCR (thiếu thuộc tính thì coi như None)
        gia_tri_ocr = getattr(ban_ghi_ocr, ten_truong, None)
        # So sánh sau khi chuẩn hóa nhẹ NFC và khoảng trắng
        if _chuan_hoa_so_sanh(gia_tri_qr) != _chuan_hoa_so_sanh(gia_tri_ocr):
            # Ghi nhận tên trường khác nhau
            truong_khac.append(ten_truong)
    # Cập nhật danh sách trường khác nhau lên bản ghi QR (dùng cho L09)
    ban_ghi_qr.truong_khac_qr_ocr = list(truong_khac)
    # Mỗi trường khác nhau sinh một lý do L09; giữ nguyên các lý do cũ của bản ghi QR
    for ten_truong in truong_khac:
        # Thêm lý do L09 đúng mẫu "QR và OCR khác nhau ở: {tên trường}"
        ban_ghi_qr.ly_do.append(
            tao_ly_do("L09", ten_truong, f"QR và OCR khác nhau ở: {ten_truong}")
        )
    # Trả danh sách tên trường khác nhau (rỗng nếu QR và OCR giống nhau sau chuẩn hóa)
    return truong_khac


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
    # Danh sách ca đối chiếu số CCCD G7.05: (tên ca, so_cccd, gioi_tinh, ngay_sinh, kiem_tra)
    cac_ca_doi_chieu_cccd = [
        (
            "Nam sinh 1988 khớp chữ số thứ 4 là 0 và 2 số cuối 88",
            "001088245328", "Nam", "18/02/1988",
            lambda kq: kq == [],
        ),
        (
            "Nữ sinh 1992 khớp chữ số thứ 4 là 1 và 2 số cuối 92",
            "031192656040", "Nữ", "14/01/1992",
            lambda kq: kq == [],
        ),
        (
            "Nam sinh 2000 khớp chữ số thứ 4 là 2 và 2 số cuối 00",
            "001200000001", "Nam", "01/01/2000",
            lambda kq: kq == [],
        ),
        (
            "Nữ sinh 2005 khớp chữ số thứ 4 là 3 và 2 số cuối 05",
            "001305000001", "Nữ", "15/05/2005",
            lambda kq: kq == [],
        ),
        (
            "Nam sinh 2100 khớp chữ số thứ 4 là 4 và 2 số cuối 00",
            "001400000001", "Nam", "01/01/2100",
            lambda kq: kq == [],
        ),
        (
            "Nữ sinh 2150 khớp chữ số thứ 4 là 5 và 2 số cuối 50",
            "001550000001", "Nữ", "01/01/2150",
            lambda kq: kq == [],
        ),
        (
            "Nam sinh 2200 khớp chữ số thứ 4 là 6 và 2 số cuối 00",
            "001600000001", "Nam", "01/01/2200",
            lambda kq: kq == [],
        ),
        (
            "Nữ sinh 2200 khớp chữ số thứ 4 là 7 và 2 số cuối 00",
            "001700000001", "Nữ", "01/01/2200",
            lambda kq: kq == [],
        ),
        (
            "Nam sinh 2399 khớp chữ số thứ 4 là 8 và 2 số cuối 99",
            "001899000001", "Nam", "31/12/2399",
            lambda kq: kq == [],
        ),
        (
            "Nữ sinh 2350 khớp chữ số thứ 4 là 9 và 2 số cuối 50",
            "001950000001", "Nữ", "01/01/2350",
            lambda kq: kq == [],
        ),
        (
            "giới tính Male chuẩn hóa thành Nam vẫn khớp",
            "001088245328", "Male", "18/02/1988",
            lambda kq: kq == [],
        ),
        (
            "giới tính nu viết thường chuẩn hóa thành Nữ vẫn khớp",
            "031192656040", "nu", "14/01/1992",
            lambda kq: kq == [],
        ),
        (
            "Nữ sinh 1992 nhưng chữ số thứ 4 là 0 báo không khớp giới tính/thế kỷ",
            "031092656040", "Nữ", "14/01/1992",
            lambda kq: kq == [
                "Số CCCD không khớp giới tính hoặc thế kỷ sinh "
                "(chữ số thứ 4 là '0', cần '1' cho Nữ sinh năm 1992)"
            ],
        ),
        (
            "Nam sinh 2000 nhưng chữ số thứ 4 là 0 báo sai thế kỷ",
            "001000000001", "Nam", "01/01/2000",
            lambda kq: kq == [
                "Số CCCD không khớp giới tính hoặc thế kỷ sinh "
                "(chữ số thứ 4 là '0', cần '2' cho Nam sinh năm 2000)"
            ],
        ),
        (
            "chữ số thứ 4 là 9 nhưng Nam sinh 1988 báo sai giới tính/thế kỷ",
            "001988245328", "Nam", "18/02/1988",
            lambda kq: kq == [
                "Số CCCD không khớp giới tính hoặc thế kỷ sinh "
                "(chữ số thứ 4 là '9', cần '0' cho Nam sinh năm 1988)"
            ],
        ),
        (
            "Nam sinh 2100 nhưng chữ số thứ 4 là 2 báo sai thế kỷ",
            "001200000001", "Nam", "01/01/2100",
            lambda kq: kq == [
                "Số CCCD không khớp giới tính hoặc thế kỷ sinh "
                "(chữ số thứ 4 là '2', cần '4' cho Nam sinh năm 2100)"
            ],
        ),
        (
            "sai 2 số cuối năm sinh (88 thay vì 89) báo lý do năm sinh",
            "001088245328", "Nam", "18/02/1989",
            lambda kq: kq == [
                "Số CCCD không khớp 2 số cuối năm sinh "
                "(chữ số thứ 5–6 là '88', cần '89')"
            ],
        ),
        (
            "sai cả chữ số thứ 4 và 2 số cuối năm sinh trả đủ 2 lý do",
            "001199000001", "Nam", "15/03/1990",
            lambda kq: kq == [
                "Số CCCD không khớp giới tính hoặc thế kỷ sinh "
                "(chữ số thứ 4 là '1', cần '0' cho Nam sinh năm 1990)",
                "Số CCCD không khớp 2 số cuối năm sinh "
                "(chữ số thứ 5–6 là '99', cần '90')",
            ],
        ),
        (
            "CCCD 11 chữ số bỏ qua để L06 xử lý",
            "00108824532", "Nam", "18/02/1988",
            lambda kq: kq == [],
        ),
        (
            "CCCD None bỏ qua để L01/L06 xử lý",
            None, "Nam", "18/02/1988",
            lambda kq: kq == [],
        ),
        (
            "CCCD kiểu số bỏ qua, không làm sập",
            1088245328, "Nam", "18/02/1988",
            lambda kq: kq == [],
        ),
        (
            "ngày sinh 31/02/2000 không tồn tại thì bỏ qua để L07 xử lý",
            "001200000001", "Nam", "31/02/2000",
            lambda kq: kq == [],
        ),
        (
            "ngày sinh sai định dạng thì bỏ qua để L07 xử lý",
            "001088245328", "Nam", "1988-02-18",
            lambda kq: kq == [],
        ),
        (
            "ngày sinh None thì bỏ qua để L01/L07 xử lý",
            "001088245328", "Nam", None,
            lambda kq: kq == [],
        ),
        (
            "giới tính None thì bỏ qua",
            "001088245328", None, "18/02/1988",
            lambda kq: kq == [],
        ),
        (
            "giới tính Khác không nhận ra thì bỏ qua",
            "001088245328", "Khác", "18/02/1988",
            lambda kq: kq == [],
        ),
        (
            "năm sinh 1899 ngoài khoảng 1900-2399 thì bỏ qua",
            "001099000001", "Nam", "01/01/1899",
            lambda kq: kq == [],
        ),
        (
            "năm sinh 2400 ngoài khoảng 1900-2399 thì bỏ qua",
            "001400000001", "Nam", "01/01/2400",
            lambda kq: kq == [],
        ),
    ]
    # Chạy lần lượt từng ca đối chiếu số CCCD G7.05
    for ten_ca, so_cccd, gioi_tinh, ngay_sinh, kiem_tra in cac_ca_doi_chieu_cccd:
        # Gọi hàm đối chiếu thật với dữ liệu của ca
        ket_qua = doi_chieu_so_cccd(so_cccd, gioi_tinh, ngay_sinh)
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

    # Hàm tiện ích tạo bản ghi giả cho kiểm tra QR/OCR, cho phép ghi đè vài trường
    def _ban_ghi_thu(nguon: str, **thay_doi) -> BanGhi:
        """Tạo BanGhi giả cùng bộ dữ liệu mẫu; thay_doi ghi đè trường cần khác."""
        # Bộ dữ liệu mẫu dùng chung để hai bản ghi giống nhau hoàn toàn
        du_lieu_mau = {
            "so_cccd": "001088245328",
            "ho_ten": "Dương Đức Sơn",
            "ngay_sinh": "18/02/1988",
            "gioi_tinh": "Nam",
            "que_quan": "Phường Giả Lập, Quận Giả Lập, Hà Nội",
            "noi_thuong_tru": "Số 1 Đường Giả Lập, Hà Nội",
            "ngay_cap": "09/11/2025",
            "ngay_het_han": None,
        }
        # Ghi đè các trường cần khác giữa QR và OCR
        du_lieu_mau.update(thay_doi)
        # Trả bản ghi với tên file/nguồn tương ứng để dễ phân biệt
        return BanGhi(ten_file=f"{nguon}.jpg", nguon=nguon, **du_lieu_mau)

    # Ca 1: QR và OCR giống nhau hoàn toàn -> không khác trường nào, không thêm lý do
    qr_1 = _ban_ghi_thu("qr")
    # Bản ghi OCR giống hệt bản ghi QR
    ocr_1 = _ban_ghi_thu("ocr")
    # Gọi hàm đối chiếu QR/OCR
    kq_1 = doi_chieu_qr_ocr(qr_1, ocr_1)
    # Đạt khi không có trường khác, danh sách trường khác rỗng và không thêm lý do
    dat_1 = kq_1 == [] and qr_1.truong_khac_qr_ocr == [] and qr_1.ly_do == []
    # In kết quả ca 1
    print(f"[{'OK' if dat_1 else 'FAIL'}] QR và OCR giống nhau: trả rỗng, không thêm lý do")
    # Xử lý nếu ca 1 không đạt
    if not dat_1:
        # Tăng bộ đếm lỗi
        so_ca_loi += 1
        # In kết quả thực tế để dễ sửa sai
        print(f"       kết quả thực tế: {kq_1!r}, trường khác: {qr_1.truong_khac_qr_ocr!r}")

    # Ca 2: khác ho_ten -> trả ['ho_ten'], giữ giá trị QR, thêm đúng 1 lý do L09
    qr_2 = _ban_ghi_thu("qr", ho_ten="Dương Đức Sơn")
    # OCR ghi lệch dấu ở chữ Sơn
    ocr_2 = _ban_ghi_thu("ocr", ho_ten="Dương Đức Sớn")
    # Thêm sẵn một lý do cũ để kiểm tra hàm không xóa lý do cũ
    qr_2.ly_do.append(tao_ly_do("L04", None, "Ảnh hơi mờ, nên kiểm tra kỹ"))
    # Đặt sẵn danh sách trường khác cũ để kiểm tra được ghi đè đúng
    qr_2.truong_khac_qr_ocr = ["so_cccd"]
    # Gọi hàm đối chiếu QR/OCR
    kq_2 = doi_chieu_qr_ocr(qr_2, ocr_2)
    # Lý do L09 mong đợi đúng mẫu yêu cầu với tên trường ho_ten
    ly_do_mong_doi = tao_ly_do("L09", "ho_ten", "QR và OCR khác nhau ở: ho_ten")
    # Đạt khi trả đúng trường khác, giữ giá trị QR, cập nhật danh sách và thêm lý do
    dat_2 = (
        kq_2 == ["ho_ten"]
        and qr_2.ho_ten == "Dương Đức Sơn"
        and ocr_2.ho_ten == "Dương Đức Sớn"
        and qr_2.truong_khac_qr_ocr == ["ho_ten"]
        and len(qr_2.ly_do) == 2
        and qr_2.ly_do[0]["ma"] == "L04"
        and qr_2.ly_do[1] == ly_do_mong_doi
    )
    # In kết quả ca 2
    print(f"[{'OK' if dat_2 else 'FAIL'}] Khác ho_ten: trả ['ho_ten'], giữ giá trị QR, thêm lý do 'QR và OCR khác nhau ở: ho_ten'")
    # Xử lý nếu ca 2 không đạt
    if not dat_2:
        # Tăng bộ đếm lỗi
        so_ca_loi += 1
        # In kết quả thực tế để dễ sửa sai
        print(f"       kết quả thực tế: {kq_2!r}, lý do: {qr_2.ly_do!r}")

    # Ca 3: khác nhiều trường -> trả đúng thứ tự cố định, thêm đủ lý do, giữ giá trị QR
    qr_3 = _ban_ghi_thu(
        "qr",
        so_cccd="001088245328",
        ho_ten="Dương Đức Sơn",
        gioi_tinh="Nam",
        noi_thuong_tru="Số 1 Đường Giả Lập, Hà Nội",
        ngay_cap="09/11/2025",
        ngay_het_han="09/11/2035",
    )
    # Bản ghi OCR khác ở so_cccd, ho_ten, gioi_tinh, noi_thuong_tru, ngay_cap, ngay_het_han
    ocr_3 = _ban_ghi_thu(
        "ocr",
        so_cccd="001088245329",
        ho_ten="Duong Duc Son",
        gioi_tinh="Nữ",
        noi_thuong_tru=None,
        ngay_cap="10/11/2025",
        ngay_het_han="09/11/2036",
    )
    # Gọi hàm đối chiếu QR/OCR
    kq_3 = doi_chieu_qr_ocr(qr_3, ocr_3)
    # Danh sách trường khác mong đợi theo đúng thứ tự cố định trong đặc tả
    truong_mong_doi = [
        "so_cccd", "ho_ten", "gioi_tinh", "noi_thuong_tru", "ngay_cap", "ngay_het_han"
    ]
    # Đạt khi đủ trường, đúng thứ tự, giữ nguyên giá trị QR và mỗi trường có 1 lý do L09
    dat_3 = (
        kq_3 == truong_mong_doi
        and qr_3.so_cccd == "001088245328"
        and qr_3.ho_ten == "Dương Đức Sơn"
        and qr_3.gioi_tinh == "Nam"
        and qr_3.noi_thuong_tru == "Số 1 Đường Giả Lập, Hà Nội"
        and qr_3.truong_khac_qr_ocr == truong_mong_doi
        and len(qr_3.ly_do) == len(truong_mong_doi)
        and all(
            qr_3.ly_do[i] == tao_ly_do("L09", truong, f"QR và OCR khác nhau ở: {truong}")
            for i, truong in enumerate(truong_mong_doi)
        )
    )
    # In kết quả ca 3
    print(f"[{'OK' if dat_3 else 'FAIL'}] Khác nhiều trường: trả đúng thứ tự, đủ lý do, giữ giá trị QR")
    # Xử lý nếu ca 3 không đạt
    if not dat_3:
        # Tăng bộ đếm lỗi
        so_ca_loi += 1
        # In kết quả thực tế để dễ sửa sai
        print(f"       kết quả thực tế: {kq_3!r}, lý do: {qr_3.ly_do!r}")

    # Ca 4: chỉ khác do NFC/NFD, khoảng trắng thừa và None/rỗng -> coi như giống nhau
    qr_4 = _ban_ghi_thu(
        "qr",
        ho_ten=unicodedata.normalize("NFD", "Dương Đức Sơn"),
        que_quan="Phường Giả Lập, Quận Giả Lập, Hà Nội",
        noi_thuong_tru=None,
        ngay_het_han="   ",
    )
    # OCR dùng NFC, thêm khoảng trắng thừa, chuỗi rỗng/None ở các trường tương ứng
    ocr_4 = _ban_ghi_thu(
        "ocr",
        ho_ten="  Dương   Đức  Sơn ",
        que_quan=" Phường  Giả Lập,   Quận Giả Lập, Hà Nội ",
        noi_thuong_tru="",
        ngay_het_han=None,
    )
    # Gọi hàm đối chiếu QR/OCR
    kq_4 = doi_chieu_qr_ocr(qr_4, ocr_4)
    # Đạt khi không có trường khác và không thêm lý do nào
    dat_4 = kq_4 == [] and qr_4.truong_khac_qr_ocr == [] and qr_4.ly_do == []
    # In kết quả ca 4
    print(f"[{'OK' if dat_4 else 'FAIL'}] Khác NFC/khoảng trắng/None-rỗng: coi như giống nhau")
    # Xử lý nếu ca 4 không đạt
    if not dat_4:
        # Tăng bộ đếm lỗi
        so_ca_loi += 1
        # In kết quả thực tế để dễ sửa sai
        print(f"       kết quả thực tế: {kq_4!r}, lý do: {qr_4.ly_do!r}")

    # Ca 5: bản ghi QR None -> trả rỗng, không làm sập
    kq_5 = doi_chieu_qr_ocr(None, _ban_ghi_thu("ocr"))
    # Đạt khi trả rỗng
    dat_5 = kq_5 == []
    # In kết quả ca 5
    print(f"[{'OK' if dat_5 else 'FAIL'}] Bản ghi QR là None: trả rỗng, không làm sập")
    # Xử lý nếu ca 5 không đạt
    if not dat_5:
        # Tăng bộ đếm lỗi
        so_ca_loi += 1
        # In kết quả thực tế
        print(f"       kết quả thực tế: {kq_5!r}")

    # Ca 6: bản ghi OCR None -> trả rỗng, không làm sập
    kq_6 = doi_chieu_qr_ocr(_ban_ghi_thu("qr"), None)
    # Đạt khi trả rỗng
    dat_6 = kq_6 == []
    # In kết quả ca 6
    print(f"[{'OK' if dat_6 else 'FAIL'}] Bản ghi OCR là None: trả rỗng, không làm sập")
    # Xử lý nếu ca 6 không đạt
    if not dat_6:
        # Tăng bộ đếm lỗi
        so_ca_loi += 1
        # In kết quả thực tế
        print(f"       kết quả thực tế: {kq_6!r}")

    # Ca 7: cả hai bản ghi None -> trả rỗng, không làm sập
    kq_7 = doi_chieu_qr_ocr(None, None)
    # Đạt khi trả rỗng
    dat_7 = kq_7 == []
    # In kết quả ca 7
    print(f"[{'OK' if dat_7 else 'FAIL'}] Cả hai bản ghi là None: trả rỗng, không làm sập")
    # Xử lý nếu ca 7 không đạt
    if not dat_7:
        # Tăng bộ đếm lỗi
        so_ca_loi += 1
        # In kết quả thực tế
        print(f"       kết quả thực tế: {kq_7!r}")

    # In kết luận cuối cùng và thoát mã 1 nếu có ca lỗi
    if so_ca_loi == 0:
        # Tất cả ca đều đạt
        print("Tất cả kiểm tra G7.01–G7.02, G7.05–G7.06: OK")
    else:
        # Báo số ca lỗi để dễ chẩn đoán
        print(f"Có {so_ca_loi} ca kiểm tra thất bại!")
        # Thoát với mã lỗi để CI/người dùng phát hiện
        sys.exit(1)
