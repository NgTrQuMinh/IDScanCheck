# LỘ TRÌNH CÔNG VIỆC — BẢN ĐỌC NHANH CHO AI

- **Nguồn:** `docs/lo_trinh_tool_giay_to_ban_ca_nhan.xlsx` (sheet `Công việc`), xuất ngày 21/12/2026.
- **Quy mô:** 86 việc bắt buộc + 13 việc tùy chọn. **Trạng thái hiện tại (22/12/2026):** G0.01–G0.05, G1.01–G1.07, G2.01–G2.05, G3.01–G3.07, G4.01–G4.06 đã **Hoàn thành**; các việc còn lại "Chưa làm" (hoặc "Đang làm" nếu đã đổi trong Excel). G0.06–G0.08 (API key AI) là việc tùy chọn, bỏ qua ở bản đầu — chỉ bổ sung sẵn file mẫu `.env.example` (không có key thật) để dùng khi làm G6.
- **Cách dùng:** file này để AI đọc nhanh danh sách đầu việc. Nội dung chi tiết (Cách làm / Prompt mẫu cho AI) vẫn lấy từ cột tương ứng trong Excel; prompt khởi đầu và mẫu dán ở `docs/PROMPT_CHO_AI.md`.
- **Thứ tự làm:** G0 → G1 → G2 → G3 → G4 → G5 → G7 → G8 → G9 → G10 → G11 → G12; **G6 (AI) và G13 (mở rộng)** làm sau, là việc tùy chọn.
- **Trạng thái trong file này** là ảnh chụp lúc xuất/cập nhật. Khi hoàn thành việc, cập nhật cột `Trạng thái` trong Excel (và ghi chú ngày/ghi chú nếu cần), sau đó cập nhật dòng tương ứng trong file này.

---

## G0. Chuẩn bị

Số việc bắt buộc: **5** | Tổng số việc: **8**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G0.01 | Môi trường | Cài Python 3.10 trở lên | Cao | 0.5 | Hoàn thành |
| G0.02 | Môi trường | Cài VS Code và extension Python | Cao | 0.5 | Hoàn thành |
| G0.03 | Môi trường | Tạo thư mục dự án và môi trường ảo (venv) | Cao | 0.5 | Hoàn thành |
| G0.04 | Môi trường | Tạo Git repo và file .gitignore | Trung bình | 0.5 | Hoàn thành |
| G0.05 | Môi trường | Cài các thư viện cơ bản và tạo requirements.txt | Cao | 0.5 | Hoàn thành |
| G0.06 | API | Lấy API key AI (chỉ cần nếu dùng bước AI, có thể làm sau) | Tùy chọn | 0.5 | Chưa làm |
| G0.07 | API | Lưu API key vào file .env | Tùy chọn | 0.5 | Chưa làm |
| G0.08 | API | Chạy thử 1 lệnh gọi API | Tùy chọn | 1 | Chưa làm |

## G1. Thiết kế & dữ liệu mẫu

Số việc bắt buộc: **7** | Tổng số việc: **7**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G1.01 | Yêu cầu | Chốt loại giấy tờ hỗ trợ ở bản đầu | Cao | 1 | Hoàn thành |
| G1.02 | Yêu cầu | Chốt danh sách trường và tên biến thống nhất | Cao | 1 | Hoàn thành |
| G1.03 | Yêu cầu | Chốt quy tắc phân 3 nhóm: Chắc chắn / Cần xem lại / Chưa rõ | Cao | 1.5 | Hoàn thành |
| G1.04 | Yêu cầu | Phác thảo giao diện (giấy hoặc Figma) | Trung bình | 1.5 | Hoàn thành |
| G1.05 | Dữ liệu mẫu | Thu thập 20 đến 30 ảnh giấy tờ mẫu | Cao | 2 | Hoàn thành |
| G1.06 | Dữ liệu mẫu | Gắn nhãn đáp án đúng cho từng ảnh (labels.csv) | Cao | 2 | Hoàn thành |
| G1.07 | Dữ liệu mẫu | Chia ảnh theo nhóm chất lượng | Trung bình | 0.5 | Hoàn thành |

## G2. Khung dự án

