# app/app.py - Giao diện Streamlit của IDScanCheck (G8.01–G8.17, G9.06–G9.07)
# Import thư viện chuẩn để dọn thư mục tạm, băm dấu vân tay và xử lý đường dẫn
import atexit
import hashlib
import json
import os
import shutil
import tempfile
import time
# Lấy mốc thời gian để đặt tên file tải xuống theo ngày giờ
from datetime import datetime
from pathlib import Path

# Import pandas để tạo bảng dữ liệu cho st.data_editor
import pandas as pd

# Import thư viện Streamlit để dựng giao diện
import streamlit as st

# Đọc giới hạn loại file, dung lượng, tên 3 nhóm, màu nhóm và cấu hình kiểm tra
from config import (
    CAU_HINH,
    DINH_DANG_ANH_CHO_PHEP,
    DINH_DANG_PDF_CHO_PHEP,
    DUNG_LUONG_TOI_DA_BYTE,
    DUNG_LUONG_TOI_DA_MB,
    MAU_NHOM,
    NGUONG_TIN_CAY_OCR,
    SO_TRANG_PDF_TOI_DA,
    TEN_NHOM,
    TRUONG_BAT_BUOC_THEO_LOAI,
)

# Dùng đúng hàm phân loại, thu thập lý do và kiểm tra số CCCD của G7
from core.classifier import phan_loai, thu_thap_ly_do

# Dùng hàm tạo nội dung Excel/CSV trong bộ nhớ cho nút tải xuống của G9.06–G9.07
from core.exporter import (
    _loc_danh_sach,
    _tao_dong_csv,
    tao_bytes_csv,
    tao_bytes_excel,
)

# Dùng mẫu LyDo chuẩn của G7 và nhãn loại giấy tờ của G13
from core.models import (
    NHAN_LOAI_GIAY_TO,
    chuan_hoa_loai_giay_to,
    tao_ly_do,
)

# G13.01–G13.02: đọc ảnh từ bộ nhớ, ghi ảnh ra PNG tạm và chuyển PDF thành ảnh
from core.image_io import doc_anh_tu_bytes, ghi_anh_png
from core.pdf_io import pdf_thanh_anh

# G13.02: hàm thuần kiểm tra độ rõ ảnh chụp ngay sau khi chụp
from core.preprocess import kiem_tra_anh_chup

# Dùng kiểm tra số CCCD 12 chữ số của G7 để biết nhóm trùng hợp lệ
from core.validators import kiem_tra_so_cccd

# Hàm xử lý nhiều ảnh của pipeline (mặc định không dùng AI)
from core.pipeline import process_nhieu

# Hàm che số CCCD khi hiển thị bảng tổng hợp (mặc định chỉ giữ 4 số cuối)
from core.logger import che_so

# Các khóa lưu trạng thái tải ảnh trong phiên làm việc
KHOA_THU_MUC_TAM = "thu_muc_tam"
KHOA_ANH_TAM = "anh_tam"
KHOA_CANH_BAO = "canh_bao_tai_len"
KHOA_KHOA_DANH_SACH = "khoa_danh_sach"
KHOA_KET_QUA = "ket_qua"
# Khóa lưu bảng ánh xạ mã định danh bền vững của từng bản ghi
KHOA_MA_BAN_GHI = "ma_ban_ghi"
# Khóa đếm phiên bản bảng sửa để làm mới st.data_editor sau mỗi lần lưu
KHOA_PHIEN_BAN_BANG = "phien_ban_bang"
# Khóa đếm phiên bản form theo từng mã bản ghi để làm mới ô nhập sau khi lưu
KHOA_PHIEU_BAN_FORM = "phieu_ban_form"
# Khóa lưu thông báo sau khi lưu để hiển thị lại sau st.rerun
KHOA_THONG_BAO_LUU = "thong_bao_luu"
# Khóa lưu thông báo riêng của tab Cần xem lại sau khi rerun
KHOA_THONG_BAO_XEM_LAI = "thong_bao_xem_lai"
# Khóa lưu thông báo riêng của tab Chưa rõ sau khi rerun
KHOA_THONG_BAO_CHUA_RO = "thong_bao_chua_ro"
# Khóa lưu mã bản ghi Chưa rõ đang mở khu vực thay ảnh khác
KHOA_THAY_ANH_DANG_MO = "thay_anh_dang_mo"
# G8.17: khóa lưu giá trị thanh trượt ngưỡng tin cậy OCR ở sidebar
KHOA_NGUONG_TIN_CAY = "nguong_tin_cay_ocr"
# G8.15: khóa đánh dấu đang chờ người dùng xác nhận xóa tất cả
KHOA_CHO_XOA_TAT_CA = "cho_xoa_tat_ca"
# G8.15: khóa yêu cầu dọn sạch dữ liệu phiên ở đầu lần chạy kế tiếp
KHOA_XOA_SACH_PHIEN = "xoa_sach_phien"
# G8.15: khóa đánh dấu đã dọn thư mục tạm cũ một lần trong phiên
KHOA_DA_DON_TAM_CU = "da_don_tam_cu"
# G9.06: khóa lưu lựa chọn nhóm muốn xuất trên giao diện
KHOA_PHAM_VI_XUAT = "pham_vi_xuat"
# G9.07: khóa lưu trạng thái checkbox xác nhận khi file còn bản ghi nghi ngờ
KHOA_XAC_NHAN_XUAT = "xac_nhan_xuat"
# G9.07: khóa lưu dấu vân tay dữ liệu/phạm vi để tự bỏ tick khi có thay đổi
KHOA_DAU_VAN_TAY_XUAT = "dau_van_tay_xuat"
# G11.02: khóa lưu tùy chọn che số CCCD trên bảng tổng hợp (mặc định bật)
KHOA_CHE_SO_CCCD = "che_so_cccd"
# G13.02: danh sách ảnh chụp mờ đang chờ người dùng quyết định (chỉ giữ trong bộ nhớ)
KHOA_ANH_CHUP_CHO = "anh_chup_cho"
# G13.02: danh sách hash ảnh camera đã xử lý để không xử lý lặp lại mỗi lần rerun
KHOA_DANH_DA_ANH_CHUP = "danh_da_anh_chup"
# G13.02: thông báo ngắn kết quả lần chụp gần nhất
KHOA_THONG_BAO_ANH_CHUP = "thong_bao_anh_chup"
# G13.02: bộ đếm số ảnh chụp đã lưu để đặt tên file riêng
KHOA_DEM_ANH_CHUP = "dem_anh_chup"
# G13.02: nhãn nguồn của mục ảnh tạm trong danh sách chung
NGUON_TAI_LEN = "tai_len"
NGUON_CAMERA = "camera"
# Tiền tố đúng của thư mục tạm do ứng dụng tạo trong thư mục tạm hệ thống
TIEN_TO_THU_MUC_TAM = "idscancheck_"
# Giữ thư mục tạm cũ tối đa 24 giờ trước khi dọn khi ứng dụng khởi động
THOI_GIAN_GIU_TAM_CU = 24 * 60 * 60

# Các khóa nội bộ cho phạm vi xuất kết quả (G9.06–G9.07)
PHAM_VI_XUAT_TAT_CA = "tat_ca"
PHAM_VI_XUAT_CHAC_CHAN = "chac_chan"
PHAM_VI_XUAT_CAN_XEM_LAI = "can_xem_lai"
PHAM_VI_XUAT_CHUA_RO = "chua_ro"
# Nhãn tiếng Việt của 4 lựa chọn phạm vi, giữ đúng thứ tự hiển thị
CAC_LUA_CHON_PHAM_VI_XUAT = (
    (PHAM_VI_XUAT_TAT_CA, "Tất cả các nhóm"),
    (PHAM_VI_XUAT_CHAC_CHAN, f"Chỉ {TEN_NHOM['chac_chan']}"),
    (PHAM_VI_XUAT_CAN_XEM_LAI, f"Chỉ {TEN_NHOM['can_xem_lai']}"),
    (PHAM_VI_XUAT_CHUA_RO, f"Chỉ {TEN_NHOM['chua_ro']}"),
)
# Ánh xạ khóa phạm vi -> nhãn hiển thị
NHAN_PHAM_VI_XUAT = {
    khoa: nhan for khoa, nhan in CAC_LUA_CHON_PHAM_VI_XUAT
}
# Ánh xạ ngược nhãn hiển thị -> khóa phạm vi
KHOA_PHAM_VI_XUAT_THEO_NHAN = {
    nhan: khoa for khoa, nhan in CAC_LUA_CHON_PHAM_VI_XUAT
}
# Kiểu MIME cho 2 nút tải file trên giao diện
MIME_FILE_EXCEL = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
MIME_FILE_CSV = "text/csv"

# Danh sách 3 nhóm kết quả hợp lệ theo đúng thứ tự hiển thị
NHOM_HOP_LE = ("chac_chan", "can_xem_lai", "chua_ro")

# Các mã lý do mềm được phép bỏ qua khi người dùng bấm Xác nhận đúng
MA_LY_DO_MEM = frozenset({"L04", "L05", "L08", "L09", "L10", "L11", "L12"})

# Tên cột khóa và tên file trong bảng sửa nhanh
COT_MA_BAN_GHI = "Mã bản ghi"
COT_TEN_FILE = "Tên file"

# Ánh xạ trường dữ liệu của BanGhi sang tên cột tiếng Việt có dấu trong bảng
COT_DU_LIEU_BANG = {
    # G13: loại giấy tờ (CCCD/Hộ chiếu/Giấy phép lái xe)
    "loai_giay_to": "Loại giấy tờ",
    "so_cccd": "Số CCCD",
    "ho_ten": "Họ và tên",
    "ngay_sinh": "Ngày sinh",
    "gioi_tinh": "Giới tính",
    "que_quan": "Quê quán",
    "noi_thuong_tru": "Nơi thường trú",
    "ngay_cap": "Ngày cấp",
    "ngay_het_han": "Ngày hết hạn",
    # G13.03: trường riêng hộ chiếu
    "so_ho_chieu": "Số hộ chiếu",
    "quoc_tich": "Quốc tịch",
    "nuoc_cap": "Nước cấp",
    "so_ca_nhan": "Số cá nhân",
    # G13.04: trường riêng giấy phép lái xe
    "so_giay_phep": "Số giấy phép",
    "hang": "Hạng",
}

# Tên trường tiếng Việt có dấu dùng để ghép câu hướng dẫn (chỉ dùng tên trường, không dùng giá trị)
TEN_TRUONG_HIEN_THI = {
    "loai_giay_to": "loại giấy tờ",
    "so_cccd": "số CCCD",
    "ho_ten": "họ tên",
    "ngay_sinh": "ngày sinh",
    "gioi_tinh": "giới tính",
    "que_quan": "quê quán",
    "noi_thuong_tru": "nơi thường trú",
    "ngay_cap": "ngày cấp",
    "ngay_het_han": "ngày hết hạn",
    "so_ho_chieu": "số hộ chiếu",
    "quoc_tich": "quốc tịch",
    "nuoc_cap": "nước cấp",
    "so_ca_nhan": "số cá nhân",
    "so_giay_phep": "số giấy phép",
    "hang": "hạng",
}

# Đổi mã cảnh báo ảnh kỹ thuật ("mo", "qua_toi", ...) sang khóa thân thiện
ANH_XA_CANH_BAO_ANH = {
    "mo": "anh_mo",
    "qua_toi": "anh_qua_toi",
    "qua_sang": "anh_qua_sang",
    "qua_nho": "anh_qua_nho",
}

# Thông báo thân thiện cho lỗi chất lượng ảnh (hướng dẫn chụp lại) và một số mã cố định
BANG_THONG_BAO_THAN_THIEN = {
    # Nhóm lỗi chất lượng ảnh: người dùng nên chụp lại
    "anh_mo": "Ảnh hơi mờ, hãy chụp lại ở nơi đủ sáng.",
    "anh_qua_toi": "Ảnh quá tối, hãy chụp lại ở nơi đủ sáng.",
    "anh_qua_sang": "Ảnh bị chói sáng, hãy chụp lại tránh ánh sáng chiếu trực tiếp.",
    "anh_qua_nho": "Ảnh quá nhỏ, hãy chụp lại gần hơn để thấy rõ thẻ.",
    "L02": "Không đọc được thông tin trên thẻ, hãy chụp lại rõ hơn.",
    "L03": "File ảnh bị hỏng, sai định dạng hoặc quá 5 MB; hãy chọn ảnh JPG/PNG khác rồi chụp lại.",
    "L04": "Ảnh chưa đủ rõ (mờ, tối, chói hoặc quá nhỏ), hãy chụp lại.",
    # Nhóm lỗi dữ liệu/khác: kiểm tra và sửa tay, không bảo chụp lại
    "L08": "Số CCCD không khớp với giới tính hoặc năm sinh, hãy kiểm tra và sửa tay.",
    "L10": "Số CCCD bị trùng với ảnh khác trong lô, hãy kiểm tra và sửa tay nếu cần.",
    "L12": "Dữ liệu nhập tay chưa được xác nhận, hãy kiểm tra và sửa tay nếu cần.",
    "L13": "Có lỗi khi xử lý ảnh, hãy thử lại hoặc nhập tay.",
}

# Mẫu câu có ghép tên trường cho các mã gắn với một trường cụ thể
# Mỗi giá trị gồm: (câu khi có tên trường hợp lệ, câu khi không có/không rõ tên trường)
BANG_THONG_BAO_THEO_TRUONG = {
    "L01": (
        "Thiếu {truong}, hãy kiểm tra và nhập tay.",
        "Thiếu thông tin bắt buộc, hãy kiểm tra và nhập tay.",
    ),
    "L05": (
        "Hãy kiểm tra và sửa tay {truong} vì chữ đọc chưa chắc chắn.",
        "Có thông tin đọc chưa chắc chắn, hãy kiểm tra và sửa tay.",
    ),
    "L06": (
        "Hãy kiểm tra và sửa tay {truong}.",
        "Thông tin trên thẻ chưa đúng, hãy kiểm tra và sửa tay.",
    ),
    "L07": (
        "Hãy kiểm tra và sửa tay {truong}.",
        "Thông tin trên thẻ chưa hợp lệ, hãy kiểm tra và sửa tay.",
    ),
    "L09": (
        "Hãy kiểm tra và sửa tay {truong} vì QR và OCR khác nhau.",
        "Thông tin QR và OCR khác nhau, hãy kiểm tra và sửa tay.",
    ),
    "L11": (
        "Hãy kiểm tra và sửa tay {truong} vì có ký tự lạ.",
        "Thông tin có ký tự lạ, hãy kiểm tra và sửa tay.",
    ),
}


# Làm sạch tên file gốc để an toàn khi đặt tên file trong thư mục tạm
def _lam_sach_ten_file(ten_file):
    # Chỉ giữ phần tên sau cùng, bỏ mọi thành phần thư mục (cả / và \)
    ten = str(ten_file).replace("\\", "/").split("/")[-1]
    # Thay các ký tự cấm trên Windows thành dấu gạch dưới
    for ky_tu in '<>:"|?*':
        ten = ten.replace(ky_tu, "_")
    # Bỏ ký tự điều khiển, khoảng trắng thừa và dấu chấm cuối tên
    ten = "".join(ky_tu for ky_tu in ten if ord(ky_tu) >= 32).strip().rstrip(". ")
    # Nếu tên rỗng thì dùng tên mặc định
    return ten or "anh"


# Xóa một thư mục tạm cùng toàn bộ file bên trong, bỏ qua nếu có lỗi
def _xoa_thu_muc(duong_dan):
    # Chỉ xóa khi có đường dẫn hợp lệ
    if duong_dan:
        # Bỏ qua lỗi để app không bao giờ sập khi dọn dẹp
        shutil.rmtree(duong_dan, ignore_errors=True)


# Dọn thư mục tạm cũ của chính ứng dụng khi khởi động (G8.15)
def _don_thu_muc_tam_cu(
    thu_muc_goc=None,
    thoi_gian_giu_giay=THOI_GIAN_GIU_TAM_CU,
    thu_muc_hien_tai=None,
):
    """Chỉ xóa thư mục đúng tiền tố ứng dụng, cũ hơn 24 giờ, không phải phiên hiện tại."""
    # Xác định thư mục tạm hệ thống cần quét
    goc = Path(str(thu_muc_goc or tempfile.gettempdir()))
    # Không có thư mục gốc thì dừng an toàn
    if not goc.is_dir():
        # Kết thúc sớm
        return
    # Lấy đường dẫn tuyệt đối của thư mục phiên đang chạy để bảo vệ
    hien_tai = None
    # Chỉ xử lý khi có thông tin thư mục phiên
    if thu_muc_hien_tai:
        # Bọc lỗi để app không sập khi đường dẫn lạ
        try:
            # Chuẩn hóa đường dẫn phiên hiện tại
            hien_tai = Path(str(thu_muc_hien_tai)).resolve()
        # Đường dẫn lỗi thì coi như không có phiên cần bảo vệ
        except OSError:
            # Giữ giá trị rỗng an toàn
            hien_tai = None
    # Lấy mốc thời gian hiện tại để tính tuổi thư mục
    bay_gio = time.time()
    # Đọc danh sách mục trong thư mục tạm hệ thống, lỗi quyền thì bỏ qua
    try:
        # Chuyển sang danh sách để duyệt ổn định
        cac_muc = list(goc.iterdir())
    # Không đọc được thư mục hệ thống thì dừng an toàn
    except OSError:
        # Kết thúc sớm
        return
    # Duyệt từng mục con trực tiếp của thư mục tạm hệ thống
    for muc in cac_muc:
        # Chỉ xét thư mục có đúng tiền tố do ứng dụng tạo
        if not muc.name.startswith(TIEN_TO_THU_MUC_TAM):
            # Bỏ qua mọi thư mục khác
            continue
        # Bỏ qua liên kết tượng trưng và mục không phải thư mục
        if muc.is_symlink() or not muc.is_dir():
            # Không đụng mục không an toàn
            continue
        # Chuẩn hóa đường dẫn ứng viên để so sánh an toàn
        try:
            # Lấy đường dẫn tuyệt đối của thư mục ứng viên
            duong_dan = muc.resolve()
        # Đường dẫn lỗi thì bỏ qua
        except OSError:
            # Sang mục kế tiếp
            continue
        # Không xóa thư mục của phiên đang chạy hoặc có quan hệ cha-con với nó
        if hien_tai is not None and (
            duong_dan == hien_tai
            or hien_tai in duong_dan.parents
            or duong_dan in hien_tai.parents
        ):
            # Bảo vệ thư mục phiên hiện tại
            continue
        # Lấy thời điểm sửa đổi gần nhất của thư mục
        try:
            # Đọc mtime an toàn
            thoi_diem_sua = muc.stat().st_mtime
        # Không đọc được thông tin thì bỏ qua
        except OSError:
            # Sang mục kế tiếp
            continue
        # Chỉ xóa thư mục đã cũ hơn thời gian giữ quy định
        if bay_gio - thoi_diem_sua <= float(thoi_gian_giu_giay):
            # Thư mục còn mới thì giữ lại
            continue
        # Xóa thư mục cũ của đúng ứng dụng, bỏ qua lỗi để không làm sập app
        _xoa_thu_muc(duong_dan)


# Tạo hoặc lấy lại thư mục tạm của phiên hiện tại
def _lay_thu_muc_tam():
    # Lấy thư mục tạm đã tạo trước đó trong phiên (nếu có)
    thu_muc = st.session_state.get(KHOA_THU_MUC_TAM)
    # Tạo mới nếu chưa có hoặc thư mục cũ không còn tồn tại
    if not thu_muc or not Path(thu_muc).is_dir():
        # Tạo thư mục tạm ngoài thư mục dự án, tên có đúng tiền tố dễ nhận biết
        thu_muc = tempfile.mkdtemp(prefix=TIEN_TO_THU_MUC_TAM)
        # Lưu đường dẫn vào phiên để các lần rerun dùng lại
        st.session_state[KHOA_THU_MUC_TAM] = thu_muc
        # Tự động xóa thư mục tạm khi tắt tiến trình Streamlit (kể cả khi tab đóng)
        atexit.register(_xoa_thu_muc, thu_muc)
        # G11.01: nhân lúc tạo thư mục mới thì dọn luôn thư mục tạm cũ quá 24 giờ
        _don_thu_muc_tam_cu(thu_muc_hien_tai=thu_muc)
    # G11.01: cập nhật mtime để tab khác không dọn nhầm thư mục đang dùng
    _cham_thu_muc_tam(thu_muc)
    # Trả về đường dẫn thư mục tạm đang dùng
    return thu_muc


# Lấy cấu hình hiện tại kèm ngưỡng tin cậy OCR đang chọn ở sidebar (G8.17)
def _lay_cau_hinh_hien_tai():
    """Trả bản sao CAU_HINH với 'nguong_tin_cay_ocr' theo thanh trượt."""
    # Sao chép cấu hình gốc để không làm thay đổi CAU_HINH dùng chung
    cau_hinh = dict(CAU_HINH)
    # Đọc giá trị thanh trượt đang lưu trong phiên
    try:
        # Ép về số thực an toàn
        nguong = float(
            st.session_state.get(KHOA_NGUONG_TIN_CAY, NGUONG_TIN_CAY_OCR)
        )
    # Giá trị hỏng thì quay về mặc định trong config
    except (TypeError, ValueError):
        # Dùng ngưỡng mặc định của dự án
        nguong = float(NGUONG_TIN_CAY_OCR)
    # Giới hạn trong đúng khoảng cho phép của thanh trượt
    nguong = max(0.5, min(0.95, nguong))
    # Ghi ngưỡng đang chọn vào bản sao cấu hình
    cau_hinh["nguong_tin_cay_ocr"] = nguong
    # Trả cấu hình hiệu lực cho lần xử lý/kiểm tra kế tiếp
    return cau_hinh


# Cập nhật mtime thư mục tạm để phiên đang mở không bị tab khác dọn nhầm (G11.01)
def _cham_thu_muc_tam(thu_muc):
    """Cập nhật thời điểm sửa đổi thư mục tạm; bỏ qua lỗi để app không sập."""
    # Không có đường dẫn thì không làm gì
    if not thu_muc:
        # Kết thúc sớm
        return
    # Bọc lỗi hệ điều hành vì chỉ là bước dọn dẹp phụ
    try:
        # Đặt mtime của thư mục tạm về thời điểm hiện tại
        os.utime(str(thu_muc), None)
    # Không cập nhật được thì bỏ qua an toàn
    except OSError:
        # Bỏ qua lỗi mtime để không ảnh hưởng giao diện
        pass


# Xóa ảnh tạm trên ổ đĩa và đánh dấu dọn sạch dữ liệu phiên, giữ thanh trượt (G8.15)
def _thuc_hien_xoa_tat_ca():
    """Xóa thư mục tạm của phiên và chuẩn bị xóa dữ liệu trong session_state."""
    # Lấy thư mục tạm hiện tại của phiên
    thu_muc_tam = st.session_state.get(KHOA_THU_MUC_TAM)
    # Xóa cả thư mục tạm lẫn mọi ảnh bên trong (kể cả ảnh đã thay thế)
    _xoa_thu_muc(thu_muc_tam)
    # Xóa ngay tham chiếu thư mục tạm để không còn đường dẫn dữ liệu trong phiên
    st.session_state[KHOA_THU_MUC_TAM] = None
    # Xóa ngay danh sách ảnh tạm khỏi phiên trước khi rerun dọn toàn bộ khóa khác
    st.session_state[KHOA_ANH_TAM] = []
    # G11.01: nhân dịp xóa tất cả thì dọn luôn thư mục tạm cũ quá 24 giờ còn sót
    _don_thu_muc_tam_cu()
    # Đánh dấu lần chạy kế tiếp cần dọn sạch các khóa dữ liệu trong phiên
    st.session_state[KHOA_XOA_SACH_PHIEN] = True
    # Đóng trạng thái chờ xác nhận
    st.session_state[KHOA_CHO_XOA_TAT_CA] = False


# Làm nhạt một màu hex bằng cách trộn với màu trắng để tạo nền cùng tông (G8.16)
def _lam_nhat_mau(mau_hex, ty_le_trang=0.88):
    """Trả mã màu hex nhạt hơn dùng làm nền cho thẻ/thành phần giao diện."""
    # Bỏ dấu # và khoảng trắng để chỉ còn 6 ký tự hex
    chuoi = str(mau_hex or "").strip().lstrip("#")
    # Màu sai định dạng thì trả nền xám rất nhạt an toàn
    if len(chuoi) != 6:
        # Màu nền trung tính khi config lỗi
        return "#F2F4F7"
    # Thử tách 3 kênh đỏ, xanh lá, xanh dương từ 6 ký tự hex
    try:
        # Đổi từng cặp hex sang số nguyên 0..255
        do, xanh_la, xanh_duong = (
            int(chuoi[0:2], 16),
            int(chuoi[2:4], 16),
            int(chuoi[4:6], 16),
        )
    # Chuỗi không phải hex hợp lệ thì dùng nền trung tính
    except ValueError:
        # Màu nền an toàn
        return "#F2F4F7"
    # Giới hạn tỷ lệ pha trắng trong khoảng 0..1
    ty_le = max(0.0, min(1.0, float(ty_le_trang)))
    # Trộn từng kênh màu về phía trắng (255) theo tỷ lệ
    do_moi = round(do + (255 - do) * ty_le)
    xanh_la_moi = round(xanh_la + (255 - xanh_la) * ty_le)
    xanh_duong_moi = round(xanh_duong + (255 - xanh_duong) * ty_le)
    # Ghép lại thành mã màu hex 6 ký tự
    return f"#{do_moi:02X}{xanh_la_moi:02X}{xanh_duong_moi:02X}"


