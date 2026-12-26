# -*- coding: utf-8 -*-
"""Kiểm thử tách chuỗi QR và chuyển ngày cho G10.02 bằng pytest.

Phạm vi: tach_chuoi_qr, chuyen_ngay trong core/qr_reader.py theo
docs/HUONG_DAN_G3.md (G3.05-G3.06) và docs/CLASSIFICATION_RULES.md.
Có đủ ca thiếu trường, thừa trường, ký tự lạ, chuỗi rỗng và dữ liệu giả.

Chỉ dùng dữ liệu giả; không đọc ảnh, không gọi mạng, không sửa file code.

Lưu ý L08: quy ước ý nghĩa các chữ số trong số CCCD chưa được xác minh với
văn bản chính thức.

Cách chạy thử (tại thư mục gốc dự án):
    .\\venv\\Scripts\\python.exe -X utf8 -m pytest -q tests\\test_qr.py

Kết quả mong đợi: 28 passed.
"""

# Hai hàm cần kiểm thử trong core/qr_reader.py (G3.05-G3.06)
from core.qr_reader import chuyen_ngay, tach_chuoi_qr

# Chuỗi QR CCCD giả hợp lệ gồm đúng 7 phần tử, ô số CMND cũ để trống
QR_HOP_LE = "001090000001||Nguyễn Văn An|15031990|Nam|Số 1 đường Mẫu, Hà Nội|01012021"

# Dictionary mong đợi của QR_HOP_LE: chỉ 6 trường, không có số CMND cũ
KET_QUA_QR_HOP_LE = {
    "so_cccd": "001090000001",
    "ho_ten": "Nguyễn Văn An",
    "ngay_sinh": "15031990",
    "gioi_tinh": "Nam",
    "noi_thuong_tru": "Số 1 đường Mẫu, Hà Nội",
    "ngay_cap": "01012021",
}


# ======================= tach_chuoi_qr =======================

# Ca đúng: chuỗi đủ 7 phần tử ánh xạ đúng 6 trường và bỏ số CMND cũ
def test_tach_chuoi_qr_du_7_phan_tu_anh_xa_dung_6_truong():
    """Chuỗi QR hợp lệ phải trả đủ 6 khóa đúng giá trị, lý do None."""
    # Gọi hàm tách chuỗi QR với chuỗi mẫu hợp lệ
    ket_qua, ly_do = tach_chuoi_qr(QR_HOP_LE)
    # Dictionary trả về phải đúng 6 trường và đúng giá trị mong đợi
    assert ket_qua == KET_QUA_QR_HOP_LE
    # Chỉ có đúng 6 khóa, không đưa số CMND cũ vào kết quả
    assert len(ket_qua) == 6
    # Thành công thì không có lý do lỗi
    assert ly_do is None


# Ca đúng: số CMND cũ có dữ liệu vẫn bị bỏ, không lẫn vào trường nào
def test_tach_chuoi_qr_bo_so_cmnd_cu_khong_dua_vao_ket_qua():
    """Phần tử thứ 2 là số CMND cũ nên phải bị bỏ khỏi dictionary kết quả."""
    # Chuỗi giả có số CMND cũ 9 chữ số ở phần tử thứ 2
    chuoi = "001090000001|123456789|Nguyễn Văn An|15031990|Nam|Hà Nội|01012021"
    # Gọi hàm tách chuỗi QR
    ket_qua, ly_do = tach_chuoi_qr(chuoi)
    # Số CMND cũ không được xuất hiện trong bất kỳ trường nào của kết quả
    assert "123456789" not in ket_qua.values()
    # Các trường còn lại vẫn ánh xạ đúng vị trí
    assert ket_qua["ho_ten"] == "Nguyễn Văn An"
    # Thành công thì không có lý do lỗi
    assert ly_do is None


