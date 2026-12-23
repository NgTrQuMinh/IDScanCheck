# -*- coding: utf-8 -*-
"""So sánh OCR + quy tắc với OCR + AI trên bộ ảnh mẫu giả (G6.06).

Mục đích:
- Với từng ảnh trong data/samples/labels.csv: OCR MỘT LẦN trên ảnh gốc (không
  tiền xử lý), ghép các dòng đã sắp xếp thành văn bản OCR.
- Tính 3 phương án cho từng trường:
  (a) Quy tắc: tach_truong_tu_ocr().
  (b) AI: chuan_hoa_bang_ai() (đã kiểm tra bám văn bản OCR).
  (c) AI + dự phòng: lấy giá trị AI nếu khác None, ngược lại lấy quy tắc.
- So từng trường với nhãn trong labels.csv bằng 2 chỉ số giống G5.07: khớp đủ
  dấu và khớp khi bỏ dấu; in 3 cột cạnh nhau cho mỗi chỉ số.
- Liệt kê trường AI cải thiện / làm giảm so với quy tắc.
- Ảnh OCR không ra dòng nào (hoặc lỗi OCR) bị bỏ khỏi mẫu số và không gọi AI;
  vì vậy cột "Quy tắc" có thể khác kết quả G5.07.
- Cache kết quả AI thành công tại output/cache_ai/, khóa gồm tên file, mã băm
  văn bản OCR, tên model, địa chỉ AI, chế độ JSON, nhà cung cấp và mã băm
  prompt hệ thống; đổi model/địa chỉ/prompt sẽ không dùng lại kết quả cũ.
- Chỉ gọi AI thật cho ảnh chưa có trong cache; nghỉ giữa các lần gọi thật để
  tránh vượt giới hạn tần suất gói miễn phí.

CẢNH BÁO DỮ LIỆU: Chỉ chạy với ảnh mẫu GIẢ. Không gửi ảnh/nội dung CCCD thật
lên API miễn phí; không in API_KEY, không đưa API_KEY vào cache/log.

Cách chạy thử (sau khi đã điền API_KEY và MODEL_NAME trong .env):
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\so_sanh_ai.py --gioi-han 3
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\so_sanh_ai.py
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\so_sanh_ai.py --bo-cache --nghi-giua-lan-goi 5

Kết quả mong đợi:
- In tiến độ từng ảnh (không in văn bản OCR hay dữ liệu trích xuất).
- In 2 bảng so sánh 3 phương án cạnh nhau (khớp đủ dấu / khớp khi bỏ dấu) và
  ghi chú mẫu số khác G5.07; nếu dừng giữa chừng do 429 thì in bảng tạm kèm
  dòng "chưa đủ số ảnh, số liệu tạm, không dùng để kết luận".
- In danh sách trường AI tốt hơn / kém hơn / bằng quy tắc.
- In số lần gọi AI, HTTP thực tế (tính thử lại), cache hit, số ảnh/AI lỗi và
  các lý do phổ biến.
- Mã thoát 0 khi chạy xong; khác 0 khi thiếu file nhãn, tham số/cấu hình sai.
"""

# Thư viện chuẩn: đọc tham số dòng lệnh
import argparse
# Thư viện chuẩn: băm SHA-256 để làm khóa cache
import hashlib
# Thư viện chuẩn: đọc/ghi cache dạng JSON
import json
# Thư viện chuẩn: kiểm tra số hữu hạn (tham số nghỉ)
import math
# Thư viện chuẩn: đổi tên file tạm khi ghi cache an toàn
import os
# Thư viện chuẩn: thêm thư mục gốc vào sys.path khi chạy trực tiếp
import sys
# Thư viện chuẩn: nghỉ giữa các lần gọi AI thật
import time
# Thư viện chuẩn: đếm lý do lỗi/cảnh báo trùng nhau
from collections import Counter
# Thư viện chuẩn: làm việc với đường dẫn
from pathlib import Path

# Thư mục gốc dự án là thư mục cha của thư mục scripts/
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Thêm thư mục gốc dự án vào sys.path để import được core và scripts
if str(GOC_DU_AN) not in sys.path:
    # Chèn vào đầu danh sách đường dẫn tìm module
    sys.path.insert(0, str(GOC_DU_AN))

# Thư mục chứa cache kết quả AI (nằm trong output/ đã bị .gitignore)
THU_MUC_CACHE_AI = GOC_DU_AN / "output" / "cache_ai"

# Phiên bản định dạng khóa cache; tăng khi đổi cấu trúc cache
PHIEN_BAN_CACHE = 1

# Danh sách 3 phương án cần so sánh
CAC_PHUONG_AN = ("quy_tac", "ai", "ai_du_phong")

# Tên hiển thị tiếng Việt của 3 phương án
TEN_PHUONG_AN = {
    # Phương án chỉ dùng quy tắc OCR
    "quy_tac": "Quy tắc",
    # Phương án chỉ dùng kết quả AI
    "ai": "AI",
    # Phương án AI, trường nào thiếu/bị loại thì lấy quy tắc
    "ai_du_phong": "AI + dự phòng",
}

# Hai chỉ số so khớp cần in bảng
CAC_CHI_SO = (
    # Khớp đủ dấu tiếng Việt
    ("du_dau", "Khớp đủ dấu"),
    # Khớp sau khi bỏ dấu cả hai phía
    ("bo_dau", "Khớp khi bỏ dấu"),
)

