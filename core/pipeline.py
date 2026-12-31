# -*- coding: utf-8 -*-
"""Pipeline xử lý ảnh CCCD: QR/OCR/AI, chuẩn hóa, kiểm tra và phân loại (G7.10–G7.11).

Gồm 2 hàm công khai chính (theo docs/CLASSIFICATION_RULES.md mục 6):
- process_file(duong_dan, cau_hinh=None, dung_ai=False) -> BanGhi:
    Đọc ảnh -> đánh giá ảnh -> thử QR trên ảnh gốc -> nếu QR thất bại thì
    tiền xử lý + OCR (AI tùy chọn) -> chuẩn hóa -> thu thập lý do -> phân loại.
    Mọi lỗi bất ngờ trả BanGhi chua_ro kèm mã L13, không làm sập chương trình.
- process_nhieu(danh_sach_duong_dan, callback_tien_do=None, cau_hinh=None,
  dung_ai=False) -> dict:
    Xử lý tuần tự nhiều ảnh, gọi callback sau mỗi ảnh, phát hiện trùng số CCCD
    (L10) trên cả lô, phân loại lại rồi gom 3 nhóm chac_chan/can_xem_lai/chua_ro.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -m pytest -q tests\\test_pipeline.py
    .\\venv\\Scripts\\python.exe -X utf8 main.py data\\samples\\loi\\file_hong.jpg
"""

import math
import re
import unicodedata
from pathlib import Path
from typing import Optional

from config import (
    CAU_HINH,
    DINH_DANG_ANH_CHO_PHEP,
    DINH_DANG_PDF_CHO_PHEP,
    DUNG_LUONG_TOI_DA_BYTE,
    SO_TRANG_PDF_TOI_DA,
)
from core.ai_client import chuan_hoa_bang_ai, dat_lai_bo_dem_ai
from core.card_detector import nan_thang_the, phat_hien_cac_the
from core.classifier import phat_hien_trung, phan_loai, thu_thap_ly_do
from core.image_io import doc_anh
from core.logger import cau_hinh_logger
from core.models import BanGhi, chuan_hoa_loai_giay_to, tao_ly_do
from core.normalize import chuan_hoa_gioi_tinh, chuan_hoa_ho_ten
from core.mrz import DO_DAI_DONG_MRZ, doc_mrz
from core.ocr import (
    lay_canh_bao_ocr,
    ocr_anh,
    sap_xep_dong,
    tach_truong_gplx,
    tach_truong_tu_ocr,
)
from core.pdf_io import dem_trang_pdf, pdf_thanh_anh
from core.preprocess import danh_gia_anh, preprocess
from core.qr_reader import chuyen_ngay, doc_qr, tach_chuoi_qr
from core.validators import doi_chieu_qr_ocr

# 8 trường dữ liệu CCCD trên BanGhi
TRUONG_CCCD = (
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
    "ngay_het_han",
)

# G13: mọi trường dữ liệu có thể có trên BanGhi (CCCD, hộ chiếu, GPLX)
TRUONG_DU_LIEU_MO_RONG = TRUONG_CCCD + (
    "so_ho_chieu",
    "quoc_tich",
    "nuoc_cap",
    "so_ca_nhan",
    "so_giay_phep",
    "hang",
)

# G13: trường đặc trưng chỉ CCCD mới có (dùng để ưu tiên đường CCCD)
TRUONG_CCCD_DAC_TRUNG = (
    "so_cccd",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
)

# G13: ký tự hợp lệ trong dòng MRZ TD3 (chữ in hoa, chữ số, ký tự điền '<')
KY_TU_MRZ = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<")

# G13: từ khóa đặc trưng của GPLX sau khi bỏ dấu, chữ thường
TU_KHOA_GPLX = (
    "giay phep",
    "gplx",
    "license",
    "bang lai",
    # OCR hay đọc mất chữ trong "giấy phép" nhưng vẫn nhận ra "lái xe"/"driver"
    "lai xe",
    "driver",
)

# 3 nhóm kết quả theo đúng thứ tự hiển thị
CAC_NHOM = ("chac_chan", "can_xem_lai", "chua_ro")

# Câu thông báo chuẩn cho 3 mã lỗi cứng do pipeline tạo
THONG_BAO_L02 = "Không đọc được giấy tờ trong ảnh"
THONG_BAO_L03 = "File hỏng, sai định dạng hoặc quá 5 MB"
THONG_BAO_L13 = "Lỗi xử lý ảnh, hãy thử lại hoặc nhập tay"

# G13.01: thông báo rõ cho 2 nhóm lỗi PDF (vẫn dùng mã L03 -> chua_ro)
THONG_BAO_PDF_LOI = (
    "Không đọc được file PDF (hỏng, có mật khẩu hoặc không phải PDF)"
)
THONG_BAO_PDF_QUA_TRANG = (
    f"File PDF có nhiều hơn {SO_TRANG_PDF_TOI_DA} trang, "
    f"chỉ xử lý tối đa {SO_TRANG_PDF_TOI_DA} trang"
)

# Mẫu ngày 8 chữ số ddmmyyyy (chỉ đổi định dạng, lịch hợp lệ do L07 kiểm)
MAU_NGAY_8_SO = re.compile(r"^([0-9]{2})([0-9]{2})([0-9]{4})$")

# Mẫu ngày có dấu phân cách dd/mm/yyyy, dd-mm-yyyy hoặc dd.mm.yyyy
MAU_NGAY_CO_DAU = re.compile(r"^([0-9]{2})[./-]([0-9]{2})[./-]([0-9]{4})$")


# Đọc một khóa cấu hình: ưu tiên cau_hinh truyền vào, thiếu thì lấy CAU_HINH
def _lay_gia_tri_cau_hinh(cau_hinh: Optional[dict], khoa: str):
    """Trả giá trị khóa trong cau_hinh nếu có, ngược lại lấy từ config.CAU_HINH."""
    # Chỉ dùng cau_hinh khi là dict và có khóa cần đọc (tiện test, không sửa config)
    if isinstance(cau_hinh, dict) and khoa in cau_hinh:
        # Trả giá trị người gọi truyền vào
        return cau_hinh[khoa]
    # Mặc định lấy từ cấu hình chuẩn của dự án
    return CAU_HINH[khoa]


# Gom nhiều nguồn cảnh báo thành một list không trùng lặp, giữ thứ tự xuất hiện
def _gop_canh_bao(*cac_nguon) -> list:
    """Gộp các list/chuỗi cảnh báo, bỏ phần tử trùng và bỏ qua kiểu không hợp lệ."""
    # Danh sách kết quả giữ thứ tự xuất hiện
    ket_qua = []
    # Duyệt từng nguồn cảnh báo được truyền vào
    for nguon in cac_nguon:
        # Bỏ qua None
        if nguon is None:
            # Sang nguồn kế tiếp
            continue
        # Chuỗi đơn được bọc thành list một phần tử
        if isinstance(nguon, str):
            # Đổi sang list để duyệt thống nhất
            nguon = [nguon]
        # Bỏ qua kiểu không phải list/tuple
        if not isinstance(nguon, (list, tuple)):
            # Sang nguồn kế tiếp
            continue
        # Duyệt từng cảnh báo
        for muc in nguon:
            # Chỉ thêm nếu chưa xuất hiện trong kết quả
            if muc not in ket_qua:
                # Giữ lại cảnh báo theo thứ tự
                ket_qua.append(muc)
    # Trả danh sách cảnh báo đã lọc trùng
    return ket_qua


# Tạo BanGhi lỗi tối thiểu cho các trường hợp L02/L03/L13
def _tao_ban_ghi_loi(
    ten_file: str,
    ma_loi: str,
    thong_bao: Optional[str] = None,
    loai_giay_to: Optional[str] = None,
) -> BanGhi:
    """Trả BanGhi chua_ro chỉ gồm tên file, loại giấy tờ và đúng một lý do ma_loi."""
    # Bảng thông báo ứng với 3 mã lỗi pipeline tự tạo
    bang_thong_bao = {
        "L02": THONG_BAO_L02,
        "L03": THONG_BAO_L03,
        "L13": THONG_BAO_L13,
    }
    # Dùng thông báo chuyên biệt nếu nơi gọi truyền vào (ví dụ lỗi PDF G13.01)
    if thong_bao is None:
        # Lấy câu thông báo chuẩn; mã lạ mặc định dùng L13
        thong_bao = bang_thong_bao.get(ma_loi, THONG_BAO_L13)
    # Tạo bản ghi với trạng thái chua_ro và lý do tương ứng
    return BanGhi(
        ten_file=ten_file,
        loai_giay_to=chuan_hoa_loai_giay_to(loai_giay_to),
        trang_thai="chua_ro",
        ly_do=[tao_ly_do(ma_loi, None, thong_bao)],
    )


# Gắn mã L13 và chuyển một bản ghi có sẵn về chua_ro khi gặp lỗi bất ngờ
def _gan_loi_he_thong(ban_ghi: BanGhi) -> BanGhi:
    """Thêm L13 (nếu chưa có) vào bản ghi và đặt lại trạng thái chua_ro."""
    # Phòng khi ly_do bị hỏng không phải list thì tạo lại list rỗng
    if not isinstance(getattr(ban_ghi, "ly_do", None), list):
        # Gán list rỗng để gắn lý do được
        ban_ghi.ly_do = []
    # Kiểm tra bản ghi đã có mã L13 nào chưa để không nhân đôi
    da_co_L13 = any(
        isinstance(ly_do, dict) and ly_do.get("ma") == "L13"
        for ly_do in ban_ghi.ly_do
    )
    # Nếu chưa có thì thêm đúng một lý do L13 chuẩn
    if not da_co_L13:
        # Thêm lý do lỗi xử lý chung
        ban_ghi.ly_do.append(tao_ly_do("L13", None, THONG_BAO_L13))
    # Đặt trạng thái chua_ro theo quy tắc mã cứng
    ban_ghi.trang_thai = "chua_ro"
    # Trả lại bản ghi để nơi gọi dùng tiếp
    return ban_ghi


# Lấy danh sách trường bắt buộc theo loại giấy tờ từ cấu hình
def _lay_truong_bat_buoc_theo_loai(cau_hinh: Optional[dict], loai: str) -> list:
    """Trả trường bắt buộc của loại giấy tờ; CCCD giữ tương thích truong_bat_buoc."""
    # CCCD: nếu người gọi truyền riêng truong_bat_buoc thì dùng đúng giá trị đó
    if loai == "cccd" and isinstance(cau_hinh, dict) and "truong_bat_buoc" in cau_hinh:
        # Đọc danh sách truyền riêng
        gia_tri = cau_hinh.get("truong_bat_buoc")
        # Chỉ nhận list/tuple
        if isinstance(gia_tri, (list, tuple)):
            # Trả bản sao danh sách
            return list(gia_tri)
    # Đọc bảng trường bắt buộc theo loại từ cấu hình
    bang = _lay_gia_tri_cau_hinh(cau_hinh, "truong_bat_buoc_theo_loai")
    # Có mục đúng loại thì dùng mục đó
    if isinstance(bang, dict) and isinstance(bang.get(loai), (list, tuple)):
        # Trả bản sao danh sách của loại này
        return list(bang[loai])
    # Cấu hình cũ không có bảng theo loại thì dùng danh sách chung
    return list(_lay_gia_tri_cau_hinh(cau_hinh, "truong_bat_buoc"))


# Ghi log lỗi bất ngờ ngắn gọn: chỉ loại lỗi, không ghi tên file hay dữ liệu CCCD (G11.01)
def _ghi_log_loi(ten_file: str, loi: Exception) -> None:
    """Ghi cảnh báo vào logger chung; bỏ qua ten_file để log không lưu tên file người dùng."""
    # Bọc try/except để lỗi logger không làm sập pipeline
    try:
        # Chỉ ghi loại ngoại lệ (không ghi tên file gốc/tạm hay nội dung CCCD)
        cau_hinh_logger().warning(
            "Lỗi bất ngờ khi xử lý ảnh: %s", type(loi).__name__
        )
    # Bỏ qua mọi lỗi khi ghi log
    except Exception:
        # Không làm gì thêm
        pass


# Kiểm tra một giá trị trường có thực sự có dữ liệu hay không
def _co_gia_tri(gia_tri) -> bool:
    """Trả True nếu giá trị khác None và không rỗng/toàn khoảng trắng."""
    # None là chưa có dữ liệu
    if gia_tri is None:
        # Không có giá trị
        return False
    # Chuỗi được kiểm tra sau khi bỏ khoảng trắng
    if isinstance(gia_tri, str):
        # Chuỗi rỗng hoặc toàn khoảng trắng coi như thiếu
        return bool(gia_tri.strip())
    # Kiểu khác (số, ...) coi như có giá trị để bước kiểm tra bắt lỗi định dạng
    return True