# Sinh toàn bộ CSS trang trí giao diện, dùng chung màu nhóm từ MAU_NHOM (G8.16)
def _tao_css_giao_dien():
    """Trả đoạn <style> gọn gàng cho nút, thẻ, tab và khoảng cách trang."""
    # Lấy đúng màu 3 nhóm từ config để thống nhất thẻ, tab và nhãn
    mau_chac_chan = MAU_NHOM["chac_chan"]
    mau_can_xem_lai = MAU_NHOM["can_xem_lai"]
    mau_chua_ro = MAU_NHOM["chua_ro"]
    # Tạo nền nhạt cùng tông cho từng thẻ thống kê
    nen_chac_chan = _lam_nhat_mau(mau_chac_chan)
    nen_can_xem_lai = _lam_nhat_mau(mau_can_xem_lai)
    nen_chua_ro = _lam_nhat_mau(mau_chua_ro)
    # Trả CSS dạng chuỗi; các quy tắc theo vị trí tab chỉ là trang trí
    return f"""
    <style>
    /* Giới hạn bề ngang và giảm khoảng trống thừa của trang */
    .block-container {{
        max-width: 1080px;
        padding-top: 2.2rem;
        padding-bottom: 2.5rem;
    }}
    /* Ba bước hướng dẫn đầu trang thành 3 thẻ nhỏ gọn, dễ quét mắt */
    div.st-key-gioi_thieu_buoc [data-testid="stColumn"] > div {{
        border: 1px solid #E3ECF7;
        border-radius: 0.75rem;
        background-color: #F8FBFF;
        padding: 0.8rem 0.95rem;
        height: 100%;
    }}
    div.st-key-gioi_thieu_buoc h3 {{
        font-size: 1.05rem;
        margin-bottom: 0.25rem;
    }}
    /* Nút bấm và nút tải file bo góc, chữ đậm vừa phải */
    .stButton > button,
    .stDownloadButton > button {{
        border-radius: 0.6rem;
        font-weight: 600;
    }}
    /* Ô kéo thả ảnh bo góc, viền nét đứt dịu mắt */
    [data-testid="stFileUploaderDropzone"] {{
        border-radius: 0.75rem;
        border: 1.5px dashed #B7CCE3;
        background-color: #F7FAFF;
    }}
    /* Khung cảnh báo, thông tin và bảng dữ liệu bo góc nhẹ */
    [data-testid="stAlert"],
    [data-testid="stDataFrame"],
    [data-testid="stDataEditor"] {{
        border-radius: 0.7rem;
    }}
    /* Ảnh xem trước bo góc nhẹ cho gọn giao diện */
    [data-testid="stImage"] img {{
        border-radius: 0.5rem;
    }}
    /* Thẻ Chắc chắn: viền trái và chữ/số theo màu xanh lá của nhóm */
    div.st-key-the_chac_chan {{
        border-left: 5px solid {mau_chac_chan};
        background-color: {nen_chac_chan};
        border-radius: 0.75rem;
        padding: 0.5rem 0.75rem;
    }}
    div.st-key-the_chac_chan [data-testid="stMetricValue"],
    div.st-key-the_chac_chan [data-testid="stMetricLabel"] {{
        color: {mau_chac_chan};
    }}
    /* Thẻ Cần xem lại: viền trái và chữ/số theo màu vàng cam của nhóm */
    div.st-key-the_can_xem_lai {{
        border-left: 5px solid {mau_can_xem_lai};
        background-color: {nen_can_xem_lai};
        border-radius: 0.75rem;
        padding: 0.5rem 0.75rem;
    }}
    div.st-key-the_can_xem_lai [data-testid="stMetricValue"],
    div.st-key-the_can_xem_lai [data-testid="stMetricLabel"] {{
        color: {mau_can_xem_lai};
    }}
    /* Thẻ Chưa rõ: viền trái và chữ/số theo màu đỏ của nhóm */
    div.st-key-the_chua_ro {{
        border-left: 5px solid {mau_chua_ro};
        background-color: {nen_chua_ro};
        border-radius: 0.75rem;
        padding: 0.5rem 0.75rem;
    }}
    div.st-key-the_chua_ro [data-testid="stMetricValue"],
    div.st-key-the_chua_ro [data-testid="stMetricLabel"] {{
        color: {mau_chua_ro};
    }}
    /* Tab 3 nhóm: bo góc và tô màu theo vị trí 1-2-3 (chỉ trang trí) */
    div[data-baseweb="tab-list"] button[data-baseweb="tab"] {{
        border-radius: 0.6rem 0.6rem 0 0;
        font-weight: 600;
    }}
    div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(1) {{
        color: {mau_chac_chan};
    }}
    div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(2) {{
        color: {mau_can_xem_lai};
    }}
    div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(3) {{
        color: {mau_chua_ro};
    }}
    div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(1)[aria-selected="true"] {{
        border-bottom: 3px solid {mau_chac_chan};
    }}
    div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(2)[aria-selected="true"] {{
        border-bottom: 3px solid {mau_can_xem_lai};
    }}
    div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(3)[aria-selected="true"] {{
        border-bottom: 3px solid {mau_chua_ro};
    }}
    /* G13.02: 2 tab nhập ảnh giữ màu trung tính, không dùng màu 3 nhóm kết quả */
    div.st-key-khu_nhap_anh div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(1),
    div.st-key-khu_nhap_anh div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(2) {{
        color: #4b5563;
    }}
    div.st-key-khu_nhap_anh div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(1)[aria-selected="true"],
    div.st-key-khu_nhap_anh div[data-baseweb="tab-list"] button[data-baseweb="tab"]:nth-of-type(2)[aria-selected="true"] {{
        border-bottom: 3px solid #4b5563;
    }}
    /* Ẩn menu mặc định (ba chấm) ở góc trên bên phải */
    #MainMenu {{
        visibility: hidden;
    }}
    </style>
    """


# Đổi số byte sang chuỗi MB dễ đọc (2 chữ số thập phân)
def _hien_thi_mb(so_byte):
    # Chia cho 1024 * 1024 rồi định dạng cố định 2 chữ số thập phân
    return f"{so_byte / (1024 * 1024):.2f}"


# Lấy câu hướng dẫn thân thiện từ mã kỹ thuật (và tên trường nếu có)
def lay_thong_bao_than_thien(ma, truong=None, thong_bao_goc=None):
    """Đổi mã kỹ thuật (L01..L13, mo, qua_toi...) thành câu tiếng Việt dễ hiểu."""
    # Chuẩn hóa mã về chuỗi, bỏ khoảng trắng thừa
    ma_chuan = str(ma or "").strip()
    # Đổi mã cảnh báo ảnh gốc ("mo", "qua_toi", ...) sang khóa trong bảng thông báo
    ma_chuan = ANH_XA_CANH_BAO_ANH.get(ma_chuan, ma_chuan)
    # Các mã gắn với một trường: ghép tên trường tiếng Việt nếu nhận ra
    if ma_chuan in BANG_THONG_BAO_THEO_TRUONG:
        # Lấy mẫu câu có tên trường và mẫu câu dự phòng khi thiếu/không rõ trường
        mau_co_truong, mau_khong_truong = BANG_THONG_BAO_THEO_TRUONG[ma_chuan]
        # Chỉ tra tên trường, tuyệt đối không dùng giá trị của trường
        ten_truong = TEN_TRUONG_HIEN_THI.get(str(truong or "").strip())
        # Có tên trường hợp lệ thì ghép vào câu
        if ten_truong:
            return mau_co_truong.format(truong=ten_truong)
        # Trường lạ hoặc thiếu thì bỏ phần tên trường
        return mau_khong_truong
    # Các mã cố định (lỗi chất lượng ảnh, L02, L03, L04, L08, L10, L12, L13)
    if ma_chuan in BANG_THONG_BAO_THAN_THIEN:
        return BANG_THONG_BAO_THAN_THIEN[ma_chuan]
    # Mã lạ: dùng câu gốc nếu có, không thì câu mặc định thân thiện
    if thong_bao_goc is not None and str(thong_bao_goc).strip():
        return str(thong_bao_goc).strip()
    return "Cần kiểm tra lại kết quả này."


# Thêm một câu vào danh sách nếu chưa có (giữ nguyên thứ tự xuất hiện)
def _them_cau_khong_trung(danh_sach, cau):
    # Bỏ qua câu rỗng hoặc câu đã xuất hiện
    if cau and cau not in danh_sach:
        danh_sach.append(cau)


# Lấy toàn bộ câu hướng dẫn thân thiện của một bản ghi để hiển thị
def thong_bao_cua_ban_ghi(ban_ghi):
    """Gom câu hướng dẫn thân thiện từ cảnh báo ảnh và lý do của bản ghi."""
    # Danh sách câu kết quả, không lặp lại
    ds_thong_bao = []
    # Cảnh báo chất lượng ảnh (mờ, tối, sáng, nhỏ) được ưu tiên hiển thị trước
    ds_canh_bao_anh = getattr(ban_ghi, "canh_bao_anh", None) or []
    # Đánh dấu đã có câu cho cảnh báo ảnh để không lặp lại lý do L04 chung
    co_canh_bao_anh = False
    # Duyệt từng mã cảnh báo ảnh và đổi sang câu hướng dẫn chụp lại
    for ma_anh in ds_canh_bao_anh:
        # Đổi mã ảnh ("mo", ...) thành câu thân thiện
        cau_anh = lay_thong_bao_than_thien(ma_anh)
        # Ghi nhận đã có câu cảnh báo ảnh
        if cau_anh:
            co_canh_bao_anh = True
        # Thêm câu vào kết quả, tránh trùng
        _them_cau_khong_trung(ds_thong_bao, cau_anh)
    # Duyệt các lý do nghiệp vụ (L01..L13) của bản ghi
    for ly_do in getattr(ban_ghi, "ly_do", None) or []:
        # Bỏ qua phần tử không đúng cấu trúc để app không sập
        if not isinstance(ly_do, dict):
            continue
        # Lấy mã lý do và tên trường liên quan (nếu có)
        ma = ly_do.get("ma")
        # Nếu đã có câu cụ thể cho cảnh báo ảnh thì bỏ qua L04 chung để khỏi lặp
        if ma == "L04" and co_canh_bao_anh:
            continue
        # Đổi mã lý do thành câu thân thiện, ghép tên trường tiếng Việt nếu có
        cau = lay_thong_bao_than_thien(ma, ly_do.get("truong"), ly_do.get("thong_bao"))
        # Thêm câu vào kết quả, tránh trùng
        _them_cau_khong_trung(ds_thong_bao, cau)
    # Bản ghi cần xem lại/chưa rõ nhưng không có lý do nào thì vẫn báo chung
    if not ds_thong_bao and getattr(ban_ghi, "trang_thai", None) in ("can_xem_lai", "chua_ro"):
        ds_thong_bao.append("Cần kiểm tra lại kết quả này.")
    # Trả về danh sách câu hướng dẫn thân thiện
    return ds_thong_bao


# Tạo bảng tra tên file tạm -> tên file gốc để hiển thị thân thiện
def _bang_ten_file_goc(ds_anh_tam):
    # Từ điển ánh xạ basename file tạm sang tên file gốc
    bang_ten = {}
    # Duyệt từng mục ảnh tạm trong phiên
    for muc in ds_anh_tam or []:
        # Bỏ qua mục không đúng cấu trúc
        if not isinstance(muc, dict):
            continue
        # Lấy đường dẫn file tạm và tên file gốc
        duong_dan_tam = muc.get("duong_dan_tam")
        ten_goc = muc.get("ten_goc")
        # Chỉ ghi nhận khi có đủ hai thông tin
        if duong_dan_tam and ten_goc:
            bang_ten[Path(str(duong_dan_tam)).name] = str(ten_goc)
    # Trả về bảng ánh xạ tên file
    return bang_ten


# Tăng số phiên bản bảng để st.data_editor làm mới dữ liệu sau khi lưu/đổi ảnh
def _tang_phien_ban_bang():
    """Cộng thêm 1 vào bộ đếm phiên bản bảng trong session_state."""
    # Đọc phiên bản hiện tại, phòng thủ nếu giá trị bị hỏng
    try:
        # Ép về số nguyên, mặc định 0 nếu chưa có
        phien_ban_hien_tai = int(st.session_state.get(KHOA_PHIEN_BAN_BANG, 0) or 0)
    # Không ép được số thì bắt đầu lại từ 0
    except (TypeError, ValueError):
        # Gán lại giá trị mặc định
        phien_ban_hien_tai = 0
    # Lưu phiên bản mới vào phiên làm việc
    st.session_state[KHOA_PHIEN_BAN_BANG] = phien_ban_hien_tai + 1


# Xóa kết quả xử lý cũ khi danh sách ảnh thay đổi
def _xoa_ket_qua_xu_ly():
    # Đặt kết quả về None để giao diện không hiển thị kết quả của lần chọn trước
    st.session_state[KHOA_KET_QUA] = None
    # Xóa bảng mã định danh vì các bản ghi cũ không còn dùng nữa
    st.session_state[KHOA_MA_BAN_GHI] = {}
    # Xóa thông báo lưu cũ để không hiện nhầm sang kết quả mới
    st.session_state[KHOA_THONG_BAO_LUU] = None
    # Xóa thông báo và trạng thái mở thay ảnh của các lần trước
    st.session_state[KHOA_THONG_BAO_XEM_LAI] = None
    st.session_state[KHOA_THONG_BAO_CHUA_RO] = None
    st.session_state[KHOA_THAY_ANH_DANG_MO] = None
    # Đặt lại phạm vi xuất về mặc định và bỏ xác nhận tải của kết quả cũ
    st.session_state[KHOA_PHAM_VI_XUAT] = NHAN_PHAM_VI_XUAT[PHAM_VI_XUAT_TAT_CA]
    st.session_state[KHOA_XAC_NHAN_XUAT] = False
    st.session_state[KHOA_DAU_VAN_TAY_XUAT] = None
    # G11.02: mỗi lô mới mặc định che số CCCD trên bảng tổng hợp
    st.session_state[KHOA_CHE_SO_CCCD] = True
    # Tăng phiên bản bảng để bảng sửa không giữ dữ liệu cũ
    _tang_phien_ban_bang()


# Cấp mã định danh duy nhất, bền vững cho từng bản ghi theo đối tượng
def _dam_bao_ma_ban_ghi(ket_qua, bang_ma=None):
    """Trả về bảng ánh xạ id(bản ghi) -> mã 'BG-0001'...; không dùng thứ tự dòng."""
    # Sao chép bảng ánh xạ cũ nếu hợp lệ, ngược lại tạo bảng rỗng
    bang_ma_moi = dict(bang_ma) if isinstance(bang_ma, dict) else {}
    # Tập các mã đã dùng để tránh cấp trùng mã cho bản ghi mới
    tap_ma_da_dung = {
        str(ma) for ma in bang_ma_moi.values() if isinstance(ma, str) and ma.strip()
    }
    # Tìm số thứ tự lớn nhất trong các mã dạng BG-xxxx đã có
    so_lon_nhat = 0
    # Duyệt từng mã đã dùng để tách phần số
    for ma in tap_ma_da_dung:
        # Chỉ xét mã bắt đầu bằng tiền tố BG-
        if not ma.startswith("BG-"):
            # Bỏ qua mã không đúng dạng
            continue
        # Thử đổi phần sau BG- thành số nguyên
        try:
            # Lấy số thứ tự của mã
            so_thu_tu = int(ma[3:])
        # Mã không phải số thì bỏ qua
        except ValueError:
            # Sang mã kế tiếp
            continue
        # Cập nhật số thứ tự lớn nhất nếu cần
        if so_thu_tu > so_lon_nhat:
            # Ghi nhận số lớn hơn
            so_lon_nhat = so_thu_tu
    # Không có kết quả đúng kiểu từ điển thì trả bảng ánh xạ hiện có
    if not isinstance(ket_qua, dict):
        # Trả bảng ánh xạ để nơi gọi dùng tiếp
        return bang_ma_moi
    # Duyệt đủ 3 nhóm để cấp mã cho mọi bản ghi chưa có mã
    for nhom in ("chac_chan", "can_xem_lai", "chua_ro"):
        # Lấy danh sách bản ghi của nhóm, phòng thủ nếu không phải list
        ds_ban_ghi = ket_qua.get(nhom)
        # Bỏ qua nếu giá trị không phải list/tuple
        if not isinstance(ds_ban_ghi, (list, tuple)):
            # Sang nhóm kế tiếp
            continue
        # Duyệt từng bản ghi trong nhóm
        for ban_ghi in ds_ban_ghi:
            # Dùng danh tính đối tượng làm khóa, không dùng tên file hay vị trí dòng
            khoa_doi_tuong = id(ban_ghi)
            # Lấy mã đã cấp trước đó nếu có
            ma_hien_tai = bang_ma_moi.get(khoa_doi_tuong)
            # Giữ nguyên mã cũ nếu đã hợp lệ
            if isinstance(ma_hien_tai, str) and ma_hien_tai.strip():
                # Sang bản ghi kế tiếp
                continue
            # Tăng số thứ tự cho bản ghi mới
            so_lon_nhat += 1
            # Tạo mã mới dạng BG-0001
            ma_moi = f"BG-{so_lon_nhat:04d}"
            # Phòng thủ nếu mã mới đã tồn tại trong tập mã
            while ma_moi in tap_ma_da_dung:
                # Tăng tiếp cho đến khi không trùng
                so_lon_nhat += 1
                # Sinh lại mã mới
                ma_moi = f"BG-{so_lon_nhat:04d}"
            # Lưu mã mới theo danh tính đối tượng bản ghi
            bang_ma_moi[khoa_doi_tuong] = ma_moi
            # Ghi nhận mã vừa dùng
            tap_ma_da_dung.add(ma_moi)
    # Trả về bảng ánh xạ đầy đủ
    return bang_ma_moi


# Chuyển một bản ghi sang nhóm mới trong kết quả thuần (không đụng giao diện)
def _chuyen_nhom_trong_ket_qua(ket_qua, ma_ban_ghi, bang_ma, nhom_moi):
    """Trả (kết quả mới, đã chuyển hay chưa); giữ nguyên mã và bản ghi khác."""
    # Chỉ xử lý khi kết quả là từ điển và nhóm đích hợp lệ
    if not isinstance(ket_qua, dict) or nhom_moi not in NHOM_HOP_LE:
        # Không đủ điều kiện thì trả nguyên kết quả cũ
        return ket_qua, False
    # Chuẩn hóa mã bản ghi cần chuyển
    ma_can_chuyen = str(ma_ban_ghi or "").strip()
    # Bảng ánh xạ mã phải là từ điển và mã phải khác rỗng
    if not ma_can_chuyen or not isinstance(bang_ma, dict):
        # Thiếu thông tin tra cứu thì không thay đổi gì
        return ket_qua, False
    # Tạo bản sao 3 danh sách nhóm để không làm hỏng kết quả cũ khi chưa chắc chắn
    ket_qua_moi = {
        nhom: (
            list(ket_qua.get(nhom))
            if isinstance(ket_qua.get(nhom), (list, tuple))
            else []
        )
        for nhom in NHOM_HOP_LE
    }
    # Biến lưu bản ghi tìm được và nhóm hiện tại của nó
    ban_ghi_can_chuyen = None
    nhom_hien_tai = None
    # Duyệt đủ 3 nhóm để tìm bản ghi theo đúng mã định danh
    for nhom in NHOM_HOP_LE:
        # Duyệt từng bản ghi trong nhóm
        for ban_ghi in ket_qua_moi[nhom]:
            # So khớp mã theo danh tính đối tượng, không theo tên file hay vị trí
            if bang_ma.get(id(ban_ghi)) == ma_can_chuyen:
                # Ghi nhận bản ghi cần chuyển
                ban_ghi_can_chuyen = ban_ghi
                # Ghi nhận nhóm hiện tại của bản ghi
                nhom_hien_tai = nhom
                # Dừng tìm trong nhóm này
                break
        # Đã tìm thấy thì không cần duyệt nhóm tiếp theo
        if ban_ghi_can_chuyen is not None:
            # Thoát vòng lặp nhóm
            break
    # Không tìm thấy mã thì trả nguyên kết quả cũ, không gây lỗi
    if ban_ghi_can_chuyen is None:
        # Báo chưa chuyển
        return ket_qua, False
    # Trạng thái hiện tại trên bản ghi có thể đã đúng nhóm đích chưa
    trang_thai_cu = getattr(ban_ghi_can_chuyen, "trang_thai", None)
    # Nếu bản ghi đã ở đúng nhóm và đúng trạng thái thì không cần làm gì
    if nhom_hien_tai == nhom_moi and trang_thai_cu == nhom_moi:
        # Báo không có thay đổi
        return ket_qua, False
    # Gỡ bản ghi khỏi nhóm hiện tại nếu khác nhóm đích
    if nhom_hien_tai != nhom_moi:
        # Xóa đúng đối tượng bản ghi khỏi danh sách nhóm cũ
        ket_qua_moi[nhom_hien_tai].remove(ban_ghi_can_chuyen)
        # Thêm bản ghi vào cuối nhóm mới, giữ nguyên đối tượng và mã cũ
        ket_qua_moi[nhom_moi].append(ban_ghi_can_chuyen)
    # Cập nhật trạng thái trên chính bản ghi đó để các bước sau đọc đúng nhóm
    ban_ghi_can_chuyen.trang_thai = nhom_moi
    # Trả kết quả mới cùng cờ đã chuyển
    return ket_qua_moi, True


# Chuyển bản ghi giữa các nhóm và cập nhật giao diện ngay bằng st.rerun
def chuyen_nhom(ma_ban_ghi, nhom_moi):
    """Đổi nhóm bản ghi trong session_state rồi gọi st.rerun để thẻ/tab cập nhật."""
    # Đọc kết quả hiện tại từ session_state để tránh mất dữ liệu khi rerun
    ket_qua_hien_tai = st.session_state.get(KHOA_KET_QUA)
    # Đọc bảng ánh xạ mã bản ghi đã cấp trong phiên
    bang_ma_hien_tai = st.session_state.get(KHOA_MA_BAN_GHI)
    # Thực hiện chuyển nhóm trên bản sao dữ liệu thuần
    ket_qua_moi, da_chuyen = _chuyen_nhom_trong_ket_qua(
        ket_qua_hien_tai, ma_ban_ghi, bang_ma_hien_tai, nhom_moi
    )
    # Không tìm thấy hoặc không đổi được thì dừng, không rerun vô ích
    if not da_chuyen:
        # Báo không chuyển được để nơi gọi biết
        return False
    # Ghi kết quả mới vào session_state trước khi rerun để không mất trạng thái
    st.session_state[KHOA_KET_QUA] = ket_qua_moi
    # Tăng phiên bản bảng để bảng sửa Chắc chắn làm mới đúng danh sách
    _tang_phien_ban_bang()
    # Yêu cầu Streamlit dựng lại giao diện để thẻ và tên tab cập nhật số lượng
    st.rerun()
    # Trả True cho trường hợp hàm rerun được thay bằng hàm giả khi kiểm thử
    return True


# Tạo khóa so sánh danh sách lý do mà không phụ thuộc thứ tự khóa trong dict
def _khoa_danh_sach_ly_do(ds_ly_do):
    """Đổi danh sách LyDo thành tuple (ma, truong, thong_bao) để so sánh."""
    # Danh sách khóa chuẩn hóa
    ds_khoa = []
    # Duyệt từng phần tử, chấp nhận cả phần tử lỗi định dạng
    for ly_do in ds_ly_do or []:
        # Phần tử chuẩn là dict có đủ 3 khóa
        if isinstance(ly_do, dict):
            # Ghi nhận bộ ba nhận diện lý do
            ds_khoa.append(
                (ly_do.get("ma"), ly_do.get("truong"), ly_do.get("thong_bao"))
            )
        # Phần tử lạ giữ nguyên dạng chuỗi để không làm sập
        else:
            # Ghi nhận để so sánh
            ds_khoa.append((None, None, str(ly_do)))
    # Trả tuple để so sánh nhanh và ổn định
    return tuple(ds_khoa)


# Cho biết một mã lý do có phải loại cứng không (mã lạ mặc định coi là cứng)
def _la_ly_do_cung(ma):
    """Trả True nếu mã lý do là loại cứng; chỉ các mã trong MA_LY_DO_MEM là mềm."""
    # Mã rỗng hoặc không nhận diện được coi là cứng để an toàn
    return str(ma or "").strip() not in MA_LY_DO_MEM


# Lấy số phiên bản form hiện tại của một mã bản ghi
def _lay_phieu_ban_form(ma_ban_ghi):
    """Trả số phiên bản form của bản ghi, mặc định 0 nếu chưa có."""
    # Đọc bảng phiên bản form trong session_state, phòng thủ nếu hỏng
    bang_phien_ban = st.session_state.get(KHOA_PHIEU_BAN_FORM)
    # Chỉ dùng khi là từ điển
    if not isinstance(bang_phien_ban, dict):
        # Coi như chưa có phiên bản nào
        return 0
    # Ép giá trị về số nguyên, lỗi thì quay về 0
    try:
        # Lấy phiên bản theo mã bản ghi
        return int(bang_phien_ban.get(str(ma_ban_ghi), 0) or 0)
    # Giá trị hỏng không làm sập giao diện
    except (TypeError, ValueError):
        # Dùng phiên bản gốc
        return 0


# Tăng số phiên bản form của một bản ghi để làm mới các ô nhập sau thao tác
def _tang_phieu_ban_form(ma_ban_ghi):
    """Cộng thêm 1 vào phiên bản form của đúng mã bản ghi."""
    # Lấy bảng phiên bản hiện tại, nếu chưa có thì tạo từ điển mới
    bang_phien_ban = st.session_state.get(KHOA_PHIEU_BAN_FORM)
    # Nếu giá trị không phải từ điển thì thay bằng từ điển rỗng
    if not isinstance(bang_phien_ban, dict):
        # Tạo từ điển mới
        bang_phien_ban = {}
    # Đọc phiên bản hiện tại của bản ghi này
    phien_ban_hien_tai = _lay_phieu_ban_form(ma_ban_ghi)
    # Ghi phiên bản mới tăng thêm 1
    bang_phien_ban[str(ma_ban_ghi)] = phien_ban_hien_tai + 1
    # Lưu lại vào session_state để lần rerun sau dùng đúng khóa widget mới
    st.session_state[KHOA_PHIEU_BAN_FORM] = bang_phien_ban


# Tìm đường dẫn ảnh gốc trong danh sách ảnh tạm theo tên file của bản ghi
def _tim_duong_dan_anh(ban_ghi, ds_anh_tam):
    """Trả đường dẫn ảnh còn tồn tại của bản ghi, hoặc None nếu không tìm thấy."""
    # Lấy tên file đang lưu trên bản ghi (thường là tên file tạm)
    ten_file = getattr(ban_ghi, "ten_file", None)
    # Không có tên file thì không tìm được ảnh
    if not ten_file:
        # Trả None an toàn
        return None
    # Tách phần tên file cuối cùng để so khớp
    ten_can_tim = Path(str(ten_file)).name
    # Duyệt danh sách ảnh tạm của phiên
    for muc in ds_anh_tam or []:
        # Bỏ qua mục không đúng cấu trúc
        if not isinstance(muc, dict):
            # Sang mục kế tiếp
            continue
        # Lấy đường dẫn file tạm
        duong_dan_tam = muc.get("duong_dan_tam")
        # Bỏ qua mục thiếu đường dẫn
        if not duong_dan_tam:
            # Sang mục kế tiếp
            continue
        # So tên file tạm với tên file trên bản ghi
        if Path(str(duong_dan_tam)).name == ten_can_tim:
            # Đường dẫn phải còn tồn tại trên đĩa mới hiển thị được
            if Path(str(duong_dan_tam)).is_file():
                # Trả đường dẫn ảnh gốc
                return str(duong_dan_tam)
            # File đã mất thì dừng tìm
            return None
    # Không tìm thấy ảnh tương ứng
    return None


# Xác định các trường đang bị nghi ngờ để tô vàng trên form
def _cac_truong_can_to_vang(ban_ghi):
    """Trả tập tên trường có lý do nghi ngờ gắn với trường đó."""
    # Tập tên trường cần tô vàng
    tap_truong = set()
    # Duyệt từng lý do của bản ghi
    for ly_do in getattr(ban_ghi, "ly_do", None) or []:
        # Bỏ qua phần tử không đúng cấu trúc
        if not isinstance(ly_do, dict):
            # Sang lý do kế tiếp
            continue
        # Lấy tên trường liên quan
        truong = ly_do.get("truong")
        # Chỉ nhận trường thuộc 8 trường dữ liệu CCCD
        if truong in COT_DU_LIEU_BANG:
            # Ghi nhận trường cần tô vàng
            tap_truong.add(truong)
    # Trả tập trường cần tô vàng
    return tap_truong


# Áp dụng giá trị từ form vào bản ghi, trả về tập trường thực sự thay đổi
def _ap_dung_gia_tri_form(ban_ghi, gia_tri_form):
    """Cập nhật các trường dữ liệu từ dict form; trả tập trường đã đổi."""
    # Tập tên trường có thay đổi
    tap_truong_doi = set()
    # Chỉ duyệt khi giá trị form là từ điển
    if not isinstance(gia_tri_form, dict):
        # Không có gì để áp dụng
        return tap_truong_doi
    # Duyệt mọi trường dữ liệu được hiển thị trên form
    for truong in COT_DU_LIEU_BANG:
        # Bỏ qua trường không có trên form
        if truong not in gia_tri_form:
            # Sang trường kế tiếp
            continue
        # Chuẩn hóa giá trị người dùng nhập, ô trống thành None
        gia_tri_moi = _chuan_hoa_gia_tri_truong(truong, gia_tri_form.get(truong))
        # Chuẩn hóa giá trị cũ để so sánh công bằng (cùng chuẩn với giá trị mới)
        gia_tri_cu = _chuan_hoa_gia_tri_truong(
            truong, getattr(ban_ghi, truong, None)
        )
        # Không đổi thì giữ nguyên giá trị cũ
        if gia_tri_moi == gia_tri_cu:
            # Sang trường kế tiếp
            continue
        # Ghi giá trị mới vào bản ghi
        setattr(ban_ghi, truong, gia_tri_moi)
        # Ghi nhận trường này đã đổi
        tap_truong_doi.add(truong)
    # Trả tập trường đã đổi
    return tap_truong_doi


