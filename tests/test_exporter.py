# -*- coding: utf-8 -*-
"""Kiểm thử xuất Excel/CSV G9.01–G9.06 bằng pytest (offline, dữ liệu giả).

Không gọi mạng, không dùng ảnh thật, không in dữ liệu cá nhân thật.
Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_exporter.py

Kết quả mong đợi: toàn bộ test pass.
"""

# Thư viện chuẩn: csv/io để đọc lại nội dung CSV, datetime để giả lập đồng hồ
import csv
from datetime import datetime
import io
# pathlib để làm việc với đường dẫn file
from pathlib import Path

# pytest để kiểm tra ngoại lệ và dùng monkeypatch/tmp_path
import pytest
# pandas đọc lại CSV để chắc chắn nội dung tiếng Việt UTF-8-SIG đọc được
import pandas as pd
# openpyxl đọc lại file .xlsx để kiểm tra nội dung thật đã ghi
from openpyxl import load_workbook
# Hàm đổi số cột sang chữ cái cột (A, B, ...)
from openpyxl.utils import get_column_letter

# Các hằng và hàm cần kiểm thử trong module xuất Excel
from core import exporter
from core.exporter import (
    DO_RONG_COT_TOI_DA,
    DO_RONG_COT_TOI_THIEU,
    _tao_workbook,
    tao_bytes_csv,
    tao_bytes_excel,
    xuat_csv,
    xuat_excel,
)
# Mô hình bản ghi và hàm tạo lý do chuẩn 3 khóa
from core.models import BanGhi, tao_ly_do

# Thứ tự 4 sheet bắt buộc trong file xuất
DS_SHEET_MONG_DOI = ["Tổng hợp", "Chắc chắn", "Cần xem lại", "Chưa rõ"]

# Tiêu đề cột dữ liệu tiếng Việt có dấu (CCCD + hộ chiếu + GPLX từ G13)
DS_COT_DU_LIEU = [
    "Loại giấy tờ",
    "Số CCCD",
    "Họ và tên",
    "Ngày sinh",
    "Giới tính",
    "Quê quán",
    "Nơi thường trú",
    "Ngày cấp",
    "Ngày hết hạn",
    "Số hộ chiếu",
    "Quốc tịch",
    "Nước cấp",
    "Số cá nhân",
    "Số giấy phép",
    "Hạng",
]


# Tạo một BanGhi giả đầy đủ trường hợp lệ để dùng trong các ca kiểm thử
def _tao_ban_ghi_mau(**thay_doi):
    """Trả BanGhi giả; thay_doi ghi đè trường cần thử."""
    # Bộ giá trị mặc định hoàn toàn giả, không phải dữ liệu người thật
    du_lieu = {
        # Tên file ảnh gốc giả
        "ten_file": "anh_gia.jpg",
        # Số CCCD giả có số 0 đầu để thử giữ dạng văn bản
        "so_cccd": "001090000001",
        # Họ tên giả
        "ho_ten": "Nguyễn Văn An",
        # Ngày sinh giả dạng dd/mm/yyyy
        "ngay_sinh": "15/03/1990",
        # Giới tính giả
        "gioi_tinh": "Nam",
        # Quê quán giả
        "que_quan": "Hà Nội",
        # Nơi thường trú giả
        "noi_thuong_tru": "Số 1 đường Mẫu, Hà Nội",
        # Ngày cấp giả
        "ngay_cap": "01/01/2021",
        # Ngày hết hạn giả
        "ngay_het_han": "01/01/2031",
        # Nguồn dữ liệu mặc định là QR
        "nguon": "qr",
        # Trạng thái mặc định là Chắc chắn (chỉ là dữ liệu giả)
        "trang_thai": "chac_chan",
        # Danh sách lý do mặc định rỗng
        "ly_do": [],
    }
    # Ghi đè các trường người gọi muốn thay đổi
    du_lieu.update(thay_doi)
    # Tạo BanGhi từ bộ giá trị giả
    return BanGhi(**du_lieu)


# Đọc một dòng dữ liệu thành dict theo tiêu đề cột để kiểm tra dễ hiểu
def _doc_dong_theo_cot(ws, so_dong):
    """Trả dict {tên cột: giá trị ô} cho dòng cần xem."""
    # Lấy danh sách tiêu đề cột ở dòng 1
    tieu_de = [o.value for o in ws[1]]
    # Ghép tiêu đề với giá trị ô tương ứng ở dòng cần đọc
    return {
        tieu_de[cot - 1]: ws.cell(row=so_dong, column=cot).value
        for cot in range(1, len(tieu_de) + 1)
    }