# Kiểm tra bản ghi có ít nhất một trường dữ liệu (CCCD/hộ chiếu/GPLX) hay không
def _co_truong_cccd(ban_ghi: BanGhi) -> bool:
    """Trả True nếu bản ghi có ít nhất một trường dữ liệu khác rỗng."""
    # Duyệt lần lượt mọi trường dữ liệu của các loại giấy tờ
    for ten_truong in TRUONG_DU_LIEU_MO_RONG:
        # Nếu một trường có dữ liệu thì dừng ngay
        if _co_gia_tri(getattr(ban_ghi, ten_truong, None)):
            # Có ít nhất một trường đọc được
            return True
    # Không trường nào có dữ liệu
    return False


# Kiểm tra bản ghi CCCD có ít nhất một trường đặc trưng của CCCD hay không
def _co_du_lieu_cccd_dac_trung(ban_ghi: BanGhi) -> bool:
    """Trả True nếu bản ghi có ít nhất một trường chỉ CCCD mới có."""
    # Duyệt các trường đặc trưng của CCCD
    for ten_truong in TRUONG_CCCD_DAC_TRUNG:
        # Có dữ liệu ở trường đặc trưng thì ưu tiên đường CCCD
        if _co_gia_tri(getattr(ban_ghi, ten_truong, None)):
            # Xác nhận đây là dữ liệu CCCD
            return True
    # Không có trường đặc trưng nào
    return False


# Đọc độ tin cậy của một dòng OCR đã sắp xếp; thiếu/sai trả None
def _diem_dong_ocr(dong):
    """Trả độ tin cậy dạng float hữu hạn của dòng OCR; không hợp lệ trả None."""
    # Chỉ đọc được từ dict
    if not isinstance(dong, dict):
        # Không có độ tin cậy
        return None
    # Lấy giá trị độ tin cậy
    gia_tri = dong.get("do_tin_cay")
    # Chỉ nhận số thực/int hợp lệ (không nhận bool)
    if not isinstance(gia_tri, (int, float)) or isinstance(gia_tri, bool):
        # Thiếu hoặc sai kiểu
        return None
    # Loại NaN/inf
    if not math.isfinite(float(gia_tri)):
        # Giá trị không hữu hạn coi như thiếu
        return None
    # Trả về float hợp lệ
    return float(gia_tri)


# Chuẩn hóa một dòng OCR thành ứng viên MRZ: bỏ khoảng trắng, đổi chữ hoa
def _chuan_hoa_dong_mrz(chuoi) -> str:
    """Trả chuỗi bỏ mọi khoảng trắng và đổi chữ hoa; không phải chuỗi trả rỗng."""
    # Chỉ xử lý chuỗi
    if not isinstance(chuoi, str):
        # Không phải chuỗi thì không phải dòng MRZ
        return ""
    # Chuẩn hóa NFC, bỏ mọi khoảng trắng rồi đổi chữ hoa
    return "".join(unicodedata.normalize("NFC", chuoi).split()).upper()


# Trích các cụm ký tự MRZ liên tục khỏi một dòng đã chuẩn hóa
def _cac_doan_ky_tu_mrz(chuoi: str) -> list:
    """Trả các cụm chỉ gồm ký tự MRZ (A-Z, 0-9, '<') theo thứ tự xuất hiện."""
    # Ký tự ngoài bảng MRZ (dấu câu, chữ có dấu...) đóng vai trò dấu ngăn
    return re.findall(r"[A-Z0-9<]+", chuoi)


# Kiểm tra một chuỗi 44 ký tự có dạng dòng 1 MRZ TD3 hay không
def _la_dong_1_mrz(chuoi) -> bool:
    """Trả True nếu chuỗi dài 44, chỉ gồm ký tự MRZ, bắt đầu bằng P và có '<'."""
    # Phải là chuỗi đúng 44 ký tự
    if not isinstance(chuoi, str) or len(chuoi) != DO_DAI_DONG_MRZ:
        # Sai độ dài hoặc sai kiểu
        return False
    # Dòng 1 của hộ chiếu TD3 phải bắt đầu bằng 'P'
    if chuoi[0] != "P":
        # Không phải hộ chiếu
        return False
    # Mọi ký tự phải thuộc bảng MRZ
    if any(ky_tu not in KY_TU_MRZ for ky_tu in chuoi):
        # Có ký tự lạ
        return False
    # Vùng họ tên phía sau vị trí 5 của dòng 1 luôn có ít nhất một ký tự '<'
    return "<" in chuoi[5:]


# Kiểm tra một chuỗi 44 ký tự có khớp cấu trúc dòng 2 MRZ TD3 hay không
def _la_dong_2_mrz(chuoi) -> bool:
    """Trả True nếu chuỗi đúng 44 ký tự và khớp các vị trí số/ngày/giới tính TD3."""
    # Phải là chuỗi đúng 44 ký tự
    if not isinstance(chuoi, str) or len(chuoi) != DO_DAI_DONG_MRZ:
        # Sai độ dài hoặc sai kiểu
        return False
    # Mọi ký tự phải thuộc bảng MRZ
    if any(ky_tu not in KY_TU_MRZ for ky_tu in chuoi):
        # Có ký tự lạ
        return False
    # Ngày sinh (13-18) và ngày hết hạn (21-26) bắt buộc là chữ số
    vi_tri_ngay = (13, 14, 15, 16, 17, 18, 21, 22, 23, 24, 25, 26)
    if any(chuoi[vi_tri] not in "0123456789" for vi_tri in vi_tri_ngay):
        # Ngày không đúng dạng số
        return False
    # Bốn chữ số kiểm tra (vị trí 10, 20, 28, 44) phải là số, cho phép lệch tối đa 1
    vi_tri_kiem_tra = (9, 19, 27, 43)
    so_chu_so_kiem_tra = sum(
        1 for vi_tri in vi_tri_kiem_tra if chuoi[vi_tri] in "0123456789"
    )
    if so_chu_so_kiem_tra < 3:
        # Quá nhiều vị trí kiểm tra không phải chữ số
        return False
    # Vị trí giới tính (21) chỉ nhận M/F/X hoặc '<'
    return chuoi[20] in "MFX<"


# Lấy độ tin cậy nhỏ nhất của các dòng OCR đã đóng góp vào một đoạn MRZ
def _diem_doan_mrz(nguon_ky_tu, bat_dau: int, ket_thuc: int):
    """Trả độ tin cậy của đoạn [bat_dau, ket_thuc); thiếu ở dòng nào trả None."""
    # Gom độ tin cậy theo từng dòng nguồn để không tính trùng một dòng
    diem_theo_dong = {}
    # Duyệt từng ký tự trong đoạn để biết nó đến từ dòng OCR nào
    for vi_tri in range(bat_dau, ket_thuc):
        # Lấy chỉ số dòng và độ tin cậy đã lưu
        chi_so_dong, diem = nguon_ky_tu[vi_tri]
        # Ghi đè cùng giá trị cho cùng một dòng
        diem_theo_dong[chi_so_dong] = diem
    # Có dòng thiếu độ tin cậy thì cả đoạn coi như không có độ tin cậy
    if any(diem is None for diem in diem_theo_dong.values()):
        # Không xác định được độ tin cậy
        return None
    # Trả giá trị nhỏ nhất (thận trọng)
    return min(diem_theo_dong.values())


# Dò cặp dòng MRZ TD3 trong các dòng OCR, chịu được dòng bị tách/gộp
def _doc_mrz_tu_dong(cac_dong):
    """Dò cặp dòng MRZ 44 ký tự (dòng 1 bắt đầu bằng P) rồi gọi doc_mrz.

    Thử đường cũ trên các dòng đã đúng 44 ký tự trước, sau đó mới ghép luồng
    ký tự để chịu được dòng OCR bị tách mảnh hoặc bị gộp chung một dòng.
    """
    # Chỉ duyệt khi đầu vào là list/tuple
    if not isinstance(cac_dong, (list, tuple)):
        # Không có dòng nào để dò
        return None
    # --- Lượt 1: giữ nguyên cách cũ cho các dòng đã chuẩn 44 ký tự ---
    # Danh sách ứng viên dạng (chuỗi chuẩn hóa, độ tin cậy của dòng)
    ung_vien = []
    # Duyệt từng dòng OCR
    for dong in cac_dong:
        # Chỉ xét dòng là dict
        if not isinstance(dong, dict):
            # Sang dòng kế tiếp
            continue
        # Chuẩn hóa nội dung dòng thành dạng MRZ (bỏ khoảng trắng, chữ hoa)
        chu = _chuan_hoa_dong_mrz(dong.get("text"))
        # Chỉ nhận dòng dài đúng 44 ký tự và toàn ký tự MRZ hợp lệ
        if len(chu) == DO_DAI_DONG_MRZ and all(
            ky_tu in KY_TU_MRZ for ky_tu in chu
        ):
            # Lưu ứng viên kèm độ tin cậy của dòng
            ung_vien.append((chu, _diem_dong_ocr(dong)))
    # Duyệt các cặp ứng viên liền kề như bản cũ
    for chi_so in range(len(ung_vien) - 1):
        # Dòng đầu của cặp
        dong_1, diem_1 = ung_vien[chi_so]
        # Dòng 1 của hộ chiếu TD3 phải bắt đầu bằng 'P'
        if not dong_1.startswith("P"):
            # Không phải dòng đầu hộ chiếu, thử cặp kế tiếp
            continue
        # Dòng thứ hai của cặp
        dong_2, diem_2 = ung_vien[chi_so + 1]
        # Bọc lỗi bất ngờ để quay về đường OCR CCCD/GPLX
        try:
            # Gọi hàm thuần đọc MRZ hộ chiếu
            ket_qua = doc_mrz([dong_1, dong_2])
        # Lỗi bất ngờ khi đọc MRZ -> coi như không nhận diện hộ chiếu
        except Exception:
            # Thử cặp ứng viên kế tiếp
            continue
        # Chỉ nhận kết quả là dict như hành vi cũ
        if isinstance(ket_qua, dict):
            # Trả kết quả MRZ kèm độ tin cậy hai dòng
            return ket_qua, diem_1, diem_2
    # --- Lượt 2: ghép luồng ký tự để chịu dòng bị tách mảnh/gộp chung ---
    # Danh sách các mảnh ký tự MRZ theo đúng thứ tự đọc
    cac_manh = []
    # Với mỗi ký tự trong chuỗi gộp, lưu (chỉ số dòng nguồn, độ tin cậy)
    nguon_ky_tu = []
    # Duyệt từng dòng OCR theo thứ tự đã sắp xếp
    for chi_so_dong, dong in enumerate(cac_dong):
        # Chỉ xét dòng là dict
        if not isinstance(dong, dict):
            # Sang dòng kế tiếp
            continue
        # Chuẩn hóa nội dung dòng thành dạng MRZ (bỏ khoảng trắng, chữ hoa)
        chu = _chuan_hoa_dong_mrz(dong.get("text"))
        # Dòng rỗng thì bỏ qua
        if not chu:
            # Sang dòng kế tiếp
            continue
        # Độ tin cậy của dòng nguồn
        diem = _diem_dong_ocr(dong)
        # Tách các cụm ký tự MRZ, bỏ ký tự ngoài bảng MRZ
        for manh in _cac_doan_ky_tu_mrz(chu):
            # Lưu mảnh để ghép lại thành chuỗi liên tục
            cac_manh.append(manh)
            # Mỗi ký tự của mảnh đều thuộc dòng hiện tại
            nguon_ky_tu.extend([(chi_so_dong, diem)] * len(manh))
    # Không có ký tự MRZ nào thì không thể có hộ chiếu
    if not cac_manh:
        # Không tìm thấy MRZ
        return None
    # Ghép mọi mảnh theo thứ tự đọc: dòng bị tách sẽ liền lại, dòng bị gộp vẫn tách được
    chuoi = "".join(cac_manh)
    # Độ dài một dòng MRZ TD3
    do_dai = DO_DAI_DONG_MRZ
    # Danh sách ứng viên dòng 2 kèm vị trí bắt đầu trong chuỗi gộp
    cac_dong_2 = []
    # Duyệt mọi cửa sổ 44 ký tự có thể là dòng 2
    for bat_dau in range(0, len(chuoi) - do_dai + 1):
        # Lấy cửa sổ 44 ký tự
        ung_vien_2 = chuoi[bat_dau : bat_dau + do_dai]
        # Chỉ giữ cửa sổ khớp cấu trúc dòng 2 TD3
        if _la_dong_2_mrz(ung_vien_2):
            # Lưu vị trí và nội dung ứng viên dòng 2
            cac_dong_2.append((bat_dau, ung_vien_2))
    # Không có ứng viên dòng 2 thì dừng
    if not cac_dong_2:
        # Không tìm thấy cặp MRZ
        return None
    # Duyệt mọi vị trí có thể là đầu dòng 1
    for bat_dau_1 in range(0, len(chuoi) - do_dai + 1):
        # Dòng 1 TD3 phải bắt đầu bằng 'P'
        if chuoi[bat_dau_1] != "P":
            # Sang vị trí kế tiếp
            continue
        # Lấy cửa sổ 44 ký tự bắt đầu tại vị trí đang xét
        ung_vien_1 = chuoi[bat_dau_1 : bat_dau_1 + do_dai]
        # Kiểm tra cấu trúc dòng 1
        if not _la_dong_1_mrz(ung_vien_1):
            # Không phải dòng 1 hợp lệ
            continue
        # Vị trí kết thúc dòng 1 trong chuỗi gộp
        ket_thuc_1 = bat_dau_1 + do_dai
        # Tìm dòng 2 nằm sau dòng 1, gần nhất trước
        for bat_dau_2, ung_vien_2 in cac_dong_2:
            # Dòng 2 phải bắt đầu sau khi dòng 1 kết thúc
            if bat_dau_2 < ket_thuc_1:
                # Ứng viên này nằm trước hoặc chồng lên dòng 1
                continue
            # Không ghép nếu hai dòng cách nhau quá xa (tránh ghép nhầm văn bản khác)
            if bat_dau_2 - ket_thuc_1 > 2 * do_dai:
                # Các ứng viên sau còn xa hơn nên dừng
                break
            # Bọc lỗi bất ngờ để quay về đường OCR CCCD/GPLX
            try:
                # Gọi hàm thuần đọc MRZ hộ chiếu
                ket_qua = doc_mrz([ung_vien_1, ung_vien_2])
            # Lỗi bất ngờ khi đọc MRZ -> coi như không nhận diện hộ chiếu
            except Exception:
                # Thử cặp ứng viên kế tiếp
                continue
            # Chỉ nhận kết quả là dict có số hộ chiếu và họ tên
            if (
                isinstance(ket_qua, dict)
                and ket_qua.get("so_ho_chieu") is not None
                and ket_qua.get("ho_ten") is not None
            ):
                # Độ tin cậy của dòng 1 lấy theo các dòng OCR đã tạo ra nó
                diem_1 = _diem_doan_mrz(nguon_ky_tu, bat_dau_1, ket_thuc_1)
                # Độ tin cậy của dòng 2 lấy theo các dòng OCR đã tạo ra nó
                diem_2 = _diem_doan_mrz(
                    nguon_ky_tu, bat_dau_2, bat_dau_2 + do_dai
                )
                # Trả kết quả MRZ kèm độ tin cậy hai dòng
                return ket_qua, diem_1, diem_2
    # Không tìm thấy cặp MRZ hộ chiếu
    return None


