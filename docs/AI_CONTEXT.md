# NGỮ CẢNH DỰ ÁN IDScanCheck (DÁN ĐẦU MỖI CUỘC CHAT VỚI AI)

> **Cách dùng:** mỗi lần mở cuộc trò chuyện mới với AI, dán toàn bộ nội dung file này (hoặc yêu cầu AI đọc `docs/AI_CONTEXT.md`), sau đó dán yêu cầu công việc `Gx.yy` cần làm. Prompt mẫu chi tiết nằm ở `docs/PROMPT_CHO_AI.md`.

## 1. Tóm tắt dự án

- **Tên:** IDScanCheck — công cụ cá nhân chạy trên Windows, Python 3.10, giao diện Streamlit.
- **Mục tiêu:** đọc QR/OCR ảnh **Căn cước công dân (CCCD)** → chuẩn hóa dữ liệu → kiểm tra theo bộ mã `L01..L13` → chia mỗi bản ghi vào 1 trong 3 nhóm:
  - `chac_chan` — **Chắc chắn** (xanh)
  - `can_xem_lai` — **Cần xem lại** (vàng)
  - `chua_ro` — **Chưa rõ** (đỏ)
- Người dùng rà soát, sửa trường, nhập tay, bấm "Xác nhận đúng" trên giao diện rồi xuất **Excel/CSV**.
- Người dùng là **1 người mới học lập trình**: cần code đơn giản, dễ đọc, chú thích tiếng Việt, giải thích ngắn gọn khi cần.
- **Phạm vi bản đầu:** chỉ CCCD; ảnh `jpg / jpeg / png`; tối đa **5 MB/ảnh**; **không cần AI/API key** (G6 AI và G13 mở rộng là tùy chọn, mặc định tắt).

## 2. Nguyên tắc bất di bất dịch

1. **Mặc định nghi ngờ:** chỉ xếp `chac_chan` khi có bằng chứng rõ ràng; thiếu bằng chứng → `can_xem_lai`.
2. **Không bao giờ sập:** mọi lỗi bất ngờ trong xử lý phải bắt lại và trả bản ghi `chua_ro` kèm `L13`.
3. **Không đoán dữ liệu:** trường không đọc được để `None`, không tự điền.
4. **Ưu tiên QR:** QR đọc được là nguồn chính thức; OCR chỉ dùng khi QR thất bại (hoặc để đối chiếu khi bật `bat_doi_chieu_qr_ocr`).
5. **Bảo mật:** không ghi số CCCD đầy đủ vào log (chỉ giữ 4 số cuối, dạng `********1234`); không tự lưu ảnh/dữ liệu thật ra đĩa; không commit `.env`, ảnh thật, `output/`; không bao giờ in API key ra chat/log.
6. **Ngôn ngữ:** tên biến, tên hàm, mã lý do, tên file dùng **tiếng Việt không dấu** đúng như tài liệu; thông báo hiển thị cho người dùng bằng tiếng Việt có dấu; comment bằng tiếng Việt.
7. **Tối giản, đúng phạm vi:** chỉ làm đúng việc được giao; không tự đổi cấu trúc thư mục, không tự thêm thư viện ngoài `requirements.txt` khi chưa hỏi.

## 3. Tài liệu chuẩn (AI phải đọc trước khi làm)

| File | Vai trò |
|---|---|
| `docs/CLASSIFICATION_RULES.md` | **Đặc tả nghiệp vụ bắt buộc** — nguồn chuẩn số 1 khi có khác biệt |
| `docs/BAO_CAO_HUONG_LAM_VA_PHAN_TICH_HE_THONG.md` | Phân tích kiến trúc, rủi ro, gợi ý triển khai |
| `docs/GIT_WORKFLOW.md` | Quy trình nhánh, commit, push và xử lý sự cố Git |
| `docs/PROMPT_CHO_AI.md` | Bộ prompt mẫu sẵn dán cho từng tình huống |
| `docs/LO_TRINH_CONG_VIEC.md` | Bản đọc nhanh danh sách 86 việc bắt buộc + 13 việc tùy chọn `G0..G13` (xuất từ Excel) |
| `docs/lo_trinh_tool_giay_to_ban_ca_nhan.xlsx` | Danh sách công việc `G0..G13` (sheet `Công việc`) + prompt gốc (sheet `Prompt nền`) |

