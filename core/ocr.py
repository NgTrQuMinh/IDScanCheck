# -*- coding: utf-8 -*-
"""Đọc chữ trên ảnh CCCD bằng PaddleOCR tiếng Việt và tách trường (G5, G13.04).

Gồm 5 hàm chính:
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
- tach_truong_tu_ocr(cac_dong, ten_file=""):
    - Tách 8 trường của BanGhi từ các dòng chữ OCR bằng nhãn + regex
      (G5.06, chưa dùng AI): so_cccd, ho_ten, ngay_sinh, gioi_tinh, que_quan,
      noi_thuong_tru, ngay_cap, ngay_het_han; gán nguon="ocr",
      do_tin_cay_truong theo từng trường, do_tin_cay chung = nhỏ nhất.
    - Trường không tìm thấy để None, tuyệt đối không đoán.
    - Đầu vào None/sai kiểu -> trả None; danh sách hợp lệ nhưng không tách được
      trường nào -> trả BanGhi toàn None (nguon="ocr"), không tạo ly_do.
- tach_truong_gplx(cac_dong, cau_hinh=None) (G13.04):
    - Hàm thuần tách 5 trường giấy phép lái xe từ các dòng OCR và trả dict:
      so_giay_phep, ho_ten, ngay_sinh, hang, ngay_het_han,
      truong_chua_chac, canh_bao, do_tin_cay_truong.
    - Bộ nhãn NHAN_GPLX là GIẢ ĐỊNH, chưa đối chiếu mẫu/bố cục GPLX thật;
      không khẳng định đã xác minh. Sửa nhãn tại hằng số NHAN_GPLX.
    - Trường không chắc/thiếu/sai dạng/độ tin cậy thấp -> None, ghi tên vào
      truong_chua_chac và thêm cảnh báo vào canh_bao (để nơi gọi đưa vào
      Cần xem lại); chưa nối pipeline/UI/phân loại, chưa thêm mã L14.
    - Không kiểm tra danh sách hạng chính thức và không áp quy tắc chi tiết
      cho số giấy phép; chỉ kiểm tra dạng chung, không đoán.

Lưu ý quan trọng:
- Kết quả của preprocess() từng không cải thiện OCR trên ảnh mẫu (G5.02);
  tạm thời pipeline nên đưa ẢNH GỐC vào OCR. Đọc QR vẫn luôn dùng ảnh gốc.
- Trên Windows CPU phải đặt PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False trước khi
  import paddleocr để tránh lỗi oneDNN/MKLDNN; PaddleOCR chỉ được import bên
  trong hàm khởi tạo model, không import ở top-level.
- Từ G5.06 dùng cặp model nhỏ hơn PP-OCRv6_small_det + PP-OCRv6_small_rec
  (nhanh hơn ~3,7 lần so với medium trên 3 ảnh mẫu khảo sát G5.03; đo toàn bộ
  30 ảnh ở G5.07 thấy dấu tiếng Việt vẫn sai/thiếu nhiều ở tên và địa chỉ).
- Ngưỡng đọc từ config.CAU_HINH (không hard-code trong file này).
- Kể từ 22/12/2026, dữ liệu OCR không tự lên "Chắc chắn" (cờ
  bat_ocr_tu_chac_chan = False trong CAU_HINH); phần phân loại sẽ áp dụng ở G7.

Cách chạy thử (chỉ dùng ảnh mẫu giả, vì script in nguyên văn chữ đọc được):
    .\\venv\\Scripts\\python.exe -X utf8 core\\ocr.py
Kết quả mong đợi: in cảnh báo dữ liệu, `ocr_anh: 11 dòng` (ảnh mẫu rõ),
in thử 3 dòng đầu kèm độ tin cậy và 4 đỉnh tọa độ, `sap_xep_dong: 11 dòng`,
`lay_canh_bao_ocr (ngưỡng 0.8): ... dòng dưới ngưỡng`, in 8 trường tách được
từ ảnh mẫu (nguon=ocr), rồi các dòng kiểm tra đầu vào lỗi đều trả None/[].
"""

import math
import os
import re
import statistics
import sys
import unicodedata
from datetime import date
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
from core.models import BanGhi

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
        # G5.06: chỉ định rõ cặp model nhỏ; truyền model name thì PaddleOCR bỏ qua `lang`
        # (nên không truyền lang để tránh cảnh báo "lang and ocr_version will be ignored")
        # Model phát hiện vùng chữ bản small (nhanh hơn medium ~3,7 lần)
        text_detection_model_name="PP-OCRv6_small_det",
        # Model nhận dạng chữ bản small (đổi từ medium ở G5.06; xem kết quả G5.07)
        text_recognition_model_name="PP-OCRv6_small_rec",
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


# G5.06: danh sách 8 trường của BanGhi cần tách từ văn bản OCR
TRUONG_OCR = (
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
    "ngay_het_han",
)

# Từ điển mẫu nhãn in trên thẻ (viết KHÔNG DẤU, chữ thường) cho từng trường.
# Mỗi trường có nhiều mẫu: tiếng Việt, tiếng Anh in kèm trên thẻ và vài dạng OCR hay gặp.
_MAU_NHAN = {
    # "Họ và tên", "Họ tên", "Full name" (OCR có thể đọc "H và tên", "Ho va ten"...)
    "ho_ten": (
        r"\bh\s*(?:o\s*)?va\s*ten\b",
        r"\bho\s*ten\b",
        r"\bfull\s*name\b",
    ),
    # "Ngày sinh", "Date of birth"
    "ngay_sinh": (
        r"\bngay\s*sinh\b",
        r"\bdate\s*of\s*birth\b",
    ),
    # "Giới tính", "Sex" (OCR có thể đọc "Giói tính")
    "gioi_tinh": (
        r"\bgioi\s*tinh\b",
        r"\bsex\b",
    ),
    # "Quê quán", "Place of origin"
    "que_quan": (
        r"\bque\s*quan\b",
        r"\bplace\s*of\s*origin\b",
    ),
    # "Nơi thường trú", "Place of residence" (OCR có thể đọc "Nơi thưòng trú")
    "noi_thuong_tru": (
        r"\bnoi\s*thuong\s*tru\b",
        r"\bplace\s*of\s*residence\b",
    ),
    # "Ngày cấp", "Date of issue" (OCR có thể mất chữ "ấ" thành "Ngày cp")
    "ngay_cap": (
        r"\bngay\s*c[a-z]*p\b",
        r"\bdate\s*of\s*issue\b",
    ),
    # "Có giá trị đến", "Ngày hết hạn", "Date of expiry"
    "ngay_het_han": (
        r"\bco\s*gia\s*tri\s*den\b",
        r"\bco\s*gia\s*tr[a-z]*\s*d[a-z]*n\b",
        r"\bngay\s*het\s*han\b",
        r"\bdate\s*of\s*expiry\b",
    ),
}

# Các mẫu dòng đánh dấu/mẫu giả/tên thẻ: gặp thì dừng gom dòng tiếp theo
_MAU_DUNG_GOM = (
    r"^\s*mau\s*gia\b",
    r"\bthu\s*nghiem\b",
    r"\bcong\s*hoa\b",
    r"\bcan\s*cuoc\b",
    r"\bquoc\s*tich\b",
    r"\bnationality\b",
    # Tiêu đề mặt sau/mặt trước khi ảnh gồm cả hai mặt thẻ
    r"\bmat\s*sau\b",
    r"\bmat\s*truoc\b",
    # Nhãn khác trên mặt sau thẻ, không thuộc địa chỉ
    r"\bdac\s*diem\s*nhan\s*dang\b",
)

# Các mẫu nhãn được ưu tiên khi một trường có nhiều cách viết trên thẻ
_MAU_NHAN_UU_TIEN = {
    # Ưu tiên "Có giá trị đến / Date of expiry" hơn "Ngày hết hạn"
    "ngay_het_han": (
        r"\bco\s*gia\s*tri\s*den\b",
        r"\bco\s*gia\s*tr[a-z]*\s*d[a-z]*n\b",
        r"\bdate\s*of\s*expiry\b",
    ),
}

