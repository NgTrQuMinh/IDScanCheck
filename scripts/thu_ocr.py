# -*- coding: utf-8 -*-
"""Thử cài đặt PaddleOCR tiếng Việt và kiểm tra dấu trên ảnh mẫu (G5.01 + G5.02).

CẢNH BÁO: script in nguyên văn chữ đọc được từ ảnh ra màn hình. Chỉ chạy với
ảnh mẫu giả hoặc ảnh đã che dữ liệu; dùng ảnh CCCD thật sẽ in dữ liệu cá nhân
ra màn hình.

Chức năng:
- In phiên bản Python, paddleocr, paddlepaddle.
- Khởi tạo PaddleOCR hỗ trợ tiếng Việt một lần duy nhất (từ G5.06 dùng cặp
  model PP-OCRv6_small_det + PP-OCRv6_small_rec; trước đó là medium).
- Chạy ocr.predict() 2 lần liên tiếp trên cùng ảnh và in thời gian từng lần
  (lần đầu có thể chậm hơn do tải/khởi tạo model).
- In từng dòng chữ nhận diện được kèm độ tin cậy, sau đó in thống kê:
  số dòng, độ tin cậy thấp nhất, độ tin cậy trung bình.
- Tùy chọn --tien-xu-ly: chạy OCR trên cả ảnh gốc và ảnh qua preprocess()
  rồi in cạnh nhau số dòng, độ tin cậy trung bình, thấp nhất và thời gian
  (chỉ để so sánh, không sửa gì trong core/).

Lưu ý cấu hình:
- Trên Windows CPU, đặt PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False trước khi
  import paddleocr để tránh lỗi oneDNN/MKLDNN.
- Thử thực tế 22/12/2026 với PaddleOCR 3.8.0: lang="vi" tự chọn model
  PP-OCRv6_medium_det + PP-OCRv6_medium_rec; thử thêm ocr_version="PP-OCRv5"
  (latin_PP-OCRv5_mobile_rec) cho kết quả dấu tiếng Việt kém hơn. Từ G5.06
  chuyển hẳn sang cặp model small (truyền model name thì PaddleOCR bỏ qua lang).
- 3 model phụ (xoay trang, nắn cong, hướng dòng chữ) đang TẮT vì ảnh mẫu giả
  đã thẳng. Với ảnh điện thoại thật có thể cần bật lại (G5.03 cân nhắc).
- Không ghi nội dung OCR vào file log; chỉ in ra màn hình.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\thu_ocr.py
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\thu_ocr.py data\\samples\\nghieng\\nghieng_01.jpg
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\thu_ocr.py data\\samples\\ro_net\\ro_net_01.jpg --tien-xu-ly
"""

import argparse
import os
import sys
import time
from pathlib import Path

# Thư mục gốc dự án là thư mục cha của thư mục scripts/
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Thêm thư mục gốc dự án vào sys.path để chạy trực tiếp file này import được core
if str(GOC_DU_AN) not in sys.path:
    # Chèn vào đầu danh sách đường dẫn tìm module
    sys.path.insert(0, str(GOC_DU_AN))

# Tắt MKLDNN/oneDNN trên Windows CPU TRƯỚC khi import paddleocr để tránh lỗi
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

# Đọc ảnh an toàn (hỗ trợ đường dẫn có dấu tiếng Việt)
from core.image_io import doc_anh

# Ảnh mẫu mặc định (ảnh giả, không phải dữ liệu thật)
ANH_MAC_DINH = GOC_DU_AN / "data" / "samples" / "ro_net" / "ro_net_01.jpg"


# Hàm khởi tạo PaddleOCR tiếng Việt, trả về (doi_tuong_ocr, thoi_gian_giay)
def tao_ocr():
    """Khởi tạo PaddleOCR với cặp model small một lần duy nhất và đo thời gian khởi tạo."""
    # Import ở đây để chắc chắn biến môi trường MKLDNN đã được đặt trước đó
    from paddleocr import PaddleOCR

    # Ghi lại thời điểm bắt đầu khởi tạo model
    bat_dau = time.perf_counter()
    # Khởi tạo OCR tiếng Việt; tắt 3 model phụ cho ảnh mẫu đã thẳng
    # (G5.06: chọn cặp model small; chỉ định model name thì PaddleOCR bỏ qua `lang`)
    ocr = PaddleOCR(
        # Model phát hiện vùng chữ bản small
        text_detection_model_name="PP-OCRv6_small_det",
        # Model nhận dạng chữ bản small
        text_recognition_model_name="PP-OCRv6_small_rec",
        # Tắt model phân loại hướng trang (ảnh mẫu đã đúng chiều)
        use_doc_orientation_classify=False,
        # Tắt model nắn cong trang (ảnh CCCD phẳng, không cong như sách)
        use_doc_unwarping=False,
        # Tắt model phân loại hướng dòng chữ (ảnh mẫu chữ nằm ngang)
        use_textline_orientation=False,
    )
    # Tính thời gian khởi tạo (giây)
    thoi_gian = time.perf_counter() - bat_dau
    # Trả về đối tượng OCR và thời gian khởi tạo
    return ocr, thoi_gian


