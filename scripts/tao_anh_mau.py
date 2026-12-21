# -*- coding: utf-8 -*-
"""Sinh bộ ảnh CCCD giả + file nhãn labels.csv cho giai đoạn G1.

- Toàn bộ dữ liệu (số CCCD, họ tên, ngày tháng, địa chỉ) là DỮ LIỆU GIẢ,
  không lấy từ giấy tờ thật và không có giá trị sử dụng.
- Sinh 30 ảnh mẫu (7 nhóm × 4 ảnh + nhóm quá tối 2 ảnh) kèm labels.csv,
  và 3 file lỗi mẫu trong data/samples/loi/ (ảnh nhỏ, file hỏng, sai định dạng).
- Dùng hạt giống ngẫu nhiên cố định nên chạy lại cho cùng kết quả.
- Cách dùng:
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\tao_anh_mau.py
"""

import csv
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Thư mục gốc dự án (cha của thư mục scripts)
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Nơi lưu ảnh mẫu giả và file nhãn
THU_MUC_MAU = GOC_DU_AN / "data" / "samples"
DUONG_DAN_NHAN = THU_MUC_MAU / "labels.csv"

# Thư mục chứa các file lỗi mẫu (ảnh quá nhỏ, file hỏng, sai định dạng)
THU_MUC_LOI = THU_MUC_MAU / "loi"

# Hạt giống cố định để kết quả tái lập được
HAT_GIONG = 20261221

# Số ảnh mặc định sinh cho mỗi nhóm (nhóm nào ít ảnh hơn thì ghi đè bằng "so_anh")
SO_ANH_MOI_NHOM = 4

# Đuôi file xen kẽ jpg/png cho đủ 2 loại ảnh bản đầu hỗ trợ
DUOI_FILE = [".jpg", ".png", ".jpg", ".png"]

# Góc xoay (độ) cho 4 ảnh nhóm nghieng (có dương có âm)
GOC_NGHIENG = [8, -10, 12, -14]

# Bán kính làm mờ cho 2 ảnh mờ nhẹ (vẫn đọc được chữ) và 2 ảnh mờ nặng
BAN_KINH_MO = [1.6, 1.6, 4.5, 4.5]

# Màu nền khung ảnh và màu nền thẻ (đã hạ độ sáng để không vượt ngưỡng 220 của CAU_HINH)
MAU_NEN_THUONG = (146, 154, 164)
MAU_NEN_TOI = (116, 124, 134)
MAU_NEN_THE = (212, 208, 198)

# Hệ số nhân độ sáng cho ảnh quá tối (kết quả trung bình < ngưỡng 40 của CAU_HINH)
HE_SO_LAM_TOI = 0.16

# Kích thước cạnh dài ảnh quá nhỏ mẫu (nhỏ hơn canh_nho_toi_thieu = 600)
CANH_DAI_ANH_NHO = 400

# Kích thước khung ảnh và thẻ CCCD giả (tỉ lệ thẻ thật khoảng 85,6 x 54 mm)
RONG_KHUNG, CAO_KHUNG = 1100, 730
RONG_THE, CAO_THE = 1000, 630

# Cấu hình các nhóm ảnh mẫu (7 nhóm × 4 ảnh + nhóm toi 2 ảnh = 30 ảnh)
NHOM_CAU_HINH = [
    {
        "nhom": "ro_net",
        "ve_qr": False,
        "nen": MAU_NEN_THUONG,
        "ghi_chu": "Ảnh rõ nét, chụp thẳng, không QR",
    },
    {
        "nhom": "mo",
        "ve_qr": False,
        "nen": MAU_NEN_THUONG,
        "ghi_chu": "Ảnh làm mờ Gaussian, không QR",
    },
    {
        "nhom": "nghieng",
        "ve_qr": True,
        "nen": MAU_NEN_THUONG,
        "ghi_chu": "Ảnh xoay {goc} độ, có QR",
    },
    {
        "nhom": "choi",
        "ve_qr": False,
        "nen": MAU_NEN_THUONG,
        "ghi_chu": "Ảnh bị chói sáng (vệt trắng chéo + tăng sáng toàn ảnh), không QR",
    },
    {
        "nhom": "co_qr",
        "ve_qr": True,
        "nen": MAU_NEN_THUONG,
        "ghi_chu": "Ảnh rõ nét, chụp thẳng, có QR",
    },
    {
        "nhom": "khong_qr",
        "ve_qr": False,
        "nen": MAU_NEN_TOI,
        "ghi_chu": "Ảnh rõ nét, không QR, nền xám hơi tối",
    },
    {
        "nhom": "thieu_goc",
        "ve_qr": True,  # vẽ QR rồi cắt mất cùng góc phải trên
        "nen": MAU_NEN_THUONG,
        "ghi_chu": "Ảnh rõ nhưng bị cắt mất góc phải trên (mất QR)",
    },
    {
        "nhom": "toi",
        "ve_qr": False,
        "nen": MAU_NEN_THUONG,
        "so_anh": 2,  # chỉ cần 2 ảnh để tổng bộ mẫu là 30 ảnh
        "ghi_chu": "Ảnh bị làm tối mạnh (nhân độ sáng {he_so}), không QR",
    },
]

