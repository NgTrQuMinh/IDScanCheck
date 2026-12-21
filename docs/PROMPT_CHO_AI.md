# BỘ PROMPT MẪU CHO AI (IDScanCheck)

> Mỗi dòng trong sheet `Công việc` của `docs/lo_trinh_tool_giay_to_ban_ca_nhan.xlsx` là **1 đầu việc** (xem nhanh danh sách ở `docs/LO_TRINH_CONG_VIEC.md`). Quy trình gợi ý: mở chat mới → dán **Prompt 1** → dán prompt của dòng việc tương ứng → làm xong, chạy thử, rồi mới sang dòng tiếp theo.
>
> Không bao giờ dán ảnh CCCD thật, số CCCD thật hay API key vào chat với AI.

---

## Prompt 1 — Khởi đầu cuộc trò chuyện mới

```text
Bạn là lập trình viên Python hỗ trợ tôi xây dựng tool IDScanCheck (Windows, Python 3.10, Streamlit)

Trước khi làm bất cứ việc gì, hãy đọc các file sau trong thư mục dự án:
- docs/AI_CONTEXT.md (ngữ cảnh, quy ước, môi trường)
- docs/CLASSIFICATION_RULES.md (đặc tả nghiệp vụ bắt buộc)
- docs/GIT_WORKFLOW.md (quy trình Git)
- docs/LO_TRINH_CONG_VIEC.md (danh sách đầu việc G0..G13)

Nguyên tắc bắt buộc:
1. Chỉ làm đúng đầu việc tôi giao; không tự làm trước việc khác, không đổi cấu trúc thư mục, không thêm thư viện ngoài requirements.txt khi chưa hỏi.
2. Tên biến/hàm/mã lý do dùng tiếng Việt không dấu đúng đặc tả; thông báo cho người dùng bằng tiếng Việt có dấu; code có chú thích tiếng Việt dễ hiểu.
3. Không đoán dữ liệu; không bao giờ để chương trình sập vì ảnh/dữ liệu xấu (lỗi bất ngờ → chua_ro + L13).
4. Không ghi số CCCD đầy đủ vào log; không lưu ảnh/dữ liệu thật ra đĩa.
5. Sau khi sửa code, luôn chạy compileall và pytest (nếu có) rồi báo cáo ngắn: file đã sửa, cách chạy thử, kết quả kiểm tra, việc còn lại.

Nếu thiếu thông tin quan trọng, hỏi tôi tối đa 1 câu, không tự đoán. Hãy xác nhận đã hiểu ngắn gọn và chờ tôi giao việc tiếp theo.
```

---

## Prompt 2 — Giao một đầu việc `Gx.yy` (dùng cho từng dòng Excel)

Thay các chỗ `<...>` bằng nội dung dòng tương ứng trong Excel (cột `Mã`, `Công việc`, `Cách làm / Ghi chú kỹ thuật`, `Prompt mẫu cho AI`) hoặc trong bản đọc nhanh `docs/LO_TRINH_CONG_VIEC.md` (chi tiết/prompt gốc vẫn lấy ở Excel):

```text
Đọc docs/AI_CONTEXT.md, docs/CLASSIFICATION_RULES.md và tài liệu liên quan trước khi làm.

Đầu việc: <Gx.yy> — <tên công việc>.
Yêu cầu chi tiết: <dán cách làm / prompt mẫu của dòng việc>.
Kết quả cần đạt: <mô tả ngắn file/hàm/hành vi mong muốn>.
Ràng buộc: chỉ sửa các file thuộc phạm vi việc này; giữ nguyên code đang chạy được; không đổi tên biến/hàm đã có trong đặc tả; không tự đổi 3 cờ đã chốt trong CAU_HINH.

Sau khi làm:
- Chạy compileall và pytest (nếu có test).
- Tự kiểm tra lại các trường hợp biên và lỗi bất ngờ.
- Báo cáo: file đã sửa, cách chạy thử, kết quả kiểm tra.
```

---

## Prompt 3 — Khi code bị lỗi

```text
Tôi chạy code trên và bị lỗi sau (nguyên văn):
<dán toàn bộ thông báo lỗi>

File/đoạn code liên quan:
<dán code hoặc đường dẫn file>

Hãy:
1. Giải thích nguyên nhân bằng ngôn ngữ đơn giản cho người mới.
2. Sửa tối thiểu, không đổi phần khác, không thêm thư viện ngoài requirements.txt.
3. Chạy lại kiểm tra và báo cáo kết quả.
```

---

## Prompt 4 — Nhờ AI tự kiểm tra / rà soát bảo mật

