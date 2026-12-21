# BÁO CÁO HƯỚNG LÀM & PHÂN TÍCH HỆ THỐNG — IDScanCheck

- **Ngày lập:** 21/12/2026
- **Người lập:** AI hỗ trợ phân tích (theo yêu cầu người dùng)
- **Cập nhật:** 21/12/2026 — đồng bộ với đặc tả đã chốt và bộ tài liệu tối ưu cho AI.
- **Tài liệu nguồn đã đọc:**
  - `docs/lo_trinh_tool_giay_to_ban_ca_nhan.xlsx` (5 sheet: Tổng quan, Công việc, Quy tắc phân loại, Prompt nền, Hướng dẫn)
  - `docs/CLASSIFICATION_RULES.md` — đặc tả kiểm tra & phân loại 3 nhóm (nguồn chuẩn số 1)
  - `docs/GIT_WORKFLOW.md` — quy trình Git & mẹo prompt AI
  - `docs/AI_CONTEXT.md`, `docs/PROMPT_CHO_AI.md` — ngữ cảnh và prompt mẫu dán cho AI
- **Hiện trạng mã nguồn (21/12/2026):** thư mục dự án chỉ có `docs/`; chưa có mã nguồn và chưa có `.git` local. Repo GitHub `NgTrQuMinh/IDScanCheck` hiện đang trống. Các thư mục con `G0...` → `G13...` và `Image/` đang trống, dùng để lưu ghi chú/ảnh minh họa sau này.

> **Thứ tự ưu tiên khi có khác biệt:** `docs/CLASSIFICATION_RULES.md` là đặc tả chuẩn cho nghiệp vụ kiểm tra/phân loại; `lo_trinh...xlsx` là danh sách công việc và prompt. Sheet "Quy tắc phân loại" trong Excel là bản tóm tắt cũ (chỉ có L01–L12), được thay thế bởi `CLASSIFICATION_RULES.md`. Sheet "Prompt nền" trong Excel dùng cách mô tả cũ cho `ly_do` (danh sách chuỗi); bản chuẩn dùng `LyDo` dạng dictionary 3 khóa như mục 4.3.
>
> **Ghi chú cập nhật:** 3 cờ `[CẦN XÁC NHẬN]` đã được chốt (mục 5.1), `BanGhi` bổ sung `do_tin_cay_truong` và `truong_khac_qr_ocr`, giới hạn đầu vào và các mã `L02`/`L05`/`L09` đã được làm rõ. Tên file trong mục 4.2 đã chốt (bỏ nhãn "đề xuất tên"). Nếu dùng lại code từ nhánh `beta` (nếu có), xem điểm khác biệt ở mục 5.4. Quy trình Git mới ở `GIT_WORKFLOW.md`; bộ prompt mẫu ở `PROMPT_CHO_AI.md` và ngữ cảnh dán đầu chat ở `AI_CONTEXT.md`.

---

## 1. Tóm tắt điều hành

IDScanCheck là công cụ cá nhân chạy trên Windows: người dùng tải nhiều ảnh giấy tờ (bản đầu: CCCD) lên giao diện Streamlit → hệ thống đọc QR (ưu tiên) hoặc tiền xử lý ảnh + OCR → chuẩn hóa & kiểm tra dữ liệu → chia mỗi bản ghi vào 1 trong 3 nhóm **Chắc chắn / Cần xem lại / Chưa rõ** → người dùng rà soát, sửa, xác nhận ngay trên giao diện → xuất Excel/CSV.

**Hướng làm được đề xuất:**

1. Làm đúng lộ trình G0 → G12 theo thứ tự, mỗi giai đoạn một nhánh Git `feat/...`, commit theo từng đầu việc.
2. Tách bạch **core xử lý** (không phụ thuộc giao diện) và **app Streamlit**. Dùng `main.py` chạy dòng lệnh để nghiệm thu core trước khi làm UI.
3. Bản đầu chỉ dùng **QR + OCR + quy tắc** (không cần AI/API key). Hoãn G6 (AI chuẩn hóa) và G13 (mở rộng) đến khi bản chính chạy ổn định.
4. Nguyên tắc bất di bất dịch: **mặc định nghi ngờ** — chỉ `chac_chan` khi có bằng chứng rõ ràng; **không tự đoán dữ liệu**; **không bao giờ để chương trình sập vì ảnh lỗi**.
5. 3 cờ cấu hình đã chốt (mục 5.1); các ngưỡng trong `config.py` chỉ là ước lượng ban đầu, sẽ tinh chỉnh bằng ảnh mẫu giả.

---

## 2. Mục tiêu, phạm vi & nguyên tắc thiết kế

### 2.1. Mục tiêu

- Nhập: nhiều file ảnh `jpg/jpeg/png` (bản đầu: CCCD gắn chip; các loại khác ở G13).
- Xử lý: đọc QR; nếu không có QR thì tiền xử lý ảnh + OCR (PaddleOCR tiếng Việt — thay thế được bằng VietOCR/EasyOCR nếu trục trặc); tách trường bằng quy tắc; kiểm tra; phân 3 nhóm.
- Con người kiểm soát: xem ảnh gốc đối chiếu, sửa trường, nhập tay, xác nhận đúng, chuyển nhóm.
- Xuất: Excel (định dạng cuối chốt ở G9: nhiều sheet theo nhóm hoặc 1 sheet `KetQua`) + CSV UTF-8-SIG.
- Quy mô: công cụ cá nhân, chạy local, ưu tiên dễ hiểu — dễ bảo trì hơn là tối ưu hiệu năng.

### 2.2. Ngoài phạm vi bản đầu

- Bước AI chuẩn hóa (G6) và API key — chỉ làm sau, khi thấy thật sự cải thiện độ chính xác so với OCR + quy tắc.
- PDF nhiều trang, chụp camera, hộ chiếu MRZ, giấy phép lái xe (G13).
- Google Sheets, xử lý song song quy mô lớn, triển khai server.

### 2.3. Nguyên tắc thiết kế (bắt buộc)