# G9.01: đủ 4 sheet, đúng thứ tự, Tổng hợp ghi số thật và dòng Tổng cộng
def test_g9_01_xuat_excel_du_4_sheet_va_tong_hop_so_that(tmp_path):
    """Kiểm tra cấu trúc workbook và số lượng từng nhóm."""
    # Chuẩn bị 3 danh sách giả: 1 Chắc chắn, 2 Cần xem lại, 1 Chưa rõ
    ds_chac_chan = [_tao_ban_ghi_mau(ten_file="anh_1.jpg", nguon="qr")]
    # Hai bản ghi Cần xem lại
    ds_can_xem_lai = [
        _tao_ban_ghi_mau(ten_file="anh_2.jpg", nguon="ocr"),
        _tao_ban_ghi_mau(ten_file="anh_3.jpg", nguon="ocr"),
    ]
    # Một bản ghi Chưa rõ
    ds_chua_ro = [_tao_ban_ghi_mau(ten_file="anh_4.png", nguon="tay")]
    # Xuất ra file cụ thể trong thư mục tạm của pytest
    dich = xuat_excel(
        ds_chac_chan,
        ds_can_xem_lai,
        ds_chua_ro,
        duong_dan=tmp_path / "ket_qua.xlsx",
    )
    # Hàm trả về Path của file đã tạo
    assert isinstance(dich, Path)
    # File tồn tại và đúng đuôi .xlsx
    assert dich.exists() and dich.suffix == ".xlsx"
    # Không còn file tạm nào sót lại cạnh file kết quả
    assert list(tmp_path.iterdir()) == [dich]
    # Đọc lại workbook thật để kiểm tra
    wb = load_workbook(dich)
    # Đúng 4 sheet và đúng thứ tự yêu cầu
    assert wb.sheetnames == DS_SHEET_MONG_DOI
    # Kiểm tra sheet Tổng hợp
    ws_tong_hop = wb["Tổng hợp"]
    # Tiêu đề 2 cột
    assert [o.value for o in ws_tong_hop[1]] == ["Nhóm", "Số lượng"]
    # Đọc 4 dòng tiếp theo (3 nhóm + Tổng cộng)
    cac_dong = [
        [o.value for o in dong]
        for dong in ws_tong_hop.iter_rows(min_row=2, max_row=5, max_col=2)
    ]
    # Ba nhóm đúng tên và số lượng
    assert cac_dong[:3] == [
        ["Chắc chắn", 1],
        ["Cần xem lại", 2],
        ["Chưa rõ", 1],
    ]
    # Dòng Tổng cộng đúng tổng số bản ghi
    assert cac_dong[3] == ["Tổng cộng", 4]
    # Ô tổng cộng phải là số thật, không phải công thức hay chuỗi
    o_tong = ws_tong_hop.cell(row=5, column=2)
    assert o_tong.value == 4
    # data_type "n" nghĩa là kiểu số thật trong openpyxl
    assert o_tong.data_type == "n"
    # Không phải chuỗi bắt đầu bằng dấu "="
    assert not (isinstance(o_tong.value, str) and o_tong.value.startswith("="))
    # Kiểm tra tiêu đề và số dòng của 3 sheet dữ liệu
    for ten_sheet, so_ban_ghi in (
        ("Chắc chắn", 1),
        ("Cần xem lại", 2),
        ("Chưa rõ", 1),
    ):
        # Lấy worksheet theo tên
        ws = wb[ten_sheet]
        # Tiêu đề gồm 8 cột dữ liệu, Tên file, Nguồn dữ liệu
        tieu_de_mong_doi = DS_COT_DU_LIEU + [
            "Tên file ảnh gốc",
            "Nguồn dữ liệu",
        ]
        # Chỉ 2 sheet Cần xem lại/Chưa rõ có thêm cột Lý do
        if ten_sheet in ("Cần xem lại", "Chưa rõ"):
            # Thêm cột lý do vào cuối
            tieu_de_mong_doi.append("Lý do cần kiểm tra")
        # So sánh đúng tiêu đề cột
        assert [o.value for o in ws[1]] == tieu_de_mong_doi
        # Số dòng dữ liệu đúng bằng số bản ghi + 1 dòng tiêu đề
        assert ws.max_row == so_ban_ghi + 1
    # Đóng workbook sau khi kiểm tra
    wb.close()


# G9.01: danh sách rỗng vẫn tạo đủ 4 sheet, có tiêu đề và tổng bằng 0
def test_g9_01_danh_sach_rong_van_du_4_sheet_va_tong_bang_0(tmp_path):
    """Kiểm tra trường hợp chưa có bản ghi nào."""
    # Xuất với cả 3 danh sách rỗng
    dich = xuat_excel([], [], [], duong_dan=tmp_path / "rong.xlsx")
    # Đọc lại file
    wb = load_workbook(dich)
    # Vẫn đủ 4 sheet đúng thứ tự
    assert wb.sheetnames == DS_SHEET_MONG_DOI
    # Sheet Tổng hợp có 3 nhóm bằng 0 và Tổng cộng bằng 0
    ws_tong_hop = wb["Tổng hợp"]
    # Đọc 4 dòng số liệu
    cac_dong = [
        [o.value for o in dong]
        for dong in ws_tong_hop.iter_rows(min_row=2, max_row=5, max_col=2)
    ]
    # Kiểm tra nội dung
    assert cac_dong == [
        ["Chắc chắn", 0],
        ["Cần xem lại", 0],
        ["Chưa rõ", 0],
        ["Tổng cộng", 0],
    ]
    # Ô Tổng cộng là số thật
    assert ws_tong_hop.cell(row=5, column=2).data_type == "n"
    # Ba sheet dữ liệu chỉ có dòng tiêu đề
    for ten_sheet in ("Chắc chắn", "Cần xem lại", "Chưa rõ"):
        # Lấy worksheet
        ws = wb[ten_sheet]
        # Chỉ có 1 dòng tiêu đề
        assert ws.max_row == 1
        # Ba tiêu đề đầu vẫn đúng
        assert [o.value for o in ws[1]][:3] == ["Loại giấy tờ", "Số CCCD", "Họ và tên"]
    # Đóng workbook
    wb.close()


# G9.01: mặc định chỉ ghi trong output/, tên có mốc thời gian, không ghi đè
def test_g9_01_mac_dinh_trong_output_va_khong_ghi_de(tmp_path, monkeypatch):
    """Kiểm tra đường dẫn/tên mặc định và xử lý trùng tên."""
    # Giả lập đồng hồ đứng yên để hai lần xuất trùng mốc thời gian
    class _DongHoGia:
        # Trả về mốc thời gian cố định
        @staticmethod
        def now():
            # Mốc giả ngày 25/12/2026 giờ 12:00:00
            return datetime(2026, 12, 25, 12, 0, 0)

    # Thay datetime trong module exporter bằng đồng hồ giả
    monkeypatch.setattr(exporter, "datetime", _DongHoGia)
    # Chuyển thư mục làm việc hiện tại sang thư mục tạm của pytest
    monkeypatch.chdir(tmp_path)
    # Lần xuất thứ nhất (không truyền đường dẫn)
    file_1 = xuat_excel([], [], [])
    # Lần xuất thứ hai ngay sau đó, cùng giây
    file_2 = xuat_excel([], [], [])
    # Cả hai file đều nằm trong thư mục output/ của thư mục làm việc hiện tại
    assert file_1.parent == tmp_path / "output"
    # File thứ hai cũng vậy
    assert file_2.parent == tmp_path / "output"
    # Tên file đúng mẫu ket_qua_YYYYMMDD_HHMMSS.xlsx
    assert file_1.name == "ket_qua_20261225_120000.xlsx"
    # File trùng giờ được thêm hậu tố _2, không ghi đè file đầu
    assert file_2.name == "ket_qua_20261225_120000_2.xlsx"
    # Cả hai file tồn tại thật
    assert file_1.exists() and file_2.exists()
    # Không tạo file nào ngoài thư mục output/ trong thư mục tạm
    assert [p.name for p in tmp_path.iterdir()] == ["output"]


