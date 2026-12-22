# -*- coding: utf-8 -*-
"""Đánh giá chất lượng ảnh, chuyển thang xám, resize và tăng tương phản (G4.01–G4.04).

- do_mo(anh): đo độ nét bằng phương sai Laplacian (càng nhỏ càng mờ).
- danh_gia_anh(anh): trả danh sách cảnh báo 'mo', 'qua_toi', 'qua_sang', 'qua_nho'.
- sang_xam(anh): chuyển ảnh sang thang xám an toàn (ảnh đã xám thì giữ nguyên).
- doi_kich_thuoc(anh, canh_dai=None): đưa cạnh dài về canh_dai, giữ nguyên tỉ lệ.
- tang_tuong_phan(anh, gioi_han_cat=None, luoi=None): tăng tương phản cục bộ bằng CLAHE.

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


# G4.03: đưa cạnh dài của ảnh về kích thước chuẩn, giữ nguyên tỉ lệ khung hình
def doi_kich_thuoc(anh, canh_dai=None):
    """Đưa cạnh dài ảnh về đúng canh_dai (giữ tỉ lệ); trả ảnh mới hoặc None.

    - canh_dai=None thì lấy CAU_HINH["canh_dai_chuan"] trong config.py.
    - Ảnh nhỏ hơn thì phóng to, lớn hơn thì thu nhỏ, không làm méo ảnh.
    - Không sửa ảnh truyền vào: luôn trả về mảng mới (hoặc None nếu lỗi).
    """
    # Bọc trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Ảnh None / không phải mảng numpy / mảng rỗng thì không xử lý được
        if anh is None or not isinstance(anh, np.ndarray) or anh.size == 0:
            # Ghi log cảnh báo ngắn gọn (không có dữ liệu ảnh/CCCD)
            cau_hinh_logger().warning("Không đổi được kích thước ảnh: ảnh đầu vào không hợp lệ")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # Ảnh phải có ít nhất 2 chiều (cao, rộng) mới lấy được kích thước
        if anh.ndim < 2:
            # Ghi log khi ảnh chỉ có 1 chiều
            cau_hinh_logger().warning("Không đổi được kích thước ảnh: ảnh không có 2 chiều")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # Không truyền canh_dai thì lấy giá trị chuẩn trong config
        if canh_dai is None:
            # Đọc cạnh dài chuẩn (ví dụ 1600 điểm ảnh)
            canh_dai = CAU_HINH["canh_dai_chuan"]

        # canh_dai phải là số nguyên dương (loại bool vì bool cũng là int trong Python)
        if (
            isinstance(canh_dai, bool)
            or not isinstance(canh_dai, (int, np.integer))
            or int(canh_dai) <= 0
        ):
            # Ghi log khi tham số sai
            cau_hinh_logger().warning("Không đổi được kích thước ảnh: canh_dai không hợp lệ")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # Đổi sang int chuẩn để tính toán
        canh_dai = int(canh_dai)

        # Lấy chiều cao và chiều rộng hiện tại của ảnh
        cao, rong = anh.shape[:2]

        # Cạnh dài hiện tại là cạnh lớn hơn trong hai cạnh
        canh_dai_hien_tai = max(cao, rong)

        # Ảnh đã đúng kích thước thì trả bản sao (vẫn là ảnh mới, không sửa ảnh gốc)
        if canh_dai_hien_tai == canh_dai:
            # .copy() tạo mảng mới để nơi gọi sửa thoải mái mà không ảnh hưởng ảnh gốc
            return anh.copy()

        # Tính tỉ lệ phóng to/thu nhỏ dựa trên cạnh dài
        ti_le = canh_dai / canh_dai_hien_tai

        # Ảnh nằm ngang (rộng >= cao): cạnh dài là chiều rộng
        if rong >= cao:
            # Ép chiều rộng đúng bằng canh_dai để không lệch do làm tròn
            rong_moi = canh_dai
            # Chiều cao tính theo tỉ lệ, tối thiểu 1 điểm ảnh
            cao_moi = max(1, int(round(cao * ti_le)))
        # Ảnh nằm dọc (cao > rộng): cạnh dài là chiều cao
        else:
            # Ép chiều cao đúng bằng canh_dai để không lệch do làm tròn
            cao_moi = canh_dai
            # Chiều rộng tính theo tỉ lệ, tối thiểu 1 điểm ảnh
            rong_moi = max(1, int(round(rong * ti_le)))

        # Thu nhỏ thì dùng INTER_AREA (giữ chi tiết, ít răng cưa)
        # Phóng to thì dùng INTER_CUBIC (mượt hơn INTER_LINEAR)
        kieu_noi_suy = cv2.INTER_AREA if ti_le < 1 else cv2.INTER_CUBIC

        # Resize trả về mảng mới, ảnh gốc không bị thay đổi
        return cv2.resize(anh, (rong_moi, cao_moi), interpolation=kieu_noi_suy)

    except Exception as loi:
        # Lỗi bất ngờ thì ghi log (chỉ loại lỗi) và trả None
        cau_hinh_logger().warning("Lỗi khi đổi kích thước ảnh: %s", type(loi).__name__)
        # Trả None để không làm sập chương trình
        return None


# G4.04: tăng tương phản cục bộ bằng CLAHE trên ảnh xám
def tang_tuong_phan(anh, gioi_han_cat=None, luoi=None):
    """Tăng tương phản bằng CLAHE, trả ảnh xám hoặc None.

    Hai tham số của CLAHE (giải thích đơn giản):
    - gioi_han_cat (clipLimit): mức kéo tương phản tối đa cho mỗi ô.
      Số lớn -> tương phản mạnh, chữ đậm hơn nhưng dễ nổi hạt/nhiễu.
      Số nhỏ -> nhẹ nhàng, an toàn. Gợi ý thử: 1.5 (nhẹ), 2.0 (vừa), 3.0 (mạnh).
    - luoi (tileGridSize): chia ảnh thành lưới (số cột, số dòng) để cân bằng sáng
      theo từng vùng nhỏ. Lưới mịn hơn (4,4) -> theo chi tiết tốt hơn nhưng dễ
      không đều; lưới thô hơn (16,16) -> mượt hơn. Gợi ý thử: (8,8) là mặc định.

    Không truyền tham số thì lấy CAU_HINH["clahe_gioi_han_cat"] và
    CAU_HINH["clahe_luoi"] trong config.py.
    """
    # Bọc trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Không truyền gioi_han_cat thì lấy giá trị trong config
        if gioi_han_cat is None:
            # Đọc mức kéo tương phản mặc định (ví dụ 2.0)
            gioi_han_cat = CAU_HINH["clahe_gioi_han_cat"]

        # Không truyền luoi thì lấy giá trị trong config
        if luoi is None:
            # Đọc kích thước lưới mặc định (ví dụ (8, 8))
            luoi = CAU_HINH["clahe_luoi"]

        # gioi_han_cat phải là số dương (loại bool vì bool cũng là số trong Python)
        if (
            isinstance(gioi_han_cat, bool)
            or not isinstance(gioi_han_cat, (int, float, np.integer, np.floating))
            or float(gioi_han_cat) <= 0
        ):
            # Ghi log khi tham số sai
            cau_hinh_logger().warning("Không tăng được tương phản: gioi_han_cat không hợp lệ")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # Chuyển lưới về tuple 2 số nguyên dương (bắt lỗi nếu không đổi được)
        try:
            # Mỗi phần tử phải đổi được sang int (ví dụ "8" -> 8)
            luoi = tuple(int(gia_tri) for gia_tri in luoi)
        except (TypeError, ValueError):
            # Ghi log khi lưới sai kiểu
            cau_hinh_logger().warning("Không tăng được tương phản: luoi không hợp lệ")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # Lưới phải có đúng 2 phần tử (số cột, số dòng) và đều dương
        if len(luoi) != 2 or any(gia_tri <= 0 for gia_tri in luoi):
            # Ghi log khi lưới sai kích thước
            cau_hinh_logger().warning("Không tăng được tương phản: luoi phải là 2 số dương")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # CLAHE chỉ chạy trên ảnh xám nên đổi ảnh sang xám trước (ảnh xám giữ nguyên)
        anh_xam = sang_xam(anh)

        # Không có ảnh xám thì không tăng được tương phản
        if anh_xam is None:
            # Trả None để nơi gọi biết là không xử lý được
            return None

        # Tạo bộ tăng tương phản CLAHE với 2 tham số đã kiểm tra
        clahe = cv2.createCLAHE(clipLimit=float(gioi_han_cat), tileGridSize=luoi)

        # Áp dụng CLAHE, trả về ảnh xám mới (không sửa ảnh truyền vào)
        return clahe.apply(anh_xam)

    except Exception as loi:
        # Lỗi bất ngờ thì ghi log (chỉ loại lỗi) và trả None
        cau_hinh_logger().warning("Lỗi khi tăng tương phản ảnh: %s", type(loi).__name__)
        # Trả None để không làm sập chương trình
        return None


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

    # 3. Thử doi_kich_thuoc: cạnh dài về đúng chuẩn, giữ tỉ lệ, không sửa ảnh gốc
    print()
    print("Kiểm tra doi_kich_thuoc (canh_dai chuẩn lấy từ config):")
    # Vài ảnh đại diện: ảnh thường, ảnh nghiêng to hơn, ảnh nhỏ
    cac_anh_resize = [
        "ro_net/ro_net_01.jpg",
        "nghieng/nghieng_01.jpg",
        "loi/anh_qua_nho.jpg",
    ]
    # Duyệt từng ảnh để so kích thước trước và sau
    for duong_dan_tuong_doi in cac_anh_resize:
        # Đọc ảnh an toàn
        anh = doc_anh(thu_muc_mau / duong_dan_tuong_doi)
        # Bỏ qua ảnh không đọc được
        if anh is None:
            # In lý do ngắn gọn
            print(f"  - {duong_dan_tuong_doi}: không đọc được ảnh")
            # Sang ảnh tiếp theo
            continue
        # Ghi lại kích thước gốc để kiểm tra ảnh gốc không bị sửa
        kich_thuoc_goc = anh.shape[:2]
        # Đổi kích thước với cạnh dài chuẩn trong config
        anh_moi = doi_kich_thuoc(anh)
        # Đổi thêm một lần với cạnh dài 600 để thấy cả phóng to lẫn thu nhỏ
        anh_600 = doi_kich_thuoc(anh, 600)
        # In kích thước trước/sau và xác nhận ảnh gốc giữ nguyên
        if anh_moi is not None and anh_600 is not None:
            print(
                f"  - {duong_dan_tuong_doi}: {kich_thuoc_goc} -> {anh_moi.shape[:2]} (chuẩn), "
                f"{anh_600.shape[:2]} (canh_dai=600); ảnh gốc vẫn {anh.shape[:2]}"
            )
    # Đọc một ảnh chắc chắn có để thử các tham số sai
    anh_thu = doc_anh(thu_muc_mau / "ro_net" / "ro_net_01.jpg")
    # Thử ảnh None và canh_dai sai: phải trả None, không sập
    print(f"  - Ảnh None -> {doi_kich_thuoc(None)} (mong đợi None)")
    print(f"  - canh_dai=0 -> {doi_kich_thuoc(anh_thu, 0)} (mong đợi None)")

    # 4. Thử tang_tuong_phan và lưu ảnh trước/sau để xem bằng mắt
    print()
    print("Kiểm tra tang_tuong_phan và lưu ảnh trước/sau vào output/clahe/:")
    # Thư mục lưu ảnh minh họa (đã nằm trong .gitignore, không commit)
    thu_muc_luu = goc / "output" / "clahe"
    # Tạo thư mục nếu chưa có
    thu_muc_luu.mkdir(parents=True, exist_ok=True)
    # Ba ảnh đại diện: tối, chói, mờ
    cac_anh_clahe = [
        ("toi/toi_01.jpg", "ảnh tối"),
        ("choi/choi_01.jpg", "ảnh chói"),
        ("mo/mo_01.jpg", "ảnh mờ"),
    ]
    # Duyệt từng ảnh để so độ lệch chuẩn trước/sau CLAHE
    for duong_dan_tuong_doi, mo_ta in cac_anh_clahe:
        # Đọc ảnh an toàn
        anh = doc_anh(thu_muc_mau / duong_dan_tuong_doi)
        # Bỏ qua ảnh không đọc được
        if anh is None:
            # In lý do ngắn gọn
            print(f"  - {duong_dan_tuong_doi}: không đọc được ảnh")
            # Sang ảnh tiếp theo
            continue
        # Ảnh xám trước khi tăng tương phản
        anh_truoc = sang_xam(anh)
        # Ảnh xám sau khi tăng tương phản
        anh_sau = tang_tuong_phan(anh)
        # Bỏ qua nếu một trong hai bước lỗi
        if anh_truoc is None or anh_sau is None:
            # In lý do ngắn gọn
            print(f"  - {duong_dan_tuong_doi}: không xử lý được")
            # Sang ảnh tiếp theo
            continue
        # Tên file lưu lấy theo tên ảnh gốc (ví dụ toi_01_truoc.png)
        ten_goc = Path(duong_dan_tuong_doi).stem
        # Lưu ảnh trước bằng imencode + write_bytes (an toàn với đường dẫn có dấu)
        ok_truoc, bo_nho_truoc = cv2.imencode(".png", anh_truoc)
        # Chỉ ghi file khi mã hóa thành công
        if ok_truoc:
            # Ghi ảnh trước xuống đĩa
            (thu_muc_luu / f"{ten_goc}_truoc.png").write_bytes(bo_nho_truoc.tobytes())
        # Lưu ảnh sau bằng cùng cách
        ok_sau, bo_nho_sau = cv2.imencode(".png", anh_sau)
        # Chỉ ghi file khi mã hóa thành công
        if ok_sau:
            # Ghi ảnh sau xuống đĩa
            (thu_muc_luu / f"{ten_goc}_sau.png").write_bytes(bo_nho_sau.tobytes())
        # In độ lệch chuẩn độ sáng trước/sau (càng lớn càng tương phản)
        print(
            f"  - {duong_dan_tuong_doi} ({mo_ta}): "
            f"std trước={float(anh_truoc.std()):.2f} -> sau={float(anh_sau.std()):.2f}; "
            f"lưu {ten_goc}_truoc.png, {ten_goc}_sau.png"
        )
    # In nơi lưu ảnh để mở xem bằng mắt
    print(f"  - Đã lưu ảnh minh họa trong: {thu_muc_luu}")
    # Thử ảnh None và tham số sai: phải trả None, không sập
    print(f"  - Ảnh None -> {tang_tuong_phan(None)} (mong đợi None)")
    print(f"  - luoi=(0, 8) -> {tang_tuong_phan(anh_thu, luoi=(0, 8))} (mong đợi None)")

    # 5. Bảng số đo theo từng nhóm ảnh mẫu để kiểm tra ngưỡng trong config.py
    print()
    print("Ngưỡng hiện tại trong config.py (CAU_HINH):")
    # In các ngưỡng liên quan để tiện đối chiếu với bảng bên dưới
    print(
        f"  nguong_do_mo={CAU_HINH['nguong_do_mo']}, "
        f"nguong_do_sang_toi={CAU_HINH['nguong_do_sang_toi']}, "
        f"nguong_do_sang_sang={CAU_HINH['nguong_do_sang_sang']}, "
        f"canh_nho_toi_thieu={CAU_HINH['canh_nho_toi_thieu']}"
    )
    # In thêm các giá trị chuẩn hóa ảnh (G4.03 - G4.04) để tiện đối chiếu
    print(
        f"  canh_dai_chuan={CAU_HINH['canh_dai_chuan']}, "
        f"clahe_gioi_han_cat={CAU_HINH['clahe_gioi_han_cat']}, "
        f"clahe_luoi={CAU_HINH['clahe_luoi']}"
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
