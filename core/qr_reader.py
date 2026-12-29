# -*- coding: utf-8 -*-
"""Nhận diện, giải mã và tách dữ liệu QR trên ảnh CCCD (G3.03 + G3.04 + G3.05 + G3.06 + G3.07).

- Hàm doc_qr(anh) nhận ảnh numpy BGR (kết quả của core.image_io.doc_anh).
- Trả về tuple (chuoi_qr, ten_bien_the):
  - Đọc thành công: chuoi_qr là nội dung QR, ten_bien_the là tên biến thể đã đọc được.
  - Không đọc được hoặc gặp lỗi: trả (None, None), không bao giờ làm sập chương trình.
- Ưu tiên chuỗi QR chứa ký tự '|' (định dạng QR CCCD). Chuỗi không có '|' chỉ giữ làm
  phương án dự phòng, chỉ trả về khi đã thử hết biến thể mà không ra chuỗi có '|'.
- Lưu ý: kiểu trả về tuple này đã đổi so với mô tả G3.03 gốc (chỉ trả chuỗi hoặc None)
  để trả thêm tên biến thể phục vụ ghi log (yêu cầu của G3.04).
- Các biến thể thử lại khi ảnh gốc không đọc được (hoặc chỉ ra chuỗi không có '|'):
  phóng to 1.5x, phóng to 2x, làm nét. Các biến thể ảnh xám, CLAHE, xoay 90 độ đã thử
  nhưng không cứu được ảnh nào nên đã bỏ cho gọn (chi tiết ở docs/HUONG_DAN_G3.md).
- Khi mọi cách trên đều thất bại, thử dự phòng bằng cv2.wechat_qrcode_WeChatQRCode()
  chạy rỗng (không cần file model, không tải file, không gọi mạng).

- Các hàm tách dữ liệu (G3.05–G3.07):
  - tach_chuoi_qr(chuoi): tách chuỗi QR theo dấu '|' thành dict các trường.
  - chuyen_ngay(chuoi): đổi ngày ddmmyyyy sang dd/mm/yyyy.
  - doc_cccd_tu_qr(duong_dan): ghép đọc ảnh -> đọc QR -> tách chuỗi -> BanGhi.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 core\\qr_reader.py
"""

from datetime import datetime
import logging
import sys
from pathlib import Path

import cv2
import numpy as np
from pyzbar.pyzbar import decode

# Khi chạy trực tiếp file này (python core\\qr_reader.py), thêm thư mục gốc dự án
# vào sys.path để import được core.logger; khi được import từ main.py/app thì
# điều kiện này không chạy.
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.image_io import doc_anh
from core.logger import TEN_LOGGER, cau_hinh_logger
from core.models import BanGhi

# Ký tự đặc trưng của chuỗi QR CCCD (các trường cách nhau bằng dấu |)
KY_TU_PHAN_CACH = "|"


# Hàm giải mã QR trên MỘT ảnh, tách rõ chuỗi có '|' và chuỗi dự phòng không có '|'
def _doc_qr_tren_anh(anh):
    """Giải mã QR trên một ảnh, trả về (chuoi_co_pipe, chuoi_du_phong)."""
    # Gọi pyzbar để tìm tất cả mã QR có trong ảnh
    cac_ma = decode(anh)

    # Biến lưu chuỗi đầu tiên không có '|' để làm phương án dự phòng
    chuoi_du_phong = None

    # Duyệt từng mã QR mà pyzbar tìm được
    for ma in cac_ma:
        # Lấy dữ liệu thô (bytes) của mã QR
        du_lieu = ma.data
        # Đổi bytes sang chuỗi tiếng Việt; bỏ ký tự hỏng nếu có
        if isinstance(du_lieu, (bytes, bytearray)):
            chuoi = du_lieu.decode("utf-8", errors="ignore")
        else:
            # Trường hợp dữ liệu không phải bytes thì đổi tạm sang chuỗi
            chuoi = str(du_lieu)

        # Bỏ qua chuỗi rỗng
        if not chuoi:
            continue

        # Nếu chuỗi có '|' thì đây là chuỗi QR CCCD ưu tiên: trả về ngay
        if KY_TU_PHAN_CACH in chuoi:
            return chuoi, None

        # Chuỗi không có '|' chỉ giữ làm dự phòng (nếu chưa có dự phòng nào)
        if chuoi_du_phong is None:
            chuoi_du_phong = chuoi

    # Không có chuỗi nào chứa '|', trả về chuỗi dự phòng (có thể là None)
    return None, chuoi_du_phong