# Tạo BanGhi hộ chiếu (nguồn OCR) từ kết quả doc_mrz, kèm cảnh báo dạng lý do L05
def _tao_ban_ghi_tu_mrz(ket_qua_mrz: dict, ten_file: str, diem_1, diem_2) -> BanGhi:
    """Dựng BanGhi loai_giay_to='ho_chieu' từ kết quả doc_mrz; không tự lên chac_chan."""
    # Độ tin cậy chung chỉ có khi cả hai dòng đều có số hợp lệ
    if diem_1 is not None and diem_2 is not None:
        # Lấy giá trị nhỏ nhất (thận trọng)
        do_tin_cay = float(min(diem_1, diem_2))
    # Thiếu một trong hai dòng thì coi như không có độ tin cậy chung
    else:
        # Không có độ tin cậy
        do_tin_cay = None
    # Độ tin cậy theo trường cho các trường bắt buộc của hộ chiếu
    do_tin_cay_truong = {}
    # Chỉ gán khi có độ tin cậy chung hợp lệ
    if do_tin_cay is not None:
        # Gán cùng độ tin cậy cho các trường đọc từ MRZ
        for ten_truong in ("so_ho_chieu", "ho_ten", "ngay_sinh", "ngay_het_han"):
            # Độ tin cậy của trường lấy theo hai dòng MRZ
            do_tin_cay_truong[ten_truong] = do_tin_cay
    # Tạo bản ghi hộ chiếu; dùng chung ho_ten/ngay_sinh/gioi_tinh/ngay_het_han
    ban_ghi = BanGhi(
        ten_file=ten_file,
        loai_giay_to="ho_chieu",
        so_ho_chieu=ket_qua_mrz.get("so_ho_chieu"),
        ho_ten=ket_qua_mrz.get("ho_ten"),
        ngay_sinh=ket_qua_mrz.get("ngay_sinh"),
        gioi_tinh=ket_qua_mrz.get("gioi_tinh"),
        ngay_het_han=ket_qua_mrz.get("ngay_het_han"),
        quoc_tich=ket_qua_mrz.get("quoc_tich"),
        nuoc_cap=ket_qua_mrz.get("nuoc_cap"),
        so_ca_nhan=ket_qua_mrz.get("so_ca_nhan"),
        nguon="ocr",
        do_tin_cay=do_tin_cay,
        do_tin_cay_truong=do_tin_cay_truong or None,
    )
    # Gom cảnh báo MRZ thành lý do L05 (mã mềm hiện có, không thêm mã mới)
    cac_canh_bao = ket_qua_mrz.get("canh_bao")
    # Chỉ duyệt khi là list/tuple
    if isinstance(cac_canh_bao, (list, tuple)):
        # Duyệt từng câu cảnh báo
        for cau in cac_canh_bao:
            # Chỉ nhận chuỗi có nội dung
            if isinstance(cau, str) and cau.strip():
                # Gắn lý do L05 chung cho bản ghi hộ chiếu
                ban_ghi.ly_do.append(tao_ly_do("L05", None, cau.strip()))
    # Trả bản ghi hộ chiếu
    return ban_ghi


# Bỏ dấu tiếng Việt, đổi chữ thường để tìm dấu hiệu GPLX trong văn bản OCR
def _bo_dau_chu_thuong(chuoi) -> str:
    """Trả chuỗi không dấu, chữ thường; không phải chuỗi trả rỗng."""
    # Chỉ xử lý chuỗi
    if not isinstance(chuoi, str):
        # Không phải chuỗi
        return ""
    # Đổi Đ/đ sang D/d trước khi tách dấu
    chuoi_thap = chuoi.replace("Đ", "D").replace("đ", "d")
    # Tách dấu tổ hợp Unicode
    da_tach = unicodedata.normalize("NFD", chuoi_thap)
    # Giữ ký tự không phải dấu tổ hợp rồi đổi chữ thường
    return "".join(
        ky_tu for ky_tu in da_tach if unicodedata.category(ky_tu) != "Mn"
    ).lower()


# Kiểm tra các dòng OCR có dấu hiệu đặc trưng của giấy phép lái xe hay không
def _co_dau_hieu_gplx(cac_dong) -> bool:
    """Trả True nếu văn bản OCR có từ khóa/nhãn hạng đặc trưng của GPLX."""
    # Chỉ duyệt khi đầu vào là list/tuple
    if not isinstance(cac_dong, (list, tuple)):
        # Không có dòng nào
        return False
    # Ghép văn bản đã bỏ dấu, chữ thường của mọi dòng hợp lệ
    cac_phan = []
    # Duyệt từng dòng OCR
    for dong in cac_dong:
        # Chỉ xét dòng là dict
        if isinstance(dong, dict):
            # Thêm nội dung đã bỏ dấu
            cac_phan.append(_bo_dau_chu_thuong(dong.get("text")))
    # Ghép thành một văn bản để tìm dấu hiệu
    van_ban = " ".join(cac_phan)
    # Có từ khóa đặc trưng thì nhận là GPLX
    for tu_khoa in TU_KHOA_GPLX:
        # Kiểm tra từ khóa có trong văn bản
        if tu_khoa in van_ban:
            # Tìm thấy dấu hiệu GPLX
            return True
    # Nhãn hạng có dấu hai chấm là tín hiệu mạnh thường gặp trên GPLX
    return re.search(r"\b(?:hang|class|category)\s*[:.]", van_ban) is not None


# Tạo BanGhi GPLX (nguồn OCR) từ kết quả tach_truong_gplx, giữ cảnh báo dạng L05
def _tach_ban_ghi_gplx(cac_dong, ten_file: str, cau_hinh: Optional[dict]) -> Optional[BanGhi]:
    """Dựng BanGhi loai_giay_to='gplx' từ tach_truong_gplx; lỗi trả None."""
    # Đầu vào phải là list/tuple để chỉ số cảnh báo và trường chưa chắc khớp 1:1
    if not isinstance(cac_dong, (list, tuple)):
        # Không dựng được bản ghi
        return None
    # Gọi hàm thuần tách 5 trường GPLX
    ket_qua = tach_truong_gplx(cac_dong, cau_hinh)
    # Kết quả phải là dict
    if not isinstance(ket_qua, dict):
        # Không dựng được bản ghi
        return None
    # Độ tin cậy theo trường được chấp nhận
    do_tin_cay_truong = ket_qua.get("do_tin_cay_truong")
    # Chỉ giữ khi là dict
    if not isinstance(do_tin_cay_truong, dict):
        # Không có độ tin cậy theo trường
        do_tin_cay_truong = {}
    # Sao chép để không dùng chung tham chiếu
    do_tin_cay_truong = dict(do_tin_cay_truong)
    # Gom các độ tin cậy hợp lệ để tính độ tin cậy chung
    cac_diem = [
        float(diem)
        for diem in do_tin_cay_truong.values()
        if isinstance(diem, (int, float))
        and not isinstance(diem, bool)
        and math.isfinite(float(diem))
    ]
    # Độ tin cậy chung là giá trị nhỏ nhất nếu có
    do_tin_cay = min(cac_diem) if cac_diem else None
    # Tạo bản ghi GPLX; dùng chung ho_ten/ngay_sinh/ngay_het_han
    ban_ghi = BanGhi(
        ten_file=ten_file,
        loai_giay_to="gplx",
        so_giay_phep=ket_qua.get("so_giay_phep"),
        ho_ten=ket_qua.get("ho_ten"),
        ngay_sinh=ket_qua.get("ngay_sinh"),
        hang=ket_qua.get("hang"),
        ngay_het_han=ket_qua.get("ngay_het_han"),
        nguon="ocr",
        do_tin_cay=do_tin_cay,
        do_tin_cay_truong=do_tin_cay_truong or None,
    )
    # Danh sách trường chưa chắc
    ds_truong = ket_qua.get("truong_chua_chac")
    # Chỉ dùng khi là list/tuple
    if not isinstance(ds_truong, (list, tuple)):
        # Không có trường chưa chắc
        ds_truong = []
    # Danh sách cảnh báo
    ds_canh_bao = ket_qua.get("canh_bao")
    # Chỉ dùng khi là list/tuple
    if not isinstance(ds_canh_bao, (list, tuple)):
        # Không có cảnh báo
        ds_canh_bao = []
    # Ghép từng cảnh báo với trường tương ứng thành lý do L05 (mã mềm hiện có)
    for chi_so, cau in enumerate(ds_canh_bao):
        # Bỏ qua cảnh báo rỗng/sai kiểu
        if not isinstance(cau, str) or not cau.strip():
            # Sang cảnh báo kế tiếp
            continue
        # Lấy tên trường cùng vị trí nếu có
        truong = ds_truong[chi_so] if chi_so < len(ds_truong) else None
        # Chỉ nhận tên trường là chuỗi
        if not isinstance(truong, str) or not truong.strip():
            # Không rõ trường thì để None
            truong = None
        # Gắn lý do L05 với câu cảnh báo gốc
        ban_ghi.ly_do.append(tao_ly_do("L05", truong, cau.strip()))
    # Trường chưa chắc nào chưa có cảnh báo đi kèm thì thêm câu chung
    for chi_so in range(len(ds_canh_bao), len(ds_truong)):
        # Lấy tên trường
        truong = ds_truong[chi_so]
        # Chỉ nhận tên trường là chuỗi có nội dung
        if isinstance(truong, str) and truong.strip():
            # Gắn lý do L05 chung cho trường chưa chắc
            ban_ghi.ly_do.append(
                tao_ly_do("L05", truong.strip(), f"Dòng '{truong.strip()}' đọc chưa chắc chắn")
            )
    # Trả bản ghi GPLX
    return ban_ghi


