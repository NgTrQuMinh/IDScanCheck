# -*- coding: utf-8 -*-
"""Chạy toàn bộ 30 ảnh mẫu giả, đối chiếu labels.csv và xuất báo cáo Excel (G10.04).

Mục đích:
- Chạy pipeline thật (process_nhieu, cấu hình mặc định, dung_ai=False) trên
  đúng 30 ảnh mẫu trong data/samples/labels.csv.
- Ghi lại từng ảnh vào nhóm nào (Chắc chắn / Cần xem lại / Chưa rõ), nguồn dữ
  liệu (QR / OCR), mã lý do và thời gian xử lý từng ảnh.
- Đối chiếu với labels.csv: khớp đủ dấu hoặc khớp khi bỏ dấu/khác hoa thường đều
  tính là đúng; tách tỉ lệ đúng theo tổng thể, theo nguồn QR và nguồn OCR.
- Xuất file Excel output/thu_toan_bo_YYYYMMDD_HHMMSS.xlsx và in bảng tóm tắt
  ra màn hình.

Phạm vi trường đối chiếu (để "Chắc chắn nhưng sai" không báo nhầm):
- Nguồn QR: chỉ xét 6 trường QR có chứa (so_cccd, ho_ten, ngay_sinh, gioi_tinh,
  noi_thuong_tru, ngay_cap). QR CCCD không có que_quan và ngay_het_han nên 2
  trường này ghi "không áp dụng", không tính sai/thiếu.
- Nguồn OCR/AI: xét đủ 8 trường.
- Quy ước: "đúng" nếu trùng sau chuẩn hóa NFC + gom khoảng trắng + không phân
  biệt hoa/thường, hoặc chỉ khác dấu tiếng Việt; "sai" nếu đọc ra giá trị khác
  nhãn; "thiếu" nếu đọc ra trống trong khi nhãn có giá trị; "—" nếu không xét.

Chỉ số ưu tiên đầu báo cáo:
- "Số bản ghi Chắc chắn nhưng sai" (so với labels.csv), mục tiêu 0. Nếu khác 0,
  script liệt kê riêng tên file + nguồn + tên trường sai (KHÔNG kèm giá trị),
  in cảnh báo để báo ngay cho người dùng và KHÔNG tự sửa code.

Quy tắc bảo mật và an toàn:
- KHÔNG in/ghi giá trị thô (số CCCD, họ tên, ngày sinh, địa chỉ...) vào màn
  hình hay file Excel; chỉ ghi đúng/sai/thiếu, tên trường, mã lý do, tên nhóm.
- Đầu báo cáo (màn hình và Excel) luôn ghi rõ: 30 ảnh mẫu giả do phần mềm sinh
  ra, tỉ lệ cao không bảo đảm chất lượng với ảnh chụp thật.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\thu_toan_bo.py

Kết quả mong đợi (bộ 30 ảnh mẫu giả hiện có, cấu hình mặc định):
- Chạy hết 30/30 ảnh, không sập; thời gian khoảng 2-3 phút tùy máy (phần lớn
  là OCR; ảnh có QR nhanh hơn nhiều).
- Nhóm kết quả: Chắc chắn 8, Cần xem lại 20, Chưa rõ 2.
- Nguồn QR: 8 ảnh, đủ 6 trường QR khớp nhãn; Nguồn OCR: 22 ảnh.
- Số bản ghi Chắc chắn nhưng sai: 0 (đạt mục tiêu).
- Tạo file Excel trong output/ và in bảng tóm tắt; không in giá trị dữ liệu.
"""

# Thư viện chuẩn: csv đọc nhãn, sys chỉnh đường dẫn import, time đo thời gian
import csv
# unicodedata chuẩn hóa Unicode và bỏ dấu tiếng Việt
import unicodedata
# datetime đặt tên file Excel theo thời điểm chạy
from datetime import datetime
# Path xử lý đường dẫn an toàn đa nền tảng
from pathlib import Path
# sys để thêm thư mục gốc dự án vào đường dẫn tìm module
import sys
# time đo thời gian xử lý từng ảnh bằng đồng hồ đơn điệu
import time

# Thư mục gốc dự án là thư mục cha của thư mục scripts/
GOC_DU_AN = Path(__file__).resolve().parent.parent
# Thêm thư mục gốc vào đầu sys.path để chạy trực tiếp file này vẫn import được core
if str(GOC_DU_AN) not in sys.path:
    # Chèn vào vị trí đầu danh sách module
    sys.path.insert(0, str(GOC_DU_AN))

# Hàm xử lý hàng loạt 3 nhóm và gọi callback tiến độ của pipeline (có sẵn)
from core.pipeline import process_nhieu
# Tên hiển thị tiếng Việt của 3 nhóm lấy từ config.py cho thống nhất toàn dự án
from config import TEN_NHOM
# openpyxl tạo và định dạng file Excel .xlsx (đã có sẵn trong requirements)
from openpyxl import Workbook
# Font in đậm cho dòng tiêu đề bảng
from openpyxl.styles import Font
# Căn chỉnh và tự xuống dòng cho ô văn bản dài
from openpyxl.styles import Alignment
# Màu nền cho dòng cảnh báo
from openpyxl.styles import PatternFill
# Đổi số thứ tự cột sang chữ cái cột (A, B, ...) khi đặt độ rộng
from openpyxl.utils import get_column_letter

# Thư mục chứa 30 ảnh mẫu giả
THU_MUC_MAU = GOC_DU_AN / "data" / "samples"
# Đường dẫn file nhãn đáp án của bộ ảnh mẫu
DUONG_DAN_NHAN = THU_MUC_MAU / "labels.csv"
# Thư mục xuất file Excel báo cáo
THU_MUC_OUTPUT = GOC_DU_AN / "output"

# Danh sách 8 trường dữ liệu CCCD đúng thứ tự chuẩn của BanGhi
TRUONG_DU_LIEU = (
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
    "ngay_het_han",
)
# 6 trường QR CCCD có chứa (QR không có que_quan, ngay_het_han)
TRUONG_QR = (
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "noi_thuong_tru",
    "ngay_cap",
)
# Thứ tự 3 nhóm kết quả chuẩn: Chắc chắn, Cần xem lại, Chưa rõ
CAC_NHOM_KET_QUA = ("chac_chan", "can_xem_lai", "chua_ro")
# Các nguồn cần tách tỉ lệ đúng riêng: QR và OCR
CAC_NGUON_TACH = ("qr", "ocr")

# Câu miễn trừ trách nhiệm bắt buộc ở đầu mọi báo cáo
MIEN_TRU = (
    "30 ảnh mẫu giả do phần mềm sinh ra, "
    "tỉ lệ cao không bảo đảm chất lượng với ảnh chụp thật"
)
# Tên cột tiếng Việt cho bảng Excel theo từng trường
NHAN_TRUONG = {
    "so_cccd": "Số CCCD",
    "ho_ten": "Họ tên",
    "ngay_sinh": "Ngày sinh",
    "gioi_tinh": "Giới tính",
    "que_quan": "Quê quán",
    "noi_thuong_tru": "Nơi thường trú",
    "ngay_cap": "Ngày cấp",
    "ngay_het_han": "Ngày hết hạn",
}


# Hàm chuẩn hóa chuỗi để so khớp: NFC, gom khoảng trắng, bỏ hoa/thường
def _chuan_hoa_so_sanh(gia_tri):
    """Trả chuỗi đã chuẩn hóa; None/rỗng trả chuỗi rỗng."""
    # None coi như không có dữ liệu
    if gia_tri is None:
        # Trả chuỗi rỗng để dễ so sánh
        return ""
    # Đổi sang chuỗi, chuẩn hóa NFC và gom mọi khoảng trắng về một dấu cách
    chu = " ".join(unicodedata.normalize("NFC", str(gia_tri)).split())
    # Không phân biệt hoa thường
    return chu.casefold()


