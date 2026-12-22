# -*- coding: utf-8 -*-
"""Chạy thử đọc QR hàng loạt trên các nhóm ảnh mẫu và đối chiếu với labels.csv (G3.08).

Mục đích:
- Chạy doc_cccd_tu_qr() cho mọi ảnh trong 3 nhóm: co_qr, nghieng, khong_qr.
- In bảng cho biết ảnh nào đọc được / không đọc được.
- Nếu có data/samples/labels.csv thì so từng trường QR với đáp án và chỉ in
  "khớp" hoặc "lệch: tên trường" (KHÔNG in giá trị số CCCD, họ tên, ngày sinh...).
- In tỉ lệ đọc được và tỉ lệ đọc đúng hoàn toàn theo từng nhóm rồi mới in tổng.
- Nhóm khong_qr kỳ vọng KHÔNG đọc được; nếu đọc được là dấu hiệu đọc nhầm mã lạ.

Quy tắc bảo mật: script chỉ in tên file, trạng thái đọc, tên trường lệch (nếu có),
lý do lỗi kỹ thuật và các tỉ lệ; tuyệt đối không in nội dung QR hay giá trị dữ liệu.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 scripts\\thu_qr_hang_loat.py

Kết quả mong đợi (với bộ ảnh mẫu giả hiện có):
- Nhóm co_qr: đọc được 4/4, khớp nhãn hoàn toàn 4/4.
- Nhóm nghieng: đọc được 4/4, khớp nhãn hoàn toàn 4/4.
- Nhóm khong_qr: đọc được 0/4 (không đọc nhầm).
- Tổng: đọc được 8/12 ảnh; tỉ lệ đọc đúng hoàn toàn trên ảnh đọc được có nhãn là 8/8 (100.0%).
"""

import csv
import sys
from pathlib import Path

# Thư mục gốc dự án là thư mục cha của thư mục scripts/
GOC_DU_AN = Path(__file__).resolve().parent.parent

# Thêm thư mục gốc dự án vào sys.path để chạy trực tiếp file này vẫn import được core
if str(GOC_DU_AN) not in sys.path:
    # Chèn vào đầu danh sách đường dẫn tìm module
    sys.path.insert(0, str(GOC_DU_AN))

# Import hàm đọc CCCD từ QR (đã có sẵn từ G3.07, không sửa code lõi)
from core.qr_reader import doc_cccd_tu_qr

# Thư mục chứa toàn bộ ảnh mẫu giả
THU_MUC_MAU = GOC_DU_AN / "data" / "samples"

# Đường dẫn file nhãn đáp án của bộ ảnh mẫu
DUONG_DAN_NHAN = THU_MUC_MAU / "labels.csv"

# Các nhóm ảnh cần chạy thử (co_qr, nghieng có QR; khong_qr không có QR)
CAC_NHOM = ("co_qr", "nghieng", "khong_qr")

# Các đuôi file ảnh được hỗ trợ ở bản đầu
DUOI_ANH = (".jpg", ".jpeg", ".png")

# 6 trường mà QR CCCD trả về, dùng để đối chiếu với labels.csv
TRUONG_DOI_CHIEU = (
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "noi_thuong_tru",
    "ngay_cap",
)


# Hàm phụ trợ: chuẩn hóa tên file để tra cứu trong labels.csv
def _chuan_hoa_ten_file(ten_file):
    """Đổi tên file về dạng thống nhất (dấu /, bỏ khoảng trắng và ./ ở đầu)."""
    # Đổi sang chuỗi, bỏ khoảng trắng hai đầu và thay dấu \ thành /
    ten = str(ten_file).strip().replace("\\", "/")
    # Bỏ tiền tố "./" nếu có để tên file luôn bắt đầu bằng tên nhóm
    if ten.startswith("./"):
        # Cắt 2 ký tự đầu
        ten = ten[2:]
    # Trả về tên file đã chuẩn hóa
    return ten


# Hàm phụ trợ: định dạng một tỉ lệ dạng "phần/tổng (xx.x%)"
def _ti_le(phan, tong):
    """Trả về chuỗi tỉ lệ; nếu tổng = 0 thì trả 0.0% để không chia cho 0."""
    # Nếu không có ảnh nào thì tỉ lệ bằng 0
    if tong <= 0:
        # Trả chuỗi 0/0 (0.0%)
        return "0/0 (0.0%)"
    # Tính phần trăm, 1 chữ số thập phân
    phan_tram = 100.0 * phan / tong
    # Ghép chuỗi dễ đọc
    return f"{phan}/{tong} ({phan_tram:.1f}%)"


