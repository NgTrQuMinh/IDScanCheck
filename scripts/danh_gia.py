# -*- coding: utf-8 -*-
"""Đánh giá OCR trên bộ ảnh mẫu giả theo từng trường (G5.07).

Mục đích:
- Chạy đủ chuỗi OCR trên từng ảnh trong data/samples/labels.csv:
  doc_anh() -> ocr_anh() -> sap_xep_dong() -> tach_truong_tu_ocr().
- So sánh từng trường của BanGhi với nhãn đúng trong labels.csv.
- Với MỖI trường in 2 chỉ số:
    1. Tỉ lệ khớp đủ dấu (giữ nguyên dấu tiếng Việt, không phân biệt hoa/thường,
       đã gộp khoảng trắng).
    2. Tỉ lệ khớp khi bỏ dấu (bỏ dấu cả hai phía rồi so khớp).
- Liệt kê các ảnh/trường sai kèm giá trị đọc được và giá trị đúng để tiện xem lại.

Quy tắc bảo mật: chỉ chạy với bộ ảnh mẫu GIẢ; script in giá trị đọc được/giá trị
đúng nên TUYỆT ĐỐI không dùng ảnh CCCD thật.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\danh_gia.py
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\danh_gia.py --nhom ro_net,nghieng
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\danh_gia.py --gioi-han 5

Kết quả mong đợi:
- Chạy lần lượt 30 ảnh giả (hoặc ít hơn nếu lọc `--nhom`/`--gioi-han`), mỗi ảnh
  in 1 dòng tiến độ kèm thời gian (model PP-OCRv6_small khoảng 1,3-5 giây/ảnh).
- In chi tiết các trường chưa khớp đủ dấu (đọc được / nhãn / bỏ dấu có khớp không).
- In bảng tổng hợp 8 trường với 2 tỉ lệ khớp đủ dấu và khớp khi bỏ dấu.
- Trường không có nhãn (ví dụ `ngay_het_han` để trống) không tính vào tổng của trường đó.
- Mã thoát 0 nếu chạy xong; thoát 1 nếu thiếu/lỗi file labels.csv.
"""

import argparse
import csv
import sys
import time
import unicodedata
from pathlib import Path

# Thư mục gốc dự án là thư mục cha của thư mục scripts/
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Thêm thư mục gốc dự án vào sys.path để chạy trực tiếp file này vẫn import được core
if str(GOC_DU_AN) not in sys.path:
    # Chèn vào đầu danh sách đường dẫn tìm module
    sys.path.insert(0, str(GOC_DU_AN))

# Import các hàm xử lý ảnh/OCR đã có từ G3-G5
from core.image_io import doc_anh
from core.ocr import ocr_anh, sap_xep_dong, tach_truong_tu_ocr

# Thư mục chứa toàn bộ ảnh mẫu giả
THU_MUC_MAU = GOC_DU_AN / "data" / "samples"

# Đường dẫn file nhãn đáp án của bộ ảnh mẫu
DUONG_DAN_NHAN = THU_MUC_MAU / "labels.csv"

# 8 trường của BanGhi cần đo trên bộ ảnh mẫu
TRUONG_DANH_GIA = (
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
    "ngay_het_han",
)


# Hàm bỏ dấu tiếng Việt, đổi Đ -> D, trả chữ thường (dùng khi so khớp bỏ dấu)
def _bo_dau(chuoi):
    """Trả chuỗi đã bỏ dấu tiếng Việt và đổi về chữ thường."""
    # Chuẩn hóa NFC trước để mỗi chữ tiếng Việt là 1 ký tự
    chuoi_nfc = unicodedata.normalize("NFC", chuoi)
    # Danh sách ký tự sau khi bỏ dấu
    ket_qua = []
    # Duyệt từng ký tự
    for ky_tu in chuoi_nfc:
        # Đ/đ không tách được bằng NFD nên đổi thẳng sang d
        if ky_tu in ("đ", "Đ"):
            # Thêm d thường
            ket_qua.append("d")
            # Sang ký tự tiếp theo
            continue
        # Tách dấu bằng NFD rồi lấy ký tự gốc đầu tiên
        tach_dau = unicodedata.normalize("NFD", ky_tu)
        # Ký tự gốc là phần tử đầu (nếu rỗng thì giữ ký tự gốc)
        goc = tach_dau[0] if tach_dau else ky_tu
        # Thêm ký tự gốc dạng chữ thường
        ket_qua.append(goc.lower())
    # Ghép lại thành chuỗi không dấu
    return "".join(ket_qua)