# Hàm chạy OCR một lần trên ảnh numpy, trả về (danh_sach_dong, thoi_gian_giay)
def chay_ocr(ocr, anh):
    """Chạy ocr.predict một lần, trả về list (dòng_chữ, độ_tin_cậy) và thời gian."""
    # Đo thời điểm bắt đầu trước khi gọi model
    bat_dau = time.perf_counter()
    # Gọi predict; kết quả là list các trang (mỗi trang có rec_texts, rec_scores)
    ket_qua = ocr.predict(anh)
    # Tính thời gian chạy OCR (giây)
    thoi_gian = time.perf_counter() - bat_dau

    # Danh sách các dòng chữ đọc được dạng (text, do_tin_cay)
    cac_dong = []
    # Duyệt từng trang trong kết quả (ảnh đơn thường chỉ có 1 trang)
    for trang in ket_qua or []:
        # Lấy danh sách chữ nhận diện được (rỗng nếu không có khóa này)
        cac_chu = trang.get("rec_texts", []) if hasattr(trang, "get") else []
        # Lấy danh sách độ tin cậy tương ứng từng dòng
        cac_diem = trang.get("rec_scores", []) if hasattr(trang, "get") else []
        # Ghép từng dòng chữ với độ tin cậy của nó
        for chi_so, chu in enumerate(cac_chu):
            # Lấy độ tin cậy cùng vị trí; thiếu thì coi là 0.0 để không sập
            do_tin_cay = float(cac_diem[chi_so]) if chi_so < len(cac_diem) else 0.0
            # Thêm cặp (chữ, độ tin cậy) vào danh sách
            cac_dong.append((str(chu), do_tin_cay))
    # Trả về các dòng và thời gian chạy
    return cac_dong, thoi_gian


# Hàm tính thống kê độ tin cậy của các dòng OCR
def thong_ke(cac_dong):
    """Trả về (so_dong, thap_nhat, trung_binh); không có dòng thì None cho số liệu."""
    # Số dòng chữ đọc được
    so_dong = len(cac_dong)
    # Không có dòng nào thì không tính được min/trung bình
    if so_dong == 0:
        # Trả về số dòng 0 và hai giá trị None
        return 0, None, None
    # Lấy toàn bộ độ tin cậy
    cac_diem = [diem for _, diem in cac_dong]
    # Độ tin cậy thấp nhất
    thap_nhat = min(cac_diem)
    # Độ tin cậy trung bình
    trung_binh = sum(cac_diem) / so_dong
    # Trả về 3 số liệu
    return so_dong, thap_nhat, trung_binh


# Hàm in bảng các dòng chữ và thống kê
def in_ket_qua(cac_dong, thoi_gian):
    """In từng dòng chữ kèm độ tin cậy, sau đó in số dòng/min/trung bình."""
    # In dòng tiêu đề bảng
    print(f"  {'STT':>3}  {'Độ tin cậy':>10}  Dòng chữ nhận diện được")
    # In dòng ngăn cách
    print("  " + "-" * 72)
    # Duyệt từng dòng để in
    for thu_tu, (chu, diem) in enumerate(cac_dong, start=1):
        # Hiển thị rõ nếu model trả về chuỗi rỗng (tránh dòng trắng khó hiểu)
        hien_thi = chu if chu.strip() else "(chuỗi rỗng)"
        # In số thứ tự, độ tin cậy 3 chữ số thập phân và nội dung chữ
        print(f"  {thu_tu:>3}  {diem:>10.3f}  {hien_thi}")
    # Tính thống kê của lần chạy này
    so_dong, thap_nhat, trung_binh = thong_ke(cac_dong)
    # In tổng số dòng
    print(f"  Tổng số dòng: {so_dong}")
    # In độ tin cậy thấp nhất và trung bình (nếu có dòng)
    if so_dong > 0:
        # In 2 số liệu thống kê
        print(
            f"  Độ tin cậy thấp nhất: {thap_nhat:.3f}; "
            f"trung bình: {trung_binh:.3f}"
        )
    # Không có dòng nào thì ghi rõ
    else:
        # Thông báo không đọc được dòng chữ nào
        print("  Độ tin cậy thấp nhất/trung bình: không tính được (0 dòng)")
    # In thời gian chạy OCR của lần này
    print(f"  Thời gian OCR: {thoi_gian:.3f} s")