# Hàm tạo biến thể phóng to ảnh lên 1.5 lần
def _phong_to_1_5(anh):
    """Phóng to ảnh 1.5 lần để QR nhỏ dễ đọc hơn."""
    # resize với tỉ lệ 1.5, nội suy BICUBIC cho ảnh mượt
    return cv2.resize(anh, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)


# Hàm tạo biến thể phóng to ảnh lên 2 lần
def _phong_to_2_0(anh):
    """Phóng to ảnh 2 lần để QR nhỏ dễ đọc hơn."""
    # resize với tỉ lệ 2.0, nội suy BICUBIC cho ảnh mượt
    return cv2.resize(anh, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)


# Hàm tạo biến thể làm nét ảnh để QR bị mờ dễ đọc hơn
def _lam_net(anh):
    """Làm nét ảnh bằng bộ lọc kernel dạng sharpen."""
    # Kernel làm nét: giữ tâm trọng số 5, trừ 4 ô xung quanh
    kernel = np.array(
        [[0, -1, 0],
         [-1, 5, -1],
         [0, -1, 0]],
        dtype=np.float32,
    )
    # Áp kernel lên toàn ảnh để tăng độ sắc nét cạnh
    return cv2.filter2D(anh, -1, kernel)


# Danh sách biến thể theo đúng thứ tự sẽ thử, kèm tên để trả về/log
CAC_BIEN_THE = [
    ("phong_to_1_5", _phong_to_1_5),  # Phóng to 1.5 lần
    ("phong_to_2_0", _phong_to_2_0),  # Phóng to 2 lần
    ("lam_net", _lam_net),            # Làm nét ảnh
]

# Tên biến thể ghi log khi đọc QR dự phòng bằng WeChatQRCode (G14.02)
TEN_BIEN_THE_WECHAT = "wechat"


# Hàm đọc QR dự phòng bằng cv2.wechat_qrcode_WeChatQRCode() chạy rỗng
def _doc_qr_bang_wechat(anh):
    """Đọc QR bằng WeChatQRCode dự phòng, trả (chuoi_co_pipe, chuoi_du_phong).

    Gọi constructor không tham số nên không cần file model, không tải file và
    không gọi mạng (OpenCV bỏ qua mô hình CNN khi đường dẫn rỗng, chỉ chạy
    ZXing có sẵn). Thiếu module hoặc lỗi thì trả (None, None).
    """
    # Bọc try/except để lỗi OpenCV/module không làm sập quá trình đọc QR
    try:
        # Lấy lớp WeChatQRCode từ cv2; bản OpenCV không có contrib sẽ là None
        lop_wechat = getattr(cv2, "wechat_qrcode_WeChatQRCode", None)
        # Không có module thì bỏ qua dự phòng
        if lop_wechat is None:
            # Trả thất bại theo đúng quy ước
            return None, None
        # Tạo bộ đọc rỗng: không truyền đường dẫn model nào
        bo_doc = lop_wechat()
        # Gọi detectAndDecode trên ảnh gốc, trả (danh sách chuỗi, danh sách điểm)
        ket_qua = bo_doc.detectAndDecode(anh)
        # Kết quả phải là tuple/list có phần tử chuỗi đầu tiên
        if not isinstance(ket_qua, (tuple, list)) or len(ket_qua) < 1:
            # Kết quả lạ coi như không đọc được
            return None, None
        # Danh sách chuỗi QR giải mã được
        cac_chuoi = ket_qua[0]
        # Không có chuỗi nào thì thất bại
        if cac_chuoi is None:
            # Trả thất bại
            return None, None
        # Phòng khi OpenCV trả về một chuỗi đơn thay vì danh sách
        if isinstance(cac_chuoi, str):
            # Bọc thành list một phần tử để duyệt thống nhất
            cac_chuoi = [cac_chuoi]
        # Chuỗi không có '|' giữ làm dự phòng
        chuoi_du_phong = None
        # Duyệt từng chuỗi QR tìm được
        for chuoi in cac_chuoi:
            # Bỏ qua phần tử không phải chuỗi hoặc rỗng
            if not isinstance(chuoi, str) or not chuoi:
                # Xét chuỗi kế tiếp
                continue
            # Ưu tiên chuỗi có '|' (định dạng QR CCCD)
            if KY_TU_PHAN_CACH in chuoi:
                # Trả ngay chuỗi ưu tiên
                return chuoi, None
            # Giữ chuỗi đầu tiên không có '|' làm dự phòng
            if chuoi_du_phong is None:
                # Lưu lại
                chuoi_du_phong = chuoi
        # Không có chuỗi ưu tiên, trả chuỗi dự phòng (có thể None)
        return None, chuoi_du_phong
    # Lỗi bất ngờ khi gọi OpenCV -> ghi log loại lỗi, trả thất bại
    except Exception as loi:
        # Bọc try/except phụ để lỗi ghi log không làm sập
        try:
            # Chỉ ghi loại lỗi, không ghi nội dung QR
            cau_hinh_logger().warning(
                "Lỗi khi đọc QR dự phòng WeChatQRCode: %s", type(loi).__name__
            )
        # Ghi log lỗi thì bỏ qua
        except Exception:
            # Không làm gì thêm
            pass
        # Trả thất bại để pipeline đi tiếp
        return None, None