# Hàm đọc file labels.csv thành dictionary để tra cứu theo tên file
def doc_nhan(duong_dan_nhan=DUONG_DAN_NHAN):
    """Đọc labels.csv trả về dict {ten_file: dong_nhan}; thiếu file thì trả None."""
    # Bọc try/except để lỗi khi đọc file không làm sập chương trình
    try:
        # Đổi đường dẫn thành Path
        duong_dan = Path(duong_dan_nhan)
        # Không có file nhãn thì báo None để nơi gọi bỏ qua phần đối chiếu
        if not duong_dan.is_file():
            # Trả None khi thiếu file labels.csv
            return None
        # Mở file UTF-8 có BOM (utf-8-sig) để đọc đúng tiếng Việt
        with duong_dan.open("r", encoding="utf-8-sig", newline="") as file_nhan:
            # Tạo dict rỗng để chứa các dòng nhãn
            ket_qua = {}
            # DictReader lấy dòng đầu làm tên cột cho từng dòng
            for dong in csv.DictReader(file_nhan):
                # Chuẩn hóa tên file trong nhãn
                ten = _chuan_hoa_ten_file(dong.get("ten_file", ""))
                # Chỉ thêm dòng có tên file
                if ten:
                    # Lưu cả dòng nhãn theo tên file
                    ket_qua[ten] = dong
            # Trả về toàn bộ nhãn đã đọc
            return ket_qua
    except Exception:
        # Lỗi bất ngờ khi đọc nhãn: coi như không có nhãn, không sập
        return None


# Hàm lấy danh sách file ảnh hợp lệ trong một thư mục nhóm
def lay_danh_sach_anh(thu_muc):
    """Trả về danh sách file ảnh sắp xếp theo tên; thư mục không tồn tại trả None."""
    # Bọc try/except để lỗi đường dẫn không làm sập chương trình
    try:
        # Đổi thư mục thành Path
        thu_muc = Path(thu_muc)
        # Thư mục không tồn tại thì báo None để nơi gọi in thông báo và bỏ qua
        if not thu_muc.is_dir():
            # Trả None khi không có thư mục
            return None
        # Lấy các file thật có đuôi ảnh hợp lệ
        cac_anh = [
            duong_dan
            for duong_dan in sorted(thu_muc.iterdir(), key=lambda p: p.name.lower())
            # Chỉ lấy file (không lấy thư mục) và đúng đuôi ảnh
            if duong_dan.is_file() and duong_dan.suffix.lower() in DUOI_ANH
        ]
        # Trả về danh sách ảnh
        return cac_anh
    except Exception:
        # Lỗi bất ngờ: coi như không có thư mục, không sập
        return None


# Hàm so sánh một BanGhi với dòng nhãn tương ứng
def so_sanh_ban_ghi(ban_ghi, dap_an):
    """Trả về list tên trường lệch; dap_an None thì trả None (không có nhãn)."""
    # Không có dòng nhãn thì không đối chiếu được
    if dap_an is None:
        # Trả None để phân biệt với list rỗng (khớp hoàn toàn)
        return None
    # Danh sách tên các trường bị lệch
    cac_truong_lech = []
    # So lần lượt 6 trường QR với đáp án
    for truong in TRUONG_DOI_CHIEU:
        # Lấy giá trị đọc được từ BanGhi
        gia_tri_doc = getattr(ban_ghi, truong, None)
        # Nếu giá trị là chuỗi thì bỏ khoảng trắng hai đầu, rỗng đổi thành None
        if isinstance(gia_tri_doc, str):
            # strip() rồi rỗng thì đổi thành None
            gia_tri_doc = gia_tri_doc.strip() or None
        # Lấy giá trị đáp án trong nhãn (có thể là chuỗi rỗng)
        gia_tri_dap_an = dap_an.get(truong, "")
        # Nếu đáp án là chuỗi thì bỏ khoảng trắng hai đầu, rỗng đổi thành None
        if isinstance(gia_tri_dap_an, str):
            # strip() rồi rỗng thì đổi thành None
            gia_tri_dap_an = gia_tri_dap_an.strip() or None
        # Khác nhau thì ghi tên trường vào danh sách lệch (không ghi giá trị)
        if gia_tri_doc != gia_tri_dap_an:
            # Chỉ lưu tên trường, tuyệt đối không lưu giá trị
            cac_truong_lech.append(truong)
    # Trả về tên các trường lệch
    return cac_truong_lech


