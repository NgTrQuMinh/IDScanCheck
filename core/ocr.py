# -*- coding: utf-8 -*-
"""Đọc chữ trên ảnh CCCD bằng PaddleOCR tiếng Việt (G5.03–G5.05).

Gồm 3 hàm chính:
- ocr_anh(anh):
    - Trả về list[dict] các dòng chữ nhận diện được, mỗi dòng có 3 khóa:
      {"text": str, "do_tin_cay": float | None, "toa_do": [[x, y] x 4]}.
    - Ảnh hợp lệ nhưng không có chữ -> trả [] (danh sách rỗng).
    - Ảnh không hợp lệ, lỗi khởi tạo model hoặc lỗi predict -> trả None.
    - Khởi tạo PaddleOCR một lần duy nhất rồi dùng lại cho các lần sau.
    - Không bao giờ làm sập chương trình; log lỗi ngắn, KHÔNG ghi nội dung OCR.
- sap_xep_dong(ket_qua_ocr, nguong_y=None):
    - Gom các đoạn chữ cùng hàng (chênh lệch tâm y nhỏ hơn ngưỡng) rồi sắp
      từ trên xuống dưới, trái sang phải; nối các đoạn cùng hàng bằng dấu cách.
    - Độ tin cậy của dòng gộp = độ tin cậy NHỎ NHẤT trong các đoạn.
    - Đầu vào None hoặc sai kiểu -> trả [].
- lay_canh_bao_ocr(ket_qua_ocr, nguong=None):
    - Trả về danh sách các dòng có độ tin cậy DƯỚI ngưỡng (hoặc thiếu tin cậy)
      để đưa vào nhóm "Cần xem lại"; mặc định dùng CAU_HINH["nguong_tin_cay_ocr"].
    - Đầu vào None hoặc sai kiểu -> trả [].

Lưu ý quan trọng:
- Kết quả của preprocess() từng không cải thiện OCR trên ảnh mẫu (G5.02);
  tạm thời pipeline nên đưa ẢNH GỐC vào OCR. Đọc QR vẫn luôn dùng ảnh gốc.
- Trên Windows CPU phải đặt PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False trước khi
  import paddleocr để tránh lỗi oneDNN/MKLDNN; PaddleOCR chỉ được import bên
  trong hàm khởi tạo model, không import ở top-level.
- Ngưỡng đọc từ config.CAU_HINH (không hard-code trong file này).
- Kể từ 22/12/2026, dữ liệu OCR không tự lên "Chắc chắn" (cờ
  bat_ocr_tu_chac_chan = False trong CAU_HINH); phần phân loại sẽ áp dụng ở G7.

Cách chạy thử (chỉ dùng ảnh mẫu giả, vì script in nguyên văn chữ đọc được):
    .\\venv\\Scripts\\python.exe -X utf8 core\\ocr.py
Kết quả mong đợi: in cảnh báo dữ liệu, `ocr_anh: 11 dòng` (ảnh mẫu rõ),
in thử 3 dòng đầu kèm độ tin cậy và 4 đỉnh tọa độ, `sap_xep_dong: 11 dòng`,
`lay_canh_bao_ocr (ngưỡng 0.8): 0 dòng dưới ngưỡng`, rồi 3 dòng kiểm tra
đầu vào lỗi đều trả None/[].
"""

import math
import os
import statistics
import sys
from pathlib import Path

import cv2
import numpy as np

# Tắt MKLDNN/oneDNN trên Windows CPU TRƯỚC khi import paddleocr (import ở _lay_ocr)
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

# Khi chạy trực tiếp file này (python core\ocr.py), thêm thư mục gốc dự án
# vào sys.path để import được config và core.*; khi được import từ nơi khác thì bỏ qua.
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import CAU_HINH, NGUONG_TIN_CAY_OCR
from core.image_io import doc_anh
from core.logger import cau_hinh_logger

# Biến toàn cục giữ đối tượng PaddleOCR duy nhất (khởi tạo lười ở lần gọi đầu)
_bo_doc_ocr = None


# Hàm kiểm tra một giá trị có phải số thực hữu hạn hay không
def _la_so_thuc(gia_tri):
    """Trả True nếu giá trị là số thực hữu hạn (không tính bool)."""
    # bool là lớp con của int nên phải loại riêng để tránh True/False bị coi là 1/0
    if isinstance(gia_tri, bool):
        return False
    # Chỉ nhận số thực/int của Python hoặc numpy
    if not isinstance(gia_tri, (int, float, np.integer, np.floating)):
        return False
    # Loại NaN và vô cực
    return math.isfinite(float(gia_tri))


