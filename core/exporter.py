# -*- coding: utf-8 -*-
"""Xuất kết quả kiểm tra CCCD ra file Excel .xlsx (G9.01–G9.04), CSV (G9.05) và bytes trong bộ nhớ (G9.06).

File Excel luôn có 4 sheet theo thứ tự:
1. "Tổng hợp": số lượng mỗi nhóm (Chắc chắn, Cần xem lại, Chưa rõ) và Tổng cộng.
2. "Chắc chắn", "Cần xem lại", "Chưa rõ": dữ liệu từng bản ghi.

File CSV dùng UTF-8-SIG (có BOM) và dấu phân cách ";" để Excel mở đúng
tiếng Việt; các ô bắt đầu bằng =, +, -, @ được thêm một dấu cách ở đầu
để không bị hiểu nhầm là công thức.

Quy ước dữ liệu:
- Mọi ô dữ liệu ở 3 sheet nhóm đều được ép kiểu chuỗi (data_type "s",
  number_format "@") để giữ số 0 đầu của số CCCD, giữ ngày dạng dd/mm/yyyy và
  không để chuỗi bắt đầu bằng =, +, -, @ bị Excel hiểu thành công thức.
- Sheet Tổng hợp ghi số thật (không dùng công thức), kể cả dòng Tổng cộng.

Cách chạy thử (offline, dữ liệu giả, không gọi mạng):
    .\\venv\\Scripts\\python.exe -X utf8 core\\exporter.py

Kết quả mong đợi: in thông tin file mẫu đã tạo trong thư mục output/
(không in dữ liệu cá nhân thật vì toàn bộ là dữ liệu giả).
"""

# Thư viện chuẩn: datetime để đặt tên file mặc định, Path để xử lý đường dẫn
from datetime import datetime
# io để tạo file Excel/CSV trong bộ nhớ khi giao diện tải xuống
import io
from pathlib import Path
# Cho phép chạy trực tiếp file này mà vẫn import được config.py
import sys
# Kiểu dữ liệu tùy chọn cho chữ ký hàm
from typing import Optional

# Khi chạy trực tiếp file này, thêm thư mục gốc dự án vào sys.path
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# openpyxl tạo và định dạng file Excel .xlsx (đã có sẵn trong requirements.txt)
from openpyxl import Workbook
# Các đối tượng định dạng ô: căn lề, phông chữ, màu nền
from openpyxl.styles import Alignment, Font, PatternFill
# Đổi số thứ tự cột (1, 2, ...) sang chữ cái cột (A, B, ...)
from openpyxl.utils import get_column_letter
# pandas tạo nội dung CSV ổn định (đã có sẵn trong requirements.txt)
import pandas as pd

# Tên hiển thị tiếng Việt của 3 nhóm lấy từ config.py để thống nhất toàn ứng dụng
from config import TEN_NHOM
# G13: nhãn loại giấy tờ và hàm chuẩn hóa mã loại giấy tờ
from core.models import NHAN_LOAI_GIAY_TO, chuan_hoa_loai_giay_to

# Tên sheet tổng hợp (3 sheet còn lại dùng đúng TEN_NHOM)
TEN_SHEET_TONG_HOP = "Tổng hợp"

# Hai cột của sheet Tổng hợp
TEN_COT_TONG_HOP = ("Nhóm", "Số lượng")

# Nhãn dòng tổng số lượng ở cuối sheet Tổng hợp
NHAN_TONG_CONG = "Tổng cộng"

# Tên các cột dữ liệu bổ sung dùng ở các sheet nhóm
TEN_COT_TEN_FILE = "Tên file ảnh gốc"
TEN_COT_NGUON = "Nguồn dữ liệu"
TEN_COT_LY_DO = "Lý do cần kiểm tra"

# Ánh xạ khóa trường của BanGhi sang tiêu đề cột tiếng Việt có dấu (giữ đúng thứ tự)
CAC_COT_DU_LIEU = (
    # G13: loại giấy tờ (CCCD/Hộ chiếu/Giấy phép lái xe)
    ("loai_giay_to", "Loại giấy tờ"),
    # Số CCCD luôn là chuỗi 12 chữ số, không được để Excel đổi thành số
    ("so_cccd", "Số CCCD"),
    # Họ và tên đầy đủ trên thẻ
    ("ho_ten", "Họ và tên"),
    # Ngày sinh dạng chuỗi dd/mm/yyyy
    ("ngay_sinh", "Ngày sinh"),
    # Giới tính: Nam hoặc Nữ
    ("gioi_tinh", "Giới tính"),
    # Quê quán
    ("que_quan", "Quê quán"),
    # Nơi thường trú
    ("noi_thuong_tru", "Nơi thường trú"),
    # Ngày cấp dạng chuỗi dd/mm/yyyy
    ("ngay_cap", "Ngày cấp"),
    # Ngày hết hạn dạng chuỗi dd/mm/yyyy
    ("ngay_het_han", "Ngày hết hạn"),
    # G13.03: trường riêng hộ chiếu
    ("so_ho_chieu", "Số hộ chiếu"),
    ("quoc_tich", "Quốc tịch"),
    ("nuoc_cap", "Nước cấp"),
    ("so_ca_nhan", "Số cá nhân"),
    # G13.04: trường riêng giấy phép lái xe
    ("so_giay_phep", "Số giấy phép"),
    ("hang", "Hạng"),
)

# Đổi giá trị trường nguồn của bản ghi sang nhãn tiếng Việt hiển thị trên Excel
NGUON_HIEN_THI = {
    # Dữ liệu đọc từ mã QR
    "qr": "QR",
    # Dữ liệu đọc từ OCR
    "ocr": "OCR",
    # Dữ liệu người dùng nhập tay
    "tay": "Nhập tay",
    # Dữ liệu do AI chuẩn hóa (nếu sau này dùng)
    "ai": "AI",
}