# Các trường có giá trị là ngày (cần tách bằng regex ngày)
_TRUONG_NGAY = ("ngay_sinh", "ngay_cap", "ngay_het_han")

# Các trường có thể xuống dòng (cần gom thêm dòng tiếp theo không có nhãn)
_TRUONG_NHIEU_DONG = ("que_quan", "noi_thuong_tru")

# G13.04: 5 trường giấy phép lái xe cần tách (thứ tự cố định trong kết quả)
TRUONG_GPLX = (
    "so_giay_phep",
    "ho_ten",
    "ngay_sinh",
    "hang",
    "ngay_het_han",
)

# BỘ NHÃN GPLX - đã rà theo mẫu GPLX 2025 công khai (Số/No, Họ tên/Full name,
# Ngày sinh/Date of birth, Hạng/Class, Ngày hết hạn/Expiration date) và mẫu cũ.
# Mỗi trường có nhiều mẫu regex trên chuỗi đã bỏ dấu, chữ thường.
# Mẫu ngắn dễ trùng chữ trong giá trị được neo đầu dòng hoặc đòi dấu ':'/'.'.
NHAN_GPLX = {
    # Số giấy phép / số GPLX / Số/No / No. / License No.
    "so_giay_phep": (
        # "Số/No", "Số /No", "Số/N0" (OCR đôi khi đọc nhầm o thành 0)
        r"\bso\s*/?\s*n[o0]\b\.?",
        # "Số GPLX"
        r"\bso\s*gplx\b\.?",
        # "Số giấy phép", "Số giấy phép lái xe" (chấp nhận OCR mất chữ trong "giấy")
        r"\bso\s*g[a-z]*y\s*ph[a-z]*p(?:\s*l[a-z]*i\s*x[a-z]*)?\b\.?",
        # "Số bằng lái", "Số bằng lái xe"
        r"\bso\s*bang(?:\s*lai(?:\s*xe)?)?\b\.?",
        # "License No", "License Number"
        r"\blicense\s*(?:no\b\.?|number\b)",
        # "License:" đứng đầu dòng
        r"^\s*license\b(?=\s*[:.]|$)",
        # "No." / "No:" đứng đầu dòng
        r"^\s*no\b(?=\s*[:.]|$)",
        # "Số:" / "Số." đứng đầu dòng
        r"^\s*so\b(?=\s*[:.]|$)",
    ),
    # Họ tên / họ và tên / Full name / Name
    "ho_ten": (
        r"\bho\s*(?:va\s*)?ten\b",
        r"\bfull\s*name\b",
        r"^\s*name\b",
    ),
    # Ngày sinh / Date of birth / DOB
    "ngay_sinh": (
        r"\bngay\s*sinh\b",
        r"\bdate\s*of\s*birth\b",
        r"\bbirth\s*date\b",
        r"^\s*dob\b",
    ),
    # Hạng / hạng GPLX / Class / Category
    "hang": (
        r"^\s*hang\b(?:\s*(?:gplx|giay\s*phep(?:\s*lai\s*xe)?))?",
        r"\bclass\b",
        r"\bcategory\b",
    ),
    # Ngày hết hạn / có giá trị đến / Expiry - Expiration date / Valid until
    "ngay_het_han": (
        r"\bngay\s*h[a-z]*t\s*[/\-]?\s*h[a-z]*n\b",
        r"\bhet\s*han\b",
        r"\bco\s*gia\s*tri\s*den\b",
        r"\bdate\s*of\s*expir(?:y|ation)\b",
        r"\bexpir(?:y|ation)\s*date\b",
        r"\bexpiry\b",
        r"\bexpires?\b",
        r"\bvalid\s*until\b",
        r"\bvalid\s*to\b",
        r"\bvalid\s*thru\b",
    ),
}

# Tên tiếng Việt của 5 trường GPLX dùng trong cảnh báo dễ đọc
NHAN_TIENG_VIET_GPLX = {
    "so_giay_phep": "Số giấy phép",
    "ho_ten": "Họ tên",
    "ngay_sinh": "Ngày sinh",
    "hang": "Hạng",
    "ngay_het_han": "Ngày hết hạn",
}


# Hàm bỏ dấu tiếng Việt, đổi Đ -> D, trả chữ thường nhưng GIỮ NGUYÊN ĐỘ DÀI chuỗi
def _bo_dau_giu_do_dai(chuoi):
    """Trả chuỗi đã bỏ dấu, chữ thường, cùng độ dài để cắt đúng vị trí trên chuỗi gốc."""
    # Chuẩn hóa NFC trước để mỗi ký tự tiếng Việt là 1 ký tự (không bị tách dấu rời)
    chuoi_nfc = unicodedata.normalize("NFC", str(chuoi))
    # Danh sách ký tự sau khi bỏ dấu
    ket_qua = []
    # Xử lý từng ký tự
    for ky_tu in chuoi_nfc:
        # Đ/đ không tách dấu được bằng NFD nên đổi thẳng sang d
        if ky_tu in ("đ", "Đ"):
            # Thêm d thường (1 ký tự, giữ độ dài)
            ket_qua.append("d")
            # Sang ký tự tiếp theo
            continue
        # Tách dấu bằng NFD rồi lấy ký tự gốc đầu tiên
        tach_dau = unicodedata.normalize("NFD", ky_tu)
        # Ký tự gốc là phần tử đầu (nếu rỗng thì giữ ký tự ban đầu)
        goc = tach_dau[0] if tach_dau else ky_tu
        # Đổi sang chữ thường và thêm vào kết quả
        ket_qua.append(goc.lower())
    # Ghép lại thành chuỗi không dấu, cùng độ dài với chuỗi NFC ban đầu
    return "".join(ket_qua)


# Hàm tìm nhãn của một trường trên dòng đã bỏ dấu; ưu tiên lần xuất hiện cuối (gần giá trị)
def _tim_nhan(chuoi_khong_dau, ten_truong):
    """Trả match của nhãn gần cuối dòng (thường là nhãn tiếng Anh) hoặc None."""
    # Match tốt nhất tìm được
    match_tot_nhat = None
    # Duyệt các mẫu nhãn của trường
    for mau in _MAU_NHAN.get(ten_truong, ()):
        # Tìm mọi lần xuất hiện mẫu trên dòng đã bỏ dấu
        for match in re.finditer(mau, chuoi_khong_dau):
            # Nếu chưa có hoặc match này bắt đầu muộn hơn (gần phần giá trị hơn)
            if match_tot_nhat is None or match.start() > match_tot_nhat.start():
                # Ghi nhận match tốt hơn
                match_tot_nhat = match
    # Trả match tìm được (hoặc None)
    return match_tot_nhat


# Hàm tìm nhãn ưu tiên của trường (ví dụ "Có giá trị đến / Date of expiry")
def _tim_nhan_uu_tien(chuoi_khong_dau, ten_truong):
    """Trả match nhãn ưu tiên gần cuối dòng; không có thì dùng _tim_nhan."""
    # Match tốt nhất trong nhóm mẫu ưu tiên
    match_tot_nhat = None
    # Duyệt các mẫu ưu tiên của trường
    for mau in _MAU_NHAN_UU_TIEN.get(ten_truong, ()):
        # Tìm mọi lần xuất hiện mẫu trên dòng đã bỏ dấu
        for match in re.finditer(mau, chuoi_khong_dau):
            # Ưu tiên lần xuất hiện gần cuối dòng (gần giá trị hơn)
            if match_tot_nhat is None or match.start() > match_tot_nhat.start():
                # Ghi nhận match tốt hơn
                match_tot_nhat = match
    # Có nhãn ưu tiên thì trả ngay
    if match_tot_nhat is not None:
        # Trả match ưu tiên
        return match_tot_nhat
    # Không có nhãn ưu tiên thì dùng cách tìm nhãn thông thường
    return _tim_nhan(chuoi_khong_dau, ten_truong)


