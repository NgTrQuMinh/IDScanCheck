# -*- coding: utf-8 -*-
"""Mô hình dữ liệu cho một bản ghi CCCD sau khi xử lý (G2.02).

Gồm:
- LyDo: một lý do nghi ngờ (dictionary 3 khóa: ma, truong, thong_bao).
- BanGhi: dataclass chứa toàn bộ trường dữ liệu + trạng thái + danh sách lý do,
  có hàm to_dict() để đổi sang dictionary (dùng khi xuất file / hiển thị).

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 core\\models.py
"""

from dataclasses import dataclass, field
from typing import Optional, TypedDict


# Cấu trúc một lý do nghi ngờ (theo docs/CLASSIFICATION_RULES.md mục 2.2)
class LyDo(TypedDict):
    # Mã lý do chuẩn: "L01" ... "L13"
    ma: str
    # Tên trường liên quan (ví dụ "so_cccd"); None nếu lý do chung của cả bản ghi
    truong: Optional[str]
    # Câu tiếng Việt ngắn hiển thị cho người dùng
    thong_bao: str


# Hàm tiện ích tạo nhanh một LyDo đúng 3 khóa
def tao_ly_do(ma: str, truong: Optional[str], thong_bao: str) -> LyDo:
    """Trả về một dictionary lý do chuẩn để đưa vào BanGhi.ly_do."""
    # Luôn tạo mới dictionary để tránh dùng chung tham chiếu giữa các bản ghi
    return {"ma": ma, "truong": truong, "thong_bao": thong_bao}


# Các giá trị hợp lệ của một số trường (dùng để kiểm tra / gợi ý)
NGUON_HOP_LE = ("qr", "ocr", "ai", "tay")
TRANG_THAI_HOP_LE = ("chac_chan", "can_xem_lai", "chua_ro")

# G13: loại giấy tờ được hỗ trợ (mặc định CCCD để tương thích dữ liệu cũ)
LOAI_GIAY_TO_MAC_DINH = "cccd"
LOAI_GIAY_TO_HOP_LE = ("cccd", "ho_chieu", "gplx")

# Nhãn tiếng Việt của loại giấy tờ để hiển thị trên giao diện/Excel/CSV
NHAN_LOAI_GIAY_TO = {
    "cccd": "CCCD",
    "ho_chieu": "Hộ chiếu",
    "gplx": "Giấy phép lái xe",
}


# Chuẩn hóa loại giấy tờ về mã chuẩn; thiếu/lạ thì quay về CCCD
def chuan_hoa_loai_giay_to(gia_tri) -> str:
    """Trả mã loại giấy tờ hợp lệ ('cccd', 'ho_chieu', 'gplx'); lạ thì 'cccd'."""
    # None hoặc giá trị không phải chuỗi coi như chưa khai báo
    if not isinstance(gia_tri, str):
        # Dùng mặc định CCCD để tương thích dữ liệu cũ
        return LOAI_GIAY_TO_MAC_DINH
    # Bỏ khoảng trắng và đổi chữ thường để so khớp
    khoa = gia_tri.strip().lower()
    # Chấp nhận cả mã chuẩn lẫn nhãn tiếng Việt người dùng có thể nhập
    bang_nhan = {
        "cccd": "cccd",
        "can cuoc cong dan": "cccd",
        "can cuoc": "cccd",
        "ho chieu": "ho_chieu",
        "ho_chieu": "ho_chieu",
        "passport": "ho_chieu",
        "gplx": "gplx",
        "giay phep lai xe": "gplx",
        "giay_phep_lai_xe": "gplx",
        "bang lai": "gplx",
        "license": "gplx",
    }
    # Chuẩn hóa bỏ dấu để nhận cả cách viết không dấu
    khong_dau = []
    # Duyệt từng ký tự để bỏ dấu tiếng Việt đơn giản
    import unicodedata

    # Chuẩn hóa NFC trước khi tách dấu
    for ky_tu in unicodedata.normalize("NFC", khoa):
        # Đ/đ không tách dấu bằng NFD được nên đổi sang d
        if ky_tu in ("đ", "Đ"):
            # Thêm d thường
            khong_dau.append("d")
            # Sang ký tự kế tiếp
            continue
        # Tách dấu và lấy ký tự gốc
        tach = unicodedata.normalize("NFD", ky_tu)
        # Ký tự gốc là phần tử đầu
        khong_dau.append(tach[0] if tach else ky_tu)
    # Ghép lại thành chuỗi không dấu, chữ thường, gộp khoảng trắng
    khoa_khong_dau = " ".join("".join(khong_dau).split())
    # Tra bảng nhãn; không nhận ra thì về CCCD
    return bang_nhan.get(khoa_khong_dau, LOAI_GIAY_TO_MAC_DINH)