# Hàm bỏ dấu tiếng Việt (kể cả đ/Đ) để so khớp mức lỏng hơn
def _bo_dau(chuoi):
    """Trả chuỗi đã bỏ dấu; dùng để tính là đúng khi chỉ khác dấu/hoa thường."""
    # Thay đ/Đ trước vì NFD không tách được hai ký tự này
    chuoi = chuoi.replace("đ", "d").replace("Đ", "D")
    # Tách dấu tổ hợp theo NFD rồi bỏ các ký tự dấu (Mn)
    chuoi = "".join(
        ky_tu
        for ky_tu in unicodedata.normalize("NFD", chuoi)
        if unicodedata.category(ky_tu) != "Mn"
    )
    # Chuẩn hóa NFC lại và không phân biệt hoa thường
    return unicodedata.normalize("NFC", chuoi).casefold()


# Hàm so sánh một trường giữa giá trị đọc được và nhãn
def _so_sanh_truong(gia_tri_doc, gia_tri_nhan):
    """Trả 'dung', 'sai' hoặc 'thieu' theo quy ước đầu file."""
    # Chuẩn hóa cả hai phía về dạng so sánh được
    doc = _chuan_hoa_so_sanh(gia_tri_doc)
    # Chuẩn hóa phía nhãn
    nhan = _chuan_hoa_so_sanh(gia_tri_nhan)
    # Cả hai cùng rỗng hoặc trùng khít: đúng
    if doc == nhan:
        # Trả kết quả đúng
        return "dung"
    # Đọc ra trống trong khi nhãn có giá trị: thiếu (không gọi là sai)
    if not doc and nhan:
        # Trả kết quả thiếu
        return "thieu"
    # Đọc ra có giá trị khác nhãn (kể cả nhãn trống mà đọc ra có): sai
    if doc and doc != nhan:
        # Chỉ khác dấu tiếng Việt/hoa thường thì vẫn tính là đúng
        if _bo_dau(doc) == _bo_dau(nhan):
            # Trả kết quả đúng
            return "dung"
        # Khác thật sự: sai
        return "sai"
    # Trường hợp còn lại (nhãn có, đọc ra khác sau bỏ dấu) đã bao ở trên; an toàn trả sai
    return "sai"


# Hàm lấy danh sách trường áp dụng để đối chiếu theo nguồn dữ liệu
def _truong_ap_dung(nguon):
    """QR chỉ có 6 trường; OCR/AI xét đủ 8 trường."""
    # Nguồn QR không có que_quan và ngay_het_han
    if nguon == "qr":
        # Trả 6 trường QR
        return TRUONG_QR
    # Các nguồn còn lại (ocr/ai) trả đủ 8 trường
    return TRUONG_DU_LIEU


# Hàm đọc labels.csv trả về danh sách dòng nhãn theo đúng thứ tự file
def doc_nhan(duong_dan=DUONG_DAN_NHAN):
    """Trả list dict nhãn; thiếu file hoặc lỗi đọc trả None."""
    # Bọc try/except để lỗi đọc nhãn không làm sập script
    try:
        # Đổi đường dẫn sang Path
        duong_dan = Path(duong_dan)
        # Không có file nhãn thì trả None
        if not duong_dan.is_file():
            # Báo thiếu nhãn
            return None
        # Đọc file UTF-8 có BOM để đúng tiếng Việt
        with duong_dan.open("r", encoding="utf-8-sig", newline="") as file_nhan:
            # Đọc toàn bộ dòng thành list
            cac_dong = list(csv.DictReader(file_nhan))
        # Chỉ giữ dòng có tên file
        return [dong for dong in cac_dong if (dong.get("ten_file") or "").strip()]
    # Lỗi bất ngờ khi đọc nhãn: coi như không có nhãn
    except Exception:
        # Trả None
        return None


# Hàm định dạng tỉ lệ dạng "phần/tổng (xx.x%)"
def _ti_le(phan, tong):
    """Trả chuỗi tỉ lệ an toàn, tổng 0 thì trả 0/0 (0.0%)."""
    # Tổng không dương thì không chia
    if tong <= 0:
        # Trả chuỗi 0/0
        return "0/0 (0.0%)"
    # Ghép phần/tổng và phần trăm 1 chữ số thập phân
    return f"{phan}/{tong} ({100.0 * phan / tong:.1f}%)"


# Hàm lấy mã lý do dạng chuỗi "L02, L11" (kèm tên trường nếu có)
def _mo_ta_ly_do(ban_ghi):
    """Trả chuỗi mã lý do an toàn, không chứa giá trị dữ liệu."""
    # Danh sách mô tả ngắn từng lý do
    phan = []
    # Duyệt các lý do đang có trên bản ghi
    for ly_do in getattr(ban_ghi, "ly_do", None) or []:
        # Lấy mã lý do an toàn
        ma = ly_do.get("ma") if isinstance(ly_do, dict) else None
        # Lấy tên trường liên quan
        truong = ly_do.get("truong") if isinstance(ly_do, dict) else None
        # Chỉ ghép khi có mã
        if ma:
            # Kèm tên trường trong ngoặc nếu có
            phan.append(f"{ma}({truong})" if truong else str(ma))
    # Nối bằng dấu phẩy, không có lý do thì để trống
    return ", ".join(phan)


