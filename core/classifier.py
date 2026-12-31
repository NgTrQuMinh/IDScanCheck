# -*- coding: utf-8 -*-
"""Thu thập lý do, phân loại 3 nhóm và phát hiện trùng số CCCD (G7.07–G7.09).

Gồm 3 hàm chính (theo docs/CLASSIFICATION_RULES.md mục 4, 5, 6):
- thu_thap_ly_do(ban_ghi, canh_bao_anh=None, canh_bao_ocr=None, cau_hinh=None):
    Gom mọi lý do nghi ngờ vào ban_ghi.ly_do, giữ nguyên lý do cũ và loại trùng
    theo bộ ba (ma, truong, thong_bao). Mỗi lý do là một LyDo dict có câu
    thong_bao tiếng Việt ngắn, dễ hiểu. Tự sinh các mã:
      L01 thiếu trường bắt buộc, L06 số CCCD sai, L07 ngày sinh sai,
      L08 CCCD không khớp giới tính/năm sinh (nếu bat_L08), L11 họ tên có ký tự
      lạ/chữ số, L05 độ tin cậy OCR thấp (nguồn ocr/ai), L04 cảnh báo ảnh (tôn
      trọng bat_L04_cho_qr), L09 QR khác OCR (nếu bat_doi_chieu_qr_ocr), L12 dữ
      liệu nhập tay chưa xác nhận. Các mã L02/L03/L10/L13 do bước khác gắn và
      được giữ nguyên.
- phan_loai(ban_ghi, cau_hinh=None) -> str:
    Gán ban_ghi.trang_thai theo đúng thứ tự ưu tiên mục 5: chua_ro (có lý do
    L01/L02/L03/L13, thiếu trường bắt buộc hoặc không có dữ liệu nào) ->
    can_xem_lai (còn bất kỳ lý do nào khác) -> chac_chan (nguồn qr, hoặc
    da_xac_nhan, hoặc bat_ocr_tu_chac_chan bật với ocr/ai đủ tin cậy) -> còn lại
    là can_xem_lai. Mặc định nghi ngờ thì KHÔNG xếp vào chac_chan.
- phat_hien_trung(danh_sach_ban_ghi) -> list[BanGhi]:
    Tìm các bản ghi có cùng so_cccd hợp lệ 12 chữ số trong cùng lô, thêm lý do
    L10 "Trùng số CCCD với ảnh {ten_file}" cho tất cả bản ghi trùng (không nhân
    đôi nếu gọi lại), trả danh sách bản ghi bị trùng theo thứ tự đầu vào.

Không đổi config.py (giữ nguyên ngưỡng và các cờ đã chốt), không thêm thư viện.

Cách chạy thử (offline, không đọc ảnh, không gọi mạng):
    .\\venv\\Scripts\\python.exe -X utf8 core\\classifier.py
    .\\venv\\Scripts\\python.exe -m pytest -q tests\\test_classifier.py

Kết quả mong đợi:
- core\\classifier.py in các dòng "[OK] ..." cho từng ca G7.07–G7.09.
- Dòng cuối: "Tất cả kiểm tra G7.07–G7.09: OK", mã thoát 0.
- pytest: "10 passed" (10 ca cho phan_loai G7.08).
"""

import math
import sys
from pathlib import Path
from typing import Optional

# Khi chạy trực tiếp file này, thêm thư mục gốc dự án vào sys.path để import config/core
if __package__ in (None, ""):
    # Thư mục gốc dự án là thư mục cha của core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Đọc cấu hình mặc định từ config.py (không tự sửa ngưỡng hay cờ)
from config import CAU_HINH

# Mô hình bản ghi, kiểu lý do và hàm tạo LyDo chuẩn 3 khóa
from core.models import BanGhi, LyDo, chuan_hoa_loai_giay_to, tao_ly_do

# Hàm chuẩn hóa họ tên dùng để lấy lý do L11 (không tự ghi đè dữ liệu)
from core.normalize import chuan_hoa_ho_ten

# Các hàm kiểm tra G7.01–G7.02 và G7.05 dùng lại cho G7.07
from core.validators import doi_chieu_so_cccd, kiem_tra_ngay_sinh, kiem_tra_so_cccd

# Các trường dữ liệu dùng để xét "không có dữ liệu nào" và nhận cảnh báo OCR
TRUONG_DU_LIEU = (
    # 8 trường CCCD
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
    "ngay_het_han",
    # Trường riêng hộ chiếu
    "so_ho_chieu",
    "quoc_tich",
    "nuoc_cap",
    "so_ca_nhan",
    # Trường riêng giấy phép lái xe
    "so_giay_phep",
    "hang",
)

# Câu thông báo L04 tương ứng từng mã cảnh báo chất lượng ảnh của preprocess
THONG_BAO_CANH_BAO_ANH = {
    "mo": "Ảnh hơi mờ, nên kiểm tra kỹ",
    "qua_toi": "Ảnh quá tối, nên kiểm tra kỹ",
    "qua_sang": "Ảnh quá sáng, nên kiểm tra kỹ",
    "qua_nho": "Ảnh quá nhỏ, nên kiểm tra kỹ",
}

# Câu thông báo chung cho cảnh báo ảnh không nằm trong danh sách mã chuẩn
THONG_BAO_CANH_BAO_ANH_MAC_DINH = "Ảnh có cảnh báo chất lượng, nên kiểm tra kỹ"

# Câu thông báo chung cho canh_bao_ocr không chỉ rõ được tên trường
THONG_BAO_OCR_CHUNG = "Có dòng chữ OCR đọc chưa chắc chắn"

# Nhóm mã lý do luôn xếp vào chua_ro theo quy tắc 1 mục 5
MA_LY_DO_CHUA_RO = frozenset({"L01", "L02", "L03", "L13"})


# Đọc một khóa cấu hình: ưu tiên cau_hinh truyền vào, thiếu thì lấy CAU_HINH
def _doc_cau_hinh(cau_hinh: Optional[dict], khoa: str):
    """Trả giá trị khóa trong cau_hinh nếu có, ngược lại lấy từ CAU_HINH."""
    # Chỉ dùng cau_hinh khi đó là dict và có khóa cần đọc
    if isinstance(cau_hinh, dict) and khoa in cau_hinh:
        # Trả giá trị người gọi truyền vào (tiện test mà không sửa config.py)
        return cau_hinh[khoa]
    # Mặc định đọc từ cấu hình chuẩn của dự án
    return CAU_HINH[khoa]


# Lấy danh sách trường bắt buộc theo loại giấy tờ của bản ghi
def _lay_truong_bat_buoc(ban_ghi, cau_hinh: Optional[dict] = None) -> list:
    """Trả trường bắt buộc theo loai_giay_to; CCCD giữ tương thích truong_bat_buoc."""
    # Chuẩn hóa loại giấy tờ; thiếu/lạ quay về CCCD
    loai = chuan_hoa_loai_giay_to(getattr(ban_ghi, "loai_giay_to", None))
    # CCCD: ưu tiên khóa truong_bat_buoc nếu người gọi truyền riêng để không phá test cũ
    if loai == "cccd":
        # Người gọi truyền riêng truong_bat_buoc thì dùng đúng giá trị đó
        if isinstance(cau_hinh, dict) and "truong_bat_buoc" in cau_hinh:
            # Trả bản sao danh sách truyền vào
            gia_tri = cau_hinh.get("truong_bat_buoc")
            # Chỉ nhận list/tuple; kiểu khác quay về mặc định bên dưới
            if isinstance(gia_tri, (list, tuple)):
                # Trả danh sách trường
                return list(gia_tri)
        # Không truyền riêng thì đọc bảng theo loại từ cấu hình
        bang = _doc_cau_hinh(cau_hinh, "truong_bat_buoc_theo_loai")
        # Chỉ dùng mục cccd khi bảng hợp lệ
        if isinstance(bang, dict) and isinstance(bang.get("cccd"), (list, tuple)):
            # Trả bản sao danh sách CCCD
            return list(bang["cccd"])
        # Cuối cùng quay về khóa cấu hình cũ
        return list(_doc_cau_hinh(cau_hinh, "truong_bat_buoc"))
    # Hộ chiếu/GPLX: đọc bảng trường bắt buộc theo loại
    bang = _doc_cau_hinh(cau_hinh, "truong_bat_buoc_theo_loai")
    # Có mục đúng loại thì dùng mục đó
    if isinstance(bang, dict) and isinstance(bang.get(loai), (list, tuple)):
        # Trả bản sao danh sách trường của loại này
        return list(bang[loai])
    # Cấu hình cũ không có bảng theo loại thì dùng danh sách trường chung
    return list(_doc_cau_hinh(cau_hinh, "truong_bat_buoc"))