# Hàm chính: đọc QR từ ảnh, thử thêm các biến thể nếu ảnh gốc chưa ra chuỗi có '|'
def doc_qr(anh):
    """Trả về (chuoi_qr, ten_bien_the), hoặc (None, None) nếu không đọc được."""
    # Mọi lỗi bất ngờ đều được bắt để luôn trả (None, None), không làm sập chương trình
    try:
        # Lấy logger chung để ghi lại các lỗi khi thử biến thể
        logger = cau_hinh_logger()

        # Ảnh None thì không thể đọc QR
        if anh is None:
            # Ghi log ngắn gọn để biết đã bỏ qua vì ảnh rỗng
            logger.warning("Không đọc QR: ảnh đầu vào là None")
            # Trả thất bại theo đúng quy ước
            return None, None

        # Kiểm tra ảnh phải là mảng numpy có dữ liệu (không phải mảng rỗng)
        if not isinstance(anh, np.ndarray) or anh.size == 0:
            # Ghi log khi ảnh sai kiểu hoặc rỗng
            logger.warning("Không đọc QR: ảnh đầu vào không hợp lệ hoặc rỗng")
            # Trả thất bại theo đúng quy ước
            return None, None

        # Đảm bảo mảng nằm liên tục trong bộ nhớ để pyzbar đọc ổn định
        anh = np.ascontiguousarray(anh)

        # Thử đọc QR trên ảnh gốc trước
        chuoi_co_pipe, chuoi_du_phong_goc = _doc_qr_tren_anh(anh)

        # Nếu ảnh gốc ra chuỗi có '|' thì dừng ngay và trả về biến thể "goc"
        if chuoi_co_pipe is not None:
            return chuoi_co_pipe, "goc"

        # Chuẩn bị chỗ lưu phương án dự phòng (chuỗi không có '|') nếu có
        phuong_an_du_phong = None

        # Ảnh gốc có chuỗi không '|' thì giữ làm dự phòng, vẫn tiếp tục thử biến thể
        if chuoi_du_phong_goc is not None:
            phuong_an_du_phong = (chuoi_du_phong_goc, "goc")

        # Thử lần lượt từng biến thể cho tới khi gặp chuỗi có '|'
        for ten_bien_the, ham_tao_anh in CAC_BIEN_THE:
            # Bọc riêng từng biến thể để lỗi một biến thể không dừng cả quá trình
            try:
                # Tạo ảnh biến thể từ ảnh gốc
                anh_bien_the = ham_tao_anh(anh)

                # Bỏ qua nếu biến thể tạo ra ảnh rỗng/None
                if anh_bien_the is None or anh_bien_the.size == 0:
                    continue

                # Đọc QR trên ảnh biến thể
                chuoi_co_pipe, chuoi_du_phong = _doc_qr_tren_anh(anh_bien_the)
            except Exception as loi:
                # Ghi log tên biến thể bị lỗi (không ghi nội dung QR)
                logger.warning(
                    "Lỗi khi thử biến thể QR %s: %s",
                    ten_bien_the,
                    type(loi).__name__,
                )
                # Thử tiếp biến thể kế tiếp
                continue

            # Nếu biến thể ra chuỗi có '|' thì dừng ngay và trả về tên biến thể này
            if chuoi_co_pipe is not None:
                return chuoi_co_pipe, ten_bien_the

            # Nếu chưa có dự phòng và biến thể này ra chuỗi không có '|' thì lưu lại
            if phuong_an_du_phong is None and chuoi_du_phong is not None:
                phuong_an_du_phong = (chuoi_du_phong, ten_bien_the)

        # Đã thử hết biến thể mà không có chuỗi nào chứa '|'
        if phuong_an_du_phong is not None:
            # Trả về chuỗi dự phòng không có '|' (kèm tên biến thể đã đọc được)
            return phuong_an_du_phong

        # Chỉ khi các cách cũ thất bại hoàn toàn mới thử WeChatQRCode dự phòng
        chuoi_wx_co_pipe, chuoi_wx_du_phong = _doc_qr_bang_wechat(anh)
        # WeChat đọc được chuỗi có '|' thì dùng luôn
        if chuoi_wx_co_pipe is not None:
            # Trả chuỗi ưu tiên kèm tên biến thể dự phòng
            return chuoi_wx_co_pipe, TEN_BIEN_THE_WECHAT
        # WeChat chỉ ra chuỗi không có '|' thì giữ làm dự phòng
        if chuoi_wx_du_phong is not None:
            # Trả chuỗi dự phòng kèm tên biến thể dự phòng
            return chuoi_wx_du_phong, TEN_BIEN_THE_WECHAT

        # Không đọc được chuỗi QR nào ở mọi biến thể
        return None, None

    except Exception as loi:
        # Nếu có lỗi bất ngờ ngoài dự kiến, cố ghi log rồi vẫn trả (None, None)
        try:
            # Lấy logger cơ bản để ghi loại lỗi (không ghi dữ liệu nhạy cảm)
            logging.getLogger(TEN_LOGGER).warning(
                "Lỗi bất ngờ khi đọc QR: %s", type(loi).__name__
            )
        except Exception:
            # Ghi log cũng lỗi thì bỏ qua, không để sập chương trình
            pass
        # Luôn trả thất bại theo đúng quy ước
        return None, None