# Các cột của file labels.csv
CAC_COT_NHAN = [
    "ten_file",
    "nhom",
    "co_qr",
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
    "ngay_het_han",
    "canh_bao_anh_mong_doi",
    "ghi_chu",
]

# Dữ liệu giả để tạo thẻ (không phải thông tin của người thật)
TINH_THANH = [
    ("Hà Nội", "001"),
    ("Thành phố Hồ Chí Minh", "079"),
    ("Đà Nẵng", "048"),
    ("Hải Phòng", "031"),
    ("Cần Thơ", "092"),
    ("Thừa Thiên Huế", "046"),
    ("Quảng Ninh", "022"),
    ("Nghệ An", "040"),
]
HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Ngô", "Dương", "Lý"]
TEN_DEM_NAM = ["Văn", "Đức", "Minh", "Quốc", "Tuấn", "Gia", "Hữu", "Thành"]
TEN_NAM = ["An", "Bảo", "Cường", "Dũng", "Huy", "Kiệt", "Long", "Minh", "Nam", "Phúc", "Sơn", "Tùng"]
TEN_DEM_NU = ["Thị", "Ngọc", "Thu", "Minh", "Bích", "Lan", "Kim", "Phương"]
TEN_NU = ["Anh", "Bích", "Châu", "Dung", "Hoa", "Lan", "Mai", "Ngọc", "Nhung", "Oanh", "Thảo", "Trang", "Yến"]
PHUONG_XA = ["Phường Thử Nghiệm", "Phường Giả Lập", "Xã Thử Nghiệm", "Xã Giả Lập", "Phường Mẫu Số"]
QUAN_HUYEN = ["Quận Thử Nghiệm", "Huyện Giả Lập", "Quận Mẫu Số", "Huyện Thử Nghiệm"]
DUONG_PHO = ["Đường Giả Lập", "Đường Thử Nghiệm", "Đường Mẫu Số", "Đường Số 1", "Đường Số 2"]


# Hàm nạp font chữ, có phương án dự phòng nếu máy thiếu font
def lay_font(dam, co):
    """Trả về đối tượng font; ưu tiên Arial có sẵn trên Windows."""
    ten_file = "arialbd.ttf" if dam else "arial.ttf"
    duong_dan = Path(r"C:\Windows\Fonts") / ten_file
    try:
        return ImageFont.truetype(str(duong_dan), co)
    except OSError:
        return ImageFont.load_default()


# Hàm chuyển chuỗi thành nhiều dòng để không tràn khỏi thẻ
def chia_dong(draw, chuoi, font, rong_toi_da):
    """Tách chuỗi thành các dòng có độ rộng không vượt quá rong_toi_da."""
    cac_dong = []
    dong_hien_tai = ""
    for tu in chuoi.split():
        thu = f"{dong_hien_tai} {tu}".strip()
        if not dong_hien_tai or draw.textlength(thu, font=font) <= rong_toi_da:
            dong_hien_tai = thu
        else:
            cac_dong.append(dong_hien_tai)
            dong_hien_tai = tu
    if dong_hien_tai:
        cac_dong.append(dong_hien_tai)
    return cac_dong


# Hàm vẽ một trường (nhãn + giá trị) và trả về tọa độ y kế tiếp
def ve_truong(draw, x, y, nhan, gia_tri, font, mau, rong_toi_da, buoc_dong):
    """Vẽ dòng 'nhan gia_tri', tự xuống dòng nếu dài."""
    cac_dong = chia_dong(draw, f"{nhan}{gia_tri}", font, rong_toi_da)
    for dong in cac_dong:
        draw.text((x, y), dong, font=font, fill=mau)
        y += buoc_dong
    return y