# Kiểm tra một trường có giá trị thực sự hay không (không tính None/rỗng/khoảng trắng)
def _co_gia_tri(gia_tri) -> bool:
    """Trả True nếu giá trị khác None và không rỗng sau khi bỏ khoảng trắng."""
    # None nghĩa là chưa đọc được/thiếu dữ liệu
    if gia_tri is None:
        # Không có giá trị
        return False
    # Chuỗi rỗng hoặc toàn khoảng trắng cũng coi như thiếu
    if isinstance(gia_tri, str):
        # Bỏ khoảng trắng hai đầu rồi kiểm tra còn nội dung không
        return bool(gia_tri.strip())
    # Các kiểu khác (ví dụ số) coi như có giá trị để phần kiểm tra định dạng bắt lỗi
    return True


# Kiểm tra một giá trị có phải số thực hữu hạn (không bool, không NaN/inf)
def _la_so_huu_han(gia_tri) -> bool:
    """Trả True nếu giá trị là int/float hợp lệ (không phải bool, NaN, inf)."""
    # bool là lớp con của int nên phải loại riêng; chỉ nhận int/float
    if not isinstance(gia_tri, (int, float)) or isinstance(gia_tri, bool):
        # Không phải số hợp lệ
        return False
    # Loại NaN/inf để phép so sánh ngưỡng luôn đúng nghĩa
    return math.isfinite(float(gia_tri))


# Tạo khóa chống trùng cho một phần tử ly_do (kể cả phần tử lỗi định dạng)
def _khoa_ly_do(ly_do) -> tuple:
    """Trả bộ ba (ma, truong, thong_bao) để nhận biết lý do đã có hay chưa."""
    # Phần tử chuẩn là dict LyDo 3 khóa
    if isinstance(ly_do, dict):
        # Lấy đủ 3 khóa, thiếu khóa nào coi như None
        return (ly_do.get("ma"), ly_do.get("truong"), ly_do.get("thong_bao"))
    # Phần tử lạ (nếu có) vẫn có khóa riêng để không làm sập khi loại trùng
    return (None, None, str(ly_do))


# Thêm một LyDo vào ban_ghi nếu bộ ba (ma, truong, thong_bao) chưa tồn tại
def _them_ly_do(ban_ghi: BanGhi, da_co: set, ma: str, truong: Optional[str], thong_bao: str) -> bool:
    """Thêm LyDo mới, bỏ qua nếu trùng; trả True nếu thật sự thêm."""
    # Khóa nhận diện lý do cần thêm
    khoa = (ma, truong, thong_bao)
    # Nếu đã có lý do y hệt (cũ hoặc vừa thêm) thì không thêm nữa
    if khoa in da_co:
        # Báo là không thêm
        return False
    # Ghi nhận khóa để lần sau không thêm trùng
    da_co.add(khoa)
    # Tạo LyDo chuẩn 3 khóa và gắn vào bản ghi
    ban_ghi.ly_do.append(tao_ly_do(ma, truong, thong_bao))
    # Báo là đã thêm lý do mới
    return True