# Hàm phụ: bỏ khoảng trắng/xuống dòng hai đầu một phần tử QR, rỗng thì trả None
def _chuan_hoa_phan_tu(phan_tu):
    """Bỏ khoảng trắng đầu cuối; phần tử rỗng đổi thành None."""
    # strip() bỏ khoảng trắng, tab, ký tự xuống dòng ở cả hai đầu
    phan_tu = phan_tu.strip()
    # Phần tử rỗng nghĩa là thiếu giá trị: trả None để bước kiểm tra sau (L01) xử lý
    if phan_tu == "":
        return None
    # Có dữ liệu thì giữ nguyên nội dung
    return phan_tu


# G3.05: tách chuỗi QR CCCD theo dấu '|' thành các trường dữ liệu
def tach_chuoi_qr(chuoi):
    """Tách chuỗi QR CCCD thành dict các trường, trả về (ket_qua, ly_do).

    Thứ tự QR CCCD thường gặp (7 phần tử):
    0. số CCCD | 1. số CMND cũ (bỏ) | 2. họ tên | 3. ngày sinh (ddmmyyyy)
    | 4. giới tính | 5. nơi thường trú | 6. ngày cấp (ddmmyyyy).
    Hàm chỉ kiểm tra cấu trúc đúng 7 phần tử; phần tử rỗng sau khi bỏ khoảng
    trắng đổi thành None (không báo lỗi thiếu giá trị, để L01 xử lý sau).
    """
    # Bọc toàn bộ trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Chuỗi đầu vào phải là kiểu chuỗi ký tự
        if not isinstance(chuoi, str):
            # Trả lỗi có kiểm soát khi đầu vào không phải chuỗi
            return None, "Dữ liệu QR không phải chuỗi"

        # Chuỗi rỗng hoặc chỉ có khoảng trắng thì không có gì để tách
        if chuoi.strip() == "":
            # Trả lỗi có kiểm soát
            return None, "Chuỗi QR rỗng"

        # Tách chuỗi theo dấu '|' thành danh sách các phần tử
        cac_phan_tu = chuoi.split(KY_TU_PHAN_CACH)

        # QR CCCD phải có đúng 7 phần tử (kể cả phần tử rỗng như ô CMND cũ)
        if len(cac_phan_tu) != 7:
            # Trả lỗi nêu rõ số phần tử thực tế đếm được
            return None, f"Chuỗi QR phải có đúng 7 phần tử (hiện có {len(cac_phan_tu)})"

        # Bỏ khoảng trắng/xuống dòng hai đầu từng phần tử; phần tử rỗng thành None
        cac_phan_tu = [_chuan_hoa_phan_tu(phan_tu) for phan_tu in cac_phan_tu]

        # Ánh xạ các phần tử vào tên trường; bỏ phần tử thứ 2 (số CMND cũ)
        ket_qua = {
            "so_cccd": cac_phan_tu[0],          # Số CCCD 12 chữ số
            "ho_ten": cac_phan_tu[2],           # Họ và tên
            "ngay_sinh": cac_phan_tu[3],        # Ngày sinh dạng ddmmyyyy
            "gioi_tinh": cac_phan_tu[4],        # Giới tính
            "noi_thuong_tru": cac_phan_tu[5],   # Nơi thường trú
            "ngay_cap": cac_phan_tu[6],         # Ngày cấp dạng ddmmyyyy
        }

        # Thành công: trả dữ liệu đã ánh xạ, không có lý do lỗi
        return ket_qua, None

    except Exception as loi:
        # Lỗi bất ngờ: trả lỗi có kiểm soát (chỉ nêu loại lỗi, không nêu nội dung QR)
        return None, f"Lỗi khi tách chuỗi QR: {type(loi).__name__}"


