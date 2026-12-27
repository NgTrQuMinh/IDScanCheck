# -*- coding: utf-8 -*-
r"""Kiểm tra lộ API key/bí mật trong mã nguồn, lịch sử Git và log (G11.03).

Mục đích:
1. Quét mọi file đang được Git theo dõi (trừ .env.example) để tìm các phép
   gán có giá trị cho tên biến chứa API_KEY, SECRET, TOKEN hoặc PASSWORD.
2. Khi chạy kèm cờ --nap-khoa-tu-env: đọc API_KEY từ file .env (không in, không
   ghi giá trị), rồi tìm đúng chuỗi đó trong file Git theo dõi, lịch sử Git và
   các file log (logs/, output/, *.log ở thư mục gốc).
3. Chỉ báo tên file + số lần khớp; tuyệt đối không in giá trị bí mật hay nội
   dung dòng khớp để tránh vô tình làm lộ thêm.

Quy tắc bảo mật: script chỉ đọc dữ liệu, không sửa file, không gọi mạng và
không truyền giá trị bí mật vào tham số dòng lệnh của tiến trình con.

Cách chạy thử (tại thư mục gốc dự án):
    .\venv\Scripts\python.exe -X utf8 scripts\kiem_tra_bi_mat.py
    .\venv\Scripts\python.exe -X utf8 scripts\kiem_tra_bi_mat.py --nap-khoa-tu-env

Kết quả mong đợi:
- Sạch: in thông báo không phát hiện dấu hiệu lộ bí mật, mã thoát 0.
- Có dấu hiệu: liệt kê tên file và số lần khớp (không kèm giá trị), mã thoát 1.
- Thiếu API_KEY khi bật --nap-khoa-tu-env: báo không đọc được khóa từ .env,
  mã thoát 2.
"""

# Xử lý tham số dòng lệnh
import argparse
# Biểu thức chính quy để nhận diện phép gán nghi vấn
import re
# Thư viện chuẩn: gọi git để lấy danh sách file và đọc lịch sử (không đưa khóa vào lệnh)
import subprocess
# Thư viện chuẩn: thoát chương trình với mã trạng thái
import sys
# Thư viện chuẩn: làm việc với đường dẫn
from pathlib import Path

# Thư viện có sẵn trong requirements.txt: đọc file .env mà không cần in giá trị
from dotenv import dotenv_values

# Thư mục gốc dự án là thư mục cha của thư mục scripts/
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Tên file mẫu được phép có giá trị minh họa/để trống, bỏ qua khi quét quy tắc chung
TEN_FILE_ENV_MAU = ".env.example"

# Tên biến chứa khóa AI cần đọc từ .env khi bật cờ --nap-khoa-tu-env
# (đặt tên hằng không chứa từ khóa bí mật để script không tự báo nhầm chính nó)
TEN_BIEN_KHOA = "API_KEY"

# Các từ khóa nhận diện tên biến bí mật (so khớp không phân biệt hoa/thường)
TU_KHOA_BI_MAT = ("API_KEY", "SECRET", "TOKEN", "PASSWORD")

# Mẫu tên biến có chứa một trong các từ khóa bí mật
MAU_TEN_BI_MAT = r"[A-Za-z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD)[A-Za-z0-9_]*"

# Phép gán kiểu mã nguồn/dict/env có giá trị là một chuỗi literal trong dấu nháy
# (không ghi ví dụ gán cụ thể ở đây để tránh script tự báo nhầm chính nó)
MAU_GAN_CO_NHAY = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?P<ten>" + MAU_TEN_BI_MAT + r")['\"]?\s*[:=]\s*"
    r"(?P<nhay>['\"])(?P<gia_tri>[^'\"\r\n]*)(?P=nhay)"
)

# Phép gán kiểu dòng .env/biến môi trường: TÊN_VIẾT_HOA=giá_trị_không_khoảng_trắng
MAU_GAN_ENV = re.compile(
    r"^\s*(?:export\s+)?(?P<ten>[A-Z][A-Z0-9_]*)\s*=\s*"
    r"(?P<gia_tri>[^\s#]+)\s*(?:#.*)?$"
)