# Màu nền dòng tiêu đề: xanh dương cùng tông với giao diện ứng dụng
MAU_TIEU_DE = "FF5B9BD5"
# Màu chữ dòng tiêu đề: trắng
MAU_CHU_TIEU_DE = "FFFFFFFF"
# Màu nền vàng nhạt cho các dòng dữ liệu sheet Cần xem lại
MAU_NEN_CAN_XEM_LAI = "FFFFF8E1"
# Màu nền đỏ nhạt cho các dòng dữ liệu sheet Chưa rõ
MAU_NEN_CHUA_RO = "FFFDECEA"

# Độ rộng cột nhỏ nhất (ký tự) để tiêu đề ngắn vẫn dễ đọc
DO_RONG_COT_TOI_THIEU = 10
# Độ rộng cột lớn nhất (ký tự) để cột lý do dài không chiếm hết màn hình
DO_RONG_COT_TOI_DA = 50
# Khoảng trống cộng thêm khi tính độ rộng cột theo nội dung dài nhất
KHOANG_CONG_DO_RONG = 2
# Chiều cao dòng tiêu đề (point) để chữ căn giữa cân đối
CHIEU_CAO_DONG_TIEU_DE = 24

# Thư mục mặc định chứa file xuất (đã nằm trong git ignore của dự án)
THU_MUC_DAU_RA_MAC_DINH = "output"

# Dấu phân cách cột của file CSV: chấm phẩy để Excel tiếng Việt nhận đúng cột
DAU_PHAN_CACH_CSV = ";"
# Tên cột Nhóm ở đầu file CSV để người nhận biết bản ghi thuộc nhóm nào
TEN_COT_NHOM_CSV = "Nhóm"
# Các ký tự đầu ô dễ bị Excel hiểu là công thức khi mở CSV trực tiếp
KY_TU_CONG_THUC_CSV = ("=", "+", "-", "@")
# Thứ tự tiêu đề cột CSV: Nhóm, 8 trường dữ liệu, tên file gốc, nguồn, lý do
TIEU_DE_COT_CSV = (
    TEN_COT_NHOM_CSV,
    *(ten for _, ten in CAC_COT_DU_LIEU),
    TEN_COT_TEN_FILE,
    TEN_COT_NGUON,
    TEN_COT_LY_DO,
)
# Đổi trạng thái kỹ thuật của bản ghi sang tên nhóm tiếng Việt cho cột Nhóm
NHAN_NHOM_THEO_TRANG_THAI = {
    # Nhóm đã được xác nhận chắc chắn
    "chac_chan": TEN_NHOM["chac_chan"],
    # Nhóm cần người dùng xem lại
    "can_xem_lai": TEN_NHOM["can_xem_lai"],
    # Nhóm chưa đủ dữ liệu để kết luận
    "chua_ro": TEN_NHOM["chua_ro"],
}


# Lấy giá trị một trường từ BanGhi hoặc dict (nếu thiếu thì trả None)
def _lay_gia_tri(ban_ghi, khoa):
    """Đọc thuộc tính của BanGhi hoặc khóa của dict một cách an toàn."""
    # Với dict thì lấy theo khóa, thiếu khóa trả None
    if isinstance(ban_ghi, dict):
        # Dùng get để không lỗi khi thiếu khóa
        return ban_ghi.get(khoa)
    # Với đối tượng BanGhi thì đọc thuộc tính, thiếu thuộc tính trả None
    return getattr(ban_ghi, khoa, None)


# Chỉ giữ các phần tử hợp lệ (dict hoặc đối tượng có ten_file) trong danh sách
def _loc_danh_sach(danh_sach):
    """Trả list hợp lệ từ tham số đầu vào; None/sai kiểu coi như rỗng."""
    # Chỉ chấp nhận list hoặc tuple, kiểu khác coi như danh sách rỗng
    if not isinstance(danh_sach, (list, tuple)):
        # Không có dữ liệu để xuất
        return []
    # Danh sách kết quả sau khi lọc
    ket_qua = []
    # Duyệt từng phần tử để lọc bỏ phần tử không hợp lệ
    for muc in danh_sach:
        # Nhận dict hoặc đối tượng có thuộc tính ten_file (như BanGhi)
        if isinstance(muc, dict) or hasattr(muc, "ten_file"):
            # Giữ lại phần tử hợp lệ
            ket_qua.append(muc)
    # Trả về danh sách đã lọc
    return ket_qua


# Đổi giá trị trường nguồn ("qr", "ocr", "tay", "ai") sang nhãn tiếng Việt
def _hien_thi_nguon(ban_ghi):
    """Trả nhãn Nguồn dữ liệu (QR, OCR, Nhập tay, AI) hoặc chuỗi rỗng."""
    # Đọc trường nguồn của bản ghi
    nguon = _lay_gia_tri(ban_ghi, "nguon")
    # Thiếu nguồn thì để trống thay vì in None
    if nguon is None:
        # Không có thông tin nguồn
        return ""
    # Chuẩn hóa chữ thường và bỏ khoảng trắng thừa để so khớp
    khoa = str(nguon).strip().lower()
    # Tra bảng ánh xạ, giá trị lạ thì để trống an toàn
    return NGUON_HIEN_THI.get(khoa, "")