# Tách một bản ghi từ các dòng OCR: ưu tiên MRZ hộ chiếu, rồi GPLX có dấu hiệu, rồi CCCD
def _tach_ban_ghi_tu_dong(cac_dong, ten_file: str, cau_hinh: Optional[dict]) -> Optional[BanGhi]:
    """Trả BanGhi đã nhận loại giấy tờ (CCCD/hộ chiếu/GPLX) hoặc None nếu lỗi."""
    # --- 1) Ưu tiên hộ chiếu nếu có cặp dòng MRZ TD3 ---
    ket_qua_mrz = _doc_mrz_tu_dong(cac_dong)
    # Tìm thấy MRZ thì dựng bản ghi hộ chiếu luôn
    if ket_qua_mrz is not None:
        # Tách kết quả MRZ và độ tin cậy hai dòng
        du_lieu_mrz, diem_1, diem_2 = ket_qua_mrz
        # Trả bản ghi hộ chiếu
        return _tao_ban_ghi_tu_mrz(du_lieu_mrz, ten_file, diem_1, diem_2)
    # --- 2) GPLX có dấu hiệu đặc trưng thì ưu tiên trước CCCD ---
    # Số GPLX 12 chữ số và nhãn so/no dễ bị bộ tách CCCD nhận nhầm nên phải xét trước
    co_dau_hieu_gplx = _co_dau_hieu_gplx(cac_dong)
    # Chỉ gọi bộ tách GPLX khi thật sự có dấu hiệu đặc trưng
    if co_dau_hieu_gplx:
        # Dựng bản ghi GPLX từ bộ tách GPLX
        ban_ghi_gplx = _tach_ban_ghi_gplx(cac_dong, ten_file, cau_hinh)
        # Dựng được thì dùng bản ghi GPLX
        if isinstance(ban_ghi_gplx, BanGhi):
            # Trả bản ghi GPLX
            return ban_ghi_gplx
    # --- 3) Tách theo bộ nhãn CCCD như trước ---
    ban_ghi_cccd = tach_truong_tu_ocr(cac_dong, ten_file)
    # Lỗi tách CCCD thì trả nguyên để nơi gọi xử lý như cũ
    if not isinstance(ban_ghi_cccd, BanGhi):
        # Trả None/giá trị lỗi
        return ban_ghi_cccd
    # Có dữ liệu đặc trưng CCCD thì giữ đường CCCD
    if _co_du_lieu_cccd_dac_trung(ban_ghi_cccd):
        # Trả bản ghi CCCD
        return ban_ghi_cccd
    # Không có dữ liệu CCCD đặc trưng nhưng có dấu hiệu GPLX thì thử GPLX lần cuối
    if co_dau_hieu_gplx:
        # Dựng bản ghi GPLX từ bộ tách GPLX
        ban_ghi_gplx = _tach_ban_ghi_gplx(cac_dong, ten_file, cau_hinh)
        # Dựng được thì dùng bản ghi GPLX
        if isinstance(ban_ghi_gplx, BanGhi):
            # Trả bản ghi GPLX
            return ban_ghi_gplx
    # Mặc định trả bản ghi CCCD đã tách
    return ban_ghi_cccd

# Chuẩn hóa chuỗi thường: NFC, bỏ khoảng trắng đầu cuối, gộp khoảng trắng giữa
def _chuan_hoa_chuoi(chuoi):
    """Trả chuỗi đã chuẩn hóa NFC/khoảng trắng; rỗng thành None; kiểu khác giữ nguyên."""
    # Chỉ xử lý chuỗi; số/None giữ nguyên để bước kiểm tra bắt lỗi kiểu
    if not isinstance(chuoi, str):
        # Trả nguyên giá trị không phải chuỗi
        return chuoi
    # Chuẩn hóa Unicode NFC rồi tách/gộp lại bằng đúng một dấu cách
    da_gom = " ".join(unicodedata.normalize("NFC", chuoi).split())
    # Chuỗi rỗng hoặc toàn khoảng trắng coi như thiếu dữ liệu
    return da_gom if da_gom else None


# Đổi ngày dạng ddmmyyyy, dd-mm-yyyy, dd.mm.yyyy hoặc dd/mm/yyyy về dd/mm/yyyy
def _doi_dinh_dang_ngay(chuoi: str) -> str:
    """Đổi định dạng ngày nếu nhận dạng được; không đổi được thì giữ nguyên chuỗi."""
    # Thử mẫu ngày có dấu phân cách (/ - .) trước
    khop = MAU_NGAY_CO_DAU.match(chuoi)
    # Không khớp thì thử mẫu ngày 8 chữ số liền nhau
    if khop is None:
        # Thử mẫu ddmmyyyy
        khop = MAU_NGAY_8_SO.match(chuoi)
    # Không nhận dạng được thì giữ nguyên để L07 phát hiện lỗi định dạng
    if khop is None:
        # Trả nguyên chuỗi gốc
        return chuoi
    # Ghép lại thành dd/mm/yyyy (chỉ đổi hình thức, không kiểm lịch ở đây)
    return f"{khop.group(1)}/{khop.group(2)}/{khop.group(3)}"


# Chuẩn hóa bản ghi theo đúng docs/CLASSIFICATION_RULES.md mục 7
def _chuan_hoa_ban_ghi(ban_ghi: BanGhi) -> BanGhi:
    """Chuẩn hóa số CCCD, ngày, giới tính, họ tên và chuỗi trước khi kiểm tra."""
    # Nếu không phải BanGhi thì trả nguyên để không làm sập
    if not isinstance(ban_ghi, BanGhi):
        # Không có gì để chuẩn hóa
        return ban_ghi
    # --- số CCCD: chỉ bỏ khoảng trắng và dấu chấm, giữ ký tự khác cho L06 ---
    so_cccd = getattr(ban_ghi, "so_cccd", None)
    # Chỉ xử lý khi số CCCD là chuỗi
    if isinstance(so_cccd, str):
        # Chuẩn hóa NFC rồi bỏ mọi khoảng trắng
        so_sach = "".join(unicodedata.normalize("NFC", so_cccd).split())
        # Bỏ dấu chấm (dấu phân cách hay gặp khi đọc OCR)
        so_sach = so_sach.replace(".", "")
        # Rỗng thì để None để L01 phát hiện thiếu trường
        ban_ghi.so_cccd = so_sach if so_sach else None
    # --- ngày sinh, ngày cấp, ngày hết hạn: đổi về dd/mm/yyyy nếu được ---
    for ten_truong in ("ngay_sinh", "ngay_cap", "ngay_het_han"):
        # Lấy giá trị ngày hiện tại
        gia_tri = getattr(ban_ghi, ten_truong, None)
        # Chỉ xử lý khi giá trị là chuỗi
        if isinstance(gia_tri, str):
            # Chuẩn hóa khoảng trắng/NFC trước
            gia_tri_sach = _chuan_hoa_chuoi(gia_tri)
            # Chuỗi rỗng coi như thiếu dữ liệu
            if gia_tri_sach is None:
                # Gán None cho trường ngày
                setattr(ban_ghi, ten_truong, None)
            # Có nội dung thì đổi định dạng nếu nhận dạng được
            else:
                # Đổi sang dd/mm/yyyy hoặc giữ nguyên chuỗi gốc
                setattr(ban_ghi, ten_truong, _doi_dinh_dang_ngay(gia_tri_sach))
    # --- giới tính: đưa về Nam/Nữ, không nhận ra thì None ---
    gioi_tinh_goc = getattr(ban_ghi, "gioi_tinh", None)
    # Hộ chiếu MRZ có thể ghi giới tính X -> "Khác", giữ nguyên giá trị này
    if (
        getattr(ban_ghi, "loai_giay_to", None) == "ho_chieu"
        and isinstance(gioi_tinh_goc, str)
        and gioi_tinh_goc.strip() == "Khác"
    ):
        # Giữ giới tính Khác của hộ chiếu
        ban_ghi.gioi_tinh = "Khác"
    # Các trường hợp khác chuẩn hóa bình thường
    else:
        # Đưa giới tính về Nam/Nữ, không nhận ra thì None
        gioi_tinh, _ly_do_gioi_tinh = chuan_hoa_gioi_tinh(gioi_tinh_goc)
        # Gán giới tính đã chuẩn hóa
        ban_ghi.gioi_tinh = gioi_tinh
    # --- họ tên: viết hoa đầu mỗi từ, giữ dấu tiếng Việt ---
    ho_ten, _ly_do_ho_ten = chuan_hoa_ho_ten(getattr(ban_ghi, "ho_ten", None))
    # Gán họ tên đã chuẩn hóa
    ban_ghi.ho_ten = ho_ten
    # --- các trường chữ khác: chỉ chuẩn hóa NFC/khoảng trắng ---
    for ten_truong in (
        "que_quan",
        "noi_thuong_tru",
        "so_ho_chieu",
        "quoc_tich",
        "nuoc_cap",
        "so_ca_nhan",
        "so_giay_phep",
        "hang",
    ):
        # Chuẩn hóa chuỗi và gán lại
        setattr(ban_ghi, ten_truong, _chuan_hoa_chuoi(getattr(ban_ghi, ten_truong, None)))
    # Trả lại bản ghi đã chuẩn hóa để gọi tiếp
    return ban_ghi


# Đổi ngày QR dạng ddmmyyyy sang dd/mm/yyyy; sai thì giữ chuỗi gốc cho L07
def _doi_ngay_qr(gia_tri):
    """Đổi ngày từ QR; None/rỗng giữ None, sai định dạng giữ nguyên chuỗi gốc."""
    # Không có giá trị thì trả None
    if gia_tri is None:
        # Không có ngày để đổi
        return None
    # Dùng hàm chuyển ngày có sẵn của qr_reader (chỉ nhận ddmmyyyy hợp lệ)
    ngay, _ly_do = chuyen_ngay(gia_tri)
    # Chuyển không được thì giữ nguyên chuỗi gốc để L07 phát hiện
    if ngay is None:
        # Giữ nguyên giá trị ban đầu
        return gia_tri
    # Trả ngày đã ở dạng dd/mm/yyyy
    return ngay


# Tạo BanGhi nguồn QR từ dict dữ liệu do tach_chuoi_qr trả về
def _tao_ban_ghi_tu_qr(du_lieu_qr: dict, ten_file: str, canh_bao_anh: list) -> BanGhi:
    """Dựng BanGhi nguon='qr' với các trường QR (quê quán và ngày hết hạn để None)."""
    # Tạo bản ghi với dữ liệu QR; ngày sinh/ngày cấp đổi sang dd/mm/yyyy nếu được
    return BanGhi(
        ten_file=ten_file,
        so_cccd=du_lieu_qr.get("so_cccd"),
        ho_ten=du_lieu_qr.get("ho_ten"),
        ngay_sinh=_doi_ngay_qr(du_lieu_qr.get("ngay_sinh")),
        gioi_tinh=du_lieu_qr.get("gioi_tinh"),
        # QR CCCD không chứa quê quán
        que_quan=None,
        noi_thuong_tru=du_lieu_qr.get("noi_thuong_tru"),
        ngay_cap=_doi_ngay_qr(du_lieu_qr.get("ngay_cap")),
        # QR CCCD không chứa ngày hết hạn
        ngay_het_han=None,
        # Dữ liệu chính thức lấy từ QR
        nguon="qr",
        # Nguồn QR không có độ tin cậy
        do_tin_cay=None,
        # Sao chép cảnh báo ảnh đã đánh giá
        canh_bao_anh=list(canh_bao_anh),
    )