# G7.07: gom mọi lý do nghi ngờ cho một bản ghi, loại trùng, giữ lý do cũ
def thu_thap_ly_do(
    ban_ghi: Optional[BanGhi],
    canh_bao_anh=None,
    canh_bao_ocr=None,
    cau_hinh: Optional[dict] = None,
) -> list[LyDo]:
    """Gom lý do kiểm tra vào ban_ghi.ly_do (không trùng) và trả lại danh sách."""
    # Không có bản ghi thì không thể thu thập, trả rỗng để không làm sập
    if ban_ghi is None:
        # Trả danh sách rỗng an toàn
        return []
    # Phòng khi ly_do bị hỏng/không phải list thì tạo lại list rỗng
    if not isinstance(getattr(ban_ghi, "ly_do", None), list):
        # Gán list rỗng để các bước sau gắn lý do được
        ban_ghi.ly_do = []
    # Tập khóa các lý do đã có để loại trùng (giữ nguyên lý do cũ của bản ghi)
    da_co = {_khoa_ly_do(ly_do) for ly_do in ban_ghi.ly_do}
    # Loại giấy tờ đã chuẩn hóa (cccd/ho_chieu/gplx; thiếu/lạ quay về cccd)
    loai_giay_to = chuan_hoa_loai_giay_to(getattr(ban_ghi, "loai_giay_to", None))
    # Danh sách trường bắt buộc theo loại giấy tờ của bản ghi
    truong_bat_buoc = _lay_truong_bat_buoc(ban_ghi, cau_hinh)
    # Lấy nguồn dữ liệu hiện tại của bản ghi (qr, ocr, ai hoặc tay)
    nguon = getattr(ban_ghi, "nguon", None)

    # --- L01: thiếu trường bắt buộc (mỗi trường thiếu là một lý do) ---
    # Duyệt từng trường bắt buộc theo cấu hình
    for truong in truong_bat_buoc:
        # Đọc giá trị trường tương ứng trên bản ghi (thiếu thuộc tính coi như None)
        gia_tri = getattr(ban_ghi, truong, None)
        # Nếu trường None/rỗng/toàn khoảng trắng thì gắn L01
        if not _co_gia_tri(gia_tri):
            # Thêm lý do L01 với câu tiếng Việt ngắn theo mẫu đặc tả
            _them_ly_do(ban_ghi, da_co, "L01", truong, f"Thiếu {truong}")

    # --- L06: số CCCD có giá trị nhưng sai định dạng 12 chữ số ---
    # Chỉ kiểm tra CCCD khi bản ghi là CCCD; hộ chiếu/GPLX không có số CCCD
    if loai_giay_to == "cccd":
        # Gọi hàm kiểm tra G7.01 một lần, lưu lại để L08 biết đã qua L06 chưa
        ly_do_so_cccd = kiem_tra_so_cccd(getattr(ban_ghi, "so_cccd", None))
    else:
        # Không phải CCCD thì bỏ qua kiểm tra số CCCD
        ly_do_so_cccd = []
    # Duyệt từng câu lý do L06 do hàm kiểm tra trả về
    for cau in ly_do_so_cccd:
        # Gắn từng câu lý do vào trường so_cccd với mã L06
        _them_ly_do(ban_ghi, da_co, "L06", "so_cccd", cau)

    # --- L07: ngày sinh có giá trị nhưng sai định dạng/lịch/tương lai/tuổi ---
    # Gọi hàm kiểm tra G7.02 một lần, lưu lại để L08 biết đã qua L07 chưa
    ly_do_ngay_sinh = kiem_tra_ngay_sinh(getattr(ban_ghi, "ngay_sinh", None))
    # Duyệt từng câu lý do L07 do hàm kiểm tra trả về
    for cau in ly_do_ngay_sinh:
        # Gắn từng câu lý do vào trường ngay_sinh với mã L07
        _them_ly_do(ban_ghi, da_co, "L07", "ngay_sinh", cau)

    # --- L08: đối chiếu số CCCD với giới tính và năm sinh (nếu cờ đang bật) ---
    # Chỉ chạy cho CCCD và khi bật cờ, đã qua L06/L07 và có giá trị giới tính
    if (
        # Bản ghi phải là CCCD
        loai_giay_to == "cccd"
        # Cờ cấu hình cho phép bật đối chiếu L08
        and _doc_cau_hinh(cau_hinh, "bat_L08")
        # Số CCCD phải vừa qua L06 (không còn lý do L06)
        and not ly_do_so_cccd
        # Ngày sinh phải vừa qua L07 (không còn lý do L07)
        and not ly_do_ngay_sinh
        # Giới tính phải có giá trị (khác None/rỗng/toàn khoảng trắng)
        and _co_gia_tri(getattr(ban_ghi, "gioi_tinh", None))
    ):
        # Gọi hàm G7.05; hàm tự bỏ qua tiếp nếu giới tính không nhận ra
        for cau in doi_chieu_so_cccd(
            # Truyền số CCCD đã qua kiểm tra L06
            getattr(ban_ghi, "so_cccd", None),
            # Truyền giới tính để đối chiếu chữ số thứ 4
            getattr(ban_ghi, "gioi_tinh", None),
            # Truyền ngày sinh đã qua kiểm tra L07
            getattr(ban_ghi, "ngay_sinh", None),
        ):
            # Gắn lý do L08 vào trường so_cccd theo đặc tả
            _them_ly_do(ban_ghi, da_co, "L08", "so_cccd", cau)

    # --- L11: họ tên có chữ số hoặc ký tự lạ ---
    # Gọi hàm G7.04 để lấy lý do; bỏ kết quả tên đã chuẩn hóa, không ghi đè dữ liệu
    _, ly_do_ho_ten = chuan_hoa_ho_ten(getattr(ban_ghi, "ho_ten", None))
    # Mỗi lý do của họ tên là một LyDo mã L11
    for cau in ly_do_ho_ten:
        # Gắn lý do L11 vào trường ho_ten
        _them_ly_do(ban_ghi, da_co, "L11", "ho_ten", cau)

    # --- L05: độ tin cậy OCR thấp (chỉ áp dụng cho nguồn ocr/ai) ---
    # Chỉ xét độ tin cậy OCR/AI khi nguồn là ocr hoặc ai
    if nguon in ("ocr", "ai"):
        # Đọc ngưỡng tin cậy OCR từ cấu hình (mặc định 0.8)
        nguong = float(_doc_cau_hinh(cau_hinh, "nguong_tin_cay_ocr"))
        # Độ tin cậy theo từng trường (có thể None hoặc không phải dict)
        do_tin_cay_truong = getattr(ban_ghi, "do_tin_cay_truong", None)
        # Độ tin cậy chung dùng khi không có độ tin cậy riêng của trường
        do_tin_cay_chung = getattr(ban_ghi, "do_tin_cay", None)
        # Duyệt các trường bắt buộc lấy từ OCR/AI
        for truong in truong_bat_buoc:
            # Lấy giá trị trường để bỏ qua trường thiếu (trường thiếu đã có L01)
            gia_tri = getattr(ban_ghi, truong, None)
            # Trường thiếu thì không sinh L05 để tránh lý do trùng nghĩa
            if not _co_gia_tri(gia_tri):
                # Chuyển sang trường kế tiếp
                continue
            # Ưu tiên độ tin cậy riêng của trường nếu có trong dict
            if isinstance(do_tin_cay_truong, dict) and truong in do_tin_cay_truong:
                # Lấy độ tin cậy của đúng trường này
                do_tin_cay = do_tin_cay_truong.get(truong)
            # Không có độ tin cậy riêng thì quay về độ tin cậy chung
            else:
                # Dùng do_tin_cay chung của cả bản ghi
                do_tin_cay = do_tin_cay_chung
            # Thiếu/sai số hoặc thấp hơn ngưỡng thì sinh L05 cho trường
            if (not _la_so_huu_han(do_tin_cay)) or float(do_tin_cay) < nguong:
                # Câu thông báo đúng mẫu đặc tả, nêu tên trường
                _them_ly_do(
                    ban_ghi,
                    da_co,
                    "L05",
                    truong,
                    f"Dòng '{truong}' đọc chưa chắc chắn",
                )
        # Chuẩn hóa canh_bao_ocr về list để duyệt an toàn
        if canh_bao_ocr is None:
            # Không truyền cảnh báo OCR thì coi như danh sách rỗng
            ds_canh_bao_ocr = []
        # Nếu truyền một chuỗi đơn thì đóng gói thành list
        elif isinstance(canh_bao_ocr, str):
            # Bọc chuỗi thành list một phần tử
            ds_canh_bao_ocr = [canh_bao_ocr]
        # Nếu truyền list/tuple thì sao chép sang list
        elif isinstance(canh_bao_ocr, (list, tuple)):
            # Đổi về list để duyệt thống nhất
            ds_canh_bao_ocr = list(canh_bao_ocr)
        # Kiểu khác thì bỏ qua an toàn
        else:
            # Không có cảnh báo OCR hợp lệ
            ds_canh_bao_ocr = []
        # Duyệt từng cảnh báo OCR để chuyển thành lý do L05
        for muc in ds_canh_bao_ocr:
            # Tên trường nhận ra được từ cảnh báo (nếu có)
            truong_canh_bao = None
            # Trường hợp cảnh báo là tên trường dạng chuỗi
            if isinstance(muc, str) and muc.strip() in TRUONG_DU_LIEU:
                # Lấy tên trường sau khi bỏ khoảng trắng thừa
                truong_canh_bao = muc.strip()
            # Trường hợp cảnh báo là dict có khóa "truong"
            elif isinstance(muc, dict):
                # Đọc tên trường nếu có
                ung_vien = muc.get("truong")
                # Chỉ nhận tên trường thuộc 8 trường dữ liệu CCCD
                if isinstance(ung_vien, str) and ung_vien.strip() in TRUONG_DU_LIEU:
                    # Lấy tên trường hợp lệ
                    truong_canh_bao = ung_vien.strip()
            # Nếu nhận ra tên trường thì sinh L05 đúng trường đó
            if truong_canh_bao is not None:
                # Thêm lý do L05 cho trường được cảnh báo
                _them_ly_do(
                    ban_ghi,
                    da_co,
                    "L05",
                    truong_canh_bao,
                    f"Dòng '{truong_canh_bao}' đọc chưa chắc chắn",
                )
            # Cảnh báo không rõ trường (ví dụ dòng OCR lỗi) chỉ thêm một lý do chung
            elif muc not in (None, ""):
                # Không in nội dung OCR, chỉ dùng câu thông báo chung
                _them_ly_do(ban_ghi, da_co, "L05", None, THONG_BAO_OCR_CHUNG)

    # --- L04: cảnh báo chất lượng ảnh ---
    # Chuẩn hóa canh_bao_anh truyền vào; nếu None thì dùng danh sách trên bản ghi
    if canh_bao_anh is not None:
        # Nếu là một chuỗi đơn thì bọc thành list
        if isinstance(canh_bao_anh, str):
            # Bọc chuỗi thành list một phần tử
            ds_canh_bao_anh = [canh_bao_anh]
        # Nếu là list/tuple thì sao chép sang list
        elif isinstance(canh_bao_anh, (list, tuple)):
            # Đổi về list để duyệt thống nhất
            ds_canh_bao_anh = list(canh_bao_anh)
        # Kiểu khác coi như không có cảnh báo
        else:
            # Danh sách rỗng an toàn
            ds_canh_bao_anh = []
        # Cập nhật danh sách cảnh báo ảnh lên bản ghi (loại trùng, giữ thứ tự)
        ds_cap_nhat = []
        # Duyệt từng cảnh báo để lọc trùng
        for cb in ds_canh_bao_anh:
            # Chỉ thêm nếu chưa có trong danh sách cập nhật
            if cb not in ds_cap_nhat:
                # Giữ lại cảnh báo theo thứ tự xuất hiện
                ds_cap_nhat.append(cb)
        # Ghi danh sách đã lọc trùng vào trường canh_bao_anh của bản ghi
        ban_ghi.canh_bao_anh = ds_cap_nhat
        # Dùng chính danh sách đã cập nhật để sinh L04
        ds_canh_bao_anh_dung = ds_cap_nhat
    # Khi không truyền canh_bao_anh thì đọc từ trường có sẵn trên bản ghi
    else:
        # Lấy danh sách cảnh báo ảnh đã có trên bản ghi
        ds_hien_co = getattr(ban_ghi, "canh_bao_anh", None)
        # Chỉ dùng khi đó là list/tuple, ngược lại coi như rỗng
        if isinstance(ds_hien_co, (list, tuple)):
            # Sao chép để duyệt an toàn
            ds_canh_bao_anh_dung = list(ds_hien_co)
        # Không có danh sách hợp lệ
        else:
            # Danh sách rỗng
            ds_canh_bao_anh_dung = []
    # Xác định có được sinh L04 hay không theo nguồn và cờ bat_L04_cho_qr
    duoc_sinh_L04 = (
        # Nguồn OCR/AI luôn được xét cảnh báo ảnh
        nguon in ("ocr", "ai")
        # Với QR, chỉ xét khi cờ bat_L04_cho_qr đang bật
        or (nguon == "qr" and bool(_doc_cau_hinh(cau_hinh, "bat_L04_cho_qr")))
    )
    # Chỉ sinh L04 khi được phép và thực sự có cảnh báo ảnh
    if duoc_sinh_L04 and ds_canh_bao_anh_dung:
        # Duyệt từng mã cảnh báo ảnh (ví dụ "mo", "qua_toi")
        for ma_canh_bao in ds_canh_bao_anh_dung:
            # Đổi mã cảnh báo về chuỗi và bỏ khoảng trắng thừa
            ma_sach = str(ma_canh_bao).strip()
            # Bỏ qua phần tử rỗng
            if not ma_sach:
                # Sang phần tử kế tiếp
                continue
            # Lấy câu thông báo tiếng Việt tương ứng mã cảnh báo
            thong_bao = THONG_BAO_CANH_BAO_ANH.get(
                ma_sach, THONG_BAO_CANH_BAO_ANH_MAC_DINH
            )
            # Thêm lý do L04 chung cho cả bản ghi (truong=None)
            _them_ly_do(ban_ghi, da_co, "L04", None, thong_bao)

    # --- L09: QR và OCR khác nhau (chỉ sinh khi cờ bat_doi_chieu_qr_ocr bật) ---
    # Chỉ xét khi cấu hình bật đối chiếu QR/OCR
    if _doc_cau_hinh(cau_hinh, "bat_doi_chieu_qr_ocr"):
        # Lấy danh sách trường khác nhau trên bản ghi QR (nếu có)
        truong_khac = getattr(ban_ghi, "truong_khac_qr_ocr", None)
        # Chỉ duyệt khi đó là list/tuple
        if isinstance(truong_khac, (list, tuple)):
            # Mỗi trường khác nhau là một lý do L09
            for truong in truong_khac:
                # Chỉ nhận tên trường là chuỗi không rỗng
                if isinstance(truong, str) and truong.strip():
                    # Tên trường đã bỏ khoảng trắng thừa
                    ten_truong = truong.strip()
                    # Thêm lý do L09 cùng mẫu với G7.06 để loại trùng nếu đã có
                    _them_ly_do(
                        ban_ghi,
                        da_co,
                        "L09",
                        ten_truong,
                        f"QR và OCR khác nhau ở: {ten_truong}",
                    )

    # --- L12: dữ liệu nhập tay nhưng chưa được người dùng xác nhận ---
    # Chỉ sinh khi nhap_tay=True và da_xac_nhan=False
    if bool(getattr(ban_ghi, "nhap_tay", False)) and not bool(
        getattr(ban_ghi, "da_xac_nhan", False)
    ):
        # Thêm lý do L12 chung cho cả bản ghi
        _them_ly_do(ban_ghi, da_co, "L12", None, "Dữ liệu nhập tay, cần xác nhận")

    # Trả lại danh sách lý do hiện tại của bản ghi
    return ban_ghi.ly_do


