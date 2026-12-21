# QUY TRÌNH GIT & MẸO PROMPT AI HÀNG NGÀY

> Cập nhật: 21/12/2026. Quy trình dành cho 1 người làm, dễ hiểu cho người mới.

## 0. Mô hình nhánh hiện tại

- `main` là nhánh chính (mặc định trên GitHub) và **chỉ chứa tài liệu trong `docs/`**. Không tự ý đưa code hoặc dữ liệu khác lên `main` khi chưa thống nhất.
- Mỗi giai đoạn làm trên một nhánh riêng tách từ `main`: `feat/g<so>-<ten-khong-dau>` (ví dụ `feat/g3-quet-qr`).
- Commit trên nhánh đó rồi push lên GitHub để sao lưu/làm tiếp.
- Nếu repo có nhánh `beta` chứa bản code tham chiếu: **chỉ đọc hoặc lấy file từ `beta`**, không sửa trực tiếp lên `beta`.

## 1. Chuẩn bị lần đầu

**Trường hợp A — repo GitHub đã có dữ liệu, muốn tải về thư mục mới:**

```powershell
git clone https://github.com/NgTrQuMinh/IDScanCheck.git
cd IDScanCheck
git config user.name "Ten cua ban"
git config user.email "email@cua-ban.com"
git status
```

**Trường hợp B — thư mục dự án đã có sẵn file (ví dụ chỉ có `docs/`) nhưng chưa có `.git`, repo GitHub đang trống:**

```powershell
# Chạy ngay trong thư mục dự án IDScanCheck
git init
git config user.name "Ten cua ban"
git config user.email "email@cua-ban.com"
git remote add origin https://github.com/NgTrQuMinh/IDScanCheck.git
git checkout -b main
git add docs
git commit -m "docs: cap nhat tai lieu huong dan cho AI"
git push -u origin main
```

- Chỉ thêm `remote origin` một lần. Kiểm tra bằng `git remote -v`; nếu đã có thì bỏ qua dòng `git remote add`.
- Không dùng `git add .` — liệt kê thư mục/file cụ thể như `git add docs`.
- Kiểm tra đang đứng đúng nhánh: `git branch` (dấu `*` là nhánh hiện tại).

## 2. Bắt đầu giai đoạn mới

```powershell
git checkout main
git pull
git checkout -b feat/g3-quet-qr
```

Thay `g3-quet-qr` bằng tên giai đoạn/việc đang làm. Không dùng chung một nhánh cho nhiều giai đoạn.

## 3. Trong lúc làm

Trước khi commit, luôn xem mình đang thay đổi gì:

```powershell
git status
git diff
```

Stage **từng file cụ thể** đã sửa (không dùng `git add .`):

```powershell
git add core/models.py core/normalize.py
git commit -m "feat(G2.02): viet mo hinh du lieu BanGhi"
git push -u origin feat/g3-quet-qr
```

- Commit theo mẫu: `<loai>(<mã-việc>): mo ta tieng Viet khong dau`.
- Loại commit: `feat`, `fix`, `docs`, `test`, `chore`, `refactor`.
- Ví dụ: `feat(G3.02): viet ham doc anh an toan`, `fix(G5.03): tat MKLDNN truoc khi import paddleocr`, `docs(G0.03): cap nhat huong dan cai dat`.
- Mỗi commit nên gọn theo 1 đầu việc nhỏ; không gom nhiều giai đoạn vào một commit.
- Lần push đầu tiên của nhánh mới dùng `-u`; các lần sau chỉ cần `git push`.

## 4. Checklist trước khi commit (bắt buộc)

- [ ] `git status` không có file nhạy cảm hoặc file rác.
- [ ] **Không commit:** `.env` / `.env.*` (trừ `.env.example`), `data/real/`, `output/`, `venv/`, `__pycache__/`, `.pytest_cache/`, `logs/`, file tạm `~$*.xlsx`, `*.xlsx`/`*.csv` kết quả.
- [ ] **Được phép commit:** `docs/*.xlsx` (file lộ trình), `data/samples/labels.csv` và ảnh mẫu giả trong `data/samples/`.
- [ ] Đã chạy kiểm tra: `compileall` và `pytest` (nếu có test) đều xanh.
- [ ] Commit message đúng mẫu, tiếng Việt không dấu, ghi đúng mã việc `Gx.yy`.