# Tạo BanGhi nguồn AI từ dict 8 trường do AI trả về, giữ độ tin cậy OCR
def _tao_ban_ghi_tu_ai(
    du_lieu_ai: dict,
    ten_file: str,
    canh_bao_anh: list,
    ban_ghi_ocr: Optional[BanGhi],
) -> BanGhi:
    """Dựng BanGhi nguon='ai'; do_tin_cay/do_tin_cay_truong lấy theo kết quả OCR."""
    # Lấy độ tin cậy chung của OCR nếu có
    do_tin_cay = getattr(ban_ghi_ocr, "do_tin_cay", None) if isinstance(ban_ghi_ocr, BanGhi) else None
    # Lấy độ tin cậy theo trường của OCR, sao chép để tránh dùng chung tham chiếu
    do_tin_cay_truong = getattr(ban_ghi_ocr, "do_tin_cay_truong", None) if isinstance(ban_ghi_ocr, BanGhi) else None
    # Chỉ giữ dict độ tin cậy theo trường khi đúng kiểu dict
    if isinstance(do_tin_cay_truong, dict):
        # Sao chép dict để an toàn
        do_tin_cay_truong = dict(do_tin_cay_truong)
    # Còn lại coi như không có
    else:
        # Gán None
        do_tin_cay_truong = None
    # Đọc từng trường từ dữ liệu AI (thiếu khóa coi như None)
    du_lieu = du_lieu_ai if isinstance(du_lieu_ai, dict) else {}
    # Tạo bản ghi nguồn AI
    return BanGhi(
        ten_file=ten_file,
        so_cccd=du_lieu.get("so_cccd"),
        ho_ten=du_lieu.get("ho_ten"),
        ngay_sinh=du_lieu.get("ngay_sinh"),
        gioi_tinh=du_lieu.get("gioi_tinh"),
        que_quan=du_lieu.get("que_quan"),
        noi_thuong_tru=du_lieu.get("noi_thuong_tru"),
        ngay_cap=du_lieu.get("ngay_cap"),
        ngay_het_han=du_lieu.get("ngay_het_han"),
        # Đánh dấu dữ liệu do AI chuẩn hóa
        nguon="ai",
        # AI không tự trả độ tin cậy nên dùng lại độ tin cậy OCR
        do_tin_cay=do_tin_cay,
        # Giữ độ tin cậy theo từng trường của OCR
        do_tin_cay_truong=do_tin_cay_truong,
        # Sao chép cảnh báo ảnh
        canh_bao_anh=list(canh_bao_anh),
    )

# Ghép nội dung các dòng OCR đã sắp xếp thành một văn bản cho AI/bước sau
def _ghep_van_ban_ocr(cac_dong) -> str:
    """Nối text các dòng OCR hợp lệ bằng xuống dòng; đầu vào lỗi trả chuỗi rỗng."""
    # Danh sách các đoạn chữ hợp lệ
    cac_doan = []
    # Chỉ duyệt khi đầu vào là list/tuple
    if isinstance(cac_dong, (list, tuple)):
        # Duyệt từng dòng OCR
        for dong in cac_dong:
            # Bỏ qua phần tử không phải dict
            if not isinstance(dong, dict):
                # Sang dòng kế tiếp
                continue
            # Lấy nội dung chữ của dòng
            chu = dong.get("text")
            # Chỉ nhận chuỗi có nội dung sau khi bỏ khoảng trắng
            if isinstance(chu, str) and chu.strip():
                # Thêm nội dung đã bỏ khoảng trắng hai đầu
                cac_doan.append(chu.strip())
    # Nối các dòng bằng ký tự xuống dòng
    return "\n".join(cac_doan)


# Gọi AI chuẩn hóa văn bản OCR an toàn; lỗi thì trả None để quay về OCR
def _thu_chuan_hoa_bang_ai(van_ban_ocr: str, ten_file: str) -> Optional[dict]:
    """Trả dict dữ liệu AI nếu dùng được; lỗi/không có dữ liệu trả None."""
    # Chỉ gọi khi văn bản OCR có nội dung
    if not isinstance(van_ban_ocr, str) or not van_ban_ocr.strip():
        # Không có văn bản để AI chuẩn hóa
        return None
    # Bọc try/except để lỗi bất ngờ của AI không làm sập pipeline
    try:
        # Gọi AI chuẩn hóa; hàm này tự đọc .env và tự bắt lỗi bên trong
        du_lieu_ai, _ly_do_ai = chuan_hoa_bang_ai(van_ban_ocr)
    # Bắt mọi lỗi bất ngờ ngoài dự phòng
    except Exception as loi:
        # Ghi log ngắn, không ghi văn bản OCR hay API key
        _ghi_log_loi(ten_file, loi)
        # Báo không dùng được để quay về OCR
        return None
    # Chỉ nhận kết quả là dict; None nghĩa là AI lỗi, phải quay về OCR
    if not isinstance(du_lieu_ai, dict):
        # Ghi log ngắn, không ghi tên file hay nội dung AI/OCR (G11.01)
        cau_hinh_logger().warning("Không dùng được kết quả AI; quay về OCR")
        # Báo không dùng được kết quả AI
        return None
    # Trả dữ liệu AI đã vượt kiểm tra
    return du_lieu_ai


# Tính điểm xếp hạng kết quả OCR của một thẻ để chọn thẻ tốt nhất (không gộp thẻ)
def _diem_ban_ghi_theo_the(ban_ghi: BanGhi, truong_bat_buoc) -> tuple:
    """Ưu tiên thẻ nhận ra nhiều trường bắt buộc nhất, rồi nhiều trường CCCD, rồi tin cậy."""
    # Đếm số trường bắt buộc có dữ liệu
    so_bat_buoc = sum(
        1
        for ten_truong in truong_bat_buoc
        if _co_gia_tri(getattr(ban_ghi, ten_truong, None))
    )
    # Đếm tổng số trường dữ liệu (CCCD/hộ chiếu/GPLX) để phá hòa
    so_truong_cccd = sum(
        1
        for ten_truong in TRUONG_DU_LIEU_MO_RONG
        if _co_gia_tri(getattr(ban_ghi, ten_truong, None))
    )
    # Cộng độ tin cậy theo trường nếu có để phá hòa tiếp
    tong_tin_cay = 0.0
    do_tin_cay_truong = getattr(ban_ghi, "do_tin_cay_truong", None)
    if isinstance(do_tin_cay_truong, dict):
        # Chỉ cộng các giá trị số thực/số nguyên hợp lệ
        for gia_tri in do_tin_cay_truong.values():
            if isinstance(gia_tri, (int, float)) and not isinstance(gia_tri, bool):
                # Cộng dồn độ tin cậy
                tong_tin_cay += float(gia_tri)
    # Bộ điểm so sánh từ điển được
    return (so_bat_buoc, so_truong_cccd, tong_tin_cay)


# Hướng B: dò từng thẻ rồi OCR từng thẻ, chọn 1 thẻ tốt nhất; lỗi trả None để đường lui
def _xu_ly_ocr_tung_the(
    anh,
    ten_file: str,
    canh_bao_anh,
    cau_hinh: Optional[dict],
):
    """OCR từng thẻ đã dò được; trả bộ 5 phần tử như _xu_ly_ocr hoặc None để dùng ảnh gốc."""
    # Bọc bước dò thẻ để lỗi bất ngờ quay về ảnh gốc
    try:
        # Danh sách tứ giác thẻ hợp lệ (đã lọc diện tích/tỉ lệ cạnh trong card_detector)
        cac_tu_the = phat_hien_cac_the(anh, cau_hinh=cau_hinh)
    # Lỗi bất ngờ khi dò thẻ -> ghi log, dùng đường lui ảnh gốc
    except Exception as loi:
        # Ghi log ngắn gọn
        _ghi_log_loi(ten_file, loi)
        # Báo không dùng được để quay về ảnh gốc
        return None
    # Không dò được thẻ hợp lệ nào -> dùng ảnh gốc như hiện tại
    if not cac_tu_the:
        # Đường lui ảnh gốc
        return None
    # Ngưỡng tin cậy OCR để tạo cảnh báo L05
    nguong = _lay_gia_tri_cau_hinh(cau_hinh, "nguong_tin_cay_ocr")
    # Lưu kết quả tốt nhất: (điểm, BanGhi, ket_qua_ocr, canh_bao_anh, van_ban_ocr)
    tot_nhat = None
    # OCR lần lượt từng thẻ đã dò được
    for tu_the in cac_tu_the:
        # Nắn thẳng thẻ về khung chữ nhật chuẩn
        try:
            # Nắn thẻ theo tỉ lệ chuẩn trong config
            the = nan_thang_the(anh, tu_the)
        # Lỗi bất ngờ khi nắn -> bỏ thẻ này
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Xét thẻ kế tiếp
            continue
        # Nắn thất bại -> bỏ thẻ này
        if the is None:
            # Xét thẻ kế tiếp
            continue
        # Tiền xử lý thẻ cho OCR: đã nắn thẳng nên tắt nắn lại/đánh giá lại
        try:
            # Giữ ảnh thẻ đã xử lý cho OCR
            anh_the, _canh_bao_pp = preprocess(
                the, bat_nan_thang=False, bat_danh_gia=False
            )
        # Lỗi bất ngờ khi tiền xử lý -> bỏ thẻ này
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Xét thẻ kế tiếp
            continue
        # Tiền xử lý thất bại -> bỏ thẻ này
        if anh_the is None:
            # Xét thẻ kế tiếp
            continue
        # Chạy OCR trên thẻ đã tiền xử lý
        try:
            # Gọi OCR; trả list dòng, [] nếu không có chữ, None nếu lỗi
            ket_qua_ocr = ocr_anh(anh_the)
        # Lỗi bất ngờ khi OCR -> bỏ thẻ này
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Xét thẻ kế tiếp
            continue
        # OCR lỗi hoặc không có dòng nào -> bỏ thẻ này
        if not isinstance(ket_qua_ocr, (list, tuple)) or len(ket_qua_ocr) == 0:
            # Xét thẻ kế tiếp
            continue
        # Sắp xếp các đoạn chữ thành dòng
        try:
            # Gom đoạn chữ cùng hàng theo chiều dọc
            cac_dong = sap_xep_dong(ket_qua_ocr)
        # Lỗi bất ngờ khi sắp xếp -> bỏ thẻ này
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Xét thẻ kế tiếp
            continue
        # Sắp xếp phải trả danh sách có dòng
        if not isinstance(cac_dong, (list, tuple)) or len(cac_dong) == 0:
            # Xét thẻ kế tiếp
            continue
        # Ghép văn bản OCR để dùng cho AI nếu bật
        van_ban_ocr = _ghep_van_ban_ocr(cac_dong)
        # Không có chữ dùng được -> bỏ thẻ này
        if not van_ban_ocr.strip():
            # Xét thẻ kế tiếp
            continue
        # Tách trường từ dòng OCR của thẻ (CCCD/hộ chiếu/GPLX)
        try:
            # Nhận loại giấy tờ rồi tách theo nhãn + regex
            ban_ghi = _tach_ban_ghi_tu_dong(cac_dong, ten_file, cau_hinh)
        # Lỗi bất ngờ khi tách trường -> bỏ thẻ này
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Xét thẻ kế tiếp
            continue
        # Kết quả tách phải là BanGhi
        if not isinstance(ban_ghi, BanGhi):
            # Xét thẻ kế tiếp
            continue
        # Lấy trường bắt buộc theo đúng loại giấy tờ của thẻ
        loai_the = chuan_hoa_loai_giay_to(getattr(ban_ghi, "loai_giay_to", None))
        # Danh sách trường bắt buộc của loại giấy tờ này
        truong_bat_buoc_the = _lay_truong_bat_buoc_theo_loai(cau_hinh, loai_the)
        # Tính điểm xếp hạng thẻ này
        diem = _diem_ban_ghi_theo_the(ban_ghi, truong_bat_buoc_the)
        # Giữ lại thẻ có điểm cao hơn (bằng điểm thì giữ thẻ gặp trước)
        if tot_nhat is None or diem > tot_nhat[0]:
            # Lưu bộ kết quả của thẻ tốt nhất hiện tại
            tot_nhat = (diem, ban_ghi, ket_qua_ocr, canh_bao_anh, van_ban_ocr)
    # Không thẻ nào OCR ra dữ liệu dùng được -> quay về ảnh gốc như hiện tại
    if tot_nhat is None:
        # Đường lui ảnh gốc
        return None
    # Lấy lại kết quả của thẻ tốt nhất (chỉ 1 bản ghi, không sinh thêm)
    _diem, ban_ghi_tot_nhat, ket_qua_ocr_tot_nhat, canh_bao_anh_tot, van_ban_tot = tot_nhat
    # Gộp cảnh báo ảnh và cảnh báo OCR của thẻ được chọn
    canh_bao_anh_tot = _gop_canh_bao(canh_bao_anh_tot)
    # Tạo cảnh báo L05 từ các dòng OCR có độ tin cậy thấp
    canh_bao_ocr = _gop_canh_bao(
        lay_canh_bao_ocr(ket_qua_ocr_tot_nhat, nguong=nguong)
    )
    # Đảm bảo nguồn dữ liệu đúng quy ước OCR
    ban_ghi_tot_nhat.nguon = "ocr"
    # Trả về đúng cấu trúc 5 phần tử như đường ảnh gốc
    return ban_ghi_tot_nhat, canh_bao_anh_tot, canh_bao_ocr, van_ban_tot, None