# Ca biên: khoảng trắng/xuống dòng hai đầu từng phần tử bị cắt bỏ
def test_tach_chuoi_qr_cat_khoang_trang_xuong_dong_hai_dau():
    """Mỗi phần tử được strip khoảng trắng, tab, xuống dòng trước khi trả."""
    # Chuỗi giả thêm khoảng trắng, tab, xuống dòng quanh từng phần tử
    chuoi = (
        " 001090000001 |\n|  Nguyễn Văn An \n| 15031990 | Nam |"
        "  Số 1 đường Mẫu, Hà Nội\t| 01012021 "
    )
    # Gọi hàm tách chuỗi QR
    ket_qua, ly_do = tach_chuoi_qr(chuoi)
    # Sau khi cắt khoảng trắng, kết quả phải bằng bộ dữ liệu chuẩn
    assert ket_qua == KET_QUA_QR_HOP_LE
    # Thành công thì không có lý do lỗi
    assert ly_do is None


# Ca biên: các ô trống (kể cả ô CMND cũ) đổi thành None, không báo lỗi
def test_tach_chuoi_qr_o_trong_doi_thanh_none_khong_bao_loi():
    """Ô trống sau khi cắt khoảng trắng phải thành None để bước sau sinh L01."""
    # Chuỗi giả để trống ô CMND cũ, ngày sinh và nơi thường trú
    chuoi = "001090000001||Nguyễn Văn An||Nam||01012021"
    # Gọi hàm tách chuỗi QR
    ket_qua, ly_do = tach_chuoi_qr(chuoi)
    # Hai ô trống phải thành None
    assert ket_qua["ngay_sinh"] is None
    # Ô nơi thường trú cũng phải thành None
    assert ket_qua["noi_thuong_tru"] is None
    # Các trường có dữ liệu vẫn giữ nguyên
    assert ket_qua["ho_ten"] == "Nguyễn Văn An"
    # Không báo lỗi vì đúng cấu trúc 7 phần tử
    assert ly_do is None


# Ca biên: chuỗi chỉ gồm 6 dấu | tạo đúng 7 phần tử rỗng
def test_tach_chuoi_qr_toan_dau_phan_cach_tra_dict_toan_none():
    """Chuỗi '||||||' có đúng 7 phần tử rỗng nên trả dict 6 khóa đều None."""
    # Gọi hàm tách chuỗi QR với chuỗi gồm 6 dấu phân cách
    ket_qua, ly_do = tach_chuoi_qr("||||||")
    # Mọi trường trong kết quả đều là None
    assert ket_qua == {
        "so_cccd": None,
        "ho_ten": None,
        "ngay_sinh": None,
        "gioi_tinh": None,
        "noi_thuong_tru": None,
        "ngay_cap": None,
    }
    # Không báo lỗi cấu trúc vì vẫn đủ 7 phần tử
    assert ly_do is None


# Ca thiếu trường: chỉ có 6 phần tử thì báo lỗi nêu số phần tử hiện có
def test_tach_chuoi_qr_thieu_truong_6_phan_tu_bao_loi():
    """Chuỗi QR thiếu 1 trường (6 phần tử) phải trả lỗi cấu trúc rõ ràng."""
    # Chuỗi giả chỉ có 6 phần tử (bỏ mất ngày cấp)
    chuoi = "001090000001||Nguyễn Văn An|15031990|Nam|Hà Nội"
    # Gọi hàm tách chuỗi QR
    ket_qua, ly_do = tach_chuoi_qr(chuoi)
    # Không trả dữ liệu khi sai cấu trúc
    assert ket_qua is None
    # Lý do nêu đúng số phần tử hiện có là 6
    assert ly_do == "Chuỗi QR phải có đúng 7 phần tử (hiện có 6)"


# Ca thừa trường: có 8 phần tử thì báo lỗi nêu số phần tử hiện có
def test_tach_chuoi_qr_thua_truong_8_phan_tu_bao_loi():
    """Chuỗi QR thừa 1 trường (8 phần tử) phải trả lỗi cấu trúc rõ ràng."""
    # Nối thêm một phần tử vào cuối chuỗi hợp lệ để có 8 phần tử
    chuoi = QR_HOP_LE + "|01012030"
    # Gọi hàm tách chuỗi QR
    ket_qua, ly_do = tach_chuoi_qr(chuoi)
    # Không trả dữ liệu khi sai cấu trúc
    assert ket_qua is None
    # Lý do nêu đúng số phần tử hiện có là 8
    assert ly_do == "Chuỗi QR phải có đúng 7 phần tử (hiện có 8)"