# G7.08: phân loại bản ghi vào 3 nhóm và gán ban_ghi.trang_thai
def phan_loai(ban_ghi: Optional[BanGhi], cau_hinh: Optional[dict] = None) -> str:
    """Gán ban_ghi.trang_thai theo quy tắc mục 5 và trả về trạng thái đó."""
    # Không có bản ghi thì trả chua_ro an toàn
    if ban_ghi is None:
        # Không thể gán trạng thái, chỉ trả nhóm mặc định nghi ngờ
        return "chua_ro"
    # Đọc danh sách lý do hiện có, phòng khi ly_do không phải list
    ly_do = getattr(ban_ghi, "ly_do", None)
    # Nếu không phải list thì coi như rỗng
    if not isinstance(ly_do, list):
        # Dùng list rỗng để xét tiếp
        ly_do = []
    # Tập hợp các mã lý do hiện có (bỏ qua phần tử không phải dict)
    cac_ma = {ly_do_item.get("ma") for ly_do_item in ly_do if isinstance(ly_do_item, dict)}
    # Danh sách trường bắt buộc theo loại giấy tờ của bản ghi
    truong_bat_buoc = _lay_truong_bat_buoc(ban_ghi, cau_hinh)
    # Kiểm tra có trường bắt buộc nào bị thiếu (None/rỗng/toàn khoảng trắng) không
    thieu_truong_bat_buoc = any(
        # Trường thiếu giá trị thì trả True
        not _co_gia_tri(getattr(ban_ghi, truong, None))
        # Duyệt từng trường bắt buộc
        for truong in truong_bat_buoc
    )
    # Kiểm tra bản ghi có hoàn toàn không có dữ liệu ở 8 trường hay không
    khong_co_du_lieu = not any(
        # Có ít nhất một trường có giá trị thì không rơi vào trường hợp này
        _co_gia_tri(getattr(ban_ghi, truong, None))
        # Duyệt đủ 8 trường dữ liệu CCCD
        for truong in TRUONG_DU_LIEU
    )
    # Quy tắc 1: có lý do nặng, thiếu trường bắt buộc hoặc không có dữ liệu -> chua_ro
    if (cac_ma & MA_LY_DO_CHUA_RO) or thieu_truong_bat_buoc or khong_co_du_lieu:
        # Gán trạng thái chua_ro lên bản ghi
        ban_ghi.trang_thai = "chua_ro"
        # Trả về trạng thái vừa gán
        return ban_ghi.trang_thai
    # Quy tắc 2: còn bất kỳ lý do nào khác -> can_xem_lai
    if ly_do:
        # Gán trạng thái can_xem_lai lên bản ghi
        ban_ghi.trang_thai = "can_xem_lai"
        # Trả về trạng thái vừa gán
        return ban_ghi.trang_thai
    # Lấy nguồn dữ liệu của bản ghi
    nguon = getattr(ban_ghi, "nguon", None)
    # Quy tắc 3a: dữ liệu QR và không còn lý do nào -> chac_chan
    if nguon == "qr":
        # Gán trạng thái chac_chan lên bản ghi
        ban_ghi.trang_thai = "chac_chan"
        # Trả về trạng thái vừa gán
        return ban_ghi.trang_thai
    # Quy tắc 3b: người dùng đã xác nhận và không còn lý do nào -> chac_chan
    if bool(getattr(ban_ghi, "da_xac_nhan", False)):
        # Gán trạng thái chac_chan lên bản ghi
        ban_ghi.trang_thai = "chac_chan"
        # Trả về trạng thái vừa gán
        return ban_ghi.trang_thai
    # Quy tắc 3c: chỉ khi bật cờ bat_ocr_tu_chac_chan mới cho OCR/AI tự chac_chan
    if bool(_doc_cau_hinh(cau_hinh, "bat_ocr_tu_chac_chan")):
        # Lấy độ tin cậy chung của bản ghi
        do_tin_cay = getattr(ban_ghi, "do_tin_cay", None)
        # Lấy ngưỡng tin cậy OCR từ cấu hình
        nguong = float(_doc_cau_hinh(cau_hinh, "nguong_tin_cay_ocr"))
        # Chỉ xét nguồn ocr/ai có độ tin cậy hợp lệ và đạt ngưỡng
        if (
            # Nguồn phải là dữ liệu máy đọc
            nguon in ("ocr", "ai")
            # Độ tin cậy phải là số hữu hạn
            and _la_so_huu_han(do_tin_cay)
            # Và không thấp hơn ngưỡng cấu hình
            and float(do_tin_cay) >= nguong
        ):
            # Đủ bằng chứng theo cờ cho phép -> chac_chan
            ban_ghi.trang_thai = "chac_chan"
            # Trả về trạng thái vừa gán
            return ban_ghi.trang_thai
    # Quy tắc 4: còn lại (thiếu bằng chứng) mặc định nghi ngờ -> can_xem_lai
    ban_ghi.trang_thai = "can_xem_lai"
    # Trả về trạng thái vừa gán
    return ban_ghi.trang_thai