```text
Đóng vai người kiểm tra code nghiêm khắc. Rà soát đoạn code/file sau theo các tiêu chí:
- Có chỗ nào dễ sập khi gặp ảnh lỗi, file rỗng, quá 5 MB, sai định dạng, dữ liệu None không?
- Có chỗ nào làm lộ số CCCD đầy đủ ra log/giao diện/đĩa/chat, hoặc làm lộ API key không?
- Có chỗ nào vi phạm docs/CLASSIFICATION_RULES.md (thứ tự ưu tiên nhóm, mã lý do cứng/mềm, không đoán dữ liệu) không?
- Có chỗ nào tự ý điền dữ liệu không đọc được hoặc bỏ qua lỗi không?

File/code cần rà soát: <đường dẫn hoặc dán code>

Chỉ ra lỗi tiềm ẩn kèm cách sửa cụ thể; không viết lại toàn bộ nếu không cần.
```

---

## Prompt 5 — Nhờ viết test

```text
Viết test pytest cho <tên hàm/file> trong thư mục tests/.
Yêu cầu:
- Bao gồm: ca đúng, ca sai, ca biên, ca bất thường (dữ liệu None, rỗng, ký tự lạ).
- Dùng dữ liệu giả 100% (không dùng thông tin CCCD thật).
- Nếu là phân loại: bám sát 18 ca bắt buộc ở mục 9 của docs/CLASSIFICATION_RULES.md.
- Tên test tiếng Việt không dấu, có chú thích ngắn bằng tiếng Việt.
Sau khi viết, chạy pytest và sửa đến khi xanh.
```

---

## Prompt 6 — Lấy code tham khảo từ nhánh `beta` (nếu có)

Dùng khi repo có nhánh `beta` chứa bản code hoàn chỉnh trước đó và bạn muốn dùng lại một phần (không phải lúc nào cũng có nhánh này):

```text
Trong repo có nhánh beta chứa bản code tham khảo. Hãy xem file <đường dẫn file> ở nhánh beta (ví dụ bằng git show beta:<đường dẫn>), đối chiếu với docs/CLASSIFICATION_RULES.md và yêu cầu hiện tại, rồi điều chỉnh cho đúng đầu việc tôi đang làm.

Không chép mù quáng; không sửa trực tiếp lên nhánh beta; mọi thay đổi làm trên nhánh feat/... hiện tại.
```

Lệnh Git thủ công để lấy 1 file từ `beta` (nếu bạn tự làm):

```powershell
git show beta:core/models.py > core/models.py
# hoặc lấy cả file vào nhánh hiện tại:
git checkout beta -- core/models.py
```

---

## Prompt 7 — Commit và push đúng quy chuẩn

```text
Kiểm tra git status và git diff trước khi commit.
Chỉ stage các file thuộc đầu việc <Gx.yy> (dùng git add <file> cụ thể, KHÔNG dùng git add .).
Đảm bảo không có .env, data/real/, output/, venv/, __pycache__/, logs/, file tạm ~$*.xlsx hay dữ liệu thật.
Tạo commit theo mẫu: feat(Gx.yy): mo ta tieng Viet khong dau (hoặc fix/docs/test/chore/refactor tuỳ loại việc).
Nếu chưa có nhánh: tạo nhánh feat/g<so>-<ten-khong-dau> từ main trước khi commit.
Push lên origin và báo lại tên nhánh + commit hash.
```

---

## Prompt 8 — Khi AI lan man hoặc tự ý đổi cấu trúc

```text
Dừng lại. Chỉ làm đúng yêu cầu sau, giữ nguyên cấu trúc thư mục và quy ước trong docs/AI_CONTEXT.md:
<nhắc lại đúng việc cần làm>

Không thêm chức năng khác, không đổi tên file/hàm đã có, không thêm thư viện ngoài requirements.txt.
```

---

## Prompt 9 — Khi muốn hiểu code

```text
Hãy giải thích đoạn code sau theo từng khối bằng ví dụ đời thường, chỉ ra dòng nào quan trọng nhất và nếu bỏ dòng đó đi thì chuyện gì xảy ra. Giải thích ngắn gọn cho người mới học lập trình:

<dán code hoặc đường dẫn file>
```

---

## Mẹo ngắn

- Làm lần lượt **từng dòng** trong sheet `Công việc` từ G0 đến G12; xong một dòng, chạy thử rồi mới sang dòng sau.
- Giai đoạn G6 (AI) và G13 (mở rộng) là **tùy chọn**, làm sau khi bản chính chạy ổn định.
- Gặp lỗi: dán **nguyên văn** thông báo lỗi, không tóm tắt.
- Ghi lại prompt nào cho kết quả tốt vào cột `Ghi chú của tôi` trong Excel.
- Không dán ảnh CCCD thật, số CCCD thật hoặc API key vào chat; chỉ dùng ảnh mẫu giả.