# Giá trị trông giống biểu thức mã nguồn, không phải chuỗi bí mật thật
CAC_GIA_TRI_KHONG_PHAI_BI_MAT = {
    "",
    "None",
    "True",
    "False",
    "null",
    "true",
    "false",
}


# Kiểm tra tên biến có chứa từ khóa bí mật hay không
def _la_ten_bi_mat(ten: str) -> bool:
    """Trả True nếu tên biến chứa API_KEY, SECRET, TOKEN hoặc PASSWORD."""
    # Đổi tên biến về chữ hoa để so khớp không phân biệt hoa/thường
    ten_hoa = str(ten).upper()
    # Kiểm tra lần lượt từng từ khóa
    return any(tu_khoa in ten_hoa for tu_khoa in TU_KHOA_BI_MAT)


# Đếm số phép gán nghi vấn trong một dòng văn bản
def _dem_gan_bi_mat_trong_dong(dong: str) -> int:
    """Trả số lần dòng chứa phép gán có giá trị cho tên biến bí mật."""
    # Tìm các phép gán có giá trị là chuỗi trong dấu nháy trước
    cac_khop = list(MAU_GAN_CO_NHAY.finditer(dong))
    # Có ít nhất một phép gán dạng chuỗi thì chỉ tính chuỗi đứng trọn giá trị
    if cac_khop:
        # Đếm các chuỗi khác rỗng và không bị nối tiếp bằng phép toán/mã khác
        so_lan = 0
        # Duyệt từng chuỗi tìm được
        for khop in cac_khop:
            # Bỏ qua giá trị rỗng/minh họa trống như "" hay ''
            if not khop.group("gia_tri").strip():
                continue
            # Phần còn lại sau dấu nháy đóng trên cùng dòng
            phan_con = dong[khop.end():].strip()
            # Chỉ nhận khi hết dòng, có chú thích, hoặc dấu phân cách mã hợp lệ
            if not phan_con or phan_con.startswith("#") or phan_con[0] in ",;)]}":
                so_lan += 1
        # Trả số chuỗi literal đứng trọn làm giá trị gán
        return so_lan
    # Không có chuỗi trong dấu nháy thì thử dạng dòng env TÊN=giá_trị
    khop_env = MAU_GAN_ENV.match(dong)
    # Không khớp dạng env thì dòng này không bị tính
    if not khop_env:
        return 0
    # Tên biến phải thực sự chứa từ khóa bí mật
    if not _la_ten_bi_mat(khop_env.group("ten")):
        return 0
    # Lấy giá trị và bỏ dấu nháy bao ngoài nếu có
    gia_tri = khop_env.group("gia_tri").strip().strip("'\"")
    # Bỏ qua giá trị rỗng hoặc các từ khóa không phải bí mật thật
    if gia_tri in CAC_GIA_TRI_KHONG_PHAI_BI_MAT:
        return 0
    # Bỏ qua biểu thức mã nguồn như os.environ["API_KEY"] hay int(...)
    if any(ky_tu in gia_tri for ky_tu in "()[]{}'\""):
        return 0
    # Là một phép gán có giá trị nghi vấn
    return 1


# Đọc danh sách file đang được Git theo dõi trong thư mục gốc
def _lay_ds_file_tracked(goc: Path):
    """Trả (danh sách đường dẫn tương đối, lỗi); lỗi là chuỗi tiếng Việt nếu có."""
    # Gọi git ls-files với -z để tên file có dấu cách/tiếng Việt vẫn chính xác
    try:
        # Chạy git tại thư mục gốc, không hiển thị lỗi ra màn hình
        ket_qua = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=str(goc),
            capture_output=True,
            check=False,
        )
    # Không tìm thấy lệnh git hoặc lỗi hệ điều hành
    except OSError:
        # Trả lỗi thân thiện, không làm sập chương trình
        return [], "Không gọi được git; hãy chắc chắn Git đã cài và có trong PATH."
    # git báo lỗi (ví dụ thư mục không phải kho Git)
    if ket_qua.returncode != 0:
        # Không in stderr thô để tránh lộ thông tin không cần thiết
        return [], "Không đọc được danh sách file Git theo dõi trong thư mục này."
    # Tách danh sách tên file theo ký tự NUL và bỏ phần tử rỗng
    ds_file = [
        phan.decode("utf-8", errors="replace")
        for phan in ket_qua.stdout.split(b"\x00")
        if phan
    ]
    # Trả danh sách file tương đối và không có lỗi
    return ds_file, None