# Lấy tên file ảnh gốc: ưu tiên bảng ánh xạ tên file tạm -> tên gốc nếu có
def _lay_ten_file_goc(ban_ghi, bang_ten_goc=None):
    """Trả tên file gốc để ghi vào cột 'Tên file ảnh gốc'."""
    # Đọc tên file đang lưu trên bản ghi
    ten_file = _lay_gia_tri(ban_ghi, "ten_file")
    # Thiếu tên file thì trả chuỗi rỗng
    if ten_file is None:
        # Không có tên file để hiển thị
        return ""
    # Ép về chuỗi để ghi Excel ổn định
    ten_file = str(ten_file)
    # Chỉ tra bảng ánh xạ khi người gọi truyền dict hợp lệ
    if isinstance(bang_ten_goc, dict):
        # Thử tra đúng nguyên tên file (thường là tên file tạm dạng basename)
        ten_goc = bang_ten_goc.get(ten_file)
        # Nếu không khớp nguyên chuỗi thì thử tra theo phần tên file cuối cùng
        if ten_goc is None:
            # Lấy phần tên file sau dấu gạch chéo (nếu đường dẫn có thư mục)
            ten_goc = bang_ten_goc.get(Path(ten_file).name)
        # Có tên gốc trong bảng ánh xạ thì dùng tên gốc
        if ten_goc is not None:
            # Ép về chuỗi để ghi Excel
            return str(ten_goc)
    # Không có bảng ánh xạ hoặc không tìm thấy thì dùng chính ten_file
    return ten_file


# Nối các lý do cần kiểm tra bằng dấu chấm phẩy, bỏ câu rỗng và câu trùng
def _ghep_ly_do(ban_ghi):
    """Trả chuỗi các câu lý do tiếng Việt, ví dụ 'Lý do A; Lý do B'."""
    # Đọc danh sách lý do của bản ghi
    ds_ly_do = _lay_gia_tri(ban_ghi, "ly_do")
    # Không phải list/tuple thì coi như không có lý do
    if not isinstance(ds_ly_do, (list, tuple)):
        # Không có lý do để nối
        return ""
    # Danh sách câu lý do sau khi làm sạch, giữ nguyên thứ tự xuất hiện
    ds_cau = []
    # Duyệt từng lý do (mỗi lý do chuẩn là dict 3 khóa ma/truong/thong_bao)
    for ly_do in ds_ly_do:
        # Lấy câu thông báo tiếng Việt tùy theo kiểu phần tử
        if isinstance(ly_do, dict):
            # Lý do chuẩn dạng dict: lấy khóa thong_bao
            cau = ly_do.get("thong_bao")
        elif isinstance(ly_do, str):
            # Chấp nhận cả chuỗi thuần để tương thích dữ liệu cũ
            cau = ly_do
        else:
            # Đối tượng khác: thử đọc thuộc tính thong_bao
            cau = getattr(ly_do, "thong_bao", None)
        # Bỏ qua lý do không có câu thông báo
        if cau is None:
            # Sang lý do kế tiếp
            continue
        # Ép về chuỗi và bỏ khoảng trắng thừa ở hai đầu
        cau = str(cau).strip()
        # Chỉ thêm câu không rỗng và chưa xuất hiện để tránh lặp
        if cau and cau not in ds_cau:
            # Thêm câu vào danh sách kết quả
            ds_cau.append(cau)
    # Nối các câu bằng dấu chấm phẩy và khoảng trắng đúng yêu cầu G9.02
    return "; ".join(ds_cau)


# Tạo danh sách giá trị dữ liệu của một bản ghi dùng chung cho Excel và CSV
def _tao_gia_tri_du_lieu(ban_ghi, bang_ten_goc=None, co_ly_do=False):
    """Trả list dữ liệu các cột (loại giấy tờ + trường), tên file gốc, nguồn, lý do."""
    # Danh sách giá trị theo đúng thứ tự cột dữ liệu
    ds_gia_tri = []
    # Lấy giá trị các cột dữ liệu của CCCD/hộ chiếu/GPLX
    for khoa, _ in CAC_COT_DU_LIEU:
        # Cột loại giấy tờ hiển thị nhãn tiếng Việt thay cho mã kỹ thuật
        if khoa == "loai_giay_to":
            # Chuẩn hóa mã loại giấy tờ (thiếu/lạ quay về CCCD)
            ma_loai = chuan_hoa_loai_giay_to(_lay_gia_tri(ban_ghi, khoa))
            # Thêm nhãn tiếng Việt tương ứng
            ds_gia_tri.append(NHAN_LOAI_GIAY_TO.get(ma_loai, "CCCD"))
            # Sang cột kế tiếp
            continue
        # Đọc giá trị trường tương ứng từ BanGhi hoặc dict
        ds_gia_tri.append(_lay_gia_tri(ban_ghi, khoa))
    # Thêm tên file ảnh gốc (dùng bảng ánh xạ nếu có)
    ds_gia_tri.append(_lay_ten_file_goc(ban_ghi, bang_ten_goc))
    # Thêm nhãn nguồn dữ liệu (QR, OCR, Nhập tay hoặc AI)
    ds_gia_tri.append(_hien_thi_nguon(ban_ghi))
    # Chỉ thêm cột lý do cho hai sheet Cần xem lại và Chưa rõ hoặc file CSV
    if co_ly_do:
        # Nối các lý do bằng dấu chấm phẩy
        ds_gia_tri.append(_ghep_ly_do(ban_ghi))
    # Trả về danh sách giá trị của dòng
    return ds_gia_tri