1. **Mặc định nghi ngờ:** thiếu bằng chứng → `can_xem_lai`; có lý do nặng → `chua_ro`.
2. **Không sập:** mọi lỗi bất ngờ được bắt trong pipeline và trả về bản ghi `chua_ro` kèm `L13`.
3. **Không đoán:** trường không đọc được để `None`.
4. **Ưu tiên QR:** QR đọc được là nguồn chính thức; OCR chỉ dùng khi QR thất bại (hoặc đối chiếu nếu bật `bat_doi_chieu_qr_ocr`).
5. **Cấu hình tập trung:** ngưỡng, trường bắt buộc, cờ bật/tắt nằm trong `CAU_HINH` ở `config.py`; code chỉ đọc, không hard-code, không tự sửa ngưỡng.
6. **Bảo mật:** không ghi số CCCD đầy đủ vào log (chỉ giữ 4 số cuối); không lưu ảnh/dữ liệu sau xử lý; không đưa `.env`, ảnh thật, output lên Git.
7. **Ngôn ngữ:** tên biến/hàm/mã lý do tiếng Việt không dấu, đúng như tài liệu; thông báo hiển thị cho người dùng bằng tiếng Việt có dấu.

---

## 3. Nguồn tài liệu & hiện trạng

| Hạng mục | Hiện trạng |
|---|---|
| Mã nguồn | Chưa có file code nào trong thư mục hiện tại |
| Git | Chưa có `.git` local; repo GitHub hiện trống; sẽ khởi tạo/clone ở G0.04 |
| Tài liệu nghiệp vụ | `CLASSIFICATION_RULES.md` (đã cập nhật, đầy đủ, chuẩn) |
| Tài liệu công việc | `lo_trinh_tool_giay_to_ban_ca_nhan.xlsx` — 86 việc bắt buộc + 13 việc tùy chọn |
| Tài liệu Git/AI | `GIT_WORKFLOW.md`, `AI_CONTEXT.md`, `PROMPT_CHO_AI.md` |
| Thư mục giai đoạn | `docs/G0 ... G13`, `docs/Image` — đang trống, dùng để lưu ghi chú/ảnh minh họa/hướng dẫn từng giai đoạn sau này |

---

## 4. Phân tích hệ thống

### 4.1. Kiến trúc tổng thể

```
┌──────────────────────────────────────────────┐
│  app/app.py  (Streamlit UI)                  │
│  upload ảnh → gọi pipeline → 3 tab, thẻ số   │
│  liệu, sửa/nhập tay/xác nhận, tải Excel/CSV  │
└───────────────────┬──────────────────────────┘
                    │ gọi hàm (không chứa nghiệp vụ)
┌───────────────────▼──────────────────────────┐
│  core/pipeline.py                            │
│  process_file() → process_nhieu()            │
└──┬────────┬──────────┬──────────┬────────────┘
   │        │          │          │
┌──▼───┐ ┌──▼─────┐ ┌──▼─────┐ ┌──▼──────────┐
│ image│ │ qr     │ │ ocr    │ │ ai_client    │
│ _io  │ │ reader │ │ (tùy   │ │ (tùy chọn G6)│
│      │ │        │ │ chọn)  │ │              │
└──┬───┘ └────────┘ └────────┘ └──────────────┘
   │  ┌──────────────┐  ┌──────────────┐
   │  │ preprocess   │  │ validators   │
   │  │ (G4)         │  │ classifier   │
   │  └──────────────┘  └──────────────┘
   │  ┌──────────────┐  ┌──────────────┐
   └─►│ models.py    │  │ exporter.py  │
      │ config.py    │  │ logger.py    │
      └──────────────┘  └──────────────┘
```

- **UI không chứa nghiệp vụ:** mọi kiểm tra/phân loại gọi lại hàm trong `core/`, để test bằng pytest và chạy CLI độc lập được.
- **Một nguồn sự thật cho trạng thái UI (đề xuất):** `st.session_state` giữ một danh sách `BanGhi` chuẩn; 3 tab và số liệu chỉ là **lọc theo `trang_thai`**. Khi người dùng sửa/nhập/xác nhận → cập nhật bản ghi → chạy lại kiểm tra (+ kiểm tra trùng cả lô) → `st.rerun()`. Cách này tránh lệch số liệu giữa thẻ thống kê và tab.
- **`process_nhieu`** vẫn trả dict 3 danh sách để dùng CLI/test; UI chuyển về danh sách chuẩn ngay sau khi nhận.

### 4.2. Cấu trúc thư mục chuẩn

```
IDScanCheck/
├── app/app.py                  # Giao diện Streamlit (G8)
├── core/
│   ├── models.py               # BanGhi, LyDo (G2.02)
│   ├── normalize.py            # Chuẩn hóa dữ liệu (G3.06, G7.03–G7.04)
│   ├── logger.py               # logging + che số CCCD (G2.04)
│   ├── image_io.py             # doc_anh (G3.02)
│   ├── qr_reader.py            # doc_qr (G3.03) + biến thể ảnh (G3.04)
│   ├── preprocess.py           # Đánh giá ảnh, nắn thẳng, tiền xử lý (G4)
│   ├── ocr.py                  # PaddleOCR tiếng Việt + tách trường (G5)
│   ├── validators.py           # Kiểm tra dữ liệu, đối chiếu QR/OCR (G7)
│   ├── classifier.py           # phan_loai, phat_hien_trung, thao tác người dùng (G7)
│   ├── pipeline.py             # process_file, process_nhieu (G7.10–G7.11)
│   ├── exporter.py             # xuat_excel, xuat_csv (G9)
│   └── ai_client.py            # (tùy chọn G6)
├── data/
│   ├── samples/{ro_net,mo,nghieng,co_qr,khong_qr,thieu_goc}/
│   └── samples/labels.csv      # dữ liệu giả, được phép commit
├── tests/                      # pytest (G10 + test trong G3, G7)
├── output/                     # kết quả xuất — KHÔNG commit
├── scripts/
│   ├── tao_anh_mau.py          # Sinh ảnh CCCD giả + labels (G1)
│   ├── thu_qr_hang_loat.py     # Thống kê đọc QR (G3.08)
│   ├── danh_gia.py             # Đánh giá OCR theo labels (G5.07)
│   └── thu_toan_bo.py          # Chạy toàn bộ pipeline, đo thời gian (G10)
├── config.py                   # CAU_HINH + hằng số — BẮT BUỘC
├── main.py                     # CLI thử pipeline — BẮT BUỘC
├── requirements.txt
├── pytest.ini
├── run.bat
├── .streamlit/config.toml
├── .env                        # KHÔNG commit
├── .env.example
├── .gitignore
├── README.md
└── docs/
```

