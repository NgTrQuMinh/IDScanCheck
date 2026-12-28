# -*- coding: utf-8 -*-
"""Đánh giá chất lượng ảnh, chuyển thang xám, resize, tăng tương phản, tìm góc, nắn thẳng và gộp tiền xử lý (G4.01–G4.07).

- do_mo(anh): đo độ nét bằng phương sai Laplacian (càng nhỏ càng mờ).
- danh_gia_anh(anh, cau_hinh=None): trả danh sách cảnh báo 'mo', 'qua_toi', 'qua_sang', 'qua_nho'.
- kiem_tra_anh_chup(anh, cau_hinh=None): hàm thuần kiểm tra ngay ảnh vừa chụp (G13.02),
  trả độ nét, ngưỡng mờ lấy từ cấu hình, cờ ảnh rõ và danh sách cảnh báo.
- sang_xam(anh): chuyển ảnh sang thang xám an toàn (ảnh đã xám thì giữ nguyên).
- doi_kich_thuoc(anh, canh_dai=None): đưa cạnh dài về canh_dai, giữ nguyên tỉ lệ.
- tang_tuong_phan(anh, gioi_han_cat=None, luoi=None): tăng tương phản cục bộ bằng CLAHE.
- tim_4_goc(anh): tìm 4 góc thẻ CCCD (trên-trái, trên-phải, dưới-phải, dưới-trái) hoặc None.
- ve_4_goc(anh, cac_goc): vẽ 4 góc lên bản sao ảnh để kiểm tra bằng mắt.
- nan_thang(anh, cac_goc): nắn thẳng thẻ về khung chữ nhật chuẩn (1000x630).
- preprocess(anh, ...): gộp các bước tiền xử lý (đánh giá, nắn thẳng, xám, resize, CLAHE),
  mỗi bước bật tắt được bằng tham số, trả (anh_da_xu_ly, danh_sach_canh_bao).
  LƯU Ý QUAN TRỌNG: kết quả của preprocess chỉ dùng cho bước OCR; đọc QR phải dùng ẢNH GỐC,
  không dùng ảnh đã xử lý, vì nắn thẳng và CLAHE có thể làm mã QR khó đọc hơn.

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


# G13.02: lấy cấu hình ngưỡng kiểm tra ảnh; thiếu khóa nào thì dùng mặc định CAU_HINH
def _lay_cau_hinh_kiem_tra(cau_hinh=None):
    """Trả từ điển cấu hình đủ ngưỡng để đánh giá chất lượng ảnh."""
    # Không truyền hoặc sai kiểu thì dùng thẳng cấu hình chuẩn trong config.py
    if not isinstance(cau_hinh, dict):
        # Trả về chính CAU_HINH (chỉ đọc, không sửa)
        return CAU_HINH
    # Tạo bản sao có đủ ngưỡng mặc định trước khi ghi đè
    cau_hinh_dung = dict(CAU_HINH)
    # Duyệt từng khóa truyền vào, bỏ qua giá trị None để giữ mặc định
    for khoa, gia_tri in cau_hinh.items():
        # Chỉ ghi đè khi có giá trị thực sự
        if gia_tri is not None:
            # Ghi giá trị tùy chỉnh vào bản sao cấu hình
            cau_hinh_dung[khoa] = gia_tri
    # Trả cấu hình đã gộp
    return cau_hinh_dung


# G4.01: đánh giá ảnh, trả danh sách mã cảnh báo theo đặc tả
def danh_gia_anh(anh, cau_hinh=None):
    """Trả danh sách cảnh báo chất lượng ảnh (rỗng nếu ảnh ổn hoặc không đánh giá được).

    Mã cảnh báo theo docs/CLASSIFICATION_RULES.md: 'mo', 'qua_toi', 'qua_sang', 'qua_nho'.
    Ngưỡng lấy từ cau_hinh nếu truyền vào, không truyền thì lấy CAU_HINH trong config.py.
    """
    # Danh sách cảnh báo sẽ trả về (mặc định rỗng = ảnh ổn)
    canh_bao = []

    # Bọc toàn bộ trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Chuẩn bị cấu hình ngưỡng đầy đủ (mặc định lấy từ CAU_HINH)
        cau_hinh_dung = _lay_cau_hinh_kiem_tra(cau_hinh)

        # Chuyển ảnh sang xám (ảnh None/không hợp lệ sẽ trả None)
        anh_xam = sang_xam(anh)

        # Ảnh None hoặc không hợp lệ thì trả danh sách rỗng theo đúng chốt
        if anh_xam is None:
            # Trả danh sách rỗng, không báo cảnh báo giả
            return []

        # Lấy các ngưỡng đã cấu hình (mặc định trong config.py)
        nguong_mo = cau_hinh_dung["nguong_do_mo"]
        nguong_toi = cau_hinh_dung["nguong_do_sang_toi"]
        nguong_sang = cau_hinh_dung["nguong_do_sang_sang"]
        nguong_nho = cau_hinh_dung["canh_nho_toi_thieu"]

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


# G13.02: kiểm tra ngay ảnh vừa chụp, hàm thuần không ghi đĩa để test và giao diện dùng chung
def kiem_tra_anh_chup(anh, cau_hinh=None):
    """Trả từ điển kết quả kiểm tra ảnh chụp ngay sau khi chụp.

    Gồm các khóa:
    - 'ro': True nếu đo được độ nét và độ nét >= ngưỡng mờ.
    - 'do_net': phương sai Laplacian (số càng lớn càng rõ) hoặc None.
    - 'nguong_do_mo': ngưỡng độ rõ lấy từ cau_hinh hoặc CAU_HINH (không hard-code).
    - 'canh_bao': danh sách mã 'mo', 'qua_toi', 'qua_sang', 'qua_nho'.
    """
    # Chuẩn bị cấu hình ngưỡng (mặc định lấy từ CAU_HINH trong config.py)
    cau_hinh_dung = _lay_cau_hinh_kiem_tra(cau_hinh)
    # Đọc ngưỡng độ rõ từ cấu hình thay vì dùng số cố định
    nguong_do_mo = float(cau_hinh_dung["nguong_do_mo"])
    # Đo độ nét thực tế của ảnh (None nếu ảnh không hợp lệ)
    do_net = do_mo(anh)
    # Lấy đầy đủ cảnh báo chất lượng theo cùng cấu hình
    canh_bao = danh_gia_anh(anh, cau_hinh=cau_hinh_dung)
    # Ảnh được coi là rõ khi đo được độ nét và không thấp hơn ngưỡng mờ
    ro = do_net is not None and do_net >= nguong_do_mo
    # Trả kết quả gọn để nơi gọi quyết định lưu hay chặn
    return {
        "ro": bool(ro),
        "do_net": do_net,
        "nguong_do_mo": nguong_do_mo,
        "canh_bao": canh_bao,
    }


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


# Hàm phụ trợ: sắp xếp 4 điểm theo thứ tự trên-trái, trên-phải, dưới-phải, dưới-trái
def _sap_xep_4_diem(cac_diem):
    """Sắp xếp 4 điểm (x, y) theo thứ tự: trên-trái, trên-phải, dưới-phải, dưới-trái."""
    # Đổi đầu vào thành mảng số thực 4 điểm, mỗi điểm 2 tọa độ (x, y)
    diem = np.array(cac_diem, dtype=np.float32).reshape(4, 2)

    # Tổng x + y: điểm càng gần góc trên-trái thì tổng càng nhỏ
    tong = diem.sum(axis=1)

    # Hiệu y - x: điểm càng gần góc trên-phải thì hiệu càng nhỏ (x lớn, y nhỏ)
    hieu = diem[:, 1] - diem[:, 0]

    # Lấy 4 điểm theo 4 hướng
    trai_tren = diem[np.argmin(tong)]   # tổng nhỏ nhất
    phai_tren = diem[np.argmin(hieu)]   # y - x nhỏ nhất
    phai_duoi = diem[np.argmax(tong)]   # tổng lớn nhất
    trai_duoi = diem[np.argmax(hieu)]   # y - x lớn nhất

    # Trả mảng 4 dòng (mỗi dòng là 1 điểm) đúng thứ tự
    return np.array([trai_tren, phai_tren, phai_duoi, trai_duoi], dtype=np.float32)


# Hàm phụ trợ: tính chiều rộng thực, chiều cao thực của khung từ 4 góc
def _kich_thuoc_khung(cac_diem):
    """Trả về (chiều rộng thực, chiều cao thực) của khung dựa trên độ dài 4 cạnh."""
    # Sắp xếp 4 điểm cho đúng thứ tự trước khi tính
    diem = _sap_xep_4_diem(cac_diem)

    # Độ dài 4 cạnh của khung (dùng khoảng cách thẳng giữa 2 điểm)
    canh_tren = float(np.linalg.norm(diem[1] - diem[0]))
    canh_phai = float(np.linalg.norm(diem[2] - diem[1]))
    canh_duoi = float(np.linalg.norm(diem[3] - diem[2]))
    canh_trai = float(np.linalg.norm(diem[0] - diem[3]))

    # Chiều rộng thực = trung bình 2 cạnh ngang (trên + dưới)
    rong_thuc = (canh_tren + canh_duoi) / 2.0
    # Chiều cao thực = trung bình 2 cạnh dọc (phải + trái)
    cao_thuc = (canh_phai + canh_trai) / 2.0

    # Trả về cặp (rộng, cao)
    return rong_thuc, cao_thuc


# Hàm phụ trợ: tính tỉ lệ cạnh dài / cạnh ngắn của khung
def _ti_le_khung(cac_diem):
    """Trả về tỉ lệ cạnh dài / cạnh ngắn của khung; không tính được thì trả None."""
    # Lấy chiều rộng thực và chiều cao thực của khung
    rong_thuc, cao_thuc = _kich_thuoc_khung(cac_diem)

    # Cạnh ngắn là cạnh nhỏ hơn trong hai cạnh
    canh_ngan = min(rong_thuc, cao_thuc)

    # Nếu cạnh ngắn <= 0 thì không chia được
    if canh_ngan <= 0:
        # Trả None để nơi gọi bỏ qua khung này
        return None

    # Tỉ lệ = cạnh dài chia cạnh ngắn (thẻ CCCD chuẩn khoảng 1.585)
    return max(rong_thuc, cao_thuc) / canh_ngan


# G4.05: tìm 4 góc của thẻ CCCD lớn nhất trong ảnh
def tim_4_goc(anh):
    """Tìm 4 góc thẻ CCCD trong ảnh; trả mảng (4, 2) theo thứ tự trên-trái,
    trên-phải, dưới-phải, dưới-trái hoặc None nếu không tìm thấy.

    Cách làm: chuyển xám -> làm mờ nhẹ -> Canny dò cạnh -> findContours lấy
    đường bao -> approxPolyDP xấp xỉ thành đa giác -> nhận khung 4 đỉnh lồi,
    đủ diện tích và có tỉ lệ cạnh dài/cạnh ngắn giống thẻ.
    """
    # Bọc trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Ảnh None / không phải mảng numpy / rỗng / không đủ 2 chiều thì không xử lý được
        if anh is None or not isinstance(anh, np.ndarray) or anh.size == 0 or anh.ndim < 2:
            # Ghi log cảnh báo ngắn gọn (không có dữ liệu ảnh/CCCD)
            cau_hinh_logger().warning("Không tìm được 4 góc: ảnh đầu vào không hợp lệ")
            # Trả None để nơi gọi giữ nguyên ảnh gốc đi tiếp
            return None

        # Đổi ảnh sang xám (ảnh xám thì giữ nguyên)
        anh_xam = sang_xam(anh)

        # Không có ảnh xám thì không dò được cạnh
        if anh_xam is None:
            # Trả None để không làm sập chương trình
            return None

        # Làm mờ nhẹ để giảm nhiễu trước khi dò cạnh
        anh_mo = cv2.GaussianBlur(anh_xam, (5, 5), 0)

        # Đọc 2 ngưỡng Canny từ config.py
        nguong_thap = CAU_HINH["canny_nguong_thap"]
        nguong_cao = CAU_HINH["canny_nguong_cao"]

        # Dò các cạnh trong ảnh bằng Canny
        anh_bien = cv2.Canny(anh_mo, nguong_thap, nguong_cao)

        # Tìm các đường bao ngoài cùng (bỏ đường bao nằm bên trong)
        cac_duong_bao, _ = cv2.findContours(anh_bien, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # Không có đường bao nào thì không tìm thấy thẻ
        if not cac_duong_bao:
            # Trả None theo quy ước
            return None

        # Diện tích toàn ảnh (số điểm ảnh)
        dien_tich_anh = float(anh_xam.shape[0] * anh_xam.shape[1])

        # Ngưỡng diện tích tối thiểu để coi là thẻ (bỏ qua chữ, chi tiết nhỏ)
        dien_tich_toi_thieu = CAU_HINH["ti_le_dien_tich_the"] * dien_tich_anh

        # Đọc sai lệch xấp xỉ đa giác và khoảng tỉ lệ thẻ từ config.py
        sai_lech = CAU_HINH["sai_lech_da_giac"]
        ti_le_min = CAU_HINH["ti_le_the_toi_thieu"]
        ti_le_max = CAU_HINH["ti_le_the_toi_da"]

        # Sắp xếp các đường bao theo diện tích giảm dần (lớn nhất trước)
        cac_duong_bao = sorted(cac_duong_bao, key=cv2.contourArea, reverse=True)

        # Duyệt từng đường bao để tìm khung thẻ hợp lệ
        for duong_bao in cac_duong_bao:
            # Đường bao nhỏ hơn ngưỡng thì bỏ qua
            if cv2.contourArea(duong_bao) < dien_tich_toi_thieu:
                # Vì đã sắp xếp giảm dần nên các đường bao sau cũng nhỏ hơn -> dừng luôn
                break

            # Tính chu vi đường bao (True = đường bao khép kín)
            chu_vi = cv2.arcLength(duong_bao, True)

            # Chu vi phải dương mới xấp xỉ được
            if chu_vi <= 0:
                # Xét đường bao tiếp theo
                continue

            # Xấp xỉ đường bao thành đa giác ít đỉnh (epsilon = tỉ lệ x chu vi)
            da_giac = cv2.approxPolyDP(duong_bao, sai_lech * chu_vi, True)

            # Chỉ nhận đa giác có đúng 4 đỉnh và là tứ giác lồi
            if len(da_giac) != 4 or not cv2.isContourConvex(da_giac):
                # Không phải khung chữ nhật -> xét đường bao tiếp theo
                continue

            # Sắp xếp 4 đỉnh theo thứ tự trên-trái, trên-phải, dưới-phải, dưới-trái
            cac_goc = _sap_xep_4_diem(da_giac)

            # Tính tỉ lệ cạnh dài / cạnh ngắn của khung vừa tìm được
            ti_le = _ti_le_khung(cac_goc)

            # Chỉ nhận khung có tỉ lệ giống thẻ CCCD (tránh nhận nhầm bàn, tờ giấy...)
            if ti_le is None or ti_le < ti_le_min or ti_le > ti_le_max:
                # Khung không đạt -> bỏ và xét khung tiếp theo
                continue

            # Đạt mọi điều kiện -> trả về 4 góc
            return cac_goc

        # Duyệt hết các đường bao mà không có khung nào đạt -> trả None
        return None

    except Exception as loi:
        # Lỗi bất ngờ thì ghi log (chỉ loại lỗi) và trả None
        cau_hinh_logger().warning("Lỗi khi tìm 4 góc thẻ: %s", type(loi).__name__)
        # Trả None để không làm sập chương trình
        return None


# G4.05: vẽ 4 góc lên bản sao ảnh để kiểm tra bằng mắt
def ve_4_goc(anh, cac_goc):
    """Vẽ đường viền xanh, chấm đỏ 4 góc và số thứ tự 0-3 lên bản sao ảnh.

    Trả về ảnh mới (không sửa ảnh truyền vào) hoặc None nếu đầu vào không hợp lệ.
    """
    # Bọc trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Kiểm tra ảnh đầu vào hợp lệ
        if anh is None or not isinstance(anh, np.ndarray) or anh.size == 0 or anh.ndim < 2:
            # Ghi log cảnh báo ngắn gọn
            cau_hinh_logger().warning("Không vẽ được 4 góc: ảnh đầu vào không hợp lệ")
            # Trả None để nơi gọi biết là không vẽ được
            return None

        # Không có tọa độ góc thì không vẽ được
        if cac_goc is None:
            # Trả None để nơi gọi biết là không vẽ được
            return None

        # Sắp xếp 4 điểm cho đúng thứ tự (dùng lại hàm phụ trợ)
        diem = _sap_xep_4_diem(cac_goc)

        # Ảnh xám (2 chiều) thì đổi sang ảnh màu để vẽ chấm đỏ/đường xanh
        if anh.ndim == 2:
            # Đổi xám sang BGR trên một bản sao
            anh_ve = cv2.cvtColor(anh, cv2.COLOR_GRAY2BGR)
        # Ảnh 1 kênh dạng (cao, rộng, 1) cũng đổi sang ảnh màu
        elif anh.ndim == 3 and anh.shape[2] == 1:
            # Bỏ chiều kênh thừa rồi đổi sang BGR
            anh_ve = cv2.cvtColor(anh[:, :, 0], cv2.COLOR_GRAY2BGR)
        # Ảnh có kênh trong suốt (BGRA) thì bỏ kênh trong suốt
        elif anh.ndim == 3 and anh.shape[2] == 4:
            # Đổi BGRA sang BGR
            anh_ve = cv2.cvtColor(anh, cv2.COLOR_BGRA2BGR)
        # Ảnh màu BGR bình thường
        elif anh.ndim == 3 and anh.shape[2] == 3:
            # Sao chép ra mảng mới để không sửa ảnh gốc
            anh_ve = anh.copy()
        # Các dạng ảnh khác không hỗ trợ vẽ
        else:
            # Ghi log cảnh báo ngắn gọn
            cau_hinh_logger().warning("Không vẽ được 4 góc: dạng ảnh không hỗ trợ")
            # Trả None để nơi gọi xử lý an toàn
            return None

        # Tọa độ 4 góc dạng số nguyên để vẽ
        diem_nguyen = np.round(diem).astype(np.int32).reshape((-1, 1, 2))

        # Vẽ đường viền xanh lá nối 4 góc (True = nối điểm cuối về điểm đầu)
        cv2.polylines(anh_ve, [diem_nguyen], True, (0, 255, 0), 3)

        # Duyệt từng góc để vẽ chấm đỏ và số thứ tự
        for thu_tu, (x, y) in enumerate(diem_nguyen.reshape(-1, 2)):
            # Vẽ chấm tròn đỏ tại đỉnh (bán kính 8, tô đặc)
            cv2.circle(anh_ve, (int(x), int(y)), 8, (0, 0, 255), -1)
            # In số thứ tự góc (0=trên-trái, 1=trên-phải, 2=dưới-phải, 3=dưới-trái)
            cv2.putText(
                anh_ve,
                str(thu_tu),
                (int(x) + 10, int(y) - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.0,
                (0, 255, 255),
                2,
            )

        # Trả ảnh đã vẽ (là mảng mới, ảnh gốc không đổi)
        return anh_ve

    except Exception as loi:
        # Lỗi bất ngờ thì ghi log (chỉ loại lỗi) và trả None
        cau_hinh_logger().warning("Lỗi khi vẽ 4 góc: %s", type(loi).__name__)
        # Trả None để không làm sập chương trình
        return None


# G4.06: nắn thẳng thẻ về khung chữ nhật chuẩn theo 4 góc
def nan_thang(anh, cac_goc):
    """Nắn phẳng thẻ theo 4 góc về khung chữ nhật chuẩn (config: 1000x630).

    - Thẻ chụp dọc (chiều cao thực > chiều rộng thực): nắn sang khung dọc rồi
      xoay 90 độ theo chiều kim đồng hồ để về khung ngang, không bị kéo méo.
    - Không sửa ảnh gốc: luôn trả ảnh mới (hoặc None nếu đầu vào không hợp lệ).
    """
    # Bọc trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Kiểm tra ảnh đầu vào hợp lệ
        if anh is None or not isinstance(anh, np.ndarray) or anh.size == 0 or anh.ndim < 2:
            # Ghi log cảnh báo ngắn gọn
            cau_hinh_logger().warning("Không nắn được thẻ: ảnh đầu vào không hợp lệ")
            # Trả None để nơi gọi giữ ảnh gốc đi tiếp
            return None

        # Không có 4 góc thì không nắn được
        if cac_goc is None:
            # Ghi log cảnh báo ngắn gọn
            cau_hinh_logger().warning("Không nắn được thẻ: chưa có 4 góc")
            # Trả None để nơi gọi giữ ảnh gốc đi tiếp
            return None

        # Đổi 4 góc thành mảng số thực và kiểm tra có đúng 4 điểm (8 số) không
        diem = np.array(cac_goc, dtype=np.float32)
        # Mảng rỗng hoặc không đủ 8 số (4 điểm x 2 tọa độ) là không hợp lệ
        if diem.size != 8:
            # Ghi log cảnh báo ngắn gọn
            cau_hinh_logger().warning("Không nắn được thẻ: tọa độ 4 góc không hợp lệ")
            # Trả None để nơi gọi giữ ảnh gốc đi tiếp
            return None

        # Sắp xếp 4 góc đúng thứ tự (kể cả khi nơi gọi truyền sai thứ tự)
        diem = _sap_xep_4_diem(diem)

        # Kiểm tra khung có diện tích dương (không bị trùng điểm / thẳng hàng)
        dien_tich_khung = cv2.contourArea(diem.reshape((-1, 1, 2)))
        # Khung diện tích <= 0 thì không nắn được
        if dien_tich_khung <= 0:
            # Ghi log cảnh báo ngắn gọn
            cau_hinh_logger().warning("Không nắn được thẻ: 4 góc tạo thành khung rỗng")
            # Trả None để nơi gọi giữ ảnh gốc đi tiếp
            return None

        # Tính chiều rộng thực và chiều cao thực của khung từ 4 góc
        rong_thuc, cao_thuc = _kich_thuoc_khung(diem)

        # Thẻ chụp dọc khi chiều cao thực lớn hơn chiều rộng thực
        chup_doc = cao_thuc > rong_thuc

        # Lấy kích thước thẻ chuẩn trong config.py (1000 x 630)
        rong_chuan = int(CAU_HINH["the_rong_chuan"])
        cao_chuan = int(CAU_HINH["the_cao_chuan"])

        # Nếu thẻ chụp dọc: nắn tạm sang khung dọc (rộng = 630, cao = 1000)
        if chup_doc:
            # Đổi chỗ rộng/cao để giữ đúng tỉ lệ trước khi xoay
            rong_dich, cao_dich = cao_chuan, rong_chuan
        # Thẻ nằm ngang bình thường: nắn thẳng sang khung ngang 1000 x 630
        else:
            # Dùng đúng kích thước chuẩn
            rong_dich, cao_dich = rong_chuan, cao_chuan

        # 4 điểm đích trên ảnh kết quả (4 góc của hình chữ nhật)
        diem_dich = np.array(
            [
                [0, 0],
                [rong_dich - 1, 0],
                [rong_dich - 1, cao_dich - 1],
                [0, cao_dich - 1],
            ],
            dtype=np.float32,
        )

        # Tính ma trận biến đổi phối cảnh từ 4 góc thẻ sang 4 góc chữ nhật
        ma_tran = cv2.getPerspectiveTransform(diem, diem_dich)

        # Nắn ảnh bằng phép biến đổi phối cảnh (trả về mảng mới)
        ket_qua = cv2.warpPerspective(
            anh,
            ma_tran,
            (rong_dich, cao_dich),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )

        # Thẻ chụp dọc: xoay 90 độ theo chiều kim đồng hồ để về khung ngang 1000 x 630
        if chup_doc:
            # Xoay ảnh đã nắn; nếu ảnh thật bị ngược chiều thì đổi sang ROTATE_90_COUNTERCLOCKWISE
            ket_qua = cv2.rotate(ket_qua, cv2.ROTATE_90_CLOCKWISE)

        # Trả ảnh thẻ đã nắn thẳng (không sửa ảnh gốc)
        return ket_qua

    except Exception as loi:
        # Lỗi bất ngờ thì ghi log (chỉ loại lỗi) và trả None
        cau_hinh_logger().warning("Lỗi khi nắn thẳng thẻ: %s", type(loi).__name__)
        # Trả None để không làm sập chương trình
        return None


# G4.07: gộp các bước tiền xử lý ảnh thành một hàm duy nhất cho pipeline gọi
def preprocess(
    anh,
    bat_danh_gia=True,
    bat_nan_thang=True,
    bat_sang_xam=True,
    bat_doi_kich_thuoc=True,
    bat_tang_tuong_phan=True,
    canh_dai=None,
    gioi_han_cat=None,
    luoi=None,
):
    """Gộp các bước tiền xử lý ảnh, trả về (anh_da_xu_ly, danh_sach_canh_bao).

    Thứ tự xử lý (mỗi bước bật/tắt bằng tham số tương ứng):
    1. bat_danh_gia: đánh giá chất lượng ảnh GỐC bằng danh_gia_anh(anh).
       Danh sách cảnh báo chỉ gồm các mã chuẩn: 'mo', 'qua_toi', 'qua_sang', 'qua_nho'.
    2. bat_nan_thang: tìm 4 góc rồi nắn thẳng; không tìm thấy 4 góc hoặc nắn thất bại
       thì giữ ảnh hiện tại đi tiếp, không coi là lỗi và không thêm mã cảnh báo lạ.
    3. bat_sang_xam: chuyển ảnh sang thang xám.
    4. bat_doi_kich_thuoc: resize cạnh dài về canh_dai (mặc định CAU_HINH["canh_dai_chuan"]).
    5. bat_tang_tuong_phan: tăng tương phản bằng CLAHE (mặc định tham số trong CAU_HINH).
       Lưu ý: CLAHE luôn trả ảnh xám, kể cả khi đã tắt bước sang xám.

    QUAN TRỌNG: kết quả của preprocess chỉ dành cho bước OCR. Đọc QR phải dùng ẢNH GỐC,
    không dùng ảnh đã xử lý, vì nắn thẳng và CLAHE có thể làm mã QR khó đọc hơn.

    Không sửa ảnh gốc truyền vào. Ảnh đầu vào không hợp lệ trả (None, []).
    Một bước trung gian thất bại thì ghi log và giữ ảnh của bước trước để chạy tiếp.
    """
    # Danh sách cảnh báo mặc định rỗng (dùng cả khi tắt đánh giá hoặc gặp lỗi)
    canh_bao = []

    # Bọc toàn bộ trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Ảnh None / không phải mảng numpy / mảng rỗng / không đủ 2 chiều thì không xử lý được
        if anh is None or not isinstance(anh, np.ndarray) or anh.size == 0 or anh.ndim < 2:
            # Ghi log cảnh báo ngắn gọn (không có dữ liệu ảnh/CCCD)
            cau_hinh_logger().warning("Không tiền xử lý được ảnh: ảnh đầu vào không hợp lệ")
            # Trả ảnh None kèm danh sách cảnh báo rỗng để nơi gọi xử lý an toàn
            return None, []

        # Ảnh hiện tại dùng để đi qua từng bước (ban đầu là chính ảnh gốc)
        anh_hien_tai = anh

        # Bước 1: đánh giá chất lượng trên ẢNH GỐC trước khi biến đổi
        if bat_danh_gia:
            # Gọi hàm đánh giá ảnh đã có từ G4.01 (chỉ trả các mã cảnh báo chuẩn)
            canh_bao = danh_gia_anh(anh_hien_tai)

        # Bước 2: nắn thẳng thẻ nếu tìm được 4 góc
        if bat_nan_thang:
            # Tìm 4 góc thẻ trên ảnh hiện tại
            cac_goc = tim_4_goc(anh_hien_tai)
            # Không tìm thấy 4 góc thì giữ ảnh hiện tại đi tiếp, không coi là lỗi
            if cac_goc is None:
                # Ghi log mức thông tin: chỉ ghi tên bước và trạng thái, không ghi dữ liệu nhạy cảm
                cau_hinh_logger().info(
                    "preprocess: nắn thẳng - không tìm thấy 4 góc, giữ ảnh hiện tại"
                )
            # Tìm thấy 4 góc thì thử nắn thẳng
            else:
                # Gọi hàm nắn thẳng đã có từ G4.06
                anh_nan = nan_thang(anh_hien_tai, cac_goc)
                # Nắn thất bại thì giữ ảnh hiện tại, không coi là lỗi
                if anh_nan is None:
                    # Ghi log mức thông tin về trạng thái nắn thất bại
                    cau_hinh_logger().info(
                        "preprocess: nắn thẳng - nắn thất bại, giữ ảnh hiện tại"
                    )
                # Nắn thành công thì dùng ảnh đã nắn cho các bước sau
                else:
                    # Cập nhật ảnh hiện tại thành ảnh đã nắn thẳng (mảng mới)
                    anh_hien_tai = anh_nan
                    # Ghi log mức thông tin xác nhận đã nắn thẳng
                    cau_hinh_logger().info("preprocess: nắn thẳng - đã nắn thẳng")

        # Bước 3: chuyển ảnh sang thang xám
        if bat_sang_xam:
            # Gọi hàm chuyển xám đã có từ G4.02
            anh_xam = sang_xam(anh_hien_tai)
            # Chuyển xám thất bại thì ghi log và giữ ảnh hiện tại để chạy tiếp
            if anh_xam is None:
                # Ghi log cảnh báo ngắn gọn, không ghi dữ liệu ảnh
                cau_hinh_logger().warning("preprocess: sang xám thất bại, giữ ảnh hiện tại")
            # Chuyển xám thành công thì dùng ảnh xám cho các bước sau
            else:
                # Cập nhật ảnh hiện tại
                anh_hien_tai = anh_xam

        # Bước 4: resize đưa cạnh dài về kích thước chuẩn (hoặc canh_dai truyền vào)
        if bat_doi_kich_thuoc:
            # Gọi hàm đổi kích thước đã có từ G4.03 (canh_dai=None sẽ lấy giá trị trong config)
            anh_resize = doi_kich_thuoc(anh_hien_tai, canh_dai)
            # Resize thất bại (ví dụ canh_dai sai) thì ghi log và giữ ảnh hiện tại
            if anh_resize is None:
                # Ghi log cảnh báo ngắn gọn
                cau_hinh_logger().warning(
                    "preprocess: đổi kích thước thất bại, giữ ảnh hiện tại"
                )
            # Resize thành công thì dùng ảnh mới
            else:
                # Cập nhật ảnh hiện tại
                anh_hien_tai = anh_resize

        # Bước 5: tăng tương phản bằng CLAHE (luôn trả ảnh xám)
        if bat_tang_tuong_phan:
            # Gọi hàm tăng tương phản đã có từ G4.04 (tham số None sẽ lấy giá trị trong config)
            anh_tuong_phan = tang_tuong_phan(anh_hien_tai, gioi_han_cat, luoi)
            # CLAHE thất bại (ví dụ tham số sai) thì ghi log và giữ ảnh hiện tại
            if anh_tuong_phan is None:
                # Ghi log cảnh báo ngắn gọn
                cau_hinh_logger().warning(
                    "preprocess: tăng tương phản thất bại, giữ ảnh hiện tại"
                )
            # CLAHE thành công thì dùng ảnh xám mới
            else:
                # Cập nhật ảnh hiện tại
                anh_hien_tai = anh_tuong_phan

        # Nếu không có bước nào tạo mảng mới thì trả bản sao để không dùng chung với ảnh gốc
        if anh_hien_tai is anh:
            # .copy() tạo mảng mới, ảnh gốc không bị ảnh hưởng nếu nơi gọi sửa kết quả
            anh_hien_tai = anh.copy()

        # Trả ảnh đã xử lý và danh sách cảnh báo chất lượng (từ ảnh gốc)
        return anh_hien_tai, canh_bao

    except Exception as loi:
        # Lỗi bất ngờ thì ghi log (chỉ loại lỗi) và trả (None, [])
        cau_hinh_logger().warning("Lỗi khi tiền xử lý ảnh: %s", type(loi).__name__)
        # Trả None kèm danh sách rỗng để không làm sập chương trình
        return None, []


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Thư mục gốc dự án và thư mục chứa ảnh mẫu
    goc = Path(__file__).resolve().parent.parent
    thu_muc_mau = goc / "data" / "samples"

    # Thứ tự nhóm ảnh mẫu giống thứ tự trong data/samples/labels.csv
    thu_tu_nhom = ["ro_net", "mo", "nghieng", "choi", "co_qr", "khong_qr", "thieu_goc", "toi"]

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

    # 5. Thử tim_4_goc và lưu ảnh vẽ 4 góc vào output/goc/ để xem bằng mắt
    print()
    print("Kiểm tra tim_4_goc và lưu ảnh vẽ góc vào output/goc/:")
    # Thư mục lưu ảnh vẽ góc (output/ đã nằm trong .gitignore, không commit)
    thu_muc_goc = goc / "output" / "goc"
    # Tạo thư mục nếu chưa có
    thu_muc_goc.mkdir(parents=True, exist_ok=True)
    # Vài ảnh đại diện: rõ, nghiêng, chói (dự kiến None), thiếu góc (dự kiến None)
    cac_anh_tim_goc = [
        ("ro_net/ro_net_01.jpg", "ảnh rõ, thẳng"),
        ("nghieng/nghieng_01.jpg", "ảnh nghiêng 8 độ"),
        ("nghieng/nghieng_04.png", "ảnh nghiêng -14 độ"),
        ("choi/choi_01.jpg", "ảnh chói (dự kiến không thấy)"),
        ("thieu_goc/thieu_goc_01.jpg", "ảnh thiếu góc (dự kiến không thấy)"),
    ]
    # Duyệt từng ảnh để tìm 4 góc
    for duong_dan_tuong_doi, mo_ta in cac_anh_tim_goc:
        # Đọc ảnh an toàn
        anh = doc_anh(thu_muc_mau / duong_dan_tuong_doi)
        # Bỏ qua ảnh không đọc được
        if anh is None:
            # In lý do ngắn gọn
            print(f"  - {duong_dan_tuong_doi}: không đọc được ảnh")
            # Sang ảnh tiếp theo
            continue
        # Tìm 4 góc thẻ trong ảnh
        cac_goc = tim_4_goc(anh)
        # Không tìm thấy thì in thông báo (nơi ghép sau sẽ giữ ảnh gốc đi tiếp)
        if cac_goc is None:
            # In rõ ảnh này không có 4 góc, không coi là lỗi
            print(f"  - {duong_dan_tuong_doi} ({mo_ta}): không tìm thấy 4 góc")
            # Sang ảnh tiếp theo
            continue
        # Ghép tọa độ 4 góc thành chuỗi để in
        toa_do = ", ".join(f"({int(x)},{int(y)})" for x, y in cac_goc)
        # In tọa độ theo đúng thứ tự trên-trái, trên-phải, dưới-phải, dưới-trái
        print(f"  - {duong_dan_tuong_doi} ({mo_ta}): 4 góc = {toa_do}")
        # Vẽ 4 góc lên bản sao ảnh (ảnh gốc không đổi)
        anh_ve = ve_4_goc(anh, cac_goc)
        # Lưu ảnh vẽ góc nếu vẽ thành công
        if anh_ve is not None:
            # Mã hóa ảnh PNG trong bộ nhớ
            ok, bo_nho = cv2.imencode(".png", anh_ve)
            # Chỉ ghi file khi mã hóa thành công
            if ok:
                # Tên file lấy theo tên ảnh gốc (ví dụ nghieng_01_goc.png)
                ten_anh = Path(duong_dan_tuong_doi).stem
                # Ghi ảnh xuống đĩa
                (thu_muc_goc / f"{ten_anh}_goc.png").write_bytes(bo_nho.tobytes())
    # In nơi lưu ảnh để mở xem bằng mắt
    print(f"  - Đã lưu ảnh vẽ góc trong: {thu_muc_goc}")
    # Thử ảnh None: phải trả None, không sập
    print(f"  - Ảnh None -> {tim_4_goc(None)} (mong đợi None)")

    # Bảng tỉ lệ tìm thấy 4 góc theo từng nhóm ảnh mẫu
    print()
    print("Tỉ lệ tìm thấy 4 góc theo nhóm ảnh mẫu:")
    # In dòng tiêu đề bảng
    print(f"{'Nhóm':<12} {'Tìm thấy':>10} {'Tổng':>6}")
    # Duyệt từng nhóm ảnh mẫu
    for ten_nhom in thu_tu_nhom:
        # Thư mục của nhóm ảnh
        thu_muc_nhom = thu_muc_mau / ten_nhom
        # Bỏ qua nếu thư mục không tồn tại
        if not thu_muc_nhom.is_dir():
            continue
        # Đếm số ảnh đọc được và số ảnh tìm thấy 4 góc
        tong_anh = 0
        so_thay = 0
        # Lấy các file ảnh trong nhóm theo thứ tự tên
        for duong_dan in sorted(thu_muc_nhom.iterdir()):
            # Chỉ xử lý file ảnh hợp lệ
            if not duong_dan.is_file() or duong_dan.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            # Đọc ảnh an toàn
            anh = doc_anh(duong_dan)
            # Bỏ qua ảnh không đọc được
            if anh is None:
                continue
            # Tăng số ảnh đọc được
            tong_anh += 1
            # Tìm 4 góc, có kết quả thì tăng số ảnh tìm thấy
            if tim_4_goc(anh) is not None:
                so_thay += 1
        # In tỉ lệ của nhóm (ví dụ 4/4)
        print(f"{ten_nhom:<12} {so_thay:>10} {tong_anh:>6}")

    # 6. Thử nan_thang: nắn thẳng ảnh nghiêng + ca thẻ chụp dọc (xoay trong bộ nhớ)
    print()
    print("Kiểm tra nan_thang và lưu ảnh nắn vào output/nan_thang/:")
    # Thư mục lưu ảnh đã nắn (output/ đã nằm trong .gitignore, không commit)
    thu_muc_nan = goc / "output" / "nan_thang"
    # Tạo thư mục nếu chưa có
    thu_muc_nan.mkdir(parents=True, exist_ok=True)
    # Các ảnh mẫu đưa vào nắn thẳng
    cac_anh_nan = [
        ("ro_net/ro_net_01.jpg", "ảnh rõ, thẳng"),
        ("nghieng/nghieng_01.jpg", "ảnh nghiêng 8 độ"),
        ("nghieng/nghieng_02.png", "ảnh nghiêng -10 độ"),
        ("nghieng/nghieng_03.jpg", "ảnh nghiêng 12 độ"),
        ("nghieng/nghieng_04.png", "ảnh nghiêng -14 độ"),
    ]
    # Duyệt từng ảnh: tìm 4 góc rồi nắn thẳng
    for duong_dan_tuong_doi, mo_ta in cac_anh_nan:
        # Đọc ảnh an toàn
        anh = doc_anh(thu_muc_mau / duong_dan_tuong_doi)
        # Bỏ qua ảnh không đọc được
        if anh is None:
            # In lý do ngắn gọn
            print(f"  - {duong_dan_tuong_doi}: không đọc được ảnh")
            # Sang ảnh tiếp theo
            continue
        # Tìm 4 góc thẻ
        cac_goc = tim_4_goc(anh)
        # Không tìm thấy 4 góc thì giữ nguyên ảnh gốc để đi tiếp, không coi là lỗi
        if cac_goc is None:
            # In rõ là bỏ qua ảnh này, không phải lỗi
            print(f"  - {duong_dan_tuong_doi} ({mo_ta}): không tìm thấy 4 góc -> giữ ảnh gốc, bỏ qua")
            # Sang ảnh tiếp theo
            continue
        # Nắn thẳng thẻ theo 4 góc vừa tìm được
        anh_nan = nan_thang(anh, cac_goc)
        # Bỏ qua nếu nắn không được
        if anh_nan is None:
            # In lý do ngắn gọn
            print(f"  - {duong_dan_tuong_doi}: không nắn được")
            # Sang ảnh tiếp theo
            continue
        # Tên file lấy theo tên ảnh gốc
        ten_anh = Path(duong_dan_tuong_doi).stem
        # Mã hóa ảnh đã nắn PNG trong bộ nhớ
        ok, bo_nho = cv2.imencode(".png", anh_nan)
        # Chỉ ghi file khi mã hóa thành công
        if ok:
            # Ghi ảnh đã nắn xuống đĩa
            (thu_muc_nan / f"{ten_anh}_nan_thang.png").write_bytes(bo_nho.tobytes())
        # In kích thước trước/sau và tên file đã lưu
        print(
            f"  - {duong_dan_tuong_doi} ({mo_ta}): {anh.shape[:2]} -> {anh_nan.shape[:2]}; "
            f"lưu {ten_anh}_nan_thang.png"
        )

    # Ca thẻ chụp dọc: xoay ảnh mẫu 90 độ trong bộ nhớ (không ghi ảnh dọc ra đĩa)
    anh_goc = doc_anh(thu_muc_mau / "ro_net" / "ro_net_01.jpg")
    # Chỉ chạy khi đọc được ảnh mẫu
    if anh_goc is not None:
        # Xoay 90 độ ngược chiều kim đồng hồ để mô phỏng ảnh thẻ chụp dọc
        anh_doc = cv2.rotate(anh_goc, cv2.ROTATE_90_COUNTERCLOCKWISE)
        # Tìm 4 góc trên ảnh thẻ chụp dọc
        cac_goc_doc = tim_4_goc(anh_doc)
        # Chỉ nắn khi tìm thấy 4 góc
        if cac_goc_doc is not None:
            # Nắn thẳng thẻ chụp dọc (hàm tự xoay 90 độ để về khung ngang 1000x630)
            anh_nan_doc = nan_thang(anh_doc, cac_goc_doc)
            # Chỉ lưu khi nắn thành công
            if anh_nan_doc is not None:
                # Lưu ảnh thẻ dọc đã nắn về khung ngang
                ok, bo_nho = cv2.imencode(".png", anh_nan_doc)
                # Ghi file nếu mã hóa thành công
                if ok:
                    # Tên file minh họa riêng cho ca thẻ chụp dọc
                    (thu_muc_nan / "the_chup_doc_nan_thang.png").write_bytes(bo_nho.tobytes())
                # Vẽ 4 góc của ảnh thẻ chụp dọc để kiểm tra bằng mắt
                anh_ve_doc = ve_4_goc(anh_doc, cac_goc_doc)
                # Chỉ lưu khi vẽ thành công
                if anh_ve_doc is not None:
                    # Mã hóa ảnh vẽ góc
                    ok_v, bo_nho_v = cv2.imencode(".png", anh_ve_doc)
                    # Ghi file nếu mã hóa thành công
                    if ok_v:
                        # Ghi vào thư mục output/goc/
                        (thu_muc_goc / "the_chup_doc_goc.png").write_bytes(bo_nho_v.tobytes())
                # In kích thước ảnh dọc và ảnh sau khi nắn (mong đợi về (630, 1000))
                print(
                    f"  - Thẻ chụp dọc (xoay 90 độ trong bộ nhớ): {anh_doc.shape[:2]} -> "
                    f"{anh_nan_doc.shape[:2]}; lưu the_chup_doc_nan_thang.png, the_chup_doc_goc.png"
                )
            # Nắn không được thì in thông báo
            else:
                # In lý do ngắn gọn
                print("  - Thẻ chụp dọc: nan_thang trả None")
        # Không tìm thấy 4 góc thì in thông báo
        else:
            # In lý do ngắn gọn
            print("  - Thẻ chụp dọc: không tìm thấy 4 góc")
    # In nơi lưu ảnh để mở xem bằng mắt
    print(f"  - Đã lưu ảnh nắn thẳng trong: {thu_muc_nan}")
    # Thử ảnh None và thiếu 4 góc: phải trả None, không sập
    print(f"  - Ảnh None -> {nan_thang(None, None)} (mong đợi None)")
    print(f"  - 4 góc None -> {nan_thang(anh_thu, None)} (mong đợi None)")

    # 7. Bảng số đo theo từng nhóm ảnh mẫu để kiểm tra ngưỡng trong config.py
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
    # In thêm các giá trị tìm góc và nắn thẻ (G4.05 - G4.06) để tiện đối chiếu
    print(
        f"  canny_nguong_thap={CAU_HINH['canny_nguong_thap']}, "
        f"canny_nguong_cao={CAU_HINH['canny_nguong_cao']}, "
        f"ti_le_dien_tich_the={CAU_HINH['ti_le_dien_tich_the']}, "
        f"sai_lech_da_giac={CAU_HINH['sai_lech_da_giac']}"
    )
    print(
        f"  ti_le_the_toi_thieu={CAU_HINH['ti_le_the_toi_thieu']}, "
        f"ti_le_the_toi_da={CAU_HINH['ti_le_the_toi_da']}, "
        f"the_rong_chuan={CAU_HINH['the_rong_chuan']}, "
        f"the_cao_chuan={CAU_HINH['the_cao_chuan']}"
    )
    print()
    print("Bảng số đo theo nhóm ảnh mẫu:")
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

    # 8. Thử preprocess: gộp các bước, in kích thước thực và lưu ảnh kết quả vào output/preprocess/
    print()
    print("Kiểm tra preprocess (mặc định bật tất cả các bước):")
    # Thư mục lưu ảnh sau tiền xử lý (output/ đã nằm trong .gitignore, không commit)
    thu_muc_preprocess = goc / "output" / "preprocess"
    # Tạo thư mục nếu chưa có
    thu_muc_preprocess.mkdir(parents=True, exist_ok=True)
    # Các ảnh đại diện: rõ, nghiêng, mờ nặng, tối, chói, thiếu góc, ảnh nhỏ
    cac_anh_preprocess = [
        ("ro_net/ro_net_01.jpg", "ảnh rõ, thẳng"),
        ("nghieng/nghieng_01.jpg", "ảnh nghiêng 8 độ"),
        ("mo/mo_03.jpg", "mờ nặng"),
        ("toi/toi_01.jpg", "ảnh tối"),
        ("choi/choi_01.jpg", "ảnh chói"),
        ("thieu_goc/thieu_goc_01.jpg", "thiếu góc"),
        ("loi/anh_qua_nho.jpg", "ảnh nhỏ 400x265"),
    ]
    # Duyệt từng ảnh để chạy preprocess mặc định
    for duong_dan_tuong_doi, mo_ta in cac_anh_preprocess:
        # Đọc ảnh an toàn
        anh = doc_anh(thu_muc_mau / duong_dan_tuong_doi)
        # Bỏ qua ảnh không đọc được
        if anh is None:
            # In lý do ngắn gọn
            print(f"  - {duong_dan_tuong_doi}: không đọc được ảnh")
            # Sang ảnh tiếp theo
            continue
        # Giữ bản sao ảnh gốc để kiểm tra preprocess không sửa ảnh truyền vào
        anh_truoc = anh.copy()
        # Gọi hàm gộp với mặc định (bật tất cả các bước)
        ket_qua, canh_bao = preprocess(anh)
        # Kiểm tra ảnh gốc còn nguyên vẹn không
        anh_goc_nguyen = bool(np.array_equal(anh, anh_truoc))
        # Bỏ qua nếu kết quả None
        if ket_qua is None:
            # In lý do ngắn gọn
            print(f"  - {duong_dan_tuong_doi} ({mo_ta}): preprocess trả None")
            # Sang ảnh tiếp theo
            continue
        # Tên file lấy theo tên ảnh gốc
        ten_anh = Path(duong_dan_tuong_doi).stem
        # Mã hóa ảnh kết quả PNG trong bộ nhớ
        ok, bo_nho = cv2.imencode(".png", ket_qua)
        # Chỉ ghi file khi mã hóa thành công
        if ok:
            # Ghi ảnh kết quả xuống đĩa
            (thu_muc_preprocess / f"{ten_anh}_preprocess.png").write_bytes(bo_nho.tobytes())
        # In kích thước thực trước/sau, cảnh báo, trạng thái ảnh gốc và tên file đã lưu
        print(
            f"  - {duong_dan_tuong_doi} ({mo_ta}): {anh.shape} -> {ket_qua.shape}; "
            f"cảnh báo={canh_bao}; ảnh gốc giữ nguyên={anh_goc_nguyen}; "
            f"lưu {ten_anh}_preprocess.png"
        )
    # In nơi lưu ảnh để mở xem bằng mắt
    print(f"  - Đã lưu ảnh tiền xử lý trong: {thu_muc_preprocess}")

    # Thử bật/tắt từng bước bằng tham số trên ảnh rõ ro_net_01
    print()
    print("Kiểm tra bật/tắt từng bước của preprocess:")
    # Đọc ảnh mẫu rõ để thử các tổ hợp công tắc
    anh_pp = doc_anh(thu_muc_mau / "ro_net" / "ro_net_01.jpg")
    # Chỉ chạy khi đọc được ảnh mẫu
    if anh_pp is not None:
        # Giữ bản sao ảnh gốc để kiểm tra cuối cùng
        anh_pp_goc = anh_pp.copy()
        # Tắt hết biến đổi, chỉ bật đánh giá chất lượng
        chi_danh_gia, canh_bao_chi = preprocess(
            anh_pp,
            bat_nan_thang=False,
            bat_sang_xam=False,
            bat_doi_kich_thuoc=False,
            bat_tang_tuong_phan=False,
        )
        # In kết quả: kích thước và số kênh phải giữ như ảnh gốc
        print(
            f"  - Tắt hết biến đổi (chỉ đánh giá): {anh_pp.shape} -> {chi_danh_gia.shape}, "
            f"cảnh báo={canh_bao_chi}"
        )
        # Tắt xám và CLAHE: vẫn giữ ảnh màu 3 kênh sau khi nắn thẳng + resize
        giu_mau, canh_bao_mau = preprocess(
            anh_pp, bat_sang_xam=False, bat_tang_tuong_phan=False
        )
        # In kết quả để thấy còn 3 kênh màu
        print(
            f"  - Tắt xám + tăng tương phản: {anh_pp.shape} -> {giu_mau.shape}, "
            f"cảnh báo={canh_bao_mau}"
        )
        # Đổi cạnh dài chuẩn sang 800 để kiểm tra tham số canh_dai
        co_800, _ = preprocess(anh_pp, canh_dai=800)
        # In kích thước thực (dự kiến cạnh dài 800)
        print(f"  - canh_dai=800: {anh_pp.shape} -> {co_800.shape}")
        # Tắt đánh giá chất lượng: danh sách cảnh báo phải rỗng dù ảnh tối
        anh_toi_pp = doc_anh(thu_muc_mau / "toi" / "toi_01.jpg")
        # Chỉ chạy khi đọc được ảnh tối
        if anh_toi_pp is not None:
            # Bật đánh giá để lấy cảnh báo gốc
            _, canh_bao_bat = preprocess(anh_toi_pp, bat_danh_gia=True)
            # Tắt đánh giá thì cảnh báo phải rỗng
            _, canh_bao_tat = preprocess(anh_toi_pp, bat_danh_gia=False)
            # In đối chiếu cảnh báo bật/tắt (chỉ in mã cảnh báo, không in dữ liệu ảnh)
            print(
                f"  - Ảnh tối toi_01: bật đánh giá -> cảnh báo={canh_bao_bat}; "
                f"tắt đánh giá -> cảnh báo={canh_bao_tat}"
            )
        # Tham số canh_dai sai (0): bước resize thất bại, giữ ảnh trước đó và chạy tiếp
        loi_resize, _ = preprocess(anh_pp, canh_dai=0)
        # In kích thước thực để thấy resize bị bỏ qua (giữ khung 1000x630 sau nắn thẳng)
        print(
            f"  - canh_dai=0 (resize thất bại, giữ ảnh hiện tại): "
            f"{None if loi_resize is None else loi_resize.shape}"
        )
        # Xác nhận ảnh gốc không bị sửa sau tất cả các lần gọi
        print(f"  - Ảnh gốc ro_net_01 không bị sửa: {bool(np.array_equal(anh_pp, anh_pp_goc))}")
    # Thử ảnh None: phải trả (None, []) và không sập
    print(f"  - Ảnh None -> {preprocess(None)} (mong đợi (None, []))")
