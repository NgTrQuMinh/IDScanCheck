# Lịch sử phiên bản

## [1.0.0] - 31/12/2026

### Thêm

- Giao diện Streamlit cục bộ: tải nhiều ảnh/PDF, chụp ảnh từ trình duyệt, xem 3 nhóm kết quả, sửa nhanh, nhập tay, thay ảnh và phóng to ảnh gốc.
- Đọc QR và OCR cho CCCD; chuẩn hóa, kiểm tra theo bộ mã `L01`–`L13`, phân loại **Chắc chắn / Cần xem lại / Chưa rõ** và phát hiện trùng số CCCD trong lô.
- Hỗ trợ hộ chiếu (MRZ TD3) và giấy phép lái xe (GPLX), gồm nhận diện MRZ khi OCR tách/gộp dòng và bộ nhãn GPLX theo mẫu 2025 công khai.
- Xuất kết quả Excel 4 sheet hoặc CSV UTF-8-SIG; chọn phạm vi xuất và cảnh báo/xác nhận khi còn bản ghi nghi ngờ.
- Chế độ dòng lệnh `main.py` cho ảnh/PDF, mặc định che số CCCD.
- Che số CCCD trên bảng và trong log, dọn ảnh tạm trong `%TEMP%`, script kiểm tra lộ bí mật.
- Chạy kiểm thử offline bằng pytest, kiểm tra biên dịch, `pip check` và `git diff --check`.

### Sửa

- Giữ `loai_giay_to` đã nhận diện khi rơi vào nhánh lỗi `L02`.
- Rà và mở rộng bộ nhãn GPLX, tránh nhận nhầm nhãn trong giá trị hoặc câu khác.
- Sửa bộ dò MRZ để đọc được dòng OCR bị tách mảnh hoặc gộp dòng.

### Tài liệu

- Bổ sung README hướng dẫn cài đặt, cấu hình, sử dụng, kiểm thử, lưu ý bảo mật, badge công nghệ và ảnh chụp màn hình.
- Ghim đúng phiên bản các thư viện trực tiếp trong `requirements.txt`.
- Bổ sung giấy phép MIT trong `LICENSE`.