# Quét quy tắc chung trên các file Git theo dõi, trừ .env.example
def quet_gia_tri_gan_bi_mat(goc: Path, ds_file=None) -> dict:
    """Trả dict {tên file tương đối: số phép gán nghi vấn} theo quy tắc chung."""
    # Cho phép truyền sẵn danh sách file để tránh gọi git hai lần
    if ds_file is None:
        # Lấy danh sách file đang được Git theo dõi
        ds_file, _ = _lay_ds_file_tracked(goc)
    # Dict gom kết quả theo tên file
    ket_qua = {}
    # Duyệt từng file Git đang theo dõi
    for ten_file in ds_file:
        # Bỏ qua file mẫu .env.example theo đúng quy tắc G11.03
        if Path(ten_file).name == TEN_FILE_ENV_MAU:
            continue
        # Đường dẫn đầy đủ của file cần đọc
        duong_dan = goc / ten_file
        # Đọc nội dung dạng byte để tự kiểm tra file nhị phân
        try:
            # File có thể đã bị xóa khỏi ổ đĩa nhưng còn trong chỉ mục Git
            du_lieu = duong_dan.read_bytes()
        # Không đọc được (file biến mất, không có quyền...) thì bỏ qua
        except OSError:
            continue
        # File nhị phân (có byte NUL) thì bỏ qua, không quét như văn bản
        if b"\x00" in du_lieu:
            continue
        # Chỉ quét file giải mã được UTF-8
        try:
            noi_dung = du_lieu.decode("utf-8")
        # File sai bảng mã thì bỏ qua an toàn
        except UnicodeDecodeError:
            continue
        # Đếm số phép gán nghi vấn trong toàn bộ file
        so_lan = 0
        # Duyệt từng dòng văn bản
        for dong in noi_dung.splitlines():
            # Cộng số phép gán tìm thấy trong dòng
            so_lan += _dem_gan_bi_mat_trong_dong(dong)
        # Chỉ ghi nhận file có ít nhất một phép gán nghi vấn
        if so_lan:
            # Lưu số lần khớp theo tên file tương đối
            ket_qua[ten_file] = so_lan
    # Trả dict kết quả quy tắc chung
    return ket_qua


# Đọc giá trị API_KEY từ file .env mà không in hay ghi ra bất kỳ đâu
def doc_khoa_tu_env(duong_dan_env: Path) -> str:
    """Trả giá trị API_KEY đã bỏ khoảng trắng; thiếu/không đọc được trả chuỗi rỗng."""
    # Bắt lỗi đọc file .env để báo lỗi thân thiện thay vì làm sập
    try:
        # dotenv_values chỉ đọc vào dict trong bộ nhớ, không sửa os.environ
        cac_gia_tri = dotenv_values(duong_dan_env)
    # File không đọc được hoặc cú pháp lỗi
    except Exception:
        # Không có khóa khả dụng
        return ""
    # Lấy API_KEY, thiếu hoặc None thì coi như rỗng
    gia_tri = cac_gia_tri.get(TEN_BIEN_KHOA) or ""
    # Đổi sang chuỗi và bỏ khoảng trắng hai đầu
    return str(gia_tri).strip()


# Đếm số lần xuất hiện của chuỗi khóa trong một file bất kỳ
def _dem_khoa_trong_file(duong_dan: Path, khoa_bytes: bytes) -> int:
    """Trả số lần chuỗi khóa xuất hiện trong nội dung file; lỗi đọc trả 0."""
    # Bắt lỗi đọc file để không làm sập khi file biến mất/không có quyền
    try:
        # Đọc toàn bộ file dạng byte để tìm đúng chuỗi khóa
        du_lieu = duong_dan.read_bytes()
    # Không đọc được file thì coi như 0 lần khớp
    except OSError:
        return 0
    # Đếm số lần xuất hiện chính xác của khóa trong file
    return du_lieu.count(khoa_bytes)


