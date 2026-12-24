# app/app.py - Giao diện Streamlit của IDScanCheck (G8.01–G8.05)
# Import thư viện chuẩn để dọn thư mục tạm và xử lý đường dẫn
import atexit
import shutil
import tempfile
from pathlib import Path

# Import thư viện Streamlit để dựng giao diện
import streamlit as st

# Đọc giới hạn loại file và dung lượng từ cấu hình chung của dự án
from config import DINH_DANG_ANH_CHO_PHEP, DUNG_LUONG_TOI_DA_BYTE, DUNG_LUONG_TOI_DA_MB

# Các khóa lưu trạng thái tải ảnh trong phiên làm việc
KHOA_THU_MUC_TAM = "thu_muc_tam"
KHOA_ANH_TAM = "anh_tam"
KHOA_CANH_BAO = "canh_bao_tai_len"
KHOA_KHOA_DANH_SACH = "khoa_danh_sach"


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


# Lưu tạm toàn bộ file người dùng vừa chọn vào thư mục tạm của phiên
def _luu_anh_tam(danh_sach_file):
    # Xóa thư mục tạm cũ để không lẫn file của lần chọn trước
    _xoa_thu_muc(st.session_state.get(KHOA_THU_MUC_TAM))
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