# Hàm chạy pipeline trên toàn bộ ảnh mẫu và gom dữ liệu từng ảnh (không lưu giá trị thô)
def chay_toan_bo(cac_dong_nhan):
    """Chạy process_nhieu trên các ảnh trong labels; trả list kết quả từng ảnh."""
    # Tạo danh sách đường dẫn ảnh theo đúng thứ tự dòng nhãn
    cac_duong_dan = [THU_MUC_MAU / dong["ten_file"].strip() for dong in cac_dong_nhan]
    # Tổng số ảnh cần chạy
    tong_so = len(cac_duong_dan)
    # Đồng hồ đo thời gian bắt đầu cả lô
    moc_bat_dau = time.perf_counter()
    # Mốc thời gian của lần callback trước để tính thời gian từng ảnh
    moc_truoc = moc_bat_dau
    # Mảng lưu thời gian từng ảnh theo vị trí
    thoi_gian = [0.0] * tong_so
    # Mảng lưu bản ghi mà callback trả về theo vị trí (đúng tham chiếu cuối)
    ban_ghi_theo_vi_tri = [None] * tong_so

    # Hàm callback tiến độ được pipeline gọi ngay sau mỗi ảnh
    def _ghi_nhan_tien_do(vi_tri, tong, ban_ghi):
        """Ghi thời gian từng ảnh và giữ tham chiếu bản ghi theo vị trí."""
        # Cần biến moc_truoc của hàm cha để tính chênh lệch
        nonlocal moc_truoc
        # Lấy mốc thời gian ngay khi ảnh vừa xử lý xong
        bay_gio = time.perf_counter()
        # Thời gian ảnh vừa xong = hiện tại trừ mốc trước đó
        thoi_gian[vi_tri - 1] = bay_gio - moc_truoc
        # Cập nhật mốc cho ảnh kế tiếp
        moc_truoc = bay_gio
        # Lưu bản ghi đúng vị trí ảnh (vi_tri bắt đầu từ 1)
        ban_ghi_theo_vi_tri[vi_tri - 1] = ban_ghi

    # Gọi pipeline thật: cấu hình mặc định, tắt AI (offline, không gọi mạng)
    ket_qua_nhom = process_nhieu(
        cac_duong_dan,
        callback_tien_do=_ghi_nhan_tien_do,
        cau_hinh=None,
        dung_ai=False,
    )
    # Tổng thời gian cả lô theo đồng hồ đo
    tong_thoi_gian = time.perf_counter() - moc_bat_dau
    # Đổi id(bản ghi) sang nhóm cuối cùng sau khi pipeline đã gắn L10 và phân loại lại
    nhom_cuoi_theo_id = {}
    # Duyệt 3 nhóm kết quả do pipeline trả về
    for ten_nhom in CAC_NHOM_KET_QUA:
        # Duyệt từng bản ghi trong nhóm
        for ban_ghi in ket_qua_nhom.get(ten_nhom, []) or []:
            # Ghi nhận nhóm cuối của đối tượng bản ghi
            nhom_cuoi_theo_id[id(ban_ghi)] = ten_nhom
    # Danh sách kết quả từng ảnh (không chứa giá trị dữ liệu thô)
    ket_qua_anh = []
    # Duyệt từng dòng nhãn theo thứ tự
    for vi_tri, dong_nhan in enumerate(cac_dong_nhan):
        # Lấy bản ghi tương ứng vị trí
        ban_ghi = ban_ghi_theo_vi_tri[vi_tri]
        # Nếu callback không có bản ghi thì bỏ qua an toàn
        if ban_ghi is None:
            # Không có bản ghi nghĩa là pipeline lỗi bất thường
            continue
        # Nhóm cuối cùng sau khi phân loại lại cả lô (ưu tiên ánh xạ từ kết quả)
        nhom_cuoi = nhom_cuoi_theo_id.get(
            id(ban_ghi), getattr(ban_ghi, "trang_thai", "chua_ro")
        )
        # Nguồn dữ liệu chính của bản ghi: qr / ocr / ai
        nguon = getattr(ban_ghi, "nguon", "ocr") or "ocr"
        # Các trường áp dụng để đối chiếu theo nguồn
        truong_ap_dung = _truong_ap_dung(nguon)
        # Trạng thái đúng/sai/thiếu từng trường, không chứa giá trị
        trang_thai_truong = {}
        # Duyệt đủ 8 trường theo thứ tự chuẩn
        for truong in TRUONG_DU_LIEU:
            # Trường không thuộc phạm vi nguồn (QR không có quê quán/hết hạn)
            if truong not in truong_ap_dung:
                # Ghi không áp dụng
                trang_thai_truong[truong] = "khong_ap_dung"
                # Sang trường kế tiếp
                continue
            # So sánh giá trị đọc được với nhãn (chỉ giữ trạng thái, bỏ giá trị)
            trang_thai_truong[truong] = _so_sanh_truong(
                getattr(ban_ghi, truong, None), dong_nhan.get(truong)
            )
        # Danh sách tên trường đọc ra sai so với nhãn
        truong_sai = [
            truong
            for truong in TRUONG_DU_LIEU
            if trang_thai_truong[truong] == "sai"
        ]
        # Danh sách tên trường đọc ra bị thiếu (nhãn có nhưng đọc trống)
        truong_thieu = [
            truong
            for truong in TRUONG_DU_LIEU
            if trang_thai_truong[truong] == "thieu"
        ]
        # Số trường đúng và số trường áp dụng
        so_dung = sum(
            1 for tt in trang_thai_truong.values() if tt == "dung"
        )
        # Tổng số trường áp dụng (không tính trường không áp dụng)
        so_ap_dung = sum(
            1 for tt in trang_thai_truong.values() if tt != "khong_ap_dung"
        )
        # Ghi toàn bộ kết quả của ảnh này (không chứa giá trị dữ liệu)
        ket_qua_anh.append(
            {
                "ten_file": dong_nhan["ten_file"].strip(),
                "nhom_mau": (dong_nhan.get("nhom") or "").strip(),
                "co_qr_nhan": (dong_nhan.get("co_qr") or "").strip(),
                "nhom_ket_qua": nhom_cuoi,
                "ten_nhom": TEN_NHOM.get(nhom_cuoi, nhom_cuoi),
                "nguon": nguon,
                "ly_do": _mo_ta_ly_do(ban_ghi),
                "ma_ly_do": [
                    ly.get("ma")
                    for ly in (getattr(ban_ghi, "ly_do", None) or [])
                    if isinstance(ly, dict) and ly.get("ma")
                ],
                "thoi_gian": thoi_gian[vi_tri],
                "trang_thai_truong": trang_thai_truong,
                "truong_sai": truong_sai,
                "truong_thieu": truong_thieu,
                "so_dung": so_dung,
                "so_ap_dung": so_ap_dung,
            }
        )
    # Trả kết quả từng ảnh và tổng thời gian thực tế
    return ket_qua_anh, tong_thoi_gian


# Hàm tổng hợp thống kê từ kết quả từng ảnh (không chứa giá trị dữ liệu)
def tong_hop_thong_ke(ket_qua_anh):
    """Trả dict thống kê nhóm, tỉ lệ đúng, thời gian, mã lý do, cảnh báo."""
    # Đếm số ảnh theo nhóm kết quả
    dem_nhom = {nhom: 0 for nhom in CAC_NHOM_KET_QUA}
    # Bảng chéo nhóm mẫu (thư mục) x nhóm kết quả
    cheo_nhom = {}
    # Đếm số ảnh theo nguồn dữ liệu (qr/ocr/ai...)
    dem_nguon = {}
    # Thống kê trường đúng/sai/thiếu theo nguồn và tổng thể
    thong_ke_truong = {
        "tong": {"dung": 0, "sai": 0, "thieu": 0, "ap_dung": 0},
        "qr": {"dung": 0, "sai": 0, "thieu": 0, "ap_dung": 0},
        "ocr": {"dung": 0, "sai": 0, "thieu": 0, "ap_dung": 0},
    }
    # Tỉ lệ đúng theo từng trường, mỗi nguồn (qr/ocr/tong) có bộ đếm riêng
    the_truong = {
        mau: {
            truong: {"dung": 0, "sai": 0, "thieu": 0, "ap_dung": 0}
            for truong in TRUONG_DU_LIEU
        }
        for mau in ("tong", "qr", "ocr")
    }
    # Số bản ghi đúng hoàn toàn (mọi trường áp dụng đều đúng) theo nguồn và tổng
    dung_hoan_toan = {"tong": 0, "qr": 0, "ocr": 0}
    # Tổng số bản ghi theo nguồn/tổng để tính tỉ lệ
    tong_ban_ghi_theo_mau = {"tong": 0, "qr": 0, "ocr": 0}
    # Thống kê thời gian theo nguồn (tổng, đếm, nhỏ nhất, lớn nhất, file)
    thoi_gian_nguon = {}
    # Tần suất mã lý do trên toàn bộ ảnh
    tan_suat_ly_do = {}
    # Danh sách bản ghi Chắc chắn nhưng sai (chỉ tên file, nguồn, trường)
    chac_chan_sai = []
    # Danh sách bản ghi Chắc chắn nhưng thiếu trường nhãn (chỉ để tham khảo)
    chac_chan_thieu = []
    # Duyệt từng kết quả ảnh
    for anh in ket_qua_anh:
        # Tăng đếm nhóm kết quả
        dem_nhom[anh["nhom_ket_qua"]] = dem_nhom.get(anh["nhom_ket_qua"], 0) + 1
        # Tăng bảng chéo nhóm mẫu x nhóm kết quả
        cheo_nhom.setdefault(anh["nhom_mau"], {})
        # Cộng 1 vào ô tương ứng
        cheo_nhom[anh["nhom_mau"]][anh["nhom_ket_qua"]] = (
            cheo_nhom[anh["nhom_mau"]].get(anh["nhom_ket_qua"], 0) + 1
        )
        # Tăng đếm theo nguồn
        dem_nguon[anh["nguon"]] = dem_nguon.get(anh["nguon"], 0) + 1
        # Nguồn này có nằm trong nhóm tách riêng qr/ocr không
        mau_nguon = anh["nguon"] if anh["nguon"] in CAC_NGUON_TACH else None
        # Cộng dồn tổng thể
        tong_ban_ghi_theo_mau["tong"] += 1
        # Nếu là nguồn qr hoặc ocr thì cộng riêng
        if mau_nguon:
            # Cộng số bản ghi nguồn đó
            tong_ban_ghi_theo_mau[mau_nguon] += 1
        # Bản ghi đúng hoàn toàn khi mọi trường áp dụng đều đúng
        if anh["so_dung"] == anh["so_ap_dung"] and anh["so_ap_dung"] > 0:
            # Cộng tổng thể
            dung_hoan_toan["tong"] += 1
            # Cộng theo nguồn nếu là qr/ocr
            if mau_nguon:
                # Cộng nguồn tương ứng
                dung_hoan_toan[mau_nguon] += 1
        # Duyệt từng trường để cộng thống kê đúng/sai/thiếu
        for truong, trang_thai in anh["trang_thai_truong"].items():
            # Bỏ qua trường không áp dụng cho nguồn
            if trang_thai == "khong_ap_dung":
                # Sang trường kế tiếp
                continue
            # Cộng tổng thể
            thong_ke_truong["tong"]["ap_dung"] += 1
            # Cộng số liệu theo trạng thái vào tổng thể
            thong_ke_truong["tong"][trang_thai] += 1
            # Cộng theo từng trường ở cấp tổng thể
            the_truong["tong"][truong]["ap_dung"] += 1
            # Cộng trạng thái theo từng trường
            the_truong["tong"][truong][trang_thai] += 1
            # Nếu thuộc nguồn qr/ocr thì cộng thêm bộ đếm nguồn
            if mau_nguon:
                # Cộng bộ đếm nguồn
                thong_ke_truong[mau_nguon]["ap_dung"] += 1
                # Cộng trạng thái nguồn
                thong_ke_truong[mau_nguon][trang_thai] += 1
                # Cộng theo trường của nguồn
                the_truong[mau_nguon][truong]["ap_dung"] += 1
                # Cộng trạng thái trường của nguồn
                the_truong[mau_nguon][truong][trang_thai] += 1
        # Gom thống kê thời gian theo nguồn
        thong_tin_tg = thoi_gian_nguon.setdefault(
            anh["nguon"],
            {"tong": 0.0, "so_anh": 0, "nho_nhat": None, "lon_nhat": None,
             "file_nho_nhat": "", "file_lon_nhat": ""},
        )
        # Cộng thời gian
        thong_tin_tg["tong"] += anh["thoi_gian"]
        # Tăng số ảnh
        thong_tin_tg["so_anh"] += 1
        # Cập nhật thời gian nhỏ nhất
        if thong_tin_tg["nho_nhat"] is None or anh["thoi_gian"] < thong_tin_tg["nho_nhat"]:
            # Lưu giá trị nhỏ nhất mới
            thong_tin_tg["nho_nhat"] = anh["thoi_gian"]
            # Lưu tên file nhỏ nhất
            thong_tin_tg["file_nho_nhat"] = anh["ten_file"]
        # Cập nhật thời gian lớn nhất
        if thong_tin_tg["lon_nhat"] is None or anh["thoi_gian"] > thong_tin_tg["lon_nhat"]:
            # Lưu giá trị lớn nhất mới
            thong_tin_tg["lon_nhat"] = anh["thoi_gian"]
            # Lưu tên file lớn nhất
            thong_tin_tg["file_lon_nhat"] = anh["ten_file"]
        # Cộng tần suất từng mã lý do
        for ma in anh["ma_ly_do"]:
            # Tăng đếm mã lý do
            tan_suat_ly_do[ma] = tan_suat_ly_do.get(ma, 0) + 1
        # Bản ghi vào nhóm Chắc chắn mà có trường sai so với nhãn
        if anh["nhom_ket_qua"] == "chac_chan" and anh["truong_sai"]:
            # Lưu mục báo động (không kèm giá trị)
            chac_chan_sai.append(
                {
                    "ten_file": anh["ten_file"],
                    "nguon": anh["nguon"],
                    "truong_sai": list(anh["truong_sai"]),
                }
            )
        # Bản ghi vào nhóm Chắc chắn mà bị thiếu trường nhãn (tham khảo thêm)
        if anh["nhom_ket_qua"] == "chac_chan" and anh["truong_thieu"]:
            # Lưu mục tham khảo (không kèm giá trị)
            chac_chan_thieu.append(
                {
                    "ten_file": anh["ten_file"],
                    "nguon": anh["nguon"],
                    "truong_thieu": list(anh["truong_thieu"]),
                }
            )
    # Trả toàn bộ số liệu tổng hợp
    return {
        "dem_nhom": dem_nhom,
        "cheo_nhom": cheo_nhom,
        "dem_nguon": dem_nguon,
        "thong_ke_truong": thong_ke_truong,
        "the_truong": the_truong,
        "dung_hoan_toan": dung_hoan_toan,
        "tong_ban_ghi_theo_mau": tong_ban_ghi_theo_mau,
        "thoi_gian_nguon": thoi_gian_nguon,
        "tan_suat_ly_do": tan_suat_ly_do,
        "chac_chan_sai": chac_chan_sai,
        "chac_chan_thieu": chac_chan_thieu,
    }


