# -*- coding: utf-8 -*-
"""Cấu hình tập trung cho IDScanCheck (G2.03).

Mọi ngưỡng, trường bắt buộc, giới hạn đầu vào và tên/màu 3 nhóm đều nằm ở đây.
Code xử lý chỉ ĐỌC từ các hằng số / CAU_HINH này, không tự hard-code.

Cách chỉnh độ khắt khe (sửa xong lưu file là có tác dụng):
- Muốn OCR phải chắc chắn hơn mới vào "chắc chắn": tăng NGUONG_TIN_CAY_OCR
  (ví dụ 0.85), hoặc giảm (ví dụ 0.75) để dễ dãi hơn.
- Muốn báo ảnh mờ nhiều hơn: tăng CAU_HINH["nguong_do_mo"];
  muốn ít báo mờ hơn: giảm giá trị này.
- Muốn báo ảnh quá tối / quá sáng nhiều hơn: tăng nguong_do_sang_toi
  hoặc giảm nguong_do_sang_sang; ngược lại để dễ dãi hơn.
- Ảnh tối/chói khó đọc: tăng CAU_HINH["clahe_gioi_han_cat"] (ví dụ 3.0);
  nếu ảnh bị nổi hạt thì giảm về khoảng 1.5.
- Ảnh đưa vào OCR nét hơn: tăng CAU_HINH["canh_dai_chuan"] (ví dụ 2000, tốn thời gian hơn);
  máy chậm thì giảm (ví dụ 1200).
- Không tìm thấy 4 góc thẻ ở ảnh tối/chói: thử giảm canny_nguong_thap/canny_nguong_cao
  (ví dụ 20/60); nếu ảnh chụp thẻ bị lệch góc nhiều thì nới ti_le_the_toi_da (ví dụ 2.0).
- Muốn ảnh QR vẫn bị cảnh báo khi mờ/tối: để bat_L04_cho_qr = True (đã chốt).
  Nếu đặt False, ảnh đọc QR thành công sẽ bỏ qua cảnh báo ảnh.
- Tạm tắt đối chiếu số CCCD với giới tính/năm sinh: đặt bat_L08 = False.
- OCR không tự lên "Chắc chắn": đặt bat_ocr_tu_chac_chan = False (mặc định,
  an toàn hơn vì OCR có thể sai dấu dù độ tin cậy cao); chỉ QR mới tự lên
  "Chắc chắn", dữ liệu OCR phải được người dùng xác nhận.
- Không tự đổi 3 cờ đã chốt khi chưa hỏi người dùng.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 config.py
"""

# Ngưỡng độ tin cậy OCR: dưới mức này sinh lý do L05 (cần xem lại)
NGUONG_TIN_CAY_OCR = 0.8

# Ba trường bắt buộc phải có; thiếu trường nào sinh lý do L01 (chưa rõ)
TRUONG_BAT_BUOC = ["so_cccd", "ho_ten", "ngay_sinh"]

# G13: trường bắt buộc theo từng loại giấy tờ (thiếu trường nào sinh L01)
TRUONG_BAT_BUOC_THEO_LOAI = {
    # CCCD giữ nguyên 3 trường như trước G13
    "cccd": list(TRUONG_BAT_BUOC),
    # Hộ chiếu: số hộ chiếu, họ tên, ngày sinh, ngày hết hạn
    "ho_chieu": ["so_ho_chieu", "ho_ten", "ngay_sinh", "ngay_het_han"],
    # Giấy phép lái xe: số GPLX, họ tên, ngày sinh, hạng, ngày hết hạn
    "gplx": ["so_giay_phep", "ho_ten", "ngay_sinh", "hang", "ngay_het_han"],
}

# Dung lượng tối đa cho mỗi ảnh (MB); quá mức sinh lý do L03 (chưa rõ)
DUNG_LUONG_TOI_DA_MB = 5

# Đổi MB sang byte để so sánh với kích thước file thật
DUNG_LUONG_TOI_DA_BYTE = DUNG_LUONG_TOI_DA_MB * 1024 * 1024

# Các định dạng ảnh được phép tải lên ở bản đầu
DINH_DANG_ANH_CHO_PHEP = (".jpg", ".jpeg", ".png")

# G13.01: file PDF được phép tải lên cùng ảnh (chỉ ở ô tải nhiều file)
DINH_DANG_PDF_CHO_PHEP = (".pdf",)

# G13.01: số trang tối đa xử lý cho mỗi file PDF
SO_TRANG_PDF_TOI_DA = 10

# G13.01: độ phân giải (dpi) khi chuyển mỗi trang PDF thành ảnh
DPI_PDF = 200

# G13.01: cạnh dài tối đa của ảnh sau khi render PDF (điểm ảnh);
# trang khai báo lớn hơn sẽ được giảm độ phân giải cho vừa giới hạn
CANH_DAI_TOI_DA_PDF = 5000