# Hàm chuẩn hóa chuỗi để so khớp: NFC, gộp khoảng trắng, không phân biệt hoa/thường
def _chuan_hoa(chuoi):
    """Trả chuỗi đã chuẩn hóa; None/không phải chuỗi trả chuỗi rỗng."""
    # None hoặc sai kiểu coi như không có giá trị
    if not isinstance(chuoi, str):
        return ""
    # Chuẩn hóa Unicode về NFC
    chuoi = unicodedata.normalize("NFC", chuoi)
    # Bỏ khoảng trắng đầu/cuối rồi gộp nhiều khoảng trắng thành một
    chuoi = " ".join(chuoi.split())
    # Trả về chữ thường để so khớp không phân biệt hoa/thường
    return chuoi.lower()


# Hàm chuẩn hóa chuỗi rồi bỏ dấu để so khớp "khớp khi bỏ dấu"
def _chuan_hoa_bo_dau(chuoi):
    """Trả chuỗi đã chuẩn hóa và bỏ dấu tiếng Việt."""
    # Chuẩn hóa trước rồi bỏ dấu
    return _bo_dau(_chuan_hoa(chuoi))


# Hàm chuẩn hóa tên file trong labels.csv
def _chuan_hoa_ten_file(ten_file):
    """Đổi tên file về dạng thống nhất (dấu /, bỏ ./ ở đầu)."""
    # Chuyển sang chuỗi, bỏ khoảng trắng và đổi dấu gạch chéo ngược
    ten = str(ten_file or "").strip().replace("\\", "/")
    # Bỏ tiền tố ./ nếu có
    if ten.startswith("./"):
        # Cắt 2 ký tự đầu
        ten = ten[2:]
    # Trả tên file đã chuẩn hóa
    return ten


# Hàm định dạng tỉ lệ dạng "phần/tổng (xx.x%)"
def _ti_le(phan, tong):
    """Trả chuỗi tỉ lệ; tổng bằng 0 thì trả 0/0 (0.0%) để không chia cho 0."""
    # Nếu không có ảnh nào có nhãn cho trường này
    if tong <= 0:
        # Trả chuỗi an toàn
        return "0/0 (0.0%)"
    # Phần trăm làm tròn 1 chữ số thập phân
    phan_tram = 100.0 * phan / tong
    # Ghép phần/tổng và phần trăm
    return f"{phan}/{tong} ({phan_tram:.1f}%)"


# Hàm đọc labels.csv và lọc theo nhóm/giới hạn nếu có
def _doc_nhan(duong_dan, cac_nhom=None, gioi_han=None):
    """Đọc file nhãn, trả list[dict] các dòng cần đánh giá; lỗi trả None."""
    # Không có file nhãn thì báo lỗi
    if not duong_dan.is_file():
        # Trả None để main in thông báo
        return None
    # Danh sách các dòng nhãn
    cac_dong = []
    # Đọc CSV dạng UTF-8 có BOM (labels.csv lưu UTF-8 BOM cho Excel)
    with duong_dan.open("r", encoding="utf-8-sig", newline="") as file_nhan:
        # Đọc từng dòng thành dict theo tên cột
        for hang in csv.DictReader(file_nhan):
            # Nếu có lọc nhóm thì bỏ qua ảnh không thuộc nhóm được chọn
            if cac_nhom and (hang.get("nhom") or "").strip() not in cac_nhom:
                continue
            # Thêm dòng nhãn hợp lệ
            cac_dong.append(hang)
            # Nếu đã đủ số ảnh giới hạn thì dừng
            if gioi_han is not None and len(cac_dong) >= gioi_han:
                break
    # Trả danh sách dòng nhãn
    return cac_dong


