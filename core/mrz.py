# -*- coding: utf-8 -*-
"""Đọc 2 dòng MRZ của hộ chiếu (chuẩn ICAO Doc 9303, mẫu TD3).

MRZ (Machine Readable Zone - vùng đọc bằng máy) của hộ chiếu nằm ở 2 dòng
cuối trang thông tin, mỗi dòng đúng 44 ký tự. Chỉ dùng các ký tự:
- chữ in hoa A-Z,
- chữ số 0-9,
- ký tự điền chỗ trống "<".

Cấu trúc dòng 1 (44 ký tự), tính vị trí từ 1:
- 1      : loại giấy tờ, hộ chiếu là "P".
- 2      : loại phụ (ví dụ "<" hoặc "N"...).
- 3-5    : mã nước cấp (3 chữ cái, ví dụ "UTO" là mã mẫu của ICAO).
- 6-44   : họ và tên: "HỌ<<TÊN1<TÊN2", phần đệm bằng "<".
           Hai dấu "<" liên tiếp ngăn cách họ với tên.

Cấu trúc dòng 2 (44 ký tự), tính vị trí từ 1:
- 1-9    : số hộ chiếu.
- 10     : chữ số kiểm tra của số hộ chiếu (vị trí 1-9).
- 11-13  : quốc tịch (3 chữ cái).
- 14-19  : ngày sinh dạng YYMMDD (năm chỉ có 2 chữ số).
- 20     : chữ số kiểm tra của ngày sinh (vị trí 14-19).
- 21     : giới tính: M = Nam, F = Nữ, X hoặc "<" = Không xác định.
- 22-27  : ngày hết hạn dạng YYMMDD.
- 28     : chữ số kiểm tra của ngày hết hạn (vị trí 22-27).
- 29-42  : số cá nhân (tùy chọn, nếu không có thì toàn "<").
- 43     : chữ số kiểm tra của số cá nhân (vị trí 29-42).
- 44     : chữ số kiểm tra tổng hợp của các vị trí 1-10, 14-20, 22-43.

Cách tính chữ số kiểm tra (check digit):
- Mỗi ký tự đổi thành số: 0-9 -> 0-9, A-Z -> 10-35, "<" -> 0.
- Nhân lần lượt với trọng số 7, 3, 1, 7, 3, 1, ... rồi cộng tất cả lại.
- Lấy tổng chia lấy dư cho 10, số dư chính là chữ số kiểm tra.

Lưu ý phạm vi G13.03:
- Chỉ hỗ trợ mẫu hộ chiếu 2 dòng x 44 ký tự (TD3).
- Chưa nối vào pipeline/OCR/UI/BanGhi; sai chữ số kiểm tra chỉ là cảnh báo
  trong kết quả trả về, chưa thêm mã lý do phân loại nào.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 core\\mrz.py
"""

# Bắt buộc 2 dòng MRZ cho hộ chiếu mẫu TD3
SO_DONG_MRZ = 2
# Mỗi dòng MRZ của hộ chiếu mẫu TD3 dài đúng 44 ký tự
DO_DAI_DONG_MRZ = 44
# Trọng số lặp lại khi tính chữ số kiểm tra
TRONG_SO_KIEM_TRA = (7, 3, 1)
# Ký tự dùng để điền chỗ trống trong MRZ
KY_TU_DIEN = "<"
# Tập ký tự hợp lệ trong MRZ: chữ in hoa, chữ số và ký tự điền
KY_TU_HOP_LE = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<")
# Mốc thế kỷ khi quy đổi năm sinh 2 chữ số (năm hiện tại trở về trước)
THE_KY_NGAY_SINH_HIEN_TAI = 2000
# Mốc thế kỷ khi quy đổi năm sinh 2 chữ số lớn hơn năm hiện tại (thế kỷ trước)
THE_KY_NGAY_SINH_TRUOC = 1900
# Hằng số có tên rõ: ngày hết hạn trên hộ chiếu luôn thuộc thế kỷ 21 (20YY)
THE_KY_NGAY_HET_HAN = 2000
# Bảng quy đổi ký tự sang giá trị số dùng khi tính chữ số kiểm tra
BANG_GIA_TRI = {
    **{str(so): so for so in range(10)},
    **{chr(ord("A") + i): 10 + i for i in range(26)},
    "<": 0,
}
# Nhãn tiếng Việt của giới tính theo ký tự trên MRZ
BANG_GIOI_TINH = {
    "M": "Nam",
    "F": "Nữ",
    "X": "Khác",
    "<": None,
}