Số việc bắt buộc: **5** | Tổng số việc: **5**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G2.01 | Cấu trúc | Tạo cấu trúc thư mục và file rỗng | Cao | 0.5 | Hoàn thành |
| G2.02 | Cấu trúc | Viết mô hình dữ liệu BanGhi | Cao | 1.5 | Hoàn thành |
| G2.03 | Cấu trúc | Viết file cấu hình config.py | Cao | 1 | Hoàn thành |
| G2.04 | Cấu trúc | Viết logger che số CCCD | Trung bình | 1.5 | Hoàn thành |
| G2.05 | Cấu trúc | Viết main.py chạy thử bằng dòng lệnh | Trung bình | 1 | Hoàn thành |

## G3. Quét QR CCCD

Số việc bắt buộc: **8** | Tổng số việc: **8**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G3.01 | Cài đặt | Cài opencv-python và pyzbar, kiểm tra chạy được | Cao | 1 | Hoàn thành |
| G3.02 | Đọc QR | Hàm đọc ảnh từ đường dẫn | Cao | 1 | Hoàn thành |
| G3.03 | Đọc QR | Hàm phát hiện và giải mã QR | Cao | 2 | Hoàn thành |
| G3.04 | Đọc QR | Thử lại QR bằng các biến thể ảnh | Trung bình | 2 | Hoàn thành |
| G3.05 | Tách dữ liệu | Tách chuỗi QR theo dấu \| | Cao | 2 | Hoàn thành |
| G3.06 | Tách dữ liệu | Chuyển ngày ddmmyyyy sang dd/mm/yyyy | Cao | 1 | Hoàn thành |
| G3.07 | Tách dữ liệu | Trả kết quả thành BanGhi | Cao | 1 | Hoàn thành |
| G3.08 | Kiểm tra | Chạy thử toàn bộ ảnh mẫu có QR và ghi tỉ lệ | Cao | 1 | Chưa làm |

## G4. Tiền xử lý ảnh

Số việc bắt buộc: **7** | Tổng số việc: **7**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G4.01 | Đánh giá ảnh | Đo độ mờ của ảnh | Cao | 1.5 | Hoàn thành |
| G4.02 | Chuẩn hóa | Đổi ảnh sang thang xám | Trung bình | 0.5 | Hoàn thành |
| G4.03 | Chuẩn hóa | Resize về kích thước hợp lý | Trung bình | 1 | Hoàn thành |
| G4.04 | Chuẩn hóa | Tăng tương phản (CLAHE) | Trung bình | 2 | Hoàn thành |
| G4.05 | Căn chỉnh | Tìm 4 góc của thẻ trong ảnh | Trung bình | 3 | Hoàn thành |
| G4.06 | Căn chỉnh | Nắn thẳng thẻ (perspective transform) | Trung bình | 3 | Hoàn thành |
| G4.07 | Đóng gói | Gộp thành hàm preprocess(anh) | Cao | 1 | Chưa làm |

## G5. OCR

Số việc bắt buộc: **7** | Tổng số việc: **7**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G5.01 | Cài đặt | Cài PaddleOCR (hoặc VietOCR) và chạy thử | Cao | 2 | Chưa làm |
| G5.02 | Cài đặt | Cấu hình tiếng Việt và kiểm tra dấu | Cao | 1 | Chưa làm |
| G5.03 | Đọc chữ | Hàm ocr_anh(anh) trả về danh sách dòng chữ | Cao | 3 | Chưa làm |
| G5.04 | Đọc chữ | Sắp xếp các dòng theo thứ tự đọc | Trung bình | 2 | Chưa làm |
| G5.05 | Đọc chữ | Gắn cờ dòng có độ tin cậy thấp | Cao | 1 | Chưa làm |
| G5.06 | Trích trường | Tách trường từ văn bản OCR bằng quy tắc (chưa dùng AI) | Trung bình | 4 | Chưa làm |
| G5.07 | Đánh giá | Đo độ chính xác OCR trên ảnh mẫu | Cao | 3 | Chưa làm |

## G6. AI chuẩn hóa (tùy chọn)

Số việc bắt buộc: **0** | Tổng số việc: **6**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G6.01 | Prompt | Thiết kế JSON schema cho từng loại giấy tờ | Tùy chọn | 2 | Chưa làm |
| G6.02 | Prompt | Viết prompt hệ thống cho AI | Tùy chọn | 2 | Chưa làm |
| G6.03 | Gọi API | Hàm gọi AI với văn bản OCR | Tùy chọn | 2 | Chưa làm |
| G6.04 | Gọi API | Xử lý lỗi, timeout và thử lại tự động | Tùy chọn | 2 | Chưa làm |
| G6.05 | Gọi API | Phân tích JSON trả về an toàn | Tùy chọn | 1 | Chưa làm |
| G6.06 | Đánh giá | Đo độ chính xác sau bước AI và so với chỉ dùng quy tắc | Tùy chọn | 3 | Chưa làm |