# Đổi trạng thái của bản ghi sang tên nhóm tiếng Việt cho cột Nhóm của CSV
def _hien_thi_nhom(ban_ghi, ten_nhom_mac_dinh=None):
    """Trả tên nhóm tiếng Việt; thiếu trạng thái thì dùng tên nhóm mặc định."""
    # Đọc trạng thái hiện tại của bản ghi
    trang_thai = _lay_gia_tri(ban_ghi, "trang_thai")
    # Chỉ tra bảng khi trạng thái là chuỗi hợp lệ
    if isinstance(trang_thai, str):
        # Tra theo chữ thường, bỏ khoảng trắng thừa
        nhan_nhom = NHAN_NHOM_THEO_TRANG_THAI.get(trang_thai.strip().lower())
        # Có tên nhóm chuẩn thì trả về ngay
        if nhan_nhom is not None:
            # Trả tên nhóm tiếng Việt tương ứng
            return nhan_nhom
    # Không xác định được từ trạng thái thì dùng tên nhóm do nơi gọi truyền vào
    if ten_nhom_mac_dinh is not None:
        # Ép về chuỗi để ghi CSV ổn định
        return str(ten_nhom_mac_dinh)
    # Không có thông tin nhóm thì để trống an toàn
    return ""


# Làm sạch một ô của CSV: thêm dấu cách đầu ô nếu bắt đầu bằng ký tự công thức
def _an_toan_o_csv(gia_tri):
    """Trả chuỗi an toàn cho CSV; None đổi thành chuỗi rỗng."""
    # Đổi giá trị về chuỗi, giữ số 0 đầu của CCCD và ngày dạng dd/mm/yyyy
    chuoi = "" if gia_tri is None else str(gia_tri)
    # Excel có thể hiểu ô bắt đầu bằng =, +, -, @ là công thức khi mở CSV
    if chuoi.startswith(KY_TU_CONG_THUC_CSV):
        # Thêm đúng một dấu cách ở đầu để vô hiệu hóa công thức mà không thêm dấu nháy
        return " " + chuoi
    # Ô bình thường giữ nguyên giá trị
    return chuoi


# Tạo danh sách giá trị một dòng CSV theo đúng thứ tự tiêu đề cột
def _tao_dong_csv(ban_ghi, bang_ten_goc=None, ten_nhom_mac_dinh=None):
    """Trả list chuỗi của một dòng CSV, gồm cả cột Nhóm và Lý do cần kiểm tra."""
    # Cột đầu tiên là tên nhóm tiếng Việt
    ds_gia_tri = [_hien_thi_nhom(ban_ghi, ten_nhom_mac_dinh)]
    # Nối tiếp 8 trường dữ liệu, tên file gốc, nguồn và lý do cần kiểm tra
    ds_gia_tri.extend(
        _tao_gia_tri_du_lieu(ban_ghi, bang_ten_goc=bang_ten_goc, co_ly_do=True)
    )
    # Làm sạch từng ô rồi trả về dòng CSV
    return [_an_toan_o_csv(gia_tri) for gia_tri in ds_gia_tri]


# Tạo nội dung CSV (UTF-8-SIG, dấu ;) trong bộ nhớ để giao diện tải xuống
def tao_bytes_csv(danh_sach, bang_ten_goc=None, ten_nhom_mac_dinh=None):
    """Trả bytes CSV có BOM UTF-8 để Excel mở đúng tiếng Việt."""
    # Lọc bỏ phần tử không hợp lệ, None/sai kiểu coi như danh sách rỗng
    ds_hop_le = _loc_danh_sach(danh_sach)
    # Dựng từng dòng dữ liệu đã làm sạch ô
    ds_dong = [
        _tao_dong_csv(ban_ghi, bang_ten_goc, ten_nhom_mac_dinh)
        for ban_ghi in ds_hop_le
    ]
    # Tạo bảng pandas với đủ tiêu đề cột kể cả khi chưa có bản ghi nào
    khung = pd.DataFrame(ds_dong, columns=list(TIEU_DE_COT_CSV))
    # Ghi CSV với dấu ; và xuống dòng CRLF; pandas tự bọc nháy ô có dấu phân cách
    chuoi = khung.to_csv(
        index=False,
        sep=DAU_PHAN_CACH_CSV,
        lineterminator="\r\n",
    )
    # Mã hóa UTF-8-SIG để có BOM EF BB BF ở đầu file
    return chuoi.encode("utf-8-sig")


# Ghi một ô dữ liệu thành chuỗi thật (không chỉ đặt định dạng văn bản)
def _ghi_o_van_ban(o, gia_tri):
    """Gán giá trị vào ô rồi ép kiểu chuỗi để không thành công thức."""
    # None đổi thành chuỗi rỗng, giá trị khác ép về str
    chuoi = "" if gia_tri is None else str(gia_tri)
    # Gán giá trị trước (bước này openpyxl có thể tự nhận "=" là công thức)
    o.value = chuoi
    # Ép lại kiểu dữ liệu ô là chuỗi thật (data_type "s") sau khi gán
    o.data_type = "s"
    # Đặt định dạng ô là văn bản để Excel giữ nguyên số 0 đầu và ngày dạng chuỗi
    o.number_format = "@"
    # Trả về chính ô để nơi gọi có thể gắn thêm định dạng khác
    return o


# Ghi một ô số thật (không phải công thức) cho sheet Tổng hợp
def _ghi_o_so(o, gia_tri):
    """Gán số nguyên thật vào ô để Excel tính toán/đọc số bình thường."""
    # Ép về số nguyên để chắc chắn là kiểu số thật
    o.value = int(gia_tri)
    # Định dạng hiển thị số nguyên không có chữ số thập phân
    o.number_format = "0"
    # Trả về chính ô để nơi gọi tiện xử lý tiếp
    return o