# Hàm phụ trợ ghi một ô vào sheet; chuỗi luôn ép kiểu văn bản để an toàn
def _ghi_o(sheet, hang, cot, gia_tri):
    """Ghi giá trị vào ô; chuỗi ép data_type='s' tránh bị hiểu là công thức."""
    # Lấy ô theo tọa độ hàng/cột
    o = sheet.cell(row=hang, column=cot)
    # Gán giá trị
    o.value = gia_tri
    # Nếu là chuỗi thì ép kiểu văn bản và định dạng text
    if isinstance(gia_tri, str):
        # Ép kiểu chuỗi để Excel không hiểu nhầm công thức
        o.data_type = "s"
        # Định dạng ô là văn bản
        o.number_format = "@"
    # Cho phép xuống dòng với ô văn bản dài
    o.alignment = Alignment(vertical="top", wrap_text=True)
    # Trả về ô vừa ghi
    return o


# Hàm ghi một dòng tiêu đề bảng in đậm
def _ghi_tieu_de(sheet, hang, cac_gia_tri):
    """Ghi một hàng tiêu đề bảng, in đậm toàn bộ ô."""
    # Duyệt từng giá trị theo cột
    for cot, gia_tri in enumerate(cac_gia_tri, start=1):
        # Ghi ô văn bản
        o = _ghi_o(sheet, hang, cot, gia_tri)
        # In đậm tiêu đề
        o.font = Font(bold=True)
    # Trả về hàng kế tiếp
    return hang + 1


# Hàm tự căn độ rộng cột theo nội dung ngắn gọn
def _can_do_rong(sheet, gioi_han=42):
    """Đặt độ rộng cột vừa đủ theo nội dung, tối đa gioi_han ký tự."""
    # Duyệt các cột đang dùng
    for cot in range(1, sheet.max_column + 1):
        # Độ rộng lớn nhất của cột
        rong = 10
        # Duyệt các hàng có dữ liệu
        for hang in range(1, sheet.max_row + 1):
            # Lấy giá trị ô
            gia_tri = sheet.cell(row=hang, column=cot).value
            # Chỉ xét giá trị không None
            if gia_tri is not None:
                # Độ dài chuỗi hiển thị
                rong = max(rong, min(gioi_han, len(str(gia_tri)) + 2))
        # Áp độ rộng cho cột
        sheet.column_dimensions[get_column_letter(cot)].width = rong