# Ca ký tự lạ: hàm chỉ kiểm tra cấu trúc nên giữ nguyên ký tự lạ trong dữ liệu
def test_tach_chuoi_qr_ky_tu_la_duoc_giu_nguyen_vi_chi_kiem_tra_cau_truc():
    """Ký tự lạ trong từng trường không bị sửa hay từ chối ở bước tách chuỗi."""
    # Chuỗi giả cố tình chứa ký tự lạ trong nhiều trường dữ liệu
    chuoi = "001090000001||Nguyễn Văn @An #1|15-03-1990|Nam?|Số 1 / Đường ?|01012021!"
    # Gọi hàm tách chuỗi QR
    ket_qua, ly_do = tach_chuoi_qr(chuoi)
    # Ký tự lạ được giữ nguyên để bước kiểm tra sau xử lý
    assert ket_qua["ho_ten"] == "Nguyễn Văn @An #1"
    # Trường ngày sinh có gạch ngang vẫn được giữ nguyên
    assert ket_qua["ngay_sinh"] == "15-03-1990"
    # Thành công vì đúng 7 phần tử
    assert ly_do is None


# Ca ký tự lạ: dấu | nằm trong dữ liệu làm tách thừa phần tử
def test_tach_chuoi_qr_ky_tu_phan_cach_trong_truong_lam_thua_phan_tu():
    """Dấu | vốn là ký tự phân cách nên nếu nằm trong họ tên sẽ làm thừa phần tử."""
    # Họ tên giả cố tình chứa thêm một dấu |
    chuoi = "001090000001||Nguyễn | Văn An|15031990|Nam|Hà Nội|01012021"
    # Gọi hàm tách chuỗi QR
    ket_qua, ly_do = tach_chuoi_qr(chuoi)
    # Không trả dữ liệu vì chuỗi bị tách thành 8 phần tử
    assert ket_qua is None
    # Lý do nêu đúng số phần tử hiện có là 8
    assert ly_do == "Chuỗi QR phải có đúng 7 phần tử (hiện có 8)"


# Ca chuỗi rỗng: chuỗi "" báo lỗi "Chuỗi QR rỗng"
def test_tach_chuoi_qr_chuoi_rong_bao_loi():
    """Chuỗi QR rỗng không có gì để tách nên báo lỗi có kiểm soát."""
    # Gọi hàm tách chuỗi QR với chuỗi rỗng
    ket_qua, ly_do = tach_chuoi_qr("")
    # Không có dữ liệu trả về
    assert ket_qua is None
    # Lý do đúng câu quy định cho chuỗi rỗng
    assert ly_do == "Chuỗi QR rỗng"


# Ca chuỗi rỗng: chuỗi toàn khoảng trắng/tab/xuống dòng cũng coi là rỗng
def test_tach_chuoi_qr_toan_khoang_trang_bao_loi():
    """Chuỗi chỉ gồm khoảng trắng, tab, xuống dòng cũng bị coi là rỗng."""
    # Gọi hàm tách chuỗi QR với chuỗi toàn khoảng trắng
    ket_qua, ly_do = tach_chuoi_qr(" \t\n ")
    # Không có dữ liệu trả về
    assert ket_qua is None
    # Lý do đúng câu quy định cho chuỗi rỗng
    assert ly_do == "Chuỗi QR rỗng"


# Ca lạ: đầu vào None không phải chuỗi, không được làm sập
def test_tach_chuoi_qr_none_bao_loi_khong_sap():
    """Đầu vào None bị từ chối bằng câu lý do quy định, không ném lỗi."""
    # Gọi hàm tách chuỗi QR với None
    ket_qua, ly_do = tach_chuoi_qr(None)
    # Không có dữ liệu trả về
    assert ket_qua is None
    # Lý do đúng câu quy định cho dữ liệu không phải chuỗi
    assert ly_do == "Dữ liệu QR không phải chuỗi"


# Ca lạ: đầu vào kiểu số nguyên không phải chuỗi, không được làm sập
def test_tach_chuoi_qr_khong_phai_chuoi_bao_loi_khong_sap():
    """Đầu vào kiểu số nguyên bị từ chối bằng câu lý do quy định."""
    # Gọi hàm tách chuỗi QR với số nguyên
    ket_qua, ly_do = tach_chuoi_qr(123456)
    # Không có dữ liệu trả về
    assert ket_qua is None
    # Lý do đúng câu quy định cho dữ liệu không phải chuỗi
    assert ly_do == "Dữ liệu QR không phải chuỗi"