# Hàm đổi giá trị độ tin cậy về float an toàn (lỗi/thiếu thì trả None)
def _diem_tin_cay_an_toan(gia_tri):
    """Trả float nếu độ tin cậy hợp lệ, ngược lại trả None."""
    # Kiểm tra có phải số thực hữu hạn không
    if not _la_so_thuc(gia_tri):
        return None
    # Đổi sang float sau khi đã chắc chắn hợp lệ
    return float(gia_tri)


# Hàm khởi tạo PaddleOCR tiếng Việt một lần duy nhất, dùng lại cho mọi lần OCR
def _lay_ocr():
    """Trả về đối tượng PaddleOCR dùng chung; lần đầu sẽ khởi tạo model."""
    # Khai báo dùng biến toàn cục để lưu lại sau khi tạo
    global _bo_doc_ocr
    # Nếu đã khởi tạo trước đó thì trả lại luôn, không tạo lại model
    if _bo_doc_ocr is not None:
        return _bo_doc_ocr
    # Import bên trong hàm để chắc chắn biến môi trường MKLDNN đã được đặt trước đó
    from paddleocr import PaddleOCR
    # Khởi tạo OCR tiếng Việt; tắt 3 model phụ vì ảnh mẫu giả đã thẳng
    # (với ảnh điện thoại thật có thể cần bật lại ở bước sau)
    _bo_doc_ocr = PaddleOCR(
        # Ngôn ngữ tiếng Việt; PaddleOCR 3.8 tự chọn PP-OCRv6_medium_det/rec
        lang="vi",
        # Tắt phân loại hướng trang (ảnh mẫu đã đúng chiều)
        use_doc_orientation_classify=False,
        # Tắt nắn cong trang (thẻ CCCD phẳng)
        use_doc_unwarping=False,
        # Tắt phân loại hướng dòng chữ (ảnh mẫu chữ nằm ngang)
        use_textline_orientation=False,
    )
    # Trả về đối tượng OCR vừa tạo
    return _bo_doc_ocr


# Hàm chuẩn hóa ảnh đầu vào để PaddleOCR xử lý ổn định (không sửa ảnh gốc)
def _chuan_bi_anh_cho_ocr(anh):
    """Kiểm tra và đổi ảnh về BGR 3 kênh; ảnh không hợp lệ thì trả None."""
    # Ảnh None thì không có gì để OCR
    if anh is None:
        return None
    # Đầu vào phải là mảng numpy
    if not isinstance(anh, np.ndarray):
        return None
    # Mảng rỗng hoặc ảnh không đủ 2 chiều (cao, rộng) thì không hợp lệ
    if anh.size == 0 or anh.ndim not in (2, 3):
        return None
    # Ảnh xám 2 chiều: đổi sang BGR 3 kênh
    if anh.ndim == 2:
        return cv2.cvtColor(anh, cv2.COLOR_GRAY2BGR)
    # Ảnh 3 chiều: lấy số kênh màu
    so_kenh = anh.shape[2]
    # Ảnh BGR 3 kênh: sao chép để tránh mọi thay đổi ngoài ý muốn lên ảnh gốc
    if so_kenh == 3:
        return anh.copy()
    # Ảnh BGRA 4 kênh: bỏ kênh alpha thành BGR 3 kênh
    if so_kenh == 4:
        return cv2.cvtColor(anh, cv2.COLOR_BGRA2BGR)
    # Ảnh 1 kênh dạng (cao, rộng, 1): bỏ chiều kênh rồi đổi sang BGR
    if so_kenh == 1:
        return cv2.cvtColor(anh[:, :, 0], cv2.COLOR_GRAY2BGR)
    # Các số kênh khác không hỗ trợ
    return None