# Định dạng dòng tiêu đề: chữ trắng đậm, nền xanh, căn giữa và xuống dòng
def _dinh_dang_tieu_de(ws, so_cot):
    """Tô màu và định dạng dòng 1 của một sheet."""
    # Duyệt từng ô ở dòng tiêu đề
    for cot in range(1, so_cot + 1):
        # Lấy ô ở dòng 1, cột đang xét
        o = ws.cell(row=1, column=cot)
        # Chữ đậm, màu trắng theo yêu cầu G9.03
        o.font = Font(bold=True, color=MAU_CHU_TIEU_DE)
        # Nền xanh solid cho dòng tiêu đề
        o.fill = PatternFill(fill_type="solid", fgColor=MAU_TIEU_DE)
        # Căn giữa ngang/dọc và cho phép xuống dòng nếu tiêu đề dài
        o.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
    # Tăng chiều cao dòng tiêu đề cho dễ đọc
    ws.row_dimensions[1].height = CHIEU_CAO_DONG_TIEU_DE


# Định dạng chung cho một bảng: tiêu đề, độ rộng cột, cố định dòng đầu, bộ lọc
def _dinh_dang_bang(ws, so_cot):
    """Áp dụng định dạng tiêu đề và thiết lập xem bảng cho một sheet."""
    # Định dạng dòng tiêu đề trước
    _dinh_dang_tieu_de(ws, so_cot)
    # Duyệt từng cột để tự tính độ rộng theo nội dung dài nhất
    for cot in range(1, so_cot + 1):
        # Độ dài lớn nhất tìm được của cột này (tính cả tiêu đề)
        do_dai_dai_nhat = 0
        # Duyệt mọi dòng hiện có của sheet
        for dong in range(1, ws.max_row + 1):
            # Lấy giá trị ô để đo độ dài chuỗi hiển thị
            gia_tri = ws.cell(row=dong, column=cot).value
            # Bỏ qua ô rỗng
            if gia_tri is not None:
                # Cập nhật độ dài lớn nhất (dùng len chuỗi, đủ dùng cho tiếng Việt)
                do_dai_dai_nhat = max(do_dai_dai_nhat, len(str(gia_tri)))
        # Cộng thêm khoảng trống rồi giới hạn trong [tối thiểu, tối đa]
        do_rong = do_dai_dai_nhat + KHOANG_CONG_DO_RONG
        # Không cho cột quá hẹp
        do_rong = max(do_rong, DO_RONG_COT_TOI_THIEU)
        # Không cho cột quá rộng (nhất là cột lý do dài)
        do_rong = min(do_rong, DO_RONG_COT_TOI_DA)
        # Gán độ rộng cho cột tương ứng (đổi số cột sang chữ cái A, B, ...)
        ws.column_dimensions[get_column_letter(cot)].width = do_rong
    # Cố định dòng 1 khi cuộn xuống để luôn thấy tiêu đề cột
    ws.freeze_panes = "A2"
    # Bật bộ lọc trên vùng tiêu đề + toàn bộ dữ liệu (kể cả khi chỉ có tiêu đề)
    if so_cot > 0:
        # Ô cuối cùng của vùng dữ liệu
        o_cuoi = f"{get_column_letter(so_cot)}{max(ws.max_row, 1)}"
        # Gán vùng bộ lọc cho sheet
        ws.auto_filter.ref = f"A1:{o_cuoi}"


# Tạo sheet Tổng hợp với số lượng từng nhóm và dòng Tổng cộng bằng số thật
def _tao_sheet_tong_hop(wb, ds_chac_chan, ds_can_xem_lai, ds_chua_ro):
    """Tạo sheet đầu tiên 'Tổng hợp' trong workbook."""
    # Lấy sheet mặc định của Workbook mới để dùng làm sheet Tổng hợp
    ws = wb.active
    # Đổi tên sheet mặc định thành Tổng hợp
    ws.title = TEN_SHEET_TONG_HOP
    # Ghi 2 tiêu đề cột vào dòng 1
    for cot, ten_cot in enumerate(TEN_COT_TONG_HOP, start=1):
        # Gán tiêu đề cột
        ws.cell(row=1, column=cot).value = str(ten_cot)
    # Danh sách 3 nhóm kèm số lượng tương ứng, dùng tên nhóm từ config.py
    ds_nhom = (
        (TEN_NHOM["chac_chan"], len(ds_chac_chan)),
        (TEN_NHOM["can_xem_lai"], len(ds_can_xem_lai)),
        (TEN_NHOM["chua_ro"], len(ds_chua_ro)),
    )
    # Dòng hiện tại bắt đầu từ dòng 2 (sau tiêu đề)
    so_dong = 2
    # Duyệt từng nhóm để ghi tên nhóm và số lượng thật
    for ten_nhom, so_luong in ds_nhom:
        # Cột A ghi tên nhóm dưới dạng văn bản
        _ghi_o_van_ban(ws.cell(row=so_dong, column=1), ten_nhom)
        # Cột B ghi số lượng thật (không dùng công thức)
        _ghi_o_so(ws.cell(row=so_dong, column=2), so_luong)
        # Sang dòng kế tiếp
        so_dong += 1
    # Dòng Tổng cộng: nhãn in đậm và số tổng thật (không dùng công thức)
    o_nhan_tong = ws.cell(row=so_dong, column=1)
    # Ghi nhãn Tổng cộng dạng văn bản
    _ghi_o_van_ban(o_nhan_tong, NHAN_TONG_CONG)
    # In đậm nhãn Tổng cộng cho nổi bật
    o_nhan_tong.font = Font(bold=True)
    # Tính tổng số bản ghi bằng Python rồi ghi số thật vào ô
    o_tong = ws.cell(row=so_dong, column=2)
    # Ghi tổng số lượng thật vào cột B
    _ghi_o_so(
        o_tong,
        len(ds_chac_chan) + len(ds_can_xem_lai) + len(ds_chua_ro),
    )
    # In đậm số tổng cộng
    o_tong.font = Font(bold=True)
    # Áp dụng định dạng tiêu đề, độ rộng cột, cố định dòng đầu và bộ lọc
    _dinh_dang_bang(ws, len(TEN_COT_TONG_HOP))
    # Trả về sheet vừa tạo
    return ws


