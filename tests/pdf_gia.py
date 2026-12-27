# -*- coding: utf-8 -*-
"""Tiện ích tạo PDF giả trong bộ nhớ/thư mục tạm cho kiểm thử G13.01.

Chỉ dùng dữ liệu giả, offline:
- PDF nhiều trang tạo bằng Pillow (đã ghim trong requirements.txt).
- PDF trang khai báo kích thước cực lớn và PDF có mật khẩu tạo bằng cấu trúc
  PDF tối giản + RC4 thuần Python (không thêm thư viện).
"""

import hashlib
import struct
from pathlib import Path

from PIL import Image

# Chuỗi đệm chuẩn 32 byte của PDF cho thuật toán mã hóa RC4-40 (Algorithm 2)
CHUOI_DEM_PDF = bytes(
    [
        0x28, 0xBF, 0x4E, 0x5E, 0x4E, 0x75, 0x8A, 0x41,
        0x64, 0x00, 0x4E, 0x56, 0xFF, 0xFA, 0x01, 0x08,
        0x2E, 0x2E, 0x00, 0xB6, 0xD0, 0x68, 0x3E, 0x80,
        0x2F, 0x0C, 0xA9, 0xFE, 0x64, 0x53, 0x69, 0x7A,
    ]
)


# Tạo PDF nhiều trang từ danh sách ảnh Pillow RGB, trả đường dẫn Path
def tao_pdf_tu_anh(duong_dan, cac_anh):
    """Lưu các ảnh Pillow thành một file PDF nhiều trang."""
    # Đổi đường dẫn sang Path và tạo thư mục cha nếu cần
    duong_dan = Path(duong_dan)
    # Danh sách ảnh phải có ít nhất một ảnh
    if not cac_anh:
        # Không có ảnh thì không tạo được PDF
        raise ValueError("can_it_nhat_mot_anh")
    # Ảnh đầu tiên là trang 1
    anh_dau = cac_anh[0].convert("RGB")
    # Phần còn lại là các trang sau
    anh_sau = [anh.convert("RGB") for anh in cac_anh[1:]]
    # Lưu PDF; có trang sau thì dùng save_all + append_images
    if anh_sau:
        # Lưu nhiều trang
        anh_dau.save(duong_dan, "PDF", save_all=True, append_images=anh_sau)
    else:
        # Lưu một trang
        anh_dau.save(duong_dan, "PDF")
    # Trả đường dẫn để test dùng tiếp
    return duong_dan


# Tạo PDF gồm nhiều trang trắng kích thước nhỏ, trả đường dẫn Path
def tao_pdf_nhieu_trang(duong_dan, so_trang, kich_thuoc=(100, 60), mau=(255, 255, 255)):
    """Tạo PDF gồm `so_trang` trang cùng kích thước/màu (dữ liệu giả)."""
    # Sinh danh sách ảnh độc lập cho từng trang
    cac_anh = [
        Image.new("RGB", kich_thuoc, mau)
        for _ in range(int(so_trang))
    ]
    # Lưu thành PDF nhiều trang
    return tao_pdf_tu_anh(duong_dan, cac_anh)


# Tạo PDF một trang khai báo MediaBox cực lớn (point) bằng cấu trúc tối giản
def tao_pdf_trang_khai_bao_lon(duong_dan, rong_point=20000, cao_point=10000):
    """Tạo PDF một trang có MediaBox rất lớn để kiểm tra giới hạn render."""
    # Nội dung PDF tối giản: catalog -> pages -> page -> content rỗng
    noi_dung = (
        "%PDF-1.4\n"
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        f"3 0 obj << /Type /Page /Parent 2 0 R "
        f"/MediaBox [0 0 {int(rong_point)} {int(cao_point)}] "
        "/Contents 4 0 R >> endobj\n"
        "4 0 obj << /Length 0 >> stream\n"
        "endstream endobj\n"
        "trailer << /Root 1 0 R >>\n"
        "%%EOF\n"
    )
    # Ghi PDF giả ra đĩa
    duong_dan = Path(duong_dan)
    # Mã hóa ASCII để PDF tối giản hợp lệ
    duong_dan.write_bytes(noi_dung.encode("ascii"))
    # Trả đường dẫn để test dùng tiếp
    return duong_dan


# Mã hóa RC4 thuần Python (không thêm thư viện) cho PDF mật khẩu giả
def _rc4(khoa, du_lieu):
    """Mã hóa/giải mã RC4 bằng Python thuần."""
    # Khởi tạo bảng hoán vị S
    bang_s = list(range(256))
    # Bước trộn bảng theo khóa
    j = 0
    for i in range(256):
        # Cập nhật chỉ số j theo khóa
        j = (j + bang_s[i] + khoa[i % len(khoa)]) & 0xFF
        # Hoán đổi S[i], S[j]
        bang_s[i], bang_s[j] = bang_s[j], bang_s[i]
    # Sinh luồng khóa và XOR với dữ liệu
    ket_qua = bytearray()
    # Hai chỉ số i, j cho luồng khóa
    i = 0
    j = 0
    for ma_byte in du_lieu:
        # Tiến chỉ số i
        i = (i + 1) & 0xFF
        # Tiến chỉ số j
        j = (j + bang_s[i]) & 0xFF
        # Hoán đổi S[i], S[j]
        bang_s[i], bang_s[j] = bang_s[j], bang_s[i]
        # Byte khóa tại vị trí S[i] + S[j]
        khoa_byte = bang_s[(bang_s[i] + bang_s[j]) & 0xFF]
        # XOR tạo byte kết quả
        ket_qua.append(ma_byte ^ khoa_byte)
    # Trả dữ liệu đã mã hóa/giải mã
    return bytes(ket_qua)


