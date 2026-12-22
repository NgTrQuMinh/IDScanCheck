# -*- coding: utf-8 -*-
"""Thiết kế JSON schema và prompt hệ thống cho bước AI chuẩn hóa CCCD (G6.01–G6.02).

Phạm vi:
- G6.01: JSON_SCHEMA_CCCD mô tả đầu ra JSON của AI cho 8 trường CCCD
  (so_cccd, ho_ten, ngay_sinh, gioi_tinh, que_quan, noi_thuong_tru,
  ngay_cap, ngay_het_han). Mỗi trường là chuỗi hoặc null khi AI không chắc.
- G6.02: PROMPT_HE_THONG_CCCD là prompt hệ thống bằng tiếng Việt, buộc AI
  chỉ trả về JSON đúng schema, không giải thích, không tự suy đoán.
- Chưa gọi API, chưa cần API key, chưa nối vào pipeline (các việc đó ở
  G6.03–G6.06). Không đọc/ghi nội dung CCCD thật, không ghi dữ liệu vào log.

Lưu ý tích hợp sau này (G6.03–G6.05):
- Dùng JSON_SCHEMA_CCCD để kiểm tra đầu ra AI trong `doc_json_an_toan`.
- Một số API chỉ hỗ trợ tập con của JSON Schema; khi gọi API (G6.03) có thể
  truyền schema ở dạng đơn giản hơn hoặc đưa mô tả schema vào prompt, nhưng
  KHÔNG đổi tên khóa/ý nghĩa của 8 trường.
- Không đưa số CCCD thật hoặc ảnh CCCD thật lên API miễn phí; chỉ dùng dữ
  liệu giả/đã che khi thử nghiệm.

Cách chạy thử:
    .\\venv\\Scripts\\python.exe -X utf8 core\\ai_client.py

Kết quả mong đợi:
- In tiêu đề, JSON schema CCCD (8 trường, mỗi trường string hoặc null),
  prompt hệ thống tiếng Việt, các dòng kiểm tra đều `OK`, mã thoát 0.
"""

import json

# Danh sách 8 trường CCCD đúng theo core/models.py (BanGhi)
TRUONG_CCCD = (
    "so_cccd",
    "ho_ten",
    "ngay_sinh",
    "gioi_tinh",
    "que_quan",
    "noi_thuong_tru",
    "ngay_cap",
    "ngay_het_han",
)

# Mẫu ngày Việt Nam dd/mm/yyyy (chỉ kiểm tra hình thức; lịch hợp lệ do G7 kiểm)
MAU_NGAY = r"^(0[1-9]|[12][0-9]|3[01])/(0[1-9]|1[0-2])/[0-9]{4}$"

# G6.01: JSON Schema cho đầu ra AI của CCCD (draft 2020-12)
JSON_SCHEMA_CCCD = {
    # Phiên bản JSON Schema dùng cho tài liệu/kiểm tra
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    # Tên schema để nhận diện khi gọi API hoặc kiểm tra đầu ra
    "title": "ThongTinCCCD",
    # Mô tả ngắn mục đích của schema
    "description": (
        "Kết quả chuẩn hóa một bản ghi CCCD từ văn bản OCR; "
        "trường không chắc hoặc thiếu phải để null."
    ),
    # Đầu ra luôn là một object JSON
    "type": "object",
    # Không cho phép thêm khóa ngoài 8 trường đã quy định
    "additionalProperties": False,
    # AI phải trả đủ 8 khóa (giá trị có thể là null)
    "required": list(TRUONG_CCCD),
    # Ràng buộc cho từng trường của CCCD
    "properties": {
        # Số CCCD: đúng 12 chữ số, không chắc thì null
        "so_cccd": {
            "type": ["string", "null"],
            "pattern": r"^[0-9]{12}$",
            "description": "Số CCCD gồm đúng 12 chữ số; thiếu hoặc không chắc thì null.",
        },
        # Họ và tên: giữ dấu tiếng Việt, không tự thêm/bớt từ
        "ho_ten": {
            "type": ["string", "null"],
            "minLength": 1,
            "description": "Họ và tên có dấu tiếng Việt; thiếu hoặc không chắc thì null.",
        },
        # Ngày sinh: định dạng dd/mm/yyyy
        "ngay_sinh": {
            "type": ["string", "null"],
            "pattern": MAU_NGAY,
            "description": "Ngày sinh theo định dạng dd/mm/yyyy; thiếu hoặc không chắc thì null.",
        },
        # Giới tính: chỉ Nam hoặc Nữ
        "gioi_tinh": {
            "type": ["string", "null"],
            "enum": ["Nam", "Nữ", None],
            "description": "Giới tính chỉ là 'Nam' hoặc 'Nữ'; thiếu hoặc không chắc thì null.",
        },
        # Quê quán: giữ nguyên chuỗi địa danh có dấu
        "que_quan": {
            "type": ["string", "null"],
            "minLength": 1,
            "description": "Quê quán có dấu tiếng Việt; thiếu hoặc không chắc thì null.",
        },
        # Nơi thường trú: giữ nguyên chuỗi địa chỉ có dấu
        "noi_thuong_tru": {
            "type": ["string", "null"],
            "minLength": 1,
            "description": "Nơi thường trú có dấu tiếng Việt; thiếu hoặc không chắc thì null.",
        },
        # Ngày cấp: định dạng dd/mm/yyyy
        "ngay_cap": {
            "type": ["string", "null"],
            "pattern": MAU_NGAY,
            "description": "Ngày cấp theo định dạng dd/mm/yyyy; thiếu hoặc không chắc thì null.",
        },
        # Ngày hết hạn: định dạng dd/mm/yyyy, CCCD không có hạn thì null
        "ngay_het_han": {
            "type": ["string", "null"],
            "pattern": MAU_NGAY,
            "description": "Ngày hết hạn theo định dạng dd/mm/yyyy; không có hoặc không chắc thì null.",
        },
    },
}