# Hàm lấy tọa độ 4 đỉnh của một dòng từ kết quả PaddleOCR
def _lay_toa_do(polys, boxes, vi_tri):
    """Lấy 4 đỉnh khung chữ (số nguyên) từ rec_polys hoặc rec_boxes; lỗi trả None."""
    # Bọc try/except vì dữ liệu model trả về có thể thiếu hoặc sai dạng
    try:
        # Ưu tiên rec_polys (4 đỉnh khung chữ)
        if polys is not None:
            # Chỉ xử lý khi có phần tử tại vị trí của dòng này
            if vi_tri < len(polys):
                # Đổi đa giác sang mảng số thực 2 chiều (số đỉnh x 2)
                da_giac = np.asarray(polys[vi_tri], dtype=float).reshape(-1, 2)
                # Kiểm tra có ít nhất 4 đỉnh và mọi tọa độ đều hữu hạn
                if da_giac.shape[0] >= 4 and np.all(np.isfinite(da_giac)):
                    # Nếu đúng 4 đỉnh thì giữ nguyên thứ tự từng đỉnh
                    if da_giac.shape[0] == 4:
                        return [
                            [int(round(float(diem[0]))), int(round(float(diem[1])))]
                            for diem in da_giac
                        ]
                    # Nếu nhiều hơn 4 điểm thì lấy khung chữ nhật bao ngoài
                    x_min = float(np.min(da_giac[:, 0]))
                    y_min = float(np.min(da_giac[:, 1]))
                    x_max = float(np.max(da_giac[:, 0]))
                    y_max = float(np.max(da_giac[:, 1]))
                    return [
                        [int(round(x_min)), int(round(y_min))],
                        [int(round(x_max)), int(round(y_min))],
                        [int(round(x_max)), int(round(y_max))],
                        [int(round(x_min)), int(round(y_max))],
                    ]
        # Dự phòng: nếu không có rec_polys thì dùng rec_boxes [x1, y1, x2, y2]
        if boxes is not None:
            # Chỉ xử lý khi có phần tử tại vị trí của dòng này
            if vi_tri < len(boxes):
                # Đổi hộp sang mảng 1 chiều
                hop = np.asarray(boxes[vi_tri], dtype=float).reshape(-1)
                # Kiểm tra đủ 4 số và đều hữu hạn
                if hop.size >= 4 and np.all(np.isfinite(hop[:4])):
                    # Tách 4 tọa độ góc trên-trái và dưới-phải
                    x1, y1, x2, y2 = [float(gia_tri) for gia_tri in hop[:4]]
                    # Đổi hộp thành 4 đỉnh theo thứ tự trên-trái, trên-phải, dưới-phải, dưới-trái
                    return [
                        [int(round(x1)), int(round(y1))],
                        [int(round(x2)), int(round(y1))],
                        [int(round(x2)), int(round(y2))],
                        [int(round(x1)), int(round(y2))],
                    ]
    # Nếu dữ liệu tọa độ lỗi bất ngờ thì coi như không có tọa độ
    except Exception:
        return None
    # Không lấy được tọa độ từ cả hai nguồn
    return None