> Tên file trong cây trên đã chốt; khi làm từng giai đoạn giữ đúng tên này, không tự đổi khi chưa hỏi người dùng.

### 4.3. Mô hình dữ liệu

#### `BanGhi` (dataclass trong `core/models.py`, có `to_dict()`)

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `ten_file` | str | Tên file ảnh gốc |
| `so_cccd` | str \| None | Luôn là chuỗi, không dùng số nguyên (tránh mất số 0 đầu) |
| `ho_ten` | str \| None | |
| `ngay_sinh` | str \| None | `dd/mm/yyyy` |
| `gioi_tinh` | str \| None | `Nam` hoặc `Nữ` |
| `que_quan`, `noi_thuong_tru` | str \| None | |
| `ngay_cap`, `ngay_het_han` | str \| None | `dd/mm/yyyy`, không bắt buộc |
| `nguon` | str | `qr`, `ocr`, `ai`, `tay` |
| `do_tin_cay` | float \| None | 0..1; chỉ có khi `nguon` là `ocr` hoặc `ai` |
| `do_tin_cay_truong` | dict[str, float] \| None | Độ tin cậy OCR theo từng trường (khóa là tên trường); `None` nếu không có. Dùng sinh `L05` theo từng trường |
| `truong_khac_qr_ocr` | list[str] | Các trường QR và OCR khác nhau sau chuẩn hóa (khi bật `bat_doi_chieu_qr_ocr`); dùng cho `L09` |
| `canh_bao_anh` | list[str] | `mo`, `qua_toi`, `qua_sang`, `qua_nho` |
| `nhap_tay` | bool | True nếu có trường do người dùng nhập tay |
| `da_xac_nhan` | bool | True sau khi bấm "Xác nhận đúng" |
| `trang_thai` | str | `chac_chan`, `can_xem_lai`, `chua_ro` |
| `ly_do` | list[LyDo] | Danh sách lý do nghi ngờ |

#### `LyDo` (dict 3 khóa)

```python
{
  "ma": "L06",                # mã chuẩn L01..L13
  "truong": "so_cccd",        # trường liên quan để UI tô vàng; None nếu lý do chung
  "thong_bao": "Số CCCD chỉ có 11 chữ số"  # câu hiển thị cho người dùng
}
```

#### Cấu hình mặc định `CAU_HINH` trong `config.py`

| Khóa | Mặc định | Ý nghĩa |
|---|---|---|
| `truong_bat_buoc` | `["so_cccd", "ho_ten", "ngay_sinh"]` | Thiếu trường nào → `chua_ro` (L01) |
| `nguong_tin_cay_ocr` | `0.8` | Dưới ngưỡng → L05 |
| `nguong_do_mo` | `100.0` | Phương sai Laplacian dưới mức → ảnh mờ (ước lượng) |
| `nguong_do_sang_toi` | `40` | Độ sáng trung bình dưới → quá tối |
| `nguong_do_sang_sang` | `220` | Độ sáng trung bình trên → quá sáng |
| `canh_nho_toi_thieu` | `600` | Cạnh dài ảnh nhỏ hơn → quá nhỏ |
| `tuoi_toi_thieu` | `0` | Tuổi nhỏ nhất chấp nhận |
| `tuoi_toi_da` | `120` | Tuổi lớn nhất chấp nhận |
| `bat_L04_cho_qr` | `True` | Đã chốt: ảnh mờ/tối vẫn cảnh báo (L04) dù QR đọc được |
| `bat_L08` | `True` | Đã chốt: bật đối chiếu số CCCD với giới tính/năm sinh; cần tự kiểm chứng quy ước chính thức |
| `bat_doi_chieu_qr_ocr` | `False` | Đã chốt: không chạy OCR khi QR đã thành công (tiết kiệm thời gian) |

Ngoài `CAU_HINH`, cần các hằng khác theo lộ trình: `DUNG_LUONG_TOI_DA_MB = 5`, tên/màu 3 nhóm, giới hạn trang PDF (G13 sau), v.v.

### 4.4. Quy tắc kiểm tra — bảng mã lý do L01–L13

Cột **Loại**: **cứng** = phải sửa dữ liệu mới hết lý do; **mềm** = người dùng có thể "Xác nhận đúng" để bỏ qua sau khi xem ảnh.