# G6.02: prompt hệ thống tiếng Việt gửi cho AI ở bước chuẩn hóa CCCD
PROMPT_HE_THONG_CCCD = """
Bạn là trợ lý chuẩn hóa dữ liệu cho công cụ đọc Căn cước công dân (CCCD) Việt Nam.
Đầu vào là văn bản OCR thô từ một ảnh CCCD; văn bản có thể sai dấu, thiếu chữ, thừa nhãn hoặc bị lộn xộn.

NHIỆM VỤ:
Trích xuất thông tin CCCD từ văn bản OCR và trả về đúng MỘT đối tượng JSON.

QUY TẮC BẮT BUỘC:
1. Chỉ trả về một JSON object hợp lệ. Không giải thích, không thêm lời dẫn, không dùng markdown hay khối mã.
2. JSON có đúng 8 khóa sau, không thêm khóa khác:
   so_cccd, ho_ten, ngay_sinh, gioi_tinh, que_quan, noi_thuong_tru, ngay_cap, ngay_het_han
3. Giá trị của mỗi trường là chuỗi hoặc null. Nếu không có, không đọc rõ hoặc không chắc chắn thì để null.
4. Không bịa, không tự suy đoán, không điền thông tin không có trong văn bản OCR. Không dùng kiến thức bên ngoài để bổ sung.
5. so_cccd: chỉ gồm đúng 12 chữ số (bỏ khoảng trắng, dấu chấm nếu có). Không đủ 12 số hoặc có ký tự khác thì để null.
6. ngay_sinh, ngay_cap, ngay_het_han: định dạng dd/mm/yyyy (ngày và tháng 2 chữ số, năm 4 chữ số). Không rõ hoặc không đúng mẫu thì để null. Không tự sửa ngày/tháng cho hợp lệ.
7. gioi_tinh: chỉ được là "Nam" hoặc "Nữ". Không rõ hoặc giá trị khác thì để null.
8. ho_ten, que_quan, noi_thuong_tru: giữ nguyên tiếng Việt có dấu theo văn bản; không tự thêm, bớt hoặc đổi từ. Chỉ sửa lỗi OCR hiển nhiên nếu chắc chắn; không chắc thì để null.
9. Bỏ qua tiêu đề, nhãn tiếng Anh, dòng quốc tịch và dòng đánh dấu "MẪU GIẢ"; không đưa các phần đó vào giá trị.
10. Nếu văn bản không phải CCCD, trống hoặc không có thông tin: trả về JSON với cả 8 trường đều null.

Ví dụ minh họa (dữ liệu giả):
Đầu vào:
Số / No.: 001088245328
Họ và tên / Full name: Nguyễn Văn A
Ngày sinh / Date of birth: 05/03/1990   Giới tính / Sex: Nam
Quê quán / Place of origin: Phường Mẫu, Hà Nội
Nơi thường trú / Place of residence: Số 1 đường Giả, Hà Nội
Ngày cấp / Date of issue: 01/02/2021

Đầu ra:
{"so_cccd":"001088245328","ho_ten":"Nguyễn Văn A","ngay_sinh":"05/03/1990","gioi_tinh":"Nam","que_quan":"Phường Mẫu, Hà Nội","noi_thuong_tru":"Số 1 đường Giả, Hà Nội","ngay_cap":"01/02/2021","ngay_het_han":null}
""".strip()