# G5.03: OCR một ảnh, trả về danh sách dòng chữ kèm độ tin cậy và tọa độ
def ocr_anh(anh):
    """Đọc chữ trên ảnh BGR (numpy); trả list[dict], [] nếu không có chữ, None nếu lỗi."""
    # Kiểm tra và chuẩn hóa ảnh đầu vào; không hợp lệ thì trả None (không phải [])
    anh_cho_ocr = _chuan_bi_anh_cho_ocr(anh)
    # Ảnh None/sai kiểu/rỗng/sai số kênh là lỗi đầu vào
    if anh_cho_ocr is None:
        # Ghi log ngắn gọn, không ghi nội dung ảnh
        cau_hinh_logger().warning("ocr_anh: ảnh đầu vào không hợp lệ")
        # Trả None để nơi gọi phân biệt với trường hợp ảnh hợp lệ nhưng không có chữ
        return None

    # Khởi tạo hoặc lấy lại model PaddleOCR dùng chung
    try:
        # Gọi hàm khởi tạo lười; lần đầu có thể tải/chờ model, các lần sau dùng lại
        bo_doc = _lay_ocr()
    # Bắt mọi lỗi khi khởi tạo model (thiếu thư viện, lỗi model, ...)
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi nội dung ảnh/OCR
        cau_hinh_logger().warning(
            f"ocr_anh: lỗi khởi tạo PaddleOCR ({type(loi).__name__})"
        )
        # Trả None để nơi gọi biết đây là lỗi hệ thống
        return None

    # Chạy nhận dạng chữ; bọc try/except để lỗi predict không làm sập chương trình
    try:
        # Gọi predict một lần trên ảnh đã chuẩn hóa
        ket_qua_tho = bo_doc.predict(anh_cho_ocr)
    # Bắt mọi lỗi trong lúc predict
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi nội dung OCR
        cau_hinh_logger().warning(
            f"ocr_anh: lỗi predict PaddleOCR ({type(loi).__name__})"
        )
        # Trả None để phân biệt với ảnh không có chữ
        return None

    # Danh sách kết quả cuối cùng các dòng chữ
    cac_dong = []
    # Bọc try/except cho phần đọc kết quả model để lỗi bất ngờ trả None, không sập
    try:
        # Duyệt từng trang trong kết quả (ảnh đơn thường chỉ có 1 trang)
        for trang in ket_qua_tho or []:
            # Kết quả PaddleOCR là dict-like (có hàm get); bỏ qua nếu không đúng dạng
            if not hasattr(trang, "get"):
                continue
            # Lấy danh sách chuỗi nhận dạng được (có thể None)
            cac_chu = trang.get("rec_texts", [])
            # Nếu None thì coi như danh sách rỗng
            if cac_chu is None:
                cac_chu = []
            # Lấy danh sách độ tin cậy tương ứng (có thể None)
            cac_diem = trang.get("rec_scores", [])
            # Nếu None thì coi như danh sách rỗng
            if cac_diem is None:
                cac_diem = []
            # Lấy danh sách đa giác khung chữ và hộp chữ (có thể None)
            cac_polys = trang.get("rec_polys", None)
            # Lấy hộp chữ dự phòng
            cac_boxes = trang.get("rec_boxes", None)

            # Duyệt từng dòng chữ model trả về
            for vi_tri, chu_tho in enumerate(cac_chu):
                # Đổi sang chuỗi và bỏ khoảng trắng đầu/cuối
                chu = str(chu_tho).strip()
                # Bỏ qua dòng rỗng (model có thể trả chuỗi rỗng ở ảnh mờ)
                if not chu:
                    continue
                # Lấy tọa độ 4 đỉnh tương ứng
                toa_do = _lay_toa_do(cac_polys, cac_boxes, vi_tri)
                # Không có tọa độ hợp lệ thì bỏ qua dòng này để tránh lỗi về sau
                if toa_do is None:
                    continue
                # Lấy độ tin cậy cùng vị trí; thiếu hoặc sai thì để None (coi là chưa chắc)
                if vi_tri < len(cac_diem):
                    do_tin_cay = _diem_tin_cay_an_toan(cac_diem[vi_tri])
                else:
                    do_tin_cay = None
                # Thêm dòng chữ đúng cấu trúc 3 khóa vào kết quả
                cac_dong.append(
                    {
                        "text": chu,
                        "do_tin_cay": do_tin_cay,
                        "toa_do": toa_do,
                    }
                )
    # Bắt lỗi bất ngờ khi đọc kết quả model (dữ liệu trả về sai dạng, ...)
    except Exception as loi:
        # Chỉ ghi loại lỗi, không ghi nội dung OCR
        cau_hinh_logger().warning(
            f"ocr_anh: lỗi đọc kết quả PaddleOCR ({type(loi).__name__})"
        )
        # Coi như lỗi hệ thống để nơi gọi không nhầm với ảnh không có chữ
        return None
    # Ảnh hợp lệ nhưng không nhận dạng được dòng nào -> trả danh sách rỗng
    return cac_dong


# Hàm đổi "toa_do" của một dòng sang mảng numpy (đỉnh x 2) để tính toán
def _diem_tu_toa_do(toa_do):
    """Trả mảng (số đỉnh, 2) nếu tọa độ hợp lệ; ngược lại trả None."""
    # Bọc try/except vì dữ liệu đầu vào có thể sai dạng
    try:
        # Đổi tọa độ sang mảng số thực
        mang = np.asarray(toa_do, dtype=float)
        # Phải là mảng 2 chiều, mỗi đỉnh có 2 tọa độ x,y, ít nhất 3 đỉnh
        if mang.ndim != 2 or mang.shape[1] != 2 or mang.shape[0] < 3:
            return None
        # Mọi tọa độ phải là số hữu hạn
        if not np.all(np.isfinite(mang)):
            return None
        # Trả mảng tọa độ hợp lệ
        return mang
    # Dữ liệu không đổi được sang mảng số thì coi như không hợp lệ
    except Exception:
        return None