# Quét đúng giá trị API_KEY trong các file Git đang theo dõi
def quet_khoa_trong_file_tracked(goc: Path, ds_file, khoa: str) -> dict:
    """Trả dict {tên file: số lần khớp đúng chuỗi API_KEY}."""
    # Chuyển khóa sang byte để tìm chính xác cả trong file văn bản lẫn nhị phân
    khoa_bytes = khoa.encode("utf-8")
    # Dict gom kết quả
    ket_qua = {}
    # Duyệt từng file Git đang theo dõi (gồm cả .env.example nếu lỡ chứa khóa)
    for ten_file in ds_file:
        # Đếm số lần khóa xuất hiện trong file
        so_lan = _dem_khoa_trong_file(goc / ten_file, khoa_bytes)
        # Chỉ ghi nhận file có khớp
        if so_lan:
            # Lưu số lần khớp theo tên file
            ket_qua[ten_file] = so_lan
    # Trả kết quả quét file theo dõi
    return ket_qua


# Quét đúng giá trị API_KEY trong lịch sử Git (các dòng được thêm vào)
def quet_khoa_trong_lich_su_git(goc: Path, khoa: str):
    """Trả (dict {file: số lần khớp}, lỗi); chỉ tính dòng thêm vào trong diff."""
    # Gọi git log dạng vá, không bao giờ đưa giá trị khóa vào tham số lệnh
    try:
        # -c core.quotepath=false giúp tên file tiếng Việt không bị mã hóa
        ket_qua = subprocess.run(
            [
                "git",
                "-c",
                "core.quotepath=false",
                "log",
                "--all",
                "-p",
                "--no-color",
                "--no-ext-diff",
            ],
            cwd=str(goc),
            capture_output=True,
            check=False,
        )
    # Không gọi được git
    except OSError:
        # Trả lỗi thân thiện
        return {}, "Không gọi được git để đọc lịch sử."
    # git báo lỗi (ví dụ chưa có commit nào)
    if ket_qua.returncode != 0:
        # Không in stderr thô để an toàn
        return {}, "Không đọc được lịch sử Git trong thư mục này."
    # Giải mã toàn bộ log dạng patch; thay ký tự lỗi để không làm sập
    noi_dung = ket_qua.stdout.decode("utf-8", errors="replace")
    # Dict gom số lần khớp theo tên file trong lịch sử
    ket_qua_dem = {}
    # Tên file hiện tại đang xét trong đoạn diff
    ten_file = None
    # Duyệt từng dòng của log patch
    for dong in noi_dung.splitlines():
        # Dòng tiêu đề file mới trong diff có dạng "+++ b/duong/dan"
        if dong.startswith("+++ b/"):
            # Lấy phần đường dẫn sau tiền tố "+++ b/"
            ten_file = dong[6:]
            # Sang dòng tiếp theo
            continue
        # File bị xóa trong commit này không có đường dẫn đích
        if dong.startswith("+++ /dev/null"):
            # Bỏ theo dõi file cũ
            ten_file = None
            # Sang dòng tiếp theo
            continue
        # Chỉ đếm dòng thêm vào (bắt đầu bằng + nhưng không phải tiêu đề +++)
        if dong.startswith("+") and not dong.startswith("+++"):
            # Có tên file và dòng chứa đúng giá trị khóa
            if ten_file and khoa in dong:
                # Cộng số lần khóa xuất hiện trong dòng thêm vào
                ket_qua_dem[ten_file] = ket_qua_dem.get(ten_file, 0) + dong.count(khoa)
    # Trả kết quả quét lịch sử và không có lỗi
    return ket_qua_dem, None


# Liệt kê các file log cần quét trong thư mục dự án
def liet_ke_file_log(goc: Path):
    """Trả danh sách đường dẫn tương đối của logs/, output/ và *.log ở gốc."""
    # Danh sách tên file log dạng chuỗi tương đối dùng "/"
    ds_log = []
    # Quét file *.log ở thư mục gốc trước
    for duong_dan in sorted(goc.glob("*.log")):
        # Chỉ nhận file thường
        if duong_dan.is_file():
            # Lưu đường dẫn tương đối
            ds_log.append(duong_dan.relative_to(goc).as_posix())
    # Quét trong hai thư mục log/kết quả quen thuộc của ứng dụng
    for ten_thu_muc in ("logs", "output"):
        # Thư mục cần quét
        thu_muc = goc / ten_thu_muc
        # Chỉ quét nếu thư mục tồn tại
        if not thu_muc.is_dir():
            continue
        # Tìm mọi file .log kể cả trong thư mục con
        for duong_dan in sorted(thu_muc.rglob("*.log")):
            # Chỉ nhận file thường
            if duong_dan.is_file():
                # Lưu đường dẫn tương đối dạng "/" để hiển thị ổn định
                ds_log.append(duong_dan.relative_to(goc).as_posix())
    # Trả danh sách file log (không trùng nếu vô tình nằm cùng nơi)
    return sorted(set(ds_log))