# Đồng bộ lý do L10 trên toàn lô mà không đụng bản ghi đã xác nhận
def _dong_bo_l10(ket_qua, ds_ban_ghi_vua_kiem_tra=None, ds_id_doi_so_cccd=None):
    """Cập nhật L10 cho bản ghi chưa xác nhận; trả tập id bản ghi bị ảnh hưởng."""
    # Không có kết quả hợp lệ thì không có gì để đồng bộ
    if not isinstance(ket_qua, dict):
        # Trả tập rỗng
        return set()
    # Gom toàn bộ bản ghi của cả 3 nhóm theo thứ tự cố định
    tat_ca_ban_ghi = []
    # Duyệt từng nhóm hợp lệ
    for nhom in NHOM_HOP_LE:
        # Lấy danh sách bản ghi của nhóm
        ds_nhom = ket_qua.get(nhom)
        # Chỉ gom khi là list/tuple
        if isinstance(ds_nhom, (list, tuple)):
            # Nối vào danh sách chung
            tat_ca_ban_ghi.extend(ds_nhom)
    # Tập id các bản ghi vừa được kiểm tra lại
    tap_vua_kiem_tra = {
        id(ban_ghi)
        for ban_ghi in (ds_ban_ghi_vua_kiem_tra or [])
        if ban_ghi is not None
    }
    # Tập id bản ghi vừa đổi số CCCD (kể cả bản ghi đã xác nhận cũng được cập nhật)
    try:
        # Đổi sang set để tra cứu nhanh
        tap_doi_so_cccd = {int(ma) for ma in (ds_id_doi_so_cccd or [])}
    # Giá trị lạ thì coi như không có
    except (TypeError, ValueError):
        # Tập rỗng an toàn
        tap_doi_so_cccd = set()
    # Gom các bản ghi theo số CCCD hợp lệ 12 chữ số để phát hiện trùng
    nhom_theo_so_cccd = {}
    # Duyệt từng bản ghi trong toàn lô
    for ban_ghi in tat_ca_ban_ghi:
        # Lấy số CCCD của bản ghi
        so_cccd = getattr(ban_ghi, "so_cccd", None)
        # Chỉ xét khi số CCCD là chuỗi
        if not isinstance(so_cccd, str):
            # Bỏ qua None hoặc sai kiểu
            continue
        # Bỏ khoảng trắng hai đầu trước khi kiểm tra
        so_sach = so_cccd.strip()
        # Bỏ qua số rỗng hoặc không đủ 12 chữ số
        if not so_sach or kiem_tra_so_cccd(so_sach) != []:
            # Không đưa vào nhóm trùng
            continue
        # Thêm bản ghi vào nhóm của số CCCD này
        nhom_theo_so_cccd.setdefault(so_sach, []).append(ban_ghi)
    # Tập id các bản ghi cần phân loại lại
    tap_anh_huong = set(tap_vua_kiem_tra)
    # Duyệt từng bản ghi để cập nhật đúng lý do L10
    for ban_ghi in tat_ca_ban_ghi:
        # Bản ghi đã xác nhận thì không đụng, trừ khi chính nó vừa đổi số CCCD
        da_xac_nhan = bool(getattr(ban_ghi, "da_xac_nhan", False))
        # Chỉ bỏ qua bản ghi đã xác nhận không nằm trong tập đổi số CCCD
        if da_xac_nhan and id(ban_ghi) not in tap_doi_so_cccd:
            # Giữ nguyên lý do và nhóm của bản ghi đã xác nhận
            continue
        # Chuẩn hóa danh sách lý do hiện có
        ds_ly_do = getattr(ban_ghi, "ly_do", None)
        # Nếu ly_do hỏng thì coi như rỗng
        if not isinstance(ds_ly_do, list):
            # Danh sách rỗng an toàn
            ds_ly_do = []
        # Tách lý do khác L10 và lý do L10 cũ
        ly_do_khac = []
        # Danh sách L10 cũ để so sánh
        ly_do_l10_cu = []
        # Duyệt từng lý do
        for ly_do in ds_ly_do:
            # Lý do L10 chuẩn là dict có mã L10
            if isinstance(ly_do, dict) and ly_do.get("ma") == "L10":
                # Ghi vào danh sách L10 cũ
                ly_do_l10_cu.append(ly_do)
            # Các lý do khác giữ nguyên
            else:
                # Ghi vào danh sách giữ nguyên
                ly_do_khac.append(ly_do)
        # Danh sách L10 mới sẽ gắn cho bản ghi này
        ly_do_l10_moi = []
        # Lấy số CCCD đã chuẩn hóa để tra nhóm trùng
        so_cccd = getattr(ban_ghi, "so_cccd", None)
        # Chỉ tra nhóm khi số CCCD là chuỗi hợp lệ
        if isinstance(so_cccd, str):
            # Lấy các bản ghi khác cùng số CCCD hợp lệ
            ds_cung_nhom = nhom_theo_so_cccd.get(so_cccd.strip(), [])
        # Không phải chuỗi thì không có nhóm trùng
        else:
            # Danh sách rỗng
            ds_cung_nhom = []
        # Có từ 2 bản ghi cùng số CCCD mới sinh L10
        if len(ds_cung_nhom) >= 2:
            # Duyệt từng bản ghi khác trong cùng nhóm
            for ban_ghi_khac in ds_cung_nhom:
                # Bỏ qua chính bản ghi hiện tại
                if ban_ghi_khac is ban_ghi:
                    # Sang bản ghi khác
                    continue
                # Lấy tên file của bản ghi trùng để đưa vào thông báo
                ten_file_khac = getattr(ban_ghi_khac, "ten_file", None) or "?"
                # Tạo lý do L10 đúng mẫu của G7
                ly_do_l10_moi.append(
                    tao_ly_do(
                        "L10",
                        "so_cccd",
                        f"Trùng số CCCD với ảnh {ten_file_khac}",
                    )
                )
        # Chỉ thay đổi khi danh sách L10 mới khác L10 cũ
        if _khoa_danh_sach_ly_do(ly_do_l10_cu) != _khoa_danh_sach_ly_do(
            ly_do_l10_moi
        ):
            # Ghép lý do khác với L10 mới, không đụng lý do khác
            ban_ghi.ly_do = ly_do_khac + ly_do_l10_moi
            # Ghi nhận bản ghi bị ảnh hưởng để phân loại lại
            tap_anh_huong.add(id(ban_ghi))
    # Trả tập id bản ghi cần phân loại lại
    return tap_anh_huong


# Phân loại lại đúng các bản ghi bị ảnh hưởng và gom lại 3 nhóm
def _phan_loai_va_gom_nhom(ket_qua, tap_anh_huong, cau_hinh=None):
    """Chạy phan_loai cho bản ghi bị ảnh hưởng rồi trả kết quả 3 nhóm mới."""
    # Không có kết quả hợp lệ thì trả nguyên trạng
    if not isinstance(ket_qua, dict):
        # Trả nguyên dữ liệu đầu vào
        return ket_qua
    # Dùng cấu hình truyền vào nếu hợp lệ, ngược lại dùng cấu hình chuẩn
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Chuẩn hóa tập id cần phân loại lại
    try:
        # Dùng set để tra cứu nhanh
        tap_can_phan_loai = {int(ma) for ma in (tap_anh_huong or [])}
    # Giá trị lạ thì coi như rỗng
    except (TypeError, ValueError):
        # Tập rỗng an toàn
        tap_can_phan_loai = set()
    # Tạo kết quả mới với 3 danh sách rỗng
    ket_qua_moi = {nhom: [] for nhom in NHOM_HOP_LE}
    # Duyệt từng nhóm theo thứ tự cố định
    for nhom in NHOM_HOP_LE:
        # Lấy danh sách bản ghi của nhóm cũ
        ds_nhom = ket_qua.get(nhom)
        # Chỉ duyệt khi là list/tuple
        if not isinstance(ds_nhom, (list, tuple)):
            # Sang nhóm kế tiếp
            continue
        # Duyệt từng bản ghi của nhóm
        for ban_ghi in ds_nhom:
            # Bản ghi nằm trong tập ảnh hưởng thì phân loại lại theo G7
            if id(ban_ghi) in tap_can_phan_loai:
                # Cập nhật và lấy trạng thái mới
                trang_thai_moi = phan_loai(ban_ghi, cau_hinh=cau_hinh_dung)
                # Trạng thái lạ quy về chua_ro để không làm mất bản ghi
                if trang_thai_moi not in NHOM_HOP_LE:
                    # Gán nhóm an toàn
                    trang_thai_moi = "chua_ro"
                    # Ghi lại trạng thái trên bản ghi
                    ban_ghi.trang_thai = trang_thai_moi
                # Thêm bản ghi vào nhóm mới tương ứng
                ket_qua_moi[trang_thai_moi].append(ban_ghi)
            # Bản ghi không bị ảnh hưởng giữ nguyên nhóm cũ
            else:
                # Thêm vào đúng nhóm cũ
                ket_qua_moi[nhom].append(ban_ghi)
    # Trả kết quả mới
    return ket_qua_moi


# Kiểm tra lại danh sách bản ghi vừa sửa rồi đồng bộ L10 đúng phạm vi
def _kiem_tra_lai_cac_ban_ghi(
    ket_qua, ds_ban_ghi_vua_kiem_tra, ds_id_doi_so_cccd=None, cau_hinh=None
):
    """Xóa lý do cũ, chạy lại G7 cho bản ghi vừa sửa và cập nhật kết quả."""
    # Dùng cấu hình truyền vào nếu hợp lệ, ngược lại dùng cấu hình chuẩn
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Danh sách bản ghi hợp lệ cần kiểm tra lại
    ds_can_kiem_tra = [
        ban_ghi
        for ban_ghi in (ds_ban_ghi_vua_kiem_tra or [])
        if ban_ghi is not None
    ]
    # Duyệt từng bản ghi vừa sửa
    for ban_ghi in ds_can_kiem_tra:
        # Xóa toàn bộ lý do cũ để kiểm tra lại từ đầu
        ban_ghi.ly_do = []
        # Thu thập lại lý do L01, L04... L12 bằng đúng hàm G7
        thu_thap_ly_do(ban_ghi, cau_hinh=cau_hinh_dung)
    # Đồng bộ L10 trên toàn lô nhưng chỉ cập nhật bản ghi được phép
    tap_anh_huong = _dong_bo_l10(
        ket_qua, ds_can_kiem_tra, ds_id_doi_so_cccd
    )
    # Thêm chính các bản ghi vừa sửa vào tập phân loại lại
    tap_anh_huong.update(id(ban_ghi) for ban_ghi in ds_can_kiem_tra)
    # Phân loại lại và gom nhóm
    return _phan_loai_va_gom_nhom(ket_qua, tap_anh_huong, cau_hinh_dung)


# Xác nhận đúng một bản ghi Cần xem lại theo quy tắc mục 8
def _xac_nhan_dung_trong_ket_qua(
    ket_qua,
    ban_ghi,
    ds_id_doi_so_cccd=None,
    cau_hinh=None,
    gia_tri_form=None,
):
    """Chạy lại kiểm tra; chỉ đặt da_xac_nhan khi không còn lý do cứng."""
    # Dùng cấu hình hợp lệ
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Chuẩn hóa danh sách id bản ghi vừa đổi số CCCD
    try:
        # Sao chép để không làm đổi tham số của nơi gọi
        ds_id_doi_so_cccd_dung = {
            int(ma) for ma in (ds_id_doi_so_cccd or [])
        }
    # Giá trị lạ thì coi như chưa có
    except (TypeError, ValueError):
        # Tập rỗng an toàn
        ds_id_doi_so_cccd_dung = set()
    # Áp dụng dữ liệu người dùng đang thấy trên form trước khi kiểm tra
    if isinstance(gia_tri_form, dict):
        # Ghi các trường thực sự đổi vào bản ghi
        tap_truong_doi = _ap_dung_gia_tri_form(ban_ghi, gia_tri_form)
        # Có chỉnh dữ liệu thì coi như dữ liệu nhập tay mới
        if tap_truong_doi:
            # Đánh dấu dữ liệu do người dùng nhập/sửa
            ban_ghi.nhap_tay = True
            # Chưa xác nhận để lần kiểm tra này tự sinh L12 nếu cần
            ban_ghi.da_xac_nhan = False
            # Đổi số CCCD thì bản ghi này cũng phải được cập nhật L10
            if "so_cccd" in tap_truong_doi:
                # Thêm id bản ghi vào tập đổi số CCCD
                ds_id_doi_so_cccd_dung.add(id(ban_ghi))
    # Xóa lý do cũ và chạy lại kiểm tra cho đúng bản ghi này
    ban_ghi.ly_do = []
    # Thu thập lý do hiện tại bằng đúng hàm G7
    thu_thap_ly_do(ban_ghi, cau_hinh=cau_hinh_dung)
    # Đồng bộ L10 toàn lô đúng phạm vi trước khi xét cứng/mềm
    tap_anh_huong = _dong_bo_l10(
        ket_qua, [ban_ghi], ds_id_doi_so_cccd_dung
    )
    # Kiểm tra bản ghi còn lý do cứng hay không
    co_ly_do_cung = any(
        # Phần tử lạ coi như cứng để an toàn
        (not isinstance(ly_do, dict)) or _la_ly_do_cung(ly_do.get("ma"))
        # Duyệt danh sách lý do hiện tại
        for ly_do in (ban_ghi.ly_do or [])
    )
    # Chỉ còn lý do mềm thì xác nhận và xóa toàn bộ lý do mềm
    if not co_ly_do_cung:
        # Đánh dấu người dùng đã xác nhận đúng
        ban_ghi.da_xac_nhan = True
        # Xóa các lý do mềm để bản ghi đủ điều kiện lên Chắc chắn
        ban_ghi.ly_do = []
    # Còn lý do cứng thì giữ trạng thái chưa xác nhận và giữ lý do để hiển thị
    else:
        # Không cho lên Chắc chắn khi còn lỗi cứng
        ban_ghi.da_xac_nhan = False
    # Luôn phân loại lại bản ghi vừa xác nhận
    tap_anh_huong.add(id(ban_ghi))
    # Phân loại lại các bản ghi bị ảnh hưởng và gom nhóm
    ket_qua_moi = _phan_loai_va_gom_nhom(ket_qua, tap_anh_huong, cau_hinh_dung)
    # Trả kết quả mới và cờ xác nhận thành công
    return ket_qua_moi, not co_ly_do_cung


# Áp dụng dữ liệu form Cần xem lại rồi kiểm tra lại, trả (kết quả, có đổi không)
def _ap_dung_form_can_xem_lai(ket_qua, ban_ghi, gia_tri_form, cau_hinh=None):
    """Lưu các trường người dùng sửa; chỉ kiểm tra lại khi thật sự có đổi."""
    # Dùng cấu hình hợp lệ
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Áp dụng giá trị form vào bản ghi và lấy tập trường đã đổi
    tap_truong_doi = _ap_dung_gia_tri_form(ban_ghi, gia_tri_form)
    # Không đổi ô nào thì trả nguyên kết quả, không chạy lại kiểm tra
    if not tap_truong_doi:
        # Trả kết quả cũ và báo không có thay đổi
        return ket_qua, False
    # Dữ liệu đã sửa tay nên đánh dấu nhập tay
    ban_ghi.nhap_tay = True
    # Dữ liệu sửa tay chưa được người dùng xác nhận
    ban_ghi.da_xac_nhan = False
    # Chỉ bản ghi vừa đổi số CCCD mới bắt buộc cập nhật L10
    ds_id_doi_so_cccd = [id(ban_ghi)] if "so_cccd" in tap_truong_doi else []
    # Chạy lại kiểm tra, đồng bộ L10 và phân loại lại đúng bản ghi này
    ket_qua_moi = _kiem_tra_lai_cac_ban_ghi(
        ket_qua, [ban_ghi], ds_id_doi_so_cccd, cau_hinh_dung
    )
    # Trả kết quả mới và báo có thay đổi
    return ket_qua_moi, True


# Nhập tay dữ liệu cho bản ghi Chưa rõ rồi chạy lại kiểm tra
def _nhap_tay_ban_ghi_chua_ro(ket_qua, ban_ghi, gia_tri_form, cau_hinh=None):
    """Đặt dữ liệu nhập tay, kiểm tra lại; không bao giờ lên thẳng Chắc chắn."""
    # Dùng cấu hình hợp lệ
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Ghi lại số CCCD cũ để biết bản ghi có đổi số CCCD hay không
    so_cccd_cu = _chuan_hoa_gia_tri_bang(getattr(ban_ghi, "so_cccd", None))
    # Áp dụng các trường người dùng nhập vào bản ghi
    tap_truong_doi = _ap_dung_gia_tri_form(ban_ghi, gia_tri_form or {})
    # Dữ liệu nhập từ người dùng nên ghi nguồn tay
    ban_ghi.nguon = "tay"
    # Đánh dấu là dữ liệu nhập tay
    ban_ghi.nhap_tay = True
    # Dữ liệu nhập tay chưa được xác nhận nên luôn sinh L12 (mềm)
    ban_ghi.da_xac_nhan = False
    # Kiểm tra số CCCD có đổi so với trước hay không
    so_cccd_moi = _chuan_hoa_gia_tri_bang(getattr(ban_ghi, "so_cccd", None))
    # Đổi số CCCD thì bản ghi này cũng được cập nhật L10
    ds_id_doi_so_cccd = (
        [id(ban_ghi)] if so_cccd_cu != so_cccd_moi or "so_cccd" in tap_truong_doi else []
    )
    # Xóa lý do cũ (L02/L03...), chạy lại thu_thap_ly_do và phân loại theo G7
    return _kiem_tra_lai_cac_ban_ghi(
        ket_qua, [ban_ghi], ds_id_doi_so_cccd, cau_hinh_dung
    )


# Thay một bản ghi cũ bằng bản ghi mới rồi đồng bộ L10, phân loại lại
def _thay_ban_ghi_trong_ket_qua(ket_qua, ban_ghi_cu, ban_ghi_moi, cau_hinh=None):
    """Trả (kết quả mới, đã thay hay chưa); bản ghi mới vào đúng nhóm của nó."""
    # Không đủ dữ liệu thì trả nguyên trạng
    if not isinstance(ket_qua, dict) or ban_ghi_cu is None or ban_ghi_moi is None:
        # Báo chưa thay
        return ket_qua, False
    # Dùng cấu hình hợp lệ
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Tạo kết quả tạm bỏ bản ghi cũ, giữ nguyên mọi bản ghi khác
    ket_qua_tam = {nhom: [] for nhom in NHOM_HOP_LE}
    # Cờ cho biết có tìm thấy bản ghi cũ không
    da_tim_thay = False
    # Duyệt đủ 3 nhóm theo thứ tự cố định
    for nhom in NHOM_HOP_LE:
        # Lấy danh sách bản ghi của nhóm
        ds_nhom = ket_qua.get(nhom)
        # Bỏ qua nếu không phải list/tuple
        if not isinstance(ds_nhom, (list, tuple)):
            # Sang nhóm kế tiếp
            continue
        # Duyệt từng bản ghi
        for ban_ghi in ds_nhom:
            # Gặp bản ghi cũ thì bỏ ra khỏi nhóm
            if ban_ghi is ban_ghi_cu:
                # Ghi nhận đã tìm thấy
                da_tim_thay = True
                # Không thêm vào kết quả tạm
                continue
            # Bản ghi khác giữ nguyên
            ket_qua_tam[nhom].append(ban_ghi)
    # Không tìm thấy bản ghi cũ thì không thay để tránh làm sai dữ liệu
    if not da_tim_thay:
        # Trả nguyên kết quả cũ
        return ket_qua, False
    # Lấy nhóm hiện tại của bản ghi mới theo kết quả pipeline
    nhom_moi = getattr(ban_ghi_moi, "trang_thai", None)
    # Trạng thái lạ quy về Chưa rõ cho an toàn
    if nhom_moi not in NHOM_HOP_LE:
        # Gán nhóm an toàn
        nhom_moi = "chua_ro"
        # Cập nhật lại trạng thái trên bản ghi mới
        ban_ghi_moi.trang_thai = nhom_moi
    # Thêm bản ghi mới vào nhóm của nó
    ket_qua_tam[nhom_moi].append(ban_ghi_moi)
    # Đồng bộ L10 toàn lô với bản ghi mới và không đụng bản ghi đã xác nhận khác
    tap_anh_huong = _dong_bo_l10(
        ket_qua_tam, [ban_ghi_moi], [id(ban_ghi_moi)]
    )
    # Luôn phân loại lại bản ghi mới
    tap_anh_huong.add(id(ban_ghi_moi))
    # Phân loại lại các bản ghi bị ảnh hưởng và gom nhóm
    ket_qua_moi = _phan_loai_va_gom_nhom(ket_qua_tam, tap_anh_huong, cau_hinh_dung)
    # Trả kết quả mới và báo đã thay
    return ket_qua_moi, True


# Đổi giá trị trường thành chuỗi để đưa vào bảng sửa
def _hien_thi_gia_tri_bang(gia_tri):
    """Trả về chuỗi hiển thị trên bảng; None thành chuỗi rỗng."""
    # Giá trị None hiển thị thành ô trống để người dùng dễ nhập
    if gia_tri is None:
        # Trả về chuỗi rỗng
        return ""
    # Các giá trị khác đổi về chuỗi, giữ nguyên số 0 đầu và định dạng ngày
    return str(gia_tri)


# Chuẩn hóa một ô người dùng nhập từ bảng sửa
def _chuan_hoa_gia_tri_bang(gia_tri):
    """Đổi ô trống/NaN thành None, còn lại bỏ khoảng trắng hai đầu."""
    # None coi như ô trống
    if gia_tri is None:
        # Trả về None để lưu đúng nghĩa thiếu dữ liệu
        return None
    # Kiểm tra NaN của pandas để tránh lưu chuỗi 'nan'
    try:
        # pd.isna trả True cho NaN/NaT
        if bool(pd.isna(gia_tri)):
            # Ô trống thành None
            return None
    # Giá trị phức tạp không kiểm tra được thì bỏ qua bước này
    except (TypeError, ValueError):
        # Tiếp tục xử lý như chuỗi bình thường
        pass
    # Đổi về chuỗi và bỏ khoảng trắng thừa hai đầu
    chuoi = str(gia_tri).strip()
    # Chuỗi rỗng sau khi bỏ khoảng trắng coi như thiếu dữ liệu
    if not chuoi:
        # Trả về None
        return None
    # Trả về chuỗi đã chuẩn hóa
    return chuoi


# Đổi giá trị một trường sang chuỗi hiển thị trên bảng/form (loại giấy tờ dùng nhãn tiếng Việt)
def _hien_thi_gia_tri_truong(truong, gia_tri):
    """Trả chuỗi hiển thị của trường; riêng loại giấy tờ đổi mã sang nhãn tiếng Việt."""
    # Loại giấy tờ hiển thị nhãn tiếng Việt thay vì mã kỹ thuật
    if truong == "loai_giay_to":
        # Chuẩn hóa mã rồi tra nhãn, thiếu thì để trống
        return NHAN_LOAI_GIAY_TO.get(chuan_hoa_loai_giay_to(gia_tri), "")
    # Các trường khác giữ cách hiển thị chung
    return _hien_thi_gia_tri_bang(gia_tri)


# Chuẩn hóa giá trị người dùng nhập từ bảng/form theo từng trường
def _chuan_hoa_gia_tri_truong(truong, gia_tri):
    """Nhận cả nhãn loại giấy tờ (không dấu cũng được) và trả mã chuẩn."""
    # Chuẩn hóa chung trước: ô trống thành None, bỏ khoảng trắng hai đầu
    gia_tri_sach = _chuan_hoa_gia_tri_bang(gia_tri)
    # Riêng loại giấy tờ cần đổi nhãn người dùng nhập về mã chuẩn
    if truong == "loai_giay_to":
        # Hàm dùng chung của models: nhận 'ho chieu', 'Hộ chiếu', ... -> 'ho_chieu'
        return chuan_hoa_loai_giay_to(gia_tri_sach)
    # Trường khác giữ giá trị đã chuẩn hóa chung
    return gia_tri_sach


# Lấy danh sách trường bắt buộc theo loại giấy tờ của một bản ghi
def _lay_truong_bat_buoc_theo_loai(cau_hinh_dung, loai_giay_to):
    """Trả danh sách trường bắt buộc; ưu tiên bảng theo loại, fallback mặc định."""
    # Chuẩn hóa loại giấy tờ về mã hợp lệ
    loai_chuan = chuan_hoa_loai_giay_to(loai_giay_to)
    # Đọc bảng cấu hình theo loại nếu có
    bang = (
        cau_hinh_dung.get("truong_bat_buoc_theo_loai")
        if isinstance(cau_hinh_dung, dict)
        else None
    )
    # Có mục đúng loại thì dùng mục đó
    if isinstance(bang, dict) and isinstance(bang.get(loai_chuan), (list, tuple)):
        # Trả bản sao danh sách
        return list(bang[loai_chuan])
    # CCCD giữ tương thích với khóa truong_bat_buoc riêng
    if loai_chuan == "cccd" and isinstance(cau_hinh_dung, dict):
        # Đọc danh sách truyền riêng
        ds_rieng = cau_hinh_dung.get("truong_bat_buoc")
        # Chỉ nhận list/tuple không rỗng
        if isinstance(ds_rieng, (list, tuple)) and ds_rieng:
            # Trả bản sao danh sách
            return list(ds_rieng)
    # Dự phòng theo hằng số mặc định của config
    return list(
        TRUONG_BAT_BUOC_THEO_LOAI.get(
            loai_chuan, TRUONG_BAT_BUOC_THEO_LOAI["cccd"]
        )
    )


# Tạo bảng dữ liệu cho tab Chắc chắn với cột mã định danh và tên cột tiếng Việt
def _tao_bang_chac_chan(ds_chac_chan, bang_ma, bang_ten_file=None, che_so_cccd=False):
    """Trả DataFrame gồm Mã bản ghi, Tên file và 8 cột; che số CCCD nếu bật cờ."""
    # Lấy danh sách cột theo đúng thứ tự hiển thị
    ds_cot = [COT_MA_BAN_GHI, COT_TEN_FILE, *COT_DU_LIEU_BANG.values()]
    # Chuẩn hóa danh sách bản ghi đầu vào để duyệt an toàn
    ds_ban_ghi = list(ds_chac_chan) if isinstance(ds_chac_chan, (list, tuple)) else []
    # Bảng ánh xạ mã hợp lệ, mặc định rỗng nếu đầu vào hỏng
    bang_ma_dung = bang_ma if isinstance(bang_ma, dict) else {}
    # Bảng đổi tên file tạm sang tên file gốc nếu có
    bang_ten_dung = bang_ten_file if isinstance(bang_ten_file, dict) else {}
    # Danh sách các dòng dữ liệu của bảng
    ds_dong = []
    # Duyệt từng bản ghi trong nhóm Chắc chắn
    for ban_ghi in ds_ban_ghi:
        # Lấy mã định danh duy nhất của bản ghi theo danh tính đối tượng
        ma_ban_ghi = bang_ma_dung.get(id(ban_ghi), "")
        # Lấy tên file đang lưu trên bản ghi (thường là tên file tạm)
        ten_file = _hien_thi_gia_tri_bang(getattr(ban_ghi, "ten_file", None))
        # Đổi sang tên file gốc để hiển thị thân thiện nếu ánh xạ được
        ten_hien_thi = bang_ten_dung.get(Path(ten_file).name, ten_file)
        # Tạo dòng mới với mã bản ghi, tên file và 8 trường dữ liệu
        dong = {
            # Mã định danh dùng để ghép khi lưu, không ghép theo thứ tự dòng
            COT_MA_BAN_GHI: "" if ma_ban_ghi is None else str(ma_ban_ghi),
            # Tên file gốc nếu có, không thì dùng tên file đang lưu trên bản ghi
            COT_TEN_FILE: ten_hien_thi,
        }
        # Điền từng trường dữ liệu vào cột tiếng Việt tương ứng
        for truong, ten_cot in COT_DU_LIEU_BANG.items():
            # Lấy giá trị trường trên bản ghi, thiếu thì coi như None
            gia_tri = getattr(ban_ghi, truong, None)
            # Đổi giá trị sang chuỗi hiển thị an toàn (loại giấy tờ dùng nhãn)
            gia_tri_hien_thi = _hien_thi_gia_tri_truong(truong, gia_tri)
            # G11.02: riêng cột số CCCD thì che còn 4 số cuối khi cờ đang bật
            if truong == "so_cccd" and che_so_cccd and gia_tri_hien_thi:
                # Che số CCCD theo đúng hàm che_so dùng chung với log
                gia_tri_hien_thi = che_so(gia_tri_hien_thi)
            # Ghi giá trị (có thể đã che) vào cột tiếng Việt
            dong[ten_cot] = gia_tri_hien_thi
        # Thêm dòng vào danh sách
        ds_dong.append(dong)
    # Tạo DataFrame với đầy đủ cột kể cả khi chưa có dòng nào
    return pd.DataFrame(ds_dong, columns=ds_cot)