# Hàm tạo ảnh mã QR (đã có viền trắng) từ chuỗi nội dung
def tao_qr_pil(noi_dung, kich_thuoc):
    """Tạo mã QR bằng OpenCV rồi trả về ảnh PIL có viền trắng."""
    bo_ma = cv2.QRCodeEncoder_create()
    ma_tran = bo_ma.encode(noi_dung)
    ma_tran = cv2.resize(ma_tran, (kich_thuoc, kich_thuoc), interpolation=cv2.INTER_NEAREST)
    vien = 10
    anh = np.full((kich_thuoc + 2 * vien, kich_thuoc + 2 * vien), 255, dtype=np.uint8)
    anh[vien : vien + kich_thuoc, vien : vien + kich_thuoc] = ma_tran
    return Image.fromarray(anh).convert("RGB")


# Hàm tạo chuỗi QR giả 7 phần, phân cách bằng dấu |
def tao_chuoi_qr(du_lieu):
    """Trả về chuỗi QR theo định dạng tạm: so_cccd||ho_ten|ddmmyyyy|gioi_tinh|dia_chi|ddmmyyyy."""
    return "|".join(
        [
            du_lieu["so_cccd"],
            "",  # số CMND cũ (bỏ qua)
            du_lieu["ho_ten"],
            du_lieu["ngay_sinh"].replace("/", ""),
            du_lieu["gioi_tinh"],
            du_lieu["noi_thuong_tru"],
            du_lieu["ngay_cap"].replace("/", ""),
        ]
    )


# Hàm sinh một bộ dữ liệu giả cho một thẻ
def tao_du_lieu_gia(rng, chi_so, da_dung):
    """Sinh dữ liệu giả hợp lệ theo quy ước số CCCD dùng cho L08."""
    ten_tinh, ma_tinh = rng.choice(TINH_THANH)
    gioi_tinh = "Nam" if chi_so % 2 == 1 else "Nữ"

    # Họ tên giả
    ho = rng.choice(HO)
    if gioi_tinh == "Nam":
        ho_ten = f"{ho} {rng.choice(TEN_DEM_NAM)} {rng.choice(TEN_NAM)}"
    else:
        ho_ten = f"{ho} {rng.choice(TEN_DEM_NU)} {rng.choice(TEN_NU)}"

    # Ngày sinh giả (tuổi 21-66 vào năm 2026)
    nam_sinh = rng.randint(1960, 2005)
    ngay_sinh = f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{nam_sinh}"

    # Số CCCD giả: mã tỉnh (3) + giới tính/thế kỷ (1) + 2 số cuối năm sinh (2) + 6 số ngẫu nhiên
    if nam_sinh >= 2000:
        chu_so_gioi_tinh = 2 if gioi_tinh == "Nam" else 3
    else:
        chu_so_gioi_tinh = 0 if gioi_tinh == "Nam" else 1
    while True:
        so_cccd = f"{ma_tinh}{chu_so_gioi_tinh}{nam_sinh % 100:02d}{rng.randint(0, 999999):06d}"
        if so_cccd not in da_dung:
            da_dung.add(so_cccd)
            break

    # Quê quán và nơi thường trú giả
    que_quan = f"{rng.choice(PHUONG_XA)}, {rng.choice(QUAN_HUYEN)}, {ten_tinh}"
    noi_thuong_tru = (
        f"Số {rng.randint(1, 250)} {rng.choice(DUONG_PHO)}, "
        f"{rng.choice(PHUONG_XA)}, {ten_tinh}"
    )

    # Ngày cấp giả trong khoảng 2021-2025
    ngay_cap = f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(2021, 2025)}"

    # Một nửa số ảnh (chỉ số chẵn) có thêm ngày hết hạn
    ngay_het_han = ""
    if chi_so % 2 == 0:
        ngay_het_han = f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(2030, 2036)}"

    return {
        "so_cccd": so_cccd,
        "ho_ten": ho_ten,
        "ngay_sinh": ngay_sinh,
        "gioi_tinh": gioi_tinh,
        "que_quan": que_quan,
        "noi_thuong_tru": noi_thuong_tru,
        "ngay_cap": ngay_cap,
        "ngay_het_han": ngay_het_han,
    }


