# app/app.py - Giao diện Streamlit của IDScanCheck (G8.01–G8.10)
# Import thư viện chuẩn để dọn thư mục tạm và xử lý đường dẫn
import atexit
import shutil
import tempfile
from pathlib import Path

# Import pandas để tạo bảng dữ liệu cho st.data_editor
import pandas as pd

# Import thư viện Streamlit để dựng giao diện
import streamlit as st

# Đọc giới hạn loại file, dung lượng, tên 3 nhóm, màu nhóm và cấu hình kiểm tra
from config import (
    CAU_HINH,
    DINH_DANG_ANH_CHO_PHEP,
    DUNG_LUONG_TOI_DA_BYTE,
    DUNG_LUONG_TOI_DA_MB,
    MAU_NHOM,
    TEN_NHOM,
)

# Dùng lại đúng các hàm kiểm tra và phân loại đã có từ G7
from core.classifier import phat_hien_trung, phan_loai, thu_thap_ly_do

# Hàm xử lý nhiều ảnh của pipeline (mặc định không dùng AI)
from core.pipeline import process_nhieu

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
# Khóa lưu thông báo sau khi lưu để hiển thị lại sau st.rerun
KHOA_THONG_BAO_LUU = "thong_bao_luu"

# Danh sách 3 nhóm kết quả hợp lệ theo đúng thứ tự hiển thị
NHOM_HOP_LE = ("chac_chan", "can_xem_lai", "chua_ro")

# Tên cột khóa và tên file trong bảng sửa nhanh
COT_MA_BAN_GHI = "Mã bản ghi"
COT_TEN_FILE = "Tên file"

# Ánh xạ trường dữ liệu của BanGhi sang tên cột tiếng Việt có dấu trong bảng
COT_DU_LIEU_BANG = {
    "so_cccd": "Số CCCD",
    "ho_ten": "Họ và tên",
    "ngay_sinh": "Ngày sinh",
    "gioi_tinh": "Giới tính",
    "que_quan": "Quê quán",
    "noi_thuong_tru": "Nơi thường trú",
    "ngay_cap": "Ngày cấp",
    "ngay_het_han": "Ngày hết hạn",
}