# Hàm tự kiểm tra cấu trúc schema và prompt (không cần gọi API)
def kiem_tra_thiet_ke():
    """Kiểm tra schema đủ 8 trường, cho phép null và prompt chứa quy tắc bắt buộc."""
    # Danh sách các phép kiểm tra (tên, kết quả đúng/sai)
    ket_qua = []
    # Schema phải có đúng các khóa properties/required trùng 8 trường CCCD
    cac_khoa = set(JSON_SCHEMA_CCCD.get("properties", {}).keys())
    # Ghi kết quả kiểm tra đủ 8 trường
    ket_qua.append(("schema có đủ 8 trường", cac_khoa == set(TRUONG_CCCD)))
    # Khóa required cũng phải là đủ 8 trường đó
    ket_qua.append(
        ("required đủ 8 trường", set(JSON_SCHEMA_CCCD.get("required", [])) == set(TRUONG_CCCD))
    )
    # Không cho phép khóa lạ ngoài 8 trường
    ket_qua.append(
        ("additionalProperties = false", JSON_SCHEMA_CCCD.get("additionalProperties") is False)
    )
    # Từng trường đều phải cho phép chuỗi hoặc null
    cho_phep_null = all(
        "string" in thong_tin.get("type", []) and "null" in thong_tin.get("type", [])
        for thong_tin in JSON_SCHEMA_CCCD.get("properties", {}).values()
    )
    # Ghi kết quả kiểm tra cho phép null
    ket_qua.append(("mọi trường đều là string hoặc null", cho_phep_null))
    # Giới tính chỉ nhận Nam, Nữ hoặc null
    gioi_tinh = JSON_SCHEMA_CCCD["properties"]["gioi_tinh"].get("enum")
    # Ghi kết quả kiểm tra enum giới tính
    ket_qua.append(("gioi_tinh enum Nam/Nữ/null", gioi_tinh == ["Nam", "Nữ", None]))
    # Schema phải chuyển được sang JSON và đọc lại không lỗi
    try:
        # Chuyển schema sang chuỗi JSON rồi đọc lại
        doc_lai = json.loads(json.dumps(JSON_SCHEMA_CCCD, ensure_ascii=False))
        # So sánh nội dung sau khi đọc lại
        json_hop_le = doc_lai == JSON_SCHEMA_CCCD
    except (TypeError, ValueError):
        # Lỗi chuyển đổi nghĩa là schema không hợp lệ
        json_hop_le = False
    # Ghi kết quả kiểm tra JSON
    ket_qua.append(("schema chuyển JSON hợp lệ", json_hop_le))
    # Prompt phải chứa đủ tên 8 trường
    du_truong = all(truong in PROMPT_HE_THONG_CCCD for truong in TRUONG_CCCD)
    # Ghi kết quả kiểm tra tên trường trong prompt
    ket_qua.append(("prompt có đủ tên 8 trường", du_truong))
    # Prompt phải nhấn mạnh chỉ trả JSON, không giải thích, không suy đoán, dùng null
    prompt_chuan = (
        "Chỉ trả về một JSON" in PROMPT_HE_THONG_CCCD
        and "Không giải thích" in PROMPT_HE_THONG_CCCD
        and "Không bịa, không tự suy đoán" in PROMPT_HE_THONG_CCCD
        and "null" in PROMPT_HE_THONG_CCCD
    )
    # Ghi kết quả kiểm tra các quy tắc bắt buộc của prompt
    ket_qua.append(("prompt có quy tắc JSON/null/không suy đoán", prompt_chuan))
    # Trả về danh sách kết quả kiểm tra
    return ket_qua


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # In tiêu đề cho phần JSON schema
    print("=== G6.01 — JSON_SCHEMA_CCCD ===")
    # In schema dạng JSON tiếng Việt dễ đọc
    print(json.dumps(JSON_SCHEMA_CCCD, ensure_ascii=False, indent=2))
    # In tiêu đề cho phần prompt hệ thống
    print("\n=== G6.02 — PROMPT_HE_THONG_CCCD ===")
    # In toàn bộ prompt hệ thống để kiểm tra nội dung
    print(PROMPT_HE_THONG_CCCD)
    # In tiêu đề cho phần tự kiểm tra
    print("\n=== TỰ KIỂM TRA ===")
    # Duyệt từng phép kiểm tra và in kết quả
    for ten_kiem_tra, dat_yeu_cau in kiem_tra_thiet_ke():
        # In OK hoặc LỖI tương ứng
        print(f"[{'OK' if dat_yeu_cau else 'LỖI'}] {ten_kiem_tra}")
    # Nếu có phép kiểm tra không đạt thì thoát mã 1
    if not all(dat_yeu_cau for _, dat_yeu_cau in kiem_tra_thiet_ke()):
        # Thoát mã lỗi để dễ phát hiện khi chạy tự động
        raise SystemExit(1)
    # Thông báo hoàn tất khi mọi phép kiểm tra đều đạt
    print("Tất cả kiểm tra G6.01–G6.02: OK")