| Mã | Điều kiện | `truong` | Nhóm đích | Loại | Nguồn áp dụng |
|---|---|---|---|---|---|
| **L01** | Có ≥1 trường trong `truong_bat_buoc` là `None`/rỗng sau chuẩn hóa (1 lý do/trường thiếu) | trường thiếu | `chua_ro` | cứng | mọi nguồn |
| **L02** | Không có QR đọc được và: OCR không trả dòng chữ nào, hoặc OCR có chữ nhưng không tách được trường CCCD nào, hoặc không tìm thấy giấy tờ trong ảnh | `None` | `chua_ro` | cứng | mọi nguồn |
| **L03** | File không giải mã được thành ảnh, hoặc sai loại file cho phép (`jpg/jpeg/png`), hoặc lớn hơn 5 MB | `None` | `chua_ro` | cứng | mọi nguồn |
| **L04** | `canh_bao_anh` không rỗng (mờ/tối/sáng/nhỏ). Bỏ qua nếu `nguon == "qr"` và `bat_L04_cho_qr == False` | `None` | `can_xem_lai` | mềm | `ocr`, `ai` (và `qr` khi `bat_L04_cho_qr == True`) |
| **L05** | Với mỗi trường bắt buộc lấy từ OCR: độ tin cậy của trường (`do_tin_cay_truong[trường]`, nếu thiếu thì dùng `do_tin_cay`) < `nguong_tin_cay_ocr`, hoặc cả hai đều `None`; một lý do cho mỗi trường không đạt | trường liên quan | `can_xem_lai` | mềm | `ocr`, `ai` |
| **L06** | `so_cccd` có giá trị nhưng không khớp `^\d{12}$` | `so_cccd` | `can_xem_lai` | cứng | mọi nguồn |
| **L07** | `ngay_sinh` có giá trị nhưng sai `dd/mm/yyyy`, ngày không tồn tại, ở tương lai, hoặc tuổi ngoài `[tuoi_toi_thieu, tuoi_toi_da]` | `ngay_sinh` | `can_xem_lai` | cứng | mọi nguồn |
| **L08** | Chỉ khi `bat_L08 == True` và đã qua L06, L07 và có `gioi_tinh`: chữ số thứ 4 không khớp giới tính/thế kỷ, hoặc chữ số 5–6 không khớp 2 số cuối năm sinh | `so_cccd` | `can_xem_lai` | mềm | mọi nguồn |
| **L09** | Chỉ khi `bat_doi_chieu_qr_ocr == True` và có cả QR lẫn OCR: mỗi trường trong `truong_khac_qr_ocr` khác nhau sau chuẩn hóa là một lý do (giữ giá trị QR) | trường khác nhau | `can_xem_lai` | mềm | `qr` + `ocr` |
| **L10** | Cùng `so_cccd` hợp lệ xuất hiện ở ≥2 bản ghi trong cùng lô; gắn cho tất cả bản ghi trùng | `so_cccd` | `can_xem_lai` | mềm | mọi nguồn |
| **L11** | `ho_ten` có chữ số hoặc ký tự ngoài chữ cái, khoảng trắng, dấu gạch ngang, dấu chấm | `ho_ten` | `can_xem_lai` | mềm | mọi nguồn |
| **L12** | `nhap_tay == True` và `da_xac_nhan == False` | `None` | `can_xem_lai` | mềm | `tay` |
| **L13** | Có ngoại lệ không lường trước trong quá trình xử lý | `None` | `chua_ro` | cứng | mọi nguồn |

Lưu ý phân biệt: **thiếu** (`so_cccd = None` → L01) khác **có nhưng sai** (`so_cccd = "12345678901"` → L06). "Có giá trị" nghĩa là khác `None` và khác chuỗi rỗng sau `strip()`.

### 4.5. Quy tắc xếp nhóm `phan_loai` (theo thứ tự ưu tiên, dừng ở điều kiện đầu tiên đúng)

1. Có bất kỳ lý do `L01`, `L02`, `L03`, `L13` → `chua_ro`.
2. Còn bất kỳ lý do nào khác → `can_xem_lai`.
3. Không còn lý do nào, xét bằng chứng:
   - `nguon == "qr"` → `chac_chan`.
   - `nguon` là `ocr`/`ai` và `do_tin_cay >= nguong_tin_cay_ocr` → `chac_chan`.
   - `da_xac_nhan == True` → `chac_chan`.
4. Còn lại (thiếu bằng chứng) → `can_xem_lai`.

### 4.6. Chuẩn hóa dữ liệu (chạy trước khi kiểm tra)

- Mọi chuỗi: `strip()`, gộp nhiều khoảng trắng thành một, Unicode NFC.
- `so_cccd`: chỉ bỏ khoảng trắng và dấu chấm; giữ nguyên dấu gạch ngang `-` và ký tự khác để L06 phát hiện.
- `ngay_sinh`, `ngay_cap`, `ngay_het_han`: nếu nhận `ddmmyyyy`, `dd-mm-yyyy`, `dd.mm.yyyy` → đổi về `dd/mm/yyyy`; không đổi được thì giữ nguyên để L07 phát hiện.
- `gioi_tinh`: đổi về `Nam`/`Nữ` (không phân biệt hoa/thường): `Nam`, `Male`, `M` → `Nam`; `Nữ`, `Nu`, `Female`, `F` → `Nữ`; không nhận ra → `None`.
- `ho_ten`: viết hoa chữ cái đầu mỗi từ, giữ nguyên dấu tiếng Việt.

### 4.7. Quy trình xử lý một lô ảnh (thứ tự bắt buộc)

**Với mỗi ảnh** (bọc toàn bộ trong `try/except`; lỗi bất ngờ → bản ghi rỗng kèm `L13`):

1. Đọc ảnh — không giải mã được, sai loại file hoặc quá 5 MB → `L03`, dừng.
2. Đánh giá ảnh → ghi `canh_bao_anh`.
3. Thử đọc QR — thành công → `nguon = "qr"`, tách trường; nếu `bat_doi_chieu_qr_ocr == True` thì vẫn chạy OCR để ghi `truong_khac_qr_ocr` (dữ liệu chính thức vẫn là QR), rồi sang bước 6.
4. QR thất bại → tiền xử lý → OCR; không có dòng chữ nào hoặc có chữ nhưng không tách được trường CCCD nào → `L02`, dừng.
5. Tách trường từ OCR, `nguon = "ocr"`, ghi `do_tin_cay` và `do_tin_cay_truong` (nếu bật AI → `nguon = "ai"`).
6. Chuẩn hóa dữ liệu (4.6).
7. Chạy các kiểm tra: `L01`, `L06`, `L07`, `L08` (nếu bật), `L11`, `L05`, `L04`, và `L09` (nếu bật).
8. Xếp nhóm tạm bằng `phan_loai`.

**Sau khi xử lý xong toàn bộ lô:**

9. Kiểm tra `L10` (trùng CCCD) trên cả lô, gắn lý do cho mọi bản ghi trùng.
10. Xếp nhóm lại bằng `phan_loai` cho tất cả bản ghi.