# ======================= chuyen_ngay =======================

# Ca đúng: chuỗi 8 chữ số ddmmyyyy đổi sang dd/mm/yyyy
def test_chuyen_ngay_hop_le_ddmmyyyy_sang_dd_mm_yyyy():
    """Ngày 15031990 phải đổi thành 15/03/1990."""
    # Gọi hàm chuyển ngày
    ket_qua, ly_do = chuyen_ngay("15031990")
    # Kết quả đúng định dạng dd/mm/yyyy
    assert ket_qua == "15/03/1990"
    # Hợp lệ thì không có lý do lỗi
    assert ly_do is None


# Ca đúng: ngày nhuận 29/02 của năm nhuận được chấp nhận
def test_chuyen_ngay_nam_nhuan_29_02_hop_le():
    """Chuỗi 29021996 là ngày có thật vì 1996 là năm nhuận."""
    # Gọi hàm chuyển ngày
    ket_qua, ly_do = chuyen_ngay("29021996")
    # Kết quả đúng định dạng dd/mm/yyyy
    assert ket_qua == "29/02/1996"
    # Hợp lệ thì không có lý do lỗi
    assert ly_do is None


# Ca biên: khoảng trắng/xuống dòng hai đầu được bỏ trước khi kiểm tra
def test_chuyen_ngay_co_khoang_trang_hai_dau_van_hop_le():
    """Chuỗi ngày có khoảng trắng, xuống dòng hai đầu vẫn đổi đúng."""
    # Gọi hàm chuyển ngày với khoảng trắng thừa hai đầu
    ket_qua, ly_do = chuyen_ngay(" 15031990 \n")
    # Kết quả đúng định dạng dd/mm/yyyy
    assert ket_qua == "15/03/1990"
    # Hợp lệ thì không có lý do lỗi
    assert ly_do is None


# Ca sai: ngày 31/02 không tồn tại
def test_chuyen_ngay_khong_ton_tai_31_02_bao_loi():
    """Chuỗi 31022000 bị coi là ngày không tồn tại."""
    # Gọi hàm chuyển ngày
    ket_qua, ly_do = chuyen_ngay("31022000")
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do đúng câu quy định
    assert ly_do == "Ngày không tồn tại"


# Ca sai: ngày 29/02 của năm không nhuận không tồn tại
def test_chuyen_ngay_khong_ton_tai_29_02_nam_khong_nhuan_bao_loi():
    """Chuỗi 29022023 bị coi là ngày không tồn tại vì 2023 không nhuận."""
    # Gọi hàm chuyển ngày
    ket_qua, ly_do = chuyen_ngay("29022023")
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do đúng câu quy định
    assert ly_do == "Ngày không tồn tại"


# Ca sai: chuỗi 00000000 không phải ngày có thật
def test_chuyen_ngay_00000000_bao_khong_ton_tai():
    """Chuỗi 00000000 đủ 8 chữ số nhưng không phải ngày có thật."""
    # Gọi hàm chuyển ngày
    ket_qua, ly_do = chuyen_ngay("00000000")
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do đúng câu quy định
    assert ly_do == "Ngày không tồn tại"


# Ca sai: tháng 13 không tồn tại
def test_chuyen_ngay_thang_13_bao_khong_ton_tai():
    """Chuỗi 15131990 có tháng 13 nên không tồn tại trong lịch."""
    # Gọi hàm chuyển ngày
    ket_qua, ly_do = chuyen_ngay("15131990")
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do đúng câu quy định
    assert ly_do == "Ngày không tồn tại"


# Ca sai: thiếu ký tự (7 chữ số) thì báo rõ số ký tự hiện có
def test_chuyen_ngay_thieu_ky_tu_7_bao_loi():
    """Chuỗi 7 chữ số không đủ 8 chữ số để chuyển ngày."""
    # Gọi hàm chuyển ngày với 7 ký tự
    ket_qua, ly_do = chuyen_ngay("1503199")
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do nêu đúng số ký tự hiện có là 7
    assert ly_do == "Ngày phải có đủ 8 chữ số (hiện có 7 ký tự)"