# Hàm đổi một ký tự MRZ thành giá trị số để tính chữ số kiểm tra
def _gia_tri_ky_tu(ky_tu: str) -> int:
    """Trả giá trị số của ký tự: 0-9 -> 0-9, A-Z -> 10-35, '<' -> 0."""
    # Tra bảng quy đổi; ký tự không hợp lệ sẽ báo lỗi rõ ràng
    if ky_tu not in BANG_GIA_TRI:
        # Ném lỗi để người gọi biết dữ liệu không đúng chuẩn MRZ
        raise ValueError(f"Ký tự không hợp lệ trong MRZ: {ky_tu!r}")
    # Trả giá trị số tương ứng
    return BANG_GIA_TRI[ky_tu]


# Hàm thuần tính chữ số kiểm tra cho một chuỗi ký tự MRZ
def tinh_chu_so_kiem_tra(chuoi: str) -> str:
    """Tính chữ số kiểm tra (0-9) của chuỗi MRZ theo trọng số 7-3-1."""
    # Không phải chuỗi thì coi như chuỗi rỗng để tránh lỗi kiểu dữ liệu
    if not isinstance(chuoi, str):
        # Đổi về chuỗi rỗng, kết quả sẽ là "0"
        chuoi = ""
    # Chuẩn hóa chữ in hoa để nhận cả chữ thường
    chuoi = chuoi.upper()
    # Biến cộng dồn tổng có trọng số
    tong = 0
    # Duyệt từng ký tự kèm vị trí bắt đầu từ 0
    for vi_tri, ky_tu in enumerate(chuoi):
        # Lấy giá trị số của ký tự hiện tại
        gia_tri = _gia_tri_ky_tu(ky_tu)
        # Chọn trọng số theo chu kỳ 7, 3, 1
        trong_so = TRONG_SO_KIEM_TRA[vi_tri % len(TRONG_SO_KIEM_TRA)]
        # Cộng giá trị nhân trọng số vào tổng
        tong += gia_tri * trong_so
    # Chữ số kiểm tra là số dư của tổng chia cho 10
    return str(tong % 10)


# Hàm nội bộ tạo kết quả rỗng/thất bại cho đồng nhất các khóa trả về
def _ket_qua_loi(canh_bao: list[str]) -> dict:
    """Trả dict kết quả khi MRZ sai cấu trúc, trạng thái 'chua_ro'."""
    # Trả đủ khóa để nơi gọi không bị lỗi khi truy cập
    return {
        "hop_le": False,
        "loai_giay_to": None,
        "nuoc_cap": None,
        "ho": None,
        "ten": None,
        "ho_ten": None,
        "so_ho_chieu": None,
        "quoc_tich": None,
        "ngay_sinh": None,
        "gioi_tinh": None,
        "ngay_het_han": None,
        "so_ca_nhan": None,
        "kiem_tra": {},
        "canh_bao": list(canh_bao),
        "trang_thai": "chua_ro",
    }