# Hàm chạy một nhóm ảnh: đọc QR, đối chiếu nhãn và in bảng + thống kê nhóm
def chay_nhom(ten_nhom, tat_ca_nhan):
    """Chạy tất cả ảnh trong một nhóm, in bảng và trả về dict thống kê (hoặc None)."""
    # Đường dẫn thư mục của nhóm ảnh
    thu_muc_nhom = THU_MUC_MAU / ten_nhom
    # Lấy danh sách ảnh hợp lệ trong nhóm
    cac_anh = lay_danh_sach_anh(thu_muc_nhom)
    # Thư mục không tồn tại thì in thông báo rồi bỏ qua nhóm, không sập
    if cac_anh is None:
        # In thông báo rõ ràng cho người dùng
        print(f"Bỏ qua nhóm {ten_nhom}: không tìm thấy thư mục {thu_muc_nhom}")
        # Trả None để nơi gọi bỏ nhóm này khỏi bảng tổng hợp
        return None
    # In tiêu đề nhóm
    print()
    print(f"Nhóm {ten_nhom}:")
    # Không có ảnh nào trong nhóm thì vẫn in thống kê 0
    if not cac_anh:
        # Thông báo nhóm rỗng
        print("  (không có ảnh hợp lệ)")
    # Danh sách các dòng kết quả để in bảng và tính thống kê
    cac_dong = []
    # Duyệt từng file ảnh theo thứ tự tên
    for thu_tu, duong_dan in enumerate(cac_anh, start=1):
        # Lấy tên file để hiển thị (không gồm đường dẫn)
        ten_file = duong_dan.name
        # Tên dùng để tra cứu nhãn: nhóm + tên file, ví dụ co_qr/co_qr_01.jpg
        khoa_nhan = f"{ten_nhom}/{ten_file}"
        # Tra dòng nhãn tương ứng nếu có labels.csv
        dap_an = tat_ca_nhan.get(khoa_nhan) if tat_ca_nhan else None
        # Gọi hàm đọc CCCD từ QR, nhận về BanGhi (hoặc None) và lý do (hoặc None)
        ban_ghi, ly_do = doc_cccd_tu_qr(duong_dan)
        # Đánh dấu ảnh này có đọc được dữ liệu QR hay không
        doc_duoc = ban_ghi is not None
        # Chuẩn bị danh sách trường lệch và trạng thái đối chiếu
        truong_lech = None
        # Nếu đọc được thì đối chiếu với nhãn (nếu có nhãn)
        if doc_duoc:
            # So từng trường với đáp án; chỉ trả tên trường lệch
            truong_lech = so_sanh_ban_ghi(ban_ghi, dap_an)
        # Tạo chuỗi cột Kết quả
        ket_qua = "Đọc được" if doc_duoc else "Không đọc được"
        # Tạo chuỗi cột Đối chiếu (chỉ khớp/lệch tên trường, không in giá trị)
        if not doc_duoc:
            # Không đọc được thì không có dữ liệu để đối chiếu
            doi_chieu = "—"
        elif truong_lech is None:
            # Đọc được nhưng không có nhãn (hoặc thiếu labels.csv)
            doi_chieu = "không có nhãn"
        elif not truong_lech:
            # Đọc được và mọi trường đều đúng nhãn
            doi_chieu = "khớp"
        else:
            # Có trường lệch: chỉ in tên trường, tuyệt đối không in giá trị
            doi_chieu = "lệch: " + ", ".join(truong_lech)
        # Tạo cột Ghi chú: không in dữ liệu nhạy cảm
        if doc_duoc:
            # Thành công: ghi nguồn dữ liệu
            ghi_chu = "nguồn=qr"
            # Nhóm khong_qr mà đọc được thì cảnh báo có thể đọc nhầm
            if ten_nhom == "khong_qr":
                # Thêm cảnh báo vào ghi chú
                ghi_chu += " | cảnh báo: nhóm khong_qr nhưng đọc được"
        else:
            # Thất bại: ghi lý do kỹ thuật do hàm trả về
            ghi_chu = ly_do if ly_do else "không rõ lý do"
        # Lưu thông tin một dòng kết quả
        cac_dong.append(
            {
                "stt": thu_tu,
                "ten_file": ten_file,
                "ket_qua": ket_qua,
                "doi_chieu": doi_chieu,
                "ghi_chu": ghi_chu,
                "doc_duoc": doc_duoc,
                "co_nhan": dap_an is not None,
                "truong_lech": truong_lech,
            }
        )
    # In tiêu đề bảng kết quả của nhóm
    if cac_dong:
        # In dòng tiêu đề cột
        print(f"  {'STT':>3}  {'Tên file':<18}  {'Kết quả':<15}  {'Đối chiếu':<30}  Ghi chú")
        # In dòng ngăn cách
        print("  " + "-" * 98)
        # In từng dòng kết quả
        for dong in cac_dong:
            # In đúng cột, không có giá trị dữ liệu nhạy cảm
            print(
                f"  {dong['stt']:>3}  {dong['ten_file']:<18}  "
                f"{dong['ket_qua']:<15}  {dong['doi_chieu']:<30}  {dong['ghi_chu']}"
            )
    # Tính các con số thống kê của nhóm
    tong = len(cac_dong)
    # Số ảnh đọc được
    so_doc = sum(1 for dong in cac_dong if dong["doc_duoc"])
    # Số ảnh không đọc được
    so_khong_doc = tong - so_doc
    # Các ảnh đọc được và có nhãn để đối chiếu
    cac_anh_co_nhan = [dong for dong in cac_dong if dong["doc_duoc"] and dong["co_nhan"]]
    # Số ảnh đọc đúng tất cả các trường (list trường lệch rỗng)
    so_khop = sum(1 for dong in cac_anh_co_nhan if dong["truong_lech"] == [])
    # Số ảnh đọc được nhưng lệch ít nhất 1 trường
    so_lech = len(cac_anh_co_nhan) - so_khop
    # In thống kê của nhóm
    print(f"  Tổng số ảnh: {tong}")
    print(f"  Đọc được: {_ti_le(so_doc, tong)}")
    print(f"  Không đọc được: {_ti_le(so_khong_doc, tong)}")
    print(
        f"  Đối chiếu nhãn (ảnh đọc được có nhãn): khớp {_ti_le(so_khop, len(cac_anh_co_nhan))}, "
        f"lệch {_ti_le(so_lech, len(cac_anh_co_nhan))}"
    )
    print(
        f"  Tỉ lệ đọc đúng hoàn toàn (khớp nhãn / ảnh đọc được có nhãn): "
        f"{_ti_le(so_khop, len(cac_anh_co_nhan))}"
    )
    # Với nhóm khong_qr, nhắc rõ số ảnh đọc được (nếu > 0 là nghi đọc nhầm)
    if ten_nhom == "khong_qr":
        # In tỉ lệ đọc được ở nhóm lẽ ra không có QR
        print(f"  Số ảnh đọc được ở nhóm khong_qr (mong đợi 0, >0 là nghi đọc nhầm): {_ti_le(so_doc, tong)}")
    # Trả về dict thống kê để in bảng tổng hợp cuối cùng
    return {
        "ten_nhom": ten_nhom,
        "tong": tong,
        "so_doc": so_doc,
        "so_khong_doc": so_khong_doc,
        "so_doc_co_nhan": len(cac_anh_co_nhan),
        "so_khop": so_khop,
        "so_lech": so_lech,
    }