# G9.01: nhận cả BanGhi lẫn dict và bỏ qua phần tử sai kiểu an toàn
def test_g9_01_nhan_ca_banghi_va_dict_va_bo_qua_phan_tu_la(tmp_path):
    """Kiểm tra đầu vào linh hoạt và không sập khi có phần tử rác."""
    # Tạo một BanGhi giả
    ban_ghi = _tao_ban_ghi_mau(ten_file="anh_that.jpg")
    # Chuyển bản ghi thứ hai sang dict bằng to_dict()
    ban_ghi_dict = _tao_ban_ghi_mau(
        ten_file="anh_dict.jpg", nguon="ocr"
    ).to_dict()
    # Trộn BanGhi, dict, chuỗi rác và None trong cùng danh sách
    dich = xuat_excel(
        [ban_ghi, "phan_tu_rac", None],
        [ban_ghi_dict],
        None,
        duong_dan=tmp_path / "hon_hop.xlsx",
    )
    # Đọc lại file
    wb = load_workbook(dich)
    # Sheet Chắc chắn chỉ có 1 bản ghi hợp lệ
    ws_chac_chan = wb["Chắc chắn"]
    # Đúng 1 dòng dữ liệu + 1 dòng tiêu đề
    assert ws_chac_chan.max_row == 2
    # Giá trị dòng đầu đúng của BanGhi
    assert _doc_dong_theo_cot(ws_chac_chan, 2)["Tên file ảnh gốc"] == "anh_that.jpg"
    # Sheet Cần xem lại có 1 bản ghi từ dict
    ws_can_xem_lai = wb["Cần xem lại"]
    # Đúng 1 dòng dữ liệu + 1 dòng tiêu đề
    assert ws_can_xem_lai.max_row == 2
    # Giá trị đọc từ dict đúng như BanGhi gốc
    dong_dict = _doc_dong_theo_cot(ws_can_xem_lai, 2)
    # Số CCCD đúng
    assert dong_dict["Số CCCD"] == "001090000001"
    # Tên file đúng
    assert dong_dict["Tên file ảnh gốc"] == "anh_dict.jpg"
    # Nguồn OCR đúng
    assert dong_dict["Nguồn dữ liệu"] == "OCR"
    # Sheet Chưa rõ rỗng (None coi như danh sách rỗng)
    assert wb["Chưa rõ"].max_row == 1
    # Đóng workbook
    wb.close()


# G9.02: cột Tên file ảnh gốc, Nguồn dữ liệu, Lý do và bảng ánh xạ tên gốc
def test_g9_02_cot_bo_sung_nguon_ly_do_va_bang_ten_goc(tmp_path):
    """Kiểm tra 3 cột bổ sung và tham số bang_ten_goc tùy chọn."""
    # Bản ghi Chắc chắn nguồn QR
    ban_ghi_qr = _tao_ban_ghi_mau(
        ten_file="001_anh_qr.jpg", nguon="qr"
    )
    # Bản ghi Cần xem lại nguồn OCR có 2 lý do khác nhau
    ban_ghi_ocr = _tao_ban_ghi_mau(
        ten_file="002_anh_ocr.jpg",
        nguon="ocr",
        ly_do=[
            tao_ly_do("L06", "so_cccd", "Lý do giả thứ nhất"),
            tao_ly_do("L12", None, "Lý do giả thứ hai"),
        ],
    )
    # Bản ghi Chưa rõ nguồn nhập tay, không có lý do
    ban_ghi_tay = _tao_ban_ghi_mau(
        ten_file="003_anh_tay.png", nguon="tay", ly_do=[]
    )
    # Xuất lần 1: KHÔNG truyền bảng ánh xạ tên gốc
    dich_1 = xuat_excel(
        [ban_ghi_qr],
        [ban_ghi_ocr],
        [ban_ghi_tay],
        duong_dan=tmp_path / "khong_anh_xa.xlsx",
    )
    # Đọc file lần 1
    wb_1 = load_workbook(dich_1)
    # Sheet Chắc chắn có Tên file + Nguồn ở cuối nhưng không có Lý do
    tieu_de_chac_chan = [o.value for o in wb_1["Chắc chắn"][1]]
    # Hai cột cuối đúng thứ tự
    assert tieu_de_chac_chan[-2:] == [
        "Tên file ảnh gốc",
        "Nguồn dữ liệu",
    ]
    # Không có cột Lý do ở sheet Chắc chắn
    assert "Lý do cần kiểm tra" not in tieu_de_chac_chan
    # Hai sheet Cần xem lại/Chưa rõ có đủ 3 cột bổ sung ở cuối
    for ten_sheet in ("Cần xem lại", "Chưa rõ"):
        # Lấy tiêu đề
        tieu_de = [o.value for o in wb_1[ten_sheet][1]]
        # Ba cột cuối đúng thứ tự
        assert tieu_de[-3:] == [
            "Tên file ảnh gốc",
            "Nguồn dữ liệu",
            "Lý do cần kiểm tra",
        ]
    # Đọc dòng dữ liệu sheet Chắc chắn
    dong_qr = _doc_dong_theo_cot(wb_1["Chắc chắn"], 2)
    # Không có bảng ánh xạ thì dùng đúng ten_file
    assert dong_qr["Tên file ảnh gốc"] == "001_anh_qr.jpg"
    # Nguồn qr hiển thị QR
    assert dong_qr["Nguồn dữ liệu"] == "QR"
    # Đọc dòng dữ liệu sheet Cần xem lại
    dong_ocr = _doc_dong_theo_cot(wb_1["Cần xem lại"], 2)
    # Không có bảng ánh xạ thì dùng đúng ten_file
    assert dong_ocr["Tên file ảnh gốc"] == "002_anh_ocr.jpg"
    # Nguồn ocr hiển thị OCR
    assert dong_ocr["Nguồn dữ liệu"] == "OCR"
    # Nhiều lý do được nối bằng dấu chấm phẩy
    assert (
        dong_ocr["Lý do cần kiểm tra"]
        == "Lý do giả thứ nhất; Lý do giả thứ hai"
    )
    # Đọc dòng dữ liệu sheet Chưa rõ
    dong_tay = _doc_dong_theo_cot(wb_1["Chưa rõ"], 2)
    # Nguồn tay hiển thị Nhập tay
    assert dong_tay["Nguồn dữ liệu"] == "Nhập tay"
    # Không có lý do thì ô để trống
    assert dong_tay["Lý do cần kiểm tra"] in (None, "")
    # Đóng file lần 1
    wb_1.close()
    # Xuất lần 2: CÓ truyền bảng ánh xạ tên file tạm -> tên gốc
    bang_ten_goc = {"002_anh_ocr.jpg": "anh_that_can_xem_lai.jpg"}
    # Chỉ ánh xạ 1 file để kiểm tra cả nhánh fallback file không có trong bảng
    dich_2 = xuat_excel(
        [ban_ghi_qr],
        [ban_ghi_ocr],
        [ban_ghi_tay],
        duong_dan=tmp_path / "co_anh_xa.xlsx",
        bang_ten_goc=bang_ten_goc,
    )
    # Đọc file lần 2
    wb_2 = load_workbook(dich_2)
    # File có trong bảng ánh xạ thì dùng tên gốc
    assert (
        _doc_dong_theo_cot(wb_2["Cần xem lại"], 2)["Tên file ảnh gốc"]
        == "anh_that_can_xem_lai.jpg"
    )
    # File không có trong bảng ánh xạ thì vẫn dùng ten_file
    assert (
        _doc_dong_theo_cot(wb_2["Chắc chắn"], 2)["Tên file ảnh gốc"]
        == "001_anh_qr.jpg"
    )
    # Tương tự cho sheet Chưa rõ
    assert (
        _doc_dong_theo_cot(wb_2["Chưa rõ"], 2)["Tên file ảnh gốc"]
        == "003_anh_tay.png"
    )
    # Đóng file lần 2
    wb_2.close()