# Chạy nhánh tiền xử lý + OCR + tách trường theo quy tắc (không gồm bước AI)
def _xu_ly_ocr(
    anh,
    ten_file: str,
    canh_bao_anh_goc,
    cau_hinh: Optional[dict],
):
    """Chạy preprocess -> OCR -> tách trường; trả bộ 5 phần tử (xem dưới).

    Trả về: (ban_ghi_ocr, canh_bao_anh_tong, canh_bao_ocr, van_ban_ocr, ma_loi)
    - ma_loi = None: OCR thành công, ban_ghi_ocr là BanGhi (có thể còn thiếu trường).
    - ma_loi = "L02": ảnh hợp lệ nhưng không có dòng chữ dùng được.
    - ma_loi = "L13": tiền xử lý/OCR/tách trường gặp lỗi hệ thống.
    """
    # Gộp cảnh báo ảnh đã có từ bước đánh giá ban đầu
    canh_bao_anh = _gop_canh_bao(canh_bao_anh_goc)
    # Danh sách cảnh báo OCR mặc định rỗng
    canh_bao_ocr: list = []
    # --- Hướng B: thử dò từng thẻ rồi OCR từng thẻ trước ---
    ket_qua_the = _xu_ly_ocr_tung_the(anh, ten_file, canh_bao_anh, cau_hinh)
    # Có kết quả từ thẻ thì dùng luôn (chỉ 1 bản ghi tốt nhất)
    if ket_qua_the is not None:
        # Trả kết quả OCR từ thẻ đã chọn
        return ket_qua_the
    # --- Bước 1: tiền xử lý ảnh ---
    try:
        # Gọi preprocess: trả ảnh mới cho OCR và cảnh báo chất lượng (không sửa ảnh gốc)
        anh_xu_ly, canh_bao_pp = preprocess(anh)
    # Bắt lỗi bất ngờ khi tiền xử lý
    except Exception as loi:
        # Ghi log tên file + loại lỗi
        _ghi_log_loi(ten_file, loi)
        # Báo lỗi hệ thống L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # Gộp cảnh báo ảnh từ preprocess (loại trùng với cảnh báo ban đầu)
    canh_bao_anh = _gop_canh_bao(canh_bao_anh, canh_bao_pp)
    # Ảnh đọc được nhưng tiền xử lý không ra ảnh: coi là lỗi xử lý hệ thống
    if anh_xu_ly is None:
        # Ghi log ngắn gọn, không kèm tên file (G11.01)
        cau_hinh_logger().warning("Tiền xử lý ảnh không thành công")
        # Trả L13 để không nhầm với ảnh không có chữ
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # --- Bước 2: OCR ---
    try:
        # Gọi OCR; trả list dòng, [] nếu ảnh không có chữ, None nếu lỗi hệ thống
        ket_qua_ocr = ocr_anh(anh_xu_ly)
    # Bắt lỗi bất ngờ khi gọi OCR
    except Exception as loi:
        # Ghi log ngắn gọn
        _ghi_log_loi(ten_file, loi)
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # ocr_anh trả None (lỗi khởi tạo/predict) -> L13, không phải L02
    if ket_qua_ocr is None:
        # Ghi log hệ thống OCR lỗi, không kèm tên file (G11.01)
        cau_hinh_logger().warning("OCR lỗi hệ thống khi xử lý ảnh")
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # Kết quả OCR phải là list/tuple
    if not isinstance(ket_qua_ocr, (list, tuple)):
        # Ghi log dữ liệu OCR sai kiểu, không kèm tên file (G11.01)
        cau_hinh_logger().warning("OCR trả kết quả không hợp lệ")
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # OCR hợp lệ nhưng không có dòng chữ nào -> L02
    if len(ket_qua_ocr) == 0:
        # Trả L02
        return None, canh_bao_anh, canh_bao_ocr, "", "L02"
    # Lấy ngưỡng tin cậy OCR theo cấu hình truyền vào (mặc định CAU_HINH)
    nguong = _lay_gia_tri_cau_hinh(cau_hinh, "nguong_tin_cay_ocr")
    # Lọc các dòng có độ tin cậy thấp để chuyển thành lý do L05 sau này
    canh_bao_ocr = _gop_canh_bao(lay_canh_bao_ocr(ket_qua_ocr, nguong=nguong))
    # --- Bước 3: sắp xếp dòng và tách trường theo nhãn/regex ---
    try:
        # Gom các đoạn chữ cùng hàng thành dòng theo chiều dọc
        cac_dong = sap_xep_dong(ket_qua_ocr)
    # Bắt lỗi bất ngờ khi sắp xếp dòng
    except Exception as loi:
        # Ghi log ngắn gọn
        _ghi_log_loi(ten_file, loi)
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # Danh sách dòng sau sắp xếp phải là list/tuple
    if not isinstance(cac_dong, (list, tuple)):
        # Ghi log sai kiểu, không kèm tên file (G11.01)
        cau_hinh_logger().warning("Sắp xếp dòng OCR trả kết quả không hợp lệ")
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # Không còn dòng chữ dùng được sau khi sắp xếp -> L02
    if len(cac_dong) == 0:
        # Trả L02
        return None, canh_bao_anh, canh_bao_ocr, "", "L02"
    # Ghép văn bản OCR để đưa cho AI (nếu bật)
    van_ban_ocr = _ghep_van_ban_ocr(cac_dong)
    # Không có chữ nào dùng được -> L02
    if not van_ban_ocr.strip():
        # Trả L02
        return None, canh_bao_anh, canh_bao_ocr, "", "L02"
    try:
        # Tách trường từ dòng OCR (CCCD/hộ chiếu MRZ/GPLX)
        ban_ghi_ocr = _tach_ban_ghi_tu_dong(cac_dong, ten_file, cau_hinh)
    # Bắt lỗi bất ngờ khi tách trường
    except Exception as loi:
        # Ghi log ngắn gọn
        _ghi_log_loi(ten_file, loi)
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # Hàm tách trả None/sai kiểu là lỗi hệ thống
    if not isinstance(ban_ghi_ocr, BanGhi):
        # Ghi log ngắn gọn, không kèm tên file (G11.01)
        cau_hinh_logger().warning("Không tạo được bản ghi OCR")
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # Đảm bảo nguồn dữ liệu OCR đúng quy ước
    ban_ghi_ocr.nguon = "ocr"
    # Trả bản ghi OCR cùng cảnh báo và văn bản cho bước chọn AI/OCR
    return ban_ghi_ocr, canh_bao_anh, canh_bao_ocr, van_ban_ocr, None

# Xử lý một ảnh đã giải mã sẵn trong bộ nhớ (dùng chung cho ảnh và trang PDF)
def _xu_ly_anh_da_doc(
    anh,
    ten_file: str,
    cau_hinh: Optional[dict] = None,
    dung_ai: bool = False,
) -> BanGhi:
    """Xử lý ảnh BGR đã đọc theo quy trình mục 6; mọi lỗi bất ngờ trả L13."""
    # Bọc toàn bộ phần xử lý để mọi lỗi bất ngờ đều trả L13
    try:
        try:
            # Lấy danh sách cảnh báo chất lượng ảnh (mo, qua_toi, ...)
            canh_bao_anh = _gop_canh_bao(danh_gia_anh(anh))
        # Hàm đánh giá ảnh lỗi bất ngờ -> coi như không có cảnh báo để chạy tiếp
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Dùng danh sách rỗng
            canh_bao_anh = []
        # --- Bước 2: thử đọc QR trên ẢNH GỐC (không dùng ảnh tiền xử lý) ---
        try:
            # doc_qr trả (chuoi_qr, ten_bien_the) hoặc (None, None)
            chuoi_qr, _bien_the = doc_qr(anh)
        # Lỗi bất ngờ khi đọc QR -> coi như QR thất bại để thử OCR
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Đặt chuỗi QR là None
            chuoi_qr = None
        # Dữ liệu QR sau khi tách; None nghĩa là QR thất bại
        du_lieu_qr = None
        # Chỉ tách khi đọc được chuỗi QR không rỗng
        if isinstance(chuoi_qr, str) and chuoi_qr.strip():
            # Tách chuỗi QR 7 phần tử thành dict các trường
            du_lieu_qr, _ly_do_qr = tach_chuoi_qr(chuoi_qr)
            # Cấu trúc QR sai -> coi như QR thất bại
            if not isinstance(du_lieu_qr, dict):
                # Đặt lại None để đi nhánh OCR
                du_lieu_qr = None
        # --- Nhánh QR thành công ---
        if du_lieu_qr is not None:
            # Tạo bản ghi QR từ dữ liệu vừa tách
            ban_ghi_qr = _tao_ban_ghi_tu_qr(du_lieu_qr, ten_file, canh_bao_anh)
            # Chuẩn hóa dữ liệu QR trước khi đối chiếu/kiểm tra
            _chuan_hoa_ban_ghi(ban_ghi_qr)
            # Chỉ chạy OCR đối chiếu khi cờ cấu hình bật
            if bool(_lay_gia_tri_cau_hinh(cau_hinh, "bat_doi_chieu_qr_ocr")):
                # Bọc riêng bước đối chiếu: lỗi OCR không làm mất bản ghi QR
                try:
                    # Chạy nhánh OCR thuần (không AI) trên ảnh gốc
                    ban_ghi_ocr, _cb_anh, _cb_ocr, _van_ban, ma_loi_ocr = _xu_ly_ocr(
                        anh, ten_file, canh_bao_anh, cau_hinh
                    )
                    # Chỉ đối chiếu khi OCR thành công và tách được ít nhất một trường
                    if ma_loi_ocr is None and isinstance(ban_ghi_ocr, BanGhi):
                        # Chuẩn hóa bản ghi OCR trước khi so sánh
                        _chuan_hoa_ban_ghi(ban_ghi_ocr)
                        # Chỉ so sánh khi OCR có trường CCCD để tránh báo L09 hàng loạt
                        if _co_truong_cccd(ban_ghi_ocr):
                            # Cập nhật truong_khac_qr_ocr và thêm L09 cho QR nếu khác
                            doi_chieu_qr_ocr(ban_ghi_qr, ban_ghi_ocr)
                # Lỗi bất ngờ ở bước đối chiếu chỉ ghi log, vẫn giữ kết quả QR
                except Exception as loi:
                    # Ghi log ngắn gọn
                    _ghi_log_loi(ten_file, loi)
            # Gán cảnh báo ảnh vào bản ghi QR
            ban_ghi_qr.canh_bao_anh = list(canh_bao_anh)
            # Gom mọi lý do (L01, L06, L07, L08, L11, L04, L09 nếu bật)
            thu_thap_ly_do(
                ban_ghi_qr,
                canh_bao_anh=canh_bao_anh,
                cau_hinh=cau_hinh,
            )
            # Phân loại 3 nhóm theo mục 5
            phan_loai(ban_ghi_qr, cau_hinh=cau_hinh)
            # Trả bản ghi QR
            return ban_ghi_qr
        # --- Nhánh QR thất bại: tiền xử lý + OCR (và AI nếu bật) ---
        # Chạy tiền xử lý, OCR, tách trường theo quy tắc
        ban_ghi_ocr, canh_bao_anh_tong, canh_bao_ocr, van_ban_ocr, ma_loi = _xu_ly_ocr(
            anh, ten_file, canh_bao_anh, cau_hinh
        )
        # Lỗi L02/L13 từ nhánh OCR -> trả bản ghi lỗi tương ứng
        if ma_loi in ("L02", "L13"):
            # Tạo bản ghi chua_ro kèm đúng mã lỗi
            return _tao_ban_ghi_loi(ten_file, ma_loi)
        # Bản ghi mặc định là kết quả OCR theo quy tắc
        ban_ghi = ban_ghi_ocr
        # Chỉ gọi AI cho CCCD khi người gọi bật rõ ràng dung_ai=True
        la_cccd = getattr(ban_ghi_ocr, "loai_giay_to", "cccd") == "cccd"
        # Hộ chiếu/GPLX giữ nguyên kết quả OCR vì AI hiện chỉ hỗ trợ CCCD
        if dung_ai and la_cccd:
            # Gọi AI chuẩn hóa văn bản OCR; lỗi trả None để fallback OCR
            du_lieu_ai = _thu_chuan_hoa_bang_ai(van_ban_ocr, ten_file)
            # AI thành công thì dùng dữ liệu AI làm nguồn chính thức
            if du_lieu_ai is not None:
                # Tạo bản ghi nguồn AI, giữ độ tin cậy OCR
                ban_ghi = _tao_ban_ghi_tu_ai(
                    du_lieu_ai, ten_file, canh_bao_anh_tong, ban_ghi_ocr
                )
        # Chuẩn hóa dữ liệu nguồn OCR/AI trước khi kiểm tra
        _chuan_hoa_ban_ghi(ban_ghi)
        # Không có trường CCCD nào (kể cả sau AI nếu bật) -> L02
        if not _co_truong_cccd(ban_ghi):
            # Giữ loại giấy tờ đã nhận diện (hộ chiếu/GPLX) dù chưa tách được trường
            return _tao_ban_ghi_loi(
                ten_file,
                "L02",
                loai_giay_to=getattr(ban_ghi, "loai_giay_to", None),
            )
        # Gán đầy đủ cảnh báo ảnh (đã gộp cảnh báo tiền xử lý)
        ban_ghi.canh_bao_anh = list(canh_bao_anh_tong)
        # Gom lý do: L01, L04, L05, L06, L07, L08, L11... tùy dữ liệu
        thu_thap_ly_do(
            ban_ghi,
            canh_bao_anh=canh_bao_anh_tong,
            canh_bao_ocr=canh_bao_ocr,
            cau_hinh=cau_hinh,
        )
        # Phân loại 3 nhóm (OCR/AI không tự lên chac_chan theo mặc định)
        phan_loai(ban_ghi, cau_hinh=cau_hinh)
        # Trả bản ghi kết quả
        return ban_ghi
    # Mọi ngoại lệ bất ngờ trong cả quy trình -> chua_ro + L13, không sập
    except Exception as loi:
        # Ghi log tên file + loại lỗi (không ghi dữ liệu nhạy cảm)
        _ghi_log_loi(ten_file, loi)
        # Trả bản ghi lỗi L13
        return _tao_ban_ghi_loi(ten_file, "L13")