# Tạo một sheet danh sách bản ghi (Chắc chắn, Cần xem lại hoặc Chưa rõ)
def _tao_sheet_danh_sach(
    wb,
    ten_sheet,
    ds_ban_ghi,
    bang_ten_goc=None,
    co_cot_ly_do=False,
    mau_nen=None,
):
    """Tạo sheet dữ liệu cho một nhóm và trả về worksheet."""
    # Tạo worksheet mới với tên nhóm
    ws = wb.create_sheet(title=ten_sheet)
    # Danh sách tiêu đề cột: 8 cột dữ liệu + Tên file + Nguồn dữ liệu
    ds_tieu_de = [ten for _, ten in CAC_COT_DU_LIEU]
    # Thêm cột Tên file ảnh gốc ở cả 3 sheet dữ liệu
    ds_tieu_de.append(TEN_COT_TEN_FILE)
    # Thêm cột Nguồn dữ liệu ở cả 3 sheet dữ liệu
    ds_tieu_de.append(TEN_COT_NGUON)
    # Chỉ hai sheet Cần xem lại và Chưa rõ có thêm cột Lý do cần kiểm tra
    if co_cot_ly_do:
        # Thêm cột Lý do cần kiểm tra vào cuối bảng
        ds_tieu_de.append(TEN_COT_LY_DO)
    # Ghi các tiêu đề cột vào dòng 1
    for cot, ten_cot in enumerate(ds_tieu_de, start=1):
        # Gán tiêu đề cột (định dạng màu sẽ làm sau ở _dinh_dang_bang)
        ws.cell(row=1, column=cot).value = str(ten_cot)
    # Duyệt từng bản ghi để ghi dữ liệu, bắt đầu từ dòng 2
    for so_dong, ban_ghi in enumerate(ds_ban_ghi, start=2):
        # Lấy danh sách giá trị của dòng theo đúng thứ tự tiêu đề
        ds_gia_tri = _tao_gia_tri_du_lieu(
            ban_ghi,
            bang_ten_goc=bang_ten_goc,
            co_ly_do=co_cot_ly_do,
        )
        # Ghi từng giá trị vào ô tương ứng
        for cot, gia_tri in enumerate(ds_gia_tri, start=1):
            # Lấy ô tại dòng và cột đang xét
            o = ws.cell(row=so_dong, column=cot)
            # Ép kiểu chuỗi thật cho mọi ô dữ liệu để an toàn
            _ghi_o_van_ban(o, gia_tri)
            # Căn trên và cho phép xuống dòng với nội dung dài
            o.alignment = Alignment(vertical="top", wrap_text=True)
            # Tô nền màu nhạt cho dòng dữ liệu của sheet Cần xem lại/Chưa rõ
            if mau_nen is not None:
                # Gán nền màu solid cho ô dữ liệu
                o.fill = PatternFill(fill_type="solid", fgColor=mau_nen)
    # Hoàn tất định dạng tiêu đề, độ rộng cột, cố định dòng đầu và bộ lọc
    _dinh_dang_bang(ws, len(ds_tieu_de))
    # Trả về worksheet vừa tạo
    return ws


# Tạo Workbook đầy đủ 4 sheet từ 3 danh sách bản ghi
def _tao_workbook(chac_chan, can_xem_lai, chua_ro, bang_ten_goc=None):
    """Trả đối tượng Workbook gồm Tổng hợp, Chắc chắn, Cần xem lại, Chưa rõ."""
    # Lọc danh sách Chắc chắn thành list các bản ghi hợp lệ
    ds_chac_chan = _loc_danh_sach(chac_chan)
    # Lọc danh sách Cần xem lại thành list các bản ghi hợp lệ
    ds_can_xem_lai = _loc_danh_sach(can_xem_lai)
    # Lọc danh sách Chưa rõ thành list các bản ghi hợp lệ
    ds_chua_ro = _loc_danh_sach(chua_ro)
    # Tạo workbook mới (chưa có sheet ngoài sheet mặc định)
    wb = Workbook()
    # Tạo sheet Tổng hợp đầu tiên
    _tao_sheet_tong_hop(wb, ds_chac_chan, ds_can_xem_lai, ds_chua_ro)
    # Tạo sheet Chắc chắn: không có cột lý do, không tô nền
    _tao_sheet_danh_sach(
        wb,
        TEN_NHOM["chac_chan"],
        ds_chac_chan,
        bang_ten_goc=bang_ten_goc,
        co_cot_ly_do=False,
        mau_nen=None,
    )
    # Tạo sheet Cần xem lại: có cột lý do, nền vàng nhạt
    _tao_sheet_danh_sach(
        wb,
        TEN_NHOM["can_xem_lai"],
        ds_can_xem_lai,
        bang_ten_goc=bang_ten_goc,
        co_cot_ly_do=True,
        mau_nen=MAU_NEN_CAN_XEM_LAI,
    )
    # Tạo sheet Chưa rõ: có cột lý do, nền đỏ nhạt
    _tao_sheet_danh_sach(
        wb,
        TEN_NHOM["chua_ro"],
        ds_chua_ro,
        bang_ten_goc=bang_ten_goc,
        co_cot_ly_do=True,
        mau_nen=MAU_NEN_CHUA_RO,
    )
    # Trả về workbook đã đủ 4 sheet
    return wb