# Hàm lấy phần giá trị sau nhãn trên cùng dòng (từ sau dấu hai chấm nếu có)
def _phan_sau_nhan(chuoi_goc, match_nhan):
    """Trả phần chuỗi sau nhãn (ưu tiên sau dấu ':'); không sửa chuỗi gốc."""
    # Vị trí ngay sau nhãn
    vi_tri = match_nhan.end()
    # Tìm dấu hai chấm từ sau nhãn đến hết dòng
    vi_tri_hai_cham = chuoi_goc.find(":", vi_tri)
    # Nếu có dấu hai chấm thì giá trị bắt đầu sau nó
    if vi_tri_hai_cham != -1:
        # Lấy phần sau dấu hai chấm
        phan = chuoi_goc[vi_tri_hai_cham + 1 :]
    # Không có dấu hai chấm thì lấy ngay sau nhãn
    else:
        # Lấy phần sau vị trí kết thúc nhãn
        phan = chuoi_goc[vi_tri:]
    # Bỏ khoảng trắng và dấu phân cách thừa ở đầu/cuối
    return phan.strip(" \t:;/-")


# Hàm tách ngày dạng dd/mm/yyyy (chấp nhận -, ., ddmmyyyy) từ một chuỗi
def _tach_ngay(chuoi):
    """Trả ngày đã đưa về dd/mm/yyyy nếu tìm thấy mẫu ngày; không thấy trả None."""
    # Tìm ngày có phân cách /, -, . (cho phép khoảng trắng quanh phân cách)
    match = re.search(
        r"(?<!\d)(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4})(?!\d)", chuoi
    )
    # Nếu tìm thấy thì đưa ngày/tháng về 2 chữ số
    if match:
        # Lấy 3 nhóm ngày, tháng, năm
        ngay, thang, nam = match.groups()
        # Ghép lại thành dd/mm/yyyy
        return f"{int(ngay):02d}/{int(thang):02d}/{nam}"
    # Dự phòng: dạng 8 chữ số liền ddmmyyyy
    match = re.search(r"(?<!\d)(\d{2})(\d{2})(\d{4})(?!\d)", chuoi)
    # Nếu đúng mẫu 8 chữ số thì chèn dấu /
    if match:
        # Trả về dd/mm/yyyy
        return f"{match.group(1)}/{match.group(2)}/{match.group(3)}"
    # Không tìm thấy ngày hợp lệ theo mẫu nào
    return None


# Mẫu ngày đứng ngay đầu chuỗi (dùng để bỏ tiền tố ngày bị dính vào địa chỉ)
_RE_NGAY_DAU = re.compile(
    r"^\s*(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4})(?!\d)"
)
# Mẫu ngày 8 chữ số liền đứng ngay đầu chuỗi
_RE_NGAY_LIEN_DAU = re.compile(r"^\s*(\d{2})(\d{2})(\d{4})(?!\d)")


# Hàm tách ngày nếu chuỗi BẮT ĐẦU bằng ngày (không tìm ở giữa chuỗi)
def _tach_ngay_dau(chuoi):
    """Trả ngày dd/mm/yyyy nếu chuỗi bắt đầu bằng ngày; không có trả None."""
    # Ưu tiên dạng có phân cách /, -, .
    match = _RE_NGAY_DAU.match(chuoi)
    # Có dạng có phân cách
    if match:
        # Lấy ngày, tháng, năm
        ngay, thang, nam = match.groups()
        # Trả ngày chuẩn hóa 2 chữ số ngày/tháng
        return f"{int(ngay):02d}/{int(thang):02d}/{nam}"
    # Thử dạng 8 chữ số liền ddmmyyyy
    match = _RE_NGAY_LIEN_DAU.match(chuoi)
    # Có dạng liền
    if match:
        # Trả ngày chuẩn hóa
        return f"{match.group(1)}/{match.group(2)}/{match.group(3)}"
    # Không có ngày ở đầu chuỗi
    return None


# Hàm bỏ tiền tố ngày nếu chuỗi bắt đầu bằng ngày (kèm dấu phân cách thừa)
def _bo_tien_to_ngay(chuoi):
    """Bỏ cụm ngày dính ở đầu chuỗi; không có thì trả lại chuỗi đã bỏ khoảng trắng."""
    # Tìm ngày ở đầu chuỗi
    match = _RE_NGAY_DAU.match(chuoi) or _RE_NGAY_LIEN_DAU.match(chuoi)
    # Không có tiền tố ngày thì giữ nguyên nội dung
    if match is None:
        # Trả chuỗi đã bỏ khoảng trắng hai đầu
        return chuoi.strip()
    # Cắt phần sau ngày và bỏ dấu phân cách/khoảng trắng còn sót
    return chuoi[match.end() :].lstrip(" \t.,;:/-")


# Hàm lấy phần sau một vị trí, ưu tiên sau dấu hai chấm trong khoảng cho trước
def _khoang_sau_nhan(chuoi_goc, vi_tri_bat_dau, vi_tri_ket_thuc=None):
    """Trả phần sau nhãn trong khoảng [bat_dau, ket_thuc), ưu tiên sau dấu ':'."""
    # Không có giới hạn cuối thì lấy đến hết dòng
    if vi_tri_ket_thuc is None:
        # Lấy hết phần còn lại
        vi_tri_ket_thuc = len(chuoi_goc)
    # Đoạn nằm sau nhãn trong khoảng cho phép
    doan = chuoi_goc[vi_tri_bat_dau:vi_tri_ket_thuc]
    # Tìm dấu hai chấm trong đoạn
    vi_tri_hai_cham = doan.find(":")
    # Có dấu hai chấm thì giá trị bắt đầu sau nó
    if vi_tri_hai_cham != -1:
        # Cắt phần sau dấu hai chấm
        doan = doan[vi_tri_hai_cham + 1 :]
    # Bỏ khoảng trắng và dấu phân cách thừa ở hai đầu
    return doan.strip(" \t:;/-")


# Hàm tìm vị trí sớm nhất của nhãn trường khác sau một vị trí
def _vi_tri_nhan_khac(chuoi_khong_dau, ten_truong, bat_dau):
    """Trả vị trí bắt đầu sớm nhất của nhãn trường khác sau bat_dau, hoặc None."""
    # Vị trí nhãn khác sớm nhất tìm được
    vi_tri_som_nhat = None
    # Duyệt nhãn của tất cả các trường
    for truong_khac in _MAU_NHAN:
        # Bỏ qua nhãn của chính trường đang tách
        if truong_khac == ten_truong:
            # Sang trường khác
            continue
        # Duyệt các mẫu nhãn của trường khác
        for mau in _MAU_NHAN[truong_khac]:
            # Tìm mọi lần xuất hiện trên dòng
            for match in re.finditer(mau, chuoi_khong_dau):
                # Bỏ qua nhãn nằm trước vị trí bắt đầu
                if match.start() < bat_dau:
                    # Xét match tiếp theo
                    continue
                # Cập nhật vị trí sớm nhất
                if vi_tri_som_nhat is None or match.start() < vi_tri_som_nhat:
                    # Ghi nhận vị trí
                    vi_tri_som_nhat = match.start()
    # Trả vị trí tìm được (hoặc None)
    return vi_tri_som_nhat