Nếu lỡ stage nhầm file cấm:

```powershell
git restore --staged .env
# hoặc bỏ file rác khỏi Git nhưng vẫn giữ trên đĩa:
git rm --cached duong_dan_file
```

Sau đó thêm file đó vào `.gitignore` và commit phần `.gitignore` riêng.

## 5. Lấy code tham khảo từ nhánh `beta` (nếu có)

Xem nội dung 1 file:

```powershell
git show beta:core/models.py
```

Lấy 1 file vào nhánh hiện tại:

```powershell
git checkout beta -- core/models.py
```

Lưu ý: chỉ lấy file cần dùng rồi đối chiếu với `docs/CLASSIFICATION_RULES.md` và đầu việc đang làm; không chép nguyên xi nếu khác đặc tả, không sửa trực tiếp lên `beta`.

## 6. Xử lý sự cố thường gặp

- **Push hỏi tài khoản/mật khẩu:** dùng Git Credential Manager (trên Windows thường có sẵn). Đăng nhập GitHub một lần, sau đó Git sẽ tự lưu. Tuyệt đối không gõ token vào chat hoặc file trong repo.
- **`fatal: not a git repository`:** đang đứng sai thư mục hoặc thư mục chưa có `.git`. Chạy `Get-Location` để kiểm tra; nếu đúng thư mục dự án thì làm theo mục 1 (clone hoặc `git init`).
- **`error: Your local changes...` / `index.lock`:** thường do file đang mở trong Excel/VS Code hoặc thao tác Git bị ngắt. Đóng chương trình đang khóa file (nhất là `docs/lo_trinh...xlsx`), chờ vài giây rồi chạy lại. Không xóa `index.lock` khi vẫn còn tiến trình Git đang chạy.
- **File Excel báo bị khóa khi checkout/pull:** đóng Microsoft Excel trước khi chạy lệnh Git.
- **`git push` bị từ chối vì lịch sử khác nhau:** hỏi lại trước khi dùng `--force`; không tự ý force-push lên `main` hoặc `beta`.
- **Muốn kiểm tra đang ở nhánh nào / đã push chưa:** `git status --short --branch`.
- **Xóa nhánh local đã xong:** `git branch -d ten-nhanh` (chỉ xóa khi đã chắc chắn).

## 7. Mẹo làm việc với AI

- Dùng bộ prompt mẫu trong `docs/PROMPT_CHO_AI.md`: dán **Prompt 1** ở đầu mỗi cuộc trò chuyện mới, rồi dán prompt của đầu việc `Gx.yy` cần làm.
- Không dán ảnh CCCD thật, số CCCD thật hoặc API key vào chat với AI; chỉ dùng ảnh giả/đã che.
- **Khi code bị lỗi:** dán nguyên văn thông báo lỗi, kèm tên file/đoạn code liên quan; yêu cầu AI giải thích ngắn gọn nguyên nhân và sửa tối thiểu, không đổi phần khác.
- **Khi AI viết lan man / tự ý đổi cấu trúc:** "Dừng lại. Chỉ làm đúng yêu cầu sau, giữ nguyên cấu trúc thư mục và quy ước trong `docs/AI_CONTEXT.md`: [nhắc lại việc cần làm]."
- **Khi nhờ AI kiểm tra code:** "Đóng vai người kiểm tra code nghiêm khắc. Rà soát đoạn code sau xem có chỗ nào dễ sập khi gặp ảnh lỗi, hoặc làm lộ số CCCD ra log/ổ đĩa không: [dán code]."
- Làm **từng đầu việc nhỏ**, chạy thử ngay rồi mới sang việc tiếp theo; xong việc thì cập nhật trạng thái trong Excel lộ trình (nếu có) và commit.