# Ca sai: thừa ký tự (9 chữ số) thì báo rõ số ký tự hiện có
def test_chuyen_ngay_thua_ky_tu_9_bao_loi():
    """Chuỗi 9 chữ số không đủ điều kiện đúng 8 ký tự."""
    # Gọi hàm chuyển ngày với 9 ký tự
    ket_qua, ly_do = chuyen_ngay("150319900")
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do nêu đúng số ký tự hiện có là 9
    assert ly_do == "Ngày phải có đủ 8 chữ số (hiện có 9 ký tự)"


# Ca sai: có chữ cái trong chuỗi ngày
def test_chuyen_ngay_co_chu_cai_bao_loi():
    """Chuỗi abcd1234 đủ 8 ký tự nhưng không phải toàn chữ số."""
    # Gọi hàm chuyển ngày
    ket_qua, ly_do = chuyen_ngay("abcd1234")
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do đúng câu quy định cho ký tự không phải số
    assert ly_do == "Ngày phải gồm toàn chữ số"


# Ca ký tự lạ: đủ 8 ký tự nhưng có dấu gạch ngang thay vì toàn chữ số
def test_chuyen_ngay_co_dau_gach_8_ky_tu_bao_loi():
    """Chuỗi 15-03-90 dài 8 ký tự nhưng chứa dấu gạch ngang nên bị từ chối."""
    # Gọi hàm chuyển ngày với chuỗi có dấu gạch ngang
    ket_qua, ly_do = chuyen_ngay("15-03-90")
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do đúng câu quy định cho ký tự không phải số
    assert ly_do == "Ngày phải gồm toàn chữ số"


# Ca lạ: chữ số Unicode không được nhận (chỉ nhận chữ số ASCII 0-9)
def test_chuyen_ngay_chu_so_unicode_bi_tu_choi():
    """Chữ số Unicode (Ả Rập, full-width) bị từ chối dù nhìn giống chữ số."""
    # Danh sách chuỗi 8 chữ số Unicode: Ả Rập biểu diễn 15/03/1990 và full-width
    cac_chuoi_unicode = ("١٥٠٣١٩٩٠", "１５０３１９９０")
    # Kiểm tra lần lượt từng chuỗi Unicode
    for chuoi in cac_chuoi_unicode:
        # Gọi hàm chuyển ngày
        ket_qua, ly_do = chuyen_ngay(chuoi)
        # Không đổi được ngày nên trả None
        assert ket_qua is None
        # Lý do đúng câu quy định cho ký tự không phải chữ số ASCII
        assert ly_do == "Ngày phải gồm toàn chữ số"


# Ca biên: None là ngày để trống, không coi là lỗi
def test_chuyen_ngay_none_tra_none_khong_bao_loi():
    """Ngày để trống (None) trả (None, None) để bước sau tự xử lý."""
    # Gọi hàm chuyển ngày với None
    ket_qua, ly_do = chuyen_ngay(None)
    # Không có ngày và cũng không có lý do lỗi
    assert ket_qua is None
    # Không coi là lỗi
    assert ly_do is None


# Ca biên: chuỗi rỗng hoặc toàn khoảng trắng là ngày để trống, không lỗi
def test_chuyen_ngay_rong_hoac_toan_khoang_trang_tra_none_khong_bao_loi():
    """Chuỗi rỗng/toàn khoảng trắng trả (None, None), không báo lỗi."""
    # Kiểm tra chuỗi rỗng và chuỗi toàn khoảng trắng/tab
    for chuoi in ("", "   \t"):
        # Gọi hàm chuyển ngày
        ket_qua, ly_do = chuyen_ngay(chuoi)
        # Không có ngày và không có lý do lỗi
        assert ket_qua is None
        # Không coi là lỗi
        assert ly_do is None


# Ca lạ: đầu vào không phải chuỗi, không được làm sập chương trình
def test_chuyen_ngay_khong_phai_chuoi_bao_loi_khong_sap():
    """Ngày kiểu số nguyên bị từ chối bằng câu lý do quy định."""
    # Gọi hàm chuyển ngày với số nguyên 15031990
    ket_qua, ly_do = chuyen_ngay(15031990)
    # Không đổi được ngày nên trả None
    assert ket_qua is None
    # Lý do đúng câu quy định cho dữ liệu không phải chuỗi
    assert ly_do == "Ngày không phải chuỗi"