# G9.03: tiêu đề đậm nền xanh, tự điều rộng cột, cố định dòng, bộ lọc, tô nền
def test_g9_03_dinh_dang_tieu_de_bo_loc_do_rong_va_mau_nen(tmp_path):
    """Kiểm tra các thiết lập định dạng hiển thị trong file."""
    # Bản ghi có địa chỉ và lý do rất dài để thử giới hạn độ rộng cột
    ban_ghi_dai = _tao_ban_ghi_mau(
        ten_file="anh_dai.jpg",
        nguon="ocr",
        noi_thuong_tru="Địa chỉ giả rất dài " * 10,
        ly_do=[
            tao_ly_do("L06", "so_cccd", "Lý do giả rất dài " * 10),
        ],
    )
    # Xuất đủ 3 nhóm để kiểm tra màu nền
    dich = xuat_excel(
        [_tao_ban_ghi_mau(ten_file="anh_cc.jpg")],
        [ban_ghi_dai],
        [_tao_ban_ghi_mau(ten_file="anh_cr.png", nguon="tay")],
        duong_dan=tmp_path / "dinh_dang.xlsx",
    )
    # Đọc lại file
    wb = load_workbook(dich)
    # Kiểm tra định dạng chung cho cả 4 sheet
    for ten_sheet, so_cot in (
        ("Tổng hợp", 2),
        ("Chắc chắn", 17),
        ("Cần xem lại", 18),
        ("Chưa rõ", 18),
    ):
        # Lấy worksheet
        ws = wb[ten_sheet]
        # Ô tiêu đề đầu tiên
        o_tieu_de = ws.cell(row=1, column=1)
        # Chữ tiêu đề in đậm
        assert o_tieu_de.font.bold is True
        # Chữ tiêu đề màu trắng
        assert str(o_tieu_de.font.color.rgb).endswith("FFFFFF")
        # Nền tiêu đề là màu solid
        assert o_tieu_de.fill.fill_type == "solid"
        # Màu nền xanh 5B9BD5
        assert str(o_tieu_de.fill.fgColor.rgb).endswith("5B9BD5")
        # Cố định dòng đầu khi cuộn
        assert ws.freeze_panes == "A2"
        # Bộ lọc bao đúng vùng tiêu đề + dữ liệu
        vung_mong_doi = f"A1:{get_column_letter(so_cot)}{ws.max_row}"
        assert ws.auto_filter.ref == vung_mong_doi
        # Độ rộng từng cột nằm trong khoảng cho phép
        for cot in range(1, so_cot + 1):
            # Đọc độ rộng cột
            do_rong = ws.column_dimensions[get_column_letter(cot)].width
            # Có đặt độ rộng
            assert do_rong is not None
            # Không nhỏ hơn mức tối thiểu và không vượt quá mức tối đa
            assert DO_RONG_COT_TOI_THIEU <= do_rong <= DO_RONG_COT_TOI_DA
    # Kiểm tra cột dài ở sheet Cần xem lại bị giới hạn ở mức tối đa
    ws_can_xem_lai = wb["Cần xem lại"]
    # Lấy tiêu đề để tìm đúng số cột
    tieu_de_cxl = [o.value for o in ws_can_xem_lai[1]]
    # Cột Nơi thường trú
    cot_dia_chi = tieu_de_cxl.index("Nơi thường trú") + 1
    # Cột Lý do cần kiểm tra
    cot_ly_do = tieu_de_cxl.index("Lý do cần kiểm tra") + 1
    # Độ rộng cột địa chỉ dài chạm trần
    assert (
        ws_can_xem_lai.column_dimensions[get_column_letter(cot_dia_chi)].width
        == DO_RONG_COT_TOI_DA
    )
    # Độ rộng cột lý do dài chạm trần
    assert (
        ws_can_xem_lai.column_dimensions[get_column_letter(cot_ly_do)].width
        == DO_RONG_COT_TOI_DA
    )
    # Ô lý do bật xuống dòng cho dễ đọc
    assert ws_can_xem_lai.cell(row=2, column=cot_ly_do).alignment.wrap_text is True
    # Sheet Cần xem lại tô vàng nhạt toàn bộ dòng dữ liệu
    for cot in range(1, ws_can_xem_lai.max_column + 1):
        # Ô dữ liệu dòng 2
        o_du_lieu = ws_can_xem_lai.cell(row=2, column=cot)
        # Nền solid
        assert o_du_lieu.fill.fill_type == "solid"
        # Màu vàng nhạt FFF8E1
        assert str(o_du_lieu.fill.fgColor.rgb).endswith("FFF8E1")
        # Tiêu đề vẫn giữ nền xanh, không bị tô đè
        assert str(ws_can_xem_lai.cell(row=1, column=cot).fill.fgColor.rgb).endswith(
            "5B9BD5"
        )
    # Sheet Chưa rõ tô đỏ nhạt toàn bộ dòng dữ liệu
    ws_chua_ro = wb["Chưa rõ"]
    for cot in range(1, ws_chua_ro.max_column + 1):
        # Ô dữ liệu dòng 2
        o_du_lieu = ws_chua_ro.cell(row=2, column=cot)
        # Nền solid
        assert o_du_lieu.fill.fill_type == "solid"
        # Màu đỏ nhạt FDECEA
        assert str(o_du_lieu.fill.fgColor.rgb).endswith("FDECEA")
        # Tiêu đề vẫn giữ nền xanh
        assert str(ws_chua_ro.cell(row=1, column=cot).fill.fgColor.rgb).endswith(
            "5B9BD5"
        )
    # Sheet Chắc chắn không tô nền dữ liệu
    ws_chac_chan = wb["Chắc chắn"]
    # Ô dữ liệu đầu tiên không có màu nền solid
    assert ws_chac_chan.cell(row=2, column=1).fill.fill_type is None
    # Đóng workbook
    wb.close()