## G7. Kiểm tra & phân 3 nhóm

Số việc bắt buộc: **11** | Tổng số việc: **11**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G7.01 | Quy tắc | Kiểm tra số CCCD đủ 12 chữ số | Cao | 0.5 | Chưa làm |
| G7.02 | Quy tắc | Kiểm tra ngày sinh hợp lệ | Cao | 1 | Chưa làm |
| G7.03 | Quy tắc | Kiểm tra giới tính chỉ là Nam hoặc Nữ | Trung bình | 0.5 | Chưa làm |
| G7.04 | Quy tắc | Chuẩn hóa họ tên | Trung bình | 1 | Chưa làm |
| G7.05 | Quy tắc | Đối chiếu số CCCD với giới tính và năm sinh | Trung bình | 2 | Chưa làm |
| G7.06 | Quy tắc | Đối chiếu kết quả QR với kết quả OCR | Trung bình | 2 | Chưa làm |
| G7.07 | Phân loại | Hàm gom các lý do nghi ngờ cho 1 bản ghi | Cao | 1.5 | Chưa làm |
| G7.08 | Phân loại | Hàm phân loại 3 nhóm | Cao | 2 | Chưa làm |
| G7.09 | Phân loại | Phát hiện trùng số CCCD giữa các ảnh | Trung bình | 1 | Chưa làm |
| G7.10 | Pipeline | Ghép toàn bộ thành hàm process_file(duong_dan) | Cao | 3 | Chưa làm |
| G7.11 | Pipeline | Xử lý nhiều ảnh và gom theo nhóm | Cao | 1.5 | Chưa làm |

## G8. Giao diện Streamlit

Số việc bắt buộc: **17** | Tổng số việc: **17**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G8.01 | Cài đặt | Cài Streamlit và chạy trang mẫu | Cao | 1 | Chưa làm |
| G8.02 | Bố cục | Tiêu đề, mô tả ngắn và hướng dẫn 3 bước | Cao | 1.5 | Chưa làm |
| G8.03 | Bố cục | Chủ đề màu sáng, gọn | Trung bình | 1 | Chưa làm |
| G8.04 | Tải ảnh | Ô kéo thả nhiều ảnh cùng lúc | Cao | 1 | Chưa làm |
| G8.05 | Tải ảnh | Giới hạn loại file và dung lượng | Trung bình | 1 | Chưa làm |
| G8.06 | Xử lý | Nút 'Bắt đầu trích xuất' kèm thanh tiến độ | Cao | 1.5 | Chưa làm |
| G8.07 | Xử lý | Thông báo lỗi dễ hiểu cho người dùng | Cao | 1.5 | Chưa làm |
| G8.08 | Kết quả | Thẻ thống kê 3 nhóm ở đầu trang kết quả | Cao | 1 | Chưa làm |
| G8.09 | Kết quả | Tạo 3 tab theo nhóm | Cao | 1 | Chưa làm |
| G8.10 | Kết quả | Tab Chắc chắn: bảng dữ liệu cho sửa nhanh | Cao | 2 | Chưa làm |
| G8.11 | Kết quả | Tab Cần xem lại: ảnh trái, form phải, hiện lý do | Cao | 3 | Chưa làm |
| G8.12 | Kết quả | Tab Chưa rõ: ảnh, lý do, nhập tay hoặc thay ảnh | Cao | 3 | Chưa làm |
| G8.13 | Kết quả | Chuyển bản ghi giữa các nhóm khi người dùng xác nhận | Cao | 2 | Chưa làm |
| G8.14 | Kết quả | Phóng to ảnh để đối chiếu | Thấp | 1.5 | Chưa làm |
| G8.15 | Trải nghiệm | Nút 'Xóa tất cả và làm lại' | Trung bình | 1 | Chưa làm |
| G8.16 | Trải nghiệm | Làm đẹp tổng thể | Trung bình | 2 | Chưa làm |
| G8.17 | Trải nghiệm | Thanh trượt chỉnh độ khắt khe ngay trên giao diện | Trung bình | 1.5 | Chưa làm |

## G9. Xuất dữ liệu

