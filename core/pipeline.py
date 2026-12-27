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

import re
import unicodedata
from pathlib import Path
from typing import Optional

from config import CAU_HINH, DINH_DANG_ANH_CHO_PHEP, DUNG_LUONG_TOI_DA_BYTE
from core.ai_client import chuan_hoa_bang_ai, dat_lai_bo_dem_ai
from core.classifier import phat_hien_trung, phan_loai, thu_thap_ly_do
from core.image_io import doc_anh
from core.logger import cau_hinh_logger
from core.models import BanGhi, tao_ly_do
from core.normalize import chuan_hoa_gioi_tinh, chuan_hoa_ho_ten
from core.ocr import lay_canh_bao_ocr, ocr_anh, sap_xep_dong, tach_truong_tu_ocr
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

# 3 nhóm kết quả theo đúng thứ tự hiển thị
CAC_NHOM = ("chac_chan", "can_xem_lai", "chua_ro")

# Câu thông báo chuẩn cho 3 mã lỗi cứng do pipeline tạo
THONG_BAO_L02 = "Không đọc được giấy tờ trong ảnh"
THONG_BAO_L03 = "File hỏng, sai định dạng hoặc quá 5 MB"
THONG_BAO_L13 = "Lỗi xử lý ảnh, hãy thử lại hoặc nhập tay"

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
def _tao_ban_ghi_loi(ten_file: str, ma_loi: str) -> BanGhi:
    """Trả BanGhi chua_ro chỉ gồm tên file và đúng một lý do ma_loi (truong=None)."""
    # Bảng thông báo ứng với 3 mã lỗi pipeline tự tạo
    bang_thong_bao = {
        "L02": THONG_BAO_L02,
        "L03": THONG_BAO_L03,
        "L13": THONG_BAO_L13,
    }
    # Lấy câu thông báo chuẩn; mã lạ mặc định dùng L13
    thong_bao = bang_thong_bao.get(ma_loi, THONG_BAO_L13)
    # Tạo bản ghi với trạng thái chua_ro và lý do tương ứng
    return BanGhi(
        ten_file=ten_file,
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


# Kiểm tra bản ghi có ít nhất một trong 8 trường CCCD có dữ liệu hay không
def _co_truong_cccd(ban_ghi: BanGhi) -> bool:
    """Trả True nếu bản ghi có ít nhất một trường CCCD khác rỗng."""
    # Duyệt lần lượt 8 trường dữ liệu CCCD
    for ten_truong in TRUONG_CCCD:
        # Nếu một trường có dữ liệu thì dừng ngay
        if _co_gia_tri(getattr(ban_ghi, ten_truong, None)):
            # Có ít nhất một trường đọc được
            return True
    # Không trường nào có dữ liệu
    return False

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
    gioi_tinh, _ly_do_gioi_tinh = chuan_hoa_gioi_tinh(getattr(ban_ghi, "gioi_tinh", None))
    # Gán giới tính đã chuẩn hóa
    ban_ghi.gioi_tinh = gioi_tinh
    # --- họ tên: viết hoa đầu mỗi từ, giữ dấu tiếng Việt ---
    ho_ten, _ly_do_ho_ten = chuan_hoa_ho_ten(getattr(ban_ghi, "ho_ten", None))
    # Gán họ tên đã chuẩn hóa
    ban_ghi.ho_ten = ho_ten
    # --- các trường chữ khác: chỉ chuẩn hóa NFC/khoảng trắng ---
    for ten_truong in ("que_quan", "noi_thuong_tru"):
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
        # Tách các trường CCCD từ dòng OCR bằng nhãn + regex
        ban_ghi_ocr = tach_truong_tu_ocr(cac_dong, ten_file)
    # Bắt lỗi bất ngờ khi tách trường
    except Exception as loi:
        # Ghi log ngắn gọn
        _ghi_log_loi(ten_file, loi)
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # tach_truong_tu_ocr trả None/sai kiểu là lỗi hệ thống
    if not isinstance(ban_ghi_ocr, BanGhi):
        # Ghi log ngắn gọn, không kèm tên file (G11.01)
        cau_hinh_logger().warning("Không tạo được bản ghi OCR")
        # Trả L13
        return None, canh_bao_anh, canh_bao_ocr, "", "L13"
    # Đảm bảo nguồn dữ liệu OCR đúng quy ước
    ban_ghi_ocr.nguon = "ocr"
    # Trả bản ghi OCR cùng cảnh báo và văn bản cho bước chọn AI/OCR
    return ban_ghi_ocr, canh_bao_anh, canh_bao_ocr, van_ban_ocr, None

# Hàm lõi xử lý một ảnh (không tự đặt lại bộ đếm AI để dùng chung cho cả lô)
def _process_file_core(
    duong_dan,
    cau_hinh: Optional[dict] = None,
    dung_ai: bool = False,
) -> BanGhi:
    """Xử lý một ảnh theo quy trình mục 6; mọi lỗi bất ngờ trả BanGhi L13."""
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
    # Bọc toàn bộ phần xử lý còn lại để mọi lỗi bất ngờ đều trả L13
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
        # --- Bước 1: đánh giá chất lượng ảnh gốc ---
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
        # Chỉ gọi AI khi người gọi bật rõ ràng dung_ai=True
        if dung_ai:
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
            # Trả bản ghi chua_ro kèm L02
            return _tao_ban_ghi_loi(ten_file, "L02")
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


# G7.11: xử lý nhiều ảnh, gọi callback tiến độ, gắn L10 cả lô rồi gom 3 nhóm
def process_nhieu(
    danh_sach_duong_dan,
    callback_tien_do=None,
    cau_hinh: Optional[dict] = None,
    dung_ai: bool = False,
) -> dict:
    """Xử lý tuần tự nhiều ảnh và trả dict 3 danh sách BanGhi theo nhóm.

    - callback_tien_do(da_xong, tong_so, ban_ghi) được gọi sau mỗi ảnh; lỗi
      callback bị bỏ qua để không làm hỏng cả lô.
    - dung_ai=True: đặt lại bộ đếm AI một lần cho cả lô, mỗi ảnh dùng AI khi
      nguồn không phải QR; AI lỗi thì quay về OCR.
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
    # Tổng số ảnh cần xử lý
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
    # Danh sách tất cả bản ghi theo thứ tự ảnh đầu vào
    tat_ca: list[BanGhi] = []
    # Duyệt từng đường dẫn theo thứ tự
    for vi_tri, duong_dan in enumerate(danh_sach, start=1):
        # Bọc riêng từng ảnh để lỗi bất ngờ không dừng cả lô
        try:
            # Xử lý một ảnh bằng hàm lõi (không đặt lại bộ đếm AI)
            ban_ghi = _process_file_core(duong_dan, cau_hinh=cau_hinh, dung_ai=dung_ai)
        # Lỗi bất ngờ ngoài dự phòng -> tạo bản ghi chua_ro + L13
        except Exception as loi:
            # Lấy tên file an toàn
            try:
                # Lấy tên file từ đường dẫn
                ten_file = Path(duong_dan).name
            # Đường dẫn lỗi thì dùng chuỗi rỗng
            except Exception:
                # Tên file rỗng
                ten_file = ""
            # Ghi log ngắn gọn
            _ghi_log_loi(ten_file, loi)
            # Tạo bản ghi chua_ro kèm L13
            ban_ghi = _tao_ban_ghi_loi(ten_file, "L13")
        # Lưu bản ghi theo thứ tự
        tat_ca.append(ban_ghi)
        # Gọi callback tiến độ nếu có
        if callback_tien_do is not None:
            # Bọc try/except: callback lỗi thì bỏ qua, không làm hỏng lô
            try:
                # Truyền (số đã xong, tổng số, bản ghi vừa xử lý)
                callback_tien_do(vi_tri, tong_so, ban_ghi)
            # Bỏ qua mọi lỗi của callback
            except Exception as loi:
                # Ghi log ngắn gọn (chỉ loại lỗi)
                cau_hinh_logger().warning(
                    "Lỗi callback tiến độ: %s", type(loi).__name__
                )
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