# Hàm lấy phần giá trị trên dòng nhãn của trường nhiều dòng, không lấn nhãn khác
def _phan_gia_tri_nhieu_dong(
    chuoi_goc, chuoi_khong_dau, ten_truong, match_nhan, bo_tien_to=True
):
    """Trả phần giá trị sau nhãn trên dòng; cắt trước nhãn khác và bỏ tiền tố ngày."""
    # Vị trí nhãn trường khác nếu có sau nhãn hiện tại
    vi_tri_ket_thuc = _vi_tri_nhan_khac(chuoi_khong_dau, ten_truong, match_nhan.end())
    # Giới hạn cuối của phần giá trị trên dòng
    gioi_han = len(chuoi_goc) if vi_tri_ket_thuc is None else vi_tri_ket_thuc
    # Tìm dấu hai chấm trước nhãn khác
    vi_tri_hai_cham = chuoi_goc.find(":", match_nhan.end(), gioi_han)
    # Có dấu hai chấm trước nhãn khác thì lấy phần sau nó, cắt tại nhãn khác
    if vi_tri_hai_cham != -1:
        # Phần giá trị của trường trên dòng này
        phan = chuoi_goc[vi_tri_hai_cham + 1 : gioi_han]
    # Không có dấu hai chấm trước nhãn khác
    else:
        # Có thể hai nhãn đứng chung trước một dấu hai chấm (giá trị dùng chung)
        vi_tri_hai_cham_sau = chuoi_goc.find(":", match_nhan.end())
        # Có dấu hai chấm sau nhãn khác thì giá trị chung bắt đầu sau nó
        if vi_tri_hai_cham_sau != -1:
            # Lấy phần sau dấu hai chấm đến hết dòng
            phan = chuoi_goc[vi_tri_hai_cham_sau + 1 :]
        # Không có dấu hai chấm nào thì lấy phần sau nhãn đến trước nhãn khác
        else:
            # Phần sau nhãn trong giới hạn
            phan = chuoi_goc[match_nhan.end() : gioi_han]
    # Bỏ khoảng trắng và dấu phân cách thừa
    phan = phan.strip(" \t:;/-")
    # Bỏ tiền tố ngày bị dính vào đầu giá trị nếu cần
    if bo_tien_to:
        # Bỏ ngày ở đầu và dấu phân cách theo sau
        phan = _bo_tien_to_ngay(phan)
    # Trả phần giá trị
    return phan


# Hàm kiểm tra dòng chỉ chứa một ngày (dùng để dừng gom địa chỉ)
def _la_dong_chi_ngay(chuoi_khong_dau):
    """Trả True nếu cả dòng (bỏ khoảng trắng/dấu câu) chỉ là một ngày."""
    # Bỏ khoảng trắng và dấu câu ở hai đầu
    sach = chuoi_khong_dau.strip().strip(".,;:- ")
    # Dòng rỗng thì không phải dòng ngày
    if not sach:
        # Trả False
        return False
    # Bỏ ngày ở đầu; còn lại rỗng nghĩa là cả dòng chỉ có ngày
    return _bo_tien_to_ngay(sach) == ""


# Hàm kiểm tra dòng giống MRZ (nhiều dấu '<' hoặc chuỗi chữ-số dài liền)
def _la_dong_giong_mrz(chuoi_khong_dau):
    """Trả True nếu dòng giống MRZ để dừng gom địa chỉ."""
    # Nhiều dấu '<' là dấu hiệu MRZ
    if chuoi_khong_dau.count("<") >= 2:
        # Dừng gom
        return True
    # Chuỗi chữ-số dài liền không khoảng trắng cũng thường là MRZ
    for match in re.finditer(r"[a-z0-9]{16,}", chuoi_khong_dau):
        # Chuỗi ứng viên
        token = match.group(0)
        # Cần có cả chữ và số để tránh nhầm từ/địa chỉ dài thuần chữ
        if any(ky_tu.isalpha() for ky_tu in token) and any(
            ky_tu.isdigit() for ky_tu in token
        ):
            # Dừng gom
            return True
    # Không giống MRZ
    return False


# Hàm tách giới tính Nam/Nữ từ phần giá trị sau nhãn (so khớp không dấu)
def _tach_gioi_tinh(chuoi):
    """Trả 'Nam' hoặc 'Nữ' nếu nhận ra từ rõ ràng; không nhận ra trả None."""
    # Bỏ dấu chuỗi giá trị để so khớp được cả "Nũ", "Nữ", "Nu"
    chuoi_khong_dau = _bo_dau_giu_do_dai(chuoi)
    # Tìm từ nam hoặc nu đứng riêng (không nằm giữa từ khác)
    match = re.search(r"(?<![a-z])(nam|nu)(?![a-z])", chuoi_khong_dau)
    # Không tìm thấy thì để trống, không đoán
    if not match:
        return None
    # nam -> Nam
    if match.group(1) == "nam":
        return "Nam"
    # nu -> Nữ (dạng không dấu của Nữ/Nũ)
    return "Nữ"


# Hàm lấy độ tin cậy an toàn của một dòng đã lọc
def _diem_dong_an_toan(dong):
    """Trả float độ tin cậy hoặc None nếu dòng thiếu/sai kiểu."""
    # Đọc khóa do_tin_cay rồi kiểm tra hợp lệ
    return _diem_tin_cay_an_toan(dong.get("do_tin_cay"))


# Hàm gộp độ tin cậy của nhiều dòng: có dòng None thì coi cả trường là None
def _gop_diem_nhieu_dong(cac_diem):
    """Trả độ tin cậy nhỏ nhất; nếu có None hoặc danh sách rỗng thì trả None."""
    # Không có dòng nào thì không có độ tin cậy
    if not cac_diem:
        return None
    # Chỉ cần một dòng thiếu tin cậy thì cả trường coi như chưa chắc
    if any(diem is None for diem in cac_diem):
        return None
    # Trả độ tin cậy nhỏ nhất (thận trọng)
    return min(cac_diem)


# Hàm tách số CCCD: tìm đúng dãy 12 chữ số (ưu tiên phần sau dấu hai chấm của nhãn Số/No.)
def _tach_so_cccd(cac_dong):
    """Trả (chuoi_12_so, do_tin_cay) hoặc (None, None) nếu không tìm thấy."""
    # Duyệt các dòng theo thứ tự đã sắp xếp
    for dong in cac_dong:
        # Văn bản gốc của dòng (đã chuẩn hóa NFC và bỏ khoảng trắng hai đầu)
        van_ban = dong["text"]
        # Ưu tiên phần sau dấu hai chấm (dòng "Số / No.: 001088245328")
        if ":" in van_ban:
            # Lấy phần sau dấu hai chấm đầu tiên
            phan_sau = van_ban.split(":", 1)[1]
            # Chỉ bỏ khoảng trắng và dấu chấm theo quy tắc chuẩn hóa số CCCD
            phan_sach = re.sub(r"[\s.]", "", phan_sau)
            # Tìm đúng 12 chữ số ở đầu phần giá trị
            match = re.match(r"^(\d{12})(?!\d)", phan_sach)
            # Nếu đủ 12 chữ số thì trả luôn
            if match:
                # Trả số CCCD và độ tin cậy của dòng chứa nó
                return match.group(1), _diem_dong_an_toan(dong)
        # Dự phòng: tìm dãy 12 chữ số liền nhau ở bất kỳ đâu trên dòng
        match = re.search(r"(?<!\d)(\d{12})(?!\d)", van_ban)
        # Nếu tìm thấy thì trả số CCCD và độ tin cậy của dòng
        if match:
            # Trả về kết quả
            return match.group(1), _diem_dong_an_toan(dong)
    # Không tìm thấy dãy 12 chữ số nào
    return None, None


# Hàm kiểm tra một dòng có phải nhãn của trường nào khác / dòng đánh dấu cần dừng gom không
def _la_dong_dung_gom(chuoi_khong_dau):
    """Trả True nếu dòng là nhãn trường khác, tiêu đề hoặc dòng đánh dấu mẫu giả."""
    # Dừng nếu dòng khớp mẫu đánh dấu/tiêu đề
    for mau in _MAU_DUNG_GOM:
        # Nếu khớp thì dừng gom
        if re.search(mau, chuoi_khong_dau):
            return True
    # Dừng nếu dòng giống MRZ (nhiều dấu '<' hoặc chuỗi chữ-số dài liền)
    if _la_dong_giong_mrz(chuoi_khong_dau):
        # Dừng gom
        return True
    # Dừng nếu dòng chỉ chứa một ngày (ngày bị tách dòng riêng)
    if _la_dong_chi_ngay(chuoi_khong_dau):
        # Dừng gom
        return True
    # Dừng nếu dòng chứa nhãn của bất kỳ trường nào
    for ten_truong in _MAU_NHAN:
        # Có nhãn nào trên dòng không
        if _tim_nhan(chuoi_khong_dau, ten_truong) is not None:
            return True
    # Không phải dòng cần dừng
    return False


