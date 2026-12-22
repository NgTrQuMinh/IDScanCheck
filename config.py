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
- Muốn ảnh QR vẫn bị cảnh báo khi mờ/tối: để bat_L04_cho_qr = True (đã chốt).
  Nếu đặt False, ảnh đọc QR thành công sẽ bỏ qua cảnh báo ảnh.
- Tạm tắt đối chiếu số CCCD với giới tính/năm sinh: đặt bat_L08 = False.
- Không tự đổi 3 cờ đã chốt khi chưa hỏi người dùng.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 config.py
"""

# Ngưỡng độ tin cậy OCR: dưới mức này sinh lý do L05 (cần xem lại)
NGUONG_TIN_CAY_OCR = 0.8

# Ba trường bắt buộc phải có; thiếu trường nào sinh lý do L01 (chưa rõ)
TRUONG_BAT_BUOC = ["so_cccd", "ho_ten", "ngay_sinh"]

# Dung lượng tối đa cho mỗi ảnh (MB); quá mức sinh lý do L03 (chưa rõ)
DUNG_LUONG_TOI_DA_MB = 5

# Đổi MB sang byte để so sánh với kích thước file thật
DUNG_LUONG_TOI_DA_BYTE = DUNG_LUONG_TOI_DA_MB * 1024 * 1024

# Các định dạng ảnh được phép tải lên ở bản đầu
DINH_DANG_ANH_CHO_PHEP = (".jpg", ".jpeg", ".png")

# Cấu hình nghiệp vụ đầy đủ (đúng theo docs/CLASSIFICATION_RULES.md mục 3)
CAU_HINH = {
    # Thiếu trường nào trong đây là chua_ro (L01)
    "truong_bat_buoc": list(TRUONG_BAT_BUOC),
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
    # Tuổi nhỏ nhất / lớn nhất chấp nhận được (cho L07)
    "tuoi_toi_thieu": 0,
    "tuoi_toi_da": 120,
    # ĐÃ CHỐT: ảnh mờ/tối vẫn cảnh báo dù QR đọc được (thận trọng)
    "bat_L04_cho_qr": True,
    # ĐÃ CHỐT: bật đối chiếu số CCCD với giới tính/năm sinh
    "bat_L08": True,
    # ĐÃ CHỐT: False để không chạy OCR khi QR đã thành công (tiết kiệm thời gian)
    "bat_doi_chieu_qr_ocr": False,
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
    print()
    print("CAU_HINH:")
    print(json.dumps(CAU_HINH, ensure_ascii=False, indent=2))
    print()
    print("TEN_NHOM:", json.dumps(TEN_NHOM, ensure_ascii=False))
    print("MAU_NHOM:", json.dumps(MAU_NHOM, ensure_ascii=False))