### 4.8. Thao tác người dùng & chuyển trạng thái

| Tình huống | Hành động | Kết quả |
|---|---|---|
| `chua_ro` | Nhập tay đủ trường bắt buộc | Chạy lại toàn bộ kiểm tra; đặt `nguon = "tay"`, `nhap_tay = True`; gắn `L12` → `can_xem_lai`. **Không bao giờ lên thẳng `chac_chan`** |
| `can_xem_lai` | Bấm "Xác nhận đúng" | Chạy lại kiểm tra: nếu còn lý do **cứng** → giữ nhóm, hiện lý do; nếu chỉ còn lý do **mềm** → đặt `da_xac_nhan = True`, xóa các lý do mềm → `chac_chan` |
| Bất kỳ nhóm nào | Sửa một trường | Đặt `da_xac_nhan = False`, chạy lại toàn bộ kiểm tra, kể cả `L10` cho cả lô; xếp nhóm lại theo 4.5 |
| `chac_chan` | Sửa và phát sinh lý do | Tự động về `can_xem_lai` hoặc `chua_ro` |

Sau mỗi thao tác phải cập nhật số lượng trên thẻ thống kê và tên các tab.

### 4.9. Phân rã module theo giai đoạn

| Giai đoạn | Nội dung chính | Hàm/file chính |
|---|---|---|
| **G0** | Môi trường, Git, `.gitignore`, requirements | `requirements.txt`, `.gitignore`, `.env` |
| **G1** | Chốt yêu cầu, quy tắc, giao diện; dữ liệu mẫu giả + `labels.csv` | `data/samples/...` |
| **G2** | Khung dự án | `core/models.py`, `config.py`, `core/logger.py` (`che_so`), `main.py` |
| **G3** | Đọc ảnh & QR | `core/image_io.py` (`doc_anh`), `core/qr_reader.py` (`doc_qr`), `tach_chuoi_qr`, `chuyen_ngay`, `doc_cccd_tu_qr`, script `thu_qr_hang_loat.py` |
| **G4** | Tiền xử lý ảnh | `core/preprocess.py`: `do_mo`, `danh_gia_anh`, `sang_xam`, `doi_kich_thuoc`, `tang_tuong_phan`, `tim_4_goc`, `nan_thang`, `preprocess` |
| **G5** | OCR | `core/ocr.py` (`ocr_anh`), `sap_xep_dong`, `lay_canh_bao_ocr`, `tach_truong_tu_ocr`, script `danh_gia.py` |
| **G6** (tùy chọn) | AI chuẩn hóa | `core/ai_client.py` (`chuan_hoa_bang_ai`), `doc_json_an_toan` |
| **G7** | Kiểm tra & phân loại | `core/normalize.py`, `core/validators.py`, `core/classifier.py`, `core/pipeline.py`; các hàm: `kiem_tra_so_cccd`, `kiem_tra_ngay_sinh`, `chuan_hoa_gioi_tinh`, `chuan_hoa_ho_ten`, `doi_chieu_so_cccd`, `doi_chieu_qr_ocr`, `thu_thap_ly_do`, `phan_loai`, `phat_hien_trung`, `process_file`, `process_nhieu` |
| **G8** | Giao diện Streamlit | `app/app.py`, `.streamlit/config.toml` |
| **G9** | Xuất dữ liệu | `core/exporter.py`: `xuat_excel`, `xuat_csv`, nút tải về trên UI |
| **G10** | Kiểm thử | `tests/` (pytest), `scripts/thu_toan_bo.py`, danh sách 15 tình huống xấu |
| **G11** | Bảo mật cơ bản | Rà soát lưu dữ liệu, che CCCD, bảo vệ API key |
| **G12** | Đóng gói | `requirements.txt` chính xác, `README.md`, `run.bat`, ghi chú dùng thử 20 ảnh |
| **G13** (tùy chọn) | Mở rộng | `pdf_thanh_anh`, `st.camera_input`, `doc_mrz`, tách trường giấy phép lái xe |

---

## 5. Điểm cần chốt trước khi code (khoảng trống & rủi ro nghiệp vụ)

### 5.1. Các cờ cấu hình đã chốt

| Cờ | Giá trị mặc định | Lý do / lưu ý |
|---|---|---|
| `bat_L04_cho_qr` | `True` | Thận trọng: QR đọc được nhưng ảnh mờ/tối vẫn sinh `L04` → `can_xem_lai`. Muốn bỏ qua cảnh báo ảnh khi QR thành công thì đổi thành `False` |
| `bat_L08` | `True` | Bật đối chiếu chữ số thứ 4/5–6 của số CCCD với giới tính/năm sinh. Quy ước số CCCD vẫn phải tự kiểm chứng với nguồn chính thức trước khi dùng dữ liệu thật; nếu chưa chắc thì tắt cờ này |
| `bat_doi_chieu_qr_ocr` | `False` | Không chạy OCR khi QR đã thành công (tiết kiệm thời gian). Bật `True` nếu muốn đối chiếu QR/OCR → sinh `L09`, ghi `truong_khac_qr_ocr` |

Không tự đổi 3 cờ này khi chưa hỏi người dùng.

### 5.2. Dữ liệu/nghiệp vụ cần tự xác minh với nguồn chính thức

- **Định dạng chuỗi QR CCCD:** thứ tự trường, dấu phân cách `|`, số phần tử (tài liệu mô tả 7 phần: số CCCD, số CMND cũ bỏ qua, họ tên, ngày sinh, giới tính, địa chỉ, ngày cấp). Cần đối chiếu ảnh mẫu chuẩn khi làm G3.05; xử lý số phần tử khác 7 có kiểm soát, không sập.
- **Quy ước số CCCD 12 số** (chữ số thứ 4 = giới tính + thế kỷ sinh; chữ số 5–6 = 2 số cuối năm sinh): L08 đã bật nhưng chỉ nên tin sau khi tự kiểm chứng; nếu chưa chắc thì tắt cờ khi xử lý dữ liệu thật.
- **Ngưỡng trong `CAU_HINH`** (`nguong_do_mo`, `nguong_do_sang_*`, `canh_nho_toi_thieu`, `nguong_tin_cay_ocr`, ...) đều là ước lượng: cần tinh chỉnh bằng ảnh mẫu giả ở G4/G5/G7.