# G7.09: phát hiện các bản ghi trùng số CCCD hợp lệ trong cùng một lô
def phat_hien_trung(danh_sach_ban_ghi) -> list[BanGhi]:
    """Gắn lý do L10 cho mọi bản ghi trùng so_cccd; trả các bản ghi bị trùng."""
    # Danh sách đầu vào phải là list/tuple, ngược lại trả rỗng an toàn
    if not isinstance(danh_sach_ban_ghi, (list, tuple)):
        # Không có lô bản ghi để kiểm tra
        return []
    # Gom vị trí các bản ghi theo số CCCD hợp lệ: {so_cccd: [vị trí, ...]}
    cac_nhom: dict[str, list[int]] = {}
    # Duyệt từng bản ghi kèm vị trí trong danh sách gốc
    for vi_tri, ban_ghi in enumerate(danh_sach_ban_ghi):
        # Bỏ qua phần tử không phải BanGhi để không làm sập
        if not isinstance(ban_ghi, BanGhi):
            # Sang phần tử kế tiếp
            continue
        # Lấy số CCCD của bản ghi
        so_cccd = getattr(ban_ghi, "so_cccd", None)
        # Chỉ xét khi số CCCD là chuỗi
        if not isinstance(so_cccd, str):
            # Bỏ qua None/sai kiểu, để phần khác xử lý
            continue
        # Bỏ khoảng trắng thừa hai đầu trước khi kiểm tra
        so_sach = so_cccd.strip()
        # Bỏ qua số rỗng hoặc số không hợp lệ 12 chữ số (để L06 xử lý)
        if not so_sach or kiem_tra_so_cccd(so_sach) != []:
            # Không đưa vào nhóm trùng
            continue
        # Thêm vị trí bản ghi vào nhóm của số CCCD này
        cac_nhom.setdefault(so_sach, []).append(vi_tri)
    # Tập vị trí các bản ghi bị trùng (có từ 2 bản ghi cùng số trong nhóm)
    vi_tri_trung: set[int] = set()
    # Duyệt từng nhóm số CCCD
    for ds_vi_tri in cac_nhom.values():
        # Chỉ xét nhóm có từ 2 bản ghi trở lên
        if len(ds_vi_tri) >= 2:
            # Ghi nhận tất cả bản ghi trong nhóm là bị trùng
            vi_tri_trung.update(ds_vi_tri)
    # Danh sách bản ghi bị trùng theo đúng thứ tự đầu vào
    ket_qua: list[BanGhi] = []
    # Duyệt vị trí theo thứ tự tăng dần để kết quả ổn định
    for vi_tri in sorted(vi_tri_trung):
        # Lấy bản ghi hiện tại
        ban_ghi = danh_sach_ban_ghi[vi_tri]
        # Lấy nhóm vị trí của cùng số CCCD
        ds_vi_tri = cac_nhom[ban_ghi.so_cccd.strip()]
        # Phòng khi ly_do của bản ghi không phải list thì tạo lại list rỗng
        if not isinstance(getattr(ban_ghi, "ly_do", None), list):
            # Gán list rỗng để gắn lý do được
            ban_ghi.ly_do = []
        # Tập khóa lý do đã có để không thêm L10 trùng khi gọi lại
        da_co = {_khoa_ly_do(ly_do) for ly_do in ban_ghi.ly_do}
        # Duyệt từng bản ghi khác trong cùng nhóm
        for vi_tri_khac in ds_vi_tri:
            # Bỏ qua chính bản ghi hiện tại
            if vi_tri_khac == vi_tri:
                # Sang bản ghi khác
                continue
            # Lấy bản ghi trùng còn lại
            ban_ghi_khac = danh_sach_ban_ghi[vi_tri_khac]
            # Lấy tên file của bản ghi trùng còn lại để đưa vào thông báo
            ten_file_khac = getattr(ban_ghi_khac, "ten_file", None) or "?"
            # Thêm lý do L10 (hàm _them_ly_do tự chống trùng)
            _them_ly_do(
                ban_ghi,
                da_co,
                "L10",
                "so_cccd",
                f"Trùng số CCCD với ảnh {ten_file_khac}",
            )
        # Thêm bản ghi bị trùng vào danh sách kết quả
        ket_qua.append(ban_ghi)
    # Trả về danh sách bản ghi bị trùng theo thứ tự đầu vào
    return ket_qua


