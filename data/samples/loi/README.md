# File lỗi mẫu (không tính vào 30 ảnh mẫu)

- `anh_qua_nho.jpg`: ảnh hợp lệ nhưng cạnh dài 400 px (< 600) → cảnh báo `qua_nho` / `L04`.
- `file_hong.jpg`: không giải mã được thành ảnh → `L03` (chua_ro).
- `sai_dinh_dang.bmp`: đuôi không thuộc jpg/jpeg/png → `L03` (chua_ro).

Ca quá 5 MB không lưu sẵn trong Git để tránh phình repo; sẽ tạo file tạm khi chạy test (G3/G10).