# Hàm chính: chạy lần lượt các nhóm rồi in bảng tổng hợp và tỉ lệ chung
def main():
    """Chạy G3.08 cho các nhóm co_qr, nghieng, khong_qr và in báo cáo."""
    # In tiêu đề chung của script
    print("KIỂM TRA ĐỌC QR HÀNG LOẠT TRÊN ẢNH MẪU (G3.08)")
    # Đọc labels.csv nếu có để đối chiếu đáp án
    tat_ca_nhan = doc_nhan(DUONG_DAN_NHAN)
    # Không có labels.csv thì in thông báo và bỏ qua đối chiếu, không sập
    if tat_ca_nhan is None:
        # Thông báo rõ lý do
        print(f"Không tìm thấy hoặc không đọc được file nhãn: {DUONG_DAN_NHAN}")
        print("Sẽ tiếp tục chạy đọc QR nhưng bỏ qua phần đối chiếu nhãn.")
    else:
        # Thông báo đã đọc được bao nhiêu dòng nhãn
        print(f"Đã đọc {len(tat_ca_nhan)} dòng nhãn từ {DUONG_DAN_NHAN.name}")
    # Danh sách thống kê của các nhóm chạy thành công
    ket_qua_cac_nhom = []
    # Chạy lần lượt từng nhóm theo thứ tự đã định
    for ten_nhom in CAC_NHOM:
        # Chạy nhóm; nhóm thiếu thư mục sẽ trả None và đã in thông báo bỏ qua
        thong_ke_nhom = chay_nhom(ten_nhom, tat_ca_nhan)
        # Chỉ thêm vào tổng hợp nếu nhóm thực sự tồn tại
        if thong_ke_nhom is not None:
            # Lưu thống kê nhóm
            ket_qua_cac_nhom.append(thong_ke_nhom)
    # Cộng dồn các con số để in tổng cuối cùng
    tong_anh = sum(nhom["tong"] for nhom in ket_qua_cac_nhom)
    # Tổng số ảnh đọc được
    tong_doc = sum(nhom["so_doc"] for nhom in ket_qua_cac_nhom)
    # Tổng số ảnh không đọc được
    tong_khong_doc = sum(nhom["so_khong_doc"] for nhom in ket_qua_cac_nhom)
    # Tổng số ảnh đọc được có nhãn để đối chiếu
    tong_doc_co_nhan = sum(nhom["so_doc_co_nhan"] for nhom in ket_qua_cac_nhom)
    # Tổng số ảnh khớp nhãn hoàn toàn
    tong_khop = sum(nhom["so_khop"] for nhom in ket_qua_cac_nhom)
    # Tổng số ảnh đọc được nhưng lệch nhãn
    tong_lech = sum(nhom["so_lech"] for nhom in ket_qua_cac_nhom)
    # In bảng tổng hợp theo từng nhóm
    print()
    print("TỔNG HỢP THEO NHÓM:")
    # Dòng tiêu đề bảng tổng hợp
    print(f"  {'Nhóm':<10}  {'Tổng':>5}  {'Đọc được':>9}  {'Không đọc':>10}  {'Khớp nhãn':>10}  {'Lệch nhãn':>10}")
    # Dòng ngăn cách
    print("  " + "-" * 66)
    # In từng dòng nhóm
    for nhom in ket_qua_cac_nhom:
        # In số liệu của nhóm
        print(
            f"  {nhom['ten_nhom']:<10}  {nhom['tong']:>5}  {nhom['so_doc']:>9}  "
            f"{nhom['so_khong_doc']:>10}  {nhom['so_khop']:>10}  {nhom['so_lech']:>10}"
        )
    # In dòng tổng cộng cuối bảng
    print("  " + "-" * 66)
    print(
        f"  {'Tổng':<10}  {tong_anh:>5}  {tong_doc:>9}  "
        f"{tong_khong_doc:>10}  {tong_khop:>10}  {tong_lech:>10}"
    )
    # In các tỉ lệ tổng kết cuối cùng
    print()
    print("TỈ LỆ TỔNG KẾT:")
    print(f"  Tổng số ảnh đã chạy: {tong_anh}")
    print(f"  Tỉ lệ đọc được: {_ti_le(tong_doc, tong_anh)}")
    print(f"  Tỉ lệ không đọc được: {_ti_le(tong_khong_doc, tong_anh)}")
    print(
        f"  Tỉ lệ đọc đúng hoàn toàn (khớp nhãn / ảnh đọc được có nhãn): "
        f"{_ti_le(tong_khop, tong_doc_co_nhan)}"
    )
    print(
        f"  Tỉ lệ lệch nhãn (ảnh đọc được có nhãn): {_ti_le(tong_lech, tong_doc_co_nhan)}"
    )


# Chỉ chạy hàm main khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Chạy chương trình; chạy xong bình thường sẽ có mã thoát 0
    main()
