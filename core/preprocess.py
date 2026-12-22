# -*- coding: utf-8 -*-
"""Đánh giá chất lượng ảnh và chuyển ảnh sang thang xám (G4.01 + G4.02).

- do_mo(anh): đo độ nét bằng phương sai Laplacian (càng nhỏ càng mờ).
- danh_gia_anh(anh): trả danh sách cảnh báo 'mo', 'qua_toi', 'qua_sang', 'qua_nho'.
- sang_xam(anh): chuyển ảnh sang thang xám an toàn (ảnh đã xám thì giữ nguyên).

Các ngưỡng được đọc từ config.CAU_HINH (không hard-code trong file này).

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 core\\preprocess.py
"""

import sys
from pathlib import Path

import cv2
import numpy as np

# Khi chạy trực tiếp file này (python core\\preprocess.py), thêm thư mục gốc dự án
# vào sys.path để import được config và core.*; khi được import từ nơi khác thì bỏ qua.
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import CAU_HINH
from core.image_io import doc_anh
from core.logger import cau_hinh_logger


# G4.02: chuyển ảnh sang thang xám an toàn
def sang_xam(anh):
    """Chuyển ảnh sang thang xám; ảnh đã xám thì giữ nguyên; lỗi trả None."""
    # Bọc trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Ảnh None thì không có gì để chuyển
        if anh is None:
            # Ghi log cảnh báo ngắn gọn (không có dữ liệu ảnh/CCCD)
            cau_hinh_logger().warning("Không chuyển được ảnh sang xám: ảnh đầu vào là None")
            # Trả None để nơi gọi biết là không chuyển được
            return None

        # Đầu vào phải là mảng numpy
        if not isinstance(anh, np.ndarray):
            # Ghi log khi đầu vào sai kiểu
            cau_hinh_logger().warning("Không chuyển được ảnh sang xám: đầu vào không phải mảng numpy")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # Mảng rỗng (0 phần tử) thì không có ảnh
        if anh.size == 0:
            # Ghi log khi mảng rỗng
            cau_hinh_logger().warning("Không chuyển được ảnh sang xám: mảng ảnh rỗng")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # Ảnh đã là ảnh xám (chỉ có 2 chiều: cao, rộng) thì giữ nguyên
        if anh.ndim == 2:
            # Trả lại nguyên mảng xám ban đầu
            return anh

        # Ảnh nhiều kênh màu (3 chiều: cao, rộng, số kênh)
        if anh.ndim == 3:
            # Lấy số kênh màu của ảnh
            so_kenh = anh.shape[2]

            # Ảnh màu BGR 3 kênh (đầu ra bình thường của doc_anh)
            if so_kenh == 3:
                # Đổi BGR sang xám bằng OpenCV, trả về mảng 2 chiều
                return cv2.cvtColor(anh, cv2.COLOR_BGR2GRAY)

            # Ảnh có thêm kênh trong suốt (BGRA 4 kênh)
            if so_kenh == 4:
                # Đổi BGRA sang xám, bỏ qua kênh trong suốt
                return cv2.cvtColor(anh, cv2.COLOR_BGRA2GRAY)

            # Ảnh 1 kênh nhưng lưu dạng 3 chiều (cao, rộng, 1)
            if so_kenh == 1:
                # Bỏ chiều kênh thừa để thành ảnh xám 2 chiều
                return anh[:, :, 0]

        # Các dạng ảnh khác không hỗ trợ thì coi như không chuyển được
        cau_hinh_logger().warning(
            "Không chuyển được ảnh sang xám: số chiều/kênh không hỗ trợ (%s chiều)", anh.ndim
        )
        # Trả None để nơi gọi xử lý an toàn
        return None

    except Exception as loi:
        # Lỗi bất ngờ (ví dụ dữ liệu ảnh dị dạng) thì ghi log và trả None
        cau_hinh_logger().warning("Lỗi khi chuyển ảnh sang xám: %s", type(loi).__name__)
        # Trả None để không làm sập chương trình
        return None


# G4.01: đo độ nét (độ mờ) của ảnh bằng phương sai Laplacian
def do_mo(anh):
    """Trả về phương sai Laplacian (số đo độ nét; càng nhỏ càng mờ) hoặc None."""
    # Bọc trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Chuyển ảnh sang xám trước khi tính Laplace (ảnh xám giữ nguyên)
        anh_xam = sang_xam(anh)

        # Không có ảnh xám thì không đo được độ nét
        if anh_xam is None:
            # Trả None để nơi gọi biết là không đo được
            return None

        # Tính đạo hàm bậc 2 (Laplacian) trên ảnh xám, kết quả kiểu số thực 64-bit
        laplacian = cv2.Laplacian(anh_xam, cv2.CV_64F)

        # Phương sai của Laplacian càng lớn thì ảnh nhiều cạnh sắc nét, càng nhỏ càng mờ
        do_net = float(laplacian.var())

        # Nếu kết quả là số đặc biệt (NaN/inf) thì coi như không đo được
        if not np.isfinite(do_net):
            # Trả None thay vì đưa số lỗi vào kiểm tra ngưỡng
            return None

        # Trả về số đo độ nét dạng float
        return do_net

    except Exception as loi:
        # Lỗi bất ngờ thì ghi log (chỉ loại lỗi) và trả None
        cau_hinh_logger().warning("Lỗi khi đo độ mờ ảnh: %s", type(loi).__name__)
        # Trả None để không làm sập chương trình
        return None