# Hàm tách đối số dòng lệnh
def _doc_tham_so():
    """Đọc tham số --nhom và --gioi-han."""
    # Tạo bộ đọc tham số
    bo_doc = argparse.ArgumentParser(description="Đánh giá OCR trên ảnh mẫu giả (G5.07)")
    # Tham số lọc theo nhóm ảnh (ví dụ ro_net,nghieng)
    bo_doc.add_argument(
        "--nhom",
        default="",
        help="Chỉ chạy các nhóm ảnh này, cách nhau dấu phẩy (mặc định: tất cả)",
    )
    # Tham số giới hạn số ảnh chạy thử nhanh
    bo_doc.add_argument(
        "--gioi-han",
        type=int,
        default=None,
        help="Chỉ chạy tối đa N ảnh đầu tiên (mặc định: không giới hạn)",
    )
    # Phân tích tham số
    return bo_doc.parse_args()


# Hàm chạy chính
def main():
    """Chạy OCR toàn bộ ảnh mẫu, so với labels.csv và in báo cáo 2 chỉ số/trường."""
    # Đọc tham số dòng lệnh
    tham_so = _doc_tham_so()
    # Tách danh sách nhóm cần lọc (rỗng nghĩa là tất cả)
    cac_nhom = {n.strip() for n in tham_so.nhom.split(",") if n.strip()}
    # Giới hạn phải là số dương nếu có truyền
    if tham_so.gioi_han is not None and tham_so.gioi_han <= 0:
        # Báo lỗi tham số rồi thoát mã 1
        print("LỖI: --gioi-han phải là số dương.")
        raise SystemExit(1)
    # Đọc danh sách dòng nhãn cần đánh giá
    cac_hang = _doc_nhan(DUONG_DAN_NHAN, cac_nhom, tham_so.gioi_han)
    # File nhãn thiếu/lỗi thì dừng có kiểm soát
    if cac_hang is None:
        # In thông báo lỗi
        print(f"LỖI: không tìm thấy file nhãn: {DUONG_DAN_NHAN}")
        # Thoát mã 1
        raise SystemExit(1)
    # Không có dòng nào sau khi lọc thì thông báo
    if not cac_hang:
        # In thông báo
        print("Không có ảnh nào để đánh giá (kiểm tra lại --nhom/--gioi-han).")
        # Thoát bình thường
        raise SystemExit(0)

    # Cảnh báo chỉ dùng ảnh giả vì script in cả giá trị đọc được
    print("LƯU Ý: chỉ chạy với bộ ảnh mẫu giả; script in giá trị đọc được và nhãn đúng.")
    # In cấu hình chạy
    print(f"Số ảnh đánh giá: {len(cac_hang)} | model: PP-OCRv6_small_det/rec")

    # Tổng số ảnh có nhãn của từng trường
    tong = {truong: 0 for truong in TRUONG_DANH_GIA}
    # Số ảnh khớp đủ dấu của từng trường
    khop_du_dau = {truong: 0 for truong in TRUONG_DANH_GIA}
    # Số ảnh khớp khi bỏ dấu của từng trường
    khop_bo_dau = {truong: 0 for truong in TRUONG_DANH_GIA}
    # Danh sách chi tiết các trường chưa khớp đủ dấu
    chi_tiet_sai = []
    # Danh sách ảnh bị lỗi OCR (ocr_anh trả None)
    anh_loi_ocr = []
    # Mốc thời gian bắt đầu chạy
    thoi_gian_bat_dau = time.perf_counter()

    # Duyệt từng ảnh mẫu
    for stt, hang in enumerate(cac_hang, start=1):
        # Tên file ảnh lấy từ nhãn
        ten_file = _chuan_hoa_ten_file(hang.get("ten_file"))
        # Đường dẫn ảnh mẫu
        duong_dan_anh = THU_MUC_MAU / ten_file
        # Đọc ảnh an toàn (hỗ trợ đường dẫn có dấu)
        anh = doc_anh(duong_dan_anh)
        # Bản ghi kết quả tách trường (None nếu ảnh/OCR lỗi)
        ban_ghi = None
        # Đánh dấu ảnh bị lỗi OCR
        loi_ocr = False
        # Số dòng sau khi gom/sắp xếp
        so_dong = 0
        # Số trường tách được
        so_truong = 0
        # Thời gian OCR+tách của ảnh này
        thoi_gian_anh = 0.0
        # Có ảnh mới chạy OCR
        if anh is None:
            # Không đọc được ảnh -> coi như lỗi OCR
            loi_ocr = True
        else:
            # Bắt đầu đo thời gian OCR
            t0 = time.perf_counter()
            # Gọi OCR trên ảnh gốc
            ket_qua = ocr_anh(anh)
            # ocr_anh trả None nghĩa là lỗi khởi tạo/predict/đầu vào
            if ket_qua is None:
                # Đánh dấu lỗi OCR
                loi_ocr = True
            else:
                # Gom dòng và sắp thứ tự đọc
                dong_da_sap = sap_xep_dong(ket_qua)
                # Ghi số dòng
                so_dong = len(dong_da_sap)
                # Tách trường từ các dòng OCR
                ban_ghi = tach_truong_tu_ocr(dong_da_sap, ten_file=ten_file)
                # tach_truong_tu_ocr trả None nếu đầu vào lỗi bất ngờ
                if ban_ghi is None:
                    # Đánh dấu lỗi OCR/tách trường
                    loi_ocr = True
                else:
                    # Đếm số trường tách được (khác None)
                    so_truong = sum(
                        1 for truong in TRUONG_DANH_GIA if getattr(ban_ghi, truong) is not None
                    )
            # Tính thời gian xử lý ảnh
            thoi_gian_anh = time.perf_counter() - t0

        # Nếu ảnh lỗi OCR thì ghi vào danh sách theo dõi
        if loi_ocr:
            # Thêm tên file vào danh sách lỗi
            anh_loi_ocr.append(ten_file)

        # In dòng tiến độ (không in giá trị dữ liệu)
        if loi_ocr:
            # Thông báo lỗi OCR cho ảnh này
            print(f"[{stt}/{len(cac_hang)}] {ten_file}: LỖI OCR ({thoi_gian_anh:.2f} s)", flush=True)
        else:
            # In số dòng và số trường tách được
            print(
                f"[{stt}/{len(cac_hang)}] {ten_file}: {so_dong} dòng, "
                f"tách {so_truong}/{len(TRUONG_DANH_GIA)} trường ({thoi_gian_anh:.2f} s)",
                flush=True,
            )

        # So sánh từng trường với nhãn
        for truong in TRUONG_DANH_GIA:
            # Lấy nhãn đúng, bỏ khoảng trắng đầu/cuối
            nhan = (hang.get(truong) or "").strip()
            # Nhãn rỗng nghĩa là trường không bắt buộc/hiển thị trên ảnh -> bỏ qua
            if not nhan:
                continue
            # Tăng tổng số ảnh cần so của trường
            tong[truong] += 1
            # Lấy giá trị OCR đã tách (None nếu lỗi hoặc không tìm thấy)
            gia_tri = getattr(ban_ghi, truong) if ban_ghi is not None else None
            # So khớp đủ dấu (giữ dấu, không phân biệt hoa/thường, gộp khoảng trắng)
            dung_du_dau = _chuan_hoa(gia_tri) == _chuan_hoa(nhan)
            # So khớp khi bỏ dấu cả hai phía
            dung_bo_dau = _chuan_hoa_bo_dau(gia_tri) == _chuan_hoa_bo_dau(nhan)
            # Tăng số khớp đủ dấu
            if dung_du_dau:
                # Ghi nhận khớp đủ dấu
                khop_du_dau[truong] += 1
            # Tăng số khớp khi bỏ dấu
            if dung_bo_dau:
                # Ghi nhận khớp bỏ dấu
                khop_bo_dau[truong] += 1
            # Nếu chưa khớp đủ dấu thì lưu chi tiết để in cuối
            if not dung_du_dau:
                # Lưu thông tin ảnh/trường/giá trị đọc được/nhãn/có khớp bỏ dấu không
                chi_tiet_sai.append(
                    {
                        "ten_file": ten_file,
                        "truong": truong,
                        "doc_duoc": gia_tri,
                        "nhan": nhan,
                        "dung_bo_dau": dung_bo_dau,
                    }
                )

    # Tổng thời gian chạy
    tong_thoi_gian = time.perf_counter() - thoi_gian_bat_dau

    # In chi tiết các trường chưa khớp đủ dấu
    print("\n=== Chi tiết các trường chưa khớp đủ dấu (chỉ dữ liệu giả) ===")
    # Không có lỗi nào thì thông báo
    if not chi_tiet_sai:
        # In thông báo đẹp
        print("Không có trường nào lệch (khớp đủ dấu 100%).")
    else:
        # Duyệt từng chi tiết sai
        for muc in chi_tiet_sai:
            # Ghi rõ có khớp khi bỏ dấu hay không
            bo_dau_chuoi = "có" if muc["dung_bo_dau"] else "không"
            # In một dòng chi tiết
            print(
                f"- {muc['ten_file']} | {muc['truong']} | "
                f"đọc được: {muc['doc_duoc']!r} | nhãn: {muc['nhan']!r} | "
                f"khớp bỏ dấu: {bo_dau_chuoi}"
            )

    # In danh sách ảnh lỗi OCR (nếu có)
    if anh_loi_ocr:
        # Thông báo số ảnh lỗi
        print(f"\nẢnh bị lỗi OCR ({len(anh_loi_ocr)}): {', '.join(anh_loi_ocr)}")

    # In bảng tổng hợp 2 chỉ số theo từng trường
    print("\n=== BẢNG TỔNG HỢP OCR THEO TỪNG TRƯỜNG (chỉ ảnh mẫu giả) ===")
    # Tiêu đề bảng
    print(
        f"{'Trường':<16} {'Số ảnh':>7} {'Khớp đủ dấu':>20} {'Khớp bỏ dấu':>20}"
    )
    # Đường kẻ ngang
    print("-" * 66)
    # Duyệt từng trường theo thứ tự cố định
    for truong in TRUONG_DANH_GIA:
        # Chuỗi tỉ lệ khớp đủ dấu
        chuoi_du_dau = _ti_le(khop_du_dau[truong], tong[truong])
        # Chuỗi tỉ lệ khớp khi bỏ dấu
        chuoi_bo_dau = _ti_le(khop_bo_dau[truong], tong[truong])
        # In một dòng của bảng
        print(
            f"{truong:<16} {tong[truong]:>7} {chuoi_du_dau:>20} {chuoi_bo_dau:>20}"
        )
    # Ghi chú về mẫu số
    print("\nGhi chú: mỗi trường chỉ tính các ảnh có nhãn khác rỗng; thiếu giá trị (None) tính là sai.")
    # In tổng thời gian chạy
    print(f"Tổng thời gian: {tong_thoi_gian:.1f} s")


# Chạy khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Gọi hàm chính
    main()