# Sinh đường dẫn mặc định trong thư mục output/, không ghi đè file đã có
def _tao_duong_dan_mac_dinh(duoi_file=".xlsx"):
    """Trả đường dẫn output/ket_qua_YYYYMMDD_HHMMSS[_n]<đuôi> chưa tồn tại."""
    # Thư mục đầu ra cố định nằm trong dự án (đổi thành đường dẫn tuyệt đối cho rõ ràng)
    thu_muc = Path(THU_MUC_DAU_RA_MAC_DINH).resolve()
    # Tạo thư mục output/ nếu chưa có
    thu_muc.mkdir(parents=True, exist_ok=True)
    # Mốc thời gian đến từng giây để đặt tên file dễ nhận biết
    moc_thoi_gian = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Bảo đảm đuôi file luôn bắt đầu bằng dấu chấm
    duoi = str(duoi_file or ".xlsx")
    # Thêm dấu chấm nếu nơi gọi chỉ truyền "xlsx" hoặc "csv"
    if not duoi.startswith("."):
        # Chuẩn hóa thành ".xlsx"/".csv"
        duoi = "." + duoi
    # Tên file ứng viên đầu tiên
    ung_vien = thu_muc / f"ket_qua_{moc_thoi_gian}{duoi}"
    # Số thứ tự thêm vào nếu trùng tên trong cùng một giây
    so_thu = 2
    # Nếu file đã tồn tại thì thêm hậu tố _2, _3, ... để không ghi đè
    while ung_vien.exists():
        # Tạo tên mới chưa tồn tại
        ung_vien = thu_muc / f"ket_qua_{moc_thoi_gian}_{so_thu}{duoi}"
        # Tăng số thứ tự cho lần thử kế tiếp
        so_thu += 1
    # Trả về đường dẫn mặc định
    return ung_vien


# Chuẩn bị đường dẫn đích: mặc định trong output/, hoặc đường dẫn người gọi đưa
def _chuan_bi_duong_dan(duong_dan=None, duoi_file=".xlsx"):
    """Trả Path đích và tạo sẵn thư mục cha nếu cần."""
    # Không truyền đường dẫn thì dùng vị trí mặc định trong output/
    if duong_dan is None:
        # Trả đường dẫn mặc định đã bảo đảm chưa tồn tại, đúng đuôi file
        return _tao_duong_dan_mac_dinh(duoi_file)
    # Người gọi chỉ định đường dẫn cụ thể (thường dùng trong kiểm thử)
    dich = Path(duong_dan)
    # Tạo thư mục cha của file đích nếu chưa tồn tại
    dich.parent.mkdir(parents=True, exist_ok=True)
    # Trả về đường dẫn đích đã chuẩn bị
    return dich


# Hàm chính: xuất 3 danh sách kết quả ra file Excel .xlsx 4 sheet
def xuat_excel(
    chac_chan,
    can_xem_lai,
    chua_ro,
    duong_dan=None,
    bang_ten_goc: Optional[dict] = None,
):
    """Xuất kết quả ra file .xlsx và trả về Path của file đã tạo.

    - chac_chan, can_xem_lai, chua_ro: list[BanGhi] hoặc list[dict] (hoặc None).
    - duong_dan: None -> tự tạo trong output/; có giá trị -> ghi đúng đường dẫn.
    - bang_ten_goc: dict tùy chọn ánh xạ tên file tạm -> tên file ảnh gốc.
    """
    # Xác định đường dẫn file đích
    dich = _chuan_bi_duong_dan(duong_dan)
    # Tạo workbook hoàn chỉnh trong bộ nhớ trước khi ghi đĩa
    wb = _tao_workbook(
        chac_chan,
        can_xem_lai,
        chua_ro,
        bang_ten_goc=bang_ten_goc,
    )
    # Ghi ra file tạm cùng thư mục để nếu lỗi không làm hỏng file cũ
    dich_tam = dich.with_name(f".{dich.name}.tam.xlsx")
    # Bọc lỗi ghi file để dọn file tạm khi có sự cố
    try:
        # Lưu workbook vào file tạm
        wb.save(dich_tam)
        # Thay thế file đích bằng file tạm sau khi ghi thành công
        dich_tam.replace(dich)
    # Có lỗi khi ghi thì dọn file tạm rồi trả lỗi lên cho nơi gọi
    except Exception:
        # Chỉ xóa file tạm nếu nó đã được tạo
        if dich_tam.exists():
            # Bọc lỗi xóa để không che mất lỗi gốc
            try:
                # Xóa file tạm còn sót
                dich_tam.unlink()
            # Không xóa được cũng không làm thay đổi lỗi gốc
            except OSError:
                # Bỏ qua lỗi dọn dẹp
                pass
        # Ném lại lỗi gốc để nơi gọi xử lý (không ghi log dữ liệu cá nhân)
        raise
    # Trả về đường dẫn file Excel đã tạo
    return dich


# Tạo nội dung file Excel .xlsx trong bộ nhớ để giao diện tải xuống
def tao_bytes_excel(chac_chan, can_xem_lai, chua_ro, bang_ten_goc=None):
    """Trả bytes workbook .xlsx 4 sheet; không ghi ra đĩa."""
    # Tạo workbook đầy đủ 4 sheet trong bộ nhớ
    wb = _tao_workbook(
        chac_chan,
        can_xem_lai,
        chua_ro,
        bang_ten_goc=bang_ten_goc,
    )
    # Bọc trong try/finally để luôn đóng workbook sau khi dùng
    try:
        # Dùng bộ đệm bytes thay cho file trên đĩa
        with io.BytesIO() as bo_nho:
            # Lưu workbook vào bộ đệm
            wb.save(bo_nho)
            # Trả về nội dung bytes của file .xlsx
            return bo_nho.getvalue()
    # Luôn giải phóng tài nguyên workbook dù thành công hay lỗi
    finally:
        # Đóng workbook trong bộ nhớ
        wb.close()


