# -*- coding: utf-8 -*-
r"""Kiểm thử G11.03 cho scripts/kiem_tra_bi_mat.py (pytest, offline).

Mọi khóa trong test đều là dữ liệu giả, ghép chuỗi ngay lúc chạy để file
test không chứa nguyên chuỗi giống API key thật. Không gọi mạng; chỉ tạo
kho Git tạm trong thư mục pytest cung cấp.

Cách chạy thử (tại thư mục gốc dự án):
    .\venv\Scripts\python.exe -X utf8 -m pytest -q tests\test_kiem_tra_bi_mat.py

Kết quả mong đợi: toàn bộ test pass; không test nào in giá trị khóa giả
ra ngoài các biến kiểm tra nội bộ.
"""

# Thư viện chuẩn: gọi git để dựng kho thử trong thư mục tạm
import subprocess
# Thư viện chuẩn: làm việc với đường dẫn
from pathlib import Path

# Module cần kiểm thử (scripts là namespace package, gọi được từ gốc dự án)
from scripts import kiem_tra_bi_mat as ktb


# Tạo chuỗi khóa giả bằng cách ghép các mảnh lúc chạy, không viết nguyên chuỗi
def _khoa_gia() -> str:
    """Trả một chuỗi giả dùng làm API key trong test, không có tiền tố thật."""
    # Ghép nhiều mảnh vô hại; cố tình không dùng tiền tố kiểu AIza/sk-
    return "-".join(["khoa", "gia", "kiem", "thu", "khong", "phai", "that"])


# Khởi tạo kho Git tạm trong thư mục test
def _khoi_tao_repo(goc: Path) -> None:
    """Tạo kho Git rỗng với cấu hình tác giả cục bộ để commit được offline."""
    # Khởi tạo kho Git trong thư mục tạm
    subprocess.run(["git", "init", "-q"], cwd=goc, check=True, capture_output=True)
    # Đặt email tác giả cục bộ cho kho tạm
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"],
        cwd=goc,
        check=True,
        capture_output=True,
    )
    # Đặt tên tác giả cục bộ cho kho tạm
    subprocess.run(
        ["git", "config", "user.name", "Test G11"],
        cwd=goc,
        check=True,
        capture_output=True,
    )


# Thêm file vào chỉ mục và commit trong kho tạm
def _commit(goc: Path, thong_diep: str) -> None:
    """Chạy git add -A rồi commit với thông điệp cho trước."""
    # Thêm mọi thay đổi hiện có của kho tạm
    subprocess.run(["git", "add", "-A"], cwd=goc, check=True, capture_output=True)
    # Tạo commit mới, không cần mở trình soạn thông điệp
    subprocess.run(
        ["git", "commit", "-q", "-m", thong_diep],
        cwd=goc,
        check=True,
        capture_output=True,
    )