# Hàm tạo file Excel báo cáo gồm các sheet tổng quan và chi tiết (không có giá trị thô)
def tao_file_excel(ket_qua_anh, thong_ke, tong_thoi_gian, duong_dan_xuat):
    """Tạo workbook .xlsx và lưu ra duong_dan_xuat; trả về đường dẫn đã lưu."""
    # Tạo workbook mới
    wb = Workbook()
    # Lấy sheet đầu tiên để làm trang Tổng quan
    ws = wb.active
    # Đặt tên sheet tổng quan
    ws.title = "Tổng quan"
    # Dòng hiện tại khi ghi nội dung
    hang = 1
    # Tiêu đề báo cáo
    o = _ghi_o(ws, hang, 1, "BÁO CÁO CHẠY TOÀN BỘ ẢNH MẪU (G10.04)")
    # In đậm tiêu đề
    o.font = Font(bold=True, size=13)
    # Xuống dòng
    hang += 1
    # Ghi rõ câu miễn trừ bắt buộc ngay đầu báo cáo
    o = _ghi_o(ws, hang, 1, MIEN_TRU)
    # Tô nền vàng nhạt cho câu miễn trừ
    o.fill = PatternFill("solid", fgColor="FFF2CC")
    # In đậm câu miễn trừ
    o.font = Font(bold=True)
    # Xuống dòng
    hang += 1
    # Ghi thời điểm tạo báo cáo
    _ghi_o(ws, hang, 1, f"Thời điểm chạy: {datetime.now():%d/%m/%Y %H:%M:%S}")
    # Xuống dòng
    hang += 1
    # Để trống một dòng cho dễ đọc
    hang += 1
    # Ghi chỉ số ưu tiên: số bản ghi Chắc chắn nhưng sai (mục tiêu 0)
    o = _ghi_o(
        ws,
        hang,
        1,
        "Số bản ghi Chắc chắn nhưng sai (so với labels.csv, mục tiêu 0)",
    )
    # In đậm nhãn chỉ số
    o.font = Font(bold=True)
    # Ghi giá trị số bản ghi Chắc chắn nhưng sai
    _ghi_o(ws, hang, 2, len(thong_ke["chac_chan_sai"]))
    # Nếu khác 0 thì tô đỏ cả ô nhãn và ô số
    if thong_ke["chac_chan_sai"]:
        # Tô nền đỏ nhạt cảnh báo
        o.fill = PatternFill("solid", fgColor="F8CBAD")
        # Tô nền đỏ nhạt ô số
        ws.cell(row=hang, column=2).fill = PatternFill("solid", fgColor="F8CBAD")
    # Xuống dòng
    hang += 1
    # Ghi thêm số bản ghi Chắc chắn bị thiếu trường nhãn để tham khảo minh bạch
    _ghi_o(
        ws,
        hang,
        1,
        "Số bản ghi Chắc chắn nhưng thiếu trường nhãn (tham khảo)",
    )
    # Ghi giá trị đếm
    _ghi_o(ws, hang, 2, len(thong_ke["chac_chan_thieu"]))
    # Xuống dòng
    hang += 1
    # Nếu có bản ghi Chắc chắn nhưng sai thì liệt kê tên file + trường sai (không kèm giá trị)
    for muc in thong_ke["chac_chan_sai"]:
        # Ghép tên trường sai bằng dấu phẩy
        truong_sai = ", ".join(muc["truong_sai"])
        # Ghi dòng liệt kê không có giá trị dữ liệu
        _ghi_o(
            ws,
            hang,
            1,
            f"- {muc['ten_file']} (nguồn {muc['nguon']}): trường sai = {truong_sai}",
        )
        # Xuống dòng
        hang += 1
    # Để trống một dòng trước bảng kết quả nhóm
    hang += 1
    # Tên bảng kết quả theo nhóm
    _ghi_o(ws, hang, 1, "Kết quả theo nhóm").font = Font(bold=True)
    # Xuống dòng
    hang += 1
    # Tiêu đề bảng nhóm
    hang = _ghi_tieu_de(ws, hang, ["Nhóm", "Số ảnh", "Tỉ lệ"])
    # Tổng số ảnh đã chạy
    tong_so_anh = len(ket_qua_anh)
    # Duyệt 3 nhóm theo thứ tự chuẩn
    for nhom in CAC_NHOM_KET_QUA:
        # Số ảnh của nhóm
        so_anh = thong_ke["dem_nhom"].get(nhom, 0)
        # Ghi dòng nhóm: tên tiếng Việt, số lượng, tỉ lệ
        _ghi_o(ws, hang, 1, TEN_NHOM.get(nhom, nhom))
        # Ghi số ảnh
        _ghi_o(ws, hang, 2, so_anh)
        # Ghi tỉ lệ
        _ghi_o(ws, hang, 3, _ti_le(so_anh, tong_so_anh))
        # Xuống dòng
        hang += 1
    # Ghi dòng tổng cộng
    _ghi_o(ws, hang, 1, "Tổng cộng")
    # Ghi tổng số ảnh
    _ghi_o(ws, hang, 2, tong_so_anh)
    # Ghi tỉ lệ tổng
    _ghi_o(ws, hang, 3, _ti_le(tong_so_anh, tong_so_anh))
    # Xuống dòng
    hang += 2
    # Tên bảng tỉ lệ đúng theo nguồn
    _ghi_o(ws, hang, 1, "Tỉ lệ đúng theo nguồn (QR / OCR) và tổng thể").font = Font(
        bold=True
    )
    # Xuống dòng
    hang += 1
    # Tiêu đề bảng tỉ lệ đúng theo nguồn
    hang = _ghi_tieu_de(
        ws,
        hang,
        [
            "Phạm vi",
            "Số ảnh",
            "Trường đúng/Tổng trường áp dụng",
            "Tỉ lệ trường đúng",
            "Bản ghi đúng hoàn toàn/Tổng ảnh",
            "Tỉ lệ đúng hoàn toàn",
        ],
    )
    # Duyệt phạm vi tổng thể rồi QR rồi OCR
    for mau, nhan in (("tong", "Tổng thể"), ("qr", "Nguồn QR"), ("ocr", "Nguồn OCR")):
        # Bộ đếm trường của phạm vi
        tk = thong_ke["thong_ke_truong"][mau]
        # Ghi tên phạm vi
        _ghi_o(ws, hang, 1, nhan)
        # Ghi số bản ghi thuộc phạm vi
        _ghi_o(ws, hang, 2, thong_ke["tong_ban_ghi_theo_mau"][mau])
        # Ghi tỉ lệ trường đúng dạng phần/tổng
        _ghi_o(ws, hang, 3, f"{tk['dung']}/{tk['ap_dung']}")
        # Ghi phần trăm trường đúng
        _ghi_o(ws, hang, 4, _ti_le(tk["dung"], tk["ap_dung"]))
        # Ghi số bản ghi đúng hoàn toàn trên tổng ảnh của phạm vi
        _ghi_o(
            ws,
            hang,
            5,
            f"{thong_ke['dung_hoan_toan'][mau]}/{thong_ke['tong_ban_ghi_theo_mau'][mau]}",
        )
        # Ghi phần trăm bản ghi đúng hoàn toàn
        _ghi_o(
            ws,
            hang,
            6,
            _ti_le(
                thong_ke["dung_hoan_toan"][mau],
                thong_ke["tong_ban_ghi_theo_mau"][mau],
            ),
        )
        # Xuống dòng
        hang += 1
    # Để trống một dòng
    hang += 1
    # Tên bảng thời gian theo nguồn
    _ghi_o(ws, hang, 1, "Thời gian xử lý theo nguồn").font = Font(bold=True)
    # Xuống dòng
    hang += 1
    # Tiêu đề bảng thời gian
    hang = _ghi_tieu_de(
        ws,
        hang,
        [
            "Nguồn",
            "Số ảnh",
            "Tổng giây",
            "Trung bình giây/ảnh",
            "Nhỏ nhất (giây)",
            "Ảnh nhanh nhất",
            "Lớn nhất (giây)",
            "Ảnh chậm nhất",
        ],
    )
    # Duyệt các nguồn có trong lần chạy
    for nguon, tg in sorted(thong_ke["thoi_gian_nguon"].items()):
        # Ghi tên nguồn
        _ghi_o(ws, hang, 1, nguon)
        # Ghi số ảnh của nguồn
        _ghi_o(ws, hang, 2, tg["so_anh"])
        # Ghi tổng thời gian 3 chữ số thập phân
        _ghi_o(ws, hang, 3, round(tg["tong"], 3))
        # Ghi thời gian trung bình
        _ghi_o(ws, hang, 4, round(tg["tong"] / tg["so_anh"], 3) if tg["so_anh"] else 0.0)
        # Ghi thời gian nhỏ nhất
        _ghi_o(ws, hang, 5, round(tg["nho_nhat"] or 0.0, 3))
        # Ghi tên file nhanh nhất
        _ghi_o(ws, hang, 6, tg["file_nho_nhat"])
        # Ghi thời gian lớn nhất
        _ghi_o(ws, hang, 7, round(tg["lon_nhat"] or 0.0, 3))
        # Ghi tên file chậm nhất
        _ghi_o(ws, hang, 8, tg["file_lon_nhat"])
        # Xuống dòng
        hang += 1
    # Ghi dòng tổng thời gian toàn bộ
    _ghi_o(ws, hang, 1, "Tổng toàn bộ")
    # Ghi tổng số ảnh
    _ghi_o(ws, hang, 2, tong_so_anh)
    # Ghi tổng thời gian cả lô
    _ghi_o(ws, hang, 3, round(tong_thoi_gian, 3))
    # Ghi trung bình mỗi ảnh
    _ghi_o(ws, hang, 4, round(tong_thoi_gian / tong_so_anh, 3) if tong_so_anh else 0.0)
    # Xuống dòng
    hang += 2
    # Tên bảng tần suất mã lý do
    _ghi_o(ws, hang, 1, "Tần suất mã lý do").font = Font(bold=True)
    # Xuống dòng
    hang += 1
    # Tiêu đề bảng mã lý do
    hang = _ghi_tieu_de(ws, hang, ["Mã lý do", "Số lần xuất hiện"])
    # Duyệt mã lý do theo thứ tự mã
    for ma, so_lan in sorted(thong_ke["tan_suat_ly_do"].items()):
        # Ghi mã lý do
        _ghi_o(ws, hang, 1, ma)
        # Ghi số lần
        _ghi_o(ws, hang, 2, so_lan)
        # Xuống dòng
        hang += 1
    # Nếu không có mã lý do nào thì ghi rõ không có
    if not thong_ke["tan_suat_ly_do"]:
        # Ghi dòng không có
        _ghi_o(ws, hang, 1, "Không có mã lý do nào")
    # Căn độ rộng cột cho sheet tổng quan
    _can_do_rong(ws)

    # --- Sheet 2: Theo từng ảnh ---
    ws2 = wb.create_sheet("Theo từng ảnh")
    # Ghi câu miễn trừ ở dòng đầu sheet chi tiết
    _ghi_o(ws2, 1, 1, MIEN_TRU).font = Font(bold=True)
    # Tiêu đề cột gồm thông tin ảnh, kết quả, thời gian và trạng thái 8 trường
    tieu_de = [
        "STT",
        "Tên file",
        "Nhóm mẫu",
        "Vào nhóm",
        "Nguồn",
        "Mã lý do",
        "Thời gian (giây)",
        "Trường đúng/Tổng",
        "Trường sai",
        "Trường thiếu",
    ]
    # Thêm cột trạng thái từng trường theo thứ tự 8 trường
    tieu_de += [NHAN_TRUONG[truong] for truong in TRUONG_DU_LIEU]
    # Ghi tiêu đề bảng ở dòng 2
    _ghi_tieu_de(ws2, 2, tieu_de)
    # Bắt đầu ghi dữ liệu từ dòng 3
    hang2 = 3
    # Duyệt từng kết quả ảnh theo thứ tự chạy
    for stt, anh in enumerate(ket_qua_anh, start=1):
        # Ghi số thứ tự
        _ghi_o(ws2, hang2, 1, stt)
        # Ghi tên file
        _ghi_o(ws2, hang2, 2, anh["ten_file"])
        # Ghi nhóm mẫu (thư mục gốc của ảnh)
        _ghi_o(ws2, hang2, 3, anh["nhom_mau"])
        # Ghi nhóm kết quả tiếng Việt
        _ghi_o(ws2, hang2, 4, anh["ten_nhom"])
        # Ghi nguồn dữ liệu
        _ghi_o(ws2, hang2, 5, anh["nguon"])
        # Ghi mã lý do (chỉ mã và tên trường, không có giá trị)
        _ghi_o(ws2, hang2, 6, anh["ly_do"])
        # Ghi thời gian ảnh 3 chữ số thập phân
        _ghi_o(ws2, hang2, 7, round(anh["thoi_gian"], 3))
        # Ghi số trường đúng trên tổng trường áp dụng
        _ghi_o(ws2, hang2, 8, f"{anh['so_dung']}/{anh['so_ap_dung']}")
        # Ghi danh sách tên trường sai
        _ghi_o(ws2, hang2, 9, ", ".join(anh["truong_sai"]))
        # Ghi danh sách tên trường thiếu
        _ghi_o(ws2, hang2, 10, ", ".join(anh["truong_thieu"]))
        # Ghi trạng thái từng trường dạng chữ dễ đọc
        for chi_so, truong in enumerate(TRUONG_DU_LIEU, start=11):
            # Đổi mã trạng thái sang tiếng Việt
            trang_thai = {
                "dung": "đúng",
                "sai": "sai",
                "thieu": "thiếu",
                "khong_ap_dung": "—",
            }.get(anh["trang_thai_truong"][truong], "—")
            # Ghi trạng thái trường
            _ghi_o(ws2, hang2, chi_so, trang_thai)
        # Xuống dòng cho ảnh kế tiếp
        hang2 += 1
    # Cố định hàng tiêu đề để cuộn vẫn thấy
    ws2.freeze_panes = "A3"
    # Căn độ rộng cột sheet chi tiết
    _can_do_rong(ws2)

    # --- Sheet 3: Tỉ lệ đúng theo trường ---
    ws3 = wb.create_sheet("Tỉ lệ đúng")
    # Ghi câu miễn trừ ở dòng đầu
    _ghi_o(ws3, 1, 1, MIEN_TRU).font = Font(bold=True)
    # Tiêu đề bảng tỉ lệ đúng
    _ghi_tieu_de(
        ws3,
        2,
        ["Phạm vi", "Trường", "Áp dụng", "Đúng", "Sai", "Thiếu", "Tỉ lệ đúng"],
    )
    # Dòng dữ liệu bắt đầu từ 3
    hang3 = 3
    # Duyệt 3 phạm vi tổng thể, QR, OCR
    for mau, nhan in (("tong", "Tổng thể"), ("qr", "Nguồn QR"), ("ocr", "Nguồn OCR")):
        # Duyệt 8 trường theo thứ tự chuẩn
        for truong in TRUONG_DU_LIEU:
            # Lấy bộ đếm của trường trong phạm vi
            dem = thong_ke["the_truong"][mau][truong]
            # Bỏ dòng trường không áp dụng cho nguồn này (QR không có 2 trường)
            if dem["ap_dung"] == 0:
                # Không có trường nào áp dụng thì bỏ qua
                continue
            # Ghi phạm vi
            _ghi_o(ws3, hang3, 1, nhan)
            # Ghi tên trường tiếng Việt
            _ghi_o(ws3, hang3, 2, NHAN_TRUONG[truong])
            # Ghi số lần áp dụng
            _ghi_o(ws3, hang3, 3, dem["ap_dung"])
            # Ghi số lần đúng
            _ghi_o(ws3, hang3, 4, dem["dung"])
            # Ghi số lần sai
            _ghi_o(ws3, hang3, 5, dem["sai"])
            # Ghi số lần thiếu
            _ghi_o(ws3, hang3, 6, dem["thieu"])
            # Ghi tỉ lệ đúng
            _ghi_o(ws3, hang3, 7, _ti_le(dem["dung"], dem["ap_dung"]))
            # Xuống dòng
            hang3 += 1
        # Thêm dòng tổng cộng cho từng phạm vi
        tk = thong_ke["thong_ke_truong"][mau]
        # Ghi phạm vi
        _ghi_o(ws3, hang3, 1, nhan)
        # Ghi nhãn tổng cộng
        _ghi_o(ws3, hang3, 2, "Tổng cộng")
        # Ghi tổng áp dụng
        _ghi_o(ws3, hang3, 3, tk["ap_dung"])
        # Ghi tổng đúng
        _ghi_o(ws3, hang3, 4, tk["dung"])
        # Ghi tổng sai
        _ghi_o(ws3, hang3, 5, tk["sai"])
        # Ghi tổng thiếu
        _ghi_o(ws3, hang3, 6, tk["thieu"])
        # Ghi tỉ lệ đúng tổng
        _ghi_o(ws3, hang3, 7, _ti_le(tk["dung"], tk["ap_dung"]))
        # Xuống dòng
        hang3 += 1
    # Căn độ rộng cột
    _can_do_rong(ws3)

    # --- Sheet 4: Bảng chéo nhóm mẫu x nhóm kết quả ---
    ws4 = wb.create_sheet("Bảng chéo nhóm")
    # Ghi câu miễn trừ ở dòng đầu
    _ghi_o(ws4, 1, 1, MIEN_TRU).font = Font(bold=True)
    # Tiêu đề bảng chéo
    _ghi_tieu_de(
        ws4,
        2,
        ["Nhóm mẫu"] + [TEN_NHOM[nhom] for nhom in CAC_NHOM_KET_QUA] + ["Tổng"],
    )
    # Dòng dữ liệu bắt đầu từ 3
    hang4 = 3
    # Duyệt các nhóm mẫu theo thứ tự tên
    for nhom_mau in sorted(thong_ke["cheo_nhom"]):
        # Ghi tên nhóm mẫu
        _ghi_o(ws4, hang4, 1, nhom_mau)
        # Tổng của hàng
        tong_hang = 0
        # Duyệt 3 nhóm kết quả
        for cot, nhom in enumerate(CAC_NHOM_KET_QUA, start=2):
            # Số ảnh rơi vào nhóm kết quả
            so = thong_ke["cheo_nhom"][nhom_mau].get(nhom, 0)
            # Cộng tổng hàng
            tong_hang += so
            # Ghi số lượng
            _ghi_o(ws4, hang4, cot, so)
        # Ghi tổng hàng
        _ghi_o(ws4, hang4, 5, tong_hang)
        # Xuống dòng
        hang4 += 1
    # Căn độ rộng cột
    _can_do_rong(ws4)

    # --- Sheet 5: Chắc chắn nhưng sai ---
    ws5 = wb.create_sheet("Chắc chắn nhưng sai")
    # Ghi câu miễn trừ đầu sheet
    _ghi_o(ws5, 1, 1, MIEN_TRU).font = Font(bold=True)
    # Ghi nhãn chỉ số ưu tiên
    _ghi_o(ws5, 2, 1, "Số bản ghi Chắc chắn nhưng sai (mục tiêu 0)").font = Font(
        bold=True
    )
    # Ghi con số
    _ghi_o(ws5, 2, 2, len(thong_ke["chac_chan_sai"]))
    # Tiêu đề danh sách chi tiết
    _ghi_tieu_de(ws5, 4, ["STT", "Tên file", "Nguồn", "Trường sai (không kèm giá trị)"])
    # Dòng ghi chi tiết
    hang5 = 5
    # Nếu không có bản ghi nào sai thì ghi rõ đạt mục tiêu
    if not thong_ke["chac_chan_sai"]:
        # Ghi thông báo không có
        _ghi_o(ws5, hang5, 1, "Không có bản ghi Chắc chắn nào sai so với labels.csv.")
    # Nếu có thì liệt kê từng bản ghi, chỉ tên file + nguồn + tên trường sai
    for stt, muc in enumerate(thong_ke["chac_chan_sai"], start=1):
        # Ghi số thứ tự
        _ghi_o(ws5, hang5, 1, stt)
        # Ghi tên file
        _ghi_o(ws5, hang5, 2, muc["ten_file"])
        # Ghi nguồn
        _ghi_o(ws5, hang5, 3, muc["nguon"])
        # Ghi tên trường sai
        _ghi_o(ws5, hang5, 4, ", ".join(muc["truong_sai"]))
        # Xuống dòng
        hang5 += 1
    # Căn độ rộng cột
    _can_do_rong(ws5)

    # Đảm bảo thư mục đầu ra tồn tại
    duong_dan_xuat = Path(duong_dan_xuat)
    # Tạo thư mục cha nếu chưa có
    duong_dan_xuat.parent.mkdir(parents=True, exist_ok=True)
    # Lưu workbook ra file
    wb.save(duong_dan_xuat)
    # Trả về đường dẫn file đã lưu
    return duong_dan_xuat