# Hàm thêm hiệu ứng chói sáng (tăng sáng toàn ảnh + vệt trắng chéo)
def them_choi(anh):
    """Làm sáng mạnh ảnh và thêm vệt chói chéo để mô phỏng ảnh bị chói."""
    mang = np.asarray(anh).astype(np.float32)

    # Tăng sáng nhẹ toàn ảnh trước khi thêm vệt chói
    mang = np.clip(mang * 1.05 + 8.0, 0, 255)

    # Tạo vệt sáng trắng chạy chéo từ góc dưới trái lên góc trên phải
    cao, rong = mang.shape[:2]
    yy, xx = np.mgrid[0:cao, 0:rong].astype(np.float32)
    x1, y1 = 0.10 * rong, 0.90 * cao
    x2, y2 = 0.90 * rong, 0.10 * cao
    dx, dy = x2 - x1, y2 - y1
    khoang_cach = np.abs((xx - x1) * dy - (yy - y1) * dx) / np.hypot(dx, dy)
    vet_choi = np.exp(-((khoang_cach / 85.0) ** 2))

    # Cộng màu trắng theo vệt chói rồi cắt về khoảng 0..255
    mang = mang + (255.0 * 0.72 * vet_choi[..., None])
    mang = np.clip(mang, 0, 255)
    return Image.fromarray(mang.astype(np.uint8), mode="RGB")


# Hàm làm tối mạnh toàn ảnh để mô phỏng ảnh chụp thiếu sáng / quá tối
def lam_toi(anh):
    """Giảm độ sáng toàn ảnh theo hệ số HE_SO_LAM_TOI."""
    mang = np.asarray(anh).astype(np.float32)
    mang = np.clip(mang * HE_SO_LAM_TOI, 0, 255)
    return Image.fromarray(mang.astype(np.uint8), mode="RGB")


# Hàm vẽ một thẻ CCCD giả lên khung ảnh
def tao_anh_the(du_lieu, ve_qr, mau_nen):
    """Trả về ảnh PIL của thẻ CCCD giả đặt trên nền mau_nen."""
    anh = Image.new("RGB", (RONG_KHUNG, CAO_KHUNG), mau_nen)
    draw = ImageDraw.Draw(anh)

    # Vẽ nền thẻ và viền bo góc
    x0, y0 = 50, 50
    x1, y1 = x0 + RONG_THE, y0 + CAO_THE
    draw.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=MAU_NEN_THE, outline=(130, 112, 82), width=3)

    # Màu chữ
    mau_chu = (30, 30, 30)
    mau_xam = (110, 110, 110)

    # Tiêu đề quốc hiệu và tên thẻ (căn giữa)
    font_tieu_de_1 = lay_font(True, 19)
    font_tieu_de_2 = lay_font(False, 15)
    font_ten_the = lay_font(True, 28)
    tam_x = (x0 + x1) // 2
    draw.text((tam_x, y0 + 16), "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", font=font_tieu_de_1, fill=mau_chu, anchor="mt")
    draw.text((tam_x, y0 + 44), "Độc lập - Tự do - Hạnh phúc", font=font_tieu_de_2, fill=mau_chu, anchor="mt")
    draw.text((tam_x, y0 + 82), "CĂN CƯỚC CÔNG DÂN", font=font_ten_the, fill=(140, 30, 30), anchor="mt")

    # Ảnh QR ở góc phải trên (nếu có)
    if ve_qr:
        qr_pil = tao_qr_pil(tao_chuoi_qr(du_lieu), 200)
        anh.paste(qr_pil, (812, 138))

    # Bắt đầu vẽ các trường thông tin ở nửa trái
    x = 85
    rong_toi_da = 690
    font_so = lay_font(True, 25)
    font_ten = lay_font(True, 21)
    font_thuong = lay_font(False, 18)
    font_nho = lay_font(False, 17)

    y = y0 + 135
    draw.text((x, y), f"Số / No.: {du_lieu['so_cccd']}", font=font_so, fill=mau_chu)
    y += 44
    draw.text((x, y), f"Họ và tên / Full name: {du_lieu['ho_ten']}", font=font_ten, fill=mau_chu)
    y += 42
    draw.text(
        (x, y),
        f"Ngày sinh / Date of birth: {du_lieu['ngay_sinh']}    Giới tính / Sex: {du_lieu['gioi_tinh']}",
        font=font_thuong,
        fill=mau_chu,
    )
    y += 32
    draw.text((x, y), "Quốc tịch / Nationality: Việt Nam", font=font_thuong, fill=mau_chu)
    y += 38
    y = ve_truong(draw, x, y, "Quê quán / Place of origin: ", du_lieu["que_quan"], font_nho, mau_chu, rong_toi_da, 25)
    y = ve_truong(draw, x, y, "Nơi thường trú / Place of residence: ", du_lieu["noi_thuong_tru"], font_nho, mau_chu, rong_toi_da, 25)
    y += 8
    draw.text((x, y), f"Ngày cấp / Date of issue: {du_lieu['ngay_cap']}", font=font_nho, fill=mau_chu)
    y += 26
    if du_lieu["ngay_het_han"]:
        draw.text((x, y), f"Có giá trị đến / Date of expiry: {du_lieu['ngay_het_han']}", font=font_nho, fill=mau_chu)

    # Dòng đánh dấu dữ liệu giả ở góc dưới bên trái
    draw.text((x, y1 - 34), "MẪU GIẢ - DỮ LIỆU THỬ NGHIỆM", font=lay_font(False, 13), fill=mau_xam)
    return anh