# Tên trường tiếng Việt có dấu dùng để ghép câu hướng dẫn (chỉ dùng tên trường, không dùng giá trị)
TEN_TRUONG_HIEN_THI = {
    "so_cccd": "số CCCD",
    "ho_ten": "họ tên",
    "ngay_sinh": "ngày sinh",
    "gioi_tinh": "giới tính",
    "que_quan": "quê quán",
    "noi_thuong_tru": "nơi thường trú",
    "ngay_cap": "ngày cấp",
    "ngay_het_han": "ngày hết hạn",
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


# Tạo hoặc lấy lại thư mục tạm của phiên hiện tại
def _lay_thu_muc_tam():
    # Lấy thư mục tạm đã tạo trước đó trong phiên (nếu có)
    thu_muc = st.session_state.get(KHOA_THU_MUC_TAM)
    # Tạo mới nếu chưa có hoặc thư mục cũ không còn tồn tại
    if not thu_muc or not Path(thu_muc).is_dir():
        # Tạo thư mục tạm ngoài thư mục dự án, tên có tiền tố dễ nhận biết
        thu_muc = tempfile.mkdtemp(prefix="idscancheck_")
        # Lưu đường dẫn vào phiên để các lần rerun dùng lại
        st.session_state[KHOA_THU_MUC_TAM] = thu_muc
        # Tự động xóa thư mục tạm khi tắt tiến trình Streamlit
        atexit.register(_xoa_thu_muc, thu_muc)
    # Trả về đường dẫn thư mục tạm đang dùng
    return thu_muc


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


# Tạo bảng dữ liệu cho tab Chắc chắn với cột mã định danh và tên cột tiếng Việt
def _tao_bang_chac_chan(ds_chac_chan, bang_ma, bang_ten_file=None):
    """Trả DataFrame gồm Mã bản ghi, Tên file và 8 cột dữ liệu tiếng Việt."""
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
            # Đổi giá trị sang chuỗi hiển thị an toàn
            dong[ten_cot] = _hien_thi_gia_tri_bang(gia_tri)
        # Thêm dòng vào danh sách
        ds_dong.append(dong)
    # Tạo DataFrame với đầy đủ cột kể cả khi chưa có dòng nào
    return pd.DataFrame(ds_dong, columns=ds_cot)


# Áp dụng dữ liệu bảng đã sửa vào các bản ghi rồi kiểm tra, phân loại lại
def _ap_dung_sua_bang_chac_chan(ket_qua, bang_da_sua, bang_ma, cau_hinh=None):
    """Ghép theo mã bản ghi, cập nhật dòng đổi, chạy lại G7 và trả (kết quả, số dòng đổi)."""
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
            gia_tri_moi = _chuan_hoa_gia_tri_bang(dong.get(ten_cot))
            # Chuẩn hóa giá trị cũ đang có trên bản ghi để so sánh
            gia_tri_cu = _chuan_hoa_gia_tri_bang(getattr(ban_ghi, truong, None))
            # Nếu giá trị không đổi thì không ghi đè
            if gia_tri_moi == gia_tri_cu:
                # Sang trường kế tiếp
                continue
            # Cập nhật giá trị mới vào trường tương ứng của bản ghi
            setattr(ban_ghi, truong, gia_tri_moi)
            # Ghi nhận bản ghi có thay đổi
            co_thay_doi = True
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
    # Chạy lại kiểm tra dữ liệu bằng đúng hàm G7 cho từng bản ghi đã sửa
    for ban_ghi in ds_da_sua:
        # Gắn lại các lý do như L01, L06, L07, L08, L11, L12... theo dữ liệu mới
        thu_thap_ly_do(ban_ghi, cau_hinh=cau_hinh_dung)
    # Gom toàn bộ bản ghi của cả lô để kiểm tra trùng số CCCD (L10)
    tat_ca_ban_ghi = []
    # Duyệt đủ 3 nhóm theo thứ tự cố định
    for nhom in ("chac_chan", "can_xem_lai", "chua_ro"):
        # Lấy danh sách bản ghi của nhóm
        ds_ban_ghi = ket_qua.get(nhom)
        # Chỉ gom khi giá trị là list/tuple
        if isinstance(ds_ban_ghi, (list, tuple)):
            # Nối các bản ghi vào danh sách chung
            tat_ca_ban_ghi.extend(ds_ban_ghi)
    # Chạy lại phát hiện trùng số CCCD trên toàn lô bằng đúng hàm G7
    phat_hien_trung(tat_ca_ban_ghi)
    # Phân loại lại từng bản ghi bằng đúng hàm G7
    for ban_ghi in tat_ca_ban_ghi:
        # Cập nhật trang_thai theo bộ lý do hiện tại
        phan_loai(ban_ghi, cau_hinh=cau_hinh_dung)
    # Tạo từ điển kết quả mới đủ 3 khóa nhóm
    ket_qua_moi = {"chac_chan": [], "can_xem_lai": [], "chua_ro": []}
    # Gom lại từng bản ghi vào đúng nhóm theo trang_thai mới
    for ban_ghi in tat_ca_ban_ghi:
        # Lấy trạng thái vừa phân loại
        trang_thai = getattr(ban_ghi, "trang_thai", None)
        # Trạng thái lạ thì quy về chưa rõ để không làm mất bản ghi
        if trang_thai not in ket_qua_moi:
            # Gán nhóm an toàn
            trang_thai = "chua_ro"
            # Cập nhật lại trạng thái trên bản ghi
            ban_ghi.trang_thai = trang_thai
        # Thêm bản ghi vào đúng nhóm mới
        ket_qua_moi[trang_thai].append(ban_ghi)
    # Trả về kết quả mới và số bản ghi đã sửa
    return ket_qua_moi, len(ds_da_sua)


# Hiển thị danh sách cảnh báo thân thiện của một nhóm bản ghi
def _hien_thi_canh_bao_nhom(ds_ban_ghi, trang_thai, bang_ten_file):
    """Hiển thị tên file, tên nhóm và các câu hướng dẫn thân thiện của nhóm."""
    # Duyệt từng bản ghi cần người dùng chú ý
    for ban_ghi in ds_ban_ghi:
        # Lấy tên file gốc nếu ánh xạ được, không thì dùng tên file trong bản ghi
        ten_file = str(getattr(ban_ghi, "ten_file", "") or "?")
        # Đổi tên file tạm sang tên file gốc để người dùng dễ nhận ra
        ten_hien_thi = bang_ten_file.get(Path(ten_file).name, ten_file)
        # Lấy danh sách câu hướng dẫn thân thiện của bản ghi
        ds_thong_bao = thong_bao_cua_ban_ghi(ban_ghi)
        # Không có thông báo nào thì bỏ qua
        if not ds_thong_bao:
            continue
        # Hiển thị tên file và nhóm kết quả, sau đó là các câu hướng dẫn
        st.markdown(f"**{ten_hien_thi}** — {TEN_NHOM.get(trang_thai, trang_thai)}")
        # Gom các câu hướng dẫn thành danh sách gạch đầu dòng
        st.warning("\n".join(f"- {thong_bao}" for thong_bao in ds_thong_bao))


# Hiển thị tổng kết, thẻ thống kê và thông báo dễ hiểu sau khi xử lý ảnh
def _hien_thi_ket_qua(ket_qua, ds_anh_tam):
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
    # Hiển thị dòng tổng kết số lượng 3 nhóm
    st.success(
        f"Đã xử lý xong {tong_so} ảnh: Chắc chắn {len(ds_chac_chan)}, "
        f"Cần xem lại {len(ds_can_xem_lai)}, Chưa rõ {len(ds_chua_ro)}."
    )
    # --- G8.08: Thẻ thống kê 3 nhóm ở đầu trang kết quả ---
    # Màu chữ và số của từng thẻ lấy trực tiếp từ MAU_NHOM trong config.py
    css_the_thong_ke = f"""
    <style>
    /* Thẻ Chắc chắn: màu xanh lá */
    div.st-key-the_chac_chan [data-testid="stMetricValue"],
    div.st-key-the_chac_chan [data-testid="stMetricLabel"] {{
        color: {MAU_NHOM["chac_chan"]};
    }}
    /* Thẻ Cần xem lại: màu vàng cam */
    div.st-key-the_can_xem_lai [data-testid="stMetricValue"],
    div.st-key-the_can_xem_lai [data-testid="stMetricLabel"] {{
        color: {MAU_NHOM["can_xem_lai"]};
    }}
    /* Thẻ Chưa rõ: màu đỏ */
    div.st-key-the_chua_ro [data-testid="stMetricValue"],
    div.st-key-the_chua_ro [data-testid="stMetricLabel"] {{
        color: {MAU_NHOM["chua_ro"]};
    }}
    </style>
    """
    # Chèn đoạn CSS nhỏ để tô màu đúng 3 thẻ theo từng nhóm
    st.markdown(css_the_thong_ke, unsafe_allow_html=True)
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
            # Lấy và bổ sung mã định danh cho mọi bản ghi nếu còn thiếu
            bang_ma = _dam_bao_ma_ban_ghi(
                ket_qua, st.session_state.get(KHOA_MA_BAN_GHI)
            )
            # Lưu bảng mã vào phiên để các lần rerun và lần lưu sau dùng lại
            st.session_state[KHOA_MA_BAN_GHI] = bang_ma
            # Tạo bảng dữ liệu tiếng Việt cho các bản ghi Chắc chắn
            bang_chac_chan = _tao_bang_chac_chan(
                ds_chac_chan, bang_ma, bang_ten_file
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
            # Bảng sửa nhanh: khóa cột mã và tên file, không cho thêm/xóa dòng
            bang_da_sua = st.data_editor(
                bang_chac_chan,
                key=f"bang_chac_chan_{phien_ban_bang}",
                hide_index=True,
                num_rows="fixed",
                disabled=[COT_MA_BAN_GHI, COT_TEN_FILE],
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
                    # Áp dụng các dòng đã sửa, kiểm tra lại và phân loại lại theo G7
                    ket_qua_moi, so_dong_da_sua = _ap_dung_sua_bang_chac_chan(
                        ket_qua, bang_da_sua, bang_ma, cau_hinh=CAU_HINH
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
        # Nhóm rỗng thì báo rõ cho người dùng
        if not ds_can_xem_lai:
            # Thông báo nhóm chưa có bản ghi nào
            st.info("Chưa có bản ghi nào trong nhóm này.")
        else:
            # Hiển thị cảnh báo thân thiện của các bản ghi cần xem lại
            _hien_thi_canh_bao_nhom(ds_can_xem_lai, "can_xem_lai", bang_ten_file)
    # Nội dung tab Chưa rõ
    with tab_chua_ro:
        # Nhóm rỗng thì báo rõ cho người dùng
        if not ds_chua_ro:
            # Thông báo nhóm chưa có bản ghi nào
            st.info("Chưa có bản ghi nào trong nhóm này.")
        else:
            # Hiển thị cảnh báo thân thiện của các bản ghi chưa rõ
            _hien_thi_canh_bao_nhom(ds_chua_ro, "chua_ro", bang_ten_file)


# Kiểm tra loại file và dung lượng, trả danh sách lý do bỏ qua (rỗng = hợp lệ)
def _kiem_tra_file(ten_file, dung_luong):
    # Danh sách lý do tiếng Việt của file này
    ds_ly_do = []
    # Lấy đuôi file chữ thường để so với danh sách cho phép trong config.py
    duoi = Path(ten_file).suffix.lower()
    # Danh sách định dạng cho phép cũng chuyển về chữ thường cho chắc chắn
    dinh_dang_cho_phep = tuple(str(dinh_dang).lower() for dinh_dang in DINH_DANG_ANH_CHO_PHEP)
    # File sai đuôi thì ghi rõ chỉ nhận ảnh JPG, JPEG hoặc PNG
    if duoi not in dinh_dang_cho_phep:
        ds_ly_do.append("chỉ nhận ảnh JPG, JPEG hoặc PNG")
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


# Xóa trạng thái và thư mục tạm khi người dùng không còn chọn ảnh nào
def _xoa_trang_thai_tai_anh():
    # Xóa thư mục tạm cũ (nếu có)
    _xoa_thu_muc(st.session_state.get(KHOA_THU_MUC_TAM))
    # Đặt lại các khóa về trạng thái rỗng
    st.session_state[KHOA_THU_MUC_TAM] = None
    st.session_state[KHOA_ANH_TAM] = []
    st.session_state[KHOA_CANH_BAO] = []
    st.session_state[KHOA_KHOA_DANH_SACH] = ()
    # Xóa kết quả xử lý cũ để không hiển thị nhầm
    _xoa_ket_qua_xu_ly()


# Lưu tạm toàn bộ file người dùng vừa chọn vào thư mục tạm của phiên
def _luu_anh_tam(danh_sach_file):
    # Xóa thư mục tạm cũ để không lẫn file của lần chọn trước
    _xoa_thu_muc(st.session_state.get(KHOA_THU_MUC_TAM))
    # Danh sách file thay đổi thì kết quả xử lý cũ không còn đúng nữa
    _xoa_ket_qua_xu_ly()
    # Danh sách file đã lưu tạm thành công và danh sách cảnh báo
    ds_anh_tam = []
    ds_canh_bao = []
    # Tạo thư mục tạm mới cho danh sách hiện tại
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
        # Kiểm tra loại file và dung lượng trước khi ghi tạm
        ds_ly_do = _kiem_tra_file(ten_file, dung_luong)
        # File không hợp lệ thì ghi cảnh báo rõ lý do nhưng không dừng cả lô
        if ds_ly_do:
            ds_canh_bao.append(f"Bỏ qua {ten_file}: {', '.join(ds_ly_do)}.")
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
        # Lưu thông tin file tạm để giai đoạn sau dùng tiếp
        ds_anh_tam.append(
            {
                "ten_goc": ten_file,
                "duong_dan_tam": str(duong_dan_tam),
                "kich_thuoc": len(noi_dung),
            }
        )
    # Cập nhật kết quả vào phiên làm việc
    st.session_state[KHOA_ANH_TAM] = ds_anh_tam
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

    # Chèn đoạn CSS nhỏ để bo góc nút bấm và ẩn menu mặc định
    st.markdown(
        """
        <style>
        /* Bo góc các nút bấm và nút tải file */
        .stButton > button,
        .stDownloadButton > button {
            border-radius: 0.5rem;
        }
        /* Ẩn menu mặc định (ba chấm) ở góc trên bên phải */
        #MainMenu {
            visibility: hidden;
        }
        </style>
        """,
        unsafe_allow_html=True,  # Cho phép Streamlit hiểu đoạn HTML/CSS này
    )

    # Hiển thị tiêu đề chính của ứng dụng
    st.title("IDScanCheck")

    # Hiển thị mô tả ngắn một câu về chức năng của ứng dụng
    st.caption(
        "Kiểm tra và phân loại ảnh CCCD thành 3 nhóm: Chắc chắn, Cần xem lại và Chưa rõ."
    )

    # Chia phần hướng dẫn thành 3 cột bằng nhau
    cot_1, cot_2, cot_3 = st.columns(3)

    # Cột 1: hướng dẫn bước tải ảnh
    with cot_1:
        # Tiêu đề của bước 1
        st.markdown("### 1. Tải ảnh")
        # Mô tả ngắn cách thực hiện bước 1
        st.write("Kéo thả hoặc chọn ảnh CCCD cần kiểm tra.")

    # Cột 2: hướng dẫn bước kiểm tra kết quả
    with cot_2:
        # Tiêu đề của bước 2
        st.markdown("### 2. Kiểm tra kết quả")
        # Mô tả ngắn cách thực hiện bước 2
        st.write("Xem lại từng nhóm và sửa dữ liệu nếu cần.")

    # Cột 3: hướng dẫn bước tải file Excel
    with cot_3:
        # Tiêu đề của bước 3
        st.markdown("### 3. Tải file Excel")
        # Mô tả ngắn cách thực hiện bước 3
        st.write("Xuất kết quả đã kiểm tra ra file Excel.")

    # Đường kẻ ngăn phần hướng dẫn với khu vực tải ảnh
    st.divider()

    # Ô kéo thả cho phép chọn nhiều ảnh cùng lúc
    tep_tai_len = st.file_uploader(
        "Kéo thả hoặc chọn nhiều ảnh CCCD",  # Nhãn hiển thị trên giao diện
        accept_multiple_files=True,  # Cho phép chọn nhiều file trong một lần
        key="o_tai_anh_cccd",  # Khóa cố định để Streamlit giữ file qua các lần rerun
        help=(  # Dòng gợi ý ngắn ngay dưới nhãn ô tải ảnh
            "Chỉ nhận ảnh JPG, JPEG, PNG; "
            f"mỗi ảnh tối đa {DUNG_LUONG_TOI_DA_MB} MB."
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

    # Chưa chọn ảnh thì dọn thư mục tạm và báo cho người dùng
    if not danh_sach_file:
        # Dọn sạch trạng thái cũ của lần tải trước
        _xoa_trang_thai_tai_anh()
        # Hiển thị thông báo chưa có ảnh nào
        st.info("Chưa chọn ảnh nào.")
    else:
        # Tính khóa nhận diện danh sách file hiện tại
        khoa_moi = _tao_khoa_danh_sach(danh_sach_file)
        # Chỉ lưu tạm lại khi danh sách file thay đổi
        if st.session_state.get(KHOA_KHOA_DANH_SACH) != khoa_moi:
            # Lưu tạm các file mới chọn
            _luu_anh_tam(danh_sach_file)
        # Lấy danh sách file đã lưu thành công từ phiên
        ds_anh_tam = st.session_state.get(KHOA_ANH_TAM, [])
        # Lấy danh sách cảnh báo từ phiên
        ds_canh_bao = st.session_state.get(KHOA_CANH_BAO, [])
        # Hiển thị số ảnh đã chọn và số file xử lý được
        if ds_canh_bao:
            # Có file bị bỏ qua: nêu rõ số hợp lệ và số bị bỏ qua
            st.write(
                f"Đã chọn {len(danh_sach_file)} ảnh: {len(ds_anh_tam)} ảnh hợp lệ, "
                f"{len(ds_canh_bao)} ảnh bị bỏ qua."
            )
            # Gom cảnh báo thành một khối gạch đầu dòng dễ đọc
            st.warning("\n".join(f"- {canh_bao}" for canh_bao in ds_canh_bao))
        else:
            # Tất cả file đều hợp lệ và đã được lưu tạm
            st.success(
                f"Đã chọn {len(danh_sach_file)} ảnh hợp lệ và lưu tạm xong."
            )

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
            # Xử lý tuần tự danh sách ảnh tạm; bỏ trống dung_ai để dùng mặc định False
            ket_qua_moi = process_nhieu(
                ds_duong_dan_xu_ly, callback_tien_do=_cap_nhat_tien_do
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
        # Gọi hàm hiển thị kết quả (G8.06) kèm thông báo dễ hiểu (G8.07)
        _hien_thi_ket_qua(ket_qua_hien_tai, ds_anh_tam)


# Chỉ chạy giao diện khi Streamlit thực thi file này như chương trình chính
if __name__ == "__main__":
    # Gọi hàm dựng giao diện
    _chay_giao_dien()
