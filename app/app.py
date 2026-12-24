# app/app.py - Giao diện Streamlit của IDScanCheck (G8.01–G8.10)
# Import thư viện chuẩn để dọn thư mục tạm và xử lý đường dẫn
import atexit
import shutil
import tempfile
from pathlib import Path

# Import thư viện Streamlit để dựng giao diện
import streamlit as st

# Đọc giới hạn loại file, dung lượng, tên 3 nhóm và màu nhóm từ cấu hình chung
from config import (
    DINH_DANG_ANH_CHO_PHEP,
    DUNG_LUONG_TOI_DA_BYTE,
    DUNG_LUONG_TOI_DA_MB,
    MAU_NHOM,
    TEN_NHOM,
)

# Hàm xử lý nhiều ảnh của pipeline (mặc định không dùng AI)
from core.pipeline import process_nhieu

# Các khóa lưu trạng thái tải ảnh trong phiên làm việc
KHOA_THU_MUC_TAM = "thu_muc_tam"
KHOA_ANH_TAM = "anh_tam"
KHOA_CANH_BAO = "canh_bao_tai_len"
KHOA_KHOA_DANH_SACH = "khoa_danh_sach"
KHOA_KET_QUA = "ket_qua"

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


# Xóa kết quả xử lý cũ khi danh sách ảnh thay đổi
def _xoa_ket_qua_xu_ly():
    # Đặt kết quả về None để giao diện không hiển thị kết quả của lần chọn trước
    st.session_state[KHOA_KET_QUA] = None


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
        # Nhóm rỗng thì báo rõ để người dùng không thấy tab trống
        if not ds_chac_chan:
            # Thông báo nhóm chưa có bản ghi nào
            st.info("Chưa có bản ghi nào trong nhóm này.")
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
        # Khi xử lý xong đổi dòng trạng thái để không gây hiểu nhầm đang chạy
        thanh_tien_do.progress(
            1.0, text=f"Đã xử lý {tong_so_anh}/{tong_so_anh} ảnh"
        )

# Hiển thị tổng kết và hướng dẫn thân thiện nếu đã có kết quả cho danh sách hiện tại
ket_qua_hien_tai = st.session_state.get(KHOA_KET_QUA)
if isinstance(ket_qua_hien_tai, dict) and tong_so_anh > 0:
    # Gọi hàm hiển thị kết quả (G8.06) kèm thông báo dễ hiểu (G8.07)
    _hien_thi_ket_qua(ket_qua_hien_tai, ds_anh_tam)