# Lấy tên file an toàn từ đường dẫn cho phần lập kế hoạch (không ném lỗi)
def _lay_ten_file_an_toan(duong_dan) -> str:
    """Trả tên file từ đường dẫn; đường dẫn lỗi trả chuỗi an toàn."""
    # Đường dẫn hợp lệ thì lấy đúng tên file
    try:
        # Path.name lấy phần tên sau cùng
        return Path(duong_dan).name
    # Đường dẫn lỗi kiểu (None, đối tượng lạ, ...)
    except Exception:
        # None trả rỗng, kiểu khác đổi sang chuỗi
        return "" if duong_dan is None else str(duong_dan)


# Kiểm tra đường dẫn có đuôi PDF thuộc danh sách cho phép hay không
def _la_duong_dan_pdf(duong_dan) -> bool:
    """Trả True nếu đường dẫn có phần mở rộng PDF được phép (G13.01)."""
    # Bọc lỗi để đường dẫn lạ không làm sập bước lập kế hoạch
    try:
        # So đuôi chữ thường với danh sách PDF trong config.py
        duoi = Path(duong_dan).suffix.lower()
        # Chuẩn hóa danh sách cho phép về chữ thường
        dinh_dang_pdf = tuple(str(dinh_dang).lower() for dinh_dang in DINH_DANG_PDF_CHO_PHEP)
        # Trả kết quả so khớp
        return duoi in dinh_dang_pdf
    # Đường dẫn không hợp lệ coi như không phải PDF
    except Exception:
        # Không phải PDF
        return False


# Hàm lõi xử lý một ảnh từ đường dẫn (không tự đặt lại bộ đếm AI)
def _process_file_core(
    duong_dan,
    cau_hinh: Optional[dict] = None,
    dung_ai: bool = False,
) -> BanGhi:
    """Kiểm tra file ảnh rồi gọi phần xử lý ảnh trong bộ nhớ; lỗi trả L13."""
    # Tên file mặc định rỗng; sẽ lấy từ đường dẫn nếu hợp lệ
    ten_file = ""
    # Đổi đường dẫn sang Path để kiểm tra; đường dẫn sai kiểu sẽ sinh ngoại lệ
    try:
        # Tạo Path từ đường dẫn truyền vào
        duong_dan_path = Path(duong_dan)
        # Lấy tên file để hiển thị và gắn vào BanGhi
        ten_file = duong_dan_path.name
    # Đường dẫn không hợp lệ (None, kiểu lạ, ...) -> coi là lỗi xử lý bất ngờ
    except Exception as loi:
        # Dùng chuỗi an toàn làm tên file
        ten_file = "" if duong_dan is None else str(duong_dan)
        # Ghi log ngắn gọn
        _ghi_log_loi(ten_file, loi)
        # Trả bản ghi chua_ro kèm L13
        return _tao_ban_ghi_loi(ten_file, "L13")
    # Bọc phần kiểm tra file để mọi lỗi bất ngờ đều trả L13
    try:
        # --- Bước 0: kiểm tra file đầu vào trước khi đọc ảnh ---
        # File phải tồn tại thật và là file thường (không phải thư mục)
        if not duong_dan_path.is_file():
            # Ghi log không tìm thấy file, không kèm tên file (G11.01)
            cau_hinh_logger().warning("Không tìm thấy file ảnh")
            # Trả L03 theo quy tắc đầu vào
            return _tao_ban_ghi_loi(ten_file, "L03")
        # Kiểm tra phần mở rộng có nằm trong danh sách cho phép hay không
        duoi = duong_dan_path.suffix.lower()
        # Chuẩn hóa danh sách định dạng cho phép về chữ thường
        dinh_dang_cho_phep = tuple(str(dinh_dang).lower() for dinh_dang in DINH_DANG_ANH_CHO_PHEP)
        # Sai định dạng -> L03
        if duoi not in dinh_dang_cho_phep:
            # Ghi log sai định dạng, chỉ nêu đuôi file (G11.01)
            cau_hinh_logger().warning("Sai định dạng ảnh (%s)", duoi)
            # Trả L03
            return _tao_ban_ghi_loi(ten_file, "L03")
        # Lấy kích thước file (byte) để kiểm tra giới hạn 5 MB
        try:
            # Đọc thông tin kích thước từ hệ thống tệp
            kich_thuoc = duong_dan_path.stat().st_size
        # Không lấy được kích thước (quyền, file bị khóa, ...) -> coi như file lỗi
        except OSError as loi:
            # Ghi log loại lỗi, không kèm tên file (G11.01)
            cau_hinh_logger().warning(
                "Không đọc được thông tin file ảnh: %s", type(loi).__name__
            )
            # Trả L03
            return _tao_ban_ghi_loi(ten_file, "L03")
        # File lớn hơn 5 MB -> L03
        if kich_thuoc > DUNG_LUONG_TOI_DA_BYTE:
            # Ghi log vượt dung lượng, không kèm tên file (G11.01)
            cau_hinh_logger().warning("Ảnh vượt quá dung lượng cho phép")
            # Trả L03
            return _tao_ban_ghi_loi(ten_file, "L03")
        # Giải mã ảnh thành mảng BGR; lỗi/hỏng/rỗng trả None
        anh = doc_anh(duong_dan_path)
        # Không giải mã được ảnh -> L03
        if anh is None:
            # Trả L03
            return _tao_ban_ghi_loi(ten_file, "L03")
        # Xử lý ảnh đã giải mã theo quy trình mục 6
        return _xu_ly_anh_da_doc(anh, ten_file, cau_hinh=cau_hinh, dung_ai=dung_ai)
    # Mọi ngoại lệ bất ngờ trong bước kiểm tra/đọc ảnh -> L13, không sập
    except Exception as loi:
        # Ghi log ngắn gọn
        _ghi_log_loi(ten_file, loi)
        # Trả bản ghi lỗi L13
        return _tao_ban_ghi_loi(ten_file, "L13")


# G7.10: xử lý một ảnh CCCD, trả BanGhi đã chuẩn hóa và phân loại
def process_file(
    duong_dan,
    cau_hinh: Optional[dict] = None,
    dung_ai: bool = False,
) -> BanGhi:
    """Xử lý một ảnh theo quy trình G7.10; không bao giờ ném ngoại lệ ra ngoài.

    - cau_hinh: dict ghi đè một phần CAU_HINH (tiện kiểm thử, không sửa config.py).
    - dung_ai: False (mặc định) chỉ dùng QR/OCR + quy tắc; True cho gọi AI chuẩn
      hóa văn bản OCR khi nguồn không phải QR, lỗi AI thì quay về OCR.
    """
    # Khi bật AI, đặt lại bộ đếm giới hạn gọi AI một lần cho lần chạy này
    if dung_ai:
        # Bọc try/except để lỗi bất ngờ của bộ đếm không làm sập
        try:
            # Đặt số lần gọi AI trong lượt về 0
            dat_lai_bo_dem_ai()
        # Bỏ qua lỗi bất ngờ khi đặt lại bộ đếm
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi("", loi)
    # Gọi hàm lõi xử lý ảnh
    return _process_file_core(duong_dan, cau_hinh=cau_hinh, dung_ai=dung_ai)


# Tạo dict kết quả rỗng đủ 3 khóa nhóm theo đúng thứ tự
def _ket_qua_rong() -> dict:
    """Trả dict mới gồm 3 danh sách rỗng chac_chan/can_xem_lai/chua_ro."""
    # Tạo dict mới cho mỗi lần gọi để tránh dùng chung tham chiếu
    return {nhom: [] for nhom in CAC_NHOM}


# Lập một mục kế hoạch xử lý cho đường dẫn ảnh hoặc PDF (không ném lỗi)
def _tao_muc_ke_hoach(duong_dan) -> dict:
    """Trả mục kế hoạch: ảnh thường, PDF hợp lệ hoặc bản ghi lỗi PDF (G13.01)."""
    # Tên file an toàn dùng khi tạo bản ghi/callback
    ten_file = _lay_ten_file_an_toan(duong_dan)
    # Không phải PDF thì giữ luồng xử lý ảnh như cũ
    if not _la_duong_dan_pdf(duong_dan):
        # Mỗi ảnh tính 1 đơn vị tiến độ
        return {
            "loai": "anh",
            "duong_dan": duong_dan,
            "ten_file": ten_file,
            "so_don_vi": 1,
        }
    # Đường dẫn PDF: kiểm tra tồn tại, dung lượng, số trang trước khi render
    try:
        # Chuyển sang Path để kiểm tra file
        duong_dan_path = Path(duong_dan)
        # PDF không tồn tại -> bản ghi chua_ro L03 như ảnh thiếu file
        if not duong_dan_path.is_file():
            # Ghi log không kèm tên file (G11.01)
            cau_hinh_logger().warning("Không tìm thấy file PDF")
            # Trả mục lỗi L03
            return {
                "loai": "loi",
                "ban_ghi": _tao_ban_ghi_loi(ten_file, "L03"),
                "ten_file": ten_file,
                "so_don_vi": 1,
            }
        # Lấy kích thước file để áp dụng cùng giới hạn 5 MB
        try:
            # Đọc kích thước từ hệ thống tệp
            kich_thuoc = duong_dan_path.stat().st_size
        # Không lấy được kích thước -> coi như file lỗi
        except OSError as loi:
            # Chỉ ghi loại lỗi
            cau_hinh_logger().warning(
                "Không đọc được thông tin file PDF: %s", type(loi).__name__
            )
            # Trả mục lỗi L03
            return {
                "loai": "loi",
                "ban_ghi": _tao_ban_ghi_loi(ten_file, "L03"),
                "ten_file": ten_file,
                "so_don_vi": 1,
            }
        # PDF lớn hơn giới hạn -> L03
        if kich_thuoc > DUNG_LUONG_TOI_DA_BYTE:
            # Ghi log không kèm tên file
            cau_hinh_logger().warning("File PDF vượt quá dung lượng cho phép")
            # Trả mục lỗi L03
            return {
                "loai": "loi",
                "ban_ghi": _tao_ban_ghi_loi(ten_file, "L03"),
                "ten_file": ten_file,
                "so_don_vi": 1,
            }
        # Đếm số trang bằng hàm nhẹ (chưa render ảnh)
        so_trang, ma_loi_pdf = dem_trang_pdf(duong_dan_path)
        # Quá số trang -> thông báo rõ và vẫn dùng mã L03
        if ma_loi_pdf == "qua_so_trang":
            # Trả mục lỗi kèm thông báo quá trang
            return {
                "loai": "loi",
                "ban_ghi": _tao_ban_ghi_loi(
                    ten_file, "L03", THONG_BAO_PDF_QUA_TRANG
                ),
                "ten_file": ten_file,
                "so_don_vi": 1,
            }
        # PDF hỏng/rỗng/có mật khẩu -> thông báo rõ và vẫn dùng mã L03
        if ma_loi_pdf is not None or so_trang <= 0:
            # Trả mục lỗi kèm thông báo không đọc được PDF
            return {
                "loai": "loi",
                "ban_ghi": _tao_ban_ghi_loi(ten_file, "L03", THONG_BAO_PDF_LOI),
                "ten_file": ten_file,
                "so_don_vi": 1,
            }
        # PDF hợp lệ: tiến độ tính theo số trang
        return {
            "loai": "pdf",
            "duong_dan": duong_dan_path,
            "ten_file": ten_file,
            "so_trang": so_trang,
            "so_don_vi": so_trang,
        }
    # Mọi lỗi bất ngờ khi lập kế hoạch PDF -> bản ghi lỗi, không sập lô
    except Exception as loi:
        # Ghi log ngắn gọn
        _ghi_log_loi(ten_file, loi)
        # Trả mục lỗi L03
        return {
            "loai": "loi",
            "ban_ghi": _tao_ban_ghi_loi(ten_file, "L03", THONG_BAO_PDF_LOI),
            "ten_file": ten_file,
            "so_don_vi": 1,
        }