# G4.01: đánh giá ảnh, trả danh sách mã cảnh báo theo đặc tả
def danh_gia_anh(anh):
    """Trả danh sách cảnh báo chất lượng ảnh (rỗng nếu ảnh ổn hoặc không đánh giá được).

    Mã cảnh báo theo docs/CLASSIFICATION_RULES.md: 'mo', 'qua_toi', 'qua_sang', 'qua_nho'.
    Ngưỡng lấy từ CAU_HINH trong config.py.
    """
    # Danh sách cảnh báo sẽ trả về (mặc định rỗng = ảnh ổn)
    canh_bao = []

    # Bọc toàn bộ trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Chuyển ảnh sang xám (ảnh None/không hợp lệ sẽ trả None)
        anh_xam = sang_xam(anh)

        # Ảnh None hoặc không hợp lệ thì trả danh sách rỗng theo đúng chốt
        if anh_xam is None:
            # Trả danh sách rỗng, không báo cảnh báo giả
            return []

        # Lấy các ngưỡng đã cấu hình trong config.CAU_HINH
        nguong_mo = CAU_HINH["nguong_do_mo"]
        nguong_toi = CAU_HINH["nguong_do_sang_toi"]
        nguong_sang = CAU_HINH["nguong_do_sang_sang"]
        nguong_nho = CAU_HINH["canh_nho_toi_thieu"]

        # Đo độ nét bằng phương sai Laplacian trên ảnh xám
        do_net = do_mo(anh_xam)

        # Tính độ sáng trung bình của ảnh xám (từ 0 đến 255)
        do_sang = float(anh_xam.mean())

        # Lấy chiều cao và chiều rộng của ảnh
        cao, rong = anh_xam.shape[:2]

        # Quy tắc 1: độ nét dưới ngưỡng thì cảnh báo ảnh mờ
        if do_net is not None and do_net < nguong_mo:
            # Thêm mã cảnh báo 'mo'
            canh_bao.append("mo")

        # Quy tắc 2: độ sáng trung bình dưới ngưỡng tối thì cảnh báo quá tối
        if do_sang < nguong_toi:
            # Thêm mã cảnh báo 'qua_toi'
            canh_bao.append("qua_toi")

        # Quy tắc 3: độ sáng trung bình trên ngưỡng sáng thì cảnh báo quá sáng
        if do_sang > nguong_sang:
            # Thêm mã cảnh báo 'qua_sang'
            canh_bao.append("qua_sang")

        # Quy tắc 4: cạnh dài ảnh nhỏ hơn ngưỡng thì cảnh báo quá nhỏ
        if max(cao, rong) < nguong_nho:
            # Thêm mã cảnh báo 'qua_nho'
            canh_bao.append("qua_nho")

        # Trả danh sách cảnh báo (có thể rỗng nếu ảnh ổn)
        return canh_bao

    except Exception as loi:
        # Lỗi bất ngờ thì ghi log (chỉ loại lỗi) và trả danh sách rỗng
        cau_hinh_logger().warning("Lỗi khi đánh giá ảnh: %s", type(loi).__name__)
        # Trả danh sách rỗng để không làm sập chương trình
        return []


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Thư mục gốc dự án và thư mục chứa ảnh mẫu
    goc = Path(__file__).resolve().parent.parent
    thu_muc_mau = goc / "data" / "samples"

    # 1. Thử sang_xam với ảnh màu, ảnh đã xám và ảnh None
    print("Kiểm tra sang_xam:")
    # Đọc thử một ảnh màu BGR
    anh_mau = doc_anh(thu_muc_mau / "co_qr" / "co_qr_01.jpg")
    # Chuyển ảnh màu sang xám
    anh_xam = sang_xam(anh_mau)
    # In kích thước ảnh trước và sau khi chuyển
    if anh_mau is not None and anh_xam is not None:
        print(f"  - Ảnh màu BGR {anh_mau.shape} -> xám {anh_xam.shape} (mong đợi 2 chiều)")
    # Chuyển lại ảnh đã xám: phải giữ nguyên (vẫn 2 chiều)
    anh_xam_lan_2 = sang_xam(anh_xam)
    if anh_xam_lan_2 is not None:
        print(f"  - Ảnh đã xám giữ nguyên, kích thước = {anh_xam_lan_2.shape}")
    # Thử ảnh None: phải trả None, không sập
    print(f"  - Ảnh None -> {sang_xam(None)} (mong đợi None)")

    # 2. Thử do_mo và danh_gia_anh trên vài ảnh mẫu đại diện
    print()
    print("Kiểm tra do_mo và danh_gia_anh trên vài ảnh mẫu:")
    # Danh sách (đường dẫn tương đối trong data/samples, mô tả ngắn)
    cac_anh_dai_dien = [
        ("ro_net/ro_net_01.jpg", "ảnh rõ"),
        ("mo/mo_01.jpg", "mờ nhẹ"),
        ("mo/mo_03.jpg", "mờ nặng"),
        ("toi/toi_01.jpg", "bị làm tối"),
        ("choi/choi_01.jpg", "bị chói sáng"),
        ("loi/anh_qua_nho.jpg", "ảnh nhỏ 400x265"),
    ]
    # Duyệt từng ảnh đại diện
    for duong_dan_tuong_doi, mo_ta in cac_anh_dai_dien:
        # Đọc ảnh an toàn
        anh = doc_anh(thu_muc_mau / duong_dan_tuong_doi)
        # Đo độ nét bằng phương sai Laplacian
        do_net = do_mo(anh)
        # Đánh giá ảnh để lấy danh sách cảnh báo
        canh_bao = danh_gia_anh(anh)
        # Tính độ sáng trung bình trên ảnh xám để in kèm
        anh_xam_dai_dien = sang_xam(anh)
        do_sang = float(anh_xam_dai_dien.mean()) if anh_xam_dai_dien is not None else None
        # In kết quả gọn trên một dòng
        print(
            f"  - {duong_dan_tuong_doi} ({mo_ta}): "
            f"độ nét={do_net:.2f}, độ sáng={do_sang:.2f}, cảnh báo={canh_bao}"
        )
    # Thử ảnh None: do_mo trả None, danh_gia_anh trả []
    print(f"  - Ảnh None: do_mo={do_mo(None)}, danh_gia_anh={danh_gia_anh(None)}")

    # 3. Bảng số đo theo từng nhóm ảnh mẫu để kiểm tra ngưỡng trong config.py
    print()
    print("Ngưỡng hiện tại trong config.py (CAU_HINH):")
    # In các ngưỡng liên quan để tiện đối chiếu với bảng bên dưới
    print(
        f"  nguong_do_mo={CAU_HINH['nguong_do_mo']}, "
        f"nguong_do_sang_toi={CAU_HINH['nguong_do_sang_toi']}, "
        f"nguong_do_sang_sang={CAU_HINH['nguong_do_sang_sang']}, "
        f"canh_nho_toi_thieu={CAU_HINH['canh_nho_toi_thieu']}"
    )
    print()
    print("Bảng số đo theo nhóm ảnh mẫu:")
    # Thứ tự nhóm giống thứ tự trong data/samples/labels.csv
    thu_tu_nhom = ["ro_net", "mo", "nghieng", "choi", "co_qr", "khong_qr", "thieu_goc", "toi"]
    # In dòng tiêu đề bảng
    print(f"{'Nhóm':<12} {'Số ảnh':>6} {'Nét min':>10} {'Nét max':>10} {'Sáng min':>10} {'Sáng max':>10}")
    # Duyệt từng nhóm ảnh mẫu
    for ten_nhom in thu_tu_nhom:
        # Thư mục của nhóm ảnh
        thu_muc_nhom = thu_muc_mau / ten_nhom
        # Bỏ qua nếu thư mục không tồn tại
        if not thu_muc_nhom.is_dir():
            continue

        # Danh sách độ nét và độ sáng của các ảnh đọc được trong nhóm
        cac_do_net = []
        cac_do_sang = []

        # Lấy các file ảnh jpg/jpeg/png trong nhóm, sắp xếp theo tên
        for duong_dan in sorted(thu_muc_nhom.iterdir()):
            # Chỉ xử lý file ảnh hợp lệ
            if not duong_dan.is_file() or duong_dan.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            # Đọc ảnh an toàn
            anh = doc_anh(duong_dan)
            # Bỏ qua ảnh không đọc được
            if anh is None:
                continue
            # Đo độ nét
            do_net = do_mo(anh)
            # Đổi sang xám để tính độ sáng trung bình
            anh_xam_nhom = sang_xam(anh)
            # Chỉ thêm số đo hợp lệ vào danh sách
            if do_net is not None and anh_xam_nhom is not None:
                cac_do_net.append(do_net)
                cac_do_sang.append(float(anh_xam_nhom.mean()))

        # In dòng số liệu của nhóm nếu có ảnh đọc được
        if cac_do_net:
            print(
                f"{ten_nhom:<12} {len(cac_do_net):>6} "
                f"{min(cac_do_net):>10.2f} {max(cac_do_net):>10.2f} "
                f"{min(cac_do_sang):>10.2f} {max(cac_do_sang):>10.2f}"
            )
        else:
            # Nhóm không có ảnh đọc được thì ghi rõ
            print(f"{ten_nhom:<12} {0:>6} {'-':>10} {'-':>10} {'-':>10} {'-':>10}")