# Hàm in một bảng văn bản căn cột ra màn hình terminal
def _in_bang(tieu_de, cac_dong):
    """In bảng dạng văn bản với cột tự căn theo nội dung."""
    # Tính độ rộng từng cột = max độ dài tiêu đề và các ô
    do_rong = [len(str(cot)) for cot in tieu_de]
    # Duyệt các dòng để cập nhật độ rộng
    for dong in cac_dong:
        # Duyệt từng ô trong dòng
        for chi_so, gia_tri in enumerate(dong):
            # Cập nhật độ rộng lớn nhất
            do_rong[chi_so] = max(do_rong[chi_so], len(str(gia_tri)))
    # Ghép một dòng theo độ rộng cột
    def _dinh_dang(dong):
        """Trả chuỗi một dòng đã căn cột."""
        # Căn trái từng ô rồi nối bằng khoảng trắng
        return " | ".join(
            str(gia_tri).ljust(do_rong[chi_so])
            for chi_so, gia_tri in enumerate(dong)
        )
    # In đường phân cách
    print("-+-".join("-" * rong for rong in do_rong))
    # In tiêu đề bảng
    print(_dinh_dang(tieu_de))
    # In đường phân cách dưới tiêu đề
    print("-+-".join("-" * rong for rong in do_rong))
    # In từng dòng dữ liệu
    for dong in cac_dong:
        # In dòng đã căn cột
        print(_dinh_dang(dong))
    # In đường phân cách cuối bảng
    print("-+-".join("-" * rong for rong in do_rong))