# Hàm in bảng so sánh ảnh gốc và ảnh qua preprocess()
def in_so_sanh(ket_qua_goc, thoi_gian_goc, ket_qua_xu_ly, thoi_gian_xu_ly):
    """In cạnh nhau số dòng và độ tin cậy trung bình của ảnh gốc và ảnh xử lý."""
    # Tính thống kê cho ảnh gốc
    so_goc, thap_goc, tb_goc = thong_ke(ket_qua_goc)
    # Tính thống kê cho ảnh đã qua preprocess
    so_xu_ly, thap_xu_ly, tb_xu_ly = thong_ke(ket_qua_xu_ly)
    # In tiêu đề bảng so sánh
    print()
    print("So sánh ảnh gốc và ảnh qua preprocess() (chỉ để tham khảo):")
    # In dòng tiêu đề cột
    print(
        f"  {'Loại ảnh':<16}  {'Số dòng':>7}  {'Tin cậy TB':>10}  "
        f"{'Thấp nhất':>10}  {'Thời gian (s)':>13}"
    )
    # In dòng ngăn cách
    print("  " + "-" * 68)
    # Định dạng các giá trị có thể None thành dấu '-'
    tb_goc_txt = "-" if tb_goc is None else f"{tb_goc:.3f}"
    # Thấp nhất ảnh gốc
    thap_goc_txt = "-" if thap_goc is None else f"{thap_goc:.3f}"
    # Trung bình ảnh xử lý
    tb_xu_ly_txt = "-" if tb_xu_ly is None else f"{tb_xu_ly:.3f}"
    # Thấp nhất ảnh xử lý
    thap_xu_ly_txt = "-" if thap_xu_ly is None else f"{thap_xu_ly:.3f}"
    # In dòng ảnh gốc
    print(
        f"  {'Ảnh gốc':<16}  {so_goc:>7}  {tb_goc_txt:>10}  "
        f"{thap_goc_txt:>10}  {thoi_gian_goc:>13.3f}"
    )
    # In dòng ảnh đã qua preprocess
    print(
        f"  {'Ảnh tiền xử lý':<16}  {so_xu_ly:>7}  {tb_xu_ly_txt:>10}  "
        f"{thap_xu_ly_txt:>10}  {thoi_gian_xu_ly:>13.3f}"
    )