# Hàm lấy ngày dính ở đầu giá trị của trường nhiều dòng trên cùng dòng (cho ngày hết hạn)
def _tim_ngay_dau_gia_tri_khac(chuoi_goc, chuoi_khong_dau):
    """Trả ngày nếu vùng giá trị của trường nhiều dòng khác bắt đầu bằng ngày."""
    # Duyệt các trường nhiều dòng có thể bị dính ngày hết hạn
    for truong_khac in _TRUONG_NHIEU_DONG:
        # Tìm nhãn của trường khác trên dòng
        match_khac = _tim_nhan(chuoi_khong_dau, truong_khac)
        # Không có nhãn thì xét trường khác
        if match_khac is None:
            # Sang trường tiếp theo
            continue
        # Lấy phần giá trị gốc (chưa bỏ tiền tố ngày) của trường khác
        phan_khac = _phan_gia_tri_nhieu_dong(
            chuoi_goc, chuoi_khong_dau, truong_khac, match_khac, bo_tien_to=False
        )
        # Kiểm tra ngày ở ngay đầu phần giá trị
        ngay = _tach_ngay_dau(phan_khac)
        # Có ngày ở đầu thì trả về
        if ngay is not None:
            # Trả ngày tìm được
            return ngay
    # Không tìm thấy ngày ở đầu giá trị trường khác
    return None


# Hàm tách một trường theo nhãn (dùng chung cho các trường trừ so_cccd)
def _tach_truong_theo_nhan(cac_dong, ten_truong):
    """Trả (gia_tri, do_tin_cay) của trường; không tìm thấy trả (None, None)."""
    # Duyệt từng dòng theo thứ tự đọc
    for vi_tri_dong, dong in enumerate(cac_dong):
        # Chuỗi gốc đã chuẩn hóa NFC
        chuoi_goc = dong["text"]
        # Chuỗi bỏ dấu cùng độ dài để tìm nhãn
        chuoi_khong_dau = _bo_dau_giu_do_dai(chuoi_goc)
        # Tìm nhãn của trường trên dòng này (ưu tiên nhãn chuẩn như "Có giá trị đến")
        match_nhan = _tim_nhan_uu_tien(chuoi_khong_dau, ten_truong)
        # Không có nhãn thì xét dòng tiếp theo
        if match_nhan is None:
            continue
        # Lấy phần giá trị nằm sau nhãn trên cùng dòng
        phan_gia_tri = _phan_sau_nhan(chuoi_goc, match_nhan)

        # Các trường ngày: tách bằng regex ngày
        if ten_truong in _TRUONG_NGAY:
            # Ngày hết hạn: ưu tiên vùng sau nhãn "Có giá trị đến / Date of expiry"
            if ten_truong == "ngay_het_han":
                # Cắt vùng giá trị tại nhãn trường khác nếu có trên cùng dòng
                vi_tri_ket_thuc = _vi_tri_nhan_khac(
                    chuoi_khong_dau, ten_truong, match_nhan.end()
                )
                # Tìm ngày trong vùng ưu tiên sau nhãn
                phan_uu_tien = _khoang_sau_nhan(
                    chuoi_goc, match_nhan.end(), vi_tri_ket_thuc
                )
                # Tách ngày trong vùng ưu tiên
                gia_tri = _tach_ngay(phan_uu_tien)
                # Không thấy thì thử toàn bộ phần sau nhãn trên dòng
                if gia_tri is None:
                    # Phần còn lại sau nhãn đến hết dòng
                    phan_con_lai = _khoang_sau_nhan(chuoi_goc, match_nhan.end())
                    # Tách ngày trong phần còn lại
                    gia_tri = _tach_ngay(phan_con_lai)
                # Dòng có cả nhãn địa chỉ và nhãn ngày hết hạn: ngày có thể bị dính
                # vào đầu giá trị địa chỉ (do bố cục/OCR gộp dòng)
                if gia_tri is None:
                    # Tìm ngày ở đầu giá trị của trường nhiều dòng khác trên dòng
                    gia_tri = _tim_ngay_dau_gia_tri_khac(chuoi_goc, chuoi_khong_dau)
                # Tìm thấy thì trả kèm độ tin cậy của dòng
                if gia_tri is not None:
                    # Trả kết quả
                    return gia_tri, _diem_dong_an_toan(dong)
                # Không có ngày trên dòng này thì xét dòng khác (không đoán)
                continue
            # Các trường ngày còn lại: tìm ngày trong phần giá trị sau nhãn
            gia_tri = _tach_ngay(phan_gia_tri)
            # Tìm thấy thì trả kèm độ tin cậy của dòng
            if gia_tri is not None:
                # Trả kết quả
                return gia_tri, _diem_dong_an_toan(dong)
            # Không có ngày trên dòng này thì xét dòng khác (không đoán)
            continue

        # Trường giới tính: tách Nam/Nữ
        if ten_truong == "gioi_tinh":
            # Nhận dạng giới tính từ phần giá trị
            gia_tri = _tach_gioi_tinh(phan_gia_tri)
            # Tìm thấy thì trả kèm độ tin cậy
            if gia_tri is not None:
                # Trả kết quả
                return gia_tri, _diem_dong_an_toan(dong)
            # Không nhận ra thì xét dòng khác
            continue

        # Các trường có thể xuống dòng: gom thêm dòng tiếp theo không có nhãn
        if ten_truong in _TRUONG_NHIEU_DONG:
            # Lấy giá trị trên dòng nhãn, không lấn nhãn khác và bỏ tiền tố ngày
            phan_gia_tri = _phan_gia_tri_nhieu_dong(
                chuoi_goc, chuoi_khong_dau, ten_truong, match_nhan
            )
            # Danh sách các mảnh chữ của trường
            cac_manh = []
            # Thêm phần trên dòng nhãn nếu có
            if phan_gia_tri:
                # Thêm mảnh đầu tiên
                cac_manh.append(phan_gia_tri)
            # Danh sách độ tin cậy của các dòng thuộc trường
            cac_diem = [_diem_dong_an_toan(dong)]
            # Xét các dòng kế tiếp
            for dong_sau in cac_dong[vi_tri_dong + 1 :]:
                # Chuỗi không dấu của dòng sau
                sau_khong_dau = _bo_dau_giu_do_dai(dong_sau["text"])
                # Gặp nhãn trường khác/tiêu đề/ngày/MRZ thì dừng gom
                if _la_dong_dung_gom(sau_khong_dau):
                    break
                # Bỏ tiền tố ngày nếu dòng sau bị dính ngày ở đầu
                manh_sau = _bo_tien_to_ngay(dong_sau["text"])
                # Không còn nội dung địa chỉ thì dừng gom
                if not manh_sau:
                    break
                # Gom dòng tiếp theo vào giá trị của trường
                cac_manh.append(manh_sau)
                # Ghi thêm độ tin cậy của dòng tiếp theo
                cac_diem.append(_diem_dong_an_toan(dong_sau))
            # Nối các mảnh bằng một dấu cách
            gia_tri = " ".join(cac_manh).strip()
            # Có giá trị thì trả kèm độ tin cậy nhỏ nhất
            if gia_tri:
                # Trả kết quả
                return gia_tri, _gop_diem_nhieu_dong(cac_diem)
            # Không có chữ nào thì xét dòng khác
            continue

        # Các trường còn lại (họ tên): lấy giá trị trên cùng dòng
        if phan_gia_tri:
            # Trả giá trị và độ tin cậy của dòng
            return phan_gia_tri, _diem_dong_an_toan(dong)
    # Không tìm thấy nhãn/giá trị nào
    return None, None