# G9.04: số CCCD và ngày tháng luôn là chuỗi, giữ số 0 đầu, đúng dd/mm/yyyy
def test_g9_04_so_cccd_va_ngay_la_van_ban_giu_nguyen_gia_tri(tmp_path):
    """Kiểm tra cột Số CCCD, Ngày sinh, Ngày cấp, Ngày hết hạn là text."""
    # Bản ghi giả có số CCCD bắt đầu bằng 0 và ngày dd/mm/yyyy
    ban_ghi = _tao_ban_ghi_mau(
        so_cccd="001090000001",
        ngay_sinh="15/03/1990",
        ngay_cap="01/01/2021",
        ngay_het_han="01/01/2031",
    )
    # Xuất vào file tạm
    dich = xuat_excel(
        [ban_ghi], [], [], duong_dan=tmp_path / "van_ban.xlsx"
    )
    # Đọc lại file thật
    wb = load_workbook(dich)
    # Lấy worksheet Chắc chắn
    ws = wb["Chắc chắn"]
    # Đọc dòng dữ liệu theo tên cột
    dong = _doc_dong_theo_cot(ws, 2)
    # Kiểm tra từng cột văn bản quan trọng
    for ten_cot, gia_tri_mong_doi in (
        ("Số CCCD", "001090000001"),
        ("Ngày sinh", "15/03/1990"),
        ("Ngày cấp", "01/01/2021"),
        ("Ngày hết hạn", "01/01/2031"),
    ):
        # Giá trị đọc lại còn nguyên chuỗi gốc
        assert dong[ten_cot] == gia_tri_mong_doi
        # Tìm ô theo tiêu đề để kiểm tra data_type và number_format
        tieu_de = [o.value for o in ws[1]]
        # Ô dữ liệu tương ứng
        o = ws.cell(row=2, column=tieu_de.index(ten_cot) + 1)
        # data_type "s" là chuỗi thật, không phải số
        assert o.data_type == "s"
        # Định dạng ô là văn bản "@"
        assert o.number_format == "@"
    # Số CCCD không bị đổi thành số khoa học
    assert "E+" not in str(dong["Số CCCD"]).upper()
    # Bản ghi có trường rỗng vẫn để ô trống và giữ định dạng văn bản
    ban_ghi_thieu = _tao_ban_ghi_mau(ngay_het_han=None)
    # Xuất bản ghi thiếu ngày hết hạn
    dich_2 = xuat_excel(
        [ban_ghi_thieu], [], [], duong_dan=tmp_path / "thieu_ngay.xlsx"
    )
    # Đọc lại file thứ hai
    wb_2 = load_workbook(dich_2)
    # Lấy worksheet Chắc chắn
    ws_2 = wb_2["Chắc chắn"]
    # Tiêu đề cột
    tieu_de_2 = [o.value for o in ws_2[1]]
    # Ô Ngày hết hạn của dòng dữ liệu
    o_trong = ws_2.cell(row=2, column=tieu_de_2.index("Ngày hết hạn") + 1)
    # Giá trị rỗng
    assert o_trong.value in (None, "")
    # Vẫn giữ định dạng văn bản "@"
    assert o_trong.number_format == "@"
    # Đóng các workbook
    wb.close()
    wb_2.close()