@dataclass
class BanGhi:
    """Một bản ghi ứng với một ảnh CCCD cần xử lý.

    Chỉ bắt buộc truyền ten_file; các trường khác có giá trị mặc định an toàn
    (trống = None, trạng thái mặc định là "chua_ro" - mặc định nghi ngờ).
    """

    # Tên file ảnh gốc (bắt buộc)
    ten_file: str

    # G13: loại giấy tờ của ảnh (mặc định CCCD để tương thích dữ liệu cũ)
    loai_giay_to: str = LOAI_GIAY_TO_MAC_DINH

    # Các trường dữ liệu in trên thẻ CCCD; chưa đọc được thì để None
    so_cccd: Optional[str] = None        # Chuỗi 12 chữ số, không dùng số nguyên
    ho_ten: Optional[str] = None
    ngay_sinh: Optional[str] = None      # Định dạng dd/mm/yyyy
    gioi_tinh: Optional[str] = None      # "Nam" hoặc "Nữ"
    que_quan: Optional[str] = None
    noi_thuong_tru: Optional[str] = None
    ngay_cap: Optional[str] = None       # Định dạng dd/mm/yyyy
    ngay_het_han: Optional[str] = None   # Định dạng dd/mm/yyyy

    # G13.03: trường riêng của hộ chiếu đọc từ MRZ (dùng chung ho_ten/ngay_sinh/...)
    so_ho_chieu: Optional[str] = None
    quoc_tich: Optional[str] = None
    nuoc_cap: Optional[str] = None
    so_ca_nhan: Optional[str] = None

    # G13.04: trường riêng của giấy phép lái xe (dùng chung ho_ten/ngay_sinh/...)
    so_giay_phep: Optional[str] = None
    hang: Optional[str] = None

    # Nguồn dữ liệu chính: "qr", "ocr", "ai" hoặc "tay" (người dùng nhập tay)
    nguon: str = "ocr"

    # Độ tin cậy chung 0..1 (chỉ có khi nguồn là "ocr" hoặc "ai")
    do_tin_cay: Optional[float] = None

    # Độ tin cậy theo từng trường, ví dụ {"so_cccd": 0.91}; None khi không có
    do_tin_cay_truong: Optional[dict[str, float]] = None

    # Các trường QR và OCR khác nhau sau chuẩn hóa (dùng cho L09)
    truong_khac_qr_ocr: list[str] = field(default_factory=list)

    # Cảnh báo chất lượng ảnh: "mo", "qua_toi", "qua_sang", "qua_nho"
    canh_bao_anh: list[str] = field(default_factory=list)

    # True nếu có trường do người dùng nhập tay
    nhap_tay: bool = False

    # True sau khi người dùng bấm "Xác nhận đúng"
    da_xac_nhan: bool = False

    # Nhóm kết quả: "chac_chan", "can_xem_lai", "chua_ro" (mặc định nghi ngờ)
    trang_thai: str = "chua_ro"

    # Danh sách lý do nghi ngờ (mỗi phần tử là một LyDo)
    ly_do: list[LyDo] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Đổi bản ghi sang dictionary để in, xuất Excel/CSV hoặc xem trước."""
        # Trả về đầy đủ các trường; sao chép list/dict để tránh sửa nhầm bản gốc
        return {
            "ten_file": self.ten_file,
            "loai_giay_to": self.loai_giay_to,
            "so_cccd": self.so_cccd,
            "ho_ten": self.ho_ten,
            "ngay_sinh": self.ngay_sinh,
            "gioi_tinh": self.gioi_tinh,
            "que_quan": self.que_quan,
            "noi_thuong_tru": self.noi_thuong_tru,
            "ngay_cap": self.ngay_cap,
            "ngay_het_han": self.ngay_het_han,
            "so_ho_chieu": self.so_ho_chieu,
            "quoc_tich": self.quoc_tich,
            "nuoc_cap": self.nuoc_cap,
            "so_ca_nhan": self.so_ca_nhan,
            "so_giay_phep": self.so_giay_phep,
            "hang": self.hang,
            "nguon": self.nguon,
            "do_tin_cay": self.do_tin_cay,
            "do_tin_cay_truong": dict(self.do_tin_cay_truong) if self.do_tin_cay_truong else None,
            "truong_khac_qr_ocr": list(self.truong_khac_qr_ocr),
            "canh_bao_anh": list(self.canh_bao_anh),
            "nhap_tay": self.nhap_tay,
            "da_xac_nhan": self.da_xac_nhan,
            "trang_thai": self.trang_thai,
            "ly_do": [dict(ly_do) for ly_do in self.ly_do],
        }


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    import json

    # Tạo một bản ghi giả để xem cấu trúc
    ban_ghi_mau = BanGhi(
        ten_file="co_qr_01.jpg",
        so_cccd="001090000001",
        ho_ten="Nguyễn Văn An",
        ngay_sinh="15/03/1990",
        gioi_tinh="Nam",
        que_quan="Hà Nội",
        noi_thuong_tru="Số 1 đường Mẫu, Hà Nội",
        ngay_cap="01/01/2021",
        nguon="qr",
        trang_thai="chac_chan",
    )

    # In bản ghi dưới dạng JSON tiếng Việt cho dễ đọc
    print("Ví dụ BanGhi.to_dict():")
    print(json.dumps(ban_ghi_mau.to_dict(), ensure_ascii=False, indent=2))