Số việc bắt buộc: **7** | Tổng số việc: **7**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G9.01 | Excel | Xuất file .xlsx 3 sheet theo nhóm | Cao | 2 | Chưa làm |
| G9.02 | Excel | Thêm cột Trạng thái và Lý do ở sheet Cần xem lại và Chưa rõ | Cao | 1 | Chưa làm |
| G9.03 | Excel | Định dạng đẹp | Trung bình | 1.5 | Chưa làm |
| G9.04 | Excel | Giữ số CCCD dạng văn bản | Cao | 1 | Chưa làm |
| G9.05 | CSV | Xuất file .csv mã hóa UTF-8-SIG | Trung bình | 0.5 | Chưa làm |
| G9.06 | Tải về | Nút tải file trong giao diện | Cao | 1 | Chưa làm |
| G9.07 | Tải về | Chặn hoặc cảnh báo khi xuất dữ liệu chưa kiểm tra | Trung bình | 1 | Chưa làm |

## G10. Kiểm thử

Số việc bắt buộc: **5** | Tổng số việc: **5**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G10.01 | Tự động | Unit test cho các hàm kiểm tra dữ liệu | Trung bình | 3 | Chưa làm |
| G10.02 | Tự động | Test cho hàm tách chuỗi QR | Trung bình | 2 | Chưa làm |
| G10.03 | Tự động | Test cho hàm phân loại 3 nhóm | Cao | 2 | Chưa làm |
| G10.04 | Thủ công | Chạy toàn bộ ảnh mẫu và ghi bảng kết quả | Cao | 3 | Chưa làm |
| G10.05 | Thủ công | Thử các tình huống xấu | Cao | 3 | Chưa làm |

## G11. Bảo mật cơ bản

Số việc bắt buộc: **3** | Tổng số việc: **3**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G11.01 | Dữ liệu | Không lưu ảnh và dữ liệu sau khi xử lý xong | Cao | 2 | Chưa làm |
| G11.02 | Dữ liệu | Che số CCCD khi hiển thị ở chỗ không cần thiết | Trung bình | 1 | Chưa làm |
| G11.03 | Dữ liệu | Bảo vệ API key | Cao | 1 | Chưa làm |

## G12. Đóng gói cho dễ dùng

Số việc bắt buộc: **4** | Tổng số việc: **4**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G12.01 | Đóng gói | Cập nhật requirements.txt chính xác | Cao | 0.5 | Chưa làm |
| G12.02 | Đóng gói | Viết README hướng dẫn cài và chạy | Trung bình | 1.5 | Chưa làm |
| G12.03 | Tiện dùng | Tạo file chạy bằng 1 cú bấm đúp (run.bat) | Cao | 1 | Chưa làm |
| G12.04 | Tiện dùng | Dùng thử với 20 ảnh thật của bạn trong tuần đầu và ghi lại chỗ khó dùng | Cao | 2 | Chưa làm |

## G13. Mở rộng (làm khi cần)

Số việc bắt buộc: **0** | Tổng số việc: **4**

| Mã | Nhóm việc | Công việc | Ưu tiên | Giờ | Trạng thái |
|---|---|---|---|---|---|
| G13.01 | Mở rộng | Nhận file PDF nhiều trang | Tùy chọn | 3 | Chưa làm |
| G13.02 | Mở rộng | Chụp trực tiếp bằng camera điện thoại | Tùy chọn | 3 | Chưa làm |
| G13.03 | Mở rộng | Hỗ trợ Hộ chiếu (đọc 2 dòng MRZ) | Tùy chọn | 8 | Chưa làm |
| G13.04 | Mở rộng | Hỗ trợ Giấy phép lái xe | Tùy chọn | 8 | Chưa làm |

---

## Ghi chú cho AI

- Khi được giao một mã việc `Gx.yy`, đọc đúng dòng đó và các tài liệu liên quan trước khi code.
- Đặc tả nghiệp vụ chuẩn là `docs/CLASSIFICATION_RULES.md`; ngữ cảnh và quy ước chung ở `docs/AI_CONTEXT.md`; prompt mẫu ở `docs/PROMPT_CHO_AI.md`.
- Một số việc trong Excel dùng cách mô tả cũ (ví dụ "Excel 4 sheet", "ly_do là danh sách chuỗi"); khi khác với `docs/CLASSIFICATION_RULES.md` hoặc `docs/BAO_CAO_HUONG_LAM_VA_PHAN_TICH_HE_THONG.md` bản cập nhật thì ưu tiên tài liệu `.md` mới và hỏi lại người dùng nếu cần chốt.
- Dữ liệu thật/ảnh CCCD thật/số CCCD thật/API key: không dán vào chat, không đưa vào code hay log.