# Hàm chính của script
def main():
    """Chạy kiểm tra cài đặt PaddleOCR và đọc chữ tiếng Việt trên ảnh mẫu."""
    # Khai báo tham số dòng lệnh cho người dùng
    bo_phan_tich = argparse.ArgumentParser(
        description="Thử PaddleOCR tiếng Việt trên ảnh mẫu giả (G5.01 + G5.02)."
    )
    # Tham số ảnh tùy chọn; không truyền thì dùng ảnh mẫu mặc định
    bo_phan_tich.add_argument(
        "anh",
        nargs="?",
        default=str(ANH_MAC_DINH),
        help="Đường dẫn ảnh cần thử (mặc định: data/samples/ro_net/ro_net_01.jpg)",
    )
    # Cờ bật so sánh thêm ảnh qua preprocess()
    bo_phan_tich.add_argument(
        "--tien-xu-ly",
        action="store_true",
        help="Chạy OCR thêm trên ảnh qua preprocess() để so sánh với ảnh gốc",
    )
    # Đọc tham số người dùng truyền vào
    tham_so = bo_phan_tich.parse_args()

    # In cảnh báo dữ liệu nhạy cảm trước khi in chữ đọc được
    print("LƯU Ý: script in nguyên văn chữ đọc được; chỉ dùng ảnh giả hoặc ảnh đã che dữ liệu.")
    # In phiên bản Python đang chạy
    print(f"Python: {sys.version.split()[0]}")
    # Import paddle và paddleocr để lấy phiên bản (biến MKLDNN đã đặt ở trên)
    import paddle
    import paddleocr

    # In phiên bản thư viện
    print(f"paddlepaddle: {getattr(paddle, '__version__', 'không rõ')}")
    print(f"paddleocr: {getattr(paddleocr, '__version__', 'không rõ')}")

    # Đường dẫn ảnh cần chạy
    duong_dan_anh = Path(tham_so.anh)
    # Kiểm tra ảnh có tồn tại trước khi làm gì khác
    if not duong_dan_anh.is_file():
        # In thông báo rõ ràng và dừng có kiểm soát
        print(f"LỖI: không tìm thấy file ảnh: {duong_dan_anh}")
        # Thoát với mã lỗi 1
        raise SystemExit(1)

    # Đọc ảnh an toàn bằng hàm đã có từ G3.02 (dùng np.fromfile, hỗ trợ dấu tiếng Việt)
    anh = doc_anh(duong_dan_anh)
    # Không đọc được ảnh thì báo lỗi và dừng
    if anh is None:
        # In thông báo lỗi
        print(f"LỖI: không đọc được ảnh: {duong_dan_anh}")
        # Thoát với mã lỗi 1
        raise SystemExit(1)

    # In tên file và kích thước ảnh
    print(f"Ảnh: {duong_dan_anh.name} - kích thước: {anh.shape}")

    # In thông báo bắt đầu khởi tạo model
    print()
    print("Đang khởi tạo PaddleOCR (PP-OCRv6_small_det/rec)...")
    # Khởi tạo OCR một lần duy nhất
    ocr, thoi_gian_tao = tao_ocr()
    # In thời gian khởi tạo model
    print(f"Thời gian khởi tạo: {thoi_gian_tao:.3f} s")

    # Chạy OCR lần 1 trên ảnh gốc
    print()
    print("Lần chạy 1 (có thể chậm hơn do tải/khởi tạo model):")
    # Gọi OCR lần thứ nhất
    dong_lan_1, thoi_gian_lan_1 = chay_ocr(ocr, anh)
    # In bảng dòng chữ, thống kê và thời gian lần 1
    in_ket_qua(dong_lan_1, thoi_gian_lan_1)

    # Chạy OCR lần 2 liên tiếp trên cùng ảnh
    print()
    print("Lần chạy 2 (cùng ảnh, liên tiếp):")
    # Gọi OCR lần thứ hai
    dong_lan_2, thoi_gian_lan_2 = chay_ocr(ocr, anh)
    # In bảng dòng chữ, thống kê và thời gian lần 2
    in_ket_qua(dong_lan_2, thoi_gian_lan_2)

    # Nếu người dùng bật --tien-xu-ly thì so sánh với ảnh qua preprocess()
    if tham_so.tien_xu_ly:
        # Import hàm preprocess (chỉ dùng để so sánh, không sửa gì trong core/)
        from core.preprocess import preprocess

        # Gọi preprocess với mặc định (bật tất cả các bước)
        anh_xu_ly, canh_bao = preprocess(anh)
        # Nếu preprocess lỗi thì in thông báo và bỏ qua so sánh
        if anh_xu_ly is None:
            # Thông báo không tiền xử lý được
            print("Không tiền xử lý được ảnh, bỏ qua so sánh.")
        else:
            # Ghi chú kích thước ảnh sau tiền xử lý
            print()
            print(
                f"Ảnh qua preprocess(): kích thước {anh_xu_ly.shape}, "
                f"cảnh báo chất lượng: {canh_bao}"
            )
            # Nếu ảnh tiền xử lý là ảnh xám 2 chiều thì đổi sang 3 kênh cho PaddleOCR
            if anh_xu_ly.ndim == 2:
                # Chuyển ảnh xám sang BGR (cùng nội dung, chỉ thêm 3 kênh giống nhau)
                import cv2

                # cv2.cvtColor GRAY2BGR tạo mảng 3 kênh để PaddleOCR xử lý ổn định
                anh_cho_ocr = cv2.cvtColor(anh_xu_ly, cv2.COLOR_GRAY2BGR)
            # Ảnh đã đủ kênh màu thì dùng luôn
            else:
                # Giữ nguyên ảnh tiền xử lý
                anh_cho_ocr = anh_xu_ly
            # Chạy OCR trên ảnh đã qua preprocess
            dong_xu_ly, thoi_gian_xu_ly = chay_ocr(ocr, anh_cho_ocr)
            # In bảng so sánh ảnh gốc (lần chạy 2) và ảnh tiền xử lý
            in_so_sanh(dong_lan_2, thoi_gian_lan_2, dong_xu_ly, thoi_gian_xu_ly)


# Chỉ chạy khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Chạy chương trình; chạy xong bình thường sẽ có mã thoát 0
    main()