# Hàm in toàn bộ báo cáo tóm tắt ra màn hình terminal
def in_bao_cao(ket_qua_anh, thong_ke, tong_thoi_gian, duong_dan_excel=None):
    """In báo cáo terminal; không in bất kỳ giá trị dữ liệu thô nào."""
    # Đường phân cách dài
    duong = "=" * 78
    # In đường phân cách trên
    print(duong)
    # Tiêu đề báo cáo
    print("BÁO CÁO CHẠY TOÀN BỘ ẢNH MẪU (G10.04)")
    # In câu miễn trừ bắt buộc ngay đầu báo cáo
    print(f"LƯU Ý: {MIEN_TRU}.")
    # In đường phân cách
    print(duong)
    # In chỉ số ưu tiên: số bản ghi Chắc chắn nhưng sai
    print(
        "Số bản ghi Chắc chắn nhưng sai (so với labels.csv, mục tiêu 0): "
        f"{len(thong_ke['chac_chan_sai'])}"
    )
    # In thêm số bản ghi Chắc chắn nhưng thiếu trường nhãn (tham khảo)
    print(
        "Số bản ghi Chắc chắn nhưng thiếu trường nhãn (tham khảo): "
        f"{len(thong_ke['chac_chan_thieu'])}"
    )
    # Nếu có bản ghi Chắc chắn nhưng sai thì cảnh báo rõ và liệt kê
    if thong_ke["chac_chan_sai"]:
        # In cảnh báo nổi bật
        print("!!! CẢNH BÁO: CÓ BẢN GHI CHẮC CHẮN NHƯNG SAI SO VỚI LABELS.CSV !!!")
        # In hướng dẫn báo ngay cho người dùng, không tự sửa code
        print("Vui lòng báo ngay cho người dùng; script KHÔNG tự sửa code.")
        # Duyệt từng bản ghi sai để liệt kê (chỉ tên file, nguồn, tên trường sai)
        for muc in thong_ke["chac_chan_sai"]:
            # In tên file, nguồn và danh sách trường sai, không kèm giá trị
            print(
                f"  - {muc['ten_file']} | nguồn={muc['nguon']} | "
                f"trường sai: {', '.join(muc['truong_sai'])}"
            )
    # Nếu chỉ có bản ghi Chắc chắn nhưng thiếu thì liệt kê tham khảo
    for muc in thong_ke["chac_chan_thieu"]:
        # In tên file, nguồn và trường thiếu (không kèm giá trị)
        print(
            f"  (tham khảo) {muc['ten_file']} | nguồn={muc['nguon']} | "
            f"trường thiếu: {', '.join(muc['truong_thieu'])}"
        )
    # Dòng trống ngăn cách
    print()
    # Tiêu đề bảng kết quả theo nhóm
    print("KẾT QUẢ THEO NHÓM:")
    # Tổng số ảnh
    tong_so_anh = len(ket_qua_anh)
    # Duyệt 3 nhóm để in số ảnh và tỉ lệ
    for nhom in CAC_NHOM_KET_QUA:
        # Số ảnh của nhóm
        so_anh = thong_ke["dem_nhom"].get(nhom, 0)
        # In tên nhóm, số ảnh, tỉ lệ
        print(f"  - {TEN_NHOM.get(nhom, nhom)}: {_ti_le(so_anh, tong_so_anh)}")
    # Dòng trống ngăn cách
    print()
    # Tiêu đề bảng từng ảnh
    print("TỪNG ẢNH (nhóm nhận, nguồn, lý do, thời gian, số trường đúng):")
    # Chuẩn bị các dòng bảng từng ảnh
    cac_dong = []
    # Duyệt kết quả từng ảnh theo thứ tự chạy
    for stt, anh in enumerate(ket_qua_anh, start=1):
        # Thêm một dòng với thông tin không chứa giá trị dữ liệu
        cac_dong.append(
            [
                stt,
                anh["ten_file"],
                anh["nhom_mau"],
                anh["ten_nhom"],
                anh["nguon"],
                anh["ly_do"] or "-",
                f"{anh['thoi_gian']:.2f}",
                f"{anh['so_dung']}/{anh['so_ap_dung']}",
            ]
        )
    # In bảng từng ảnh
    _in_bang(
        [
            "STT",
            "Tên file",
            "Nhóm mẫu",
            "Vào nhóm",
            "Nguồn",
            "Mã lý do",
            "Giây",
            "Đúng/Tổng",
        ],
        cac_dong,
    )
    # Dòng trống ngăn cách
    print()
    # Tiêu đề phần tỉ lệ đúng
    print("TỈ LỆ ĐÚNG THEO NGUỒN (QR / OCR) VÀ TỔNG THỂ:")
    # Duyệt phạm vi tổng thể, QR, OCR
    for mau, nhan in (("tong", "Tổng thể"), ("qr", "Nguồn QR"), ("ocr", "Nguồn OCR")):
        # Bộ đếm trường của phạm vi
        tk = thong_ke["thong_ke_truong"][mau]
        # Số bản ghi của phạm vi
        so_ban_ghi = thong_ke["tong_ban_ghi_theo_mau"][mau]
        # Số bản ghi đúng hoàn toàn
        hoan_toan = thong_ke["dung_hoan_toan"][mau]
        # In tỉ lệ trường đúng
        print(f"  - {nhan}: {so_ban_ghi} ảnh")
        # In dòng tỉ lệ đúng từng trường
        print(
            "      Trường đúng: "
            f"{_ti_le(tk['dung'], tk['ap_dung'])} | "
            "Bản ghi đúng hoàn toàn: "
            f"{_ti_le(hoan_toan, so_ban_ghi)}"
        )
        # In số trường sai và thiếu để thấy rõ nguồn nào hay lệch
        print(
            f"      Trường sai: {tk['sai']} | Trường thiếu: {tk['thieu']}"
        )
    # Dòng trống ngăn cách
    print()
    # Tiêu đề phần thời gian
    print("THỜI GIAN XỬ LÝ:")
    # Duyệt các nguồn có trong lần chạy
    for nguon, tg in sorted(thong_ke["thoi_gian_nguon"].items()):
        # Thời gian trung bình mỗi ảnh của nguồn
        trung_binh = tg["tong"] / tg["so_anh"] if tg["so_anh"] else 0.0
        # In tổng, trung bình, nhanh nhất, chậm nhất của nguồn
        print(
            f"  - {nguon}: {tg['so_anh']} ảnh | tổng {tg['tong']:.2f}s | "
            f"TB {trung_binh:.2f}s | nhanh nhất {tg['nho_nhat']:.2f}s | "
            f"chậm nhất {tg['lon_nhat']:.2f}s"
        )
    # In tổng thời gian cả lô
    print(
        f"  - Tổng toàn bộ: {tong_thoi_gian:.2f}s cho {tong_so_anh} ảnh | "
        f"TB {tong_thoi_gian / tong_so_anh:.2f}s/ảnh"
        if tong_so_anh
        else "  - Tổng toàn bộ: 0.00s cho 0 ảnh"
    )
    # Dòng trống ngăn cách
    print()
    # Tiêu đề phần tần suất mã lý do
    print("TẦN SUẤT MÃ LÝ DO:")
    # Nếu không có mã lý do nào
    if not thong_ke["tan_suat_ly_do"]:
        # In thông báo không có
        print("  (không có mã lý do nào)")
    # Duyệt mã lý do theo thứ tự mã
    for ma, so_lan in sorted(thong_ke["tan_suat_ly_do"].items()):
        # In mã và số lần xuất hiện
        print(f"  - {ma}: {so_lan} lần")
    # Nếu có tạo file Excel thì in đường dẫn file
    if duong_dan_excel is not None:
        # Đường dẫn tương đối cho gọn nếu nằm trong dự án
        try:
            # Thử lấy đường dẫn tương đối theo thư mục gốc dự án
            duong_hien_thi = Path(duong_dan_excel).resolve().relative_to(GOC_DU_AN)
        # Nếu nằm ngoài dự án thì dùng đường dẫn đầy đủ
        except Exception:
            # Dùng đường dẫn gốc
            duong_hien_thi = Path(duong_dan_excel).resolve()
        # In thông báo đã xuất Excel
        print(f"\nĐã xuất báo cáo Excel: {duong_hien_thi}")
    # In lại câu miễn trừ ở cuối báo cáo
    print(f"LƯU Ý: {MIEN_TRU}.")