# Quét đúng giá trị API_KEY trong các file log
def quet_khoa_trong_log(goc: Path, khoa: str) -> dict:
    """Trả dict {đường dẫn log tương đối: số lần khớp đúng chuỗi API_KEY}."""
    # Chuyển khóa sang byte để đếm chính xác
    khoa_bytes = khoa.encode("utf-8")
    # Dict gom kết quả
    ket_qua = {}
    # Duyệt từng file log tìm được
    for ten_log in liet_ke_file_log(goc):
        # Đếm số lần khóa xuất hiện trong file log
        so_lan = _dem_khoa_trong_file(goc / ten_log, khoa_bytes)
        # Chỉ ghi nhận file log có khớp
        if so_lan:
            # Lưu số lần khớp theo đường dẫn log
            ket_qua[ten_log] = so_lan
    # Trả kết quả quét log
    return ket_qua


# In danh sách file + số lần khớp, tuyệt đối không in giá trị bí mật
def _in_ket_qua(danh_sach: dict) -> None:
    """In từng dòng dạng "  - ten_file: N lần khớp" hoặc thông báo không có."""
    # Không có kết quả thì in thông báo ngắn
    if not danh_sach:
        # Thông báo sạch cho mục đang xét
        print("  - Không phát hiện.")
        # Kết thúc hàm
        return
    # Duyệt theo thứ tự tên file để kết quả ổn định
    for ten_file in sorted(danh_sach):
        # Chỉ in tên file và số lần khớp, không in nội dung khớp
        print(f"  - {ten_file}: {danh_sach[ten_file]} lần khớp")