### 5.3. Chi tiết kỹ thuật đã thống nhất

- `BanGhi` có thêm `do_tin_cay_truong` (độ tin cậy theo từng trường) và `truong_khac_qr_ocr`; `L05` sinh theo từng trường bắt buộc; `L09` dựa trên `truong_khac_qr_ocr`.
- `L02` gồm cả trường hợp OCR có chữ nhưng không tách được trường CCCD nào.
- Đầu vào bản đầu: chỉ CCCD, ảnh `jpg/jpeg/png`, tối đa 5 MB; quá dung lượng/sai loại/hỏng ảnh → `L03`.
- Giới tính chuẩn hóa nhận `Nam/Male/M` → `Nam`, `Nữ/Nu/Female/F` → `Nữ`; `so_cccd` giữ nguyên dấu `-` để L06 phát hiện.
- Tên file/module theo cây chuẩn ở 4.2; OCR dùng PaddleOCR tiếng Việt (tắt MKLDNN trước khi import trên Windows CPU).
- Bộ test bắt buộc theo 18 ca ở `CLASSIFICATION_RULES.md` mục 9 (không rút gọn thành 10 ca).
- Nguồn `tay` là nguồn hợp lệ theo đặc tả chuẩn.

### 5.4. Điểm khác biệt cần biết nếu dùng lại code từ nhánh `beta` (nếu có)

- `core/exporter.py` ở bản beta xuất **1 sheet `KetQua`** (kèm cột trạng thái/lý do), trong khi lộ trình Excel ghi 3 sheet theo nhóm và báo cáo gốc ghi 4 sheet (có thêm Tổng hợp). Khi làm G9 phải chốt một định dạng duy nhất và ghi rõ trong code/README; không trộn hai kiểu.
- Bản beta có thể đã gom test thành bộ lớn hơn 18 ca; vẫn phải bảo đảm đủ 18 ca bắt buộc.
- Nếu code beta khác đặc tả hiện tại (3 cờ, trường `BanGhi`, L02/L05/L09), ưu tiên `CLASSIFICATION_RULES.md` bản cập nhật này.

### 5.5. Việc còn mở (cần chốt khi làm)

1. Định dạng xuất Excel cuối cùng (1 sheet `KetQua` hay nhiều sheet theo nhóm) và tên cột tiếng Việt khi xuất.
2. Tinh chỉnh ngưỡng ảnh/OCR bằng bộ ảnh mẫu giả.
3. Tự kiểm chứng chuỗi QR CCCD thật và quy ước số CCCD cho L08.

---

## 6. Hướng làm & lộ trình triển khai

### 6.1. Nguyên tắc điều phối

- Đi đúng thứ tự lộ trình: **G0 → G1 → G2 → G3 → G4 → G5 → G7 → G8 → G9 → G10 → G11 → G12**; G6 và G13 làm sau (tùy chọn).
- Mỗi giai đoạn:
  1. Từ `main` tạo nhánh `feat/<ten-giai-doan>` (vd: `feat/g3-quet-qr`). `main` chỉ chứa `docs/`; không tự đưa code lên `main` khi chưa thống nhất.
  2. Làm từng đầu việc nhỏ, chạy thử ngay, commit theo mẫu `feat(G3.02): mo ta ngan gon`.
  3. Push nhánh `feat/...` lên GitHub. Xong giai đoạn thì giữ nhánh đó (hoặc tạo nhánh tổng hợp nếu cần); không tự merge vào `main`.
- Trước mỗi lần commit: `git status` kiểm tra không có `.env`, `data/real/`, `output/`, `*.xlsx`/`*.csv` kết quả, `venv/`, `__pycache__/`, `logs/`, file tạm `~$*.xlsx`; dùng `git add <file>` cụ thể, không dùng `git add .`.
- Mỗi lần nhờ AI: dán **Prompt 1** trong `docs/PROMPT_CHO_AI.md` ở đầu cuộc trò chuyện mới, rồi prompt của dòng việc tương ứng; nếu AI lan man → dùng câu "Dừng lại..." trong `GIT_WORKFLOW.md`/`PROMPT_CHO_AI.md`.

### 6.2. Các mốc bàn giao

| Mốc | Gồm giai đoạn | Kết quả kiểm chứng được |
|---|---|---|
| **M1 — Nền tảng** | G0, G1, G2 | Repo Git + `.gitignore`; `requirements.txt`; bộ ảnh giả + `labels.csv`; `BanGhi`/`config.py`/logger che CCCD; `main.py` chạy được với dữ liệu giả |
| **M2 — Trích xuất & phân loại (CLI)** | G3, G4, G5, G7 | `process_file`/`process_nhieu` chạy trên ảnh mẫu: QR → trường; không QR → tiền xử lý + OCR; kiểm tra L01–L13; phân 3 nhóm; gom lỗi L10 cả lô; không sập với ảnh hỏng |
| **M3 — Giao diện** | G8 | Upload nhiều ảnh, thanh tiến độ, 3 thẻ thống kê, 3 tab, sửa/xác nhận/nhập tay, chuyển nhóm |
| **M4 — Xuất dữ liệu** | G9 | Excel đúng định dạng đã chốt (4 sheet theo báo cáo gốc / 3 sheet theo lộ trình Excel; nếu dùng bản beta là 1 sheet `KetQua` — chốt ở G9) + CSV UTF-8-SIG, giữ số 0 đầu, cột lý do |
| **M5 — Chất lượng & đóng gói** | G10, G11, G12 | Bộ pytest (gồm 18 ca bắt buộc) xanh; bảng đánh giá theo `labels.csv`; rà soát bảo mật; `README.md`, `run.bat`; bản chạy bằng 1 cú bấm đúp |
| **Mở rộng (sau)** | G6, G13 | AI chuẩn hóa chỉ giữ nếu chứng minh tốt hơn quy tắc; PDF/camera/MRZ/giấy phép lái xe khi cần |