# G9.04: mọi ô dữ liệu ép kiểu chuỗi, chuỗi bắt đầu =, +, -, @ không thành công thức
def test_g9_04_moi_o_du_lieu_la_chuoi_khong_thanh_cong_thuc(tmp_path):
    """Kiểm tra đọc lại file: mọi ô dữ liệu có data_type chuỗi, giá trị nguyên vẹn."""
    # Bản ghi giả có nhiều giá trị bắt đầu bằng ký tự có thể bị hiểu là công thức
    ban_ghi = _tao_ban_ghi_mau(
        ten_file="=TEN_FILE()",
        so_cccd="001090000001",
        ho_ten="=1+1",
        que_quan="+84 123",
        noi_thuong_tru="-abc",
        ngay_cap="@ngay",
        nguon="ocr",
        ly_do=[
            tao_ly_do("L06", "so_cccd", "=SUM(1,2)"),
        ],
    )
    # Xuất cùng bản ghi thử vào cả 3 nhóm để kiểm tra mọi sheet đều xử lý như nhau
    dich = xuat_excel(
        [ban_ghi],
        [ban_ghi],
        [ban_ghi],
        duong_dan=tmp_path / "cong_thuc.xlsx",
    )
    # Đọc lại file thật
    wb = load_workbook(dich)
    # Kiểm tra mọi ô dữ liệu ở cả 3 sheet (bỏ qua dòng tiêu đề)
    for ten_sheet in ("Chắc chắn", "Cần xem lại", "Chưa rõ"):
        # Lấy worksheet
        ws = wb[ten_sheet]
        # Mỗi sheet phải có ít nhất 1 dòng dữ liệu thật để kiểm tra
        assert ws.max_row >= 2
        # Duyệt từng dòng dữ liệu
        for so_dong in range(2, ws.max_row + 1):
            # Duyệt từng cột
            for so_cot in range(1, ws.max_column + 1):
                # Lấy ô cần kiểm tra
                o = ws.cell(row=so_dong, column=so_cot)
                # Ô có dữ liệu phải là chuỗi thật (ô rỗng giữ định dạng văn bản)
                if o.value not in (None, ""):
                    assert o.data_type == "s"
                # Và có định dạng văn bản "@"
                assert o.number_format == "@"
        # Đọc dòng dữ liệu đầu tiên theo tên cột
        dong = _doc_dong_theo_cot(ws, 2)
        # Các chuỗi bắt đầu bằng =, +, -, @ còn nguyên, không bị đổi thành công thức
        assert dong["Họ và tên"] == "=1+1"
        # Chuỗi bắt đầu bằng dấu cộng còn nguyên
        assert dong["Quê quán"] == "+84 123"
        # Chuỗi bắt đầu bằng dấu trừ còn nguyên
        assert dong["Nơi thường trú"] == "-abc"
        # Chuỗi bắt đầu bằng dấu @ còn nguyên
        assert dong["Ngày cấp"] == "@ngay"
        # Tên file giả dạng công thức còn nguyên
        assert dong["Tên file ảnh gốc"] == "=TEN_FILE()"
        # Số CCCD vẫn giữ số 0 đầu
        assert dong["Số CCCD"] == "001090000001"
        # Lý do giả dạng công thức còn nguyên ở 2 sheet có cột lý do
        if ten_sheet in ("Cần xem lại", "Chưa rõ"):
            # Ô lý do giữ đúng chuỗi gốc
            assert dong["Lý do cần kiểm tra"] == "=SUM(1,2)"
    # Đóng workbook
    wb.close()


# Kiểm tra hàm nội bộ tạo workbook không ghi ra đĩa
def test_g9_01_tao_workbook_khong_can_ghi_dia():
    """Kiểm tra _tao_workbook trả về Workbook đủ 4 sheet trong bộ nhớ."""
    # Tạo workbook trực tiếp trong bộ nhớ
    wb = _tao_workbook([], [], [])
    # Đủ 4 sheet đúng thứ tự
    assert wb.sheetnames == DS_SHEET_MONG_DOI
    # Không cần đóng đĩa vì chưa lưu file
    assert wb["Tổng hợp"].cell(row=5, column=2).value == 0


# Kiểm tra ngoại lệ khi không ghi được file vẫn không để file tạm sót lại
def test_g9_01_loi_ghi_file_khong_de_file_tam(tmp_path):
    """Kiểm tra dọn file tạm khi đường dẫn đích không ghi được."""
    # Tạo một thư mục trùng tên với file đích để việc thay thế file chắc chắn lỗi
    dich_loi = tmp_path / "ket_qua.xlsx"
    # Tạo thư mục cùng tên để không thể ghi file
    dich_loi.mkdir()
    # Xuất vào đường dẫn lỗi phải ném ngoại lệ
    with pytest.raises(Exception):
        # Gọi hàm xuất với đường dẫn đang là thư mục
        xuat_excel([], [], [], duong_dan=dich_loi)
    # Không còn file tạm nào sót lại trong thư mục tạm
    assert list(tmp_path.glob("*.tam.xlsx")) == []


# Tên tiêu đề cột CSV đầy đủ theo đúng thứ tự đã chốt
TIEU_DE_COT_CSV_MONG_DOI = [
    "Nhóm",
    *DS_COT_DU_LIEU,
    "Tên file ảnh gốc",
    "Nguồn dữ liệu",
    "Lý do cần kiểm tra",
]