# Hàm chính: quét quy tắc chung và (tùy chọn) quét đúng khóa trong .env
def kiem_tra(goc: Path = GOC_DU_AN, nap_khoa_tu_env: bool = False) -> int:
    """Chạy kiểm tra, in kết quả an toàn; trả mã thoát 0/1/2."""
    # Đổi thư mục gốc sang Path để gọi hàm thống nhất
    goc = Path(goc)
    # Lấy danh sách file Git đang theo dõi
    ds_file, loi_git = _lay_ds_file_tracked(goc)
    # Không đọc được Git thì báo lỗi và dừng với mã 2
    if loi_git:
        # In lỗi thân thiện, không lộ dữ liệu
        print(f"LỖI: {loi_git}")
        # Mã thoát lỗi cấu hình/môi trường
        return 2

    # Chạy quy tắc chung trên các file Git đang theo dõi (trừ .env.example)
    ket_qua_chung = quet_gia_tri_gan_bi_mat(goc, ds_file)
    # In tiêu đề mục quy tắc chung
    print(
        "Kiểm tra giá trị gán cho API_KEY/SECRET/TOKEN/PASSWORD "
        "trong file Git theo dõi (trừ .env.example):"
    )
    # In kết quả quy tắc chung
    _in_ket_qua(ket_qua_chung)

    # Cờ cho biết có phát hiện bất kỳ dấu hiệu nào không
    co_phat_hien = bool(ket_qua_chung)

    # Chỉ quét đúng khóa .env khi người dùng bật cờ
    if nap_khoa_tu_env:
        # Đường dẫn file .env ở thư mục gốc đang quét
        duong_dan_env = goc / ".env"
        # Đọc khóa từ .env (không in giá trị)
        khoa = doc_khoa_tu_env(duong_dan_env)
        # Thiếu khóa thì báo lỗi, không in bất kỳ giá trị nào
        if not khoa:
            # Thông báo rõ cách xử lý
            print(
                "LỖI: Không đọc được API_KEY từ file .env; "
                "hãy kiểm tra file .env rồi thử lại."
            )
            # Mã thoát lỗi cấu hình
            return 2

        # Quét đúng khóa trong các file Git đang theo dõi
        ket_qua_file = quet_khoa_trong_file_tracked(goc, ds_file, khoa)
        # Quét đúng khóa trong lịch sử Git
        ket_qua_lich_su, loi_lich_su = quet_khoa_trong_lich_su_git(goc, khoa)
        # Lịch sử Git lỗi thì báo rõ, không in dữ liệu thô
        if loi_lich_su:
            # In thông báo lỗi
            print(f"LỖI: {loi_lich_su}")
            # Mã thoát lỗi môi trường
            return 2
        # Quét đúng khóa trong các file log
        ket_qua_log = quet_khoa_trong_log(goc, khoa)

        # In tiêu đề mục kiểm tra khóa .env, nói rõ không in giá trị
        print("Kiểm tra đúng giá trị API_KEY trong .env (không in giá trị):")
        # In kết quả trong file đang theo dõi
        print("- File Git theo dõi:")
        _in_ket_qua(ket_qua_file)
        # In kết quả trong lịch sử Git
        print("- Lịch sử Git:")
        _in_ket_qua(ket_qua_lich_su)
        # In kết quả trong log
        print("- Log (logs/, output/, *.log):")
        _in_ket_qua(ket_qua_log)

        # Cập nhật cờ nếu có bất kỳ khóa xuất hiện ở đâu
        co_phat_hien = co_phat_hien or bool(
            ket_qua_file or ket_qua_lich_su or ket_qua_log
        )

    # Kết luận cuối cùng, không lặp lại bất kỳ giá trị bí mật nào
    if co_phat_hien:
        # Nhắc xử lý: thu hồi/tạo khóa mới và xóa khỏi nơi đã lộ
        print(
            "KẾT LUẬN: Có dấu hiệu lộ bí mật. Hãy thu hồi và tạo API key mới, "
            "cập nhật .env, xóa khỏi file/lịch sử/log rồi chạy kiểm tra lại."
        )
        # Mã thoát 1 báo có phát hiện
        return 1
    # Không phát hiện gì thì báo sạch
    print("Kết luận: Không phát hiện dấu hiệu lộ bí mật.")
    # Mã thoát 0 báo sạch
    return 0


# Đọc tham số dòng lệnh
def _doc_tham_so(argv=None):
    """Trả đối tượng tham số đã phân tích từ argv."""
    # Tạo bộ phân tích tham số với mô tả tiếng Việt
    bo_phan_tich = argparse.ArgumentParser(
        description=(
            "Kiểm tra lộ API key/bí mật trong file Git theo dõi, "
            "lịch sử Git và log (không in giá trị bí mật)."
        )
    )
    # Cờ tùy chọn tự nạp API_KEY từ .env để tìm đúng chuỗi đó
    bo_phan_tich.add_argument(
        "--nap-khoa-tu-env",
        action="store_true",
        help=(
            "Đọc API_KEY từ .env (không in giá trị) rồi tìm đúng chuỗi này "
            "trong file Git theo dõi, lịch sử Git và log."
        ),
    )
    # Cho phép chọn thư mục gốc cần quét (mặc định là thư mục dự án)
    bo_phan_tich.add_argument(
        "--goc",
        default=str(GOC_DU_AN),
        help="Thư mục gốc của kho Git cần quét (mặc định: thư mục dự án).",
    )
    # Trả kết quả phân tích
    return bo_phan_tich.parse_args(argv)


# Điểm vào khi chạy script từ dòng lệnh
def main(argv=None) -> int:
    """Phân tích tham số rồi chạy kiểm tra, trả mã thoát."""
    # Phân tích tham số dòng lệnh
    tham_so = _doc_tham_so(argv)
    # Chạy kiểm tra với thư mục gốc và cờ đã chọn
    return kiem_tra(
        Path(tham_so.goc), nap_khoa_tu_env=tham_so.nap_khoa_tu_env
    )


# Chỉ tự chạy khi được gọi trực tiếp như một script
if __name__ == "__main__":
    # Thoát với mã trả về của hàm kiểm tra
    sys.exit(main())