# G3.06: đổi ngày ddmmyyyy sang dd/mm/yyyy
def chuyen_ngay(chuoi):
    """Đổi chuỗi ngày 8 chữ số ddmmyyyy sang dd/mm/yyyy.

    Trả về (ngay, ly_do):
    - Hợp lệ: ("dd/mm/yyyy", None).
    - Để trống (None hoặc chuỗi rỗng): (None, None) - không coi là lỗi.
    - Sai: (None, "lý do ...").
    """
    # Bọc trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Ngày để trống (None) thì trả None, không coi là lỗi
        if chuoi is None:
            # Không có giá trị, cũng không có lỗi
            return None, None

        # Đầu vào phải là chuỗi ký tự
        if not isinstance(chuoi, str):
            # Trả lỗi có kiểm soát
            return None, "Ngày không phải chuỗi"

        # Bỏ khoảng trắng/xuống dòng hai đầu trước khi kiểm tra
        chuoi = chuoi.strip()

        # Chuỗi rỗng cũng coi như để trống, không báo lỗi
        if chuoi == "":
            # Không có giá trị, cũng không có lỗi
            return None, None

        # Phải có đúng 8 ký tự
        if len(chuoi) != 8:
            # Trả lỗi nêu số ký tự hiện có
            return None, f"Ngày phải có đủ 8 chữ số (hiện có {len(chuoi)} ký tự)"

        # Phải toàn là chữ số ASCII '0'..'9' (không nhận chữ số Unicode khác)
        if not all("0" <= ky_tu <= "9" for ky_tu in chuoi):
            # Trả lỗi khi có ký tự không phải chữ số
            return None, "Ngày phải gồm toàn chữ số"

        # Dùng datetime.strptime để kiểm tra ngày có tồn tại thật hay không
        try:
            # strptime tự kiểm tra ngày/tháng/năm hợp lệ (ví dụ 31022000 sẽ báo lỗi)
            ngay = datetime.strptime(chuoi, "%d%m%Y")
        except ValueError:
            # Ngày không tồn tại trên lịch (ví dụ 31/02, 29/02 năm không nhuận)
            return None, "Ngày không tồn tại"

        # Đúng thì trả về chuỗi ngày dạng dd/mm/yyyy
        return ngay.strftime("%d/%m/%Y"), None

    except Exception as loi:
        # Lỗi bất ngờ: trả None kèm loại lỗi, không làm sập chương trình
        return None, f"Lỗi khi chuyển ngày: {type(loi).__name__}"


