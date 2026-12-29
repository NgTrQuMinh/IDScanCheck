# -*- coding: utf-8 -*-
"""Kiểm thử đọc QR dự phòng bằng WeChatQRCode rỗng (G14.02).

Chỉ dùng QR sinh trong bộ nhớ bằng cv2.QRCodeEncoder, không đọc ảnh thật,
không gọi mạng, không sửa file code.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_qr_wechat_du_phong.py

Kết quả mong đợi: toàn bộ test pass.
"""

import cv2

from core import qr_reader

# Chuỗi QR CCCD giả hợp lệ 7 phần tử để sinh ảnh QR ngay trong bộ nhớ
QR_GIA = "001090000001||Nguyễn Văn An|15031990|Nam|Số 1 đường Mẫu, Hà Nội|01012021"


def _tao_anh_qr(chuoi=QR_GIA):
    """Sinh ảnh QR (xám, phóng to, có viền trắng) từ chuỗi mà không cần file."""
    # Bộ mã hóa QR có sẵn trong OpenCV contrib
    bo_ma_hoa = cv2.QRCodeEncoder_create()
    # Ảnh QR nhỏ dạng 0/255
    ma = bo_ma_hoa.encode(chuoi)
    # Thêm viền trắng (quiet zone) để bộ đọc nhận diện ổn định
    ma = cv2.copyMakeBorder(ma, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    # Phóng to bằng nội suy gần nhất để giữ cạnh ô vuông sắc nét
    anh_xam = cv2.resize(ma, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    # Trả ảnh xám đủ lớn
    return anh_xam


def test_wechat_du_phong_doc_qr_sinh_trong_bo_nho():
    """Ảnh QR sinh trong bộ nhớ được WeChatQRCode rỗng giải mã đúng."""
    # Sinh QR CCCD giả trong bộ nhớ
    anh = _tao_anh_qr()
    # Gọi trực tiếp hàm dự phòng WeChat
    chuoi_co_pipe, chuoi_du_phong = qr_reader._doc_qr_bang_wechat(anh)
    # Phải đọc ra đúng chuỗi có '|' và không có dự phòng
    assert chuoi_co_pipe == QR_GIA
    assert chuoi_du_phong is None


def test_doc_qr_chi_goi_wechat_khi_zbar_fail(monkeypatch):
    """doc_qr gọi WeChatQRCode dự phòng khi pyzbar thất bại ở mọi bước."""
    # Sinh QR trong bộ nhớ (pyzbar không đọc được ảnh này)
    anh = _tao_anh_qr()
    # Ép toàn bộ lượt đọc pyzbar thất bại để chắc chắn đi vào nhánh dự phòng
    monkeypatch.setattr(qr_reader, "_doc_qr_tren_anh", lambda a: (None, None))
    # Gọi doc_qr như pipeline thật
    chuoi, ten_bien_the = qr_reader.doc_qr(anh)
    # Phải đọc được QR bằng biến thể wechat
    assert chuoi == QR_GIA
    assert ten_bien_the == qr_reader.TEN_BIEN_THE_WECHAT


def test_doc_qr_khong_goi_wechat_khi_zbar_da_thanh_cong(monkeypatch):
    """Khi pyzbar đã đọc được QR có '|', không được gọi WeChatQRCode."""
    # Sinh ảnh bất kỳ để truyền vào
    anh = _tao_anh_qr()

    # Lớp giả sẽ báo lỗi nếu bị gọi
    def _lop_khong_duoc_goi(*args, **kwargs):
        # Nếu bị gọi tức là điều kiện chỉ gọi khi thất bại bị vi phạm
        raise AssertionError("WeChatQRCode không được gọi khi QR đã đọc được")

    # Ghi đè lớp WeChat để phát hiện bị gọi
    monkeypatch.setattr(
        qr_reader.cv2, "wechat_qrcode_WeChatQRCode", _lop_khong_duoc_goi
    )
    # Giả lập pyzbar đọc thành công ngay ảnh gốc
    monkeypatch.setattr(qr_reader, "_doc_qr_tren_anh", lambda a: (QR_GIA, None))
    # Gọi doc_qr
    chuoi, ten_bien_the = qr_reader.doc_qr(anh)
    # Kết quả lấy từ pyzbar ảnh gốc, không phải wechat
    assert chuoi == QR_GIA
    assert ten_bien_the == "goc"


def test_wechat_khoi_tao_khong_tham_so_model(monkeypatch, tmp_path):
    """WeChatQRCode được khởi tạo rỗng, không truyền đường dẫn model/file."""
    # Đổi thư mục làm việc sang thư mục trống để chắc không có file model cạnh bên
    monkeypatch.chdir(tmp_path)
    # Sinh QR trong bộ nhớ
    anh = _tao_anh_qr()
    # Ghi lại các lần gọi constructor
    cac_lan_goi = []
    # Lấy lớp thật để gọi bên trong
    lop_that = qr_reader.cv2.wechat_qrcode_WeChatQRCode

    # Lớp bọc ghi lại tham số truyền vào
    def _lop_boc(*args, **kwargs):
        # Lưu nguyên tham số để kiểm tra sau
        cac_lan_goi.append((args, kwargs))
        # Trả về đối tượng WeChatQRCode thật
        return lop_that(*args, **kwargs)

    # Thay lớp WeChat bằng lớp bọc
    monkeypatch.setattr(qr_reader.cv2, "wechat_qrcode_WeChatQRCode", _lop_boc)
    # Gọi hàm đọc dự phòng
    chuoi_co_pipe, _ = qr_reader._doc_qr_bang_wechat(anh)
    # Vẫn giải mã được QR
    assert chuoi_co_pipe == QR_GIA
    # Đúng 1 lần khởi tạo và không truyền tham số/đường dẫn model nào
    assert cac_lan_goi == [((), {})]


def test_wechat_khong_co_module_tra_that_bai(monkeypatch):
    """Bản OpenCV không có wechat_qrcode thì trả (None, None), không sập."""
    # Giả lập không có lớp WeChat trong cv2
    monkeypatch.setattr(qr_reader.cv2, "wechat_qrcode_WeChatQRCode", None)
    # Sinh ảnh bất kỳ
    anh = _tao_anh_qr()
    # Phải trả thất bại an toàn
    assert qr_reader._doc_qr_bang_wechat(anh) == (None, None)


def test_wechat_loi_khoi_tao_tra_that_bai(monkeypatch):
    """WeChatQRCode ném lỗi khi khởi tạo thì hàm dự phòng trả (None, None)."""
    # Sinh ảnh bất kỳ
    anh = _tao_anh_qr()

    # Lớp giả luôn ném lỗi
    def _lop_loi(*args, **kwargs):
        # Ném lỗi bất ngờ
        raise RuntimeError("loi gia")

    # Thay lớp WeChat bằng lớp gây lỗi
    monkeypatch.setattr(qr_reader.cv2, "wechat_qrcode_WeChatQRCode", _lop_loi)
    # Không được ném lỗi ra ngoài, phải trả thất bại
    assert qr_reader._doc_qr_bang_wechat(anh) == (None, None)


def test_doc_qr_anh_none_van_tra_that_bai(monkeypatch):
    """Ảnh None vẫn trả (None, None) và không gọi WeChatQRCode."""
    # Lớp giả báo lỗi nếu bị gọi
    def _lop_khong_duoc_goi(*args, **kwargs):
        # Không được gọi với ảnh None
        raise AssertionError("Không được gọi WeChatQRCode với ảnh None")

    # Ghi đè lớp WeChat để phát hiện bị gọi
    monkeypatch.setattr(
        qr_reader.cv2, "wechat_qrcode_WeChatQRCode", _lop_khong_duoc_goi
    )
    # Gọi doc_qr với ảnh None
    assert qr_reader.doc_qr(None) == (None, None)