# G5.06: tách các trường CCCD từ danh sách dòng OCR bằng nhãn + regex (chưa dùng AI)
def tach_truong_tu_ocr(cac_dong, ten_file=""):
    """Tách trường từ dòng OCR, trả BanGhi (nguon='ocr'); đầu vào lỗi trả None."""
    # None là đầu vào lỗi (không phải danh sách rỗng hợp lệ)
    if cac_dong is None:
        # Ghi log ngắn, không ghi nội dung OCR
        cau_hinh_logger().warning("tach_truong_tu_ocr: đầu vào là None")
        # Trả None để nơi gọi biết đầu vào lỗi
        return None
    # Đầu vào phải là danh sách hoặc tuple các dòng chữ
    if not isinstance(cac_dong, (list, tuple)):
        # Ghi log cảnh báo
        cau_hinh_logger().warning("tach_truong_tu_ocr: đầu vào không phải danh sách")
        # Trả None
        return None

    # Lọc và chuẩn hóa nhẹ các dòng hợp lệ (không sửa dữ liệu gốc của nơi gọi)
    cac_dong_sach = []
    # Duyệt từng phần tử đầu vào
    for dong in cac_dong:
        # Bỏ qua phần tử không phải dict
        if not isinstance(dong, dict):
            continue
        # Lấy nội dung chữ
        chu = dong.get("text")
        # Chỉ nhận chuỗi
        if not isinstance(chu, str):
            continue
        # Chuẩn hóa NFC và bỏ khoảng trắng đầu/cuối
        chu = unicodedata.normalize("NFC", chu).strip()
        # Bỏ qua dòng rỗng
        if not chu:
            continue
        # Lưu dòng đã chuẩn hóa kèm độ tin cậy đã kiểm tra an toàn
        cac_dong_sach.append(
            {
                "text": chu,
                "do_tin_cay": _diem_tin_cay_an_toan(dong.get("do_tin_cay")),
            }
        )

    # Tên file đưa vào bản ghi; không phải chuỗi thì để rỗng
    ten_file_an_toan = ten_file if isinstance(ten_file, str) else ""
    # Tạo bản ghi mới với nguồn là OCR (các trường mặc định None)
    ban_ghi = BanGhi(ten_file=ten_file_an_toan, nguon="ocr")
    # Từ điển độ tin cậy theo từng trường (chỉ ghi trường có số hợp lệ)
    diem_truong = {}
    # Danh sách độ tin cậy của các trường đã tách được
    cac_diem_truong = []
    # Cờ đánh dấu có trường tách được nhưng thiếu độ tin cậy
    co_truong_thieu_diem = False

    # Duyệt từng trường cần tách
    for ten_truong in TRUONG_OCR:
        # Số CCCD tách bằng regex 12 chữ số riêng
        if ten_truong == "so_cccd":
            # Gọi hàm tách số CCCD
            gia_tri, do_tin_cay = _tach_so_cccd(cac_dong_sach)
        # Các trường còn lại tách theo nhãn trên thẻ
        else:
            # Gọi hàm tách theo nhãn
            gia_tri, do_tin_cay = _tach_truong_theo_nhan(cac_dong_sach, ten_truong)
        # Trường không tìm thấy thì để None (không đoán)
        if gia_tri is None:
            continue
        # Gán giá trị vào bản ghi
        setattr(ban_ghi, ten_truong, gia_tri)
        # Nếu dòng nguồn có độ tin cậy hợp lệ thì lưu theo trường
        if do_tin_cay is not None:
            # Ghi độ tin cậy của trường (làm tròn nhẹ cho gọn)
            diem_truong[ten_truong] = float(do_tin_cay)
            # Thêm vào danh sách để tính độ tin cậy chung
            cac_diem_truong.append(float(do_tin_cay))
        # Ngược lại trường đã tách nhưng không có độ tin cậy
        else:
            # Đánh dấu để độ tin cậy chung là None (chưa chắc)
            co_truong_thieu_diem = True

    # Lưu độ tin cậy theo từng trường nếu có ít nhất một trường có số hợp lệ
    ban_ghi.do_tin_cay_truong = diem_truong if diem_truong else None
    # Độ tin cậy chung = nhỏ nhất trong các trường; thiếu số/không tách được trường nào -> None
    if co_truong_thieu_diem or not cac_diem_truong:
        # Chưa chắc hoặc không có trường nào
        ban_ghi.do_tin_cay = None
    else:
        # Lấy giá trị nhỏ nhất (thận trọng)
        ban_ghi.do_tin_cay = min(cac_diem_truong)
    # Trả bản ghi; không tạo ly_do (phần phân loại làm ở G7)
    return ban_ghi


# G13.04: lấy ngưỡng tin cậy OCR cho GPLX từ tham số cau_hinh hoặc CAU_HINH
def _lay_nguong_tin_cay_gplx(cau_hinh=None):
    """Trả ngưỡng tin cậy OCR (0..1); ưu tiên cau_hinh, thiếu thì lấy CAU_HINH."""
    # Ngưỡng mặc định trong config (không hard-code số trong hàm tách)
    mac_dinh = CAU_HINH.get("nguong_tin_cay_ocr", NGUONG_TIN_CAY_OCR)
    # Chỉ dùng cau_hinh khi là dict và có khóa ngưỡng
    if isinstance(cau_hinh, dict) and "nguong_tin_cay_ocr" in cau_hinh:
        # Lấy giá trị người gọi truyền vào
        gia_tri = cau_hinh.get("nguong_tin_cay_ocr")
    # Không truyền cấu hình thì dùng mặc định của dự án
    else:
        # Gán về mặc định
        gia_tri = mac_dinh
    # Ngưỡng phải là số thực trong khoảng 0..1
    if _la_so_thuc(gia_tri) and 0 <= float(gia_tri) <= 1:
        # Trả ngưỡng hợp lệ
        return float(gia_tri)
    # Nếu tham số không hợp lệ thì thử lại mặc định
    if _la_so_thuc(mac_dinh) and 0 <= float(mac_dinh) <= 1:
        # Trả mặc định hợp lệ
        return float(mac_dinh)
    # Cuối cùng quay về hằng ngưỡng OCR của config.py
    return float(NGUONG_TIN_CAY_OCR)


# G13.04: tìm nhãn GPLX trên chuỗi đã bỏ dấu (chỉ trong phần trước dấu hai chấm)
def _tim_nhan_gplx(chuoi_khong_dau, ten_truong):
    """Trả match nhãn GPLX sớm nhất trước dấu hai chấm hoặc None nếu không thấy."""
    # Vị trí dấu hai chấm đầu tiên ngăn nhãn với giá trị trên dòng
    vi_tri_hai_cham = chuoi_khong_dau.find(":")
    # Match tốt nhất tìm được
    match_tot_nhat = None
    # Duyệt các mẫu nhãn của trường trong bộ nhãn NHAN_GPLX
    for mau in NHAN_GPLX.get(ten_truong, ()):
        # Tìm mọi lần xuất hiện mẫu trên dòng đã bỏ dấu
        for match in re.finditer(mau, chuoi_khong_dau):
            # Bỏ match nằm sau dấu hai chấm (đó là chữ nằm trong phần giá trị)
            if vi_tri_hai_cham != -1 and match.start() >= vi_tri_hai_cham:
                # Match không phải nhãn của trường
                continue
            # Chọn match bắt đầu sớm nhất (nhãn tiếng Việt đứng trước nhãn tiếng Anh)
            if match_tot_nhat is None or match.start() < match_tot_nhat.start():
                # Ghi nhận match tốt hơn
                match_tot_nhat = match
    # Trả match tìm được (hoặc None)
    return match_tot_nhat