# Hàm ước lượng góc nghiêng chung (radian) của các dòng chữ từ khung chữ
def _uoc_luong_goc(cac_doan):
    """Trả góc nghiêng trung bình (radian) theo hướng dòng chữ; mặc định 0."""
    # Tổng có trọng số của vector hướng (cos, sin)
    tong_x = 0.0
    tong_y = 0.0
    # Tổng trọng số của các khung chữ đủ rõ hướng
    tong_trong_so = 0.0
    # Xét từng đoạn chữ đã có tọa độ hợp lệ
    for doan in cac_doan:
        # Mảng tọa độ các đỉnh của đoạn
        diem = doan["mang_diem"]
        # Số đỉnh của khung chữ
        so_dinh = diem.shape[0]
        # Độ dài cạnh dài nhất, ngắn nhất và vector của cạnh dài nhất
        dai_nhat = 0.0
        ngan_nhat = float("inf")
        dx_dai = 0.0
        dy_dai = 0.0
        # Duyệt các cạnh nối đỉnh i với đỉnh kế tiếp (vòng tròn)
        for i in range(so_dinh):
            # Tọa độ đỉnh đầu cạnh
            x1, y1 = float(diem[i, 0]), float(diem[i, 1])
            # Tọa độ đỉnh cuối cạnh
            j = (i + 1) % so_dinh
            x2, y2 = float(diem[j, 0]), float(diem[j, 1])
            # Vector và độ dài cạnh
            dx = x2 - x1
            dy = y2 - y1
            dai = math.hypot(dx, dy)
            # Bỏ qua cạnh trùng đỉnh (độ dài 0)
            if dai <= 0:
                continue
            # Cập nhật cạnh ngắn nhất
            if dai < ngan_nhat:
                ngan_nhat = dai
            # Cập nhật cạnh dài nhất kèm vector hướng
            if dai > dai_nhat:
                dai_nhat = dai
                dx_dai = dx
                dy_dai = dy
        # Khung vuông (chênh lệch cạnh không đáng kể) thì bỏ qua vì hướng không rõ
        trong_so = dai_nhat - (ngan_nhat if ngan_nhat != float("inf") else 0.0)
        # Không đủ dài để xác định hướng thì bỏ qua khung này
        if trong_so <= 0:
            continue
        # Chuẩn hóa vector cạnh dài nhất về hướng trái sang phải (dx >= 0)
        if dx_dai < 0 or (dx_dai == 0 and dy_dai < 0):
            dx_dai = -dx_dai
            dy_dai = -dy_dai
        # Cộng vector đơn vị có trọng số vào tổng
        tong_x += trong_so * (dx_dai / dai_nhat)
        tong_y += trong_so * (dy_dai / dai_nhat)
        tong_trong_so += trong_so
    # Không ước lượng được thì coi như chữ nằm ngang (góc 0)
    if tong_trong_so <= 0:
        return 0.0
    # Góc nghiêng trung bình lấy từ vector tổng hợp
    return math.atan2(tong_y, tong_x)