# Đệm/ cắt mật khẩu về đúng 32 byte theo chuẩn PDF
def _dem_mat_khau(mat_khau):
    """Đệm mật khẩu bằng chuỗi chuẩn PDF cho đủ 32 byte."""
    # Đổi mật khẩu sang bytes nếu cần
    du_lieu = mat_khau.encode("latin-1") if isinstance(mat_khau, str) else bytes(mat_khau)
    # Cắt còn tối đa 32 byte rồi bù chuỗi đệm
    return (du_lieu + CHUOI_DEM_PDF)[:32]


# Tạo PDF một trang rỗng nhưng được mã hóa bằng mật khẩu (chuẩn RC4-40, R=2)
def tao_pdf_mat_khau(duong_dan, mat_khau="matkhau", mat_khau_chu="owner"):
    """Tạo PDF có mật khẩu người dùng; mở không mật khẩu sẽ bị từ chối."""
    # Giá trị quyền P mặc định (-4: cho phép hầu hết thao tác)
    quyen_p = -4
    # Mã ID file giả cố định
    ma_file = hashlib.md5(b"id-pdf-gia-g13-01").digest()
    # Giá trị O = RC4(khóa chủ, mật khẩu người dùng đã đệm)
    khoa_chu = hashlib.md5(_dem_mat_khau(mat_khau_chu)).digest()[:5]
    # 32 byte O
    gia_tri_o = _rc4(khoa_chu, _dem_mat_khau(mat_khau))
    # Khóa mã hóa file = MD5(mật khẩu đệm + O + P + ID)[:5]
    khoa_file = hashlib.md5(
        _dem_mat_khau(mat_khau) + gia_tri_o + struct.pack("<i", quyen_p) + ma_file
    ).digest()[:5]
    # Giá trị U = RC4(khóa file, chuỗi đệm chuẩn)
    gia_tri_u = _rc4(khoa_file, CHUOI_DEM_PDF)

    # Khóa riêng cho từng object = MD5(khóa file + số object + thế hệ)[:10]
    def _khoa_object(so_object, the_he=0):
        """Sinh khóa RC4 cho một object PDF theo chuẩn R=2."""
        # Ghép khóa file với số object (3 byte) và thế hệ (2 byte)
        du_lieu_khoa = (
            khoa_file
            + struct.pack("<I", so_object)[:3]
            + struct.pack("<H", the_he)
        )
        # Lấy 10 byte đầu của MD5 làm khóa object
        return hashlib.md5(du_lieu_khoa).digest()[:10]

    # Nội dung trang rỗng (mã hóa dù rỗng vẫn giữ cấu trúc stream)
    noi_dung_trang = _rc4(_khoa_object(4), b"")
    # Các object PDF theo thứ tự
    cac_object = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] /Contents 4 0 R >>",
        (
            b"<< /Length "
            + str(len(noi_dung_trang)).encode("ascii")
            + b" >>\nstream\n"
            + noi_dung_trang
            + b"\nendstream"
        ),
        (
            b"<< /Filter /Standard /V 1 /R 2 /O <"
            + gia_tri_o.hex().encode("ascii")
            + b"> /U <"
            + gia_tri_u.hex().encode("ascii")
            + b"> /P "
            + str(quyen_p).encode("ascii")
            + b" >>"
        ),
    ]
    # Dựng file PDF kèm bảng xref
    ket_qua = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    # Lưu vị trí bắt đầu từng object để ghi xref
    cac_vi_tri = []
    # Ghi lần lượt từng object
    for so_object, than in enumerate(cac_object, start=1):
        # Ghi nhận vị trí byte hiện tại
        cac_vi_tri.append(len(ket_qua))
        # Ghi đầu và thân object
        ket_qua += f"{so_object} 0 obj\n".encode("ascii") + than + b"\nendobj\n"
    # Vị trí bảng xref
    vi_tri_xref = len(ket_qua)
    # Ghi bảng xref
    ket_qua += f"xref\n0 {len(cac_object) + 1}\n".encode("ascii")
    # Mục 0 là mục rỗng bắt buộc
    ket_qua += b"0000000000 65535 f \n"
    # Ghi từng mục object
    for vi_tri in cac_vi_tri:
        # Định dạng 10 chữ số theo chuẩn xref
        ket_qua += f"{vi_tri:010d} 00000 n \n".encode("ascii")
    # Ghi trailer có /Encrypt và /ID
    ket_qua += (
        b"trailer\n<< /Size "
        + str(len(cac_object) + 1).encode("ascii")
        + b" /Root 1 0 R /Encrypt 5 0 R /ID [<"
        + ma_file.hex().encode("ascii")
        + b"> <"
        + ma_file.hex().encode("ascii")
        + b">] >>\nstartxref\n"
        + str(vi_tri_xref).encode("ascii")
        + b"\n%%EOF\n"
    )
    # Ghi file PDF mật khẩu ra đĩa
    duong_dan = Path(duong_dan)
    # Ghi bytes hoàn chỉnh
    duong_dan.write_bytes(bytes(ket_qua))
    # Trả đường dẫn để test dùng tiếp
    return duong_dan
