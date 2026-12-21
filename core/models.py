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


@dataclass
class BanGhi:
    """Một bản ghi ứng với một ảnh CCCD cần xử lý.

    Chỉ bắt buộc truyền ten_file; các trường khác có giá trị mặc định an toàn
    (trống = None, trạng thái mặc định là "chua_ro" - mặc định nghi ngờ).
    """

    # Tên file ảnh gốc (bắt buộc)
    ten_file: str

    # Các trường dữ liệu in trên thẻ CCCD; chưa đọc được thì để None
    so_cccd: Optional[str] = None        # Chuỗi 12 chữ số, không dùng số nguyên
    ho_ten: Optional[str] = None
    ngay_sinh: Optional[str] = None      # Định dạng dd/mm/yyyy
    gioi_tinh: Optional[str] = None      # "Nam" hoặc "Nữ"
    que_quan: Optional[str] = None
    noi_thuong_tru: Optional[str] = None
    ngay_cap: Optional[str] = None       # Định dạng dd/mm/yyyy
    ngay_het_han: Optional[str] = None   # Định dạng dd/mm/yyyy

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
            "so_cccd": self.so_cccd,
            "ho_ten": self.ho_ten,
            "ngay_sinh": self.ngay_sinh,
            "gioi_tinh": self.gioi_tinh,
            "que_quan": self.que_quan,
            "noi_thuong_tru": self.noi_thuong_tru,
            "ngay_cap": self.ngay_cap,
            "ngay_het_han": self.ngay_het_han,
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