> Ghi chú: sheet `Quy tắc phân loại` trong Excel là bản tóm tắt cũ (chỉ có `L01..L12`), sheet `Prompt nền` mô tả cũ cho `ly_do` (danh sách chuỗi); **luôn ưu tiên `docs/CLASSIFICATION_RULES.md`** (có đủ `L13`, `LyDo` dạng dict 3 khóa, quy tắc cứng/mềm, 18 ca kiểm thử).

## 4. Hiện trạng & cấu trúc thư mục

- Hiện tại thư mục dự án có `docs/`, `.gitignore`, `.env.example` (mẫu cho AI tùy chọn), `requirements.txt`, `venv/` (không commit), `scripts/`, `data/samples/` (30 ảnh CCCD giả + `labels.csv` + thư mục `loi/` chứa file lỗi mẫu), khung code `app/`, `core/`, `tests/`, `config.py`, `main.py` (từ G2), `core/image_io.py` (từ G3.02), `core/qr_reader.py` (từ G3.03–G3.07), `core/preprocess.py` (từ G4.01–G4.06) và `.git`. Nhánh `main` (mặc định trên GitHub) đã gộp G0 + G1 + G2 và bản bổ sung G0–G2 (PR #4, commit `14067e5`), G3.01–G3.02 (PR #5, commit `2e1e63e`), G3.03–G3.04 (PR #6, commit `7e69620`), G3.05–G3.07 (PR #7, commit `5edc43e`), G4.01–G4.02 (PR #8, commit `3493c00`), G4.03–G4.04 (PR #9, commit `8022cce`); G4.05–G4.06 đang làm trên nhánh `feat/g4-tim-goc-nan-thang`. Danh sách việc đọc nhanh ở `docs/LO_TRINH_CONG_VIEC.md`.
- G3.01–G3.02 (22/12/2026) đã xong: kiểm tra `opencv-contrib-python==4.10.0.84` (cung cấp `cv2`, không cài thêm `opencv-python`) và `pyzbar==0.1.9` (đã kèm `libzbar-64.dll`, không cần cài zbar riêng), đọc thử QR mẫu `co_qr_01.jpg` thành công; `core/image_io.py` có `doc_anh(duong_dan)` dùng `np.fromfile` + `cv2.imdecode` (đọc được đường dẫn có dấu tiếng Việt), trả ảnh numpy BGR hoặc `None`, ghi log cảnh báo rõ ràng khi file không tồn tại/rỗng/hỏng; hướng dẫn chạy thử ở `docs/HUONG_DAN_G3.md`.
- G3.03–G3.04 (22/12/2026) đã xong: `core/qr_reader.py` có `doc_qr(anh)` trả về tuple `(chuoi_qr, ten_bien_the)` (thất bại `(None, None)`, không bao giờ sập); dùng `pyzbar` giải mã QR, ưu tiên chuỗi chứa `|`, chỉ dừng khi gặp chuỗi có `|`, chuỗi không có `|` giữ làm dự phòng; biến thể giữ lại sau khi thử thực tế: `goc`, `phong_to_1_5`, `phong_to_2_0`, `lam_net` (đã bỏ `xam`, `clahe`, `xoay_90` vì không cứu được ảnh nào); 8/8 ảnh QR mẫu đọc được ngay ở `goc`; hướng dẫn và bảng kết quả ở `docs/HUONG_DAN_G3.md`.
- G3.05–G3.07 (22/12/2026) đã xong trong `core/qr_reader.py`: `tach_chuoi_qr(chuoi)` trả `(dict, ly_do)` (chỉ kiểm tra đúng 7 phần tử, cắt khoảng trắng, phần tử rỗng thành `None`, bỏ số CMND cũ); `chuyen_ngay(chuoi)` trả `(dd/mm/yyyy, ly_do)` (đủ 8 chữ số ASCII mới gọi `strptime`, để trống trả `(None, None)`); `doc_cccd_tu_qr(duong_dan)` trả `(BanGhi, ly_do)` với `nguon="qr"`, `do_tin_cay=None`, `trang_thai` để mặc định của `BanGhi` (G7 xếp nhóm); ngày sai vẫn giữ `BanGhi` và chuỗi gốc để G7 gắn `L07`; log chỉ ghi tên file + tên biến thể, không ghi nội dung QR/số CCCD.
- G4.01–G4.02 (22/12/2026) đã xong trong `core/preprocess.py`: `do_mo(anh)` trả phương sai Laplacian (float) hoặc `None`; `danh_gia_anh(anh)` trả danh sách mã cảnh báo theo thứ tự `mo`, `qua_toi`, `qua_sang`, `qua_nho` (ngưỡng đọc từ `CAU_HINH`, `qua_nho` theo cạnh dài < 600, ảnh `None`/lỗi trả `[]`); `sang_xam(anh)` chuyển BGR/BGRA sang xám, ảnh xám giữ nguyên, lỗi trả `None`; khối `__main__` in bảng số đo độ nét/độ sáng min–max theo từng nhóm ảnh mẫu (chưa đổi ngưỡng `config.py`); hướng dẫn ở `docs/HUONG_DAN_G4.md`.
- G4.03–G4.04 (22/12/2026) đã xong trong `core/preprocess.py` + `config.py`: thêm 3 khóa `CAU_HINH` (`canh_dai_chuan = 1600`, `clahe_gioi_han_cat = 2.0`, `clahe_luoi = (8, 8)`); `doi_kich_thuoc(anh, canh_dai=None)` đưa cạnh dài về đúng `canh_dai` giữ tỉ lệ (INTER_AREA khi thu nhỏ, INTER_CUBIC khi phóng to), trả mảng mới không sửa ảnh gốc, lỗi trả `None`; `tang_tuong_phan(anh, gioi_han_cat=None, luoi=None)` luôn qua `sang_xam`, dùng CLAHE, trả ảnh xám mới hoặc `None`; `__main__` lưu ảnh trước/sau CLAHE của 3 ảnh mẫu `toi`/`choi`/`mo` vào `output/clahe/` (không commit) và in độ lệch chuẩn trước/sau; hướng dẫn ở `docs/HUONG_DAN_G4.md`.
- G4.05–G4.06 (22/12/2026) đã xong trong `core/preprocess.py` + `config.py`: thêm 8 khóa `CAU_HINH` (`canny_nguong_thap = 50`, `canny_nguong_cao = 150`, `ti_le_dien_tich_the = 0.10`, `sai_lech_da_giac = 0.02`, `ti_le_the_toi_thieu = 1.3`, `ti_le_the_toi_da = 1.9`, `the_rong_chuan = 1000`, `the_cao_chuan = 630`); `tim_4_goc(anh)` dùng Canny + findContours + approxPolyDP, nhận khung 4 đỉnh lồi, diện tích ≥ 10% ảnh, tỉ lệ cạnh dài/cạnh ngắn trong `[1.3, 1.9]` (không đạt thì bỏ xét khung tiếp), trả mảng `(4, 2)` thứ tự trên-trái, trên-phải, dưới-phải, dưới-trái hoặc `None`; `ve_4_goc(anh, cac_goc)` vẽ đường viền xanh + chấm đỏ + số thứ tự lên bản sao ảnh; `nan_thang(anh, cac_goc)` dùng `getPerspectiveTransform` + `warpPerspective` về `1000 × 630`, nếu chiều cao thực > chiều rộng (thẻ chụp dọc) thì nắn khung dọc `630 × 1000` rồi xoay 90° theo chiều kim đồng hồ về khung ngang, không sửa ảnh gốc, lỗi trả `None`; `__main__` in tỉ lệ tìm thấy 4 góc theo nhóm, lưu ảnh vẽ góc vào `output/goc/` và ảnh nắn vào `output/nan_thang/` (không commit), có ca thẻ chụp dọc xoay 90° trong bộ nhớ; **quy tắc cho G4.09:** khi `tim_4_goc` trả `None` thì giữ nguyên ảnh gốc đi tiếp, không coi là lỗi (ảnh tối/chói/thiếu góc vẫn xử lý và có cảnh báo chất lượng ở nơi khác); hướng dẫn ở `docs/HUONG_DAN_G4.md`.
- G2 (21/12/2026) đã xong: tạo cấu trúc thư mục + file rỗng bằng `scripts/tao_cau_truc.py` (tạo cả `logs/`, chạy lại không ghi đè); `core/models.py` (`BanGhi` dataclass 18 trường + `LyDo` dict 3 khóa + `tao_ly_do()` + `to_dict()`); `config.py` (`NGUONG_TIN_CAY_OCR = 0.8`, `TRUONG_BAT_BUOC`, `DUNG_LUONG_TOI_DA_MB = 5`, `DINH_DANG_ANH_CHO_PHEP`, `CAU_HINH` đúng đặc tả, `TEN_NHOM`, `MAU_NHOM`); `core/logger.py` (`che_so()` → `********1234`, `BoLocCheSo` che mọi dãy 12 chữ số trong msg/args, gắn ở cả logger lẫn handler; `cau_hinh_logger()` ghi `logs/app.log` UTF-8 xoay vòng); `core/pipeline.py` có stub `process_file()` trả dữ liệu giả; `main.py` khởi tạo logger, kiểm tra file ảnh tồn tại trước khi xử lý, nhận 1+ đường dẫn ảnh và in kết quả đẹp; hướng dẫn chạy thử ở `docs/HUONG_DAN_G2.md`.
- G1 (21/12/2026) đã xong: tài liệu chốt yêu cầu + bảng so sánh loại giấy tờ + danh sách trường + tóm tắt quy tắc 3 nhóm + phác thảo 2 màn hình giao diện + hướng dẫn tạo/che ảnh ở `docs/THIET_KE_G1.md`; bộ ảnh mẫu giả sinh bằng `scripts/tao_anh_mau.py` gồm **30 ảnh** (7 nhóm × 4 ảnh: `ro_net`, `mo`, `nghieng`, `choi`, `co_qr`, `khong_qr`, `thieu_goc` + nhóm `toi` 2 ảnh) kèm `data/samples/labels.csv` (UTF-8 BOM, 13 cột, 30 dòng, số CCCD giả không trùng nhau, đúng quy ước L08) và thư mục `data/samples/loi/` chứa 3 file lỗi mẫu (`anh_qua_nho.jpg` 400×265 px, `file_hong.jpg`, `sai_dinh_dang.bmp`) + `README.md` (không tính vào 30 ảnh mẫu). Ảnh thường có độ sáng trung bình 176–191 (không vượt ngưỡng 220); `mo` có 2 ảnh mờ nhẹ (Laplacian ~12.6, chữ còn đọc được) + 2 ảnh mờ nặng (~0.5); `choi` có vệt chói chéo, độ sáng ~223 (>220 → cảnh báo `qua_sang`); `toi` làm tối mạnh, độ sáng ~30.3 (<40 → cảnh báo `qua_toi`). QR đọc được 4/4 ở `co_qr` và 4/4 ở `nghieng`; ảnh `thieu_goc` bị cắt mất QR. Chạy lại bộ ảnh: `.\venv\Scripts\python.exe -X utf8 scripts\tao_anh_mau.py`; xem thống kê số ảnh mỗi nhóm: `.\venv\Scripts\python.exe -X utf8 scripts\thong_ke_anh_mau.py` (hạt giống cố định).
- `.env.example` ở gốc dự án (bổ sung cho G0.06–G0.08 tùy chọn): chỉ ghi tên biến `API_KEY`, `MODEL_NAME` để trống kèm hướng dẫn; người dùng tự sao chép thành `.env` và điền key thật khi muốn dùng AI (G6). G0.06–G0.08 vẫn "Chưa làm" vì bản đầu không cần AI/API key.
- `.gitignore` ở gốc dự án (G0.04, 21/12/2026) bỏ qua: `venv/`, `.venv/`, `.env` + `.env.*` (trừ `.env.example`), `data/real/`, `output/`, `logs/`, `*.log`, rác Python (`__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`), `*.xlsx`/`*.csv` kết quả (trừ `docs/*.xlsx` và `data/samples/labels.csv`), file tạm `~$*.xlsx`, `*.tmp`, `Thumbs.db`, `desktop.ini`.
- Đã có repo Git local + `origin` `https://github.com/NgTrQuMinh/IDScanCheck.git`; `main` đã gộp G0 + G1 + G2 và bản bổ sung (PR #4), G3.01–G3.02 (PR #5), G3.03–G3.04 (PR #6), G3.05–G3.07 (PR #7), G4.01–G4.02 (PR #8), G4.03–G4.04 (PR #9), nhánh làm việc hiện tại là `feat/g4-tim-goc-nan-thang` (không tạo lại `git init`).
- Nếu sau này có nhánh Git chứa code tham chiếu (ví dụ `beta`), có thể xem/lấy file từ nhánh đó để tham khảo, nhưng **không sửa trực tiếp lên nhánh đó**; mọi thay đổi mới làm trên nhánh `feat/...` tách từ `main`.

Cấu trúc thư mục đích (chi tiết ở báo cáo phân tích mục 4.2):

```
IDScanCheck/
├── app/app.py                 Giao diện Streamlit (G8)
├── core/
│   ├── models.py              BanGhi, LyDo (G2.02)
│   ├── normalize.py           Chuẩn hóa dữ liệu (G7.03, G7.04, G3.06)
│   ├── logger.py              Logger + che số CCCD (G2.04)
│   ├── image_io.py            Đọc ảnh an toàn (G3.02)
│   ├── qr_reader.py           Đọc QR + tách chuỗi QR (G3.03–G3.07)
│   ├── preprocess.py          Đánh giá ảnh, nắn thẳng, tiền xử lý (G4)
│   ├── ocr.py                 PaddleOCR tiếng Việt + tách trường (G5)
│   ├── ai_client.py           AI tùy chọn, mặc định tắt (G6)
│   ├── validators.py          Kiểm tra dữ liệu, đối chiếu QR/OCR (G7)
│   ├── classifier.py          Phân loại 3 nhóm, L10, thao tác người dùng (G7)
│   ├── pipeline.py            process_file / process_nhieu (G7.10–G7.11)
│   └── exporter.py            Xuất Excel / CSV (G9)
├── data/samples/              Ảnh CCCD giả + labels.csv (được phép commit)
├── tests/                      pytest (G10)
├── scripts/                    Script thử/đánh giá theo lộ trình
├── config.py                   CAU_HINH + hằng số
├── main.py                     Dòng lệnh thử pipeline
├── requirements.txt
├── run.bat
├── .streamlit/config.toml
├── README.md
├── .gitignore
└── docs/
```

## 5. Môi trường & lệnh chạy trên máy người dùng

- Windows 10/11, **Python 3.10.11** tại `C:\Users\nguye\AppData\Local\Programs\Python\Python310\python.exe`.
- Đã kiểm tra 21/12/2026 (G0.01): `python --version`, `py --version`, `py -3.10 --version` đều trả `Python 3.10.11`; thư mục `Python310` đứng trước stub `WindowsApps` trong PATH nên lệnh `python` chạy đúng.
- Nếu sau này PowerShell trỏ stub Microsoft Store (`WindowsApps\python.exe`) hoặc gặp lỗi lạ: dùng đường dẫn đầy đủ `& "C:\Users\nguye\AppData\Local\Programs\Python\Python310\python.exe"`, `py -3.10`, hoặc `.\venv\Scripts\python.exe`.
- Đã kiểm tra 21/12/2026 (G0.02): **VS Code 1.151.1** tại `C:\Users\nguye\AppData\Local\Programs\Microsoft VS Code\bin\code.cmd`; đã cài các extension Python: `ms-python.python@2026.14.0`, `ms-python.vscode-pylance@2026.4.1`, `ms-python.debugpy@2026.6.0` (kèm `donjayamanne.python-extension-pack`, `donjayamanne.python-environment-manager`, `ms-python.vscode-python-envs`, `kevinrose.vsc-python-indent`).
- Đã tạo môi trường ảo (G0.03, 21/12/2026): `venv\` (Python 3.10.11, pip 23.0.1). Kích hoạt trong PowerShell bằng `. .\venv\Scripts\Activate.ps1`; sau khi kích hoạt, `python` trỏ `venv\Scripts\python.exe`. Đã cài thử `requests 2.34.2` trong venv và import thành công (chỉ để kiểm chứng venv).
- Nếu gặp lỗi `running scripts is disabled on this system`: do PowerShell ExecutionPolicy đang chặn script. Cách xử lý: chạy `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` rồi chọn `Y`, mở lại PowerShell; hoặc không đổi policy thì gọi trực tiếp `.\venv\Scripts\python.exe` / `.\venv\Scripts\pip.exe`.
- Tạo môi trường ảo & cài thư viện (nếu cần tạo lại):

```powershell
python -m venv venv
. .\venv\Scripts\Activate.ps1
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

- Chạy kiểm thử / biên dịch / web / CLI:

```powershell
.\venv\Scripts\python.exe -X utf8 -m pytest -q
.\venv\Scripts\python.exe -m compileall -q config.py core app main.py scripts tests
.\venv\Scripts\python.exe -m streamlit run app\app.py
.\venv\Scripts\python.exe -X utf8 main.py data\samples\co_qr\co_qr_01.jpg
```

- `requirements.txt` (G0.05, 21/12/2026) ghim 11 gói và đã cài đầy đủ vào `venv` (đúng phiên bản, `pip check` sạch, import OK; đã thử giải mã QR bằng pyzbar thành công; `paddleocr` import OK khi đã tắt MKLDNN):
  `streamlit==1.65.0`, `opencv-contrib-python==4.10.0.84`, `numpy==2.2.6`, `pillow==12.3.0`,
  `pyzbar==0.1.9`, `paddlepaddle==3.3.1`, `paddleocr==3.8.0`, `pandas==2.3.3`,
  `openpyxl==3.1.5`, `python-dotenv==1.2.4`, `pytest==9.2.0`.
  Không cài thêm `opencv-python` (dùng `opencv-contrib-python`); Excel lộ trình ghi `opencv-python` là cách ghi cũ, bản chuẩn theo tài liệu là `opencv-contrib-python`.
- `pyzbar` trên Windows: bản wheel `pyzbar==0.1.9` đã kèm `libzbar-64.dll`, không cần cài zbar riêng (chỉ dùng Python 64-bit). Trong venv còn `requests 2.34.2` (cài thử ở G0.03, cũng là phụ thuộc của `streamlit`), không ghi trong `requirements.txt`.

### Lưu ý kỹ thuật quan trọng (tránh lỗi đã gặp)

- **`requirements.txt` phải lưu UTF-8 có BOM** (3 byte đầu `EF BB BF`): pip 23.0.1 trên Windows nếu thiếu BOM sẽ báo `UnicodeDecodeError: 'charmap' codec can't decode byte ...` khi đọc chú thích tiếng Việt. Nếu sửa file bằng công cụ làm mất BOM, thêm lại BOM hoặc nâng cấp pip.
- **PaddleOCR trên Windows CPU:** đặt `os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")` **trước khi import `paddleocr`** để tránh lỗi oneDNN/MKLDNN (`ConvertPirAttribute2RuntimeAttribute`). Không import PaddleOCR ở top-level của module dùng chung (chỉ khởi tạo khi thực sự cần OCR).
- **Đường dẫn tiếng Việt có dấu:** đọc ảnh bằng `np.fromfile` + `cv2.imdecode`, **không dùng `cv2.imread`**.
- **Streamlit 1.65:** dùng `width="stretch"` thay cho `use_container_width` (tham số cũ bị deprecated); giới hạn upload 5 MB đặt trong `.streamlit/config.toml` (`maxUploadSize = 5`).
- **Excel/CSV:** cột số CCCD phải lưu dạng văn bản (`number_format = "@"`) để giữ số `0` đầu; CSV ghi `utf-8-sig` để Excel hiển thị đúng tiếng Việt.
- **File Excel đang mở trong Microsoft Excel** có thể khóa file `docs/lo_trinh...xlsx` khiến `git checkout`/`git pull` lỗi; đóng Excel trước khi thao tác Git.
- Nếu PowerShell báo exit code 1 kèm cảnh báo `pytest`/Paddle/Streamlit in ra stderr nhưng kết quả vẫn `passed`, hãy kiểm tra dòng tổng kết thay vì chỉ nhìn exit code.

## 6. Quy ước Git (tóm tắt — chi tiết ở `docs/GIT_WORKFLOW.md`)

- `main` là nhánh chính (mặc định trên GitHub), hiện đã gộp G0 (`docs/`, `.gitignore`, `.env.example`, `requirements.txt`) và G1–G2 (bộ ảnh mẫu giả, khung code `app/`, `core/`, `tests/`, `config.py`, `main.py`) cùng bản bổ sung G0–G2; G3 đang làm trên nhánh `feat/g3-quet-qr`; không tự merge code/giai đoạn mới vào `main` khi chưa thống nhất.
- Mỗi đầu việc tạo nhánh từ `main`: `feat/g<so>-<ten-khong-dau>` (ví dụ `feat/g1-thiet-ke-du-lieu-mau`, `feat/g3-quet-qr`).
- Commit theo mẫu `<loai>(<mã-việc>): mo ta tieng Viet khong dau`, loại gồm `feat`, `fix`, `docs`, `test`, `chore`, `refactor` (ví dụ `feat(G3.02): viet ham doc anh an toan`).
- Chỉ `git add <file>` cụ thể, **không dùng `git add .`**.
- Không commit: `.env*` (trừ `.env.example`), `data/real/`, `output/`, `venv/`, `__pycache__/`, `.pytest_cache/`, `logs/`, `*.xlsx`/`*.csv` kết quả, file tạm `~$*.xlsx`; **ngoại lệ được commit:** `docs/*.xlsx` và `data/samples/labels.csv`.

## 7. Quy trình bắt buộc khi AI nhận việc

1. Đọc đúng tài liệu liên quan và mã việc `Gx.yy` được giao trước khi code.
2. Nếu thiếu thông tin quan trọng: hỏi lại **tối đa 1 câu**, không tự đoán; việc lớn thì nêu kế hoạch ngắn (file sẽ sửa) trước khi code.
3. Chỉ sửa/tạo file thuộc phạm vi việc này; giữ nguyên cấu trúc và tên đã quy định.
4. Sau khi sửa: chạy `compileall` và `pytest` (nếu đã có test); sửa đến khi xanh mới báo xong.
5. Báo cáo cuối ngắn gọn: file đã sửa, cách chạy thử, kết quả kiểm tra, việc còn lại (nếu có).
6. Nếu AI lan man hoặc tự ý đổi thứ khác: dừng lại, chỉ làm đúng yêu cầu được giao.

## 8. Những điều AI không được làm

- Không đưa bản ghi vào `chac_chan` khi còn bất kỳ lý do nào (trừ khi người dùng xác nhận đúng và chỉ còn lý do mềm theo mục 8 của `CLASSIFICATION_RULES.md`).
- Không tự điền dữ liệu không đọc được; không bỏ qua lỗi bằng cách đoán mò.
- Không để chương trình sập vì ảnh hoặc dữ liệu xấu.
- Không ghi số CCCD đầy đủ, nội dung OCR/QR đầy đủ hoặc API key vào log/chat/ảnh chụp màn hình.
- Không tự đổi mã lý do, thứ tự ưu tiên nhóm, tên biến/hàm đã quy định hoặc ngưỡng trong `CAU_HINH`.
- Không tự đổi 3 cờ đã chốt: `bat_L04_cho_qr = True`, `bat_L08 = True`, `bat_doi_chieu_qr_ocr = False`.
- Không dùng ảnh CCCD thật khi phát triển; chỉ dùng ảnh giả/đã che.