# Hàm chuẩn hóa đầu vào thành danh sách đúng 2 dòng MRZ
def _tach_dong_mrz(cac_dong) -> list[str]:
    """Đổi đầu vào (list/tuple 2 dòng hoặc chuỗi nhiều dòng) thành list dòng."""
    # Nếu là chuỗi thì tách theo xuống dòng
    if isinstance(cac_dong, str):
        # Tách chuỗi thành các dòng, bỏ dòng trống ở đầu/cuối
        dong = cac_dong.splitlines()
    # Nếu là list hoặc tuple thì sao chép ra list mới
    elif isinstance(cac_dong, (list, tuple)):
        # Mỗi phần tử phải là chuỗi, nếu không thì trả rỗng để báo lỗi sau
        dong = [muc if isinstance(muc, str) else "" for muc in cac_dong]
    # Các kiểu khác (None, số, ...) coi như không có dòng nào
    else:
        # Trả list rỗng
        dong = []
    # Bỏ các dòng trống ở đầu và cuối danh sách
    while dong and not dong[0].strip():
        # Xóa dòng trống đầu tiên
        dong.pop(0)
    # Tiếp tục bỏ dòng trống ở cuối
    while dong and not dong[-1].strip():
        # Xóa dòng trống cuối cùng
        dong.pop()
    # Trả danh sách dòng đã chuẩn hóa khoảng trắng ngoài cùng và chữ hoa
    return [muc.strip().upper() for muc in dong]


# Hàm kiểm tra một chuỗi ngày 6 chữ số YYMMDD có hợp lệ theo lịch không
def _hop_le_ngay_du_lieu(chuoi_6: str) -> bool:
    """Kiểm tra 6 ký tự có phải YYMMDD và tháng/ngày có thật trên lịch không."""
    # Phải đúng 6 ký tự và toàn là chữ số
    if not isinstance(chuoi_6, str) or len(chuoi_6) != 6 or not chuoi_6.isdigit():
        # Sai định dạng thì không hợp lệ
        return False
    # Lấy hai chữ số tháng
    thang = int(chuoi_6[2:4])
    # Lấy hai chữ số ngày
    ngay = int(chuoi_6[4:6])
    # Tháng phải từ 1 đến 12, ngày phải từ 1 đến 31
    if not (1 <= thang <= 12 and 1 <= ngay <= 31):
        # Ngoài khoảng thì không hợp lệ
        return False
    # Ngày 29/02 chỉ hợp lệ nếu năm nhuận; kiểm tra theo từng thế kỷ
    for the_ky in (THE_KY_NGAY_SINH_TRUOC, THE_KY_NGAY_SINH_HIEN_TAI):
        # Thử ghép năm đầy đủ và kiểm tra bằng module datetime
        try:
            # Import cục bộ để module giữ thuần, không cần mạng hay đĩa
            from datetime import date

            # Tạo date thử; nếu lịch không có ngày này sẽ ném ValueError
            date(the_ky + int(chuoi_6[0:2]), thang, ngay)
            # Có ít nhất một thế kỷ hợp lệ thì ngày hợp lệ
            return True
        # Bỏ qua lỗi ngày không có trên lịch
        except ValueError:
            # Thử thế kỷ tiếp theo
            continue
    # Cả hai thế kỷ đều không hợp lệ
    return False


# Hàm quy đổi ngày sinh 6 chữ số sang dd/mm/yyyy theo quy tắc thế kỷ
def _doi_ngay_sinh(chuoi_6: str, nam_hien_tai: int) -> str | None:
    """Quy đổi YYMMDD thành dd/mm/yyyy; trả None nếu ngày không hợp lệ."""
    # Kiểm tra định dạng và lịch trước khi quy đổi
    if not _hop_le_ngay_du_lieu(chuoi_6):
        # Ngày sai thì trả None
        return None
    # Lấy năm 2 chữ số dạng số nguyên
    nam_2_chu_so = int(chuoi_6[0:2])
    # Lấy 2 chữ số cuối của năm hiện tại để so sánh
    nam_hien_tai_2_chu_so = nam_hien_tai % 100
    # Năm 2 chữ số lớn hơn năm hiện tại thì thuộc thế kỷ trước
    if nam_2_chu_so > nam_hien_tai_2_chu_so:
        # Ví dụ năm hiện tại 2026, YY = 99 -> 1999
        nam_day_du = THE_KY_NGAY_SINH_TRUOC + nam_2_chu_so
    # Ngược lại thuộc thế kỷ hiện tại
    else:
        # Ví dụ năm hiện tại 2026, YY = 00 -> 2000
        nam_day_du = THE_KY_NGAY_SINH_HIEN_TAI + nam_2_chu_so
    # Ghép ngày/tháng/năm theo định dạng quen thuộc dd/mm/yyyy
    return f"{chuoi_6[4:6]}/{chuoi_6[2:4]}/{nam_day_du:04d}"