# Hàm chính điều phối toàn bộ script, trả mã thoát tiến trình
def main():
    """Đọc nhãn, chạy toàn bộ ảnh mẫu, in báo cáo và xuất Excel."""
    # Đọc file nhãn labels.csv
    cac_dong_nhan = doc_nhan()
    # Thiếu hoặc lỗi đọc labels.csv thì báo và dừng an toàn
    if not cac_dong_nhan:
        # In thông báo lỗi rõ ràng
        print(f"LỖI: không đọc được file nhãn {DUONG_DAN_NHAN}")
        # Trả mã thoát lỗi
        return 1
    # Kiểm tra các file ảnh mẫu có tồn tại đủ không
    thieu_file = [
        dong["ten_file"].strip()
        for dong in cac_dong_nhan
        if not (THU_MUC_MAU / dong["ten_file"].strip()).is_file()
    ]
    # Nếu thiếu ảnh thì báo danh sách thiếu và dừng
    if thieu_file:
        # In số file thiếu
        print(f"LỖI: thiếu {len(thieu_file)} ảnh mẫu so với labels.csv:")
        # Duyệt từng file thiếu để in tên
        for ten_file in thieu_file:
            # In tên file thiếu (không phải dữ liệu nhạy cảm)
            print(f"  - {ten_file}")
        # Trả mã thoát lỗi
        return 1
    # Cảnh báo nếu số dòng nhãn không đúng 30 như mô tả
    if len(cac_dong_nhan) != 30:
        # In lưu ý nhưng vẫn chạy để không chặn khi bộ mẫu thay đổi
        print(
            f"LƯU Ý: labels.csv có {len(cac_dong_nhan)} ảnh, "
            "không phải 30 ảnh như mô tả G10.04."
        )
    # Chạy pipeline trên toàn bộ ảnh; bọc lỗi để không in traceback chứa dữ liệu
    try:
        # Chạy và nhận kết quả từng ảnh + tổng thời gian
        ket_qua_anh, tong_thoi_gian = chay_toan_bo(cac_dong_nhan)
    # Lỗi bất ngờ khi chạy pipeline
    except Exception as loi:
        # Chỉ in loại lỗi, không in dữ liệu ảnh
        print(f"LỖI: chạy pipeline thất bại ({type(loi).__name__}).")
        # Trả mã thoát lỗi
        return 1
    # Nếu không có kết quả ảnh nào thì báo lỗi
    if not ket_qua_anh:
        # In thông báo
        print("LỖI: không có ảnh nào được xử lý xong.")
        # Trả mã thoát lỗi
        return 1
    # Tổng hợp thống kê từ kết quả từng ảnh
    thong_ke = tong_hop_thong_ke(ket_qua_anh)
    # Đặt tên file Excel theo thời điểm chạy
    ten_excel = f"thu_toan_bo_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    # Đường dẫn file Excel trong thư mục output/
    duong_dan_excel = THU_MUC_OUTPUT / ten_excel
    # Biến lưu đường dẫn Excel thực tế tạo được
    excel_da_tao = None
    # Bọc lỗi khi tạo Excel để vẫn in báo cáo terminal
    try:
        # Tạo file Excel báo cáo
        excel_da_tao = tao_file_excel(
            ket_qua_anh, thong_ke, tong_thoi_gian, duong_dan_excel
        )
    # Lỗi khi ghi Excel (ví dụ file đang mở hoặc thiếu quyền)
    except Exception as loi:
        # In cảnh báo loại lỗi, không in dữ liệu
        print(f"CẢNH BÁO: không ghi được file Excel ({type(loi).__name__}).")
    # In báo cáo đầy đủ ra màn hình
    in_bao_cao(ket_qua_anh, thong_ke, tong_thoi_gian, excel_da_tao)
    # Nếu tạo Excel thất bại thì trả mã lỗi để người dùng biết
    if excel_da_tao is None:
        # Trả mã thoát lỗi
        return 1
    # Thành công
    return 0


# Chỉ chạy hàm chính khi gọi file trực tiếp
if __name__ == "__main__":
    # Thoát với mã trả về của main
    raise SystemExit(main())