# G7.11 + G13.01: xử lý nhiều ảnh/PDF, callback theo trang, gắn L10 rồi gom 3 nhóm
def process_nhieu(
    danh_sach_duong_dan,
    callback_tien_do=None,
    cau_hinh: Optional[dict] = None,
    dung_ai: bool = False,
) -> dict:
    """Xử lý tuần tự nhiều ảnh/PDF và trả dict 3 danh sách BanGhi theo nhóm.

    - Ảnh: mỗi file là một bản ghi. PDF: mỗi trang thành một bản ghi trong bộ
      nhớ với ten_file dạng "tên.pdf - trang k"; PDF lỗi/quá trang trả một bản
      ghi chua_ro + L03, không làm sập cả lô.
    - callback_tien_do(da_xong, tong_so, ban_ghi) được gọi sau mỗi ảnh/trang;
      lỗi callback bị bỏ qua để không làm hỏng cả lô.
    - dung_ai=True: đặt lại bộ đếm AI một lần cho cả lô, mỗi ảnh/trang dùng AI
      khi nguồn không phải QR; AI lỗi thì quay về OCR.
    - Sau khi xử lý hết lô: phát hiện trùng số CCCD (L10) trên toàn lô rồi
      phân loại lại từng bản ghi trước khi gom vào 3 nhóm.
    """
    # Đầu vào không phải list/tuple -> trả kết quả rỗng an toàn
    if not isinstance(danh_sach_duong_dan, (list, tuple)):
        # Ghi log ngắn gọn
        cau_hinh_logger().warning("process_nhieu: danh sách đường dẫn không hợp lệ")
        # Trả 3 danh sách rỗng
        return _ket_qua_rong()
    # Sao chép danh sách đầu vào sang list để duyệt ổn định
    danh_sach = list(danh_sach_duong_dan)
    # Tổng số ảnh cần xử lý (theo file đầu vào)
    tong_so = len(danh_sach)
    # Danh sách rỗng thì không cần làm gì
    if tong_so == 0:
        # Trả 3 danh sách rỗng
        return _ket_qua_rong()
    # Bật AI thì đặt lại bộ đếm đúng một lần cho toàn bộ lô
    if dung_ai:
        # Bọc try/except để không làm sập lô nếu bộ đếm lỗi
        try:
            # Đặt số lần gọi AI trong lượt về 0
            dat_lai_bo_dem_ai()
        # Bỏ qua lỗi bất ngờ khi đặt lại bộ đếm
        except Exception as loi:
            # Ghi log ngắn gọn
            _ghi_log_loi("", loi)
    # Lập kế hoạch cho từng file: ảnh, PDF hợp lệ hoặc bản ghi lỗi PDF
    ke_hoach = []
    # Bọc từng file để lỗi bất ngờ không dừng cả lô
    for duong_dan in danh_sach:
        # Lập mục kế hoạch an toàn
        muc = _tao_muc_ke_hoach(duong_dan)
        # Thêm vào kế hoạch theo đúng thứ tự đầu vào
        ke_hoach.append(muc)
    # Tổng đơn vị tiến độ: ảnh/lỗi tính 1, PDF tính theo số trang
    tong_don_vi = sum(max(1, int(muc.get("so_don_vi", 1))) for muc in ke_hoach)
    # Số đơn vị đã xử lý xong
    da_xong = 0
    # Danh sách tất cả bản ghi theo thứ tự ảnh/trang đầu vào
    tat_ca: list[BanGhi] = []

    # Báo tiến độ sau mỗi bản ghi (có thể nhảy nhiều đơn vị khi PDF lỗi)
    def _bao_tien_do(ban_ghi, so_buoc=1):
        """Tăng bộ đếm tiến độ rồi gọi callback an toàn nếu có."""
        # nonlocal để cập nhật biến đếm của process_nhieu
        nonlocal da_xong
        # Cộng số đơn vị đã xong
        da_xong += max(1, int(so_buoc))
        # Chỉ gọi callback khi người gọi truyền vào
        if callback_tien_do is not None:
            # Bọc try/except: callback lỗi thì bỏ qua, không làm hỏng lô
            try:
                # Truyền (số đã xong, tổng số, bản ghi vừa xử lý)
                callback_tien_do(da_xong, tong_don_vi, ban_ghi)
            # Bỏ qua mọi lỗi của callback
            except Exception as loi:
                # Ghi log ngắn gọn (chỉ loại lỗi)
                cau_hinh_logger().warning(
                    "Lỗi callback tiến độ: %s", type(loi).__name__
                )

    # Duyệt từng mục kế hoạch theo đúng thứ tự đầu vào
    for muc in ke_hoach:
        # Loại mục: ảnh thường, PDF hợp lệ hay bản ghi lỗi có sẵn
        loai_muc = muc.get("loai")
        # Mục lỗi PDF đã có bản ghi chua_ro + L03
        if loai_muc == "loi":
            # Lấy bản ghi lỗi đã tạo ở bước lập kế hoạch
            ban_ghi = muc.get("ban_ghi")
            # Phòng thủ nếu thiếu bản ghi
            if not isinstance(ban_ghi, BanGhi):
                # Tạo bản ghi L13 an toàn
                ban_ghi = _tao_ban_ghi_loi(muc.get("ten_file", ""), "L13")
            # Lưu bản ghi theo thứ tự
            tat_ca.append(ban_ghi)
            # Báo tiến độ cho mục lỗi (1 đơn vị)
            _bao_tien_do(ban_ghi, muc.get("so_don_vi", 1))
            # Sang mục kế tiếp
            continue
        # Mục PDF hợp lệ: render toàn bộ trang trong bộ nhớ rồi xử lý từng trang
        if loai_muc == "pdf":
            # Gọi hàm render PDF an toàn
            try:
                # Chuyển PDF thành danh sách ảnh BGR theo trang
                ds_trang, ma_loi_pdf = pdf_thanh_anh(muc.get("duong_dan"))
            # Bắt lỗi bất ngờ ngoài dự phòng của hàm render
            except Exception as loi:
                # Ghi log ngắn gọn
                _ghi_log_loi(muc.get("ten_file", ""), loi)
                # Coi như không đọc được PDF
                ds_trang, ma_loi_pdf = [], "khong_doc_duoc"
            # PDF lỗi giữa chừng -> một bản ghi chua_ro + L03, không sập lô
            if ma_loi_pdf is not None or not ds_trang:
                # Chọn thông báo rõ theo loại lỗi
                thong_bao = (
                    THONG_BAO_PDF_QUA_TRANG
                    if ma_loi_pdf == "qua_so_trang"
                    else THONG_BAO_PDF_LOI
                )
                # Tạo bản ghi lỗi L03
                ban_ghi = _tao_ban_ghi_loi(muc.get("ten_file", ""), "L03", thong_bao)
                # Lưu vào danh sách chung
                tat_ca.append(ban_ghi)
                # Nhảy đủ số đơn vị đã tính cho PDF này và báo tiến độ một lần
                _bao_tien_do(ban_ghi, muc.get("so_don_vi", 1))
                # Sang mục kế tiếp
                continue
            # Xử lý lần lượt từng trang đã render
            for so_thu_tu, anh_trang in enumerate(ds_trang, start=1):
                # Tên bản ghi theo đúng dạng "tên.pdf - trang k"
                ten_trang = f"{muc.get('ten_file', '')} - trang {so_thu_tu}"
                # Bọc riêng từng trang để lỗi bất ngờ không làm sập cả PDF
                try:
                    # Xử lý ảnh trang trong bộ nhớ bằng chung quy trình ảnh
                    ban_ghi = _xu_ly_anh_da_doc(
                        anh_trang,
                        ten_trang,
                        cau_hinh=cau_hinh,
                        dung_ai=dung_ai,
                    )
                # Lỗi bất ngờ ngoài dự phòng -> bản ghi chua_ro + L13
                except Exception as loi:
                    # Ghi log ngắn gọn
                    _ghi_log_loi(ten_trang, loi)
                    # Tạo bản ghi lỗi L13
                    ban_ghi = _tao_ban_ghi_loi(ten_trang, "L13")
                # Lưu bản ghi của trang theo thứ tự
                tat_ca.append(ban_ghi)
                # Báo tiến độ sau mỗi trang
                _bao_tien_do(ban_ghi)
            # Sang mục kế tiếp
            continue
        # Mục ảnh thường: giữ nguyên luồng _process_file_core như trước G13.01
        try:
            # Xử lý một ảnh bằng hàm lõi (không đặt lại bộ đếm AI)
            ban_ghi = _process_file_core(
                muc.get("duong_dan"), cau_hinh=cau_hinh, dung_ai=dung_ai
            )
        # Lỗi bất ngờ ngoài dự phòng -> tạo bản ghi chua_ro + L13
        except Exception as loi:
            # Lấy tên file an toàn từ kế hoạch
            ten_file = muc.get("ten_file", "")
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Tạo bản ghi chua_ro kèm L13
            ban_ghi = _tao_ban_ghi_loi(ten_file, "L13")
        # Lưu bản ghi theo thứ tự
        tat_ca.append(ban_ghi)
        # Báo tiến độ sau mỗi ảnh
        _bao_tien_do(ban_ghi)
    # --- Sau khi xử lý hết lô: gắn L10 cho các bản ghi trùng số CCCD ---
    try:
        # Phát hiện trùng trên toàn bộ danh sách (hàm tự chống nhân đôi L10)
        phat_hien_trung(tat_ca)
    # Lỗi bất ngờ khi phát hiện trùng -> ghi log, vẫn trả kết quả phân loại
    except Exception as loi:
        # Ghi log ngắn gọn
        cau_hinh_logger().warning(
            "Lỗi phát hiện trùng số CCCD: %s", type(loi).__name__
        )
    # Dict kết quả 3 nhóm
    ket_qua = _ket_qua_rong()
    # Phân loại lại từng bản ghi sau khi đã gắn L10 rồi gom nhóm
    for ban_ghi in tat_ca:
        # Bọc riêng để một bản ghi lỗi không làm hỏng cả lô
        try:
            # Phân loại lại và lấy trạng thái cuối cùng
            trang_thai = phan_loai(ban_ghi, cau_hinh=cau_hinh)
        # Lỗi bất ngờ khi phân loại -> gắn L13 và xếp chua_ro
        except Exception as loi:
            # Ghi log loại lỗi, không kèm tên file (G11.01)
            cau_hinh_logger().warning(
                "Lỗi phân loại ảnh: %s", type(loi).__name__
            )
            # Gắn L13 và đặt chua_ro
            _gan_loi_he_thong(ban_ghi)
            # Trạng thái chắc chắn là chua_ro
            trang_thai = "chua_ro"
        # Trạng thái lạ (ngoài 3 nhóm) quy về chua_ro để không mất bản ghi
        if trang_thai not in ket_qua:
            # Quy về nhóm chua_ro
            trang_thai = "chua_ro"
            # Cập nhật lại trạng thái trên bản ghi
            ban_ghi.trang_thai = trang_thai
        # Thêm bản ghi vào đúng nhóm, giữ thứ tự đầu vào
        ket_qua[trang_thai].append(ban_ghi)
    # Trả dict 3 danh sách kết quả
    return ket_qua