# Hàm quy đổi ngày hết hạn 6 chữ số sang dd/mm/yyyy theo hằng số thế kỷ
def _doi_ngay_het_han(chuoi_6: str) -> str | None:
    """Quy đổi YYMMDD ngày hết hạn thành dd/mm/yyyy; trả None nếu sai."""
    # Kiểm tra định dạng và lịch trước khi quy đổi
    if not _hop_le_ngay_du_lieu(chuoi_6):
        # Ngày sai thì trả None
        return None
    # Năm hết hạn luôn cộng vào hằng số THE_KY_NGAY_HET_HAN (2000)
    nam_day_du = THE_KY_NGAY_HET_HAN + int(chuoi_6[0:2])
    # Trả về định dạng dd/mm/yyyy
    return f"{chuoi_6[4:6]}/{chuoi_6[2:4]}/{nam_day_du:04d}"


# Hàm tách họ và tên từ vùng tên (vị trí 6-44) của dòng 1
def _tach_ho_ten(vung_ten: str) -> tuple[str, str]:
    """Tách 'HO<<TEN1<TEN2' thành (họ, tên) dạng chữ thường cách nhau."""
    # Bỏ các ký tự điền '<' ở cuối vùng tên
    vung_ten = vung_ten.rstrip(KY_TU_DIEN)
    # Nếu có dấu ngăn cách '<<' giữa họ và tên
    if "<<" in vung_ten:
        # Cắt tại dấu '<<' đầu tiên thành họ và phần tên
        phan_ho, phan_ten = vung_ten.split("<<", 1)
    # Trường hợp không có '<<' (hiếm, tên chỉ có một phần)
    else:
        # Coi toàn bộ là họ, tên để trống
        phan_ho, phan_ten = vung_ten, ""
    # Đổi '<' trong họ thành khoảng trắng và gộp khoảng trắng thừa
    ho = " ".join(phan_ho.replace(KY_TU_DIEN, " ").split())
    # Đổi '<' trong tên thành khoảng trắng và gộp khoảng trắng thừa
    ten = " ".join(phan_ten.replace(KY_TU_DIEN, " ").split())
    # Trả về cặp (họ, tên)
    return ho, ten