# Hàm xuất danh sách bản ghi ra file CSV UTF-8-SIG, dấu phân cách ";"
def xuat_csv(
    danh_sach,
    duong_dan=None,
    bang_ten_goc=None,
    ten_nhom_mac_dinh=None,
):
    """Xuất danh sách bản ghi ra file .csv và trả về Path của file đã tạo.

    - danh_sach: list[BanGhi] hoặc list[dict] (hoặc None); phần tử sai kiểu bị bỏ qua.
    - duong_dan: None -> output/ket_qua_YYYYMMDD_HHMMSS.csv; có giá trị -> ghi đúng đường dẫn.
    - bang_ten_goc: dict tùy chọn ánh xạ tên file tạm -> tên file ảnh gốc.
    - ten_nhom_mac_dinh: tên cột Nhóm dùng khi bản ghi thiếu trạng thái hợp lệ.
    """
    # Xác định đường dẫn file đích, mặc định đuôi .csv
    dich = _chuan_bi_duong_dan(duong_dan, duoi_file=".csv")
    # Tạo sẵn nội dung CSV có BOM trong bộ nhớ trước khi ghi đĩa
    du_lieu = tao_bytes_csv(
        danh_sach,
        bang_ten_goc=bang_ten_goc,
        ten_nhom_mac_dinh=ten_nhom_mac_dinh,
    )
    # Ghi ra file tạm cùng thư mục để nếu lỗi không làm hỏng file cũ
    dich_tam = dich.with_name(f".{dich.name}.tam.csv")
    # Bọc lỗi ghi file để dọn file tạm khi có sự cố
    try:
        # Ghi nội dung CSV vào file tạm
        dich_tam.write_bytes(du_lieu)
        # Thay thế file đích bằng file tạm sau khi ghi thành công
        dich_tam.replace(dich)
    # Có lỗi khi ghi thì dọn file tạm rồi trả lỗi lên cho nơi gọi
    except Exception:
        # Chỉ xóa file tạm nếu nó đã được tạo
        if dich_tam.exists():
            # Bọc lỗi xóa để không che mất lỗi gốc
            try:
                # Xóa file tạm còn sót
                dich_tam.unlink()
            # Không xóa được cũng không làm thay đổi lỗi gốc
            except OSError:
                # Bỏ qua lỗi dọn dẹp
                pass
        # Ném lại lỗi gốc để nơi gọi xử lý (không ghi log dữ liệu cá nhân)
        raise
    # Trả về đường dẫn file CSV đã tạo
    return dich


# Chạy thử demo với dữ liệu giả khi gọi trực tiếp file này
if __name__ == "__main__":
    # Import mô hình và hàm tạo lý do để tạo dữ liệu giả
    from core.models import BanGhi, tao_ly_do

    # Bản ghi giả Chắc chắn (dữ liệu hoàn toàn giả, không phải người thật)
    ban_ghi_chac_chan = BanGhi(
        ten_file="anh_gia_qr.jpg",
        so_cccd="001090000001",
        ho_ten="Nguyễn Văn An",
        ngay_sinh="15/03/1990",
        gioi_tinh="Nam",
        que_quan="Hà Nội",
        noi_thuong_tru="Số 1 đường Mẫu, Hà Nội",
        ngay_cap="01/01/2021",
        ngay_het_han="01/01/2031",
        nguon="qr",
        trang_thai="chac_chan",
    )
    # Bản ghi giả Cần xem lại có 2 lý do để thử nối bằng dấu chấm phẩy
    ban_ghi_can_xem_lai = BanGhi(
        ten_file="anh_gia_ocr.jpg",
        so_cccd="001090000002",
        ho_ten="Trần Thị Bình",
        ngay_sinh="20/04/1991",
        gioi_tinh="Nữ",
        que_quan="Đà Nẵng",
        noi_thuong_tru="Số 2 đường Mẫu, Đà Nẵng",
        ngay_cap="02/02/2022",
        ngay_het_han="02/02/2032",
        nguon="ocr",
        trang_thai="can_xem_lai",
        ly_do=[
            tao_ly_do("L05", "ho_ten", 'Dòng "ho_ten" đọc chưa chắc chắn'),
            tao_ly_do("L12", None, "Dữ liệu nhập tay chưa được xác nhận"),
        ],
    )
    # Bản ghi giả Chưa rõ do thiếu dữ liệu
    ban_ghi_chua_ro = BanGhi(
        ten_file="anh_gia_loi.png",
        nguon="tay",
        trang_thai="chua_ro",
        ly_do=[tao_ly_do("L01", "so_cccd", "Thiếu số CCCD")],
    )
    # Xuất file mẫu vào thư mục output/ (không ghi đè file khác)
    duong_dan_file = xuat_excel(
        [ban_ghi_chac_chan],
        [ban_ghi_can_xem_lai],
        [ban_ghi_chua_ro],
    )
    # In thông tin file mẫu đã tạo, không in dữ liệu cá nhân
    print("Đã tạo file Excel mẫu:", duong_dan_file)
    print("Gồm 4 sheet: Tổng hợp, Chắc chắn, Cần xem lại, Chưa rõ.")
    # Xuất thêm file CSV mẫu từ cùng dữ liệu giả, đủ 3 nhóm
    duong_dan_csv = xuat_csv(
        [ban_ghi_chac_chan, ban_ghi_can_xem_lai, ban_ghi_chua_ro]
    )
    # In thông tin file CSV mẫu đã tạo, không in dữ liệu cá nhân
    print("Đã tạo file CSV mẫu:", duong_dan_csv)
    print("CSV dùng UTF-8-SIG (có BOM), dấu phân cách ; và cột Nhóm.")