# Chạy thử tự kiểm tra khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Hàm tiện ích tạo BanGhi giả hợp lệ theo quy ước G7.05 (Nam 1990)
    def _ban_ghi_mau(**thay_doi) -> BanGhi:
        """Tạo BanGhi giả đầy đủ trường hợp lệ; thay_doi ghi đè trường cần thử."""
        # Bộ dữ liệu mẫu hợp lệ: CCCD 001090000001 khớp Nam sinh 15/03/1990
        du_lieu_mau = {
            "so_cccd": "001090000001",
            "ho_ten": "Nguyễn Văn An",
            "ngay_sinh": "15/03/1990",
            "gioi_tinh": "Nam",
            "que_quan": "Hà Nội",
            "noi_thuong_tru": "Số 1 đường Mẫu, Hà Nội",
            "ngay_cap": "01/01/2021",
            "ngay_het_han": None,
            "nguon": "qr",
        }
        # Ghi đè các trường cần thay đổi cho ca kiểm tra
        du_lieu_mau.update(thay_doi)
        # Trả bản ghi với tên file lấy theo số CCCD/thứ tự gọi sau
        return BanGhi(ten_file=du_lieu_mau.pop("ten_file", "mau.jpg"), **du_lieu_mau)

    # Đếm số ca thất bại để báo kết quả cuối cùng
    so_ca_loi = 0

    # Hàm in kết quả một ca và cộng dồn số lỗi nếu không đạt
    def _in_ket_qua(ten_ca: str, dat: bool, chi_tiet: str = "") -> None:
        """In [OK]/[FAIL] cho một ca kiểm tra."""
        # Khai báo dùng biến đếm lỗi ở khối __main__
        global so_ca_loi
        # In kết quả ca theo đúng mẫu chung của dự án
        print(f"[{'OK' if dat else 'FAIL'}] {ten_ca}")
        # Nếu không đạt thì tăng bộ đếm và in chi tiết
        if not dat:
            # Tăng số ca lỗi
            so_ca_loi += 1
            # In chi tiết nếu có để dễ sửa sai
            if chi_tiet:
                # In dòng chi tiết
                print(f"       chi tiết: {chi_tiet}")

    # ================= G7.07: thu_thap_ly_do =================

    # Ca G7.07-1: QR hợp lệ, không cảnh báo -> giữ ly_do rỗng
    bg_1 = _ban_ghi_mau(ly_do=[tao_ly_do("L04", None, "Lý do cũ")])
    # Gọi thu_thap_ly_do với cảnh báo rỗng
    kq_1 = thu_thap_ly_do(bg_1, [], [])
    # Đạt khi giữ nguyên lý do cũ, không thêm lý do mới
    _in_ket_qua(
        "G7.07 QR hợp lệ giữ nguyên lý do cũ, không thêm lý do",
        kq_1 == [tao_ly_do("L04", None, "Lý do cũ")],
        repr(kq_1),
    )

    # Ca G7.07-2: thiếu ho_ten -> L01, số CCCD sai 11 số -> L06, ngày sai -> L07
    bg_2 = _ban_ghi_mau(ho_ten=None, so_cccd="00109000001", ngay_sinh="31/02/2000")
    # Gọi thu thập lý do
    kq_2 = thu_thap_ly_do(bg_2, [], [])
    # Lấy tập mã lý do để kiểm tra
    ma_2 = {ly_do["ma"] for ly_do in kq_2}
    # Lấy nội dung L01 của ho_ten
    thong_bao_2 = {ly_do["ma"] + ":" + str(ly_do["truong"]): ly_do["thong_bao"] for ly_do in kq_2}
    # Đạt khi có đủ L01, L06, L07 đúng thông báo
    _in_ket_qua(
        "G7.07 gom L01 thiếu trường, L06 số CCCD sai, L07 ngày sinh sai",
        ma_2 == {"L01", "L06", "L07"}
        and thong_bao_2.get("L01:ho_ten") == "Thiếu ho_ten"
        and any(ly_do["ma"] == "L06" and "11 chữ số" in ly_do["thong_bao"] for ly_do in kq_2)
        and any(ly_do["ma"] == "L07" and "tồn tại" in ly_do["thong_bao"] for ly_do in kq_2),
        repr(kq_2),
    )

    # Ca G7.07-3: CCCD không khớp giới tính -> L08; họ tên có chữ số -> L11
    bg_3 = _ban_ghi_mau(gioi_tinh="Nữ", ho_ten="Nguyễn Văn A1")
    # Gọi thu thập lý do
    kq_3 = thu_thap_ly_do(bg_3, [], [])
    # Đạt khi có L08 (sai chữ số thứ 4) và L11 (họ tên có chữ số)
    _in_ket_qua(
        "G7.07 gom L08 CCCD không khớp giới tính và L11 họ tên có chữ số",
        any(ly_do["ma"] == "L08" and "chữ số thứ 4" in ly_do["thong_bao"] for ly_do in kq_3)
        and any(ly_do["ma"] == "L11" and "chữ số" in ly_do["thong_bao"] for ly_do in kq_3),
        repr(kq_3),
    )

    # Ca G7.07-4: ảnh mờ + tối -> 2 lý do L04 khác nhau; QR bật cờ mặc định vẫn báo
    bg_4 = _ban_ghi_mau()
    # Gọi thu thập lý do với 2 cảnh báo ảnh
    kq_4 = thu_thap_ly_do(bg_4, ["mo", "qua_toi"], [])
    # Lấy các lý do L04
    l04_4 = [ly_do["thong_bao"] for ly_do in kq_4 if ly_do["ma"] == "L04"]
    # Đạt khi có đúng 2 câu thông báo L04 và cập nhật canh_bao_anh
    _in_ket_qua(
        "G7.07 L04 ảnh mờ/tối tạo 2 lý do, cập nhật canh_bao_anh",
        l04_4 == ["Ảnh hơi mờ, nên kiểm tra kỹ", "Ảnh quá tối, nên kiểm tra kỹ"]
        and bg_4.canh_bao_anh == ["mo", "qua_toi"],
        repr((l04_4, bg_4.canh_bao_anh)),
    )

    # Ca G7.07-5: QR + bat_L04_cho_qr=False -> bỏ qua L04
    bg_5 = _ban_ghi_mau()
    # Truyền cấu hình tạm tắt L04 cho QR (không sửa config.py)
    kq_5 = thu_thap_ly_do(bg_5, ["mo"], [], {"bat_L04_cho_qr": False})
    # Đạt khi không có lý do L04
    _in_ket_qua(
        "G7.07 QR với bat_L04_cho_qr=False bỏ qua cảnh báo ảnh",
        kq_5 == [],
        repr(kq_5),
    )

    # Ca G7.07-6: OCR độ tin cậy thấp -> L05 cho từng trường bắt buộc
    bg_6 = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.75, do_tin_cay_truong=None)
    # Gọi thu thập lý do
    kq_6 = thu_thap_ly_do(bg_6, [], [])
    # Lấy các lý do L05
    l05_6 = [ly_do for ly_do in kq_6 if ly_do["ma"] == "L05"]
    # Đạt khi đủ 3 L05 cho so_cccd, ho_ten, ngay_sinh
    _in_ket_qua(
        "G7.07 OCR tin cậy 0.75 sinh L05 cho 3 trường bắt buộc",
        {ly_do["truong"] for ly_do in l05_6} == {"so_cccd", "ho_ten", "ngay_sinh"}
        and all(ly_do["thong_bao"].startswith("Dòng '") for ly_do in l05_6),
        repr(kq_6),
    )

    # Ca G7.07-7: ưu tiên do_tin_cay_truong: so_cccd 0.95 đạt, còn lại lấy chung 0.75
    bg_7 = _ban_ghi_mau(
        nguon="ocr",
        do_tin_cay=0.75,
        do_tin_cay_truong={"so_cccd": 0.95},
    )
    # Gọi thu thập lý do
    kq_7 = thu_thap_ly_do(bg_7, [], [])
    # Lấy tên trường bị L05
    truong_l05_7 = {ly_do["truong"] for ly_do in kq_7 if ly_do["ma"] == "L05"}
    # Đạt khi so_cccd không bị L05, chỉ còn ho_ten và ngay_sinh
    _in_ket_qua(
        "G7.07 ưu tiên do_tin_cay_truong, chỉ còn L05 ở ho_ten/ngay_sinh",
        truong_l05_7 == {"ho_ten", "ngay_sinh"},
        repr(kq_7),
    )

    # Ca G7.07-8: canh_bao_ocr là tên trường và dòng OCR lỗi chung
    bg_8 = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.95, do_tin_cay_truong=None)
    # Truyền cảnh báo OCR: 1 tên trường và 1 dict dòng lỗi
    kq_8 = thu_thap_ly_do(bg_8, [], ["que_quan", {"text": "abc", "do_tin_cay": 0.3}])
    # Lấy các lý do L05
    l05_8 = [(ly_do["truong"], ly_do["thong_bao"]) for ly_do in kq_8 if ly_do["ma"] == "L05"]
    # Đạt khi có L05 cho que_quan và 1 câu chung cho dòng OCR lỗi
    _in_ket_qua(
        "G7.07 canh_bao_ocr tạo L05 theo trường và câu chung cho dòng lỗi",
        ("que_quan", "Dòng 'que_quan' đọc chưa chắc chắn") in l05_8
        and (None, THONG_BAO_OCR_CHUNG) in l05_8,
        repr(l05_8),
    )

    # Ca G7.07-9: gọi lại lần 2 không nhân đôi lý do; tắt bat_L08 thì không có L08
    bg_9 = _ban_ghi_mau(
        gioi_tinh="Nữ",
        ho_ten="Nguyễn Văn A1",
        nguon="ocr",
        do_tin_cay=0.75,
        nhap_tay=True,
        da_xac_nhan=False,
    )
    # Gọi lần đầu với cấu hình tắt L08
    thu_thap_ly_do(bg_9, ["mo"], [], {"bat_L08": False})
    # Lưu số lý do sau lần đầu
    so_ly_do_9 = len(bg_9.ly_do)
    # Gọi lại lần hai với cùng dữ liệu
    kq_9 = thu_thap_ly_do(bg_9, ["mo"], [], {"bat_L08": False})
    # Đạt khi số lý do không đổi, không có L08, có L11, L05, L04, L12
    _in_ket_qua(
        "G7.07 gọi lại không nhân đôi lý do; tắt bat_L08 không sinh L08; có L12",
        len(kq_9) == so_ly_do_9
        and {ly_do["ma"] for ly_do in kq_9} == {"L11", "L05", "L04", "L12"},
        repr(kq_9),
    )

    # Ca G7.07-10: bat_doi_chieu_qr_ocr=True + truong_khac_qr_ocr -> L09, không trùng G7.06
    bg_10 = _ban_ghi_mau(
        truong_khac_qr_ocr=["ho_ten"],
        ly_do=[tao_ly_do("L09", "ho_ten", "QR và OCR khác nhau ở: ho_ten")],
    )
    # Gọi thu thập lý do với cờ QR/OCR bật
    kq_10 = thu_thap_ly_do(bg_10, [], [], {"bat_doi_chieu_qr_ocr": True})
    # Đếm lý do L09 của ho_ten
    so_l09_10 = sum(
        1 for ly_do in kq_10 if ly_do["ma"] == "L09" and ly_do["truong"] == "ho_ten"
    )
    # Đạt khi chỉ có đúng 1 L09 nhờ loại trùng
    _in_ket_qua(
        "G7.07 L09 từ truong_khac_qr_ocr không trùng với lý do G7.06 đã có",
        so_l09_10 == 1,
        repr(kq_10),
    )

    # Ca G7.07-11: lý do L02/L03/L13/L10 có sẵn phải được giữ nguyên
    ly_do_cu_11 = [
        tao_ly_do("L03", None, "File hỏng, sai định dạng hoặc quá 5 MB"),
        tao_ly_do("L10", "so_cccd", "Trùng số CCCD với ảnh khac.jpg"),
    ]
    bg_11 = _ban_ghi_mau(ly_do=list(ly_do_cu_11))
    # Gọi thu thập lý do hợp lệ (không thêm lý do mới)
    kq_11 = thu_thap_ly_do(bg_11, [], [])
    # Đạt khi giữ đủ và đúng thứ tự lý do cũ
    _in_ket_qua(
        "G7.07 giữ nguyên lý do cũ L03/L10 của bước khác",
        kq_11 == ly_do_cu_11,
        repr(kq_11),
    )

    # Ca G7.07-12: ngày sinh lỗi L07 (tương lai) thì không chạy L08 dù CCCD lệch
    bg_11b = _ban_ghi_mau(ngay_sinh="01/01/2090")
    # Gọi thu thập lý do với ngày sinh chắc chắn ở tương lai so với hôm nay
    kq_11b = thu_thap_ly_do(bg_11b, [], [])
    # Đạt khi chỉ có L07 (không sinh thêm L08 khi chưa qua L07)
    _in_ket_qua(
        "G7.07 ngày sinh lỗi L07 không sinh thêm L08",
        {ly_do["ma"] for ly_do in kq_11b} == {"L07"},
        repr(kq_11b),
    )

    # ================= G7.08: phan_loai =================

    # Ca G7.08-1: QR đủ dữ liệu, không lý do -> chac_chan
    bg_12 = _ban_ghi_mau()
    # Gọi phân loại
    tt_12 = phan_loai(bg_12)
    # Đạt khi trả và gán đúng chac_chan
    _in_ket_qua(
        "G7.08 QR hợp lệ không lý do -> chac_chan",
        tt_12 == "chac_chan" and bg_12.trang_thai == "chac_chan",
        repr(tt_12),
    )

    # Ca G7.08-2: QR thiếu ho_ten, chưa có L01 trong ly_do -> vẫn chua_ro
    bg_13 = _ban_ghi_mau(ho_ten=None)
    # Gọi phân loại trực tiếp không qua thu_thap_ly_do
    tt_13 = phan_loai(bg_13)
    # Đạt khi phát hiện thiếu trường bắt buộc
    _in_ket_qua(
        "G7.08 thiếu trường bắt buộc dù ly_do rỗng -> chua_ro",
        tt_13 == "chua_ro" and bg_13.trang_thai == "chua_ro",
        repr(tt_13),
    )

    # Ca G7.08-3: QR có L06 -> can_xem_lai
    bg_14 = _ban_ghi_mau(
        so_cccd="00109000001",
        ly_do=[tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số")],
    )
    # Gọi phân loại
    tt_14 = phan_loai(bg_14)
    # Đạt khi xếp can_xem_lai
    _in_ket_qua(
        "G7.08 QR có L06 -> can_xem_lai",
        tt_14 == "can_xem_lai" and bg_14.trang_thai == "can_xem_lai",
        repr(tt_14),
    )

    # Ca G7.08-4: QR thiếu ho_ten + L01 + L06 -> ưu tiên chua_ro
    bg_15 = _ban_ghi_mau(
        ho_ten=None,
        so_cccd="00109000001",
        ly_do=[
            tao_ly_do("L01", "ho_ten", "Thiếu ho_ten"),
            tao_ly_do("L06", "so_cccd", "Số CCCD chỉ có 11 chữ số"),
        ],
    )
    # Gọi phân loại
    tt_15 = phan_loai(bg_15)
    # Đạt khi L01 thắng L06
    _in_ket_qua(
        "G7.08 có L01 và L06 -> ưu tiên chua_ro",
        tt_15 == "chua_ro",
        repr(tt_15),
    )

    # Ca G7.08-5: QR có L03 (file hỏng) -> chua_ro
    bg_16 = _ban_ghi_mau(
        ly_do=[tao_ly_do("L03", None, "File hỏng, sai định dạng hoặc quá 5 MB")]
    )
    # Gọi phân loại
    tt_16 = phan_loai(bg_16)
    # Đạt khi L03 -> chua_ro
    _in_ket_qua(
        "G7.08 có L03 -> chua_ro",
        tt_16 == "chua_ro",
        repr(tt_16),
    )

    # Ca G7.08-6: OCR tin cậy 0.92, chưa xác nhận, mặc định -> can_xem_lai
    bg_17 = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.92)
    # Gọi phân loại theo cấu hình mặc định
    tt_17 = phan_loai(bg_17)
    # Đạt khi OCR không tự lên chac_chan
    _in_ket_qua(
        "G7.08 OCR tin cậy 0.92 chưa xác nhận, cờ tắt -> can_xem_lai",
        tt_17 == "can_xem_lai",
        repr(tt_17),
    )

    # Ca G7.08-7: OCR tin cậy 0.92, da_xac_nhan=True -> chac_chan
    bg_18 = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.92, da_xac_nhan=True)
    # Gọi phân loại
    tt_18 = phan_loai(bg_18)
    # Đạt khi người dùng đã xác nhận
    _in_ket_qua(
        "G7.08 OCR đã xác nhận -> chac_chan",
        tt_18 == "chac_chan",
        repr(tt_18),
    )

    # Ca G7.08-8: OCR tin cậy 0.75 có L05 -> can_xem_lai
    bg_19 = _ban_ghi_mau(
        nguon="ocr",
        do_tin_cay=0.75,
        ly_do=[tao_ly_do("L05", "so_cccd", "Dòng 'so_cccd' đọc chưa chắc chắn")],
    )
    # Gọi phân loại
    tt_19 = phan_loai(bg_19)
    # Đạt khi còn lý do L05
    _in_ket_qua(
        "G7.08 OCR có L05 -> can_xem_lai",
        tt_19 == "can_xem_lai",
        repr(tt_19),
    )

    # Ca G7.08-9: OCR tin cậy 0.92, bat_ocr_tu_chac_chan=True -> chac_chan
    bg_20 = _ban_ghi_mau(nguon="ocr", do_tin_cay=0.92)
    # Gọi phân loại với cấu hình tạm bật cờ
    tt_20 = phan_loai(bg_20, {"bat_ocr_tu_chac_chan": True})
    # Đạt khi cờ cho phép tự lên chac_chan
    _in_ket_qua(
        "G7.08 OCR tin cậy 0.92 với bat_ocr_tu_chac_chan=True -> chac_chan",
        tt_20 == "chac_chan",
        repr(tt_20),
    )

    # Ca G7.08-10: bản ghi rỗng hoàn toàn -> chua_ro
    bg_21 = BanGhi(ten_file="rong.jpg")
    # Gọi phân loại
    tt_21 = phan_loai(bg_21)
    # Đạt khi không có dữ liệu -> chua_ro
    _in_ket_qua(
        "G7.08 bản ghi không có dữ liệu nào -> chua_ro",
        tt_21 == "chua_ro",
        repr(tt_21),
    )

    # Ca G7.08-11: nguồn tay đã xác nhận, không lý do -> chac_chan
    bg_22 = _ban_ghi_mau(nguon="tay", nhap_tay=True, da_xac_nhan=True)
    # Gọi phân loại
    tt_22 = phan_loai(bg_22)
    # Đạt khi đã xác nhận
    _in_ket_qua(
        "G7.08 dữ liệu nhập tay đã xác nhận -> chac_chan",
        tt_22 == "chac_chan",
        repr(tt_22),
    )

    # Ca G7.08-12: nguồn tay chưa xác nhận, có L12 -> can_xem_lai
    bg_23 = _ban_ghi_mau(
        nguon="tay",
        nhap_tay=True,
        da_xac_nhan=False,
        ly_do=[tao_ly_do("L12", None, "Dữ liệu nhập tay, cần xác nhận")],
    )
    # Gọi phân loại
    tt_23 = phan_loai(bg_23)
    # Đạt khi L12 -> can_xem_lai
    _in_ket_qua(
        "G7.08 dữ liệu nhập tay chưa xác nhận có L12 -> can_xem_lai",
        tt_23 == "can_xem_lai",
        repr(tt_23),
    )

    # ================= G7.09: phat_hien_trung =================

    # Ca G7.09-1: hai bản ghi hợp lệ cùng số CCCD -> cả hai nhận L10 của nhau
    bg_24 = _ban_ghi_mau(ten_file="anh_1.jpg")
    # Bản ghi thứ hai cùng số CCCD nhưng khác tên file
    bg_25 = _ban_ghi_mau(ten_file="anh_2.jpg")
    # Gọi phát hiện trùng trên lô 2 bản ghi
    trung_1 = phat_hien_trung([bg_24, bg_25])
    # Lấy danh sách thông báo L10 của từng bản ghi
    tb_24 = [ly_do["thong_bao"] for ly_do in bg_24.ly_do]
    # Lấy danh sách thông báo L10 của bản ghi thứ hai
    tb_25 = [ly_do["thong_bao"] for ly_do in bg_25.ly_do]
    # Đạt khi trả đủ 2 bản ghi và mỗi bên có lý do với tên file của bên kia
    _in_ket_qua(
        "G7.09 hai bản ghi trùng CCCD nhận L10 với tên file của nhau",
        trung_1 == [bg_24, bg_25]
        and tb_24 == ["Trùng số CCCD với ảnh anh_2.jpg"]
        and tb_25 == ["Trùng số CCCD với ảnh anh_1.jpg"]
        and all(ly_do["ma"] == "L10" and ly_do["truong"] == "so_cccd" for ly_do in bg_24.ly_do),
        repr((trung_1, tb_24, tb_25)),
    )

    # Ca G7.09-2: ba bản ghi trùng -> mỗi bản ghi nhận 2 lý do của 2 ảnh còn lại
    bg_26 = _ban_ghi_mau(ten_file="a.jpg")
    # Bản ghi thứ hai cùng số
    bg_27 = _ban_ghi_mau(ten_file="b.jpg")
    # Bản ghi thứ ba cùng số
    bg_28 = _ban_ghi_mau(ten_file="c.jpg")
    # Gọi phát hiện trùng trên lô 3 bản ghi
    trung_2 = phat_hien_trung([bg_26, bg_27, bg_28])
    # Lấy thông báo L10 của bản ghi giữa
    tb_27 = [ly_do["thong_bao"] for ly_do in bg_27.ly_do]
    # Đạt khi có đủ 3 bản ghi và bản giữa nhận 2 thông báo đúng thứ tự
    _in_ket_qua(
        "G7.09 ba bản ghi trùng -> mỗi bản ghi nhận 2 lý do",
        trung_2 == [bg_26, bg_27, bg_28]
        and tb_27 == ["Trùng số CCCD với ảnh a.jpg", "Trùng số CCCD với ảnh c.jpg"]
        and all(len(ban_ghi.ly_do) == 2 for ban_ghi in (bg_26, bg_27, bg_28)),
        repr(tb_27),
    )

    # Ca G7.09-3: hai số CCCD khác nhau -> không có lý do L10
    bg_29 = _ban_ghi_mau(ten_file="x.jpg", so_cccd="001090000001")
    # Bản ghi thứ hai khác số CCCD hợp lệ
    bg_30 = _ban_ghi_mau(ten_file="y.jpg", so_cccd="001088245328")
    # Gọi phát hiện trùng
    trung_3 = phat_hien_trung([bg_29, bg_30])
    # Đạt khi trả rỗng và không thêm lý do
    _in_ket_qua(
        "G7.09 hai số CCCD khác nhau -> không gắn L10",
        trung_3 == [] and bg_29.ly_do == [] and bg_30.ly_do == [],
        repr((trung_3, bg_29.ly_do, bg_30.ly_do)),
    )

    # Ca G7.09-4: hai bản ghi cùng số CCCD sai 11 chữ số -> bỏ qua, không gắn L10
    bg_31 = _ban_ghi_mau(ten_file="sai_1.jpg", so_cccd="00109000001")
    # Bản ghi thứ hai cùng số sai
    bg_32 = _ban_ghi_mau(ten_file="sai_2.jpg", so_cccd="00109000001")
    # Gọi phát hiện trùng
    trung_4 = phat_hien_trung([bg_31, bg_32])
    # Đạt khi bỏ qua số không hợp lệ
    _in_ket_qua(
        "G7.09 số CCCD không hợp lệ không bị tính trùng",
        trung_4 == [] and bg_31.ly_do == [] and bg_32.ly_do == [],
        repr((trung_4, bg_31.ly_do, bg_32.ly_do)),
    )

    # Ca G7.09-5: gọi lại lần 2 không nhân đôi lý do L10
    bg_33 = _ban_ghi_mau(ten_file="lap_1.jpg")
    # Bản ghi thứ hai cùng số
    bg_34 = _ban_ghi_mau(ten_file="lap_2.jpg")
    # Gọi lần đầu
    phat_hien_trung([bg_33, bg_34])
    # Gọi lại lần hai trên cùng lô
    trung_5 = phat_hien_trung([bg_33, bg_34])
    # Đạt khi mỗi bản ghi vẫn chỉ có 1 lý do L10
    _in_ket_qua(
        "G7.09 gọi lại không nhân đôi lý do L10",
        trung_5 == [bg_33, bg_34]
        and len(bg_33.ly_do) == 1
        and len(bg_34.ly_do) == 1,
        repr((len(bg_33.ly_do), len(bg_34.ly_do), bg_33.ly_do)),
    )

    # Ca G7.09-6: danh sách có None xen kẽ hoặc đầu vào None -> không làm sập
    bg_35 = _ban_ghi_mau(ten_file="don_1.jpg")
    # Bản ghi thứ hai cùng số, có None ở giữa danh sách
    bg_36 = _ban_ghi_mau(ten_file="don_2.jpg")
    # Gọi với None xen kẽ và kiểm tra đầu vào None riêng
    trung_6 = phat_hien_trung([bg_35, None, bg_36])
    # Gọi với đầu vào None
    trung_6_none = phat_hien_trung(None)
    # Đạt khi bỏ qua None và vẫn phát hiện 2 bản ghi trùng
    _in_ket_qua(
        "G7.09 bỏ qua phần tử None và đầu vào None không làm sập",
        trung_6 == [bg_35, bg_36] and trung_6_none == [],
        repr((trung_6, trung_6_none)),
    )

    # In kết luận cuối cùng và thoát mã 1 nếu có ca lỗi
    if so_ca_loi == 0:
        # Tất cả ca đều đạt
        print("Tất cả kiểm tra G7.07–G7.09: OK")
    else:
        # Báo số ca lỗi để dễ chẩn đoán
        print(f"Có {so_ca_loi} ca kiểm tra thất bại!")
        # Thoát với mã lỗi để CI/người dùng phát hiện
        sys.exit(1)