# G5.04: gom các đoạn chữ cùng hàng và sắp xếp theo thứ tự đọc
def sap_xep_dong(ket_qua_ocr, nguong_y=None):
    """Gom đoạn cùng hàng, sắp trên->dưới, trái->phải; đầu vào lỗi trả []."""
    # None được coi là đầu vào lỗi (không phải danh sách rỗng hợp lệ)
    if ket_qua_ocr is None:
        cau_hinh_logger().warning("sap_xep_dong: đầu vào là None")
        return []
    # Đầu vào phải là danh sách hoặc tuple các dòng
    if not isinstance(ket_qua_ocr, (list, tuple)):
        cau_hinh_logger().warning("sap_xep_dong: đầu vào không phải danh sách")
        return []

    # Nếu người gọi truyền ngưỡng y cụ thể thì kiểm tra hợp lệ
    if nguong_y is not None:
        # Ngưỡng phải là số thực dương hữu hạn
        if not _la_so_thuc(nguong_y) or float(nguong_y) <= 0:
            cau_hinh_logger().warning("sap_xep_dong: ngưỡng lệch y không hợp lệ")
            return []

    # Danh sách các đoạn chữ hợp lệ kèm thông tin hình học để gom dòng
    cac_doan = []
    # Duyệt từng phần tử đầu vào
    for dong in ket_qua_ocr:
        # Mỗi phần tử phải là dict
        if not isinstance(dong, dict):
            continue
        # Lấy nội dung chữ; phải là chuỗi
        chu = dong.get("text")
        # Bỏ qua nếu text không phải chuỗi
        if not isinstance(chu, str):
            continue
        # Bỏ khoảng trắng đầu/cuối
        chu = chu.strip()
        # Bỏ qua đoạn rỗng
        if not chu:
            continue
        # Lấy tọa độ hợp lệ của đoạn
        diem = _diem_tu_toa_do(dong.get("toa_do"))
        # Bỏ qua đoạn không có tọa độ hợp lệ
        if diem is None:
            continue

        # Tọa độ nhỏ nhất/lớn nhất theo x và y (khung chữ nhật bao ngoài)
        x_min = float(np.min(diem[:, 0]))
        x_max = float(np.max(diem[:, 0]))
        y_min = float(np.min(diem[:, 1]))
        y_max = float(np.max(diem[:, 1]))
        # Tâm khung chữ = trung bình tọa độ các đỉnh
        cx = float(np.mean(diem[:, 0]))
        cy = float(np.mean(diem[:, 1]))
        # Độ tin cậy hợp lệ (None nếu thiếu/sai)
        do_tin_cay = _diem_tin_cay_an_toan(dong.get("do_tin_cay"))
        # Lưu thông tin đoạn chữ để gom nhóm
        cac_doan.append(
            {
                "text": chu,
                "diem": do_tin_cay,
                "mang_diem": diem,
                "cx": cx,
                "cy": cy,
                "x_min": x_min,
                "x_max": x_max,
                "y_min": y_min,
                "y_max": y_max,
            }
        )

    # Không có đoạn hợp lệ nào thì trả danh sách rỗng
    if not cac_doan:
        return []

    # Ước lượng góc nghiêng chung để gom hàng đúng cả khi ảnh bị nghiêng
    goc = _uoc_luong_goc(cac_doan)
    # Cos/sin của góc nghiêng dùng để xoay hệ trục theo hướng dòng chữ
    cos_goc = math.cos(goc)
    sin_goc = math.sin(goc)
    # Vector pháp tuyến với dòng chữ (trục dùng để xếp hàng trên->dưới)
    nx = -sin_goc
    ny = cos_goc
    # Tính vị trí dọc, vị trí ngang và chiều cao thật của từng đoạn
    for doan in cac_doan:
        # Mảng tọa độ các đỉnh của đoạn
        mang_diem = doan["mang_diem"]
        # Chiếu các đỉnh lên pháp tuyến để có vị trí theo hàng và chiều cao thật
        chieu_doc = mang_diem[:, 0] * nx + mang_diem[:, 1] * ny
        # Vị trí dọc của tâm đoạn (cùng hàng thì gần bằng nhau)
        doan["n_tam"] = doan["cx"] * nx + doan["cy"] * ny
        # Chiều cao thật của khung chữ theo pháp tuyến (tối thiểu 1 để tránh chia 0)
        doan["chieu_cao"] = max(
            float(np.max(chieu_doc) - np.min(chieu_doc)), 1.0
        )
        # Chiếu các đỉnh lên hướng dòng chữ để sắp trái sang phải
        chieu_ngang = mang_diem[:, 0] * cos_goc + mang_diem[:, 1] * sin_goc
        # Mép trái tính theo hướng dòng chữ (ảnh thẳng hàng thì bằng x_min)
        doan["x_trai"] = float(np.min(chieu_ngang))

    # Nếu chưa truyền ngưỡng y thì tính theo chiều cao trung vị của các khung chữ
    if nguong_y is None:
        # Đọc tỉ lệ ngưỡng từ config.CAU_HINH
        ti_le = CAU_HINH.get("ti_le_lech_dong_ocr")
        # Tỉ lệ phải có trong config và là số thực dương
        if not _la_so_thuc(ti_le) or float(ti_le) <= 0:
            cau_hinh_logger().warning(
                "sap_xep_dong: ti_le_lech_dong_ocr trong CAU_HINH không hợp lệ"
            )
            return []
        # Tính chiều cao trung vị của các khung chữ
        chieu_cao_trung_vi = statistics.median(
            [doan["chieu_cao"] for doan in cac_doan]
        )
        # Ngưỡng lệch y = tỉ lệ * chiều cao trung vị (đơn vị điểm ảnh)
        nguong_y = float(ti_le) * float(chieu_cao_trung_vi)

    # Ngưỡng sau khi tính phải dương
    if nguong_y <= 0:
        return []

    # Sắp các đoạn từ trên xuống dưới, cùng vị trí dọc thì trái sang phải
    cac_doan.sort(key=lambda doan: (doan["n_tam"], doan["x_trai"]))

    # Danh sách các nhóm dòng; mỗi nhóm lưu vị trí dọc trung bình và các đoạn
    cac_nhom = []
    # Duyệt từng đoạn theo thứ tự vị trí dọc tăng dần
    for doan in cac_doan:
        # Nếu đã có nhóm trước và vị trí dọc lệch ít hơn ngưỡng thì gom vào nhóm đó
        if cac_nhom and abs(
            doan["n_tam"] - cac_nhom[-1]["n_trung_binh"]
        ) < nguong_y:
            # Thêm đoạn vào nhóm hiện tại
            cac_nhom[-1]["doan"].append(doan)
            # Cập nhật vị trí dọc trung bình của nhóm để so sánh các đoạn tiếp theo
            so_doan = len(cac_nhom[-1]["doan"])
            cac_nhom[-1]["n_trung_binh"] = (
                sum(item["n_tam"] for item in cac_nhom[-1]["doan"]) / so_doan
            )
        # Ngược lại tạo nhóm dòng mới
        else:
            cac_nhom.append({"n_trung_binh": doan["n_tam"], "doan": [doan]})

    # Danh sách dòng sau khi gom và sắp xếp
    ket_qua = []
    # Xử lý từng nhóm dòng (các nhóm đã theo thứ tự trên xuống dưới)
    for nhom in cac_nhom:
        # Sắp các đoạn trong cùng hàng từ trái sang phải (cùng x thì trên xuống)
        cac_doan_trong_hang = sorted(
            nhom["doan"], key=lambda doan: (doan["x_trai"], doan["n_tam"])
        )
        # Nối nội dung các đoạn cùng hàng bằng một dấu cách
        noi_dung = " ".join(doan["text"] for doan in cac_doan_trong_hang)
        # Lấy danh sách độ tin cậy của các đoạn
        cac_diem = [doan["diem"] for doan in cac_doan_trong_hang]
        # Nếu có đoạn thiếu độ tin cậy thì cả dòng coi như chưa chắc (None)
        if any(diem is None for diem in cac_diem):
            diem_dong = None
        # Ngược lại lấy độ tin cậy nhỏ nhất (thận trọng)
        else:
            diem_dong = min(cac_diem)

        # Tính khung chữ nhật bao trùm tất cả đoạn trong dòng
        x_min = min(doan["x_min"] for doan in cac_doan_trong_hang)
        x_max = max(doan["x_max"] for doan in cac_doan_trong_hang)
        y_min = min(doan["y_min"] for doan in cac_doan_trong_hang)
        y_max = max(doan["y_max"] for doan in cac_doan_trong_hang)
        # Đổi khung bao thành 4 đỉnh số nguyên theo thứ tự chuẩn
        toa_do_dong = [
            [int(round(x_min)), int(round(y_min))],
            [int(round(x_max)), int(round(y_min))],
            [int(round(x_max)), int(round(y_max))],
            [int(round(x_min)), int(round(y_max))],
        ]
        # Thêm dòng đã gom vào kết quả
        ket_qua.append(
            {
                "text": noi_dung,
                "do_tin_cay": diem_dong,
                "toa_do": toa_do_dong,
            }
        )

    # Trả về danh sách dòng đã sắp xếp (nhóm đã theo thứ tự trên xuống dưới)
    return ket_qua