# G9.05: xuất CSV UTF-8-SIG (có BOM), dấu ;, đúng nội dung và giữ nguyên văn bản
def test_g9_05_xuat_csv_utf8_sig_dau_cham_phay_va_noi_dung(tmp_path):
    """Kiểm tra BOM, dấu phân cách, tiếng Việt, cột và ánh xạ tên file gốc."""
    # Bản ghi giả Chắc chắn nguồn QR
    ban_ghi_chac_chan = _tao_ban_ghi_mau(ten_file="001_anh_qr.jpg", nguon="qr")
    # Bản ghi giả Cần xem lại nguồn OCR có lý do chứa dấu chấm phẩy
    ban_ghi_can_xem_lai = _tao_ban_ghi_mau(
        ten_file="002_anh_ocr.jpg",
        nguon="ocr",
        trang_thai="can_xem_lai",
        ly_do=[
            tao_ly_do("L05", "ho_ten", "Lý do giả thứ nhất"),
            tao_ly_do("L12", None, "Lý do giả thứ hai; có chấm phẩy"),
        ],
    )
    # Bản ghi giả Chưa rõ nguồn nhập tay, không có lý do
    ban_ghi_chua_ro = _tao_ban_ghi_mau(
        ten_file="003_anh_tay.png",
        nguon="tay",
        trang_thai="chua_ro",
        ly_do=[],
    )
    # Xuất 3 bản ghi ra file CSV cụ thể trong thư mục tạm
    dich = xuat_csv(
        [ban_ghi_chac_chan, ban_ghi_can_xem_lai, ban_ghi_chua_ro],
        duong_dan=tmp_path / "ket_qua.csv",
        bang_ten_goc={"002_anh_ocr.jpg": "anh_goc_ocr.jpg"},
    )
    # Hàm trả về Path của file .csv đã tạo
    assert isinstance(dich, Path)
    # File tồn tại, đúng đuôi và không còn file tạm nào sót lại
    assert dich.exists() and dich.suffix == ".csv"
    assert list(tmp_path.iterdir()) == [dich]
    # Đọc bytes thật để kiểm tra BOM UTF-8 (EF BB BF) và xuống dòng CRLF
    du_lieu_tho = dich.read_bytes()
    assert du_lieu_tho[:3] == b"\xef\xbb\xbf"
    assert b"\r\n" in du_lieu_tho
    # Giải mã bằng utf-8-sig rồi đọc bằng csv với dấu phân cách chấm phẩy
    noi_dung = du_lieu_tho.decode("utf-8-sig")
    assert "Nhóm;Loại giấy tờ;Số CCCD;Họ và tên" in noi_dung
    # Đọc thành từng dòng theo tên cột để kiểm tra dễ hiểu
    doc_csv = csv.DictReader(io.StringIO(noi_dung), delimiter=";")
    assert doc_csv.fieldnames == TIEU_DE_COT_CSV_MONG_DOI
    cac_dong = list(doc_csv)
    # Đủ 3 dòng dữ liệu theo đúng thứ tự đầu vào
    assert len(cac_dong) == 3
    # Dòng Chắc chắn giữ số 0 đầu, ngày dd/mm/yyyy và để trống lý do
    dong_chac_chan = cac_dong[0]
    assert dong_chac_chan["Nhóm"] == "Chắc chắn"
    assert dong_chac_chan["Số CCCD"] == "001090000001"
    assert dong_chac_chan["Ngày sinh"] == "15/03/1990"
    assert dong_chac_chan["Tên file ảnh gốc"] == "001_anh_qr.jpg"
    assert dong_chac_chan["Nguồn dữ liệu"] == "QR"
    assert dong_chac_chan["Lý do cần kiểm tra"] in ("", None)
    # Dòng Cần xem lại dùng tên file gốc từ bảng ánh xạ
    dong_can_xem_lai = cac_dong[1]
    assert dong_can_xem_lai["Nhóm"] == "Cần xem lại"
    assert dong_can_xem_lai["Tên file ảnh gốc"] == "anh_goc_ocr.jpg"
    assert dong_can_xem_lai["Nguồn dữ liệu"] == "OCR"
    # Lý do nối bằng '; ' và dấu chấm phẩy bên trong được bọc nháy đúng chuẩn CSV
    assert (
        dong_can_xem_lai["Lý do cần kiểm tra"]
        == "Lý do giả thứ nhất; Lý do giả thứ hai; có chấm phẩy"
    )
    # Dòng Chưa rõ đúng nhóm, nguồn và không có lý do
    dong_chua_ro = cac_dong[2]
    assert dong_chua_ro["Nhóm"] == "Chưa rõ"
    assert dong_chua_ro["Nguồn dữ liệu"] == "Nhập tay"
    assert dong_chua_ro["Lý do cần kiểm tra"] in ("", None)


# G9.05: Excel tự đọc CSV có BOM đúng tiếng Việt và giữ nguyên cột
def test_g9_05_excel_doc_lai_csv_co_bom_tieng_viet(tmp_path):
    """Kiểm tra pandas đọc lại file CSV UTF-8-SIG mà không lỗi font."""
    # Xuất 1 bản ghi tiếng Việt có dấu ra file CSV
    dich = xuat_csv(
        [_tao_ban_ghi_mau(ho_ten="Nguyễn Văn Ánh", que_quan="Thừa Thiên Huế")],
        duong_dan=tmp_path / "tieng_viet.csv",
    )
    # Đọc lại bằng pandas với đúng encoding và dấu phân cách
    khung = pd.read_csv(dich, encoding="utf-8-sig", sep=";", dtype=str)
    # Tên cột giữ nguyên tiếng Việt
    assert list(khung.columns) == TIEU_DE_COT_CSV_MONG_DOI
    # Giá trị tiếng Việt có dấu còn nguyên, không bị thay ký tự lạ
    assert khung.loc[0, "Họ và tên"] == "Nguyễn Văn Ánh"
    assert khung.loc[0, "Quê quán"] == "Thừa Thiên Huế"
    # Số CCCD vẫn giữ đủ 12 chữ số kể cả số 0 đầu
    assert khung.loc[0, "Số CCCD"] == "001090000001"


# G9.05: mặc định ghi trong output/ với tên ket_qua_YYYYMMDD_HHMMSS.csv, không ghi đè
def test_g9_05_csv_mac_dinh_trong_output_va_khong_ghi_de(tmp_path, monkeypatch):
    """Kiểm tra đường dẫn/tên mặc định và hậu tố khi trùng giây."""
    # Giả lập đồng hồ đứng yên để hai lần xuất trùng mốc thời gian
    class _DongHoGia:
        # Trả về mốc thời gian cố định
        @staticmethod
        def now():
            # Mốc giả ngày 21/12/2026 giờ 15:30:00
            return datetime(2026, 12, 21, 15, 30, 0)

    # Thay datetime trong module exporter bằng đồng hồ giả
    monkeypatch.setattr(exporter, "datetime", _DongHoGia)
    # Chuyển thư mục làm việc hiện tại sang thư mục tạm của pytest
    monkeypatch.chdir(tmp_path)
    # Xuất rỗng lần 1 và lần 2 không truyền đường dẫn
    file_1 = xuat_csv([])
    file_2 = xuat_csv([], ten_nhom_mac_dinh="Chắc chắn")
    # Cả hai nằm trong thư mục output/ của thư mục làm việc hiện tại
    assert file_1.parent == tmp_path / "output"
    assert file_2.parent == tmp_path / "output"
    # Tên đúng mẫu ket_qua_YYYYMMDD_HHMMSS.csv và không ghi đè
    assert file_1.name == "ket_qua_20261221_153000.csv"
    assert file_2.name == "ket_qua_20261221_153000_2.csv"
    # Cả hai file tồn tại thật
    assert file_1.exists() and file_2.exists()
    # File rỗng vẫn có BOM, đúng dòng tiêu đề và không có dòng dữ liệu
    du_lieu_tho = file_1.read_bytes()
    assert du_lieu_tho[:3] == b"\xef\xbb\xbf"
    cac_dong = list(
        csv.reader(io.StringIO(du_lieu_tho.decode("utf-8-sig")), delimiter=";")
    )
    assert cac_dong == [TIEU_DE_COT_CSV_MONG_DOI]
    # Không tạo file nào ngoài thư mục output/ trong thư mục tạm
    assert [p.name for p in tmp_path.iterdir()] == ["output"]