# Áp dụng dữ liệu bảng đã sửa vào các bản ghi rồi kiểm tra, phân loại lại
def _ap_dung_sua_bang_chac_chan(
    ket_qua, bang_da_sua, bang_ma, cau_hinh=None, che_so_cccd=False
):
    """Ghép theo mã bản ghi, cập nhật dòng đổi, chạy lại G7 và trả (kết quả, số dòng đổi).

    Khi che_so_cccd=True (bảng đang che số CCCD), cột số CCCD bị bỏ qua hoàn toàn
    để ô hiển thị ********1234 không bao giờ ghi đè lên số CCCD thật trên bản ghi.
    """
    # Không có kết quả hoặc bảng không hợp lệ thì trả nguyên trạng
    if (
        not isinstance(ket_qua, dict)
        or not isinstance(bang_da_sua, pd.DataFrame)
        or bang_da_sua.empty
        or COT_MA_BAN_GHI not in bang_da_sua.columns
    ):
        # Không có dòng nào được lưu
        return ket_qua, 0
    # Bảng ánh xạ mã bản ghi dùng để tra cứu, mặc định rỗng
    bang_ma_dung = bang_ma if isinstance(bang_ma, dict) else {}
    # Chỉ cho phép sửa các bản ghi đang nằm trong nhóm Chắc chắn
    ds_chac_chan = ket_qua.get("chac_chan")
    # Phòng thủ nếu nhóm Chắc chắn không phải list
    if not isinstance(ds_chac_chan, (list, tuple)):
        # Coi như nhóm rỗng
        ds_chac_chan = []
    # Bảng tra mã bản ghi -> đối tượng bản ghi trong nhóm Chắc chắn
    ban_ghi_theo_ma = {}
    # Duyệt từng bản ghi Chắc chắn để ghi nhận mã của nó
    for ban_ghi in ds_chac_chan:
        # Lấy mã duy nhất theo danh tính đối tượng bản ghi
        ma_ban_ghi = bang_ma_dung.get(id(ban_ghi))
        # Chỉ nhận mã là chuỗi không rỗng
        if isinstance(ma_ban_ghi, str) and ma_ban_ghi.strip():
            # Ghi vào bảng tra mã
            ban_ghi_theo_ma[ma_ban_ghi] = ban_ghi
    # Danh sách bản ghi thực sự có thay đổi dữ liệu
    ds_da_sua = []
    # Tập id bản ghi vừa đổi số CCCD để đồng bộ L10 đúng phạm vi
    ds_id_doi_so_cccd = set()
    # Tập mã đã xử lý để tránh một bản ghi bị áp dụng hai lần
    da_xu_ly = set()
    # Duyệt từng dòng của bảng đã sửa; thứ tự dòng không ảnh hưởng
    for _, dong in bang_da_sua.iterrows():
        # Lấy mã bản ghi của dòng hiện tại
        ma_ban_ghi = _chuan_hoa_gia_tri_bang(dong.get(COT_MA_BAN_GHI))
        # Bỏ qua dòng không có mã hoặc mã đã xuất hiện trước đó
        if not ma_ban_ghi or ma_ban_ghi in da_xu_ly:
            # Sang dòng kế tiếp
            continue
        # Tra bản ghi theo mã, không dùng vị trí dòng
        ban_ghi = ban_ghi_theo_ma.get(ma_ban_ghi)
        # Bỏ qua dòng không khớp bản ghi nào đang ở nhóm Chắc chắn
        if ban_ghi is None:
            # Sang dòng kế tiếp
            continue
        # Đánh dấu mã này đã xử lý
        da_xu_ly.add(ma_ban_ghi)
        # Cờ cho biết bản ghi này có ô dữ liệu nào thay đổi không
        co_thay_doi = False
        # Duyệt từng trường dữ liệu được phép sửa
        for truong, ten_cot in COT_DU_LIEU_BANG.items():
            # Bỏ qua nếu bảng thiếu cột tương ứng
            if ten_cot not in bang_da_sua.columns:
                # Sang trường kế tiếp
                continue
            # Chuẩn hóa giá trị mới người dùng nhập vào ô
            gia_tri_moi = _chuan_hoa_gia_tri_truong(truong, dong.get(ten_cot))
            # G11.02: khi bảng đang che thì bỏ qua hẳn cột số CCCD, không ghi đè
            if truong == "so_cccd" and che_so_cccd:
                # Sang trường kế tiếp, giữ nguyên số CCCD thật trên bản ghi
                continue
            # Phòng thủ thêm: không bao giờ lưu giá trị đã bị che dấu sao vào số CCCD
            if (
                truong == "so_cccd"
                and isinstance(gia_tri_moi, str)
                and "*" in gia_tri_moi
            ):
                # Bỏ qua ô giống dạng đã che để tránh làm hỏng dữ liệu thật
                continue
            # Chuẩn hóa giá trị cũ đang có trên bản ghi để so sánh
            gia_tri_cu = _chuan_hoa_gia_tri_truong(
                truong, getattr(ban_ghi, truong, None)
            )
            # Nếu giá trị không đổi thì không ghi đè
            if gia_tri_moi == gia_tri_cu:
                # Sang trường kế tiếp
                continue
            # Cập nhật giá trị mới vào trường tương ứng của bản ghi
            setattr(ban_ghi, truong, gia_tri_moi)
            # Ghi nhận bản ghi có thay đổi
            co_thay_doi = True
            # Đổi số CCCD thì ghi nhớ để cập nhật L10 cho chính bản ghi này
            if truong == "so_cccd":
                # Lưu id bản ghi vừa đổi so_cccd
                ds_id_doi_so_cccd.add(id(ban_ghi))
        # Bản ghi không đổi ô nào thì giữ nguyên trạng thái cũ
        if not co_thay_doi:
            # Sang dòng kế tiếp
            continue
        # Dữ liệu đã sửa tay nên đánh dấu nhập tay
        ban_ghi.nhap_tay = True
        # Dữ liệu sửa tay mặc định chưa được người dùng xác nhận
        ban_ghi.da_xac_nhan = False
        # Xóa toàn bộ lý do cũ để kiểm tra lại từ đầu, tránh lý do tồn đọng
        ban_ghi.ly_do = []
        # Thêm bản ghi vào danh sách cần kiểm tra và phân loại lại
        ds_da_sua.append(ban_ghi)
    # Không có bản ghi nào thay đổi thì trả nguyên kết quả cũ
    if not ds_da_sua:
        # Báo số dòng đã sửa là 0
        return ket_qua, 0
    # Dùng cấu hình truyền vào nếu hợp lệ, ngược lại dùng cấu hình chuẩn
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Kiểm tra lại đúng các bản ghi vừa sửa; đồng bộ L10 mà không đụng bản ghi đã xác nhận
    ket_qua_moi = _kiem_tra_lai_cac_ban_ghi(
        ket_qua, ds_da_sua, ds_id_doi_so_cccd, cau_hinh_dung
    )
    # Trả về kết quả mới và số bản ghi đã sửa
    return ket_qua_moi, len(ds_da_sua)


# Đổi một chuỗi thành khóa an toàn cho key widget và class CSS
def _khoa_an_toan(chuoi):
    """Giữ chữ, số và dấu gạch dưới; ký tự khác đổi thành gạch dưới."""
    # Duyệt từng ký tự của chuỗi đầu vào
    return "".join(
        # Giữ ký tự chữ/số hoặc gạch dưới, còn lại thay bằng gạch dưới
        ky_tu if (ky_tu.isalnum() or ky_tu == "_") else "_"
        # Ép giá trị về chuỗi để không lỗi với None
        for ky_tu in str(chuoi or "")
    )


# Lưu thông báo của riêng từng tab để hiển thị sau khi st.rerun
def _dat_thong_bao_tab(khoa, noi_dung, loai="success"):
    """Lưu dict thông báo vào session_state theo khóa của tab."""
    # Chỉ lưu khi có nội dung để không hiện thông báo rỗng
    if noi_dung:
        # Lưu đủ loại và nội dung để tab tự chọn st.success/st.warning...
        st.session_state[khoa] = {
            "loai": str(loai or "info"),
            "noi_dung": str(noi_dung),
        }


# Hiển thị rồi xóa thông báo một lần của tab tương ứng
def _hien_thi_thong_bao_tab(khoa):
    """Lấy thông báo đã lưu, hiển thị đúng loại rồi xóa khỏi session_state."""
    # Lấy và xóa thông báo để không hiện lặp ở lần rerun sau
    thong_bao = st.session_state.pop(khoa, None)
    # Không có thông báo thì không làm gì
    if not thong_bao:
        # Kết thúc sớm
        return
    # Hỗ trợ cả trường hợp lưu chuỗi đơn
    if isinstance(thong_bao, str):
        # Chuỗi đơn mặc định là thông báo thành công
        st.success(thong_bao)
        # Kết thúc sớm
        return
    # Bỏ qua nếu dữ liệu thông báo không đúng dạng dict
    if not isinstance(thong_bao, dict):
        # Kết thúc sớm
        return
    # Lấy nội dung thông báo
    noi_dung = str(thong_bao.get("noi_dung", "") or "")
    # Không có nội dung thì bỏ qua
    if not noi_dung:
        # Kết thúc sớm
        return
    # Lấy loại thông báo
    loai = thong_bao.get("loai")
    # Hiển thị đúng thành phần Streamlit theo loại
    if loai == "success":
        # Thông báo thành công màu xanh
        st.success(noi_dung)
    elif loai == "warning":
        # Thông báo cảnh báo màu vàng
        st.warning(noi_dung)
    elif loai == "error":
        # Thông báo lỗi màu đỏ
        st.error(noi_dung)
    else:
        # Thông báo thường
        st.info(noi_dung)


# Hiển thị ảnh an toàn, bắt lỗi ảnh hỏng để giao diện không sập
def _hien_thi_anh_an_toan(duong_dan, caption=None, width="content"):
    """Gọi st.image; lỗi giải mã ảnh thì báo nhẹ và trả False."""
    # Bọc lời gọi st.image vì ảnh hỏng có thể ném lỗi giải mã
    try:
        # Hiển thị ảnh gốc theo đường dẫn file tạm
        st.image(str(duong_dan), caption=caption, width=width)
        # Báo đã hiển thị được
        return True
    # Ảnh hỏng/sai định dạng không làm sập giao diện
    except Exception:
        # Báo nhẹ để người dùng biết ảnh không xem được
        st.info("Không hiển thị được ảnh này.")
        # Báo chưa hiển thị được để không gắn nút phóng to
        return False


# Hộp thoại phóng to ảnh dùng st.dialog (G8.14)
@st.dialog("Ảnh gốc phóng to", width="large")
def _mo_dialog_anh_lon(duong_dan_anh, ten_hien_thi, khoa_dialog):
    """Mở hộp thoại có thanh trượt phóng to và khung kéo/scroll."""
    # Ghi tên file gốc để người dùng biết đang xem ảnh nào
    st.caption(f"Ảnh: {ten_hien_thi}")
    # Thanh trượt chọn mức phóng to từ 1x đến 3x
    ti_le_phong_to = st.slider(
        "Mức phóng to",
        min_value=1.0,
        max_value=3.0,
        value=1.5,
        step=0.25,
        key=f"thanh_truot_zoom_{khoa_dialog}",
    )
    # CSS cho khung ảnh lớn: cho kéo giãn kích thước và cuộn khi ảnh vượt khung
    css_khung_anh = f"""
    <style>
    /* Khung ảnh lớn có thể kéo đổi kích thước và cuộn nội dung */
    div.st-key-khung_anh_lon_{khoa_dialog} {{
        resize: both;
        overflow: auto;
        min-height: 220px;
        max-height: 70vh;
        border: 1px solid #DCE6F2;
    }}
    </style>
    """
    # Chèn CSS nhỏ cho đúng khung ảnh của hộp thoại
    st.markdown(css_khung_anh, unsafe_allow_html=True)
    # Tạo khung cố định chiều cao, cho phép cuộn nội dung ảnh
    with st.container(
        height=480,
        border=True,
        key=f"khung_anh_lon_{khoa_dialog}",
    ):
        # Tính chiều rộng ảnh theo mức phóng to người dùng chọn
        try:
            # Ép về số thực an toàn
            ti_le_dung = float(ti_le_phong_to)
        # Giá trị lạ thì quay về 1.5
        except (TypeError, ValueError):
            # Mức phóng to mặc định
            ti_le_dung = 1.5
        # Giới hạn tỷ lệ trong khoảng thanh trượt để chiều rộng luôn hợp lệ
        ti_le_dung = max(1.0, min(3.0, ti_le_dung))
        # Hiển thị ảnh lớn hơn theo tỷ lệ đã chọn
        _hien_thi_anh_an_toan(
            duong_dan_anh,
            caption=None,
            width=int(320 * ti_le_dung),
        )


# Hiển thị ảnh gốc của bản ghi kèm nút mở hộp thoại phóng to
def _hien_thi_anh_goc_co_zoom(ban_ghi, ds_anh_tam, bang_ten_file, ma_ban_ghi):
    """Vẽ ảnh gốc bên trái và nút Phóng to ảnh nếu ảnh xem được."""
    # Tìm đường dẫn ảnh tạm của bản ghi
    duong_dan_anh = _tim_duong_dan_anh(ban_ghi, ds_anh_tam)
    # Không có ảnh thì báo rõ thay vì làm sập giao diện
    if not duong_dan_anh:
        # Báo không tìm thấy ảnh gốc
        st.info("Không tìm thấy ảnh gốc của bản ghi này.")
        # Dừng ở đây
        return
    # Lấy tên file đang lưu trên bản ghi
    ten_file = str(getattr(ban_ghi, "ten_file", "") or "")
    # Đổi sang tên file gốc thân thiện nếu có bảng ánh xạ
    ten_hien_thi = (
        bang_ten_file.get(Path(ten_file).name, ten_file)
        if isinstance(bang_ten_file, dict)
        else ten_file
    )
    # Hiển thị ảnh gốc an toàn
    hien_duoc = _hien_thi_anh_an_toan(
        duong_dan_anh,
        caption=ten_hien_thi or None,
        width="stretch",
    )
    # Chỉ gắn nút phóng to khi ảnh thực sự hiển thị được
    if not hien_duoc:
        # Không vẽ nút phóng to cho ảnh hỏng
        return
    # Tạo khóa an toàn cho nút và hộp thoại
    khoa = _khoa_an_toan(ma_ban_ghi)
    # Nút mở hộp thoại phóng to ảnh
    if st.button("Phóng to ảnh", key=f"nut_phong_to_{khoa}"):
        # Mở hộp thoại có ảnh lớn, thanh trượt và khung cuộn
        _mo_dialog_anh_lon(duong_dan_anh, ten_hien_thi, khoa)


# Thực hiện thay ảnh cho một bản ghi Chưa rõ: lưu tạm, chạy pipeline, thay bản ghi
def _thuc_hien_thay_anh(
    ket_qua,
    ban_ghi_cu,
    ma_ban_ghi,
    tep_moi,
    ds_anh_tam,
    thu_muc_tam,
    cau_hinh=None,
):
    """Trả (thành công, kết quả mới, ds_anh_tam mới, bản ghi mới, lỗi)."""
    # Dùng cấu hình truyền vào nếu hợp lệ, ngược lại dùng cấu hình chuẩn
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Chưa chọn file thì báo và giữ nguyên dữ liệu cũ
    if tep_moi is None:
        # Trả lỗi thân thiện
        return (
            False,
            ket_qua,
            ds_anh_tam,
            None,
            "Hãy chọn ảnh mới trước khi xác nhận thay ảnh.",
        )
    # Lấy tên file an toàn của ảnh mới
    ten_file = _lam_sach_ten_file(getattr(tep_moi, "name", "") or "anh")
    # Lấy dung lượng file mới, phòng thủ nếu thiếu
    try:
        # Ép về số nguyên
        dung_luong = int(getattr(tep_moi, "size", 0) or 0)
    # Giá trị lạ coi như 0 byte để bước đọc thực tế tự kiểm tra
    except (TypeError, ValueError):
        # Dung lượng mặc định
        dung_luong = 0
    # Kiểm tra loại file và dung lượng bằng đúng hàm của app
    ds_ly_do = _kiem_tra_file(ten_file, dung_luong)
    # File không hợp lệ thì không đụng dữ liệu cũ
    if ds_ly_do:
        # Trả lỗi kèm lý do cụ thể
        return (
            False,
            ket_qua,
            ds_anh_tam,
            None,
            f"Không thể thay ảnh {ten_file}: {', '.join(ds_ly_do)}.",
        )
    # Đọc nội dung file mới
    try:
        # Streamlit UploadedFile có getvalue()
        noi_dung_moi = tep_moi.getvalue()
    # Không đọc được file thì báo lỗi
    except Exception:
        # Giữ nguyên dữ liệu cũ
        return (
            False,
            ket_qua,
            ds_anh_tam,
            None,
            "Không đọc được file ảnh mới, dữ liệu cũ được giữ nguyên.",
        )
    # Phòng thủ kiểm tra lại dung lượng thật của nội dung đọc được
    if len(noi_dung_moi) > DUNG_LUONG_TOI_DA_BYTE:
        # Trả lỗi quá dung lượng cho phép
        return (
            False,
            ket_qua,
            ds_anh_tam,
            None,
            f"Không thể thay ảnh {ten_file}: dung lượng "
            f"{_hien_thi_mb(len(noi_dung_moi))} MB vượt quá "
            f"{DUNG_LUONG_TOI_DA_MB} MB.",
        )
    # Lấy thư mục tạm của phiên; chưa có thì tạo mới
    if not thu_muc_tam:
        # Tạo/lấy thư mục tạm chuẩn của phiên
        thu_muc_tam = _lay_thu_muc_tam()
    # Ép về đối tượng Path để thao tác file
    thu_muc_dung = Path(str(thu_muc_tam))
    # Chuẩn bị đường dẫn ảnh mới nằm trong thư mục tạm của phiên
    try:
        # Đảm bảo thư mục tạm tồn tại
        thu_muc_dung.mkdir(parents=True, exist_ok=True)
        # Tạo tên file mới không trùng file đang có
        so_thu_tu = 1
        # Lặp đến khi tìm được đường dẫn chưa tồn tại
        while True:
            # Tên file thay thế gắn mã bản ghi để dễ đối chiếu
            duong_dan_moi = (
                thu_muc_dung
                / f"thay_{_khoa_an_toan(ma_ban_ghi)}_{so_thu_tu:03d}_{ten_file}"
            )
            # Đường dẫn chưa bị chiếm thì dùng
            if not duong_dan_moi.exists():
                # Thoát vòng lặp tìm tên
                break
            # Tăng số thứ tự để tránh ghi đè
            so_thu_tu += 1
        # Ghi nội dung ảnh mới vào thư mục tạm của phiên
        duong_dan_moi.write_bytes(noi_dung_moi)
    # Không ghi được file mới thì giữ nguyên dữ liệu cũ
    except Exception:
        # Giữ nguyên kết quả và thông báo lỗi
        return (
            False,
            ket_qua,
            ds_anh_tam,
            None,
            "Không lưu được ảnh mới vào thư mục tạm, dữ liệu cũ được giữ nguyên.",
        )
    # Chạy lại pipeline cho đúng ảnh mới
    try:
        # Xử lý một ảnh mới theo ngưỡng hiện tại, luôn tắt AI theo yêu cầu
        ket_qua_moi_anh = process_nhieu(
            [str(duong_dan_moi)], cau_hinh=cau_hinh_dung, dung_ai=False
        )
    # Pipeline lỗi bất ngờ thì xóa file mới, giữ dữ liệu cũ
    except Exception:
        # Xóa file tạm mới vừa ghi
        try:
            duong_dan_moi.unlink(missing_ok=True)
        # Bỏ qua lỗi xóa file
        except OSError:
            pass
        # Trả lỗi thân thiện
        return (
            False,
            ket_qua,
            ds_anh_tam,
            None,
            "Có lỗi khi xử lý ảnh mới, dữ liệu cũ được giữ nguyên.",
        )
    # Gom mọi bản ghi trong kết quả pipeline của một ảnh
    ds_ban_ghi_moi = []
    # Chỉ gom khi kết quả đúng từ điển
    if isinstance(ket_qua_moi_anh, dict):
        # Duyệt đủ 3 nhóm
        for nhom in NHOM_HOP_LE:
            # Lấy danh sách bản ghi của nhóm
            ds_nhom = ket_qua_moi_anh.get(nhom)
            # Chỉ nhận list/tuple
            if isinstance(ds_nhom, (list, tuple)):
                # Thêm các bản ghi khác None
                ds_ban_ghi_moi.extend(
                    ban_ghi for ban_ghi in ds_nhom if ban_ghi is not None
                )
    # Pipeline phải trả đúng một bản ghi cho một ảnh
    if len(ds_ban_ghi_moi) != 1:
        # Xóa file tạm mới
        try:
            duong_dan_moi.unlink(missing_ok=True)
        # Bỏ qua lỗi xóa file
        except OSError:
            pass
        # Giữ nguyên dữ liệu cũ
        return (
            False,
            ket_qua,
            ds_anh_tam,
            None,
            "Không đọc được kết quả xử lý ảnh mới, dữ liệu cũ được giữ nguyên.",
        )
    # Lấy bản ghi mới duy nhất
    ban_ghi_moi = ds_ban_ghi_moi[0]
    # Gắn đúng tên file tạm mới để ánh xạ ảnh và mã bản ghi
    try:
        ban_ghi_moi.ten_file = duong_dan_moi.name
    # Bản ghi lạ không cho ghi thì bỏ qua an toàn
    except Exception:
        pass
    # Thay bản ghi cũ bằng bản ghi mới, đồng bộ L10 và phân loại lại
    ket_qua_moi, da_thay = _thay_ban_ghi_trong_ket_qua(
        ket_qua, ban_ghi_cu, ban_ghi_moi, cau_hinh_dung
    )
    # Không thay được thì xóa file mới và giữ dữ liệu cũ
    if not da_thay:
        # Xóa file tạm mới
        try:
            duong_dan_moi.unlink(missing_ok=True)
        # Bỏ qua lỗi xóa file
        except OSError:
            pass
        # Trả lỗi an toàn
        return (
            False,
            ket_qua,
            ds_anh_tam,
            None,
            "Không tìm thấy bản ghi cũ để thay thế, dữ liệu cũ được giữ nguyên.",
        )
    # Tạo danh sách ảnh tạm mới, thay đúng mục ảnh cũ nếu có
    ten_cu = Path(str(getattr(ban_ghi_cu, "ten_file", "") or "")).name
    # Danh sách ảnh tạm sau khi thay
    ds_anh_tam_moi = []
    # Cờ cho biết đã thay được mục ảnh cũ chưa
    da_thay_muc_anh = False
    # Duyệt từng mục ảnh tạm hiện có
    for muc in list(ds_anh_tam or []):
        # Kiểm tra mục đúng cấu trúc và trùng tên file ảnh cũ
        if (
            isinstance(muc, dict)
            and Path(str(muc.get("duong_dan_tam", ""))).name == ten_cu
        ):
            # Chỉ thay lần gặp đầu tiên, bỏ mục trùng nếu có
            if not da_thay_muc_anh:
                # Ghi mục ảnh tạm mới vào cùng vị trí, giữ nguồn của mục cũ
                ds_anh_tam_moi.append(
                    {
                        "ten_goc": ten_file,
                        "duong_dan_tam": str(duong_dan_moi),
                        "kich_thuoc": len(noi_dung_moi),
                        "nguon": _nguon_anh_tam(muc),
                    }
                )
                # Đánh dấu đã thay
                da_thay_muc_anh = True
            # Bỏ qua mục ảnh cũ
            continue
        # Giữ nguyên các mục ảnh khác
        ds_anh_tam_moi.append(muc)
    # Không thấy mục ảnh cũ thì thêm mới vào cuối danh sách
    if not da_thay_muc_anh:
        # Thêm mục ảnh tạm mới với nguồn tải lên
        ds_anh_tam_moi.append(
            {
                "ten_goc": ten_file,
                "duong_dan_tam": str(duong_dan_moi),
                "kich_thuoc": len(noi_dung_moi),
                "nguon": NGUON_TAI_LEN,
            }
        )
    # Xóa file ảnh tạm cũ sau khi đã thay thành công
    duong_dan_cu = _tim_duong_dan_anh(ban_ghi_cu, ds_anh_tam)
    # Chỉ xóa khi tìm thấy đường dẫn cũ
    if duong_dan_cu:
        # Bọc lỗi xóa file để không làm hỏng kết quả đã thay
        try:
            # Chỉ xóa file nằm trong thư mục tạm của phiên cho an toàn
            duong_dan_cu_tuyet_doi = Path(duong_dan_cu).resolve()
            # So sánh thư mục cha với thư mục tạm của phiên
            if duong_dan_cu_tuyet_doi.parent == thu_muc_dung.resolve():
                # Xóa file ảnh tạm cũ
                duong_dan_cu_tuyet_doi.unlink(missing_ok=True)
        # Lỗi xóa file không làm mất kết quả thay ảnh
        except OSError:
            pass
    # Trả về kết quả thay ảnh thành công
    return True, ket_qua_moi, ds_anh_tam_moi, ban_ghi_moi, ""