### 6.3. Chiến lược triển khai kỹ thuật

- **QR trước, OCR sau:** ưu tiên hoàn thiện đường QR (nhanh, chính xác) để có sản phẩm dùng được sớm; OCR là đường dự phòng.
- **Dữ liệu mẫu giả 100%:** dùng ảnh tự tạo/đã che thông tin; không bao giờ đưa CCCD thật lên Git, chat AI hay log.
- **Không trộn nghiệp vụ vào UI:** mọi quy tắc kiểm tra nằm trong `validators`/`classifier`; UI chỉ gọi hàm và hiển thị.
- **Xử lý tuần tự trước, tối ưu sau:** `process_nhieu` chạy tuần tự kèm callback tiến độ; chỉ tối ưu (cache model OCR khởi tạo 1 lần) khi cần.
- **Chống sập từ đầu:** mọi bước trong pipeline bọc `try/except`, trả bản ghi `chua_ro` + `L13`; ảnh lỗi không làm dừng cả lô.

---

## 7. Chiến lược kiểm thử & nghiệm thu

### 7.1. Kiểm thử tự động (pytest)

- Các file test trong `tests/` (gợi ý nhóm theo `test_kiem_tra.py`, `test_qr.py`, `test_phan_loai.py`): `kiem_tra_so_cccd`, `kiem_tra_ngay_sinh`, `chuan_hoa_gioi_tinh`, `chuan_hoa_ho_ten` — mỗi hàm ≥6 ca gồm ca biên, ca lạ.
- Nhóm test QR: `tach_chuoi_qr`, `chuyen_ngay` — thiếu trường, thừa trường, ký tự lạ, chuỗi rỗng.
- Nhóm test phân loại: bắt buộc bao phủ **18 ca** theo `CLASSIFICATION_RULES.md` mục 9, với khẳng định "mọi ca nghi ngờ KHÔNG rơi vào `chac_chan`":

| # | Mô tả | Nhóm mong đợi | Mã lý do |
|---|---|---|---|
| 1 | QR, đủ trường, hợp lệ | `chac_chan` | (rỗng) |
| 2 | QR, `so_cccd` 11 chữ số | `can_xem_lai` | L06 |
| 3 | QR, thiếu `ho_ten` | `chua_ro` | L01 |
| 4 | OCR, tin cậy 0.92, hợp lệ | `chac_chan` | (rỗng) |
| 5 | OCR, tin cậy 0.75, hợp lệ | `can_xem_lai` | L05 |
| 6 | OCR, `do_tin_cay = None` | `can_xem_lai` | L05 |
| 7 | `ngay_sinh = "31/02/2000"` | `can_xem_lai` | L07 |
| 8 | `ngay_sinh` ở tương lai | `can_xem_lai` | L07 |
| 9 | Hai bản ghi hợp lệ cùng `so_cccd` | cả hai `can_xem_lai` | L10 |
| 10 | Thiếu `ho_ten` + `so_cccd` 11 số | `chua_ro` | L01, L06 |
| 11 | File hỏng | `chua_ro` | L03 |
| 12 | Ngoại lệ bất ngờ | `chua_ro` | L13 |
| 13 | Nhập tay đủ trường từ `chua_ro` | `can_xem_lai` | L12 |
| 14 | OCR có L05, người dùng "Xác nhận đúng" | `chac_chan` | (rỗng) |
| 15 | Có L06, người dùng "Xác nhận đúng" | vẫn `can_xem_lai` | L06 |
| 16 | `ho_ten = "NGUYEN VAN A1"` | `can_xem_lai` | L11 |
| 17 | QR hợp lệ ảnh mờ, cấu hình `bat_L04_cho_qr = False` | `chac_chan` | (rỗng) |
| 18 | `chac_chan` sửa `so_cccd` thành 11 số | `can_xem_lai` | L06 |

### 7.2. Kiểm thử thủ công & đánh giá

- `thu_qr_hang_loat.py`: bảng ảnh đọc được/không + tỉ lệ thành công (G3.08).
- `danh_gia.py` / `thu_toan_bo.py`: so với `labels.csv`, tỉ lệ đúng từng trường, bảng nhóm, thời gian mỗi ảnh.
- 15 tình huống xấu (G10.05): file hỏng, ảnh trắng, ảnh ngược, ảnh có 2 thẻ, ảnh chụp màn hình, ảnh bị che, mất mạng/hết hạn mức API (khi bật AI)...
- Dùng thử 20 ảnh thật trong tuần đầu (G12.04) và ghi chú khó dùng.

### 7.3. Tiêu chí nghiệm thu bản đầu (Definition of Done)

- [ ] `pip install -r requirements.txt` chạy được trên Windows; hướng dẫn rõ trong README.
- [ ] Toàn bộ pytest xanh, gồm 18 ca phân loại bắt buộc.
- [ ] `python main.py <duong_dan_anh>` chạy được với ảnh mẫu; ảnh hỏng không làm sập.
- [ ] Ảnh có QR đọc được → `chac_chan` khi hợp lệ; ảnh không QR → OCR, phân loại đúng quy tắc.
- [ ] Phát hiện trùng CCCD cả lô (L10), gắn lý do cho tất cả bản ghi trùng.
- [ ] Giao diện: upload nhiều ảnh, tiến độ, 3 thẻ + 3 tab cập nhật đúng; sửa/xác nhận/nhập tay đúng bảng chuyển trạng thái (4.8).
- [ ] Xuất Excel đúng định dạng đã chốt + CSV UTF-8-SIG; CCCD/ngày là văn bản, không mất số 0 đầu, tiếng Việt không lỗi font.
- [ ] Log/đĩa không chứa số CCCD đầy đủ; không commit `.env`, ảnh thật, output.
- [ ] `run.bat` bấm đúp là mở được ứng dụng; README đầy đủ.

