# app/app.py - Phần đầu giao diện IDScanCheck
# Import thư viện Streamlit để dựng giao diện
import streamlit as st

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