# Hiển thị 1 bản ghi Cần xem lại: ảnh trái, lý do vàng và form 8 trường bên phải
def _hien_thi_can_xem_lai(
    ket_qua, ds_can_xem_lai, bang_ma, bang_ten_file, ds_anh_tam, cau_hinh=None
):
    """Vẽ từng bản ghi Cần xem lại kèm nút Lưu thay đổi và Xác nhận đúng."""
    # Dùng cấu hình truyền vào nếu hợp lệ, ngược lại dùng cấu hình chuẩn
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Duyệt từng bản ghi cần xem lại
    for ban_ghi in ds_can_xem_lai:
        # Lấy mã định danh bền vững của bản ghi
        ma_ban_ghi = bang_ma.get(id(ban_ghi), "")
        # Tạo khóa an toàn cho widget/CSS
        khoa = _khoa_an_toan(ma_ban_ghi)
        # Lấy phiên bản form hiện tại để làm mới ô nhập khi cần
        phien_ban = _lay_phieu_ban_form(ma_ban_ghi)
        # Lấy tên file đang lưu trên bản ghi
        ten_file = str(getattr(ban_ghi, "ten_file", "") or "?")
        # Đổi sang tên file gốc thân thiện nếu ánh xạ được
        ten_hien_thi = bang_ten_file.get(Path(ten_file).name, ten_file)
        # Hiển thị tên file và nhóm để người dùng dễ theo dõi
        st.markdown(
            f"**{ten_hien_thi}** — {TEN_NHOM.get('can_xem_lai', 'Cần xem lại')}"
        )
        # Chia mỗi bản ghi thành 2 cột: ảnh bên trái, form bên phải
        cot_anh, cot_form = st.columns([1, 1.2])
        # Cột trái: ảnh gốc và nút phóng to
        with cot_anh:
            # Vẽ ảnh gốc kèm nút mở hộp thoại phóng to (G8.14)
            _hien_thi_anh_goc_co_zoom(
                ban_ghi, ds_anh_tam, bang_ten_file, ma_ban_ghi
            )
        # Cột phải: danh sách lý do màu vàng và form 8 trường
        with cot_form:
            # Lấy các câu hướng dẫn thân thiện từ lý do nghi ngờ
            ds_thong_bao = thong_bao_cua_ban_ghi(ban_ghi)
            # Chỉ hiển thị khối cảnh báo khi thực sự có câu cần nhắc
            if ds_thong_bao:
                # Hiển thị danh sách lý do nghi ngờ nổi bật màu vàng
                st.warning(
                    "\n".join(f"- {thong_bao}" for thong_bao in ds_thong_bao)
                )
            # Xác định các trường đang bị nghi ngờ để tô vàng
            tap_truong_to_vang = _cac_truong_can_to_vang(ban_ghi)
            # Gom các quy tắc CSS tô vàng cho đúng các trường này
            ds_css_to_vang = []
            # Duyệt từng trường cần tô vàng
            for truong in COT_DU_LIEU_BANG:
                # Chỉ thêm CSS cho trường có trong danh sách nghi ngờ
                if truong not in tap_truong_to_vang:
                    # Sang trường kế tiếp
                    continue
                # Khóa container của đúng trường này
                khoa_truong = f"o_nghi_ngo_{khoa}_{truong}"
                # Tô nền vàng nhạt, viền vàng đậm cho ô nhập nghi ngờ
                ds_css_to_vang.append(
                    f"div.st-key-{khoa_truong} input {{ "
                    "background-color: #FFF3CD !important; "
                    "border-color: #F9A825 !important; }"
                )
                # Tô nhãn trường màu vàng đậm để dễ nhìn
                ds_css_to_vang.append(
                    f"div.st-key-{khoa_truong} label {{ "
                    "color: #8A6D00 !important; font-weight: 600; }"
                )
            # Chèn CSS tô vàng nếu có trường nghi ngờ
            if ds_css_to_vang:
                # Gói trong thẻ style
                st.markdown(
                    "<style>\n" + "\n".join(ds_css_to_vang) + "\n</style>",
                    unsafe_allow_html=True,
                )
            # Tạo form 8 trường dữ liệu của CCCD
            with st.form(
                key=f"form_xem_lai_{khoa}_{phien_ban}",
                border=True,
            ):
                # Dict gom giá trị hiện tại trên form
                gia_tri_form = {}
                # Duyệt đủ 8 trường theo thứ tự cột tiếng Việt
                for truong, ten_cot in COT_DU_LIEU_BANG.items():
                    # Lấy giá trị hiện có của trường để điền sẵn (loại giấy tờ dùng nhãn)
                    gia_tri_hien_co = _hien_thi_gia_tri_truong(
                        truong, getattr(ban_ghi, truong, None)
                    )
                    # Khóa riêng của ô nhập theo bản ghi, phiên bản và trường
                    khoa_nhap = f"o_xem_lai_{khoa}_{phien_ban}_{truong}"
                    # Trường nghi ngờ được bọc container để CSS tô vàng
                    if truong in tap_truong_to_vang:
                        # Bọc ô nhập trong container có khóa riêng
                        with st.container(
                            key=f"o_nghi_ngo_{khoa}_{truong}"
                        ):
                            # Ô nhập văn bản cho trường nghi ngờ
                            gia_tri_form[truong] = st.text_input(
                                ten_cot,
                                value=gia_tri_hien_co,
                                key=khoa_nhap,
                            )
                    # Trường không nghi ngờ vẽ bình thường
                    else:
                        # Ô nhập văn bản cho trường bình thường
                        gia_tri_form[truong] = st.text_input(
                            ten_cot,
                            value=gia_tri_hien_co,
                            key=khoa_nhap,
                        )
                # Nút lưu dữ liệu đã sửa trên form
                bam_luu = st.form_submit_button(
                    "Lưu thay đổi",
                    type="primary",
                    key=f"nut_luu_xem_lai_{khoa}_{phien_ban}",
                )
                # Nút xác nhận đúng và chuyển sang Chắc chắn nếu hợp lệ
                bam_xac_nhan = st.form_submit_button(
                    "Xác nhận đúng",
                    key=f"nut_xac_nhan_{khoa}_{phien_ban}",
                )
            # Xử lý nút Lưu thay đổi của riêng bản ghi này
            if bam_luu:
                # Bọc lỗi bất ngờ để giao diện không sập
                try:
                    # Áp dụng dữ liệu form, kiểm tra lại và phân loại theo ngưỡng hiện tại
                    ket_qua_moi, co_thay_doi = _ap_dung_form_can_xem_lai(
                        ket_qua, ban_ghi, gia_tri_form, cau_hinh_dung
                    )
                # Lỗi bất ngờ thì báo câu thân thiện, không lưu dở dang
                except Exception:
                    # Báo thử lại
                    st.error("Có lỗi khi lưu thay đổi, hãy thử lại.")
                else:
                    # Không sửa ô nào thì chỉ báo, không rerun
                    if not co_thay_doi:
                        # Nhắc người dùng chưa sửa gì
                        st.info("Không có thay đổi nào để lưu.")
                    # Có sửa thì lưu kết quả mới và vẽ lại giao diện
                    else:
                        # Ghi kết quả mới vào phiên
                        st.session_state[KHOA_KET_QUA] = ket_qua_moi
                        # Báo đã lưu trong tab Cần xem lại
                        _dat_thong_bao_tab(
                            KHOA_THONG_BAO_XEM_LAI,
                            "Đã lưu thay đổi.",
                            "success",
                        )
                        # Tăng phiên bản form và bảng để làm mới giao diện
                        _tang_phieu_ban_form(ma_ban_ghi)
                        _tang_phien_ban_bang()
                        # Dựng lại giao diện để thẻ/tab đổi số lượng nếu cần
                        st.rerun()
            # Xử lý nút Xác nhận đúng của riêng bản ghi này
            if bam_xac_nhan:
                # Bọc lỗi bất ngờ để giao diện không sập
                try:
                    # Áp dụng dữ liệu form rồi chạy lại kiểm tra
                    ket_qua_moi, da_xac_nhan = _xac_nhan_dung_trong_ket_qua(
                        ket_qua,
                        ban_ghi,
                        cau_hinh=cau_hinh_dung,
                        gia_tri_form=gia_tri_form,
                    )
                # Lỗi bất ngờ thì báo thân thiện, giữ dữ liệu cũ
                except Exception:
                    # Báo thử lại
                    st.error("Có lỗi khi xác nhận đúng, hãy thử lại.")
                else:
                    # Ghi kết quả mới vào phiên làm việc
                    st.session_state[KHOA_KET_QUA] = ket_qua_moi
                    # Tăng phiên bản form và bảng để làm mới giao diện
                    _tang_phieu_ban_form(ma_ban_ghi)
                    _tang_phien_ban_bang()
                    # Báo thành công nếu đã đủ điều kiện lên Chắc chắn
                    if da_xac_nhan:
                        # Báo đã xác nhận và chuyển nhóm
                        _dat_thong_bao_tab(
                            KHOA_THONG_BAO_XEM_LAI,
                            "Đã xác nhận đúng và chuyển sang nhóm Chắc chắn.",
                            "success",
                        )
                    # Còn lý do cứng thì giữ nhóm và báo cần sửa tiếp
                    else:
                        # Báo chưa thể xác nhận vì còn lý do cứng
                        _dat_thong_bao_tab(
                            KHOA_THONG_BAO_XEM_LAI,
                            "Chưa thể xác nhận vì còn lý do cần xử lý. "
                            "Hãy xem lại các lý do màu vàng và sửa dữ liệu.",
                            "warning",
                        )
                    # Dựng lại giao diện để thẻ, tab và bản ghi cập nhật ngay
                    st.rerun()


# Hiển thị 1 bản ghi Chưa rõ: ảnh, lý do, nhập tay và thay ảnh khác
def _hien_thi_chua_ro(
    ket_qua, ds_chua_ro, bang_ma, bang_ten_file, ds_anh_tam, cau_hinh=None
):
    """Vẽ từng bản ghi Chưa rõ kèm form nhập tay và khu vực thay ảnh khác."""
    # Dùng cấu hình truyền vào nếu hợp lệ, ngược lại dùng cấu hình chuẩn
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Duyệt từng bản ghi chưa rõ
    for ban_ghi in ds_chua_ro:
        # Lấy danh sách trường bắt buộc theo đúng loại giấy tờ của bản ghi
        ds_truong_bat_buoc = _lay_truong_bat_buoc_theo_loai(
            cau_hinh_dung, getattr(ban_ghi, "loai_giay_to", None)
        )
        # Lấy mã định danh bền vững của bản ghi
        ma_ban_ghi = bang_ma.get(id(ban_ghi), "")
        # Tạo khóa an toàn cho widget/CSS
        khoa = _khoa_an_toan(ma_ban_ghi)
        # Lấy phiên bản form hiện tại để làm mới ô nhập khi cần
        phien_ban = _lay_phieu_ban_form(ma_ban_ghi)
        # Lấy tên file đang lưu trên bản ghi
        ten_file = str(getattr(ban_ghi, "ten_file", "") or "?")
        # Đổi sang tên file gốc thân thiện nếu ánh xạ được
        ten_hien_thi = bang_ten_file.get(Path(ten_file).name, ten_file)
        # Hiển thị tên file và nhóm để người dùng dễ theo dõi
        st.markdown(
            f"**{ten_hien_thi}** — {TEN_NHOM.get('chua_ro', 'Chưa rõ')}"
        )
        # Chia mỗi bản ghi thành 2 cột: ảnh bên trái, lý do/nhập tay bên phải
        cot_anh, cot_nhap = st.columns([1, 1.2])
        # Cột trái: ảnh gốc và nút phóng to
        with cot_anh:
            # Vẽ ảnh gốc kèm nút mở hộp thoại phóng to (G8.14)
            _hien_thi_anh_goc_co_zoom(
                ban_ghi, ds_anh_tam, bang_ten_file, ma_ban_ghi
            )
        # Cột phải: lý do không đọc được, form nhập tay và thay ảnh khác
        with cot_nhap:
            # Lấy các câu hướng dẫn thân thiện từ lý do hiện có
            ds_thong_bao = thong_bao_cua_ban_ghi(ban_ghi)
            # Chỉ hiển thị khối lý do khi bản ghi thực sự có lý do
            if ds_thong_bao:
                # Hiển thị lý do bằng khối màu vàng
                st.warning(
                    "\n".join(f"- {thong_bao}" for thong_bao in ds_thong_bao)
                )
            # Tạo form nhập tay các trường bắt buộc
            with st.form(
                key=f"form_nhap_tay_{khoa}_{phien_ban}",
                border=True,
            ):
                # Dict gom dữ liệu người dùng nhập trên form
                gia_tri_nhap = {}
                # Duyệt từng trường bắt buộc theo cấu hình
                for truong in ds_truong_bat_buoc:
                    # Lấy nhãn tiếng Việt của trường, thiếu thì dùng mã trường
                    ten_cot = COT_DU_LIEU_BANG.get(truong, str(truong))
                    # Lấy giá trị hiện có để điền sẵn nếu đã có
                    gia_tri_hien_co = _hien_thi_gia_tri_truong(
                        truong, getattr(ban_ghi, truong, None)
                    )
                    # Ô nhập văn bản cho trường bắt buộc
                    gia_tri_nhap[truong] = st.text_input(
                        ten_cot,
                        value=gia_tri_hien_co,
                        key=f"o_nhap_tay_{khoa}_{phien_ban}_{truong}",
                    )
                # Nút lưu dữ liệu nhập tay
                bam_nhap_tay = st.form_submit_button(
                    "Lưu dữ liệu nhập tay",
                    type="primary",
                    key=f"nut_nhap_tay_{khoa}_{phien_ban}",
                )
            # Xử lý nút lưu dữ liệu nhập tay
            if bam_nhap_tay:
                # Bọc lỗi bất ngờ để giao diện không sập
                try:
                    # Ghi dữ liệu nhập tay, chạy lại kiểm tra theo ngưỡng hiện tại
                    ket_qua_moi = _nhap_tay_ban_ghi_chua_ro(
                        ket_qua, ban_ghi, gia_tri_nhap, cau_hinh_dung
                    )
                # Lỗi bất ngờ thì báo thân thiện, không lưu dở dang
                except Exception:
                    # Báo thử lại
                    st.error("Có lỗi khi lưu dữ liệu nhập tay, hãy thử lại.")
                else:
                    # Ghi kết quả mới vào phiên làm việc
                    st.session_state[KHOA_KET_QUA] = ket_qua_moi
                    # Tăng phiên bản form và bảng để làm mới giao diện
                    _tang_phieu_ban_form(ma_ban_ghi)
                    _tang_phien_ban_bang()
                    # Báo kết quả tùy theo nhóm mới (không bao giờ lên Chắc chắn)
                    if getattr(ban_ghi, "trang_thai", None) == "can_xem_lai":
                        # Đã đủ dữ liệu, chuyển sang Cần xem lại để xác nhận
                        _dat_thong_bao_tab(
                            KHOA_THONG_BAO_CHUA_RO,
                            "Đã lưu dữ liệu nhập tay và chuyển sang nhóm "
                            "Cần xem lại để xác nhận.",
                            "success",
                        )
                    # Còn thiếu hoặc sai dữ liệu thì vẫn ở Chưa rõ
                    else:
                        # Báo vẫn cần kiểm tra thêm
                        _dat_thong_bao_tab(
                            KHOA_THONG_BAO_CHUA_RO,
                            "Đã lưu dữ liệu nhập tay nhưng vẫn còn thiếu "
                            "hoặc sai thông tin cần kiểm tra.",
                            "warning",
                        )
                    # Dựng lại giao diện để cập nhật nhóm và số lượng
                    st.rerun()
            # Nút mở khu vực thay ảnh khác
            if st.button(
                "Thay ảnh khác",
                key=f"nut_thay_anh_{khoa}_{phien_ban}",
            ):
                # Ghi nhớ bản ghi đang mở khu vực thay ảnh
                st.session_state[KHOA_THAY_ANH_DANG_MO] = ma_ban_ghi
            # Chỉ hiển thị khu vực thay ảnh cho đúng bản ghi đang mở
            if st.session_state.get(KHOA_THAY_ANH_DANG_MO) == ma_ban_ghi:
                # Cảnh báo trước rằng dữ liệu nhập tay cũ sẽ mất
                st.warning(
                    "Cảnh báo: dữ liệu nhập tay cũ của ảnh này sẽ mất "
                    "khi thay ảnh khác."
                )
                # Ô chọn ảnh mới thay thế
                tep_thay = st.file_uploader(
                    "Chọn ảnh khác cho bản ghi này",
                    accept_multiple_files=False,
                    key=f"o_tai_anh_thay_{khoa}_{phien_ban}",
                    help=(
                        "Chỉ nhận ảnh JPG, JPEG, PNG; "
                        f"mỗi ảnh tối đa {DUNG_LUONG_TOI_DA_MB} MB."
                    ),
                )
                # Hai cột cho nút xác nhận thay và nút hủy
                cot_xac_nhan, cot_huy = st.columns(2)
                # Cột trái: nút xác nhận thay ảnh
                with cot_xac_nhan:
                    # Nút bắt đầu thay ảnh
                    bam_xac_nhan_thay = st.button(
                        "Xác nhận thay ảnh",
                        type="primary",
                        key=f"nut_xac_nhan_thay_{khoa}_{phien_ban}",
                    )
                # Cột phải: nút hủy
                with cot_huy:
                    # Nút đóng khu vực thay ảnh, giữ nguyên dữ liệu cũ
                    bam_huy_thay = st.button(
                        "Hủy",
                        key=f"nut_huy_thay_{khoa}_{phien_ban}",
                    )
                # Hủy thì đóng khu vực thay ảnh và vẽ lại giao diện
                if bam_huy_thay:
                    # Xóa trạng thái đang mở thay ảnh
                    st.session_state[KHOA_THAY_ANH_DANG_MO] = None
                    # Vẽ lại để ẩn khu vực thay ảnh
                    st.rerun()
                # Xác nhận thay ảnh
                if bam_xac_nhan_thay:
                    # Bọc lỗi bất ngờ để giao diện không sập
                    try:
                        # Lưu ảnh mới vào thư mục tạm, chạy pipeline và thay bản ghi
                        (
                            thanh_cong,
                            ket_qua_moi,
                            ds_anh_tam_moi,
                            ban_ghi_moi,
                            thong_bao_loi,
                        ) = _thuc_hien_thay_anh(
                            ket_qua,
                            ban_ghi,
                            ma_ban_ghi,
                            tep_thay,
                            ds_anh_tam,
                            st.session_state.get(KHOA_THU_MUC_TAM),
                            cau_hinh_dung,
                        )
                    # Lỗi bất ngờ thì giữ nguyên dữ liệu cũ
                    except Exception:
                        # Đánh dấu thất bại
                        thanh_cong = False
                        # Báo lỗi thân thiện
                        thong_bao_loi = (
                            "Có lỗi khi thay ảnh, dữ liệu cũ được giữ nguyên."
                        )
                    # Thất bại thì báo lỗi, không đổi dữ liệu cũ
                    if not thanh_cong:
                        # Hiển thị lý do lỗi cụ thể
                        st.error(str(thong_bao_loi))
                    # Thành công thì cập nhật phiên và giữ nguyên Mã bản ghi
                    else:
                        # Sao chép bảng mã cũ để cập nhật mã cho bản ghi mới
                        bang_ma_moi = (
                            dict(bang_ma) if isinstance(bang_ma, dict) else {}
                        )
                        # Lấy mã cũ của bản ghi trước khi thay
                        ma_cu = bang_ma_moi.get(id(ban_ghi), ma_ban_ghi)
                        # Bỏ ánh xạ của đối tượng bản ghi cũ
                        bang_ma_moi.pop(id(ban_ghi), None)
                        # Gán lại đúng mã cũ cho bản ghi mới
                        if ma_cu:
                            # Giữ nguyên Mã bản ghi qua lần thay ảnh
                            bang_ma_moi[id(ban_ghi_moi)] = ma_cu
                        # Lưu kết quả mới vào phiên
                        st.session_state[KHOA_KET_QUA] = ket_qua_moi
                        # Lưu danh sách ảnh tạm đã thay ảnh mới
                        st.session_state[KHOA_ANH_TAM] = ds_anh_tam_moi
                        # Lưu bảng mã đã chuyển mã cũ sang bản ghi mới
                        st.session_state[KHOA_MA_BAN_GHI] = bang_ma_moi
                        # Đóng khu vực thay ảnh
                        st.session_state[KHOA_THAY_ANH_DANG_MO] = None
                        # Tăng phiên bản form/bảng để làm mới giao diện
                        _tang_phieu_ban_form(ma_cu or ma_ban_ghi)
                        _tang_phien_ban_bang()
                        # Báo đã thay ảnh thành công
                        _dat_thong_bao_tab(
                            KHOA_THONG_BAO_CHUA_RO,
                            "Đã thay ảnh và cập nhật kết quả.",
                            "success",
                        )
                        # Vẽ lại giao diện để thấy nhóm và ảnh mới
                        st.rerun()


# Lấy danh sách bản ghi hợp lệ của một nhóm để tính phạm vi xuất
def _lay_ds_nhom_xuat(ket_qua, nhom):
    """Trả list bản ghi của nhóm; kết quả sai kiểu hoặc nhóm thiếu coi như rỗng."""
    # Kết quả không phải từ điển thì không có bản ghi để xuất
    if not isinstance(ket_qua, dict):
        # Trả danh sách rỗng an toàn
        return []
    # Lấy giá trị nhóm theo khóa
    ds_nhom = ket_qua.get(nhom)
    # Chỉ chấp nhận list/tuple để tránh lặp ký tự của chuỗi
    if isinstance(ds_nhom, (list, tuple)):
        # Sao chép thành list mới, không sửa dữ liệu gốc
        return list(ds_nhom)
    # Giá trị thiếu hoặc sai kiểu coi như nhóm rỗng
    return []


# Chuẩn hóa lựa chọn phạm vi xuất: nhận cả khóa nội bộ lẫn nhãn hiển thị
def _chuan_hoa_pham_vi_xuat(lua_chon):
    """Trả khóa phạm vi hợp lệ; giá trị lạ mặc định là xuất tất cả các nhóm."""
    # Đã là khóa nội bộ hợp lệ thì giữ nguyên
    if lua_chon in NHAN_PHAM_VI_XUAT:
        # Trả đúng khóa phạm vi
        return lua_chon
    # Thử đổi từ nhãn hiển thị trên radio sang khóa nội bộ
    if lua_chon in KHOA_PHAM_VI_XUAT_THEO_NHAN:
        # Trả khóa tương ứng với nhãn đã chọn
        return KHOA_PHAM_VI_XUAT_THEO_NHAN[lua_chon]
    # Giá trị không nhận diện được thì xuất tất cả
    return PHAM_VI_XUAT_TAT_CA


# Tính dữ liệu thực sự được xuất và các số lượng dùng cho cảnh báo/xác nhận
def _tao_thong_tin_xuat(ket_qua, lua_chon):
    """Trả dict gồm 3 danh sách sẽ xuất, cờ cần xác nhận và số bản ghi ngoài phạm vi."""
    # Đổi lựa chọn về đúng một trong 4 khóa phạm vi
    pham_vi = _chuan_hoa_pham_vi_xuat(lua_chon)
    # Lấy đủ danh sách gốc của cả 3 nhóm để tính cả phần nằm ngoài phạm vi
    ds_chac_chan = _lay_ds_nhom_xuat(ket_qua, "chac_chan")
    ds_can_xem_lai = _lay_ds_nhom_xuat(ket_qua, "can_xem_lai")
    ds_chua_ro = _lay_ds_nhom_xuat(ket_qua, "chua_ro")
    # Mặc định xuất cả 3 nhóm khi chọn tất cả
    xuat_chac_chan = ds_chac_chan
    xuat_can_xem_lai = ds_can_xem_lai
    xuat_chua_ro = ds_chua_ro
    # Chỉ xuất Chắc chắn khi người dùng chọn riêng nhóm này
    if pham_vi == PHAM_VI_XUAT_CHAC_CHAN:
        # Hai nhóm còn lại để trống
        xuat_can_xem_lai, xuat_chua_ro = [], []
    # Chỉ xuất Cần xem lại khi người dùng chọn riêng nhóm này
    elif pham_vi == PHAM_VI_XUAT_CAN_XEM_LAI:
        # Hai nhóm còn lại để trống
        xuat_chac_chan, xuat_chua_ro = [], []
    # Chỉ xuất Chưa rõ khi người dùng chọn riêng nhóm này
    elif pham_vi == PHAM_VI_XUAT_CHUA_RO:
        # Hai nhóm còn lại để trống
        xuat_chac_chan, xuat_can_xem_lai = [], []
    # Số bản ghi nghi ngờ thực sự nằm trong file sắp xuất
    so_can_xem_lai = len(xuat_can_xem_lai)
    so_chua_ro = len(xuat_chua_ro)
    # Tổng số bản ghi sẽ nằm trong file
    tong_xuat = len(xuat_chac_chan) + so_can_xem_lai + so_chua_ro
    # Trả đầy đủ thông tin để giao diện và kiểm thử dùng chung
    return {
        # Khóa phạm vi đã chuẩn hóa
        "pham_vi": pham_vi,
        # 3 danh sách bản ghi sẽ xuất
        "chac_chan": xuat_chac_chan,
        "can_xem_lai": xuat_can_xem_lai,
        "chua_ro": xuat_chua_ro,
        # Có ít nhất một bản ghi để tải hay chưa
        "co_du_lieu": tong_xuat > 0,
        # Số bản ghi Cần xem lại/Chưa rõ thực sự nằm trong file
        "so_can_xem_lai": so_can_xem_lai,
        "so_chua_ro": so_chua_ro,
        # Số bản ghi nghi ngờ ở nhóm khác, không nằm trong file
        "so_can_xem_lai_ngoai": len(ds_can_xem_lai) - so_can_xem_lai,
        "so_chua_ro_ngoai": len(ds_chua_ro) - so_chua_ro,
        # Chỉ cần xác nhận khi chính dữ liệu xuất còn bản ghi nghi ngờ
        "can_xac_nhan": (so_can_xem_lai + so_chua_ro) > 0,
    }


# Tạo đoạn mô tả số bản ghi Cần xem lại/Chưa rõ để ghép vào câu thông báo
def _mo_ta_nhom_nghi_ngo(so_can_xem_lai, so_chua_ro):
    """Trả chuỗi như 'Cần xem lại (1), Chưa rõ (2)' bỏ qua nhóm có số lượng 0."""
    # Danh sách từng phần mô tả nhóm có số lượng dương
    ds_phan = []
    # Thêm nhóm Cần xem lại nếu có bản ghi
    if so_can_xem_lai > 0:
        # Ghi tên nhóm tiếng Việt kèm số lượng trong ngoặc
        ds_phan.append(f"{TEN_NHOM['can_xem_lai']} ({so_can_xem_lai})")
    # Thêm nhóm Chưa rõ nếu có bản ghi
    if so_chua_ro > 0:
        # Ghi tên nhóm tiếng Việt kèm số lượng trong ngoặc
        ds_phan.append(f"{TEN_NHOM['chua_ro']} ({so_chua_ro})")
    # Nối các phần bằng dấu phẩy
    return ", ".join(ds_phan)


# Tạo câu cảnh báo khi dữ liệu sắp tải còn bản ghi Cần xem lại/Chưa rõ
def _tao_cau_canh_bao_xuat(thong_tin):
    """Trả câu cảnh báo tiếng Việt; rỗng nếu không cần xác nhận."""
    # Không có bản ghi nghi ngờ trong file thì không cần cảnh báo
    if not thong_tin.get("can_xac_nhan"):
        # Trả chuỗi rỗng để nơi gọi bỏ qua
        return ""
    # Mô tả các nhóm nghi ngờ thực sự nằm trong file
    mo_ta = _mo_ta_nhom_nghi_ngo(
        int(thong_tin.get("so_can_xem_lai", 0) or 0),
        int(thong_tin.get("so_chua_ro", 0) or 0),
    )
    # Ghép câu cảnh báo rõ nhóm, số lượng và lời nhắc kiểm tra
    return (
        f"File sắp tải còn bản ghi chưa kiểm tra xong: {mo_ta}. "
        "Hãy kiểm tra kỹ trước khi tải."
    )


# Tạo câu nhắc nhẹ khi nhóm khác còn bản ghi nghi ngờ nhưng không nằm trong file
def _tao_cau_nhac_ngoai_pham_vi(thong_tin):
    """Trả câu nhắc nhẹ; rỗng nếu không còn bản ghi nghi ngờ ngoài phạm vi xuất."""
    # Số bản ghi Cần xem lại nằm ngoài phạm vi đã chọn
    so_can_xem_lai = int(thong_tin.get("so_can_xem_lai_ngoai", 0) or 0)
    # Số bản ghi Chưa rõ nằm ngoài phạm vi đã chọn
    so_chua_ro = int(thong_tin.get("so_chua_ro_ngoai", 0) or 0)
    # Không có bản ghi nghi ngờ nào bị loại khỏi file thì không cần nhắc
    if so_can_xem_lai <= 0 and so_chua_ro <= 0:
        # Trả chuỗi rỗng để nơi gọi bỏ qua
        return ""
    # Mô tả các nhóm nghi ngờ ở ngoài phạm vi xuất
    mo_ta = _mo_ta_nhom_nghi_ngo(so_can_xem_lai, so_chua_ro)
    # Ghép câu nhắc nhẹ, không chặn thao tác tải
    return (
        "Lưu ý: vẫn còn bản ghi ở nhóm khác không nằm trong phạm vi xuất: "
        f"{mo_ta}."
    )