# Hàm tạo các file lỗi mẫu trong data/samples/loi (không tính vào 30 ảnh mẫu)
def tao_file_loi():
    """Tạo file ảnh quá nhỏ, file hỏng, file sai định dạng và README hướng dẫn."""
    THU_MUC_LOI.mkdir(parents=True, exist_ok=True)

    # 1. Ảnh quá nhỏ: thu nhỏ ảnh rõ nét (không QR) xuống cạnh dài 400 điểm ảnh
    anh_goc = Image.open(THU_MUC_MAU / "ro_net" / "ro_net_01.jpg").convert("RGB")
    rong, cao = anh_goc.size
    ti_le = CANH_DAI_ANH_NHO / max(rong, cao)
    anh_nho = anh_goc.resize((round(rong * ti_le), round(cao * ti_le)), Image.LANCZOS)
    anh_nho.save(THU_MUC_LOI / "anh_qua_nho.jpg", format="JPEG", quality=90)

    # 2. File hỏng: ghi chữ thường vào file đuôi .jpg để không giải mã được thành ảnh
    (THU_MUC_LOI / "file_hong.jpg").write_text("Day khong phai file anh hop le.", encoding="utf-8")

    # 3. Sai định dạng: ảnh BMP hợp lệ nhưng đuôi .bmp không nằm trong định dạng cho phép
    anh_bmp = Image.new("RGB", (420, 240), (180, 190, 200))
    anh_bmp.save(THU_MUC_LOI / "sai_dinh_dang.bmp", format="BMP")

    # 4. README mô tả mong đợi khi kiểm tra các file lỗi
    ghi_chu = (
        "# File lỗi mẫu (không tính vào 30 ảnh mẫu)\n\n"
        "- `anh_qua_nho.jpg`: ảnh hợp lệ nhưng cạnh dài 400 px (< 600) → cảnh báo `qua_nho` / `L04`.\n"
        "- `file_hong.jpg`: không giải mã được thành ảnh → `L03` (chua_ro).\n"
        "- `sai_dinh_dang.bmp`: đuôi không thuộc jpg/jpeg/png → `L03` (chua_ro).\n\n"
        "Ca quá 5 MB không lưu sẵn trong Git để tránh phình repo; sẽ tạo file tạm khi chạy test (G3/G10).\n"
    )
    (THU_MUC_LOI / "README.md").write_text(ghi_chu, encoding="utf-8")

    # Trả về danh sách file lỗi để main in ra màn hình
    return ["anh_qua_nho.jpg", "file_hong.jpg", "sai_dinh_dang.bmp"]