# G11.03: phát hiện gán bí mật trong file tracked, bỏ .env.example và file untracked
def test_g11_03_phat_hien_gan_bi_mat_trong_file_theo_doi(tmp_path, capsys):
    """Kiểm tra quy tắc chung báo đúng file + số lần khớp, không in khóa."""
    # Khóa giả ghép lúc chạy
    khoa = _khoa_gia()
    # Tên biến API_KEY ghép lúc chạy để file test không chứa chuỗi gán hoàn chỉnh
    ten_api_key = "API_" + "KEY"
    # Dựng kho Git tạm
    _khoi_tao_repo(tmp_path)
    # File có 4 phép gán nghi vấn với 4 tên biến bí mật khác nhau
    noi_dung_code = "\n".join(
        [
            # Dạng Python: gán API_KEY bằng chuỗi nháy đơn
            f"{ten_api_key} = {khoa!r}",
            # Dạng dòng .env/biến môi trường không có dấu nháy
            f"SECRET={khoa}",
            # Dạng dict với khóa đặt trong dấu nháy
            f"'TOKEN': {khoa!r},",
            # Dạng Python: gán PASSWORD bằng chuỗi nháy kép
            f"PASSWORD = {khoa!r}",
        ]
    )
    # Ghi file mã nguồn giả vào kho
    (tmp_path / "code.py").write_text(noi_dung_code + "\n", encoding="utf-8")
    # File mã bình thường không chứa bí mật, dùng để chắc chắn không bị báo nhầm
    (tmp_path / "lenh.py").write_text(
        "bat_buoc_api_key = False\n"
        'api_key = os.environ.get("API_" + "KEY")\n'
        "def ham(api_key=None):\n    return api_key\n",
        encoding="utf-8",
    )
    # File .env.example có giá trị khóa giả nhưng phải được miễn trừ theo quy tắc
    (tmp_path / ".env.example").write_text(
        f"{ten_api_key}={khoa}\n", encoding="utf-8"
    )
    # Chỉ thêm các file được theo dõi vào Git rồi commit
    subprocess.run(
        ["git", "add", ".env.example", "code.py", "lenh.py"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )
    # Tạo commit đầu tiên
    subprocess.run(
        ["git", "commit", "-q", "-m", "du lieu gia"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )
    # File chưa được Git theo dõi chứa cùng khóa giả, không được tính vào kết quả
    (tmp_path / "chua_theo_doi.txt").write_text(
        f"{ten_api_key}={khoa}\n", encoding="utf-8"
    )

    # Quét trực tiếp bằng hàm quy tắc chung để kiểm tra đúng số lần khớp
    ket_qua = ktb.quet_gia_tri_gan_bi_mat(tmp_path)
    # Chỉ file code.py bị báo, đúng 4 phép gán
    assert ket_qua == {"code.py": 4}

    # Chạy qua hàm main tương đương dòng lệnh
    ma_thoat = ktb.main(["--goc", str(tmp_path)])
    # Bắt toàn bộ nội dung in ra màn hình
    out = capsys.readouterr().out
    # Có phát hiện nên mã thoát phải là 1
    assert ma_thoat == 1
    # Báo đúng tên file và số lần khớp
    assert "code.py: 4 lần khớp" in out
    # Không báo file mã bình thường
    assert "lenh.py" not in out
    # Không báo file untracked
    assert "chua_theo_doi.txt" not in out
    # Không báo dòng file .env.example (tiêu đề chỉ nhắc tên file, không có dòng kết quả)
    assert ".env.example:" not in out
    # Tuyệt đối không in giá trị khóa giả ra màn hình
    assert khoa not in out


# G11.03: tìm đúng giá trị API_KEY trong file tracked, lịch sử Git và log
def test_g11_03_tim_dung_khoa_trong_file_lich_su_va_log(tmp_path, capsys):
    """Kiểm tra --nap-khoa-tu-env báo đúng file + số lần khớp ở 3 nơi."""
    # Khóa giả không dùng tiền tố AIza/sk- để chắc chắn không phụ thuộc mẫu tiền tố
    khoa = _khoa_gia()
    # Tên biến ghép lúc chạy
    ten_api_key = "API_" + "KEY"
    # Dựng kho Git tạm
    _khoi_tao_repo(tmp_path)
    # File .env ở thư mục gốc chứa khóa giả (không commit)
    (tmp_path / ".env").write_text(f"{ten_api_key}={khoa}\n", encoding="utf-8")
    # Commit 1: config.txt từng chứa khóa đúng 1 lần
    (tmp_path / "config.txt").write_text(f"truoc: {khoa}\n", encoding="utf-8")
    _commit(tmp_path, "lo khoa lan dau")
    # Commit 2: xóa khóa khỏi file hiện tại nhưng lịch sử vẫn còn
    (tmp_path / "config.txt").write_text("da xoa khoa\n", encoding="utf-8")
    _commit(tmp_path, "xoa khoa khoi file")
    # Commit 3: file hiện tại chứa khóa đúng 2 lần
    (tmp_path / "hien_tai.txt").write_text(
        f"{khoa}\nghi chu {khoa}\n", encoding="utf-8"
    )
    _commit(tmp_path, "khoa con trong file hien tai")
    # File log trong logs/ chứa khóa 1 lần (không commit)
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "app.log").write_text(
        f"dong log {khoa}\n", encoding="utf-8"
    )
    # File log trong output/ chứa khóa 2 lần (không commit)
    (tmp_path / "output").mkdir()
    (tmp_path / "output" / "ai_client_test.log").write_text(
        f"{khoa}\nlan hai {khoa}\n", encoding="utf-8"
    )
    # File log ở thư mục gốc cũng phải được quét
    (tmp_path / "kiem_thu.log").write_text(f"{khoa}\n", encoding="utf-8")

    # Chạy kiểm tra có nạp khóa từ .env
    ma_thoat = ktb.main(["--goc", str(tmp_path), "--nap-khoa-tu-env"])
    # Bắt nội dung in ra
    out = capsys.readouterr().out
    # Có phát hiện nên mã thoát là 1
    assert ma_thoat == 1
    # Tách riêng từng mục để kiểm tra đúng nơi phát hiện
    phan_file = out.split("- File Git theo dõi:")[1].split("- Lịch sử Git:")[0]
    phan_lich_su = out.split("- Lịch sử Git:")[1].split("- Log (")[0]
    phan_log = out.split("- Log (")[1]
    # File theo dõi hiện tại chỉ báo hien_tai.txt 2 lần khớp
    assert "hien_tai.txt: 2 lần khớp" in phan_file
    assert "config.txt" not in phan_file
    # Lịch sử Git báo config.txt 1 lần và hien_tai.txt 2 lần
    assert "config.txt: 1 lần khớp" in phan_lich_su
    assert "hien_tai.txt: 2 lần khớp" in phan_lich_su
    # Ba file log đều được báo đúng số lần khớp
    assert "logs/app.log: 1 lần khớp" in phan_log
    assert "output/ai_client_test.log: 2 lần khớp" in phan_log
    assert "kiem_thu.log: 1 lần khớp" in phan_log
    # Không in giá trị khóa ở bất kỳ phần nào
    assert khoa not in out


# G11.03: kho sạch trả mã 0; thiếu API_KEY trong .env trả mã 2
def test_g11_03_kho_sach_va_thieu_khoa_trong_env(tmp_path, capsys):
    """Kiểm tra kết luận sạch và thông báo lỗi khi .env thiếu API_KEY."""
    # Khóa giả ghép lúc chạy
    khoa = _khoa_gia()
    # Tên biến ghép lúc chạy
    ten_api_key = "API_" + "KEY"
    # Kho sạch chỉ có một file bình thường
    sach = tmp_path / "sach"
    sach.mkdir()
    _khoi_tao_repo(sach)
    (sach / "doc.txt").write_text("noi dung binh thuong\n", encoding="utf-8")
    _commit(sach, "kho sach")
    # Có .env với khóa giả nhưng khóa không xuất hiện ở đâu khác
    (sach / ".env").write_text(f"{ten_api_key}={khoa}\n", encoding="utf-8")
    # Chạy kiểm tra có nạp khóa
    ma_sach = ktb.main(["--goc", str(sach), "--nap-khoa-tu-env"])
    # Bắt nội dung in ra
    out_sach = capsys.readouterr().out
    # Không phát hiện thì mã thoát 0 và báo sạch
    assert ma_sach == 0
    assert "Không phát hiện dấu hiệu lộ bí mật" in out_sach
    # Không in khóa giả
    assert khoa not in out_sach

    # Kho thiếu .env nhưng vẫn bật cờ nạp khóa
    thieu = tmp_path / "thieu"
    thieu.mkdir()
    _khoi_tao_repo(thieu)
    (thieu / "doc.txt").write_text("noi dung binh thuong\n", encoding="utf-8")
    _commit(thieu, "kho thieu env")
    # Chạy kiểm tra khi không có .env
    ma_thieu = ktb.main(["--goc", str(thieu), "--nap-khoa-tu-env"])
    # Bắt nội dung in ra
    out_thieu = capsys.readouterr().out
    # Thiếu khóa là lỗi cấu hình, mã thoát 2
    assert ma_thieu == 2
    assert "Không đọc được API_KEY từ file .env" in out_thieu
    # Không in giá trị khóa giả
    assert khoa not in out_thieu