# Tạo dấu vân tay ổn định của phạm vi và toàn bộ dữ liệu kết quả
def _tao_dau_van_tay_xuat(ket_qua, lua_chon, bang_ten_goc=None):
    """Trả chuỗi băm để tự bỏ tick xác nhận khi đổi phạm vi hoặc đổi dữ liệu."""
    # Dấu vân tay bắt đầu bằng phạm vi đang chọn
    ds_phan = [_chuan_hoa_pham_vi_xuat(lua_chon)]
    # Băm riêng từng nhóm để đổi dữ liệu hay chuyển nhóm đều làm đổi dấu vân tay
    for nhom in NHOM_HOP_LE:
        # Lấy danh sách bản ghi hiện tại của nhóm và bỏ phần tử không hợp lệ
        ds_nhom = _loc_danh_sach(_lay_ds_nhom_xuat(ket_qua, nhom))
        # Dựng từng dòng CSV thuần Python để không phụ thuộc bước tạo file tải
        cac_dong = [
            _tao_dong_csv(
                ban_ghi,
                bang_ten_goc=bang_ten_goc,
                ten_nhom_mac_dinh=TEN_NHOM.get(nhom, ""),
            )
            for ban_ghi in ds_nhom
        ]
        # Chuyển về JSON ổn định thay vì phụ thuộc thứ tự khóa của dict
        noi_dung = json.dumps(
            cac_dong,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        # Ghi tên nhóm kèm mã băm SHA-256 của nội dung
        ds_phan.append(f"{nhom}:{hashlib.sha256(noi_dung).hexdigest()}")
    # Nối các phần bằng ký tự phân tách cố định
    return "|".join(ds_phan)


# Tạo tên file tải xuống dạng ket_qua_YYYYMMDD_HHMMSS.<đuôi>
def _tao_ten_file_tai(duoi_file=".xlsx", moc_thoi_gian=None):
    """Trả tên file kèm ngày giờ; dùng chung mốc thời gian cho Excel và CSV."""
    # Chuẩn hóa đuôi file luôn bắt đầu bằng dấu chấm
    duoi = str(duoi_file or ".xlsx")
    # Thêm dấu chấm nếu nơi gọi chỉ truyền "xlsx" hoặc "csv"
    if not duoi.startswith("."):
        # Đổi thành ".xlsx"/".csv"
        duoi = "." + duoi
    # Dùng mốc thời gian truyền vào hoặc lấy ngày giờ hiện tại đến từng giây
    moc = moc_thoi_gian or datetime.now().strftime("%Y%m%d_%H%M%S")
    # Ghép tên file đúng mẫu ket_qua_20261221_1530... kèm đuôi
    return f"ket_qua_{moc}{duoi}"


# Tạo nội dung file tải xuống (Excel hoặc CSV) theo đúng phạm vi đã chọn
def _tao_du_lieu_tai(ket_qua, lua_chon, loai_file, bang_ten_goc=None):
    """Trả bytes file cần tải; lỗi được ném lên để giao diện báo thân thiện."""
    # Tính danh sách bản ghi thực sự nằm trong file theo phạm vi
    thong_tin = _tao_thong_tin_xuat(ket_qua, lua_chon)
    # Tạo file Excel 4 sheet trong bộ nhớ, sheet nhóm không chọn sẽ trống
    if loai_file == "excel":
        # Gọi bộ tạo workbook trong bộ nhớ, không ghi đĩa
        return tao_bytes_excel(
            thong_tin["chac_chan"],
            thong_tin["can_xem_lai"],
            thong_tin["chua_ro"],
            bang_ten_goc=bang_ten_goc,
        )
    # Tạo file CSV UTF-8-SIG, dấu ; từ các bản ghi của phạm vi đã chọn
    if loai_file == "csv":
        # Ghép 3 nhóm theo thứ tự Chắc chắn, Cần xem lại, Chưa rõ
        ds_xuat = (
            list(thong_tin["chac_chan"])
            + list(thong_tin["can_xem_lai"])
            + list(thong_tin["chua_ro"])
        )
        # Gọi bộ tạo CSV trong bộ nhớ, không ghi đĩa
        return tao_bytes_csv(ds_xuat, bang_ten_goc=bang_ten_goc)
    # Loại file lạ là lỗi lập trình, không cho rơi xuống nhánh không xác định
    raise ValueError("loai_file_khong_hop_le")


# Hiển thị khu vực xuất kết quả: chọn phạm vi, cảnh báo/xác nhận và 2 nút tải
def _hien_thi_khu_vuc_xuat(ket_qua, bang_ten_file):
    """Hiển thị G9.06 (tải Excel/CSV) và G9.07 (cảnh báo, xác nhận, chọn nhóm)."""
    # Tiêu đề rõ cho khu vực tải file
    st.subheader("Xuất kết quả")
    # Danh sách nhãn hiển thị của các phạm vi xuất
    ds_nhan_pham_vi = [nhan for _, nhan in CAC_LUA_CHON_PHAM_VI_XUAT]
    # Cho người dùng chọn xuất tất cả hoặc chỉ một nhóm
    nhan_da_chon = st.radio(
        "Nhóm muốn xuất",
        ds_nhan_pham_vi,
        key=KHOA_PHAM_VI_XUAT,
        horizontal=True,
        help="Chọn tất cả hoặc chỉ một nhóm để đưa vào file tải xuống.",
    )
    # Đổi nhãn đang chọn về khóa phạm vi nội bộ
    pham_vi = _chuan_hoa_pham_vi_xuat(nhan_da_chon)
    # Tính dữ liệu thực xuất, cảnh báo và phần còn ngoài phạm vi
    thong_tin = _tao_thong_tin_xuat(ket_qua, pham_vi)
    # Tính dấu vân tay mới của phạm vi + toàn bộ dữ liệu
    dau_van_tay_moi = _tao_dau_van_tay_xuat(ket_qua, pham_vi, bang_ten_file)
    # Đổi phạm vi hoặc đổi dữ liệu thì tự bỏ tick xác nhận cũ
    if st.session_state.get(KHOA_DAU_VAN_TAY_XUAT) != dau_van_tay_moi:
        # Ghi nhận dấu vân tay mới
        st.session_state[KHOA_DAU_VAN_TAY_XUAT] = dau_van_tay_moi
        # Đặt lại checkbox xác nhận về chưa tick
        st.session_state[KHOA_XAC_NHAN_XUAT] = False
    # Phạm vi đang chọn không có bản ghi nào thì báo rõ
    if not thong_tin["co_du_lieu"]:
        # Báo chưa có dữ liệu để tải trong phạm vi này
        st.info("Chưa có bản ghi nào trong phạm vi đã chọn để xuất.")
    # Mặc định được tải khi không cần xác nhận
    da_xac_nhan = True
    # Chỉ cảnh báo và bắt xác nhận trên chính dữ liệu sẽ xuất (G9.07)
    if thong_tin["can_xac_nhan"]:
        # Hiện cảnh báo rõ nhóm và số bản ghi còn nghi ngờ
        st.warning(_tao_cau_canh_bao_xuat(thong_tin))
        # Bắt người dùng tick xác nhận trước khi bật nút tải
        da_xac_nhan = st.checkbox(
            "Tôi đã kiểm tra các bản ghi cần xem lại hoặc chưa rõ "
            "và vẫn muốn tải file.",
            key=KHOA_XAC_NHAN_XUAT,
        )
    # Nếu nhóm khác còn bản ghi nghi ngờ ngoài phạm vi thì nhắc nhẹ, không chặn
    cau_nhac = _tao_cau_nhac_ngoai_pham_vi(thong_tin)
    # Chỉ hiện dòng nhắc khi thực sự có bản ghi nghi ngờ bị loại khỏi file
    if cau_nhac:
        # Dòng chữ nhỏ, không phải cảnh báo chặn tải
        st.caption(cau_nhac)
    # Dùng chung một mốc thời gian cho tên file Excel và CSV
    moc_tai = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Tên file Excel và CSV theo đúng mẫu kèm ngày giờ
    ten_file_excel = _tao_ten_file_tai(".xlsx", moc_tai)
    ten_file_csv = _tao_ten_file_tai(".csv", moc_tai)
    # Chỉ được tải khi có dữ liệu và (không cần xác nhận hoặc đã tick xác nhận)
    duoc_tai = bool(thong_tin["co_du_lieu"] and da_xac_nhan)
    # Nội dung file mặc định rỗng khi chưa được phép tải
    du_lieu_excel = b""
    du_lieu_csv = b""
    # Cờ ghi nhận lỗi tạo từng loại file để báo thân thiện
    loi_excel = False
    loi_csv = False
    # Chỉ tạo nội dung file trong bộ nhớ khi đủ điều kiện tải
    if duoc_tai:
        # Thử tạo file Excel, lỗi thì không làm sập giao diện
        try:
            # Tạo bytes .xlsx theo phạm vi đã chọn
            du_lieu_excel = _tao_du_lieu_tai(
                ket_qua, pham_vi, "excel", bang_ten_file
            )
        # Ghi nhận lỗi tạo file Excel
        except Exception:
            # Đánh dấu lỗi để báo và khóa nút Excel
            loi_excel = True
        # Thử tạo file CSV, lỗi thì không làm sập giao diện
        try:
            # Tạo bytes .csv theo phạm vi đã chọn
            du_lieu_csv = _tao_du_lieu_tai(
                ket_qua, pham_vi, "csv", bang_ten_file
            )
        # Ghi nhận lỗi tạo file CSV
        except Exception:
            # Đánh dấu lỗi để báo và khóa nút CSV
            loi_csv = True
    # Nút bị khóa khi chưa đủ điều kiện hoặc tạo file thất bại
    khoa_nut_excel = (not duoc_tai) or loi_excel
    # Nút CSV cũng bị khóa theo cùng điều kiện
    khoa_nut_csv = (not duoc_tai) or loi_csv
    # Chia 2 cột cho nút tải Excel và nút tải CSV
    cot_tai_excel, cot_tai_csv = st.columns(2)
    # Cột trái: nút tải Excel
    with cot_tai_excel:
        # Nút tải workbook .xlsx trong bộ nhớ, không ghi file rác vào output/
        st.download_button(
            "Tải file Excel",
            data=du_lieu_excel,
            file_name=ten_file_excel,
            mime=MIME_FILE_EXCEL,
            key="nut_tai_excel",
            disabled=khoa_nut_excel,
            width="stretch",
        )
        # Có lỗi tạo file thì báo câu thân thiện, không lộ chi tiết kỹ thuật
        if loi_excel:
            # Báo người dùng thử lại
            st.error("Có lỗi khi tạo file Excel để tải, hãy thử lại.")
    # Cột phải: nút tải CSV kèm dòng lưu ý giới hạn khi mở bằng Excel
    with cot_tai_csv:
        # Nút tải CSV UTF-8-SIG, dấu ; trong bộ nhớ
        st.download_button(
            "Tải file CSV",
            data=du_lieu_csv,
            file_name=ten_file_csv,
            mime=MIME_FILE_CSV,
            key="nut_tai_csv",
            disabled=khoa_nut_csv,
            width="stretch",
        )
        # Dòng lưu ý bắt buộc dưới nút tải CSV
        st.caption(
            "CSV dùng để nhập vào phần mềm khác. Mở trực tiếp bằng Excel có thể "
            "mất số 0 đầu của số CCCD, nên dùng file Excel nếu cần xem."
        )
        # Có lỗi tạo file thì báo câu thân thiện, không lộ chi tiết kỹ thuật
        if loi_csv:
            # Báo người dùng thử lại
            st.error("Có lỗi khi tạo file CSV để tải, hãy thử lại.")


# Hiển thị tổng kết, thẻ thống kê và thông báo dễ hiểu sau khi xử lý ảnh
def _hien_thi_ket_qua(ket_qua, ds_anh_tam, cau_hinh=None):
    # Dùng cấu hình hiệu lực truyền vào nếu hợp lệ, ngược lại dùng cấu hình chuẩn
    cau_hinh_dung = cau_hinh if isinstance(cau_hinh, dict) else CAU_HINH
    # Bỏ qua nếu kết quả không đúng kiểu từ điển
    if not isinstance(ket_qua, dict):
        return
    # Lấy danh sách bản ghi từng nhóm, phòng thủ nếu giá trị không phải list
    ds_chac_chan = ket_qua.get("chac_chan") or []
    ds_can_xem_lai = ket_qua.get("can_xem_lai") or []
    ds_chua_ro = ket_qua.get("chua_ro") or []
    ds_chac_chan = list(ds_chac_chan) if isinstance(ds_chac_chan, (list, tuple)) else []
    ds_can_xem_lai = list(ds_can_xem_lai) if isinstance(ds_can_xem_lai, (list, tuple)) else []
    ds_chua_ro = list(ds_chua_ro) if isinstance(ds_chua_ro, (list, tuple)) else []
    # Tổng số bản ghi đã xử lý và bảng đổi tên file gốc
    tong_so = len(ds_chac_chan) + len(ds_can_xem_lai) + len(ds_chua_ro)
    bang_ten_file = _bang_ten_file_goc(ds_anh_tam)
    # Cấp/bổ sung mã định danh cho cả 3 nhóm trước khi vẽ giao diện
    bang_ma = _dam_bao_ma_ban_ghi(
        ket_qua, st.session_state.get(KHOA_MA_BAN_GHI)
    )
    # Lưu bảng mã vào phiên để các tab và lần rerun dùng chung
    st.session_state[KHOA_MA_BAN_GHI] = bang_ma
    # Hiển thị dòng tổng kết số lượng 3 nhóm
    st.success(
        f"Đã xử lý xong {tong_so} ảnh: Chắc chắn {len(ds_chac_chan)}, "
        f"Cần xem lại {len(ds_can_xem_lai)}, Chưa rõ {len(ds_chua_ro)}."
    )
    # --- G8.08: Thẻ thống kê 3 nhóm ở đầu trang kết quả ---
    # Màu 3 thẻ đã được đặt trong CSS chung _tao_css_giao_dien theo MAU_NHOM
    # Chia trang kết quả thành 3 cột bằng nhau cho 3 thẻ thống kê
    cot_the_chac_chan, cot_the_can_xem_lai, cot_the_chua_ro = st.columns(3)
    # Thẻ thống kê nhóm Chắc chắn (màu xanh lá)
    with cot_the_chac_chan:
        # Bọc trong container có khóa riêng để CSS chỉ tô đúng thẻ này
        with st.container(key="the_chac_chan"):
            # Hiển thị nhãn nhóm và số lượng bản ghi trong nhóm
            st.metric(TEN_NHOM["chac_chan"], len(ds_chac_chan))
    # Thẻ thống kê nhóm Cần xem lại (màu vàng cam)
    with cot_the_can_xem_lai:
        # Bọc trong container có khóa riêng để CSS chỉ tô đúng thẻ này
        with st.container(key="the_can_xem_lai"):
            # Hiển thị nhãn nhóm và số lượng bản ghi trong nhóm
            st.metric(TEN_NHOM["can_xem_lai"], len(ds_can_xem_lai))
    # Thẻ thống kê nhóm Chưa rõ (màu đỏ)
    with cot_the_chua_ro:
        # Bọc trong container có khóa riêng để CSS chỉ tô đúng thẻ này
        with st.container(key="the_chua_ro"):
            # Hiển thị nhãn nhóm và số lượng bản ghi trong nhóm
            st.metric(TEN_NHOM["chua_ro"], len(ds_chua_ro))
    # --- G9.06–G9.07: khu vực chọn phạm vi, cảnh báo/xác nhận và nút tải file ---
    _hien_thi_khu_vuc_xuat(ket_qua, bang_ten_file)
    # --- G8.09: Tạo 3 tab theo nhóm, tên tab kèm số lượng ---
    # Mỗi tab lấy số lượng từ danh sách kết quả trong session_state
    tab_chac_chan, tab_can_xem_lai, tab_chua_ro = st.tabs(
        [
            # Tab Chắc chắn kèm số bản ghi
            f"{TEN_NHOM['chac_chan']} ({len(ds_chac_chan)})",
            # Tab Cần xem lại kèm số bản ghi
            f"{TEN_NHOM['can_xem_lai']} ({len(ds_can_xem_lai)})",
            # Tab Chưa rõ kèm số bản ghi
            f"{TEN_NHOM['chua_ro']} ({len(ds_chua_ro)})",
        ]
    )
    # Nội dung tab Chắc chắn
    with tab_chac_chan:
        # Lấy thông báo lưu trước đó (nếu có) để hiện sau lần st.rerun
        thong_bao_luu = st.session_state.pop(KHOA_THONG_BAO_LUU, None)
        # Đã lưu thành công thì báo cho người dùng
        if thong_bao_luu:
            # Hiển thị câu xác nhận đã lưu thay đổi
            st.success(str(thong_bao_luu))
        # Nhóm rỗng thì báo rõ để người dùng không thấy tab trống
        if not ds_chac_chan:
            # Thông báo nhóm chưa có bản ghi nào
            st.info("Chưa có bản ghi nào trong nhóm này.")
        else:
            # G11.02: bảo đảm khóa che số CCCD có mặc định bật trước khi tạo toggle
            st.session_state.setdefault(KHOA_CHE_SO_CCCD, True)
            # G11.02: tùy chọn xem đầy đủ số CCCD trên cả bảng; mặc định luôn che
            che_so_cccd = bool(
                st.toggle(
                    "Che số CCCD trên bảng (chỉ hiện 4 số cuối)",
                    key=KHOA_CHE_SO_CCCD,
                    help=(
                        "Bỏ chọn để xem đầy đủ số CCCD trên cả bảng; "
                        "form Cần xem lại/Chưa rõ vẫn hiện đầy đủ."
                    ),
                )
            )
            # Tạo bảng dữ liệu tiếng Việt cho các bản ghi Chắc chắn (che số nếu bật)
            bang_chac_chan = _tao_bang_chac_chan(
                ds_chac_chan,
                bang_ma,
                bang_ten_file,
                che_so_cccd=che_so_cccd,
            )
            # Cấu hình từng cột là ô văn bản để giữ số 0 đầu và định dạng ngày
            cau_hinh_cot = {}
            # Duyệt từng cột của bảng để tạo cấu hình hiển thị
            for ten_cot in bang_chac_chan.columns:
                # Cột mã bản ghi có chú thích riêng và bị khóa không cho sửa
                if ten_cot == COT_MA_BAN_GHI:
                    # Tạo cột văn bản cho mã bản ghi kèm giải thích ngắn
                    cau_hinh_cot[ten_cot] = st.column_config.TextColumn(
                        ten_cot,
                        help="Mã cố định dùng để ghép bản ghi khi lưu.",
                    )
                # G11.02: cột số CCCD khi đang che có chú thích riêng
                elif che_so_cccd and ten_cot == COT_DU_LIEU_BANG["so_cccd"]:
                    # Giải thích vì sao cột đang bị khóa và cách xem đầy đủ
                    cau_hinh_cot[ten_cot] = st.column_config.TextColumn(
                        ten_cot,
                        help="Đang che 4 số cuối; bỏ chọn ô phía trên để xem/sửa đầy đủ.",
                    )
                # Các cột còn lại đều là ô văn bản bình thường
                else:
                    # Tạo cột văn bản cho tên file hoặc trường dữ liệu
                    cau_hinh_cot[ten_cot] = st.column_config.TextColumn(ten_cot)
            # Đọc phiên bản bảng hiện tại để làm mới widget sau mỗi lần lưu
            try:
                # Ép về số nguyên, mặc định 0 nếu chưa có
                phien_ban_bang = int(
                    st.session_state.get(KHOA_PHIEN_BAN_BANG, 0) or 0
                )
            # Giá trị hỏng thì dùng mặc định 0
            except (TypeError, ValueError):
                # Bắt đầu lại từ phiên bản 0
                phien_ban_bang = 0
            # Cột luôn bị khóa khi sửa bảng: mã bản ghi và tên file
            ds_cot_khoa = [COT_MA_BAN_GHI, COT_TEN_FILE]
            # G11.02: đang che số CCCD thì khóa luôn cột này để không sửa nhầm chuỗi đã che
            if che_so_cccd:
                # Thêm cột Số CCCD vào danh sách cột bị khóa
                ds_cot_khoa.append(COT_DU_LIEU_BANG["so_cccd"])
            # Bảng sửa nhanh: khóa cột mã, tên file (và Số CCCD nếu đang che), không thêm/xóa dòng
            bang_da_sua = st.data_editor(
                bang_chac_chan,
                key=f"bang_chac_chan_{phien_ban_bang}",
                hide_index=True,
                num_rows="fixed",
                disabled=ds_cot_khoa,
                column_config=cau_hinh_cot,
            )
            # Nút lưu dữ liệu người dùng đã sửa trong bảng
            if st.button(
                "Lưu thay đổi",
                key="nut_luu_bang_chac_chan",
                type="primary",
            ):
                # Bọc xử lý để lỗi bất ngờ không làm sập giao diện
                try:
                    # Áp dụng các dòng đã sửa, kiểm tra lại và phân loại lại theo ngưỡng hiện tại
                    ket_qua_moi, so_dong_da_sua = _ap_dung_sua_bang_chac_chan(
                        ket_qua,
                        bang_da_sua,
                        bang_ma,
                        cau_hinh=cau_hinh_dung,
                        che_so_cccd=che_so_cccd,
                    )
                # Có lỗi bất ngờ thì báo câu thân thiện, không lưu dữ liệu dở dang
                except Exception:
                    # Báo cho người dùng thử lại
                    st.error("Có lỗi khi lưu thay đổi, hãy thử lại.")
                # Không có lỗi thì cập nhật kết quả hoặc báo không có thay đổi
                else:
                    # Không có ô nào thay đổi thì chỉ thông báo, không chạy lại
                    if so_dong_da_sua == 0:
                        # Nhắc người dùng chưa sửa gì
                        st.info("Không có thay đổi nào để lưu.")
                    # Có bản ghi thay đổi thì lưu kết quả mới và vẽ lại giao diện
                    else:
                        # Ghi kết quả đã phân loại lại vào phiên làm việc
                        st.session_state[KHOA_KET_QUA] = ket_qua_moi
                        # Ghi thông báo để hiển thị sau khi rerun
                        st.session_state[KHOA_THONG_BAO_LUU] = "Đã lưu thay đổi."
                        # Tăng phiên bản bảng để bảng không giữ dữ liệu sửa cũ
                        _tang_phien_ban_bang()
                        # Vẽ lại ngay để thẻ, tên tab và bảng cập nhật số liệu mới
                        st.rerun()
    # Nội dung tab Cần xem lại
    with tab_can_xem_lai:
        # Hiển thị thông báo của lần thao tác trước (nếu có)
        _hien_thi_thong_bao_tab(KHOA_THONG_BAO_XEM_LAI)
        # Nhóm rỗng thì báo rõ cho người dùng
        if not ds_can_xem_lai:
            # Thông báo nhóm chưa có bản ghi nào
            st.info("Chưa có bản ghi nào trong nhóm này.")
        else:
            # Hiển thị từng bản ghi: ảnh trái, lý do vàng và form 8 trường phải
            _hien_thi_can_xem_lai(
                ket_qua,
                ds_can_xem_lai,
                bang_ma,
                bang_ten_file,
                ds_anh_tam,
                cau_hinh=cau_hinh_dung,
            )
    # Nội dung tab Chưa rõ
    with tab_chua_ro:
        # Hiển thị thông báo của lần thao tác trước (nếu có)
        _hien_thi_thong_bao_tab(KHOA_THONG_BAO_CHUA_RO)
        # Nhóm rỗng thì báo rõ cho người dùng
        if not ds_chua_ro:
            # Thông báo nhóm chưa có bản ghi nào
            st.info("Chưa có bản ghi nào trong nhóm này.")
        else:
            # Hiển thị từng bản ghi: ảnh, lý do, nhập tay và thay ảnh khác
            _hien_thi_chua_ro(
                ket_qua,
                ds_chua_ro,
                bang_ma,
                bang_ten_file,
                ds_anh_tam,
                cau_hinh=cau_hinh_dung,
            )


# Kiểm tra loại file và dung lượng, trả danh sách lý do bỏ qua (rỗng = hợp lệ)
def _kiem_tra_file(ten_file, dung_luong, cho_phep_pdf=False):
    """Trả lý do bỏ qua; cho_phep_pdf=True (chỉ ô tải nhiều file) mới nhận PDF."""
    # Danh sách lý do tiếng Việt của file này
    ds_ly_do = []
    # Lấy đuôi file chữ thường để so với danh sách cho phép trong config.py
    duoi = Path(ten_file).suffix.lower()
    # Danh sách định dạng ảnh cho phép cũng chuyển về chữ thường cho chắc chắn
    dinh_dang_anh_cho_phep = tuple(
        str(dinh_dang).lower() for dinh_dang in DINH_DANG_ANH_CHO_PHEP
    )
    # G13.01: ô tải nhiều file nhận thêm PDF; ô Thay ảnh vẫn chỉ nhận ảnh
    if cho_phep_pdf:
        # Gộp ảnh và PDF được phép
        dinh_dang_cho_phep = dinh_dang_anh_cho_phep + tuple(
            str(dinh_dang).lower() for dinh_dang in DINH_DANG_PDF_CHO_PHEP
        )
        # Câu thông báo khi sai định dạng ở ô tải nhiều file
        cau_sai_dinh_dang = "chỉ nhận ảnh JPG, JPEG, PNG hoặc PDF"
    # Luồng Thay ảnh: giữ nguyên chỉ nhận ảnh như trước G13.01
    else:
        # Chỉ cho phép ảnh
        dinh_dang_cho_phep = dinh_dang_anh_cho_phep
        # Câu thông báo khi sai định dạng ở ô Thay ảnh
        cau_sai_dinh_dang = "chỉ nhận ảnh JPG, JPEG hoặc PNG"
    # File sai đuôi thì ghi rõ định dạng được nhận
    if duoi not in dinh_dang_cho_phep:
        ds_ly_do.append(cau_sai_dinh_dang)
    # File vượt dung lượng tối đa lấy từ config.py thì ghi rõ số MB
    if dung_luong > DUNG_LUONG_TOI_DA_BYTE:
        ds_ly_do.append(
            f"dung lượng {_hien_thi_mb(dung_luong)} MB vượt quá {DUNG_LUONG_TOI_DA_MB} MB"
        )
    # Trả về tất cả lý do (có thể rỗng, một hoặc cả hai lý do)
    return ds_ly_do


# Tạo khóa nhận diện danh sách file đang chọn để tránh ghi lại khi rerun
def _tao_khoa_danh_sach(danh_sach_file):
    # Gồm mã file, tên file và dung lượng của từng file theo đúng thứ tự
    return tuple(
        (
            str(getattr(tep, "file_id", "")),
            str(getattr(tep, "name", "")),
            int(getattr(tep, "size", 0) or 0),
        )
        for tep in danh_sach_file
    )


# G13.02: lấy danh sách mục ảnh tạm hiện có trong phiên (luôn trả về list)
def _lay_ds_anh_tam():
    """Trả danh sách mục ảnh tạm đang lưu trong session_state."""
    # Đọc an toàn, sai kiểu thì coi như danh sách rỗng
    ds = st.session_state.get(KHOA_ANH_TAM, [])
    # Chỉ chấp nhận kiểu list
    return ds if isinstance(ds, list) else []


# G13.02: xác định nguồn của một mục ảnh tạm (mục cũ thiếu khóa coi là ảnh tải lên)
def _nguon_anh_tam(muc):
    """Trả 'camera' nếu mục ảnh chụp, ngược lại 'tai_len'."""
    # Chỉ mục có đánh dấu camera mới là ảnh chụp
    if isinstance(muc, dict) and muc.get("nguon") == NGUON_CAMERA:
        # Trả nguồn camera
        return NGUON_CAMERA
    # Mặc định coi là ảnh tải lên (tương thích mục cũ chưa có khóa nguon)
    return NGUON_TAI_LEN


# G13.02: xóa một file tạm, bỏ qua mọi lỗi để giao diện không sập
def _xoa_file_tam(duong_dan):
    """Xóa file tạm nếu có, bỏ qua lỗi đường dẫn/hệ thống."""
    # Không có đường dẫn thì không làm gì
    if not duong_dan:
        # Kết thúc sớm
        return
    # Xóa file, bỏ qua lỗi để không ảnh hưởng giao diện
    try:
        # Dùng missing_ok để không lỗi khi file đã bị xóa
        Path(str(duong_dan)).unlink(missing_ok=True)
    except (OSError, ValueError, TypeError):
        # Bỏ qua lỗi xóa file
        pass


# G13.02: dọn thư mục tạm khi không còn ảnh nào giữ lại trong phiên
def _don_thu_muc_tam_neu_rong():
    """Xóa thư mục tạm và bỏ tham chiếu nếu danh sách ảnh tạm đang rỗng."""
    # Còn ảnh thì không dọn thư mục
    if _lay_ds_anh_tam():
        # Kết thúc sớm
        return
    # Xóa cả thư mục tạm (các file rác còn lại nếu có)
    _xoa_thu_muc(st.session_state.get(KHOA_THU_MUC_TAM))
    # Bỏ tham chiếu để lần sau tạo thư mục mới
    st.session_state[KHOA_THU_MUC_TAM] = None


# G13.02: xóa riêng ảnh tải lên khi ô tải trống, giữ lại ảnh chụp camera
def _xoa_anh_tai_len_giu_camera():
    """Xóa các mục ảnh nguồn tải lên và file tạm của chúng; giữ ảnh camera."""
    # Danh sách ảnh camera cần giữ lại
    ds_giu = []
    # Duyệt từng mục ảnh tạm hiện có
    for muc in _lay_ds_anh_tam():
        # Ảnh tải lên thì xóa file tạm và bỏ khỏi danh sách
        if _nguon_anh_tam(muc) == NGUON_TAI_LEN:
            # Xóa file tạm của ảnh tải lên
            _xoa_file_tam(muc.get("duong_dan_tam") if isinstance(muc, dict) else None)
        # Ảnh camera thì giữ nguyên
        else:
            # Đưa vào danh sách giữ lại
            ds_giu.append(muc)
    # Cập nhật lại danh sách ảnh tạm
    st.session_state[KHOA_ANH_TAM] = ds_giu
    # Xóa cảnh báo tải lên cũ và khóa nhận diện danh sách tải lên
    st.session_state[KHOA_CANH_BAO] = []
    st.session_state[KHOA_KHOA_DANH_SACH] = ()
    # Không còn ảnh nào thì dọn thư mục tạm
    if not ds_giu:
        # Xóa thư mục tạm cũ như hành vi trước G13.02
        _don_thu_muc_tam_neu_rong()
    # Xóa kết quả xử lý cũ để không hiển thị nhầm
    _xoa_ket_qua_xu_ly()


# G13.02: ghép câu tiếng Việt thân thiện cho danh sách mã cảnh báo chất lượng ảnh
def _mo_ta_canh_bao_anh(ds_canh_bao):
    """Trả danh sách câu thông báo thân thiện, bỏ mã rỗng hoặc trùng."""
    # Danh sách câu kết quả
    ds_cau = []
    # Duyệt từng mã cảnh báo (ví dụ 'mo', 'qua_toi')
    for ma in ds_canh_bao or []:
        # Chuẩn hóa mã về chuỗi
        ma_chuan = str(ma or "").strip()
        # Bỏ mã rỗng
        if not ma_chuan:
            # Sang mã kế tiếp
            continue
        # Đổi mã kỹ thuật sang câu hướng dẫn tiếng Việt có sẵn
        cau = lay_thong_bao_than_thien(ma_chuan)
        # Chỉ thêm câu mới để tránh trùng lặp
        if cau and cau not in ds_cau:
            # Ghi nhận câu thông báo
            ds_cau.append(cau)
    # Trả danh sách câu
    return ds_cau


# G13.02: ghi ảnh chụp đã chấp nhận thành PNG tạm và thêm vào danh sách chung
def _luu_anh_chup_vao_danh_sach(anh):
    """Ghi ảnh BGR camera thành PNG trong thư mục tạm, trả mục mới hoặc None."""
    # Bọc lỗi để giao diện không sập khi ghi file
    try:
        # Lấy hoặc tạo thư mục tạm của phiên
        thu_muc = _lay_thu_muc_tam()
        # Đọc số thứ tự ảnh chụp đã dùng, phòng thủ nếu giá trị hỏng
        try:
            # Ép về số nguyên, mặc định 0
            so_thu_tu = int(st.session_state.get(KHOA_DEM_ANH_CHUP, 0) or 0) + 1
        except (TypeError, ValueError):
            # Bắt đầu lại từ 1 nếu giá trị lỗi
            so_thu_tu = 1
        # Tìm tên file PNG chưa tồn tại để không ghi đè
        while True:
            # Tên file tạm riêng cho ảnh chụp
            duong_dan = Path(thu_muc) / f"chup_{so_thu_tu:03d}.png"
            # Nếu chưa tồn tại thì dùng
            if not duong_dan.exists():
                # Thoát vòng lặp tìm tên
                break
            # Tăng số thứ tự để tránh trùng
            so_thu_tu += 1
        # Ghi ảnh PNG ra đĩa; thất bại thì báo None
        if not ghi_anh_png(duong_dan, anh):
            # Nếu chưa có ảnh nào khác thì dọn thư mục tạm rỗng
            _don_thu_muc_tam_neu_rong()
            # Báo thất bại
            return None
        # Lưu lại số thứ tự đã dùng
        st.session_state[KHOA_DEM_ANH_CHUP] = so_thu_tu
        # Đọc kích thước file vừa ghi, lỗi thì coi như 0
        try:
            # Lấy số byte của PNG
            kich_thuoc = duong_dan.stat().st_size
        except OSError:
            # Dùng giá trị an toàn
            kich_thuoc = 0
        # Tạo mục ảnh tạm có đánh dấu nguồn camera
        muc = {
            "ten_goc": f"anh_chup_{so_thu_tu}.png",
            "duong_dan_tam": str(duong_dan),
            "kich_thuoc": kich_thuoc,
            "nguon": NGUON_CAMERA,
        }
        # Thêm vào cùng danh sách với ảnh tải lên
        st.session_state[KHOA_ANH_TAM] = _lay_ds_anh_tam() + [muc]
        # Cập nhật mtime thư mục tạm để không bị dọn nhầm
        _cham_thu_muc_tam(thu_muc)
        # Danh sách ảnh đổi thì kết quả trích xuất cũ không còn đúng
        _xoa_ket_qua_xu_ly()
        # Trả mục vừa thêm
        return muc
    except Exception:
        # Có lỗi bất ngờ thì báo thất bại an toàn
        return None


# G13.02: xử lý ngay một ảnh camera vừa chụp, trả thông báo ngắn dạng dict
def _xu_ly_anh_chup(noi_dung_chup, ma_anh=None):
    """Rõ thì lưu vào danh sách chung; mờ thì giữ chờ trong bộ nhớ (không ghi đĩa)."""
    # Không có dữ liệu ảnh thì báo chụp lại
    if not noi_dung_chup:
        # Trả thông báo cảnh báo ngắn
        return {
            "loai": "warning",
            "noi_dung": "Không nhận được dữ liệu ảnh chụp, hãy chụp lại.",
        }
    # Giải mã bytes ảnh thành mảng BGR để kiểm tra
    anh = doc_anh_tu_bytes(noi_dung_chup)
    # Ảnh hỏng/không giải mã được thì báo chụp lại, không lưu đĩa
    if anh is None:
        # Trả thông báo cảnh báo ngắn
        return {
            "loai": "warning",
            "noi_dung": "Ảnh chụp không đọc được, hãy chụp lại.",
        }
    # Gọi hàm thuần kiểm tra độ rõ và các cảnh báo chất lượng khác
    ket_qua = kiem_tra_anh_chup(anh)
    # Danh sách mã cảnh báo (gồm 'mo' nếu mờ và tối/chói/nhỏ nếu có)
    ds_canh_bao = list(ket_qua.get("canh_bao") or [])
    # Ghép câu cảnh báo cho các lỗi phụ (không gồm 'mo' vì có câu riêng)
    ds_cau_phu = _mo_ta_canh_bao_anh([ma for ma in ds_canh_bao if ma != "mo"])
    # Ảnh mờ bị chặn, chỉ giữ trong bộ nhớ để người dùng quyết định
    if not ket_qua.get("ro"):
        # Lấy danh sách ảnh chụp mờ đang chờ
        ds_cho = st.session_state.get(KHOA_ANH_CHUP_CHO, [])
        # Sai kiểu thì tạo danh sách mới
        if not isinstance(ds_cho, list):
            # Danh sách rỗng ban đầu
            ds_cho = []
        # Mã nhận diện ảnh chờ (băm nội dung nếu chưa truyền vào)
        ma_chuan = str(ma_anh or hashlib.sha256(noi_dung_chup).hexdigest())
        # Không thêm trùng nếu cùng mã đã có trong danh sách chờ
        if not any(
            isinstance(muc, dict) and str(muc.get("ma", "")) == ma_chuan
            for muc in ds_cho
        ):
            # Chỉ lưu bytes ảnh trong session_state, tuyệt đối chưa ghi đĩa
            ds_cho.append(
                {
                    "ma": ma_chuan,
                    "noi_dung": noi_dung_chup,
                    "canh_bao": ds_canh_bao,
                    "do_net": ket_qua.get("do_net"),
                    "nguong_do_mo": ket_qua.get("nguong_do_mo"),
                }
            )
        # Cập nhật danh sách chờ vào phiên
        st.session_state[KHOA_ANH_CHUP_CHO] = ds_cho
        # Câu thông báo ngắn cho người dùng
        noi_dung_tb = (
            "Ảnh chụp bị mờ nên chưa được thêm vào danh sách. "
            "Hãy chụp lại hoặc bấm 'Vẫn dùng ảnh này'."
        )
        # Ghép thêm cảnh báo phụ (tối/chói/nhỏ) nếu có
        if ds_cau_phu:
            # Nối câu hướng dẫn phụ
            noi_dung_tb += " Lưu ý: " + " ".join(ds_cau_phu)
        # Trả thông báo cảnh báo
        return {"loai": "warning", "noi_dung": noi_dung_tb}
    # Ảnh đủ rõ: ghi PNG tạm và thêm vào danh sách chung
    muc = _luu_anh_chup_vao_danh_sach(anh)
    # Ghi file thất bại thì báo chụp lại
    if muc is None:
        # Trả thông báo cảnh báo ngắn
        return {
            "loai": "warning",
            "noi_dung": "Không lưu được ảnh chụp, hãy chụp lại.",
        }
    # Có cảnh báo phụ (tối/chói/nhỏ) thì chỉ cảnh báo, vẫn nhận ảnh
    if ds_cau_phu:
        # Trả thông báo cảnh báo kèm lý do
        return {
            "loai": "warning",
            "noi_dung": "Đã thêm ảnh chụp vào danh sách. Lưu ý: "
            + " ".join(ds_cau_phu),
        }
    # Ảnh rõ và không có cảnh báo nào khác
    return {"loai": "success", "noi_dung": "Đã thêm ảnh chụp vào danh sách."}


# G13.02: chấp nhận ảnh chụp mờ đang chờ, ghi vào danh sách chung kèm cảnh báo
def _chap_nhan_anh_chup_cho(ma_anh):
    """Lưu ảnh mờ đang chờ thành PNG tạm; ảnh vẫn giữ cảnh báo để vào Cần xem lại."""
    # Lấy danh sách ảnh chờ, sai kiểu thì coi như rỗng
    ds_cho = st.session_state.get(KHOA_ANH_CHUP_CHO, [])
    # Chuẩn hóa về list
    if not isinstance(ds_cho, list):
        # Danh sách rỗng
        ds_cho = []
    # Tìm mục cần chấp nhận và giữ các mục còn lại
    muc_cho = None
    ds_con_lai = []
    # Duyệt từng mục chờ
    for muc in ds_cho:
        # So khớp mã ảnh chờ
        if (
            muc_cho is None
            and isinstance(muc, dict)
            and str(muc.get("ma", "")) == str(ma_anh)
        ):
            # Ghi nhận mục cần chấp nhận
            muc_cho = muc
        else:
            # Giữ lại mục khác
            ds_con_lai.append(muc)
    # Không tìm thấy ảnh chờ thì báo thất bại
    if muc_cho is None:
        # Trả None để nơi gọi biết không tìm thấy
        return None
    # Giải mã lại bytes ảnh đang chờ để ghi PNG
    anh = doc_anh_tu_bytes(muc_cho.get("noi_dung"))
    # Ảnh trong bộ nhớ hỏng thì bỏ khỏi danh sách chờ
    if anh is None:
        # Cập nhật danh sách chờ còn lại
        st.session_state[KHOA_ANH_CHUP_CHO] = ds_con_lai
        # Trả thông báo cảnh báo
        return {"loai": "warning", "noi_dung": "Ảnh chụp không đọc được, hãy chụp lại."}
    # Ghi ảnh vào danh sách chung (pixel gốc vẫn bị kiểm tra mờ khi trích xuất)
    muc_moi = _luu_anh_chup_vao_danh_sach(anh)
    # Ghi file thất bại thì giữ nguyên danh sách chờ
    if muc_moi is None:
        # Trả thông báo cảnh báo
        return {"loai": "warning", "noi_dung": "Không lưu được ảnh chụp, hãy chụp lại."}
    # Đã lưu thành công thì xóa ảnh chờ khỏi bộ nhớ
    st.session_state[KHOA_ANH_CHUP_CHO] = ds_con_lai
    # Trả thông báo ngắn: ảnh mờ sẽ vào Cần xem lại khi trích xuất
    return {
        "loai": "warning",
        "noi_dung": (
            "Đã giữ ảnh chụp mờ vào danh sách. Khi trích xuất, ảnh sẽ được "
            "đưa vào nhóm Cần xem lại để kiểm tra lại."
        ),
    }


# G13.02: bỏ một ảnh chụp mờ đang chờ khỏi bộ nhớ
def _bo_anh_chup_cho(ma_anh):
    """Xóa ảnh chụp đang chờ theo mã, chỉ xóa trong bộ nhớ."""
    # Lấy danh sách ảnh chờ
    ds_cho = st.session_state.get(KHOA_ANH_CHUP_CHO, [])
    # Sai kiểu thì coi như rỗng
    if not isinstance(ds_cho, list):
        # Không có gì để xóa
        return
    # Lọc bỏ đúng mục có mã cần xóa
    st.session_state[KHOA_ANH_CHUP_CHO] = [
        muc
        for muc in ds_cho
        if not (isinstance(muc, dict) and str(muc.get("ma", "")) == str(ma_anh))
    ]


# G13.02: xóa một ảnh trong danh sách chung (cả ảnh tải lên lẫn ảnh chụp)
def _xoa_mot_anh_tam(vi_tri):
    """Xóa mục ảnh tạm theo vị trí cùng file tạm; trả True nếu xóa được."""
    # Lấy danh sách ảnh tạm hiện có
    ds = _lay_ds_anh_tam()
    # Vị trí không hợp lệ thì không làm gì
    if not isinstance(vi_tri, int) or vi_tri < 0 or vi_tri >= len(ds):
        # Báo không xóa được
        return False
    # Lấy mục cần xóa
    muc = ds[vi_tri]
    # Xóa file tạm tương ứng
    if isinstance(muc, dict):
        # Xóa file ảnh tạm
        _xoa_file_tam(muc.get("duong_dan_tam"))
    # Tạo danh sách mới không gồm mục vừa xóa
    ds_moi = ds[:vi_tri] + ds[vi_tri + 1 :]
    # Lưu danh sách mới vào phiên
    st.session_state[KHOA_ANH_TAM] = ds_moi
    # Không còn ảnh nào thì dọn thư mục tạm
    if not ds_moi:
        # Dọn thư mục tạm còn lại
        _don_thu_muc_tam_neu_rong()
    # Danh sách ảnh đổi thì kết quả cũ không còn đúng
    _xoa_ket_qua_xu_ly()
    # Báo đã xóa thành công
    return True


# Kiểm tra tên file có phải PDF được phép hay không (G13.01)
def _la_ten_file_pdf(ten_file):
    """Trả True nếu tên file có đuôi PDF thuộc danh sách cho phép."""
    # So đuôi chữ thường với danh sách PDF trong config.py
    return Path(str(ten_file)).suffix.lower() in tuple(
        str(dinh_dang).lower() for dinh_dang in DINH_DANG_PDF_CHO_PHEP
    )


# G13.01: lưu PDF tạm, chuyển từng trang thành PNG tạm rồi luôn xóa PDF tạm
def _luu_pdf_thanh_anh_tam(tep, thu_muc, thu_tu, ten_file, ds_canh_bao):
    """Trả danh sách mục ảnh tạm cho từng trang PDF; lỗi thì cảnh báo và bỏ qua."""
    # Các mục ảnh tạm của PDF này
    ds_muc = []
    # Đọc nội dung PDF đã tải lên
    try:
        # Streamlit UploadedFile có getvalue()
        noi_dung = tep.getvalue()
    # Không đọc được file thì báo rõ và bỏ qua
    except Exception:
        # Ghi cảnh báo tiếng Việt
        ds_canh_bao.append(f"Bỏ qua {ten_file}: không đọc được file tải lên.")
        # Trả danh sách rỗng
        return ds_muc
    # Phòng thủ kiểm tra lại dung lượng thật của nội dung đọc được
    if len(noi_dung) > DUNG_LUONG_TOI_DA_BYTE:
        # Ghi cảnh báo vượt dung lượng
        ds_canh_bao.append(
            f"Bỏ qua {ten_file}: dung lượng {_hien_thi_mb(len(noi_dung))} MB "
            f"vượt quá {DUNG_LUONG_TOI_DA_MB} MB."
        )
        # Trả danh sách rỗng
        return ds_muc
    # Ghi PDF gốc vào file tạm để pypdfium2 đọc theo đường dẫn
    duong_dan_pdf_tam = Path(thu_muc) / f"{thu_tu:03d}_{ten_file}"
    # Bọc bước ghi PDF tạm để dọn file dở dang khi lỗi
    try:
        # Ghi nội dung PDF xuống thư mục tạm
        duong_dan_pdf_tam.write_bytes(noi_dung)
    # Không ghi được PDF tạm
    except Exception:
        # Xóa file dở dang nếu có
        try:
            # Bỏ qua nếu file chưa được tạo
            duong_dan_pdf_tam.unlink(missing_ok=True)
        # Bỏ qua lỗi xóa file
        except OSError:
            # Không làm gì thêm
            pass
        # Ghi cảnh báo tiếng Việt
        ds_canh_bao.append(f"Bỏ qua {ten_file}: không đọc hoặc lưu được file tạm.")
        # Trả danh sách rỗng
        return ds_muc
    # Chuyển từng trang PDF thành ảnh trong bộ nhớ; luôn xóa PDF tạm bằng finally
    try:
        # Bọc riêng lời gọi chuyển PDF để lỗi bất ngờ không làm sập app
        try:
            # Render toàn bộ trang thành ảnh BGR (tối đa 10 trang, 200 dpi)
            ds_trang, ma_loi_pdf = pdf_thanh_anh(duong_dan_pdf_tam)
        # Lỗi bất ngờ ngoài dự phòng của hàm chuyển PDF
        except Exception:
            # Coi như không đọc được PDF
            ds_trang, ma_loi_pdf = [], "khong_doc_duoc"
    # Luôn xóa PDF gốc tạm dù chuyển thành công hay lỗi
    finally:
        # Thử xóa file PDF tạm, bỏ qua lỗi hệ thống
        try:
            # Xóa PDF tạm đã ghi ở trên
            duong_dan_pdf_tam.unlink(missing_ok=True)
        # Bỏ qua lỗi xóa file
        except OSError:
            # Không làm gì thêm
            pass
    # PDF quá số trang: báo rõ giới hạn và bỏ qua
    if ma_loi_pdf == "qua_so_trang":
        # Ghi cảnh báo tiếng Việt nêu rõ số trang tối đa
        ds_canh_bao.append(
            f"Bỏ qua {ten_file}: file PDF có nhiều hơn {SO_TRANG_PDF_TOI_DA} trang, "
            f"chỉ xử lý tối đa {SO_TRANG_PDF_TOI_DA} trang."
        )
        # Trả danh sách rỗng
        return ds_muc
    # PDF hỏng/rỗng/có mật khẩu: báo rõ và bỏ qua
    if ma_loi_pdf is not None or not ds_trang:
        # Ghi cảnh báo tiếng Việt
        ds_canh_bao.append(
            f"Bỏ qua {ten_file}: không đọc được file PDF "
            "(hỏng, có mật khẩu hoặc không phải PDF)."
        )
        # Trả danh sách rỗng
        return ds_muc
    # Phần tên PDF không kèm đuôi để đặt tên PNG tạm
    ten_than = Path(ten_file).stem or "tai_lieu"
    # Các trang đã ghi PNG thành công: (đường dẫn, tên gốc từng trang)
    ds_trang_moi = []
    # Các đường dẫn PNG đã chạm tới để dọn nếu có lỗi giữa chừng
    ds_duong_dan_da_ghi = []
    # Ghi từng trang thành PNG tạm; lỗi thì dọn sạch các trang dở dang
    try:
        # Duyệt lần lượt từng trang kèm số thứ tự 1-based
        for so_trang, anh_trang in enumerate(ds_trang, start=1):
            # Tên file PNG tạm duy nhất theo file tải lên và số trang
            duong_dan_png = (
                Path(thu_muc)
                / f"{thu_tu:03d}_{ten_than}_trang_{so_trang}.png"
            )
            # Ghi nhận đường dẫn để dọn nếu lỗi
            ds_duong_dan_da_ghi.append(duong_dan_png)
            # Ghi ảnh trang ra PNG; thất bại thì coi như lỗi cả PDF này
            if not ghi_anh_png(duong_dan_png, anh_trang):
                # Ném lỗi để nhảy vào khối dọn dẹp bên dưới
                raise OSError("ghi_anh_png_that_bai")
            # Lưu tên gốc dạng "tên.pdf - trang k" cho giao diện
            ten_goc_trang = f"{ten_file} - trang {so_trang}"
            # Ghi nhận trang đã lưu thành công
            ds_trang_moi.append((duong_dan_png, ten_goc_trang))
    # Lỗi khi ghi PNG trang
    except Exception:
        # Xóa mọi PNG dở dang đã tạo cho PDF này
        for duong_dan_png in ds_duong_dan_da_ghi:
            # Bỏ qua lỗi xóa từng file
            try:
                # Xóa file PNG nếu tồn tại
                duong_dan_png.unlink(missing_ok=True)
            # Bỏ qua lỗi xóa file
            except OSError:
                # Sang file kế tiếp
                continue
        # Ghi cảnh báo tiếng Việt
        ds_canh_bao.append(f"Bỏ qua {ten_file}: không lưu được ảnh tạm từ PDF.")
        # Trả danh sách rỗng
        return ds_muc
    # Tạo mục ảnh tạm cho từng trang đã ghi thành công
    for duong_dan_png, ten_goc_trang in ds_trang_moi:
        # Lấy kích thước PNG tạm, lỗi thì coi như 0 byte
        try:
            # Đọc kích thước file PNG trên đĩa
            kich_thuoc = duong_dan_png.stat().st_size
        # Không đọc được kích thước
        except OSError:
            # Dùng giá trị an toàn
            kich_thuoc = 0
        # Thêm mục theo đúng cấu trúc ảnh tạm của phiên (nguồn tải lên)
        ds_muc.append(
            {
                "ten_goc": ten_goc_trang,
                "duong_dan_tam": str(duong_dan_png),
                "kich_thuoc": kich_thuoc,
                "nguon": NGUON_TAI_LEN,
            }
        )
    # Trả các mục ảnh tạm của PDF
    return ds_muc


# Lưu tạm toàn bộ file người dùng vừa chọn vào thư mục tạm của phiên
def _luu_anh_tam(danh_sach_file):
    """Lưu ảnh/PDF đã chọn thành file tạm; PDF được tách thành từng trang PNG (G13.01).

    G13.02: giữ lại ảnh chụp camera trong cùng danh sách chung khi đổi file tải lên.
    """
    # Lấy danh sách ảnh tạm hiện có và tách riêng ảnh chụp camera cần giữ
    ds_cu = _lay_ds_anh_tam()
    ds_camera_giu = [
        muc for muc in ds_cu if _nguon_anh_tam(muc) == NGUON_CAMERA
    ]
    # Còn ảnh camera thì giữ thư mục tạm, chỉ xóa file ảnh tải lên cũ
    if ds_camera_giu:
        # Duyệt từng mục cũ để xóa riêng file của ảnh tải lên
        for muc in ds_cu:
            # Chỉ xóa mục không phải ảnh camera
            if _nguon_anh_tam(muc) != NGUON_CAMERA and isinstance(muc, dict):
                # Xóa file tải lên cũ
                _xoa_file_tam(muc.get("duong_dan_tam"))
    # Không có ảnh camera thì giữ cách cũ: xóa cả thư mục tạm cũ
    else:
        # Xóa thư mục tạm cũ để không lẫn file của lần chọn trước
        _xoa_thu_muc(st.session_state.get(KHOA_THU_MUC_TAM))
    # Danh sách file thay đổi thì kết quả xử lý cũ không còn đúng nữa
    _xoa_ket_qua_xu_ly()
    # Danh sách file đã lưu tạm thành công và danh sách cảnh báo
    ds_anh_tam = []
    ds_canh_bao = []
    # Tạo/lấy thư mục tạm cho danh sách hiện tại
    thu_muc = _lay_thu_muc_tam()
    # Duyệt từng file kèm số thứ tự để tránh trùng tên
    for thu_tu, tep in enumerate(danh_sach_file, start=1):
        # Lấy tên file an toàn để hiển thị và đặt tên file tạm
        ten_file = _lam_sach_ten_file(getattr(tep, "name", "") or "anh")
        # Lấy dung lượng file đã tải lên, thiếu thì coi như 0 byte
        try:
            dung_luong = int(getattr(tep, "size", 0) or 0)
        except (TypeError, ValueError):
            dung_luong = 0
        # Kiểm tra loại file và dung lượng trước khi ghi tạm (cho phép PDF)
        ds_ly_do = _kiem_tra_file(ten_file, dung_luong, cho_phep_pdf=True)
        # File không hợp lệ thì ghi cảnh báo rõ lý do nhưng không dừng cả lô
        if ds_ly_do:
            ds_canh_bao.append(f"Bỏ qua {ten_file}: {', '.join(ds_ly_do)}.")
            continue
        # G13.01: PDF được tách thành từng trang PNG tạm (không giữ PDF gốc)
        if _la_ten_file_pdf(ten_file):
            # Chuyển PDF thành các mục ảnh tạm theo trang
            ds_anh_tam.extend(
                _luu_pdf_thanh_anh_tam(tep, thu_muc, thu_tu, ten_file, ds_canh_bao)
            )
            # Sang file kế tiếp
            continue
        # Tạo đường dẫn file tạm nằm chắc trong thư mục tạm
        duong_dan_tam = Path(thu_muc) / f"{thu_tu:03d}_{ten_file}"
        try:
            # Đọc toàn bộ nội dung file đã tải lên
            noi_dung = tep.getvalue()
            # Phòng thủ: kiểm tra lại dung lượng thật của nội dung đọc được
            if len(noi_dung) > DUNG_LUONG_TOI_DA_BYTE:
                ds_canh_bao.append(
                    f"Bỏ qua {ten_file}: dung lượng {_hien_thi_mb(len(noi_dung))} MB "
                    f"vượt quá {DUNG_LUONG_TOI_DA_MB} MB."
                )
                continue
            # Ghi nội dung ra file tạm
            duong_dan_tam.write_bytes(noi_dung)
        except Exception:
            # Xóa file tạm nếu ghi dở dang rồi bỏ qua file lỗi
            try:
                duong_dan_tam.unlink(missing_ok=True)
            except OSError:
                pass
            # Ghi cảnh báo tiếng Việt để hiển thị cho người dùng
            ds_canh_bao.append(f"Bỏ qua {ten_file}: không đọc hoặc lưu được file tạm.")
            # Tiếp tục xử lý các file còn lại
            continue
        # Lưu thông tin file tạm để giai đoạn sau dùng tiếp (nguồn tải lên)
        ds_anh_tam.append(
            {
                "ten_goc": ten_file,
                "duong_dan_tam": str(duong_dan_tam),
                "kich_thuoc": len(noi_dung),
                "nguon": NGUON_TAI_LEN,
            }
        )
    # Gộp ảnh tải lên mới (đứng trước) với ảnh chụp camera đang giữ (nếu có)
    ds_tong = ds_anh_tam + ds_camera_giu
    # G11.01: không còn ảnh nào thì xóa thư mục tạm rỗng, tránh để lại rác
    if not ds_tong:
        # Xóa thư mục tạm vừa tạo (chưa có file nào bên trong)
        _xoa_thu_muc(thu_muc)
        # Bỏ tham chiếu để lần chọn ảnh sau tạo thư mục mới
        st.session_state[KHOA_THU_MUC_TAM] = None
    else:
        # Còn ít nhất một ảnh tạm: cập nhật mtime để giữ thư mục này khi dọn dẹp
        _cham_thu_muc_tam(st.session_state.get(KHOA_THU_MUC_TAM) or thu_muc)
    # Cập nhật kết quả vào phiên làm việc
    st.session_state[KHOA_ANH_TAM] = ds_tong
    st.session_state[KHOA_CANH_BAO] = ds_canh_bao
    st.session_state[KHOA_KHOA_DANH_SACH] = _tao_khoa_danh_sach(danh_sach_file)


def _chay_giao_dien():
    """Dựng toàn bộ giao diện Streamlit của IDScanCheck."""
    # Cấu hình thông tin trang, phải gọi trước mọi lệnh giao diện khác
    st.set_page_config(
        page_title="IDScanCheck",  # Tiêu đề hiển thị trên tab trình duyệt
        page_icon="🪪",  # Biểu tượng nhỏ hiển thị trên tab trình duyệt
        layout="centered",  # Bố cục gọn ở giữa màn hình
    )

    # G8.15: vừa xác nhận xóa tất cả thì dọn sạch phiên nhưng giữ thanh trượt
    if st.session_state.get(KHOA_XOA_SACH_PHIEN):
        # Duyệt bản sao danh sách khóa để xóa an toàn trong lúc lặp
        for khoa in list(st.session_state.keys()):
            # Giữ nguyên giá trị thanh trượt ngưỡng OCR người dùng đang chọn
            if khoa == KHOA_NGUONG_TIN_CAY:
                # Bỏ qua không xóa khóa thanh trượt
                continue
            # Giữ cờ đã dọn thư mục tạm cũ để không quét lại lần nữa
            if khoa == KHOA_DA_DON_TAM_CU:
                # Bỏ qua không xóa cờ dọn dẹp
                continue
            # Xóa ảnh, ảnh tạm, kết quả, form, thông báo và ô tải ảnh
            st.session_state.pop(khoa, None)

    # G8.15: dọn thư mục tạm cũ của chính ứng dụng khi mở phiên mới
    if not st.session_state.get(KHOA_DA_DON_TAM_CU):
        # Chỉ quét thư mục tạm hệ thống, bỏ qua thư mục của phiên đang chạy
        _don_thu_muc_tam_cu(
            thu_muc_hien_tai=st.session_state.get(KHOA_THU_MUC_TAM)
        )
        # Ghi nhận đã dọn một lần cho phiên này
        st.session_state[KHOA_DA_DON_TAM_CU] = True
    # G11.01: mỗi lần chạy lại thì cập nhật mtime thư mục tạm của phiên đang mở
    # để tab/cửa sổ khác khi dọn dẹp không xóa nhầm thư mục còn đang dùng
    _cham_thu_muc_tam(st.session_state.get(KHOA_THU_MUC_TAM))

    # G8.16: chèn CSS dùng chung, màu 3 nhóm lấy từ MAU_NHOM
    st.markdown(_tao_css_giao_dien(), unsafe_allow_html=True)

    # G8.17 + G8.15: sidebar gồm thanh trượt ngưỡng OCR và nút xóa tất cả
    with st.sidebar:
        # Tiêu đề nhóm thiết lập trong sidebar
        st.markdown("### ⚙️ Cài đặt")
        # Thanh trượt chỉnh ngưỡng tin cậy OCR từ 0.5 đến 0.95, mặc định 0.8
        st.slider(
            "Độ khắt khe OCR",
            min_value=0.5,
            max_value=0.95,
            value=float(NGUONG_TIN_CAY_OCR),
            step=0.05,
            key=KHOA_NGUONG_TIN_CAY,
            help="Kéo cao thì nhiều dữ liệu OCR bị xếp vào Cần xem lại hơn.",
        )
        # Chú thích rõ phạm vi áp dụng của thanh trượt
        st.caption(
            "Áp dụng cho lần trích xuất tiếp theo và các lần kiểm tra lại, không đổi kết quả đã có."
        )
        # Đường kẻ ngăn phần thiết lập với nút xóa
        st.divider()
        # Nút mở bước xác nhận thay vì xóa ngay
        if st.button("Xóa tất cả và làm lại", key="nut_xoa_tat_ca", width="stretch"):
            # Bật trạng thái chờ xác nhận xóa
            st.session_state[KHOA_CHO_XOA_TAT_CA] = True
        # Chỉ hiện cảnh báo và 2 lựa chọn khi đang chờ xác nhận
        if st.session_state.get(KHOA_CHO_XOA_TAT_CA):
            # Cảnh báo rõ thao tác không thể hoàn tác
            st.warning(
                "Bạn có chắc muốn xóa toàn bộ ảnh tạm và kết quả không? Thao tác này không thể hoàn tác."
            )
            # Nút xác nhận xóa thật sự
            if st.button(
                "Xác nhận xóa tất cả",
                key="nut_xac_nhan_xoa_tat_ca",
                type="primary",
                width="stretch",
            ):
                # Xóa thư mục tạm trên ổ đĩa và đánh dấu dọn sạch phiên
                _thuc_hien_xoa_tat_ca()
                # Chạy lại để giao diện về trạng thái ban đầu, giữ thanh trượt
                st.rerun()
            # Nút hủy để giữ nguyên dữ liệu
            if st.button("Hủy", key="nut_huy_xoa_tat_ca", width="stretch"):
                # Tắt trạng thái chờ xác nhận
                st.session_state[KHOA_CHO_XOA_TAT_CA] = False
                # Chạy lại để ẩn cảnh báo
                st.rerun()
        # Ghi rõ trên giao diện việc dọn ảnh tạm còn sót khi đóng trình duyệt giữa chừng
        st.caption(
            "Ảnh tạm còn lại khi đóng trình duyệt giữa chừng sẽ được tự dọn khi mở lại ứng dụng sau 24 giờ."
        )

    # Lấy cấu hình hiệu lực theo thanh trượt ngưỡng OCR đang chọn
    cau_hinh_hien_tai = _lay_cau_hinh_hien_tai()

    # Hiển thị tiêu đề chính của ứng dụng
    st.title("IDScanCheck")

    # Hiển thị mô tả ngắn một câu về chức năng của ứng dụng
    st.caption(
        "Kiểm tra và phân loại ảnh CCCD thành 3 nhóm: Chắc chắn, Cần xem lại và Chưa rõ."
    )

    # Gom 3 bước hướng dẫn vào khung trang trí gọn gàng ở đầu trang
    with st.container(key="gioi_thieu_buoc"):
        # Chia phần hướng dẫn thành 3 cột bằng nhau
        cot_1, cot_2, cot_3 = st.columns(3)

        # Cột 1: hướng dẫn bước tải ảnh
        with cot_1:
            # Tiêu đề của bước 1
            st.markdown("### 1. Tải ảnh")
            # Mô tả ngắn cách thực hiện bước 1
            st.write("Kéo thả hoặc chọn ảnh CCCD hoặc file PDF cần kiểm tra.")

        # Cột 2: hướng dẫn bước kiểm tra kết quả
        with cot_2:
            # Tiêu đề của bước 2
            st.markdown("### 2. Kiểm tra kết quả")
            # Mô tả ngắn cách thực hiện bước 2
            st.write("Xem lại từng nhóm và sửa dữ liệu nếu cần.")

        # Cột 3: hướng dẫn bước tải file Excel hoặc CSV
        with cot_3:
            # Tiêu đề của bước 3
            st.markdown("### 3. Tải kết quả")
            # Mô tả ngắn cách thực hiện bước 3
            st.write("Xuất kết quả đã kiểm tra ra file Excel hoặc CSV.")

    # Đường kẻ ngăn phần hướng dẫn với khu vực tải ảnh
    st.divider()

    # G13.02: 2 tab nhập ảnh dùng chung một danh sách ảnh tạm của phiên
    with st.container(key="khu_nhap_anh"):
        # Tạo 2 tab: tải ảnh/PDF và chụp ảnh bằng camera
        tab_tai_len, tab_chup_anh = st.tabs(["Tải ảnh/PDF", "Chụp ảnh"])

        # --- Tab Tải ảnh/PDF ---
        with tab_tai_len:
            # Ô kéo thả cho phép chọn nhiều ảnh cùng lúc
            tep_tai_len = st.file_uploader(
                "Kéo thả hoặc chọn nhiều ảnh CCCD",  # Nhãn hiển thị trên giao diện
                accept_multiple_files=True,  # Cho phép chọn nhiều file trong một lần
                key="o_tai_anh_cccd",  # Khóa cố định để Streamlit giữ file qua các lần rerun
                help=(  # Dòng gợi ý ngắn ngay dưới nhãn ô tải ảnh
                    "Chỉ nhận ảnh JPG, JPEG, PNG hoặc PDF "
                    f"(PDF tối đa {SO_TRANG_PDF_TOI_DA} trang); "
                    f"mỗi file tối đa {DUNG_LUONG_TOI_DA_MB} MB. "
                    "PDF nhiều trang xử lý chậm hơn (khoảng 7–8 giây mỗi trang OCR)."
                ),
            )

            # Chuẩn hóa danh sách file đã chọn về dạng list để dễ xử lý
            if not tep_tai_len:
                # Không có file nào được chọn
                danh_sach_file = []
            elif isinstance(tep_tai_len, (list, tuple)):
                # Streamlit trả về list khi cho phép chọn nhiều file
                danh_sach_file = list(tep_tai_len)
            else:
                # Phòng thủ nếu chỉ nhận được một file đơn lẻ
                danh_sach_file = [tep_tai_len]

            # G13.02: ô tải trống thì chỉ xóa ảnh tải lên cũ, giữ lại ảnh chụp camera
            if not danh_sach_file:
                # Chỉ dọn khi trước đó có ảnh tải lên (tránh xóa kết quả của ảnh chụp)
                if st.session_state.get(KHOA_KHOA_DANH_SACH) != ():
                    # Xóa riêng ảnh tải lên cũ
                    _xoa_anh_tai_len_giu_camera()
                # Lấy danh sách ảnh chung và ảnh chụp đang chờ
                ds_anh_tam_hien_co = _lay_ds_anh_tam()
                ds_chup_cho = st.session_state.get(KHOA_ANH_CHUP_CHO, [])
                # Chưa có ảnh nào cả (kể cả ảnh chụp) thì báo như cũ
                if not ds_anh_tam_hien_co and not ds_chup_cho:
                    # Hiển thị thông báo chưa có ảnh nào
                    st.info("Chưa chọn ảnh nào.")
            else:
                # Tính khóa nhận diện danh sách file hiện tại
                khoa_moi = _tao_khoa_danh_sach(danh_sach_file)
                # Chỉ lưu tạm lại khi danh sách file thay đổi
                if st.session_state.get(KHOA_KHOA_DANH_SACH) != khoa_moi:
                    # Lưu tạm các file mới chọn (giữ nguyên ảnh camera đang có)
                    _luu_anh_tam(danh_sach_file)
                # Lấy danh sách ảnh chung và chỉ đếm phần ảnh tải lên cho thông báo
                ds_anh_tam = _lay_ds_anh_tam()
                ds_anh_tai_len = [
                    muc
                    for muc in ds_anh_tam
                    if _nguon_anh_tam(muc) == NGUON_TAI_LEN
                ]
                # Lấy danh sách cảnh báo từ phiên
                ds_canh_bao = st.session_state.get(KHOA_CANH_BAO, [])
                # Hiển thị số ảnh đã chọn và số file xử lý được
                if ds_canh_bao:
                    # Có file bị bỏ qua: nêu rõ số hợp lệ và số bị bỏ qua
                    st.write(
                        f"Đã chọn {len(danh_sach_file)} ảnh: "
                        f"{len(ds_anh_tai_len)} ảnh hợp lệ, "
                        f"{len(ds_canh_bao)} ảnh bị bỏ qua."
                    )
                    # Gom cảnh báo thành một khối gạch đầu dòng dễ đọc
                    st.warning("\n".join(f"- {canh_bao}" for canh_bao in ds_canh_bao))
                # Tất cả file đều hợp lệ và đã được lưu tạm (PDF tính theo trang)
                elif ds_anh_tai_len:
                    # Báo số ảnh tải lên hợp lệ
                    st.success(
                        f"Đã chọn {len(ds_anh_tai_len)} ảnh hợp lệ và lưu tạm xong."
                    )

        # --- Tab Chụp ảnh (G13.02) ---
        with tab_chup_anh:
            # Hướng dẫn khung chụp ngắn gọn, dễ hiểu cho người mới
            st.markdown(
                "**Hướng dẫn chụp:** đặt giấy tờ nằm gọn trong khung, giữ máy "
                "song song với mặt giấy tờ, chụp nơi đủ sáng và tránh ánh sáng "
                "chiếu trực tiếp để không bị chói."
            )
            # Ghi chú điều kiện chạy camera và lưu ý khi thử nghiệm
            st.caption(
                "Camera chỉ hoạt động khi mở ứng dụng qua localhost hoặc HTTPS. "
                "Chỉ chụp giấy tờ giả hoặc đã che thông tin khi thử nghiệm. "
                "Ảnh mờ sẽ bị chặn để chụp lại; ảnh bị tối, chói hoặc quá nhỏ chỉ cảnh báo. "
                "Camera laptop thường kém nét hơn, có thể chụp bằng điện thoại rồi tải lên."
            )
            # Widget chụp ảnh trả về đối tượng file trong bộ nhớ (hoặc None)
            anh_chup = st.camera_input(
                "Chụp ảnh giấy tờ",
                key="o_chup_anh_cccd",
                help="Ảnh mờ bị chặn ngay sau khi chụp; có thể chọn 'Vẫn dùng ảnh này' nếu cần.",
            )
            # Chưa chụp hoặc người dùng đã xóa ảnh trên widget
            if anh_chup is None:
                # Xóa danh sách hash đã xử lý để lần chụp sau được xử lý lại
                st.session_state[KHOA_DANH_DA_ANH_CHUP] = []
            else:
                # Đọc bytes ảnh vừa chụp, lỗi thì coi như rỗng
                try:
                    # Streamlit UploadedFile có getvalue()
                    noi_dung_chup = anh_chup.getvalue()
                except Exception:
                    # Không đọc được thì dùng bytes rỗng để báo lỗi thân thiện
                    noi_dung_chup = b""
                # Băm nội dung để tránh xử lý lặp lại cùng một ảnh mỗi lần rerun
                ma_chup = hashlib.sha256(noi_dung_chup).hexdigest()
                # Lấy danh sách hash đã xử lý trong phiên
                ds_ma_da_xu_ly = st.session_state.get(KHOA_DANH_DA_ANH_CHUP, [])
                # Phòng thủ nếu giá trị không phải list
                if not isinstance(ds_ma_da_xu_ly, list):
                    # Tạo danh sách mới
                    ds_ma_da_xu_ly = []
                # Chỉ xử lý khi đây là ảnh chụp mới
                if ma_chup not in ds_ma_da_xu_ly:
                    # Ghi nhận hash đã xử lý
                    ds_ma_da_xu_ly.append(ma_chup)
                    # Lưu danh sách hash vào phiên
                    st.session_state[KHOA_DANH_DA_ANH_CHUP] = ds_ma_da_xu_ly
                    # Kiểm tra ảnh: rõ thì lưu vào danh sách chung, mờ thì giữ chờ
                    st.session_state[KHOA_THONG_BAO_ANH_CHUP] = _xu_ly_anh_chup(
                        noi_dung_chup, ma_chup
                    )
            # Hiển thị thông báo ngắn kết quả lần chụp gần nhất (nếu có)
            thong_bao_chup = st.session_state.get(KHOA_THONG_BAO_ANH_CHUP)
            # Chỉ hiển thị khi thông báo đúng cấu trúc và có nội dung
            if isinstance(thong_bao_chup, dict) and thong_bao_chup.get("noi_dung"):
                # Lấy loại thông báo để chọn đúng màu
                loai_tb_chup = thong_bao_chup.get("loai")
                # Đổi nội dung về chuỗi an toàn
                noi_dung_tb_chup = str(thong_bao_chup.get("noi_dung"))
                # Hiển thị đúng thành phần Streamlit theo loại
                if loai_tb_chup == "success":
                    # Thông báo thành công màu xanh
                    st.success(noi_dung_tb_chup)
                elif loai_tb_chup == "warning":
                    # Thông báo cảnh báo màu vàng
                    st.warning(noi_dung_tb_chup)
                elif loai_tb_chup == "error":
                    # Thông báo lỗi màu đỏ
                    st.error(noi_dung_tb_chup)
                else:
                    # Thông báo thường
                    st.info(noi_dung_tb_chup)
            # Hiển thị các ảnh chụp mờ đang chờ (chỉ giữ trong bộ nhớ, chưa ghi đĩa)
            ds_chup_cho = st.session_state.get(KHOA_ANH_CHUP_CHO, [])
            # Chỉ duyệt khi dữ liệu đúng kiểu list
            if isinstance(ds_chup_cho, list):
                # Duyệt bản sao để an toàn khi bấm nút làm thay đổi state
                for thu_tu_cho, muc_cho in enumerate(list(ds_chup_cho)):
                    # Bỏ qua mục sai cấu trúc
                    if not isinstance(muc_cho, dict):
                        # Sang mục kế tiếp
                        continue
                    # Lấy mã nhận diện ảnh chờ
                    ma_cho = str(muc_cho.get("ma", ""))
                    # Tạo khóa widget an toàn và duy nhất
                    khoa_ma_cho = (
                        _khoa_an_toan(ma_cho)[:16] or f"cho_{thu_tu_cho}"
                    )
                    # Hiển thị ảnh chụp mờ trực tiếp từ bộ nhớ, không cần file trên đĩa
                    try:
                        # st.image nhận bytes ảnh
                        st.image(
                            muc_cho.get("noi_dung"),
                            caption="Ảnh chụp đang chờ xử lý (chưa lưu)",
                            width="content",
                        )
                    except Exception:
                        # Ảnh hỏng trong bộ nhớ thì báo nhẹ, không làm sập app
                        st.info("Không hiển thị được ảnh chụp đang chờ.")
                    # Ghép câu cảnh báo chất lượng của ảnh chờ
                    ds_cau_canh_bao = _mo_ta_canh_bao_anh(
                        muc_cho.get("canh_bao")
                    )
                    # Câu cảnh báo chính: ảnh chờ vì chưa đủ rõ
                    cau_canh_bao = (
                        "Ảnh chụp đang chờ vì chưa đủ rõ (chưa lưu vào danh sách)."
                    )
                    # Nối thêm câu hướng dẫn nếu có
                    if ds_cau_canh_bao:
                        # Ghép các cảnh báo phụ
                        cau_canh_bao += " " + " ".join(ds_cau_canh_bao)
                    # Hiển thị cảnh báo màu vàng
                    st.warning(cau_canh_bao)
                    # Hàng 2 nút: vẫn dùng ảnh này hoặc bỏ ảnh
                    cot_dung_anh, cot_bo_anh = st.columns(2)
                    # Nút "Vẫn dùng ảnh này": lưu ảnh vào danh sách chung
                    with cot_dung_anh:
                        # Bấm để chấp nhận ảnh mờ
                        if st.button(
                            "Vẫn dùng ảnh này",
                            key=f"nut_dung_anh_chup_{khoa_ma_cho}",
                            width="stretch",
                        ):
                            # Lưu ảnh chờ vào danh sách chung
                            ket_qua_dung = _chap_nhan_anh_chup_cho(ma_cho)
                            # Lưu thông báo ngắn nếu có
                            if isinstance(ket_qua_dung, dict):
                                # Ghi thông báo để hiển thị sau rerun
                                st.session_state[KHOA_THONG_BAO_ANH_CHUP] = ket_qua_dung
                            # Vẽ lại để danh sách chung cập nhật ngay
                            st.rerun()
                    # Nút "Bỏ ảnh này": chỉ xóa khỏi bộ nhớ
                    with cot_bo_anh:
                        # Bấm để bỏ ảnh chờ
                        if st.button(
                            "Bỏ ảnh này",
                            key=f"nut_bo_anh_chup_{khoa_ma_cho}",
                            width="stretch",
                        ):
                            # Xóa ảnh chờ khỏi bộ nhớ
                            _bo_anh_chup_cho(ma_cho)
                            # Ghi thông báo ngắn
                            st.session_state[KHOA_THONG_BAO_ANH_CHUP] = {
                                "loai": "info",
                                "noi_dung": "Đã bỏ ảnh chụp đang chờ.",
                            }
                            # Vẽ lại giao diện
                            st.rerun()

    # G13.02: danh sách ảnh chung cho cả ảnh tải lên và ảnh chụp
    ds_anh_tam_chung = _lay_ds_anh_tam()
    # Chỉ hiển thị khi đã có ít nhất một ảnh
    if ds_anh_tam_chung:
        # Tiêu đề danh sách kèm tổng số ảnh
        st.markdown(f"**Ảnh đã chọn ({len(ds_anh_tam_chung)} ảnh)**")
        # Duyệt từng ảnh để hiện tên, nguồn và nút xóa riêng
        for vi_tri_anh, muc_anh in enumerate(list(ds_anh_tam_chung)):
            # Bỏ qua mục sai cấu trúc
            if not isinstance(muc_anh, dict):
                # Sang mục kế tiếp
                continue
            # Ghi rõ ảnh này đến từ tải lên hay chụp ảnh
            nhan_nguon_anh = (
                "ảnh chụp"
                if _nguon_anh_tam(muc_anh) == NGUON_CAMERA
                else "tải lên"
            )
            # Lấy tên hiển thị thân thiện
            ten_hien_thi_anh = str(
                muc_anh.get("ten_goc")
                or Path(str(muc_anh.get("duong_dan_tam", ""))).name
                or "ảnh"
            )
            # Chia 2 cột: tên ảnh bên trái, nút xóa bên phải
            cot_ten_anh, cot_xoa_anh = st.columns([4, 1])
            # Hiển thị số thứ tự, tên ảnh và nguồn
            with cot_ten_anh:
                # Dòng thông tin ảnh
                st.write(
                    f"{vi_tri_anh + 1}. {ten_hien_thi_anh} ({nhan_nguon_anh})"
                )
            # Nút xóa từng ảnh
            with cot_xoa_anh:
                # Bấm để xóa đúng ảnh này khỏi danh sách chung
                if st.button(
                    "Xóa ảnh này",
                    key=f"nut_xoa_anh_{vi_tri_anh}",
                    width="stretch",
                ):
                    # Xóa ảnh và file tạm tương ứng
                    _xoa_mot_anh_tam(vi_tri_anh)
                    # Vẽ lại để danh sách và nút trích xuất cập nhật
                    st.rerun()

    # --- G8.06: Nút bắt đầu trích xuất và thanh tiến độ ---

    # Lấy danh sách ảnh tạm hiện có trong phiên (rỗng nếu chưa chọn ảnh)
    ds_anh_tam = st.session_state.get(KHOA_ANH_TAM, [])
    # Chỉ lấy các mục đúng cấu trúc có đường dẫn file tạm để đưa vào pipeline
    ds_duong_dan_xu_ly = [
        str(muc["duong_dan_tam"])
        for muc in (ds_anh_tam if isinstance(ds_anh_tam, list) else [])
        if isinstance(muc, dict) and muc.get("duong_dan_tam")
    ]
    # Tổng số ảnh hợp lệ sẽ được xử lý
    tong_so_anh = len(ds_duong_dan_xu_ly)
    # Nút bắt đầu trích xuất; chưa có ảnh hợp lệ thì vô hiệu hóa
    nut_bat_dau = st.button(
        "Bắt đầu trích xuất",
        type="primary",
        key="nut_bat_dau_trich_xuat",
        disabled=(tong_so_anh == 0),
        width="stretch",
    )
    # Lấy kết quả đã có trong phiên (nếu có) để giữ nguyên trạng thái sau rerun
    ket_qua_cu = st.session_state.get(KHOA_KET_QUA)
    # Đặt trạng thái ban đầu cho thanh tiến độ
    if isinstance(ket_qua_cu, dict) and tong_so_anh > 0:
        # Đã có kết quả cho danh sách ảnh hiện tại: thanh đầy và báo đã xử lý xong
        thanh_tien_do = st.progress(
            1.0, text=f"Đã xử lý {tong_so_anh}/{tong_so_anh} ảnh"
        )
    else:
        # Chưa xử lý: thanh rỗng và nhắc người dùng bấm nút
        thanh_tien_do = st.progress(0.0, text="Chưa bắt đầu trích xuất.")

    # Khi người dùng bấm nút và có ảnh hợp lệ thì chạy pipeline
    if nut_bat_dau and tong_so_anh > 0:
        # Xóa kết quả cũ trước khi chạy lại để tránh hiển thị nhầm
        _xoa_ket_qua_xu_ly()

        # Callback cập nhật thanh tiến độ sau mỗi ảnh pipeline xử lý xong
        def _cap_nhat_tien_do(da_xong, tong_so, ban_ghi):
            # Tính tỷ lệ đã xong, phòng thủ nếu tổng số không hợp lệ
            try:
                ty_le = float(da_xong) / float(tong_so)
            except (TypeError, ValueError, ZeroDivisionError):
                ty_le = 0.0
            # Giới hạn tỷ lệ trong khoảng 0..1 để thuộc tính tiến độ luôn hợp lệ
            ty_le = max(0.0, min(1.0, ty_le))
            # Hiển thị tiến độ đang chạy theo đúng mẫu "Đang xử lý ảnh k/N"
            thanh_tien_do.progress(
                ty_le, text=f"Đang xử lý ảnh {da_xong}/{tong_so}"
            )

        # Bọc lời gọi pipeline để lỗi bất ngờ không làm sập ứng dụng
        try:
            # Xử lý tuần tự danh sách ảnh tạm theo ngưỡng OCR hiện tại, tắt AI
            ket_qua_moi = process_nhieu(
                ds_duong_dan_xu_ly,
                callback_tien_do=_cap_nhat_tien_do,
                cau_hinh=cau_hinh_hien_tai,
                dung_ai=False,
            )
            # Kiểm tra kết quả trả về đúng cấu trúc từ điển
            if not isinstance(ket_qua_moi, dict):
                raise ValueError("ket_qua_khong_hop_le")
        except Exception:
            # Có lỗi: xóa kết quả, đưa thanh về ban đầu và báo câu thân thiện
            _xoa_ket_qua_xu_ly()
            thanh_tien_do.progress(0.0, text="Chưa bắt đầu trích xuất.")
            st.error("Có lỗi khi xử lý ảnh, hãy thử lại hoặc nhập tay.")
        else:
            # Lưu kết quả vào phiên làm việc để không mất khi rerun
            st.session_state[KHOA_KET_QUA] = ket_qua_moi
            # Cấp mã định danh mới cho toàn bộ bản ghi của lần xử lý này
            st.session_state[KHOA_MA_BAN_GHI] = _dam_bao_ma_ban_ghi(ket_qua_moi, {})
            # Xóa thông báo lưu cũ để không hiện nhầm sang kết quả mới
            st.session_state[KHOA_THONG_BAO_LUU] = None
            # Tăng phiên bản bảng để bảng sửa bắt đầu với dữ liệu mới
            _tang_phien_ban_bang()
            # Khi xử lý xong đổi dòng trạng thái để không gây hiểu nhầm đang chạy
            thanh_tien_do.progress(
                1.0, text=f"Đã xử lý {tong_so_anh}/{tong_so_anh} ảnh"
            )

    # Hiển thị tổng kết và hướng dẫn thân thiện nếu đã có kết quả cho danh sách hiện tại
    ket_qua_hien_tai = st.session_state.get(KHOA_KET_QUA)
    if isinstance(ket_qua_hien_tai, dict) and tong_so_anh > 0:
        # Gọi hàm hiển thị kết quả kèm ngưỡng OCR hiện tại cho các lần kiểm tra lại
        _hien_thi_ket_qua(
            ket_qua_hien_tai, ds_anh_tam, cau_hinh=cau_hinh_hien_tai
        )


# Chỉ chạy giao diện khi Streamlit thực thi file này như chương trình chính
if __name__ == "__main__":
    # Gọi hàm dựng giao diện
    _chay_giao_dien()