# Hàm chính: sinh toàn bộ ảnh và ghi labels.csv
def main():
    rng = random.Random(HAT_GIONG)
    da_dung = set()
    THU_MUC_MAU.mkdir(parents=True, exist_ok=True)

    cac_dong_nhan = []
    for cau_hinh in NHOM_CAU_HINH:
        nhom = cau_hinh["nhom"]
        thu_muc = THU_MUC_MAU / nhom
        thu_muc.mkdir(parents=True, exist_ok=True)

        # Số ảnh của nhóm: mặc định 4, nhóm toi chỉ cần 2
        so_anh = cau_hinh.get("so_anh", SO_ANH_MOI_NHOM)
        for i in range(1, so_anh + 1):
            # Sinh dữ liệu giả và vẽ thẻ
            du_lieu = tao_du_lieu_gia(rng, i, da_dung)
            anh = tao_anh_the(du_lieu, cau_hinh["ve_qr"], cau_hinh["nen"])
            goc = 0

            # Xử lý theo đặc điểm từng nhóm
            if nhom == "mo":
                ban_kinh = BAN_KINH_MO[i - 1]
                anh = anh.filter(ImageFilter.GaussianBlur(radius=ban_kinh))
            elif nhom == "nghieng":
                goc = GOC_NGHIENG[i - 1]
                anh = anh.rotate(goc, resample=Image.BICUBIC, expand=True, fillcolor=cau_hinh["nen"])
            elif nhom == "choi":
                anh = them_choi(anh)
            elif nhom == "thieu_goc":
                # Cắt bỏ phần bên phải (gồm góc trên phải chứa QR) để mô phỏng ảnh thiếu góc
                _, cao = anh.size
                anh = anh.crop((0, 0, 800, cao))
            elif nhom == "toi":
                anh = lam_toi(anh)

            # Đặt tên file và lưu ảnh
            duoi_file = DUOI_FILE[i - 1]
            ten_file = f"{nhom}_{i:02d}{duoi_file}"
            duong_dan = thu_muc / ten_file
            if duoi_file == ".jpg":
                anh.convert("RGB").save(duong_dan, format="JPEG", quality=93)
            else:
                anh.save(duong_dan, format="PNG")

            # QR còn nhìn thấy được hay không (nhóm thieu_goc bị cắt mất QR)
            co_qr_nhan = 1 if cau_hinh["ve_qr"] and nhom != "thieu_goc" else 0

            # Ghi chú mô tả cách tạo ảnh
            if nhom == "mo":
                muc_do = "nhẹ" if i <= 2 else "nặng"
                ghi_chu = f"Ảnh mờ {muc_do} (Gaussian bán kính {ban_kinh}), không QR"
            elif nhom == "toi":
                ghi_chu = cau_hinh["ghi_chu"].format(he_so=HE_SO_LAM_TOI)
            else:
                ghi_chu = cau_hinh["ghi_chu"].format(goc=abs(goc))

            # Cảnh báo ảnh mong đợi theo CLASSIFICATION_RULES.md
            if nhom == "mo":
                canh_bao = "mo"
            elif nhom == "choi":
                canh_bao = "qua_sang"
            elif nhom == "toi":
                canh_bao = "qua_toi"
            else:
                canh_bao = ""

            cac_dong_nhan.append(
                {
                    "ten_file": f"{nhom}/{ten_file}",
                    "nhom": nhom,
                    "co_qr": co_qr_nhan,
                    "so_cccd": du_lieu["so_cccd"],
                    "ho_ten": du_lieu["ho_ten"],
                    "ngay_sinh": du_lieu["ngay_sinh"],
                    "gioi_tinh": du_lieu["gioi_tinh"],
                    "que_quan": du_lieu["que_quan"],
                    "noi_thuong_tru": du_lieu["noi_thuong_tru"],
                    "ngay_cap": du_lieu["ngay_cap"],
                    "ngay_het_han": du_lieu["ngay_het_han"],
                    "canh_bao_anh_mong_doi": canh_bao,
                    "ghi_chu": ghi_chu,
                }
            )

    # Ghi labels.csv dạng UTF-8 có BOM để mở bằng Excel đúng tiếng Việt
    with DUONG_DAN_NHAN.open("w", encoding="utf-8-sig", newline="") as f:
        ghi = csv.DictWriter(f, fieldnames=CAC_COT_NHAN, lineterminator="\n")
        ghi.writeheader()
        ghi.writerows(cac_dong_nhan)

    # Tạo các file lỗi mẫu trong data/samples/loi (không tính vào 30 ảnh mẫu)
    cac_file_loi = tao_file_loi()

    print(f"Đã sinh {len(cac_dong_nhan)} ảnh mẫu giả trong: {THU_MUC_MAU}")
    print(f"Đã tạo {len(cac_file_loi)} file lỗi mẫu trong: {THU_MUC_LOI}")
    print(f"Đã ghi file nhãn: {DUONG_DAN_NHAN}")


if __name__ == "__main__":
    main()