# G5.05: lọc các dòng có độ tin cậy dưới ngưỡng để đưa vào "Cần xem lại"
def lay_canh_bao_ocr(ket_qua_ocr, nguong=None):
    """Trả các dòng có độ tin cậy < nguong (hoặc thiếu tin cậy); đầu vào lỗi trả []."""
    # None được coi là đầu vào lỗi
    if ket_qua_ocr is None:
        cau_hinh_logger().warning("lay_canh_bao_ocr: đầu vào là None")
        return []
    # Đầu vào phải là danh sách hoặc tuple
    if not isinstance(ket_qua_ocr, (list, tuple)):
        cau_hinh_logger().warning("lay_canh_bao_ocr: đầu vào không phải danh sách")
        return []

    # Không truyền ngưỡng thì lấy ngưỡng chuẩn trong config
    if nguong is None:
        nguong = CAU_HINH.get("nguong_tin_cay_ocr", NGUONG_TIN_CAY_OCR)
    # Kiểm tra ngưỡng là số thực trong khoảng [0, 1]
    if not _la_so_thuc(nguong) or float(nguong) < 0 or float(nguong) > 1:
        cau_hinh_logger().warning(
            "lay_canh_bao_ocr: ngưỡng phải là số trong khoảng 0..1"
        )
        return []
    # Đổi ngưỡng sang float để so sánh
    nguong_so = float(nguong)

    # Danh sách các dòng có độ tin cậy dưới ngưỡng
    cac_dong_canh_bao = []
    # Duyệt từng dòng trong kết quả OCR
    for dong in ket_qua_ocr:
        # Bỏ qua phần tử không phải dict
        if not isinstance(dong, dict):
            continue
        # Đổi độ tin cậy về float an toàn; thiếu/sai thì trả None
        do_tin_cay = _diem_tin_cay_an_toan(dong.get("do_tin_cay"))
        # Nếu thiếu tin cậy hoặc nhỏ hơn ngưỡng thì đưa vào cảnh báo
        if do_tin_cay is None or do_tin_cay < nguong_so:
            # Sao chép dict để trả về danh sách mới, không sửa đầu vào
            cac_dong_canh_bao.append(dict(dong))
    # Trả về danh sách dòng cần xem lại
    return cac_dong_canh_bao


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Cảnh báo dữ liệu: script in nguyên văn chữ OCR nên chỉ dùng ảnh giả/đã che
    print("LƯU Ý: script in nguyên văn chữ đọc được; chỉ dùng ảnh giả hoặc ảnh đã che dữ liệu.")
    # Đường dẫn ảnh mẫu giả mặc định
    duong_dan_anh = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "samples"
        / "ro_net"
        / "ro_net_01.jpg"
    )
    # Đọc ảnh mẫu qua hàm an toàn (hỗ trợ đường dẫn tiếng Việt có dấu)
    anh_mau = doc_anh(duong_dan_anh)
    # Không đọc được ảnh thì báo lỗi và dừng có kiểm soát
    if anh_mau is None:
        print(f"LỖI: không đọc được ảnh mẫu: {duong_dan_anh}")
        raise SystemExit(1)

    # Gọi ocr_anh trên ảnh mẫu
    ket_qua = ocr_anh(anh_mau)
    # None nghĩa là lỗi khởi tạo/predict hoặc ảnh không hợp lệ
    if ket_qua is None:
        print("LỖI: ocr_anh trả None (lỗi khởi tạo hoặc lỗi predict).")
        raise SystemExit(1)
    # In tổng số dòng nhận dạng được
    print(f"ocr_anh: {len(ket_qua)} dòng")
    # In thử 3 dòng đầu để xem cấu trúc text, do_tin_cay, toa_do
    for stt, dong in enumerate(ket_qua[:3], start=1):
        # Định dạng độ tin cậy; None thì ghi rõ
        diem = "None" if dong["do_tin_cay"] is None else f"{dong['do_tin_cay']:.3f}"
        # In thông tin một dòng
        print(
            f"  {stt}. tin_cay={diem} | text={dong['text']} | toa_do={dong['toa_do']}"
        )

    # Sắp xếp và gom dòng rồi in số dòng
    ket_qua_da_sap_xep = sap_xep_dong(ket_qua)
    print(f"sap_xep_dong: {len(ket_qua_da_sap_xep)} dòng")
    # Lọc các dòng dưới ngưỡng tin cậy chuẩn (0.8)
    cac_dong_canh_bao = lay_canh_bao_ocr(ket_qua_da_sap_xep, NGUONG_TIN_CAY_OCR)
    print(
        f"lay_canh_bao_ocr (ngưỡng {NGUONG_TIN_CAY_OCR}): "
        f"{len(cac_dong_canh_bao)} dòng dưới ngưỡng"
    )
    # In thử các dòng bị cảnh báo (nếu có)
    for dong in cac_dong_canh_bao[:5]:
        # Định dạng độ tin cậy; None thì ghi rõ
        diem = "None" if dong["do_tin_cay"] is None else f"{dong['do_tin_cay']:.3f}"
        # In dòng bị cảnh báo
        print(f"  - tin_cay={diem} | text={dong['text']}")

    # Kiểm tra nhanh các đầu vào lỗi theo quy ước trả None/[]
    print("ocr_anh(None) ->", ocr_anh(None))
    print("sap_xep_dong(None) ->", sap_xep_dong(None))
    print("lay_canh_bao_ocr(None) ->", lay_canh_bao_ocr(None))