# Cấu hình nghiệp vụ đầy đủ (đúng theo docs/CLASSIFICATION_RULES.md mục 3)
CAU_HINH = {
    # Thiếu trường nào trong đây là chua_ro (L01); giữ cho tương thích CCCD
    "truong_bat_buoc": list(TRUONG_BAT_BUOC),
    # G13: trường bắt buộc theo loại giấy tờ (cccd/ho_chieu/gplx)
    "truong_bat_buoc_theo_loai": {
        loai: list(ds) for loai, ds in TRUONG_BAT_BUOC_THEO_LOAI.items()
    },
    # Độ tin cậy OCR dưới ngưỡng này thì L05
    "nguong_tin_cay_ocr": NGUONG_TIN_CAY_OCR,
    # Phương sai Laplacian dưới mức này là ảnh mờ (ước lượng, chỉnh theo ảnh mẫu)
    "nguong_do_mo": 100.0,
    # Độ sáng trung bình dưới mức này là quá tối (ước lượng)
    "nguong_do_sang_toi": 40,
    # Độ sáng trung bình trên mức này là quá sáng (ước lượng)
    "nguong_do_sang_sang": 220,
    # Cạnh dài ảnh nhỏ hơn mức này (điểm ảnh) là quá nhỏ (ước lượng)
    "canh_nho_toi_thieu": 600,
    # G4.03: đưa cạnh dài của ảnh về đúng số điểm ảnh này (giữ nguyên tỉ lệ)
    "canh_dai_chuan": 1600,
    # G4.04: CLAHE — mức kéo tương phản tối đa; lớn quá dễ nổi hạt (thử 1.5 - 3.0)
    "clahe_gioi_han_cat": 2.0,
    # G4.04: CLAHE — số ô chia ảnh (cột, dòng) để cân bằng sáng cục bộ
    "clahe_luoi": (8, 8),
    # G4.05: Canny — ngưỡng dưới và ngưỡng trên khi dò cạnh ảnh
    "canny_nguong_thap": 50,
    "canny_nguong_cao": 150,
    # G4.05: khung phải chiếm ít nhất tỉ lệ này của diện tích ảnh mới coi là thẻ
    "ti_le_dien_tich_the": 0.10,
    # G14.01: vùng cắt thẻ cho OCR theo từng thẻ phải chiếm ít nhất tỉ lệ này
    # của diện tích ảnh; nhỏ hơn thì bỏ qua và dùng ảnh gốc như hiện tại
    "ti_le_dien_tich_the_ocr_toi_thieu": 0.04,
    # G4.05: sai lệch tối đa khi xấp xỉ đa giác (tỉ lệ theo chu vi contour)
    "sai_lech_da_giac": 0.02,
    # G4.05: thẻ CCCD có tỉ lệ cạnh dài / cạnh ngắn ~ 85,6 / 54 = 1,585
    # Chỉ nhận khung có tỉ lệ trong khoảng [ti_le_the_toi_thieu, ti_le_the_toi_da]
    "ti_le_the_toi_thieu": 1.3,
    "ti_le_the_toi_da": 1.9,
    # G4.06: kích thước thẻ sau khi nắn thẳng (tỉ lệ 85,6 x 54 mm ~ 1000 x 630)
    "the_rong_chuan": 1000,
    "the_cao_chuan": 630,
    # Tuổi nhỏ nhất / lớn nhất chấp nhận được (cho L07)
    "tuoi_toi_thieu": 0,
    "tuoi_toi_da": 120,
    # ĐÃ CHỐT: ảnh mờ/tối vẫn cảnh báo dù QR đọc được (thận trọng)
    "bat_L04_cho_qr": True,
    # ĐÃ CHỐT: bật đối chiếu số CCCD với giới tính/năm sinh
    "bat_L08": True,
    # ĐÃ CHỐT: False để không chạy OCR khi QR đã thành công (tiết kiệm thời gian)
    "bat_doi_chieu_qr_ocr": False,
    # G5.04: tỉ lệ chiều cao dòng trung vị để coi 2 đoạn chữ là cùng hàng
    # (chênh lệch tâm y nhỏ hơn tỉ lệ này * chiều cao trung vị thì gom chung dòng)
    "ti_le_lech_dong_ocr": 0.5,
    # G5.03: False = dữ liệu OCR không tự lên "Chắc chắn", luôn "Cần xem lại"
    # cho đến khi người dùng xác nhận; chỉ dữ liệu QR mới tự lên "Chắc chắn".
    # (Chưa áp dụng vào code phân loại; sẽ làm ở G7.)
    "bat_ocr_tu_chac_chan": False,
}

# Tên hiển thị (tiếng Việt có dấu) của 3 nhóm kết quả
TEN_NHOM = {
    "chac_chan": "Chắc chắn",
    "can_xem_lai": "Cần xem lại",
    "chua_ro": "Chưa rõ",
}

# Màu đại diện của 3 nhóm (dùng cho giao diện Streamlit ở G8)
MAU_NHOM = {
    "chac_chan": "#2E7D32",    # Xanh lá
    "can_xem_lai": "#F9A825",  # Vàng cam
    "chua_ro": "#C62828",      # Đỏ
}


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    import json

    print("=== CẤU HÌNH IDScanCheck ===")
    print(f"NGUONG_TIN_CAY_OCR      = {NGUONG_TIN_CAY_OCR}")
    print(f"TRUONG_BAT_BUOC         = {TRUONG_BAT_BUOC}")
    print(f"DUNG_LUONG_TOI_DA_MB    = {DUNG_LUONG_TOI_DA_MB} MB")
    print(f"DINH_DANG_ANH_CHO_PHEP  = {DINH_DANG_ANH_CHO_PHEP}")
    print(f"DINH_DANG_PDF_CHO_PHEP  = {DINH_DANG_PDF_CHO_PHEP}")
    print(f"SO_TRANG_PDF_TOI_DA     = {SO_TRANG_PDF_TOI_DA}")
    print(f"DPI_PDF                 = {DPI_PDF}")
    print(f"CANH_DAI_TOI_DA_PDF     = {CANH_DAI_TOI_DA_PDF}")
    print()
    print("CAU_HINH:")
    print(json.dumps(CAU_HINH, ensure_ascii=False, indent=2))
    print()
    print("TEN_NHOM:", json.dumps(TEN_NHOM, ensure_ascii=False))
    print("MAU_NHOM:", json.dumps(MAU_NHOM, ensure_ascii=False))