# Import các hàm gọi AI, OCR và so sánh đã có từ G5-G6 (không sao chép logic)
from core.ai_client import (
    PROMPT_HE_THONG_CCCD,
    chuan_hoa_bang_ai,
    dat_lai_bo_dem_ai,
    doc_cau_hinh_ai,
    lay_so_lan_goi_ai,
)
# Import hàm đọc ảnh an toàn
from core.image_io import doc_anh
# Import các hàm OCR và tách trường bằng quy tắc
from core.ocr import ocr_anh, sap_xep_dong, tach_truong_tu_ocr
# Dùng lại hằng và hàm so sánh của G5.07 để số liệu có cùng cách tính
from scripts.danh_gia import (
    DUONG_DAN_NHAN,
    THU_MUC_MAU,
    TRUONG_DANH_GIA,
    _chuan_hoa,
    _chuan_hoa_bo_dau,
    _chuan_hoa_ten_file,
    _doc_nhan,
    _ti_le,
)


# Hàm băm một chuỗi UTF-8 bằng SHA-256
def _bam_sha256(chuoi):
    """Trả mã băm SHA-256 dạng hex của chuỗi UTF-8."""
    # Mã hóa chuỗi sang UTF-8 rồi băm
    return hashlib.sha256(chuoi.encode("utf-8")).hexdigest()


# Hàm đọc tham số dòng lệnh
def _doc_tham_so():
    """Đọc các tham số --gioi-han, --bo-cache và --nghi-giua-lan-goi."""
    # Tạo bộ đọc tham số với mô tả ngắn
    bo_doc = argparse.ArgumentParser(
        description="So sánh OCR + quy tắc với OCR + AI trên ảnh mẫu giả (G6.06)"
    )
    # Tham số giới hạn số ảnh đầu tiên cần chạy
    bo_doc.add_argument(
        "--gioi-han",
        type=int,
        default=None,
        metavar="N",
        help="Chỉ chạy tối đa N ảnh đầu tiên (mặc định: tất cả)",
    )
    # Cờ bỏ qua cache cũ, gọi lại AI và ghi đè cache khi thành công
    bo_doc.add_argument(
        "--bo-cache",
        action="store_true",
        help="Bỏ qua cache cũ và gọi lại AI cho mọi ảnh cần AI",
    )
    # Thời gian nghỉ giữa các lần gọi AI thật (không áp dụng cho cache hit)
    bo_doc.add_argument(
        "--nghi-giua-lan-goi",
        type=float,
        default=5.0,
        metavar="GIAY",
        help="Số giây nghỉ giữa các lần gọi AI thật chưa có cache (mặc định: 5)",
    )
    # Phân tích và trả tham số
    return bo_doc.parse_args()


# Hàm tạo khóa cache từ cấu hình AI, tên file và văn bản OCR
def _tao_khoa_cache(cau_hinh, ten_file, van_ban_ocr):
    """Trả dict khóa cache; tuyệt đối không chứa API_KEY hay văn bản OCR gốc."""
    # Trả đủ các thành phần làm thay đổi kết quả AI
    return {
        # Phiên bản cấu trúc khóa cache
        "phien_ban": PHIEN_BAN_CACHE,
        # Tên file ảnh đã chuẩn hóa
        "ten_file": ten_file,
        # Mã băm văn bản OCR thay vì lưu văn bản gốc
        "van_ban_ocr_sha256": _bam_sha256(van_ban_ocr),
        # Tên model; đổi model thì không dùng lại cache cũ
        "model": cau_hinh["model"],
        # Địa chỉ chat completions đầy đủ; đổi cổng thì không dùng lại cache cũ
        "url": cau_hinh["url"],
        # Nhà cung cấp để phân biệt khi địa chỉ/cấu hình khác
        "provider": cau_hinh["provider"],
        # Chế độ gửi response_format JSON có bật hay không
        "bat_json_mode": cau_hinh["bat_json_mode"],
        # Mã băm prompt hệ thống; sửa prompt thì không dùng lại cache cũ
        "prompt_sha256": _bam_sha256(PROMPT_HE_THONG_CCCD),
    }