# Hàm thuần đọc và kiểm tra 2 dòng MRZ hộ chiếu mẫu TD3
def doc_mrz(cac_dong, nam_hien_tai: int | None = None) -> dict:
    """Đọc 2 dòng MRZ hộ chiếu, tính các chữ số kiểm tra và trả về dict.

    Tham số:
    - cac_dong: list/tuple 2 dòng MRZ hoặc chuỗi 2 dòng cách nhau xuống dòng.
    - nam_hien_tai: năm dùng để xác định thế kỷ ngày sinh (mặc định năm nay);
      chỉ cần truyền khi viết test để kết quả cố định.

    Kết quả trả về luôn có các khóa:
    hop_le, loai_giay_to, nuoc_cap, ho, ten, ho_ten, so_ho_chieu, quoc_tich,
    ngay_sinh, gioi_tinh, ngay_het_han, so_ca_nhan, kiem_tra, canh_bao,
    trang_thai. Trạng thái: "chac_chan", "can_xem_lai" hoặc "chua_ro".
    """
    # Xác định năm hiện tại nếu nơi gọi không truyền vào
    if nam_hien_tai is None:
        # Lấy năm của ngày hôm nay
        from datetime import date

        # Chỉ cần năm, không cần giờ/phút
        nam_hien_tai = date.today().year
    # Chuẩn hóa đầu vào thành danh sách dòng
    dong = _tach_dong_mrz(cac_dong)
    # Phải có đúng 2 dòng MRZ
    if len(dong) != SO_DONG_MRZ:
        # Báo lỗi cấu trúc số dòng
        return _ket_qua_loi(["MRZ phải có đúng 2 dòng"])
    # Kiểm tra độ dài từng dòng phải đúng 44 ký tự
    if any(len(mot_dong) != DO_DAI_DONG_MRZ for mot_dong in dong):
        # Báo lỗi cấu trúc độ dài
        return _ket_qua_loi(["Mỗi dòng MRZ phải dài đúng 44 ký tự"])
    # Kiểm tra mọi ký tự đều thuộc A-Z, 0-9 hoặc '<'
    if any(ky_tu not in KY_TU_HOP_LE for mot_dong in dong for ky_tu in mot_dong):
        # Báo lỗi có ký tự lạ
        return _ket_qua_loi(["MRZ có ký tự không hợp lệ"])
    # Tách riêng dòng 1 và dòng 2 cho dễ đọc
    dong_1, dong_2 = dong
    # Danh sách cảnh báo (mỗi phần tử là câu tiếng Việt ngắn)
    canh_bao: list[str] = []
    # Cờ đánh dấu dữ liệu có cấu trúc hộ chiếu hợp lệ không
    hop_le = True
    # Cờ riêng cho lỗi phải xếp vào "chua_ro" (sai cấu trúc/ngày/loại giấy)
    loi_nghiem_trong = False
    # Vị trí 1 của dòng 1 phải là 'P' (Passport - hộ chiếu)
    if dong_1[0] != "P":
        # Thêm cảnh báo loại giấy tờ không phải hộ chiếu
        canh_bao.append("Loại giấy tờ không phải hộ chiếu (ký tự đầu phải là P)")
        # Đánh dấu không hợp lệ
        hop_le = False
        # Xếp vào nhóm chưa rõ
        loi_nghiem_trong = True
    # Lấy 2 ký tự loại giấy tờ ở vị trí 1-2
    loai_giay_to = dong_1[0:2]
    # Lấy mã nước cấp 3 ký tự ở vị trí 3-5
    nuoc_cap = dong_1[2:5].strip(KY_TU_DIEN) or None
    # Tách họ và tên từ vị trí 6-44
    ho, ten = _tach_ho_ten(dong_1[5:DO_DAI_DONG_MRZ])
    # Ghép họ tên đầy đủ để hiển thị
    ho_ten = " ".join(phan for phan in (ho, ten) if phan) or None
    # Số hộ chiếu ở vị trí 1-9 dòng 2 (bỏ ký tự điền '<' ở hai đầu)
    so_ho_chieu = dong_2[0:9].strip(KY_TU_DIEN) or None
    # Nếu không có số hộ chiếu thì dữ liệu không dùng được
    if so_ho_chieu is None:
        # Thêm cảnh báo thiếu số hộ chiếu
        canh_bao.append("Thiếu số hộ chiếu trong MRZ")
        # Không hợp lệ
        hop_le = False
        # Xếp vào nhóm chưa rõ
        loi_nghiem_trong = True
    # Chữ số kiểm tra số hộ chiếu ở vị trí 10 (chỉ số 9)
    kt_so_ho_chieu_thuc_te = dong_2[9]
    # Quốc tịch ở vị trí 11-13 (chỉ số 10:13)
    quoc_tich = dong_2[10:13].strip(KY_TU_DIEN) or None
    # Chuỗi ngày sinh 6 chữ số ở vị trí 14-19 (chỉ số 13:19)
    ngay_sinh_tho = dong_2[13:19]
    # Chữ số kiểm tra ngày sinh ở vị trí 20 (chỉ số 19)
    kt_ngay_sinh_thuc_te = dong_2[19]
    # Ký tự giới tính ở vị trí 21 (chỉ số 20)
    ky_tu_gioi_tinh = dong_2[20]
    # Chuỗi ngày hết hạn 6 chữ số ở vị trí 22-27 (chỉ số 21:27)
    ngay_het_han_tho = dong_2[21:27]
    # Chữ số kiểm tra ngày hết hạn ở vị trí 28 (chỉ số 27)
    kt_ngay_het_han_thuc_te = dong_2[27]
    # Vùng số cá nhân 14 ký tự ở vị trí 29-42 (chỉ số 28:42)
    vung_so_ca_nhan = dong_2[28:42]
    # Số cá nhân bỏ ký tự điền, rỗng thì để None
    so_ca_nhan = vung_so_ca_nhan.strip(KY_TU_DIEN) or None
    # Chữ số kiểm tra số cá nhân ở vị trí 43 (chỉ số 42)
    kt_so_ca_nhan_thuc_te = dong_2[42]
    # Chữ số kiểm tra tổng hợp ở vị trí 44 (chỉ số 43)
    kt_tong_hop_thuc_te = dong_2[43]
    # Quy đổi giới tính sang tiếng Việt; ký tự lạ coi như không xác định
    if ky_tu_gioi_tinh in BANG_GIOI_TINH:
        # Lấy nhãn tương ứng (M->Nam, F->Nữ, X->Khác, '<'->None)
        gioi_tinh = BANG_GIOI_TINH[ky_tu_gioi_tinh]
    # Trường hợp ký tự giới tính không nằm trong chuẩn
    else:
        # Không quy đổi được
        gioi_tinh = None
        # Cảnh báo giới tính lạ
        canh_bao.append(f"Giới tính không hợp lệ: {ky_tu_gioi_tinh!r}")
    # Kiểm tra ngày sinh có đúng định dạng và có trên lịch không
    if _hop_le_ngay_du_lieu(ngay_sinh_tho):
        # Quy đổi ngày sinh sang dd/mm/yyyy
        ngay_sinh = _doi_ngay_sinh(ngay_sinh_tho, nam_hien_tai)
    # Ngày sinh sai định dạng hoặc không có trên lịch
    else:
        # Không quy đổi được
        ngay_sinh = None
        # Cảnh báo ngày sinh không hợp lệ
        canh_bao.append("Ngày sinh (YYMMDD) không hợp lệ")
        # Không hợp lệ
        hop_le = False
        # Xếp vào nhóm chưa rõ
        loi_nghiem_trong = True
    # Kiểm tra ngày hết hạn có đúng định dạng và có trên lịch không
    if _hop_le_ngay_du_lieu(ngay_het_han_tho):
        # Quy đổi ngày hết hạn sang dd/mm/yyyy
        ngay_het_han = _doi_ngay_het_han(ngay_het_han_tho)
    # Ngày hết hạn sai định dạng hoặc không có trên lịch
    else:
        # Không quy đổi được
        ngay_het_han = None
        # Cảnh báo ngày hết hạn không hợp lệ
        canh_bao.append("Ngày hết hạn (YYMMDD) không hợp lệ")
        # Không hợp lệ
        hop_le = False
        # Xếp vào nhóm chưa rõ
        loi_nghiem_trong = True
    # Dict chi tiết từng chữ số kiểm tra
    kiem_tra: dict[str, dict] = {}
    # Tính chữ số kiểm tra mong đợi cho số hộ chiếu (vị trí 1-9)
    kt_so_ho_chieu_mong_doi = tinh_chu_so_kiem_tra(dong_2[0:9])
    # So sánh với chữ số thực tế trên MRZ
    kt_so_ho_chieu_hop_le = kt_so_ho_chieu_thuc_te == kt_so_ho_chieu_mong_doi
    # Lưu chi tiết kiểm tra số hộ chiếu
    kiem_tra["so_ho_chieu"] = {
        "mong_doi": kt_so_ho_chieu_mong_doi,
        "thuc_te": kt_so_ho_chieu_thuc_te,
        "hop_le": kt_so_ho_chieu_hop_le,
    }
    # Nếu sai chữ số kiểm tra số hộ chiếu
    if not kt_so_ho_chieu_hop_le:
        # Thêm cảnh báo nêu rõ mong đợi và thực tế
        canh_bao.append(
            "Sai chữ số kiểm tra số hộ chiếu "
            f"(mong đợi {kt_so_ho_chieu_mong_doi}, thực tế {kt_so_ho_chieu_thuc_te})"
        )
    # Tính chữ số kiểm tra mong đợi cho ngày sinh (vị trí 14-19)
    kt_ngay_sinh_mong_doi = tinh_chu_so_kiem_tra(ngay_sinh_tho)
    # So sánh với chữ số thực tế
    kt_ngay_sinh_hop_le = kt_ngay_sinh_thuc_te == kt_ngay_sinh_mong_doi
    # Lưu chi tiết kiểm tra ngày sinh
    kiem_tra["ngay_sinh"] = {
        "mong_doi": kt_ngay_sinh_mong_doi,
        "thuc_te": kt_ngay_sinh_thuc_te,
        "hop_le": kt_ngay_sinh_hop_le,
    }
    # Nếu sai chữ số kiểm tra ngày sinh
    if not kt_ngay_sinh_hop_le:
        # Thêm cảnh báo
        canh_bao.append(
            "Sai chữ số kiểm tra ngày sinh "
            f"(mong đợi {kt_ngay_sinh_mong_doi}, thực tế {kt_ngay_sinh_thuc_te})"
        )
    # Tính chữ số kiểm tra mong đợi cho ngày hết hạn (vị trí 22-27)
    kt_ngay_het_han_mong_doi = tinh_chu_so_kiem_tra(ngay_het_han_tho)
    # So sánh với chữ số thực tế
    kt_ngay_het_han_hop_le = kt_ngay_het_han_thuc_te == kt_ngay_het_han_mong_doi
    # Lưu chi tiết kiểm tra ngày hết hạn
    kiem_tra["ngay_het_han"] = {
        "mong_doi": kt_ngay_het_han_mong_doi,
        "thuc_te": kt_ngay_het_han_thuc_te,
        "hop_le": kt_ngay_het_han_hop_le,
    }
    # Nếu sai chữ số kiểm tra ngày hết hạn
    if not kt_ngay_het_han_hop_le:
        # Thêm cảnh báo
        canh_bao.append(
            "Sai chữ số kiểm tra ngày hết hạn "
            f"(mong đợi {kt_ngay_het_han_mong_doi}, thực tế {kt_ngay_het_han_thuc_te})"
        )
    # Tính chữ số kiểm tra số cá nhân (vị trí 29-42)
    kt_so_ca_nhan_mong_doi = tinh_chu_so_kiem_tra(vung_so_ca_nhan)
    # Theo ICAO, nếu số cá nhân rỗng thì chữ số kiểm tra có thể là '0' hoặc '<'
    if not so_ca_nhan and kt_so_ca_nhan_thuc_te in ("0", KY_TU_DIEN):
        # Chấp nhận cả hai trường hợp hợp lệ
        kt_so_ca_nhan_hop_le = True
    # Các trường hợp còn lại so sánh bình thường
    else:
        # Phải khớp đúng chữ số mong đợi
        kt_so_ca_nhan_hop_le = kt_so_ca_nhan_thuc_te == kt_so_ca_nhan_mong_doi
    # Lưu chi tiết kiểm tra số cá nhân
    kiem_tra["so_ca_nhan"] = {
        "mong_doi": kt_so_ca_nhan_mong_doi,
        "thuc_te": kt_so_ca_nhan_thuc_te,
        "hop_le": kt_so_ca_nhan_hop_le,
    }
    # Nếu sai chữ số kiểm tra số cá nhân
    if not kt_so_ca_nhan_hop_le:
        # Thêm cảnh báo
        canh_bao.append(
            "Sai chữ số kiểm tra số cá nhân "
            f"(mong đợi {kt_so_ca_nhan_mong_doi}, thực tế {kt_so_ca_nhan_thuc_te})"
        )
    # Ghép các vị trí tham gia chữ số kiểm tra tổng hợp:
    # 1-10 (chỉ số 0:10) + 14-20 (13:20) + 22-43 (21:43)
    chuoi_tong_hop = dong_2[0:10] + dong_2[13:20] + dong_2[21:43]
    # Tính chữ số kiểm tra tổng hợp mong đợi
    kt_tong_hop_mong_doi = tinh_chu_so_kiem_tra(chuoi_tong_hop)
    # So sánh với chữ số thực tế ở vị trí 44
    kt_tong_hop_hop_le = kt_tong_hop_thuc_te == kt_tong_hop_mong_doi
    # Lưu chi tiết kiểm tra tổng hợp
    kiem_tra["tong_hop"] = {
        "mong_doi": kt_tong_hop_mong_doi,
        "thuc_te": kt_tong_hop_thuc_te,
        "hop_le": kt_tong_hop_hop_le,
    }
    # Nếu sai chữ số kiểm tra tổng hợp
    if not kt_tong_hop_hop_le:
        # Thêm cảnh báo
        canh_bao.append(
            "Sai chữ số kiểm tra tổng hợp "
            f"(mong đợi {kt_tong_hop_mong_doi}, thực tế {kt_tong_hop_thuc_te})"
        )
    # Gom các chữ số kiểm tra bị sai để quyết định trạng thái
    co_sai_kiem_tra = not all(muc["hop_le"] for muc in kiem_tra.values())
    # Nếu có lỗi nghiêm trọng về cấu trúc/ngày/loại giấy tờ
    if loi_nghiem_trong:
        # Xếp vào nhóm chưa rõ
        trang_thai = "chua_ro"
    # Nếu chỉ sai chữ số kiểm tra hoặc giới tính lạ
    elif co_sai_kiem_tra or (gioi_tinh is None and ky_tu_gioi_tinh != KY_TU_DIEN):
        # Đưa vào Cần xem lại (G13.03 chưa thêm mã lý do L14)
        trang_thai = "can_xem_lai"
    # Còn lại mọi thứ hợp lệ
    else:
        # Xếp vào nhóm chắc chắn
        trang_thai = "chac_chan"
    # Trả kết quả đầy đủ cho nơi gọi
    return {
        "hop_le": hop_le and not co_sai_kiem_tra,
        "loai_giay_to": loai_giay_to,
        "nuoc_cap": nuoc_cap,
        "ho": ho or None,
        "ten": ten or None,
        "ho_ten": ho_ten,
        "so_ho_chieu": so_ho_chieu,
        "quoc_tich": quoc_tich,
        "ngay_sinh": ngay_sinh,
        "gioi_tinh": gioi_tinh,
        "ngay_het_han": ngay_het_han,
        "so_ca_nhan": so_ca_nhan,
        "kiem_tra": kiem_tra,
        "canh_bao": canh_bao,
        "trang_thai": trang_thai,
    }


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Import json chỉ dùng khi chạy thử để in kết quả dễ đọc
    import json

    # Giải thích ngắn cấu trúc cho người mới
    print("MRZ hộ chiếu (TD3) gồm 2 dòng, mỗi dòng 44 ký tự.")
    print("Dòng 1: P< + mã nước + họ<<tên; dòng 2: số hộ chiếu, quốc tịch,")
    print("ngày sinh, giới tính, ngày hết hạn, số cá nhân và 5 chữ số kiểm tra.")
    # Ví dụ công khai trên mẫu của ICAO (hộ chiếu mẫu, không phải người thật)
    vi_du_mrz = [
        "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<",
        "L898902C36UTO7408122F1204159ZE184226B<<<<<10",
    ]
    # In kết quả đọc thử dưới dạng JSON tiếng Việt
    ket_qua = doc_mrz(vi_du_mrz)
    # In ra màn hình với thụt lề cho dễ đọc
    print(json.dumps(ket_qua, ensure_ascii=False, indent=2))