---

## 8. Bảo mật, riêng tư & quy trình Git

- **Dữ liệu nhạy cảm:** không dùng ảnh CCCD thật khi phát triển; dùng ảnh giả hoặc đã che; không dán ảnh/CCCD thật vào chat AI; không dán API key vào chat.
- **Log:** chỉ ghi 4 số cuối CCCD (`********1234`); `core/logger.py` có bộ lọc tự động che chuỗi 12 chữ số.
- **Lưu trữ:** ảnh tạm và dữ liệu xóa sau khi xử lý hoặc khi người dùng bấm "Xóa tất cả và làm lại"; không lưu lâu trong bộ nhớ.
- **API key:** chỉ trong `.env` hoặc biến môi trường, đọc bằng `python-dotenv`; không nằm trong code, log, Git.
- **Không commit:** `.env`/`.env.*` (trừ `.env.example`), `data/real/`, `venv/`, `__pycache__/`, `.pytest_cache/`, `logs/`, `output/`, `*.xlsx`, `*.csv` (ngoại lệ: `docs/*.xlsx`, `data/samples/labels.csv`), file tạm `~$*.xlsx`.
- **Quy ước commit:** `<loai>(<mã-việc>): <mô tả ngắn>` — loại `feat`, `fix`, `chore`, `refactor`, `test`, `docs` (ví dụ `feat(G3.02): viet ham doc anh ho tro duong dan tieng Viet`). Stage từng file cụ thể, không dùng `git add .`.
- **Nhánh:** `main` chỉ chứa `docs/` (nhánh chính mặc định); mỗi giai đoạn tách nhánh từ `main`: `feat/g0-setup`, `feat/g1-thiet-ke`, `feat/g2-khung-du-an`, `feat/g3-quet-qr`, `feat/g4-tien-xu-ly`, `feat/g5-ocr`, `feat/g7-phan-loai`, `feat/g8-giao-dien`, `feat/g9-xuat-excel`, `fix/...`, `docs/...`. Nếu repo có nhánh `beta` chứa bản code tham chiếu thì chỉ đọc/lấy file, không sửa trực tiếp.
- **Sự cố lộ key:** dừng lại, thu hồi/đổi key ngay, xóa key khỏi lịch sử Git.

---

## 9. Rủi ro & biện pháp

| Rủi ro | Mức độ | Biện pháp |
|---|---|---|
| `pyzbar`/zbar lỗi cài trên Windows | Cao | Kiểm tra sớm ở G0.05/G3.01; ghi rõ cách cài DLL/runtime; có phương án dự phòng thư viện khác nếu bế tắc |
| PaddleOCR nặng/khó cài trên Windows | Cao | Làm G5.01 thử cài trước; khởi tạo model 1 lần; cân nhắc VietOCR/EasyOCR nếu trục trặc |
| Đường dẫn tiếng Việt có dấu | Trung bình | `np.fromfile` + `cv2.imdecode` (không dùng `cv2.imread`) |
| Chuỗi QR thực tế khác mô tả tài liệu | Cao | Kiểm chứng ảnh mẫu thật trước khi viết parser; xử lý số phần tử khác 7 có kiểm soát, không sập |
| OCR tiếng Việt đọc sai dấu/trường | Cao | Dùng nhãn + regex, không đoán; đánh giá bằng `labels.csv`; ảnh tin cậy thấp vào `can_xem_lai` |
| Ảnh xấu làm sập/lỗi dây chuyền | Cao | Bọc try/except toàn pipeline → `L13`; kiểm thử 15 tình huống xấu |
| Ngưỡng mặc định chưa phù hợp ảnh thực tế | Trung bình | Tinh chỉnh bằng bộ ảnh mẫu; cấu hình tập trung; thanh trượt ngưỡng trên UI (G8.17) |
| Mất số 0 đầu / lỗi font khi xuất Excel | Trung bình | Ép cột CCCD/ngày sang kiểu văn bản; CSV UTF-8-SIG; kiểm tra bằng mở thực tế |
| Streamlit mất trạng thái khi rerun | Trung bình | Dùng `st.session_state`; một danh sách chuẩn; chuyển nhóm bằng hàm + `st.rerun` |
| Lộ dữ liệu cá nhân qua log/Git/chat | Cao | Bộ lọc che CCCD; `.gitignore`; rà soát G11; không dùng ảnh thật |
| Tài liệu xlsx cũ ≠ đặc tả mới | Thấp | Ưu tiên `CLASSIFICATION_RULES.md`; ghi rõ khi khác biệt |

---

## 10. Việc làm ngay khi bắt đầu code

1. 3 cờ `[CẦN XÁC NHẬN]` đã chốt (mục 5.1) — không cần hỏi lại; nếu muốn đổi thì sửa trong `CAU_HINH` của `config.py`.
2. Phạm vi bản đầu: chỉ CCCD, ảnh `jpg/jpeg/png`, tối đa 5 MB, không AI/API key.
3. Bắt đầu **G0** trên nhánh `feat/g0-setup`: cài Python 3.10+, VS Code, venv, `requirements.txt`, clone/khởi tạo Git + `.gitignore` + commit đầu tiên.
4. Sang **G1** trên nhánh `feat/g1-thiet-ke`: chốt trường dữ liệu, quy tắc, wireframe; tạo bộ ảnh giả + `labels.csv` + cấu trúc `data/samples` bằng `scripts/tao_anh_mau.py`.
5. Sang **G2** trên nhánh `feat/g2-khung-du-an`: tạo khung thư mục, `BanGhi`, `config.py`, `logger.py`, `main.py`.
6. Tiếp tục G3 → G4 → G5 → G7 → G8 → G9 → G10 → G11 → G12 theo mốc ở mục 6.2.

---

*Báo cáo này là phân tích và hướng làm. Bản cập nhật 21/12/2026 đã đồng bộ tài liệu và bổ sung `AI_CONTEXT.md`, `PROMPT_CHO_AI.md`; chưa có mã nguồn nào được tạo trong thư mục hiện tại.*