# G3.07: ghép đọc ảnh -> đọc QR -> tách chuỗi -> tạo BanGhi
def doc_cccd_tu_qr(duong_dan):
    """Đọc CCCD từ QR theo đường dẫn ảnh, trả về (BanGhi, ly_do).

    - Thành công: (BanGhi với nguon='qr', None).
    - Không đọc được ảnh / không có QR / tách chuỗi lỗi: (None, lý do).
    - Ngày sinh hoặc ngày cấp sai định dạng: KHÔNG bỏ bản ghi, giữ nguyên
      chuỗi gốc để bước kiểm tra sau (G7) gắn L07.
    """
    # Biến lưu tên file để ghi log/thông báo (chỉ tên file, không ghi nội dung QR/số CCCD)
    ten_file = ""

    # Bọc toàn bộ trong try/except để lỗi bất ngờ không làm sập chương trình
    try:
        # Lấy logger chung; chỉ ghi tên file, tên biến thể, lý do kỹ thuật
        logger = cau_hinh_logger()

        # Đổi đường dẫn truyền vào sang kiểu Path cho dễ xử lý
        try:
            # Path() báo lỗi nếu đường dẫn không phải chuỗi/Path hợp lệ
            duong_dan = Path(duong_dan)
        except (TypeError, ValueError):
            # Đường dẫn sai kiểu thì trả lỗi có kiểm soát
            return None, "Đường dẫn ảnh không hợp lệ"

        # Lấy tên file (không gồm thư mục) để hiển thị và ghi log
        ten_file = duong_dan.name

        # Bước 1: đọc ảnh an toàn (doc_anh tự ghi log nếu file thiếu/hỏng)
        anh = doc_anh(duong_dan)

        # Không đọc được ảnh thì dừng và trả lý do
        if anh is None:
            # Ghi log không kèm tên file, không có dữ liệu QR/số CCCD (G11.01)
            logger.warning("Không đọc được CCCD từ QR: không đọc được ảnh")
            # Trả lỗi có kiểm soát
            return None, f"Không đọc được file ảnh: {ten_file}"

        # Bước 2: đọc mã QR trên ảnh (thử ảnh gốc và các biến thể)
        chuoi_qr, ten_bien_the = doc_qr(anh)

        # Không đọc được mã QR nào thì dừng và trả lý do
        if chuoi_qr is None:
            # Ghi log không kèm tên file, không có nội dung QR (G11.01)
            logger.warning("Không đọc được CCCD từ QR: không tìm thấy mã QR")
            # Trả lỗi có kiểm soát
            return None, f"Không đọc được mã QR trong ảnh: {ten_file}"

        # Bước 3: tách chuỗi QR theo dấu '|' (chỉ kiểm tra cấu trúc 7 phần tử)
        du_lieu, ly_do_tach = tach_chuoi_qr(chuoi_qr)

        # Cấu trúc QR không đúng thì đây là lỗi duy nhất làm mất bản ghi
        if du_lieu is None:
            # Ghi log lý do tách, không kèm tên file hay nội dung QR (G11.01)
            logger.warning("Không tách được chuỗi QR: %s", ly_do_tach)
            # Trả lỗi có kiểm soát
            return None, f"Không tách được dữ liệu QR: {ly_do_tach}"

        # Bước 4: đổi ngày sinh ddmmyyyy -> dd/mm/yyyy
        ngay_sinh, _ly_do_ngay_sinh = chuyen_ngay(du_lieu["ngay_sinh"])

        # Ngày sinh sai định dạng/không tồn tại: GIỮ NGUYÊN chuỗi gốc để G7 gắn L07
        if ngay_sinh is None:
            # Giữ chuỗi gốc (có thể là None nếu QR để trống ngày sinh)
            ngay_sinh = du_lieu["ngay_sinh"]

        # Bước 5: đổi ngày cấp nếu có (ngày cấp không bắt buộc)
        ngay_cap, _ly_do_ngay_cap = chuyen_ngay(du_lieu["ngay_cap"])

        # Ngày cấp trống hoặc sai: giữ nguyên chuỗi gốc (None hoặc chuỗi sai)
        if ngay_cap is None:
            # Giữ nguyên giá trị gốc từ QR
            ngay_cap = du_lieu["ngay_cap"]

        # Bước 6: tạo BanGhi; không truyền trang_thai để dùng mặc định của models.py
        ban_ghi = BanGhi(
            ten_file=ten_file,
            so_cccd=du_lieu["so_cccd"],
            ho_ten=du_lieu["ho_ten"],
            ngay_sinh=ngay_sinh,
            gioi_tinh=du_lieu["gioi_tinh"],
            noi_thuong_tru=du_lieu["noi_thuong_tru"],
            ngay_cap=ngay_cap,
            nguon="qr",
            # Nguồn QR không có độ tin cậy (chỉ ocr/ai mới có) - đúng CLASSIFICATION_RULES
            do_tin_cay=None,
        )

        # Ghi log thành công: chỉ tên biến thể, không ghi tên file/nội dung QR/số CCCD (G11.01)
        logger.info("Đọc CCCD từ QR thành công: biến thể=%s", ten_bien_the)

        # Thành công: trả bản ghi, không có lý do lỗi
        return ban_ghi, None

    except Exception as loi:
        # Mọi lỗi bất ngờ: cố ghi log tên file + loại lỗi rồi vẫn trả lỗi có kiểm soát
        try:
            # Ghi log kỹ thuật, không có tên file, nội dung QR hay số CCCD (G11.01)
            cau_hinh_logger().warning(
                "Lỗi bất ngờ khi đọc CCCD từ QR: %s",
                type(loi).__name__,
            )
        except Exception:
            # Nếu ghi log cũng lỗi thì bỏ qua, không để sập chương trình
            pass
        # Trả None kèm lý do (chỉ nêu loại lỗi)
        return None, f"Lỗi bất ngờ khi đọc QR: {type(loi).__name__}"


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Thư mục gốc dự án để tạo đường dẫn ảnh mẫu cho gọn
    goc = Path(__file__).resolve().parent.parent

    # 1. Thử vài ca minh họa: có QR, không QR, thiếu góc, ảnh None
    cac_ca_minh_hoa = [
        ("co_qr/co_qr_01.jpg", goc / "data" / "samples" / "co_qr" / "co_qr_01.jpg"),
        ("nghieng/nghieng_01.jpg", goc / "data" / "samples" / "nghieng" / "nghieng_01.jpg"),
        ("ro_net/ro_net_01.jpg", goc / "data" / "samples" / "ro_net" / "ro_net_01.jpg"),
        ("thieu_goc/thieu_goc_01.jpg", goc / "data" / "samples" / "thieu_goc" / "thieu_goc_01.jpg"),
    ]

    # Duyệt từng ca minh họa
    for nhan, duong_dan in cac_ca_minh_hoa:
        # Đọc ảnh an toàn (có thể trả None nếu lỗi)
        anh = doc_anh(duong_dan)
        # Đọc QR từ ảnh vừa đọc
        chuoi_qr, ten_bien_the = doc_qr(anh)
        # In kết quả gọn gàng
        if chuoi_qr is None:
            print(f"{nhan}: ({chuoi_qr}, {ten_bien_the})")
        else:
            print(f"{nhan}: biến thể={ten_bien_the}, nội dung={chuoi_qr}")

    # Thử ảnh None: phải trả (None, None), không sập
    print(f"anh=None: {doc_qr(None)}")

    # 2. Thử toàn bộ 8 ảnh QR mẫu (4 ảnh co_qr + 4 ảnh nghieng)
    print()
    print("Kiểm tra 8 ảnh QR mẫu:")
    # Lặp qua 2 nhóm ảnh có QR trong bộ mẫu
    for ten_nhom in ("co_qr", "nghieng"):
        # Lấy tất cả file ảnh trong nhóm, sắp xếp theo tên
        for duong_dan in sorted((goc / "data" / "samples" / ten_nhom).iterdir()):
            # Chỉ xử lý file ảnh jpg/jpeg/png (bỏ qua thư mục, file lạ nếu có)
            if duong_dan.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            # Đọc ảnh rồi đọc QR
            anh = doc_anh(duong_dan)
            chuoi_qr, ten_bien_the = doc_qr(anh)
            # Đánh dấu có chuỗi chứa '|' đúng định dạng QR CCCD hay không
            co_pipe = chuoi_qr is not None and KY_TU_PHAN_CACH in chuoi_qr
            # In tên file, biến thể đã đọc được và kết quả có '|' hay không
            print(
                f"  - {ten_nhom}/{duong_dan.name}: "
                f"biến thể={ten_bien_the}, có '|'={co_pipe}"
            )

    # 3. G3.05: thử tach_chuoi_qr với 3 ví dụ giả
    print()
    print("Kiểm tra tach_chuoi_qr (3 ví dụ giả):")
    cac_vi_du_tach = [
        # Ví dụ 1: chuỗi hợp lệ 7 phần tử, ô CMND cũ để trống (||)
        ("Hợp lệ", "046085068962||Dương Văn An|26091985|Nam|Số 196 Đường Mẫu Số|19112022"),
        # Ví dụ 2: hợp lệ nhưng có khoảng trắng/xuống dòng hai đầu các phần tử
        ("Có khoảng trắng", " 046085068962 || Dương Văn An | 26091985 | Nam | Hà Nội | 19112022\n"),
        # Ví dụ 3: sai cấu trúc (chỉ có 6 phần tử)
        ("Sai số phần tử (6)", "046085068962|Dương Văn An|26091985|Nam|Số 196 Đường Mẫu Số|19112022"),
    ]
    # Duyệt từng ví dụ để in kết quả tách
    for nhan, chuoi_thu in cac_vi_du_tach:
        # Gọi hàm tách, nhận về dữ liệu (hoặc None) và lý do lỗi (hoặc None)
        du_lieu, ly_do = tach_chuoi_qr(chuoi_thu)
        # In gọn kết quả
        if du_lieu is None:
            print(f"  - {nhan}: dữ liệu=None, lý do={ly_do}")
        else:
            print(
                f"  - {nhan}: số CCCD={du_lieu['so_cccd']}, họ tên={du_lieu['ho_ten']}, "
                f"ngày sinh={du_lieu['ngay_sinh']}, giới tính={du_lieu['gioi_tinh']}, "
                f"ngày cấp={du_lieu['ngay_cap']}"
            )

    # 4. G3.06: thử chuyen_ngay với 6 ca đúng và sai
    print()
    print("Kiểm tra chuyen_ngay (6 ca):")
    cac_ca_ngay = [
        # (chuỗi đầu vào, kết quả mong đợi)
        ("26091985", "26/09/1985"),   # Đúng: 26 tháng 9 năm 1985
        ("19112022", "19/11/2022"),   # Đúng: 19 tháng 11 năm 2022
        ("31022000", None),           # Sai: tháng 2 không có ngày 31
        ("29022019", None),           # Sai: 2019 không nhuận nên không có 29/02
        ("abcd1234", None),           # Sai: có ký tự không phải chữ số
        ("1234", None),               # Sai: không đủ 8 chữ số
    ]
    # Duyệt từng ca, gọi hàm và đối chiếu với mong đợi
    for chuoi_ngay, mong_doi in cac_ca_ngay:
        # Gọi chuyen_ngay, nhận ngày đã đổi và lý do lỗi
        ngay, ly_do = chuyen_ngay(chuoi_ngay)
        # Đánh dấu ĐÚNG/SAI so với kết quả mong đợi
        ket_qua = "ĐÚNG" if ngay == mong_doi else "SAI"
        # In kết quả ca thử
        print(f"  - '{chuoi_ngay}': kết quả={ngay}, lý do={ly_do} -> {ket_qua} (mong đợi {mong_doi})")

    # Thử thêm ngày để trống: phải trả (None, None), không coi là lỗi
    print(f"  - ngày để trống (None): {chuyen_ngay(None)}")

    # 5. G3.07: thử doc_cccd_tu_qr với ảnh có QR, ảnh không QR và file không tồn tại
    print()
    print("Kiểm tra doc_cccd_tu_qr:")
    cac_ca_doc = [
        ("Ảnh có QR", goc / "data" / "samples" / "co_qr" / "co_qr_01.jpg"),
        ("Ảnh không QR", goc / "data" / "samples" / "ro_net" / "ro_net_01.jpg"),
        ("File không tồn tại", goc / "data" / "samples" / "khong_co.jpg"),
    ]
    # Duyệt từng ca, gọi hàm và in kết quả
    for nhan, duong_dan in cac_ca_doc:
        # Gọi doc_cccd_tu_qr, nhận về BanGhi (hoặc None) và lý do (hoặc None)
        ban_ghi, ly_do = doc_cccd_tu_qr(duong_dan)
        # Nếu không có bản ghi thì in lý do
        if ban_ghi is None:
            print(f"  - {nhan}: ban_ghi=None, lý do={ly_do}")
        else:
            # Có bản ghi: in nguồn, do_tin_cay, trạng thái mặc định và ngày đã đổi
            print(
                f"  - {nhan}: nguồn={ban_ghi.nguon}, do_tin_cay={ban_ghi.do_tin_cay}, "
                f"trạng thái={ban_ghi.trang_thai}, ngày sinh={ban_ghi.ngay_sinh}, "
                f"ngày cấp={ban_ghi.ngay_cap}"
            )