# G13.04: kiểm tra chuỗi ngày dd/mm/yyyy có tồn tại trên lịch không
def _ngay_gplx_hop_le(gia_tri):
    """Trả True nếu gia_tri đúng dd/mm/yyyy và là ngày có thật trên lịch."""
    # Phải là chuỗi
    if not isinstance(gia_tri, str):
        # Sai kiểu thì không hợp lệ
        return False
    # Khớp đúng dạng 2 số/2 số/4 số
    match = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", gia_tri)
    # Không đúng dạng thì không hợp lệ
    if match is None:
        # Trả False
        return False
    # Đổi ngày, tháng, năm sang số nguyên
    ngay, thang, nam = int(match.group(1)), int(match.group(2)), int(match.group(3))
    # Thử tạo đối tượng date để kiểm tra lịch (năm nhuận, tháng 30/31 ngày...)
    try:
        # date sẽ ném ValueError nếu ngày không tồn tại
        date(nam, thang, ngay)
    # Ngày không có trên lịch
    except ValueError:
        # Không hợp lệ
        return False
    # Tạo date thành công thì ngày hợp lệ
    return True


# G13.04: kiểm tra dạng chung của số giấy phép (không áp quy tắc chi tiết)
def _so_giay_phep_dung_dang_gplx(gia_tri):
    """Trả True nếu số GPLX chỉ gồm chữ/số và vài dấu phân cách, có ít nhất 1 chữ số."""
    # Phải là chuỗi không rỗng
    if not isinstance(gia_tri, str) or not gia_tri.strip():
        # Rỗng hoặc sai kiểu thì không hợp lệ
        return False
    # Chỉ cho phép chữ cái, chữ số, khoảng trắng, chấm, gạch nối, gạch chéo
    if re.fullmatch(r"[A-Za-z0-9 .\-/]+", gia_tri) is None:
        # Có ký tự lạ thì không hợp lệ
        return False
    # Phải có ít nhất một chữ số (không bịa thêm quy tắc độ dài/tiền tố)
    return any(ky_tu.isdigit() for ky_tu in gia_tri)


# G13.04: kiểm tra dạng chung của họ tên (chữ, khoảng trắng, gạch nối, chấm, nháy)
def _ho_ten_dung_dang_gplx(gia_tri):
    """Trả True nếu họ tên chỉ gồm chữ cái và dấu phân cách thông thường, không có số."""
    # Phải là chuỗi không rỗng
    if not isinstance(gia_tri, str) or not gia_tri.strip():
        # Rỗng hoặc sai kiểu thì không hợp lệ
        return False
    # Mẫu: các nhóm chữ cái (kể cả tiếng Việt) ngăn bởi khoảng trắng/chấm/nháy/gạch nối
    mau = r"[^\W\d_]+(?:[ .'\-]+[^\W\d_]+)*\.?"
    # Khớp toàn bộ chuỗi; có chữ số hoặc ký tự lạ thì None
    return re.fullmatch(mau, gia_tri) is not None


# G13.04: kiểm tra dạng chung của hạng GPLX (chưa đối chiếu danh sách hạng chính thức)
def _hang_dung_dang_gplx(gia_tri):
    """Trả True nếu hạng là mã 1-4 ký tự chữ in hoa/số và có ít nhất 1 chữ cái."""
    # Phải là chuỗi không rỗng
    if not isinstance(gia_tri, str) or not gia_tri:
        # Rỗng hoặc sai kiểu thì không hợp lệ
        return False
    # Dạng chung: 1-4 ký tự chữ in hoa hoặc số (không tự bịa danh sách hạng)
    if re.fullmatch(r"[A-Z0-9]{1,4}", gia_tri) is None:
        # Sai dạng chung thì không hợp lệ
        return False
    # Phải có ít nhất một chữ cái để tránh nhận nhầm dãy số
    return any(ky_tu.isalpha() for ky_tu in gia_tri)


# G13.04: chuẩn hóa và kiểm tra dạng chung giá trị một trường GPLX
def _chuan_hoa_gia_tri_gplx(ten_truong, phan_gia_tri):
    """Trả giá trị đã chuẩn hóa hoặc None nếu rỗng/sai dạng chung."""
    # Gộp khoảng trắng liên tiếp thành một khoảng trắng và bỏ hai đầu
    gia_tri = " ".join(str(phan_gia_tri).split())
    # Bỏ dấu phân cách thừa còn sót ở đầu giá trị (ví dụ dấu chấm sau nhãn viết tắt)
    gia_tri = gia_tri.lstrip(" .:;-/")
    # Không có giá trị thì trả None
    if not gia_tri:
        # Thiếu giá trị sau nhãn
        return None
    # Hai trường ngày dùng hàm tách ngày sẵn có rồi kiểm tra lịch
    if ten_truong in ("ngay_sinh", "ngay_het_han"):
        # Tách ngày về dd/mm/yyyy (hỗ trợ /, -, ., ddmmyyyy)
        ngay = _tach_ngay(gia_tri)
        # Không tách được hoặc ngày không có trên lịch thì trả None
        if ngay is None or not _ngay_gplx_hop_le(ngay):
            # Giá trị ngày không hợp lệ
            return None
        # Trả ngày đã chuẩn hóa
        return ngay
    # Số giấy phép: chỉ kiểm tra dạng chung
    if ten_truong == "so_giay_phep":
        # Đúng dạng chung thì trả nguyên chuỗi đã gộp khoảng trắng
        if _so_giay_phep_dung_dang_gplx(gia_tri):
            # Trả giá trị
            return gia_tri
        # Sai dạng chung
        return None
    # Họ tên: chỉ kiểm tra dạng chung
    if ten_truong == "ho_ten":
        # Đúng dạng chung thì trả nguyên chuỗi (không tự đoán/sửa tên)
        if _ho_ten_dung_dang_gplx(gia_tri):
            # Trả giá trị
            return gia_tri
        # Sai dạng chung
        return None
    # Hạng: đổi chữ hoa rồi kiểm tra dạng chung
    if ten_truong == "hang":
        # Chuẩn hóa hạng sang chữ in hoa
        hang = gia_tri.upper()
        # Đúng dạng chung thì trả giá trị
        if _hang_dung_dang_gplx(hang):
            # Trả hạng đã chuẩn hóa
            return hang
        # Sai dạng chung
        return None
    # Trường không nằm trong 5 trường GPLX
    return None