# Hàm tính đường dẫn file cache từ khóa cache
def _duong_dan_cache(khoa_cache):
    """Trả đường dẫn file JSON trong output/cache_ai/ theo mã băm của khóa."""
    # Chuỗi khóa ổn định theo thứ tự khóa, không có khoảng trắng thừa
    chuoi_khoa = json.dumps(
        khoa_cache, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    # Tên file là mã băm SHA-256 của chuỗi khóa
    ten_file_cache = _bam_sha256(chuoi_khoa) + ".json"
    # Ghép với thư mục cache
    return THU_MUC_CACHE_AI / ten_file_cache


# Hàm đọc một file cache nếu hợp lệ và đúng khóa
def _doc_cache(duong_dan_cache, khoa_cache):
    """Trả (du_lieu, ly_do) nếu cache hợp lệ; ngược lại trả None."""
    # Chưa có file cache thì coi như cache miss
    if not duong_dan_cache.is_file():
        return None
    # Đọc file cache; lỗi bất kỳ coi như cache hỏng và bỏ qua
    try:
        # Mở file UTF-8 và đọc JSON
        with duong_dan_cache.open("r", encoding="utf-8") as file_cache:
            # Nội dung cache phải là một object JSON
            goi_cache = json.load(file_cache)
    # Bắt lỗi đọc file hoặc JSON hỏng
    except (OSError, UnicodeDecodeError, ValueError):
        # Coi như cache miss để gọi lại AI
        return None
    # Cache không phải dict thì không dùng
    if not isinstance(goi_cache, dict):
        return None
    # Khóa trong cache phải trùng khớp hoàn toàn
    if goi_cache.get("khoa") != khoa_cache:
        return None
    # Lấy dữ liệu AI đã lưu
    du_lieu = goi_cache.get("du_lieu")
    # Lấy lý do/cảnh báo AI đã lưu
    ly_do = goi_cache.get("ly_do")
    # Chỉ nhận cache có dữ liệu AI là dict đủ 8 trường hợp lệ
    if not isinstance(du_lieu, dict) or set(du_lieu.keys()) != set(TRUONG_DANH_GIA):
        return None
    # Từng giá trị phải là chuỗi hoặc None giống schema AI
    if not all(
        isinstance(du_lieu.get(truong), str) or du_lieu.get(truong) is None
        for truong in TRUONG_DANH_GIA
    ):
        return None
    # Lý do phải là chuỗi hoặc None
    if ly_do is not None and not isinstance(ly_do, str):
        return None
    # Trả kết quả AI đã lưu
    return du_lieu, ly_do


# Hàm ghi cache kết quả AI thành công
def _ghi_cache(duong_dan_cache, khoa_cache, du_lieu, ly_do):
    """Ghi cache nguyên tử; trả True nếu ghi được, False nếu lỗi."""
    # Chỉ ghi khi có dữ liệu AI thành công
    if du_lieu is None:
        return False
    # Nội dung cache chỉ gồm khóa, dữ liệu AI và lý do; không chứa OCR/key
    goi_cache = {"khoa": khoa_cache, "du_lieu": du_lieu, "ly_do": ly_do}
    # Đường dẫn file tạm cùng thư mục để đổi tên an toàn
    duong_dan_tam = duong_dan_cache.with_name(duong_dan_cache.name + ".tmp")
    # Bọc lỗi tạo thư mục/ghi file để không làm sập chương trình
    try:
        # Tạo thư mục cache nếu chưa có
        duong_dan_cache.parent.mkdir(parents=True, exist_ok=True)
        # Ghi nội dung JSON UTF-8 vào file tạm
        with duong_dan_tam.open("w", encoding="utf-8", newline="\n") as file_tam:
            # Ghi JSON dễ đọc, giữ nguyên tiếng Việt
            json.dump(goi_cache, file_tam, ensure_ascii=False, indent=2)
            # Thêm dấu xuống dòng cuối file
            file_tam.write("\n")
        # Đổi tên file tạm thành file cache chính thức
        os.replace(duong_dan_tam, duong_dan_cache)
    # Bắt lỗi ghi file/đổi tên
    except (OSError, TypeError, ValueError):
        # Dọn file tạm nếu còn
        try:
            # Xóa file tạm nếu tồn tại
            duong_dan_tam.unlink(missing_ok=True)
        # Bỏ qua lỗi dọn dẹp
        except OSError:
            pass
        # Báo ghi cache không thành công
        return False
    # Ghi cache thành công
    return True


# Hàm lấy giá trị 8 trường của BanGhi quy tắc dưới dạng dict
def _lay_gia_tri_quy_tac(ban_ghi):
    """Trả dict 8 trường từ BanGhi; trường thiếu/None giữ None."""
    # Nếu bản ghi không hợp lệ thì mọi trường là None
    if ban_ghi is None:
        return {truong: None for truong in TRUONG_DANH_GIA}
    # Lấy từng trường của BanGhi
    return {
        # Lấy thuộc tính theo tên trường
        truong: getattr(ban_ghi, truong, None)
        # Duyệt đúng 8 trường đánh giá
        for truong in TRUONG_DANH_GIA
    }


# Hàm lấy giá trị 8 trường từ dữ liệu AI
def _lay_gia_tri_ai(du_lieu_ai):
    """Trả dict 8 trường từ kết quả AI; không phải dict thì mọi trường None."""
    # AI lỗi/không có dữ liệu thì mọi trường là None
    if not isinstance(du_lieu_ai, dict):
        return {truong: None for truong in TRUONG_DANH_GIA}
    # Duyệt từng trường, chỉ nhận chuỗi hoặc None
    return {
        # Chuỗi thì giữ, kiểu khác coi như None
        truong: du_lieu_ai.get(truong)
        if isinstance(du_lieu_ai.get(truong), str)
        else None
        # Duyệt đúng 8 trường đánh giá
        for truong in TRUONG_DANH_GIA
    }


# Hàm trộn phương án AI + dự phòng quy tắc theo từng trường
def _tron_du_phong(gia_tri_quy_tac, gia_tri_ai):
    """Trả dict 8 trường: giá trị AI nếu khác None, ngược lại lấy quy tắc."""
    # Duyệt từng trường và chọn giá trị AI nếu có
    return {
        # Giữ giá trị AI khi khác None
        truong: gia_tri_ai[truong]
        if gia_tri_ai[truong] is not None
        # Ngược lại dùng giá trị quy tắc
        else gia_tri_quy_tac[truong]
        # Duyệt đúng 8 trường đánh giá
        for truong in TRUONG_DANH_GIA
    }


# Hàm khởi tạo bộ đếm thống kê cho 3 phương án và 2 chỉ số
def _tao_thong_ke():
    """Trả dict chứa tổng số nhãn và số lần khớp theo trường/phương án/chỉ số."""
    # Khởi tạo cấu trúc thống kê rỗng
    return {
        # Tổng số nhãn khác rỗng của từng trường
        "tong": {truong: 0 for truong in TRUONG_DANH_GIA},
        # Số lần khớp theo phương án, chỉ số và trường
        "khop": {
            # Duyệt 3 phương án
            phuong_an: {
                # Duyệt 2 chỉ số
                chi_so: {truong: 0 for truong in TRUONG_DANH_GIA}
                # Lấy mã chỉ số
                for chi_so, _ten_chi_so in CAC_CHI_SO
            }
            # Duyệt 3 phương án
            for phuong_an in CAC_PHUONG_AN
        },
    }


# Hàm cộng kết quả so khớp của một ảnh đã xử lý xong vào bộ đếm
def _cong_ket_qua(thong_ke, hang_nhan, gia_tri_theo_phuong_an):
    """Cập nhật thống kê cho ảnh; bỏ qua trường có nhãn rỗng."""
    # Duyệt đúng 8 trường đánh giá
    for truong in TRUONG_DANH_GIA:
        # Lấy nhãn đúng và bỏ khoảng trắng đầu/cuối
        nhan = (hang_nhan.get(truong) or "").strip()
        # Nhãn rỗng nghĩa là trường không tính vào mẫu số
        if not nhan:
            continue
        # Tăng tổng số nhãn của trường
        thong_ke["tong"][truong] += 1
        # Chuẩn hóa nhãn để so khớp đủ dấu
        nhan_du_dau = _chuan_hoa(nhan)
        # Chuẩn hóa nhãn để so khớp khi bỏ dấu
        nhan_bo_dau = _chuan_hoa_bo_dau(nhan)
        # Duyệt 3 phương án
        for phuong_an in CAC_PHUONG_AN:
            # Lấy giá trị của trường theo phương án
            gia_tri = gia_tri_theo_phuong_an[phuong_an][truong]
            # Tăng số khớp đủ dấu nếu bằng nhãn
            if _chuan_hoa(gia_tri) == nhan_du_dau:
                thong_ke["khop"][phuong_an]["du_dau"][truong] += 1
            # Tăng số khớp bỏ dấu nếu bằng nhãn
            if _chuan_hoa_bo_dau(gia_tri) == nhan_bo_dau:
                thong_ke["khop"][phuong_an]["bo_dau"][truong] += 1


# Hàm in một bảng 3 phương án cạnh nhau cho một chỉ số
def _in_bang(thong_ke, ten_chi_so, ma_chi_so, la_so_lieu_tam):
    """In bảng tổng hợp theo trường cho một chỉ số."""
    # Ghi chú bắt buộc nếu lượt chạy bị dừng giữa chừng
    if la_so_lieu_tam:
        print("\nGHI CHÚ: chưa đủ số ảnh, số liệu tạm, không dùng để kết luận.")
    # Tiêu đề bảng
    print(f"\n=== BẢNG SO SÁNH — {ten_chi_so.upper()} (chỉ ảnh mẫu giả) ===")
    # Ghi chú mẫu số khác G5.07 do bỏ ảnh OCR 0 dòng
    print(
        "Ghi chú: ảnh OCR không ra dòng nào (hoặc lỗi OCR) bị loại khỏi mẫu số, "
        "nên cột 'Quy tắc' có thể khác kết quả G5.07."
    )
    # Ghi chú cách tính mẫu số theo nhãn
    print("Mỗi trường chỉ tính ảnh có nhãn khác rỗng; thiếu giá trị (None) tính là sai.")
    # In dòng tiêu đề cột
    print(
        f"{'Trường':<16} {'Số nhãn':>7} "
        f"{TEN_PHUONG_AN['quy_tac']:>20} "
        f"{TEN_PHUONG_AN['ai']:>20} "
        f"{TEN_PHUONG_AN['ai_du_phong']:>20}"
    )
    # Đường kẻ ngang
    print("-" * 102)
    # In từng trường theo thứ tự cố định
    for truong in TRUONG_DANH_GIA:
        # Tổng số nhãn của trường
        tong = thong_ke["tong"][truong]
        # Chuỗi tỉ lệ của 3 phương án
        cac_cot = [
            # Định dạng phần/tổng và phần trăm giống G5.07
            _ti_le(thong_ke["khop"][phuong_an][ma_chi_so][truong], tong)
            # Duyệt 3 phương án
            for phuong_an in CAC_PHUONG_AN
        ]
        # In một dòng của bảng
        print(
            f"{truong:<16} {tong:>7} "
            f"{cac_cot[0]:>20} {cac_cot[1]:>20} {cac_cot[2]:>20}"
        )
    # Ghi chú lại nếu là số liệu tạm
    if la_so_lieu_tam:
        print("GHI CHÚ: chưa đủ số ảnh, số liệu tạm, không dùng để kết luận.")


# Hàm in nhận xét trường nào AI tốt hơn/kém hơn/bằng quy tắc
def _in_nhan_xet(thong_ke, la_so_lieu_tam):
    """In danh sách cải thiện/giảm cho AI và AI + dự phòng theo 2 chỉ số."""
    # Tiêu đề phần nhận xét
    print("\n=== TRƯỜNG AI CẢI THIỆN / LÀM GIẢM SO VỚI QUY TẮC ===")
    # Nhắc lại nếu số liệu tạm
    if la_so_lieu_tam:
        print("GHI CHÚ: chưa đủ số ảnh, số liệu tạm, không dùng để kết luận.")
    # So sánh AI thuần và AI + dự phòng với quy tắc
    for phuong_an in ("ai", "ai_du_phong"):
        # Duyệt 2 chỉ số
        for ma_chi_so, ten_chi_so in CAC_CHI_SO:
            # Danh sách mô tả từng nhóm kết quả
            tot_hon = []
            # Danh sách trường bị giảm
            kem_hon = []
            # Danh sách trường bằng nhau
            bang_nhau = []
            # Duyệt 8 trường để phân loại
            for truong in TRUONG_DANH_GIA:
                # Bỏ qua trường không có nhãn nào
                tong = thong_ke["tong"][truong]
                # Không có mẫu số thì không kết luận
                if tong <= 0:
                    continue
                # Số khớp của quy tắc
                so_quy_tac = thong_ke["khop"]["quy_tac"][ma_chi_so][truong]
                # Số khớp của phương án đang xét
                so_phuong_an = thong_ke["khop"][phuong_an][ma_chi_so][truong]
                # Mô tả trường kèm số khớp
                mo_ta = f"{truong} ({so_phuong_an}/{tong} so với {so_quy_tac}/{tong})"
                # Phân loại tốt hơn/kém hơn/bằng
                if so_phuong_an > so_quy_tac:
                    tot_hon.append(mo_ta)
                # Trường hợp kém hơn
                elif so_phuong_an < so_quy_tac:
                    kem_hon.append(mo_ta)
                # Trường hợp bằng nhau
                else:
                    bang_nhau.append(mo_ta)
            # In tên phương án và chỉ số
            print(f"\n- {TEN_PHUONG_AN[phuong_an]} | {ten_chi_so}:")
            # In danh sách tốt hơn
            print("  Tốt hơn: " + ("; ".join(tot_hon) if tot_hon else "không có"))
            # In danh sách kém hơn
            print("  Kém hơn: " + ("; ".join(kem_hon) if kem_hon else "không có"))
            # In danh sách bằng
            print("  Bằng: " + ("; ".join(bang_nhau) if bang_nhau else "không có"))


# Hàm in danh sách lý do kèm số lần xuất hiện
def _in_ly_do(tieu_de, bo_dem_ly_do):
    """In lý do theo thứ tự nhiều lần nhất; rỗng thì ghi không có."""
    # Không có lý do nào thì in thông báo gọn
    if not bo_dem_ly_do:
        print(f"{tieu_de}: không có.")
        return
    # In tiêu đề nhóm lý do
    print(f"{tieu_de}:")
    # Duyệt lý do từ nhiều lần nhất
    for ly_do, so_lan in bo_dem_ly_do.most_common():
        # In số lần và nội dung lý do (không chứa khóa/OCR)
        print(f"  - {so_lan} lần: {ly_do}")


# Hàm kiểm tra lý do AI có phải lỗi HTTP 429 sau khi thử lại hay không
def _la_loi_429(ly_do_ai):
    """Trả True nếu lý do AI chứa mã HTTP 429."""
    # Lý do do ai_client trả luôn có chuỗi HTTP 429 khi hết hạn mức/tần suất
    return "HTTP 429" in (ly_do_ai or "")


# Hàm kiểm tra lý do AI có phải đã chạm giới hạn gọi trong lượt hay không
def _la_loi_gioi_han(ly_do_ai):
    """Trả True nếu lý do AI là đã đạt giới hạn gọi trong lần chạy."""
    # Dùng đúng câu thông báo của core.ai_client
    return "Đã đạt giới hạn gọi AI" in (ly_do_ai or "")


# Hàm chạy chính
def main():
    """Chạy so sánh 3 phương án trên các ảnh mẫu giả và in báo cáo."""
    # Đọc tham số dòng lệnh
    tham_so = _doc_tham_so()
    # Giới hạn số ảnh phải là số dương nếu có truyền
    if tham_so.gioi_han is not None and tham_so.gioi_han <= 0:
        # Báo lỗi tham số rồi thoát
        print("LỖI: --gioi-han phải là số dương.")
        raise SystemExit(1)
    # Thời gian nghỉ phải là số hữu hạn không âm
    if not math.isfinite(tham_so.nghi_giua_lan_goi) or tham_so.nghi_giua_lan_goi < 0:
        # Báo lỗi tham số rồi thoát
        print("LỖI: --nghi-giua-lan-goi phải là số không âm (giây).")
        raise SystemExit(1)
    # Đọc danh sách dòng nhãn cần đánh giá
    cac_hang = _doc_nhan(DUONG_DAN_NHAN, None, tham_so.gioi_han)
    # File nhãn thiếu/lỗi thì dừng có kiểm soát
    if cac_hang is None:
        # In thông báo lỗi
        print(f"LỖI: không tìm thấy file nhãn: {DUONG_DAN_NHAN}")
        # Thoát mã 1
        raise SystemExit(1)
    # Không có dòng nào sau khi lọc thì thông báo
    if not cac_hang:
        # In thông báo
        print("Không có ảnh nào để đánh giá (kiểm tra lại --gioi-han).")
        # Thoát bình thường
        raise SystemExit(0)
    # Đọc cấu hình AI từ .env/biến môi trường (không in API_KEY)
    cau_hinh, ly_do_cau_hinh = doc_cau_hinh_ai()
    # Cấu hình sai thì báo rõ và dừng
    if cau_hinh is None:
        # In lý do cấu hình tiếng Việt
        print(f"LỖI cấu hình AI: {ly_do_cau_hinh}")
        # Thoát mã 1
        raise SystemExit(1)
    # Đặt lại bộ đếm gọi AI ở đầu lần chạy
    dat_lai_bo_dem_ai()
    # Cảnh báo chỉ dùng ảnh giả vì văn bản OCR được gửi lên API
    print("LƯU Ý: chỉ chạy với ảnh mẫu giả; không gửi ảnh/nội dung CCCD thật lên API miễn phí.")
    # In cấu hình không bí mật của lượt chạy
    print(
        f"Số ảnh: {len(cac_hang)} | model: {cau_hinh['model']} | "
        f"cổng: {cau_hinh['url']}"
    )
    # In chế độ cache và thời gian nghỉ giữa các lần gọi thật
    print(
        f"Cache: {'bỏ qua (--bo-cache)' if tham_so.bo_cache else 'bật'} | "
        f"nghỉ giữa các lần gọi AI thật: {tham_so.nghi_giua_lan_goi:g} giây | "
        f"giới hạn HTTP mỗi lần chạy: {cau_hinh['toi_da_moi_lan_chay']}"
    )
    # Cảnh báo nếu số ảnh lớn hơn giới hạn cấu hình (không tự sửa .env)
    if len(cac_hang) > cau_hinh["toi_da_moi_lan_chay"]:
        # In gợi ý tăng giới hạn trong .env
        print(
            "LƯU Ý: số ảnh đã vượt AI_TOI_DA_MOI_LAN_CHAY; nếu chạm giới hạn, "
            "hãy tăng giá trị này trong .env (script không tự sửa .env)."
        )
    # Khởi tạo bộ đếm thống kê
    thong_ke = _tao_thong_ke()
    # Đếm lý do bỏ qua/lỗi ảnh
    bo_dem_ly_do_anh = Counter()
    # Đếm lý do lỗi AI
    bo_dem_ly_do_ai = Counter()
    # Đếm cảnh báo AI (một phần trường bị loại)
    bo_dem_canh_bao_ai = Counter()
    # Danh sách ảnh OCR không ra dòng nào
    anh_khong_co_dong = []
    # Danh sách ảnh lỗi đọc ảnh/OCR
    anh_loi_ocr = []
    # Số ảnh đã xét (kể cả bỏ qua)
    so_anh_da_xet = 0
    # Số ảnh đã xử lý xong và được tính vào bảng
    so_anh_da_xu_ly = 0
    # Số lần đọc được từ cache
    so_cache_hit = 0
    # Số lần ghi cache mới thành công
    so_cache_ghi_moi = 0
    # Số lần gọi AI thật (cache miss)
    so_lan_goi_that = 0
    # Số ảnh gặp lỗi AI (không gồm ảnh bị bỏ qua vì OCR 0 dòng)
    so_loi_ai = 0
    # Số ảnh AI thành công nhưng có cảnh báo trường bị loại
    so_canh_bao_ai = 0
    # Cờ cho biết lượt chạy bị dừng giữa chừng
    bi_dung_giua_chung = False
    # Lý do dừng giữa chừng: "429" hoặc "gioi_han"
    ly_do_dung = ""
    # Duyệt từng dòng nhãn kèm số thứ tự
    for stt, hang in enumerate(cac_hang, start=1):
        # Tăng số ảnh đã xét
        so_anh_da_xet += 1
        # Chuẩn hóa tên file ảnh
        ten_file = _chuan_hoa_ten_file(hang.get("ten_file"))
        # Đường dẫn ảnh mẫu giả
        duong_dan_anh = THU_MUC_MAU / ten_file
        # Đọc ảnh an toàn
        anh = doc_anh(duong_dan_anh)
        # Không đọc được ảnh thì bỏ qua, không gọi AI
        if anh is None:
            # Ghi lý do bỏ qua
            bo_dem_ly_do_anh["Không đọc được ảnh (doc_anh trả None)"] += 1
            # Lưu tên ảnh lỗi
            anh_loi_ocr.append(ten_file)
            # In tiến độ
            print(f"[{stt}/{len(cac_hang)}] {ten_file}: BỎ QUA — không đọc được ảnh", flush=True)
            # Sang ảnh kế tiếp
            continue
        # OCR một lần trên ảnh gốc, không tiền xử lý
        ket_qua_ocr = ocr_anh(anh)
        # ocr_anh trả None nghĩa là lỗi OCR, không gọi AI
        if ket_qua_ocr is None:
            # Ghi lý do bỏ qua
            bo_dem_ly_do_anh["ocr_anh trả None (lỗi OCR)"] += 1
            # Lưu tên ảnh lỗi
            anh_loi_ocr.append(ten_file)
            # In tiến độ
            print(f"[{stt}/{len(cac_hang)}] {ten_file}: BỎ QUA — lỗi OCR", flush=True)
            # Sang ảnh kế tiếp
            continue
        # Gom các đoạn cùng dòng và sắp thứ tự đọc
        dong_da_sap = sap_xep_dong(ket_qua_ocr)
        # Không có dòng nào thì bỏ qua, không gọi AI và không tính mẫu số
        if not dong_da_sap:
            # Ghi lý do bỏ qua
            bo_dem_ly_do_anh["OCR 0 dòng"] += 1
            # Lưu tên ảnh không có dòng OCR
            anh_khong_co_dong.append(ten_file)
            # In tiến độ
            print(f"[{stt}/{len(cac_hang)}] {ten_file}: BỎ QUA — OCR 0 dòng", flush=True)
            # Sang ảnh kế tiếp
            continue
        # Ghép nội dung các dòng OCR thành một văn bản
        van_ban_ocr = "\n".join(dong["text"] for dong in dong_da_sap)
        # Tách trường bằng quy tắc trên các dòng đã sắp xếp
        ban_ghi_quy_tac = tach_truong_tu_ocr(dong_da_sap, ten_file=ten_file)
        # Tách trường lỗi bất ngờ thì bỏ qua ảnh, không gọi AI
        if ban_ghi_quy_tac is None:
            # Ghi lý do bỏ qua
            bo_dem_ly_do_anh["tach_truong_tu_ocr trả None"] += 1
            # Lưu tên ảnh lỗi
            anh_loi_ocr.append(ten_file)
            # In tiến độ
            print(
                f"[{stt}/{len(cac_hang)}] {ten_file}: BỎ QUA — không tách được trường",
                flush=True,
            )
            # Sang ảnh kế tiếp
            continue
        # Lấy giá trị 8 trường từ quy tắc
        gia_tri_quy_tac = _lay_gia_tri_quy_tac(ban_ghi_quy_tac)
        # Tạo khóa cache cho ảnh này
        khoa_cache = _tao_khoa_cache(cau_hinh, ten_file, van_ban_ocr)
        # Tính đường dẫn file cache
        duong_dan_cache = _duong_dan_cache(khoa_cache)
        # Dữ liệu AI mặc định rỗng
        du_lieu_ai = None
        # Lý do/cảnh báo AI mặc định rỗng
        ly_do_ai = None
        # Cờ cho biết kết quả lấy từ cache
        la_cache_hit = False
        # Cờ cho biết lần này có gọi AI thật không
        co_goi_ai_that = False
        # Nếu không bỏ qua cache thì thử đọc cache trước
        if not tham_so.bo_cache:
            # Đọc cache theo đúng khóa
            ket_qua_cache = _doc_cache(duong_dan_cache, khoa_cache)
            # Cache hợp lệ thì dùng luôn, không gọi API
            if ket_qua_cache is not None:
                # Lấy dữ liệu AI từ cache
                du_lieu_ai, ly_do_ai = ket_qua_cache
                # Đánh dấu cache hit
                la_cache_hit = True
                # Tăng số lần cache hit
                so_cache_hit += 1
        # Cache miss (hoặc --bo-cache) thì gọi AI thật
        if not la_cache_hit:
            # Nghỉ giữa các lần gọi thật (không nghỉ trước lần đầu)
            if so_lan_goi_that > 0 and tham_so.nghi_giua_lan_goi > 0:
                # Chờ đúng số giây đã cấu hình
                time.sleep(tham_so.nghi_giua_lan_goi)
            # Đánh dấu lần này gọi thật
            co_goi_ai_that = True
            # Tăng số lần gọi AI thật
            so_lan_goi_that += 1
            # Gọi AI chuẩn hóa văn bản OCR
            du_lieu_ai, ly_do_ai = chuan_hoa_bang_ai(van_ban_ocr)
        # Xử lý khi AI không trả được dữ liệu
        if du_lieu_ai is None:
            # Tăng số ảnh lỗi AI
            so_loi_ai += 1
            # Lưu lý do lỗi AI (không chứa khóa/OCR)
            bo_dem_ly_do_ai[ly_do_ai or "Không rõ lý do"] += 1
            # Nếu là 429 sau khi thử lại thì dừng ngay, không gọi tiếp
            if _la_loi_429(ly_do_ai):
                # Đánh dấu dừng do 429
                bi_dung_giua_chung = True
                # Ghi lý do dừng
                ly_do_dung = "429"
                # Thông báo dừng và gợi ý chờ
                print(
                    "\nDỪNG GỌI AI: AI vẫn báo HTTP 429 sau khi đã thử lại.",
                    flush=True,
                )
                # Gợi ý chạy lại sau và dùng cache
                print(
                    "Gợi ý: chờ vài phút rồi chạy lại, kết quả đã lưu cache.",
                    flush=True,
                )
                # Thoát vòng lặp, không xử lý ảnh này vào bảng
                break
            # Nếu chạm giới hạn gọi AI thì dừng, không gọi tiếp
            if _la_loi_gioi_han(ly_do_ai):
                # Đánh dấu dừng do giới hạn
                bi_dung_giua_chung = True
                # Ghi lý do dừng
                ly_do_dung = "gioi_han"
                # Thông báo dừng
                print(
                    "\nDỪNG GỌI AI: đã đạt giới hạn gọi AI trong lần chạy này.",
                    flush=True,
                )
                # Nhắc tăng giới hạn trong .env, không tự sửa
                print(
                    "Hãy tăng AI_TOI_DA_MOI_LAN_CHAY trong .env "
                    f"(hiện tại {cau_hinh['toi_da_moi_lan_chay']}); "
                    "script không tự sửa .env.",
                    flush=True,
                )
                # Thoát vòng lặp, không xử lý ảnh này vào bảng
                break
        # Trường hợp AI thành công (có thể kèm cảnh báo trường bị loại)
        else:
            # Có cảnh báo trường bị loại thì đếm riêng
            if ly_do_ai:
                # Tăng số ảnh có cảnh báo AI
                so_canh_bao_ai += 1
                # Đếm lý do cảnh báo
                bo_dem_canh_bao_ai[ly_do_ai] += 1
            # Chỉ ghi cache khi lần này gọi AI thật thành công
            if co_goi_ai_that:
                # Ghi kết quả vào cache
                if _ghi_cache(duong_dan_cache, khoa_cache, du_lieu_ai, ly_do_ai):
                    # Tăng số lần ghi cache mới
                    so_cache_ghi_moi += 1
                # Ghi cache lỗi thì cảnh báo nhưng vẫn tiếp tục
                else:
                    # In cảnh báo không làm dừng chương trình
                    print(
                        f"CẢNH BÁO: không ghi được cache cho {ten_file}; vẫn tiếp tục.",
                        flush=True,
                    )
        # Lấy giá trị 8 trường từ AI (None nếu AI lỗi)
        gia_tri_ai = _lay_gia_tri_ai(du_lieu_ai)
        # Trộn AI + dự phòng quy tắc
        gia_tri_du_phong = _tron_du_phong(gia_tri_quy_tac, gia_tri_ai)
        # Gom 3 phương án để cộng thống kê
        gia_tri_theo_phuong_an = {
            # Phương án quy tắc
            "quy_tac": gia_tri_quy_tac,
            # Phương án AI
            "ai": gia_tri_ai,
            # Phương án AI + dự phòng
            "ai_du_phong": gia_tri_du_phong,
        }
        # Cộng kết quả so khớp của ảnh này
        _cong_ket_qua(thong_ke, hang, gia_tri_theo_phuong_an)
        # Tăng số ảnh đã xử lý xong
        so_anh_da_xu_ly += 1
        # Xác định nguồn AI để in tiến độ
        nguon_ai = "cache" if la_cache_hit else "gọi thật"
        # Ghi rõ nếu AI lỗi nhưng không dừng
        if du_lieu_ai is None:
            # In tiến độ kèm lỗi AI
            print(
                f"[{stt}/{len(cac_hang)}] {ten_file}: {len(dong_da_sap)} dòng OCR | "
                f"AI lỗi ({nguon_ai}); vẫn tính quy tắc/dự phòng",
                flush=True,
            )
        # AI thành công hoặc lấy cache
        else:
            # In tiến độ không in dữ liệu
            print(
                f"[{stt}/{len(cac_hang)}] {ten_file}: {len(dong_da_sap)} dòng OCR | "
                f"AI: {nguon_ai}",
                flush=True,
            )
    # Tổng hợp số ảnh bỏ qua/lỗi
    so_anh_bo_qua = len(anh_khong_co_dong) + len(anh_loi_ocr)
    # Số ảnh chưa xét do dừng giữa chừng
    so_anh_chua_xet = len(cac_hang) - so_anh_da_xet
    # In phần tổng hợp lượt chạy
    print("\n=== TỔNG HỢP LƯỢT CHẠY ===")
    # In số ảnh đã xét/xử lý/bỏ qua
    print(
        f"Ảnh đã xét: {so_anh_da_xet}/{len(cac_hang)} | "
        f"xử lý xong: {so_anh_da_xu_ly} | bỏ qua: {so_anh_bo_qua} | "
        f"chưa xét: {so_anh_chua_xet}"
    )
    # In rõ số ảnh bị bỏ khỏi mẫu số
    print(
        f"Bỏ khỏi mẫu số: {len(anh_khong_co_dong)} ảnh OCR 0 dòng, "
        f"{len(anh_loi_ocr)} ảnh lỗi đọc ảnh/OCR."
    )
    # In số lần gọi AI thật/HTTP thực tế
    print(
        f"Số lần gọi AI thật (cache miss): {so_lan_goi_that} | "
        f"HTTP thực tế (tính cả thử lại): {lay_so_lan_goi_ai()}"
    )
    # In thông tin cache, lỗi AI và cảnh báo AI
    print(
        f"Cache: {so_cache_hit} hit, {so_cache_ghi_moi} ghi mới | "
        f"Ảnh/AI lỗi: {so_loi_ai} | "
        f"Cảnh báo trường AI bị loại: {so_canh_bao_ai}"
    )
    # In danh sách ảnh OCR 0 dòng nếu có
    if anh_khong_co_dong:
        # In tên ảnh bị bỏ do OCR 0 dòng
        print(f"Ảnh OCR 0 dòng ({len(anh_khong_co_dong)}): {', '.join(anh_khong_co_dong)}")
    # In danh sách ảnh lỗi đọc ảnh/OCR nếu có
    if anh_loi_ocr:
        # In tên ảnh lỗi
        print(f"Ảnh lỗi đọc ảnh/OCR ({len(anh_loi_ocr)}): {', '.join(anh_loi_ocr)}")
    # In lý do chung của ảnh bị bỏ qua
    _in_ly_do("Lý do bỏ qua ảnh", bo_dem_ly_do_anh)
    # In lý do chung của lỗi AI
    _in_ly_do("Lý do lỗi AI", bo_dem_ly_do_ai)
    # In lý do cảnh báo AI (nếu có)
    _in_ly_do("Lý do cảnh báo AI", bo_dem_canh_bao_ai)
    # In 2 bảng so sánh; nếu dừng giữa chừng thì ghi rõ số liệu tạm
    for ma_chi_so, ten_chi_so in CAC_CHI_SO:
        # In bảng cho chỉ số hiện tại
        _in_bang(
            thong_ke,
            ten_chi_so,
            ma_chi_so,
            la_so_lieu_tam=bi_dung_giua_chung,
        )
    # In nhận xét cải thiện/giảm so với quy tắc
    _in_nhan_xet(thong_ke, la_so_lieu_tam=bi_dung_giua_chung)
    # Nếu bị dừng do 429 thì nhắc lại gợi ý cuối báo cáo
    if bi_dung_giua_chung and ly_do_dung == "429":
        # In gợi ý rõ ràng cho người dùng
        print(
            "\nGhi chú: chờ vài phút rồi chạy lại, kết quả đã lưu cache; "
            "script đã dừng gọi AI sau lỗi 429."
        )
    # Nếu bị dừng do giới hạn thì nhắc tăng biến môi trường
    elif bi_dung_giua_chung and ly_do_dung == "gioi_han":
        # In gợi ý tăng giới hạn
        print(
            "\nGhi chú: hãy tăng AI_TOI_DA_MOI_LAN_CHAY trong .env rồi chạy lại; "
            "kết quả các ảnh đã xong đã được lưu cache."
        )


# Chạy khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Gọi hàm chính
    main()