# G9.05: ô bắt đầu bằng =, +, -, @ được thêm một dấu cách, không thêm dấu nháy
def test_g9_05_csv_them_dau_cach_cho_bon_ky_tu_cong_thuc(tmp_path):
    """Kiểm tra chống hiểu nhầm công thức cho cả 4 ký tự =, +, -, @."""
    # Bản ghi giả đặt 4 ký tự công thức vào các cột khác nhau
    ban_ghi = _tao_ban_ghi_mau(
        ten_file="=TEN_FILE()",
        so_cccd="001090000001",
        ho_ten="=1+1",
        que_quan="+84 123",
        noi_thuong_tru="-abc",
        ngay_cap="@ngay",
        nguon="ocr",
        trang_thai="can_xem_lai",
        ly_do=[tao_ly_do("L06", "so_cccd", "=SUM(1,2)")],
    )
    # Xuất ra file CSV tạm để đọc lại bằng csv chuẩn
    dich = xuat_csv([ban_ghi], duong_dan=tmp_path / "cong_thuc.csv")
    # Đọc lại nội dung bằng utf-8-sig và dấu ;
    noi_dung = dich.read_bytes().decode("utf-8-sig")
    doc_csv = csv.DictReader(io.StringIO(noi_dung), delimiter=";")
    cac_dong = list(doc_csv)
    assert len(cac_dong) == 1
    dong = cac_dong[0]
    # Mỗi ô bắt đầu bằng ký tự công thức được thêm đúng một dấu cách ở đầu
    assert dong["Họ và tên"] == " =1+1"
    assert dong["Quê quán"] == " +84 123"
    assert dong["Nơi thường trú"] == " -abc"
    assert dong["Ngày cấp"] == " @ngay"
    assert dong["Tên file ảnh gốc"] == " =TEN_FILE()"
    assert dong["Lý do cần kiểm tra"] == " =SUM(1,2)"
    # Không thêm dấu nháy đơn vào giá trị
    assert "'" not in dong["Họ và tên"]
    # Ô bình thường vẫn giữ nguyên, số CCCD không bị thêm dấu cách
    assert dong["Số CCCD"] == "001090000001"
    assert dong["Ngày sinh"] == "15/03/1990"
    assert dong["Ngày hết hạn"] == "01/01/2031"
    assert dong["Nhóm"] == "Cần xem lại"


# G9.05: nhận cả dict, bỏ qua phần tử sai kiểu, dùng được tên nhóm mặc định
def test_g9_05_csv_nhan_dict_bo_qua_phan_tu_la_va_ten_nhom_mac_dinh():
    """Kiểm tra đầu vào linh hoạt và cột Nhóm khi bản ghi thiếu trạng thái."""
    # Dict hợp lệ thiếu trạng thái, một BanGhi hợp lệ và hai phần tử rác
    du_lieu = tao_bytes_csv(
        [
            {"ten_file": "anh_dict.jpg", "ho_ten": "Nguyễn Văn An"},
            None,
            "phan_tu_rac",
            _tao_ban_ghi_mau(ten_file="anh_that.jpg"),
        ],
        ten_nhom_mac_dinh="Nhóm mặc định",
    )
    # Đọc lại đủ 2 dòng hợp lệ
    cac_dong = list(
        csv.DictReader(
            io.StringIO(du_lieu.decode("utf-8-sig")), delimiter=";"
        )
    )
    assert len(cac_dong) == 2
    # Bản ghi thiếu trạng thái dùng tên nhóm mặc định do nơi gọi truyền vào
    assert cac_dong[0]["Nhóm"] == "Nhóm mặc định"
    assert cac_dong[0]["Họ và tên"] == "Nguyễn Văn An"
    # Bản ghi có trạng thái hợp lệ vẫn lấy đúng tên nhóm chuẩn
    assert cac_dong[1]["Nhóm"] == "Chắc chắn"
    assert cac_dong[1]["Tên file ảnh gốc"] == "anh_that.jpg"


# G9.05: lỗi ghi file CSV vẫn dọn file tạm, không để lại file rác
def test_g9_05_loi_ghi_csv_van_don_file_tam(tmp_path):
    """Kiểm tra dọn file tạm CSV khi đường dẫn đích không ghi được."""
    # Tạo thư mục trùng tên file đích để thao tác thay thế chắc chắn lỗi
    dich_loi = tmp_path / "ket_qua.csv"
    dich_loi.mkdir()
    # Xuất vào đường dẫn lỗi phải ném ngoại lệ
    with pytest.raises(Exception):
        xuat_csv([], duong_dan=dich_loi)
    # Không còn file tạm CSV nào sót lại
    assert list(tmp_path.glob("*.tam.csv")) == []


# G9.06: tạo bytes Excel trong bộ nhớ, đủ 4 sheet và không ghi đĩa
def test_g9_06_tao_bytes_excel_trong_bo_nho_du_4_sheet():
    """Kiểm tra nút tải Excel có nội dung .xlsx hợp lệ mà không cần file tạm."""
    # Xuất 1 bản ghi giả kèm bảng ánh xạ tên gốc
    du_lieu = tao_bytes_excel(
        [_tao_ban_ghi_mau()],
        [],
        [],
        bang_ten_goc={"anh_gia.jpg": "anh_goc_mau.jpg"},
    )
    # Trả về bytes và có chữ ký ZIP của file .xlsx
    assert isinstance(du_lieu, bytes)
    assert du_lieu[:2] == b"PK"
    # Mở lại trực tiếp từ bộ nhớ để kiểm tra cấu trúc
    wb = load_workbook(io.BytesIO(du_lieu))
    assert wb.sheetnames == DS_SHEET_MONG_DOI
    # Tên file gốc được ánh xạ đúng như khi xuất Excel ra đĩa
    assert (
        _doc_dong_theo_cot(wb["Chắc chắn"], 2)["Tên file ảnh gốc"]
        == "anh_goc_mau.jpg"
    )
    wb.close()