# G13.04: hàm thuần tách 5 trường giấy phép lái xe từ các dòng OCR, trả dict
def tach_truong_gplx(cac_dong, cau_hinh=None):
    """Tách trường GPLX từ các dòng OCR; trường không chắc để None + truong_chua_chac.

    Kết quả dict luôn đủ khóa: so_giay_phep, ho_ten, ngay_sinh, hang,
    ngay_het_han, truong_chua_chac, canh_bao, do_tin_cay_truong.
    Không ném ngoại lệ; chưa nối pipeline/UI/phân loại, không thêm L14.
    """
    # Khởi tạo 5 trường GPLX với giá trị None (chưa chắc = None)
    ket_qua = {ten_truong: None for ten_truong in TRUONG_GPLX}
    # Danh sách tên trường chưa chắc (nơi gọi dùng để đưa vào Cần xem lại)
    truong_chua_chac = []
    # Danh sách cảnh báo tiếng Việt ngắn gọn
    canh_bao = []
    # Độ tin cậy của các trường được chấp nhận
    diem_truong = {}
    # Lấy ngưỡng tin cậy OCR từ tham số cau_hinh hoặc CAU_HINH
    nguong = _lay_nguong_tin_cay_gplx(cau_hinh)

    # Danh sách dòng đã chuẩn hóa (chỉ giữ dòng hợp lệ)
    cac_dong_sach = []
    # Kiểm tra đầu vào có phải danh sách/tuple không
    if cac_dong is None or not isinstance(cac_dong, (list, tuple)):
        # Ghi cảnh báo đầu vào sai kiểu nhưng không ném ngoại lệ
        canh_bao.append("Đầu vào không phải danh sách dòng OCR")
    # Duyệt từng phần tử khi đầu vào là danh sách/tuple
    else:
        # Xử lý từng dòng
        for dong in cac_dong:
            # Bỏ qua phần tử không phải dict
            if not isinstance(dong, dict):
                # Sang phần tử tiếp theo
                continue
            # Lấy nội dung chữ
            chu = dong.get("text")
            # Chỉ nhận chuỗi
            if not isinstance(chu, str):
                # Bỏ dòng không có chữ hợp lệ
                continue
            # Chuẩn hóa NFC và bỏ khoảng trắng hai đầu
            chu = unicodedata.normalize("NFC", chu).strip()
            # Bỏ dòng rỗng
            if not chu:
                # Sang dòng tiếp theo
                continue
            # Lưu dòng đã chuẩn hóa kèm độ tin cậy an toàn (có thể None)
            cac_dong_sach.append(
                {
                    "text": chu,
                    "do_tin_cay": _diem_tin_cay_an_toan(dong.get("do_tin_cay")),
                }
            )

    # Tách lần lượt từng trường GPLX theo thứ tự cố định
    for ten_truong in TRUONG_GPLX:
        # Tên tiếng Việt dùng cho cảnh báo
        nhan_vn = NHAN_TIENG_VIET_GPLX.get(ten_truong, ten_truong)
        # Danh sách ứng viên tìm được cho trường này
        ung_vien = []
        # Duyệt các dòng OCR đã chuẩn hóa
        for dong in cac_dong_sach:
            # Chuỗi gốc của dòng
            chuoi_goc = dong["text"]
            # Chuỗi bỏ dấu, chữ thường, cùng độ dài để tìm nhãn
            chuoi_khong_dau = _bo_dau_giu_do_dai(chuoi_goc)
            # Tìm nhãn của trường GPLX trên dòng
            match_nhan = _tim_nhan_gplx(chuoi_khong_dau, ten_truong)
            # Dòng không có nhãn thì bỏ qua
            if match_nhan is None:
                # Xét dòng tiếp theo
                continue
            # Lấy phần giá trị sau nhãn (ưu tiên sau dấu hai chấm)
            phan_gia_tri = _phan_sau_nhan(chuoi_goc, match_nhan)
            # Chuẩn hóa và kiểm tra dạng chung của giá trị
            gia_tri = _chuan_hoa_gia_tri_gplx(ten_truong, phan_gia_tri)
            # Ghi nhận ứng viên kèm độ tin cậy của dòng
            ung_vien.append({"gia_tri": gia_tri, "diem": dong["do_tin_cay"]})

        # Không tìm thấy dòng nào có nhãn của trường -> để None + chưa chắc
        if not ung_vien:
            # Thêm tên trường vào danh sách chưa chắc
            truong_chua_chac.append(ten_truong)
            # Thêm cảnh báo thiếu trường
            canh_bao.append(f"Không tìm thấy {nhan_vn} trên các dòng OCR")
            # Sang trường tiếp theo
            continue

        # Có ứng viên có độ tin cậy thiếu hoặc dưới ngưỡng
        co_diem_thap = any(
            ung_vien_item["diem"] is None or ung_vien_item["diem"] < nguong
            for ung_vien_item in ung_vien
        )
        # Có ứng viên rỗng hoặc sai dạng chung
        co_gia_tri_sai = any(ung_vien_item["gia_tri"] is None for ung_vien_item in ung_vien)
        # Tập giá trị hợp lệ khác nhau tìm được
        gia_tri_hop_le = {
            ung_vien_item["gia_tri"]
            for ung_vien_item in ung_vien
            if ung_vien_item["gia_tri"] is not None
        }

        # Có giá trị sai dạng hoặc không có giá trị hợp lệ nào -> để None + cảnh báo
        if co_gia_tri_sai or not gia_tri_hop_le:
            # Ghi trường vào danh sách chưa chắc
            truong_chua_chac.append(ten_truong)
            # Cảnh báo riêng cho từng loại trường cho dễ hiểu
            if ten_truong == "hang":
                # Ghi rõ chưa đối chiếu danh sách hạng chính thức
                canh_bao.append(
                    f"{nhan_vn} không đúng dạng chung "
                    "(chưa đối chiếu danh sách hạng chính thức) nên để trống"
                )
            # Ngày sai lịch hoặc không đúng dạng ngày
            elif ten_truong in ("ngay_sinh", "ngay_het_han"):
                # Cảnh báo ngày không hợp lệ
                canh_bao.append(f"{nhan_vn} không phải ngày hợp lệ nên để trống")
            # Các trường còn lại sai dạng chung
            else:
                # Cảnh báo dạng chung
                canh_bao.append(f"{nhan_vn} không đúng dạng chung nên để trống")
            # Sang trường tiếp theo
            continue

        # Độ tin cậy thiếu/thấp -> không chắc, để None
        if co_diem_thap:
            # Ghi trường vào danh sách chưa chắc
            truong_chua_chac.append(ten_truong)
            # Cảnh báo độ tin cậy dưới ngưỡng
            canh_bao.append(
                f"{nhan_vn} có độ tin cậy OCR dưới ngưỡng {nguong:.2f} nên để trống"
            )
            # Sang trường tiếp theo
            continue

        # Có nhiều giá trị hợp lệ khác nhau -> mâu thuẫn, không đoán
        if len(gia_tri_hop_le) > 1:
            # Ghi trường vào danh sách chưa chắc
            truong_chua_chac.append(ten_truong)
            # Cảnh báo mâu thuẫn
            canh_bao.append(f"Có nhiều giá trị khác nhau cho {nhan_vn} nên để trống")
            # Sang trường tiếp theo
            continue

        # Còn lại đúng một giá trị hợp lệ, mọi dòng đều đủ tin cậy
        gia_tri = next(iter(gia_tri_hop_le))
        # Gán giá trị vào kết quả
        ket_qua[ten_truong] = gia_tri
        # Độ tin cậy của trường = nhỏ nhất trong các dòng cùng giá trị
        diem_truong[ten_truong] = float(
            min(ung_vien_item["diem"] for ung_vien_item in ung_vien)
        )

    # Lưu danh sách trường chưa chắc
    ket_qua["truong_chua_chac"] = truong_chua_chac
    # Lưu danh sách cảnh báo
    ket_qua["canh_bao"] = canh_bao
    # Lưu độ tin cậy của các trường được chấp nhận
    ket_qua["do_tin_cay_truong"] = diem_truong
    # Trả kết quả dict
    return ket_qua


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

    # G5.06: tách trường từ các dòng đã sắp xếp và in thử (chỉ ảnh mẫu giả)
    ban_ghi = tach_truong_tu_ocr(ket_qua_da_sap_xep, ten_file=duong_dan_anh.name)
    # Nếu không tách được (đầu vào lỗi) thì thông báo
    if ban_ghi is None:
        print("tach_truong_tu_ocr: None")
    else:
        # In thông tin chung của bản ghi
        print(
            f"tach_truong_tu_ocr: nguon={ban_ghi.nguon} | "
            f"do_tin_cay={ban_ghi.do_tin_cay}"
        )
        # In từng trường đã tách (trường không tìm thấy để None)
        for ten_truong in TRUONG_OCR:
            # Lấy giá trị của trường
            gia_tri = getattr(ban_ghi, ten_truong)
            # Độ tin cậy riêng của trường (nếu có)
            diem_rieng = (ban_ghi.do_tin_cay_truong or {}).get(ten_truong)
            # Định dạng độ tin cậy
            diem_chuoi = "None" if diem_rieng is None else f"{diem_rieng:.3f}"
            # In tên trường, giá trị và độ tin cậy
            print(f"  {ten_truong}: {gia_tri!r} | tin_cay={diem_chuoi}")
        # In thử các trường hợp đầu vào lỗi/rỗng
        print("tach_truong_tu_ocr(None) ->", tach_truong_tu_ocr(None))
        print(
            "tach_truong_tu_ocr([]) -> nguon=",
            tach_truong_tu_ocr([]).nguon,
            "| so_cccd=",
            tach_truong_tu_ocr([]).so_cccd,
        )

    # Kiểm tra nhanh các đầu vào lỗi theo quy ước trả None/[]
    print("ocr_anh(None) ->", ocr_anh(None))
    print("sap_xep_dong(None) ->", sap_xep_dong(None))
    print("lay_canh_bao_ocr(None) ->", lay_canh_bao_ocr(None))
