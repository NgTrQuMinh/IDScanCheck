# -*- coding: utf-8 -*-
"""Schema, prompt và gọi AI tùy chọn cho CCCD (G6.01–G6.05).

Phạm vi:
- G6.01: JSON_SCHEMA_CCCD mô tả đầu ra JSON của AI cho 8 trường CCCD
  (so_cccd, ho_ten, ngay_sinh, gioi_tinh, que_quan, noi_thuong_tru,
  ngay_cap, ngay_het_han). Mỗi trường là chuỗi hoặc null khi AI không chắc.
- G6.02: PROMPT_HE_THONG_CCCD là prompt hệ thống bằng tiếng Việt, buộc AI
  chỉ trả về JSON đúng schema, không giải thích, không tự suy đoán.
- G6.03: chuan_hoa_bang_ai(van_ban_ocr) gọi một cổng chat completions
  tương thích OpenAI (Gemini, DeepSeek hoặc model cục bộ) bằng REST của
  thư viện chuẩn urllib + python-dotenv; đổi nhà cung cấp bằng .env.
- G6.04: timeout (mặc định 30 giây, đổi bằng AI_TIMEOUT_GIAY), thử lại tối
  đa 3 lần với thời gian chờ tăng dần 1s → 2s → 4s cho lỗi mạng/timeout/
  HTTP 408, 429, 5xx; giới hạn số lần gọi AI trong một lần chạy.
- G6.05: doc_json_an_toan(chuoi) bóc JSON khỏi code fence/chữ thừa, kiểm
  tra đúng schema 8 trường; trả (du_lieu, ly_do), không bao giờ làm sập.
- Chưa nối vào pipeline, không đổi config.py; mặc định chạy file này không
  đọc .env thật và không gọi mạng (chỉ dùng dữ liệu giả + giả lập).
- Không in/ghi API key hoặc nội dung OCR/CCCD vào log/thông báo lỗi.

Cách chạy thử (mặc định offline, an toàn):
    .\\venv\\Scripts\\python.exe -X utf8 core\\ai_client.py

Gọi thử API thật với văn bản giả cố định (chỉ khi bạn đã tự điền .env và
chắc chắn chỉ thử bằng dữ liệu giả; không dùng ảnh/nội dung CCCD thật):
    .\\venv\\Scripts\\python.exe -X utf8 core\\ai_client.py --thu-api

Kết quả mong đợi:
- Chế độ mặc định: in schema, prompt, các dòng `[OK]` cho G6.01–G6.02 và
  G6.03–G6.05, dòng cuối `Tất cả kiểm tra G6.01–G6.05: OK`, mã thoát 0.
- Chế độ `--thu-api`: in JSON dữ liệu giả đã chuẩn hóa và cảnh báo (nếu
  có), hoặc in lý do lỗi tiếng Việt dễ hiểu và mã thoát 1.
"""

# Thư viện chuẩn: xử lý JSON
import json
# Thư viện chuẩn: ghi log (không ghi nội dung nhạy cảm)
import logging
# Thư viện chuẩn: kiểm tra số hữu hạn (timeout)
import math
# Thư viện chuẩn: đọc biến môi trường
import os
# Thư viện chuẩn: biểu thức chính quy và tách từ
import re
# Thư viện chuẩn: nhận biết lỗi timeout socket
import socket
# Thư viện chuẩn: thêm thư mục gốc vào sys.path khi chạy trực tiếp file
import sys
# Thư viện chuẩn: khóa bảo vệ bộ đếm dùng chung
import threading
# Thư viện chuẩn: chờ giữa các lần thử lại
import time
# Thư viện chuẩn: bỏ dấu tiếng Việt
import unicodedata
# Thư viện chuẩn: làm việc với đường dẫn
from pathlib import Path
# Thư viện chuẩn: xử lý lỗi HTTP/URL khi gọi API
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

# Thư viện đã có trong requirements.txt: đọc file .env
from dotenv import load_dotenv

# Khi chạy trực tiếp file này (python core\ai_client.py), thêm thư mục gốc dự án
# vào sys.path để import được core.logger; khi được import từ nơi khác thì bỏ qua.
if __package__ in (None, ""):
    # Thư mục gốc dự án là cha của thư mục core/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Tên logger dùng chung của dự án (core/logger.py)
from core.logger import TEN_LOGGER

# Logger ghi cảnh báo chung; tuyệt đối không truyền API key hay nội dung OCR vào đây
logger = logging.getLogger(TEN_LOGGER)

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

# Các trường chỉ gồm chữ số khi kiểm tra bám văn bản OCR
TRUONG_SO = ("so_cccd", "ngay_sinh", "ngay_cap", "ngay_het_han")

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

# G6.03: đường dẫn file .env ở thư mục gốc dự án (chỉ đọc khi gọi API thật)
DUONG_DAN_ENV = Path(__file__).resolve().parent.parent / ".env"

# G6.03: địa chỉ gốc mặc định của từng nhà cung cấp (chưa có /chat/completions)
DIA_CHI_AI_THEO_PROVIDER = {
    # Gemini qua lớp tương thích OpenAI chính thức (đang beta theo tài liệu 23/12/2026)
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    # DeepSeek endpoint chat completions chính thức
    "deepseek": "https://api.deepseek.com",
}

# G6.04: timeout mặc định (giây) cho mỗi lần gọi HTTP
AI_TIMEOUT_MAC_DINH_GIAY = 30.0

# G6.04: số lần gọi AI tối đa trong một lần chạy (mặc định 50)
AI_TOI_DA_MOI_LAN_CHAY_MAC_DINH = 50

# G6.04: số lần thử lại tối đa sau lần gọi đầu tiên (tổng cộng tối đa 4 lần gọi)
SO_LAN_THU_LAI_TOI_DA = 3

# G6.04: thời gian chờ tăng dần giữa các lần thử lại (giây)
CHO_THU_LAI_GIAY = (1, 2, 4)

# G6.03: temperature thấp để AI ít sáng tạo, bám văn bản OCR
TEMPERATURE_AI = 0.1

# G6.04: bộ đếm số lần gửi HTTP thật (tính cả thử lại) trong một lần chạy
_khoa_bo_dem_ai = threading.Lock()

# Số lần gọi HTTP đã dùng trong lượt chạy hiện tại
_so_lan_goi_ai_trong_luot = 0

# Cờ bảo đảm chỉ ghi log "đã đạt giới hạn gọi AI" một lần trong lượt chạy
_da_ghi_log_gioi_han = False

# Các hằng kích thước phục vụ đọc JSON an toàn (không cần thiết bên ngoài)
_MAU_CODE_FENCE = re.compile(
    r"```(?:[A-Za-z0-9_+-]+)?[ \t]*\r?\n?(.*?)```",
    re.DOTALL,
)


# Hàm đọc một giá trị chuỗi từ bảng biến môi trường, bỏ khoảng trắng hai đầu
def _doc_gia_tri(nguon, ten):
    """Trả chuỗi đã bỏ khoảng trắng; thiếu hoặc None thì trả chuỗi rỗng."""
    # Lấy giá trị theo tên biến, mặc định rỗng
    gia_tri = nguon.get(ten, "")
    # Giá trị None coi như rỗng
    if gia_tri is None:
        return ""
    # Đổi sang chuỗi và bỏ khoảng trắng hai đầu
    return str(gia_tri).strip()


# Hàm chuẩn hóa và kiểm tra an toàn địa chỉ API trước khi gửi key
def _chuan_hoa_dia_chi_ai(dia_chi_goc, api_key):
    """Trả (dia_chi_day_du, ly_do); địa chỉ đầy đủ luôn kết thúc /chat/completions."""
    # Bỏ khoảng trắng và dấu / ở cuối
    dia_chi = dia_chi_goc.strip().rstrip("/")
    # Tách URL; bắt lỗi cú pháp IPv6/URL bất thường để không làm sập
    try:
        da_tach = urlparse(dia_chi)
    except ValueError:
        return None, "AI_BASE_URL không hợp lệ; cần địa chỉ bắt đầu bằng http:// hoặc https:// có tên máy chủ."
    # Chỉ chấp nhận http/https có tên máy chủ
    if da_tach.scheme not in ("http", "https") or not da_tach.netloc or not da_tach.hostname:
        return None, "AI_BASE_URL không hợp lệ; cần địa chỉ bắt đầu bằng http:// hoặc https:// có tên máy chủ."
    # Các tên máy được coi là cục bộ, được phép dùng http:// kể cả khi có API_KEY
    cac_may_cuc_bo = ("localhost", "127.0.0.1", "::1")
    # Nếu có API_KEY mà gửi qua http:// tới máy không phải cục bộ thì từ chối
    if api_key and da_tach.scheme == "http" and da_tach.hostname.lower() not in cac_may_cuc_bo:
        return (
            None,
            "Từ chối gửi API_KEY qua http:// tới địa chỉ không phải localhost/127.0.0.1; "
            "hãy dùng https:// hoặc để trống API_KEY.",
        )
    # Nếu địa chỉ chưa có đuôi /chat/completions thì tự nối thêm
    if not dia_chi.endswith("/chat/completions"):
        dia_chi = dia_chi + "/chat/completions"
    # Trả địa chỉ đầy đủ và không có lỗi
    return dia_chi, None


# G6.03/G6.04 + G0.07: đọc cấu hình AI từ .env/biến môi trường, kiểm tra hợp lệ
def doc_cau_hinh_ai(bien_moi_truong=None, bat_buoc_api_key=False):
    """Đọc cấu hình AI, trả (dict cấu hình, None) hoặc (None, lý do tiếng Việt).

    Khi `bien_moi_truong` là None: đọc file .env ở gốc dự án (không ghi đè biến
    môi trường đã có) rồi đọc os.environ. Khi truyền dict: chỉ đọc dict đó
    (dùng cho kiểm thử offline, không đụng .env thật).
    Khi `bat_buoc_api_key=True`: báo lỗi dễ hiểu nếu thiếu API_KEY với địa chỉ
    không phải máy cục bộ (mặc định False để giữ tương thích model cục bộ).
    """
    # Chỉ nạp .env khi không truyền bảng biến môi trường giả
    if bien_moi_truong is None:
        # Nạp .env nếu tồn tại; biến đã đặt sẵn trong môi trường được ưu tiên
        load_dotenv(dotenv_path=DUONG_DAN_ENV, override=False)
        # Nguồn biến môi trường là os.environ
        nguon = os.environ
    else:
        # Nguồn biến môi trường là bảng giả truyền vào
        nguon = bien_moi_truong
    # Nhà cung cấp: mặc định gemini khi thiếu hoặc rỗng
    provider = _doc_gia_tri(nguon, "AI_PROVIDER").lower() or "gemini"
    # API key có thể rỗng (ví dụ model cục bộ không cần key)
    api_key = _doc_gia_tri(nguon, "API_KEY")
    # Tên model bắt buộc phải có
    model = _doc_gia_tri(nguon, "MODEL_NAME")
    # Địa chỉ cổng chat completions tùy chọn
    dia_chi_goc = _doc_gia_tri(nguon, "AI_BASE_URL")
    # Thiếu tên model thì báo lỗi rõ ràng
    if not model:
        return None, "Thiếu MODEL_NAME; hãy điền tên model theo trang chính thức của nhà cung cấp vào .env."
    # Nếu không đặt AI_BASE_URL thì lấy địa chỉ mặc định theo AI_PROVIDER
    if not dia_chi_goc:
        # Tra bảng nhà cung cấp hỗ trợ
        dia_chi_goc = DIA_CHI_AI_THEO_PROVIDER.get(provider)
        # Nhà cung cấp lạ thì báo lỗi (khi không có AI_BASE_URL để dùng)
        if not dia_chi_goc:
            return None, "AI_PROVIDER không được hỗ trợ; hãy đặt gemini hoặc deepseek, hoặc điền AI_BASE_URL."
    # Đọc AI_JSON_MODE: mặc định tắt; bật thì gửi response_format json_object
    json_mode_chu = _doc_gia_tri(nguon, "AI_JSON_MODE").lower()
    # Các giá trị được coi là tắt
    if json_mode_chu in ("", "0", "false", "off", "no"):
        bat_json_mode = False
    # Các giá trị được coi là bật
    elif json_mode_chu in ("1", "true", "on", "yes"):
        bat_json_mode = True
    else:
        # Giá trị khác 0/1 thì báo lỗi cấu hình
        return None, "AI_JSON_MODE chỉ nhận 0 hoặc 1."
    # Đọc timeout mỗi lần gọi HTTP (mặc định 30 giây)
    timeout_chu = _doc_gia_tri(nguon, "AI_TIMEOUT_GIAY")
    # Để trống thì dùng mặc định 30 giây
    if not timeout_chu:
        timeout_giay = AI_TIMEOUT_MAC_DINH_GIAY
    else:
        # Thử đổi sang số thực
        try:
            timeout_giay = float(timeout_chu)
        except ValueError:
            return None, "AI_TIMEOUT_GIAY phải là số dương (giây)."
        # Từ chối NaN, vô cực, số 0 hoặc số âm
        if not math.isfinite(timeout_giay) or timeout_giay <= 0:
            return None, "AI_TIMEOUT_GIAY phải là số dương (giây)."
    # Đọc giới hạn số lần gọi AI trong một lần chạy (mặc định 50)
    toi_da_chu = _doc_gia_tri(nguon, "AI_TOI_DA_MOI_LAN_CHAY")
    # Để trống thì dùng mặc định 50
    if not toi_da_chu:
        toi_da_moi_lan_chay = AI_TOI_DA_MOI_LAN_CHAY_MAC_DINH
    else:
        # Chỉ chấp nhận chuỗi toàn chữ số (số nguyên không âm)
        if not re.fullmatch(r"[0-9]+", toi_da_chu):
            return None, "AI_TOI_DA_MOI_LAN_CHAY phải là số nguyên không âm."
        # Đổi sang số nguyên
        toi_da_moi_lan_chay = int(toi_da_chu)
    # Kiểm tra địa chỉ API và quy tắc không gửi key qua http thường
    dia_chi_day_du, ly_do_dia_chi = _chuan_hoa_dia_chi_ai(dia_chi_goc, api_key)
    # Địa chỉ không hợp lệ/không an toàn thì trả lỗi, không gọi mạng
    if ly_do_dia_chi:
        return None, ly_do_dia_chi
    # G0.07: nếu nơi gọi yêu cầu bắt buộc có key thì kiểm tra thêm
    if bat_buoc_api_key and not api_key:
        # Các tên máy cục bộ được phép để trống key (model chạy trên máy)
        cac_may_cuc_bo = ("localhost", "127.0.0.1", "::1")
        # Tách tên máy từ địa chỉ đã chuẩn hóa
        ten_may = (urlparse(dia_chi_day_du).hostname or "").lower()
        # Chỉ báo thiếu key khi địa chỉ không phải máy cục bộ
        if ten_may not in cac_may_cuc_bo:
            return (
                None,
                "Thiếu API_KEY; hãy điền API_KEY của nhà cung cấp vào file .env "
                "(chỉ đặt trong .env, không đưa lên Git).",
            )
    # Gom cấu hình đã kiểm tra để dùng khi gọi API
    cau_hinh = {
        # Tên nhà cung cấp sau khi chuẩn hóa
        "provider": provider,
        # Địa chỉ đầy đủ tới /chat/completions
        "url": dia_chi_day_du,
        # API key (có thể rỗng); không bao giờ in/ghi log
        "api_key": api_key,
        # Tên model gửi trong body
        "model": model,
        # Có gửi response_format json_object hay không
        "bat_json_mode": bat_json_mode,
        # Timeout mỗi lần gọi (giây)
        "timeout_giay": timeout_giay,
        # Số lần gọi HTTP tối đa trong một lần chạy
        "toi_da_moi_lan_chay": toi_da_moi_lan_chay,
    }
    # Trả cấu hình hợp lệ
    return cau_hinh, None


# G6.04: đặt lại bộ đếm giới hạn gọi AI (G8 gọi đầu mỗi lần bấm "Bắt đầu trích xuất")
def dat_lai_bo_dem_ai():
    """Đặt lại số lần gọi AI và cờ ghi log giới hạn về trạng thái ban đầu."""
    # Khai báo dùng biến toàn cục bên trong hàm
    global _so_lan_goi_ai_trong_luot, _da_ghi_log_gioi_han
    # Khóa bộ đếm để an toàn khi nhiều luồng cùng gọi
    with _khoa_bo_dem_ai:
        # Đặt số lần gọi đã dùng về 0
        _so_lan_goi_ai_trong_luot = 0
        # Cho phép ghi log giới hạn lại ở lượt chạy mới
        _da_ghi_log_gioi_han = False


# G6.06: đọc số lần gọi HTTP thật đã dùng trong lượt chạy (tính cả thử lại)
def lay_so_lan_goi_ai():
    """Trả số lần gửi HTTP thực tế trong lượt chạy hiện tại (an toàn đa luồng)."""
    # Khóa bộ đếm để đọc giá trị nhất quán
    with _khoa_bo_dem_ai:
        # Trả số lần đã gọi
        return _so_lan_goi_ai_trong_luot


# G6.04: kiểm tra (không tăng) xem còn lượt gọi AI hay không
def _con_luot_goi_ai(toi_da):
    """Trả True nếu bộ đếm hiện tại còn dưới giới hạn."""
    # Khóa bộ đếm để đọc giá trị nhất quán
    with _khoa_bo_dem_ai:
        # So sánh số lần đã gọi với giới hạn
        return _so_lan_goi_ai_trong_luot < toi_da


# G6.04: ghi log INFO "đã đạt giới hạn gọi AI" đúng một lần trong lượt chạy
def _bao_gioi_han_goi_ai():
    """Ghi log mức INFO một lần duy nhất; không ghi key hay nội dung OCR."""
    # Khai báo dùng cờ toàn cục
    global _da_ghi_log_gioi_han
    # Cờ cho biết lượt gọi này có cần ghi log hay không
    can_ghi = False
    # Khóa kiểm tra và bật cờ
    with _khoa_bo_dem_ai:
        # Chỉ lần đầu tiên mới bật cờ
        if not _da_ghi_log_gioi_han:
            _da_ghi_log_gioi_han = True
            can_ghi = True
    # Ghi log ngoài khóa để tránh giữ khóa khi ghi file log
    if can_ghi:
        logger.info("đã đạt giới hạn gọi AI")


# G6.04: xin một lượt gửi HTTP; trả False nếu đã đạt giới hạn
def _xin_luot_goi_ai(toi_da):
    """Kiểm tra giới hạn và tăng bộ đếm ngay trước khi gửi HTTP thật."""
    # Khai báo dùng biến đếm toàn cục
    global _so_lan_goi_ai_trong_luot
    # Khóa bộ đếm để kiểm tra và tăng cùng lúc
    with _khoa_bo_dem_ai:
        # Đã đủ hoặc vượt giới hạn thì không cho gửi
        if _so_lan_goi_ai_trong_luot >= toi_da:
            return False
        # Còn lượt thì tăng bộ đếm thêm 1
        _so_lan_goi_ai_trong_luot += 1
        # Cho phép gửi HTTP
        return True


# G6.03/G6.04: gửi một yêu cầu HTTP tới cổng chat completions
def _goi_chat_completions(cau_hinh, van_ban_ocr):
    """Gửi một lần gọi; trả (noi_dung_ai, ly_do_loi, co_the_thu_lai)."""
    # Tạo body tối giản, chỉ gồm các tham số chung của chat completions
    than_yeu_cau = {
        # Tên model đọc từ MODEL_NAME
        "model": cau_hinh["model"],
        # Hội thoại: prompt hệ thống + văn bản OCR của người dùng
        "messages": [
            {"role": "system", "content": PROMPT_HE_THONG_CCCD},
            {"role": "user", "content": van_ban_ocr},
        ],
        # Temperature thấp 0.1 để AI bám văn bản, ít sáng tạo
        "temperature": TEMPERATURE_AI,
    }
    # Chỉ gửi response_format khi người dùng bật AI_JSON_MODE
    if cau_hinh["bat_json_mode"]:
        than_yeu_cau["response_format"] = {"type": "json_object"}
    # Tạo header chung; không gửi tham số riêng của hãng nào khác
    cac_header = {"Content-Type": "application/json", "Accept": "application/json"}
    # Chỉ gửi Authorization khi API_KEY có giá trị
    if cau_hinh["api_key"]:
        cac_header["Authorization"] = "Bearer " + cau_hinh["api_key"]
    # Chuyển body sang JSON UTF-8 và tạo yêu cầu POST
    try:
        du_lieu_gui = json.dumps(than_yeu_cau, ensure_ascii=False).encode("utf-8")
        yeu_cau = Request(
            cau_hinh["url"],
            data=du_lieu_gui,
            headers=cac_header,
            method="POST",
        )
    except (TypeError, ValueError):
        return None, "Không tạo được yêu cầu gửi AI.", False
    # Gửi HTTP và đọc phản hồi; phân loại lỗi để biết có nên thử lại không
    try:
        # Mở kết nối với timeout đã cấu hình; tự đóng sau khi đọc
        with urlopen(yeu_cau, timeout=cau_hinh["timeout_giay"]) as phan_hoi:
            # Đọc toàn bộ nội dung phản hồi dạng byte
            than_phan_hoi = phan_hoi.read()
    # Lỗi HTTP có mã trạng thái cụ thể (4xx/5xx)
    except HTTPError as loi:
        # Lấy mã HTTP; không đọc/ghi body để tránh lộ dữ liệu
        ma_http = loi.code
        # Đóng đối tượng lỗi để giải phóng kết nối
        try:
            loi.close()
        except Exception:
            pass
        # 429: hết hạn mức/giới hạn tần suất → thử lại rồi báo dễ hiểu
        if ma_http == 429:
            return (
                None,
                "AI báo hết hạn mức hoặc giới hạn tần suất gọi (HTTP 429); "
                "hãy kiểm tra hạn mức tài khoản hoặc thử lại sau.",
                True,
            )
        # 402: hết số dư/gói → không thử lại
        if ma_http == 402:
            return None, "Tài khoản AI không đủ số dư hoặc đã hết hạn mức (HTTP 402).", False
        # 401/403: API key sai hoặc không đủ quyền → không thử lại
        if ma_http in (401, 403):
            return (
                None,
                f"API_KEY không hợp lệ hoặc không đủ quyền gọi AI (HTTP {ma_http}).",
                False,
            )
        # 404: sai đường dẫn hoặc tên model → không thử lại
        if ma_http == 404:
            return (
                None,
                "Không tìm thấy địa chỉ AI hoặc tên model không đúng (HTTP 404); "
                "hãy kiểm tra AI_BASE_URL và MODEL_NAME.",
                False,
            )
        # 408: máy chủ hết thời gian chờ → thử lại
        if ma_http == 408:
            return None, "Máy chủ AI phản hồi quá thời gian chờ (HTTP 408).", True
        # 400/422: yêu cầu sai định dạng/tham số → không thử lại
        if ma_http in (400, 422):
            return (
                None,
                f"Yêu cầu gửi AI không hợp lệ (HTTP {ma_http}); "
                "hãy kiểm tra MODEL_NAME, AI_JSON_MODE và định dạng yêu cầu.",
                False,
            )
        # 5xx: máy chủ AI đang lỗi → thử lại
        if 500 <= ma_http <= 599:
            return None, f"Máy chủ AI đang lỗi (HTTP {ma_http}).", True
        # Các mã khác không thử lại và vẫn báo mã để dễ tra cứu
        return None, f"AI trả về lỗi HTTP {ma_http}.", False
    # Lỗi kết nối mạng/URL (URLError có thể bọc timeout bên trong)
    except URLError as loi:
        # Nếu nguyên nhân là timeout thì báo đúng lỗi thời gian chờ
        if isinstance(loi.reason, (TimeoutError, socket.timeout)):
            return (
                None,
                f"Quá thời gian chờ phản hồi AI ({cau_hinh['timeout_giay']:g} giây).",
                True,
            )
        # Còn lại coi là mất mạng/không nối được
        return None, "Mất mạng hoặc không kết nối được tới máy chủ AI.", True
    # Timeout xảy ra trực tiếp (không nằm trong URLError)
    except (TimeoutError, socket.timeout):
        return (
            None,
            f"Quá thời gian chờ phản hồi AI ({cau_hinh['timeout_giay']:g} giây).",
            True,
        )
    # Kết nối bị ngắt giữa chừng khi đang đọc phản hồi
    except HTTPException:
        return None, "Kết nối tới máy chủ AI bị ngắt giữa chừng.", True
    # Lỗi hệ thống mạng khác
    except OSError:
        return None, "Mất mạng hoặc không kết nối được tới máy chủ AI.", True
    # Mọi lỗi bất ngờ khác: không làm sập, không lộ chi tiết
    except Exception:
        return None, "Lỗi không xác định khi gửi yêu cầu tới AI.", False
    # Đọc phản hồi JSON của cổng chat completions
    try:
        # Giải mã UTF-8 và phân tích JSON
        goi_json = json.loads(than_phan_hoi.decode("utf-8"))
        # Lấy nội dung trả lời của lựa chọn đầu tiên
        noi_dung = goi_json["choices"][0]["message"]["content"]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError):
        return None, "Không đọc được phản hồi của AI (không đúng định dạng chat completions).", False
    # Nội dung phải là chuỗi không rỗng
    if not isinstance(noi_dung, str) or not noi_dung.strip():
        return None, "AI trả về nội dung rỗng hoặc không phải chuỗi.", False
    # Thành công: trả nội dung AI, không có lỗi, không cần thử lại
    return noi_dung, None, False


# G6.05: bỏ dấu tiếng Việt và hạ chữ thường để so khớp từ với OCR
def _bo_dau_va_thuong(chuoi):
    """Trả chuỗi đã bỏ dấu tiếng Việt (đ→d) và hạ chữ thường."""
    # Đổi đ/Đ sang d/D trước vì NFD không tách được ký tự này
    chuoi = chuoi.replace("đ", "d").replace("Đ", "D")
    # Tách dấu thành ký tự kết hợp bằng chuẩn NFD
    chuoi = unicodedata.normalize("NFD", chuoi)
    # Bỏ toàn bộ ký tự dấu (nhóm Mn)
    chuoi = "".join(ky_tu for ky_tu in chuoi if unicodedata.category(ky_tu) != "Mn")
    # Hạ chữ thường để so khớp không phân biệt hoa/thường
    return chuoi.lower()


# G6.05: tách một chuỗi thành danh sách từ chữ/số sau khi bỏ dấu
def _tach_tu(chuoi):
    """Tách từ bằng mẫu chữ/số ASCII sau khi bỏ dấu; bỏ dấu câu/khoảng trắng."""
    # Chỉ giữ các cụm chữ cái/số liền nhau
    return re.findall(r"[a-z0-9]+", _bo_dau_va_thuong(chuoi))


# G6.03/G6.05: loại trường AI không bám văn bản OCR (chống AI bịa)
def kiem_tra_bam_van_ban_ocr(du_lieu, van_ban_ocr):
    """Trả (du_lieu_da_loc, ly_do_canh_bao).

    - Với trường chữ (ho_ten, que_quan, noi_thuong_tru, gioi_tinh): mọi từ
      trong giá trị AI phải xuất hiện trong văn bản OCR sau khi bỏ dấu, hạ
      chữ thường (so khớp nguyên từ).
    - Với trường số (so_cccd, ngay_sinh, ngay_cap, ngay_het_han): bỏ mọi ký
      tự không phải số ở cả hai bên rồi kiểm tra dãy số của AI nằm trong dãy
      số của văn bản OCR (ví dụ OCR 12031990 nhận AI 12/03/1990).
    - Trường nào không đạt bị đặt None trong bản sao; lý do chỉ nêu tên
      trường, không lặp lại giá trị nghi vấn. Không kiểm tra được việc AI
      ghép từ lấy từ các dòng khác nhau (giới hạn đã ghi trong docs).
    """
    # Dữ liệu phải là dict; nếu không thì không thể lọc
    if not isinstance(du_lieu, dict):
        return None, "Dữ liệu AI không phải JSON object."
    # Văn bản OCR không phải chuỗi thì coi như rỗng (mọi giá trị sẽ bị loại)
    if not isinstance(van_ban_ocr, str):
        van_ban_ocr = ""
    # Tập từ của văn bản OCR sau khi bỏ dấu, hạ chữ thường
    cac_tu_ocr = set(_tach_tu(van_ban_ocr))
    # Chuỗi gồm toàn bộ chữ số của văn bản OCR, giữ đúng thứ tự
    cac_chu_so_ocr = "".join(re.findall(r"[0-9]", van_ban_ocr))
    # Tạo bản sao để không sửa dict gốc của người gọi
    du_lieu_da_loc = dict(du_lieu)
    # Danh sách tên trường bị loại để ghi vào lý do
    cac_truong_bi_loai = []
    # Duyệt đúng 8 trường CCCD
    for truong in TRUONG_CCCD:
        # Lấy giá trị hiện tại; trường vắng mặt coi như None
        gia_tri = du_lieu_da_loc.get(truong)
        # Giá trị None sẵn thì giữ nguyên
        if gia_tri is None:
            continue
        # Giá trị không phải chuỗi thì không nhận
        if not isinstance(gia_tri, str):
            du_lieu_da_loc[truong] = None
            cac_truong_bi_loai.append(truong)
            continue
        # Các trường số/ngày chỉ so dãy chữ số
        if truong in TRUONG_SO:
            # Bỏ mọi ký tự không phải số trong giá trị AI
            day_so_ai = "".join(re.findall(r"[0-9]", gia_tri))
            # Dãy số AI phải khác rỗng và nằm trong dãy số OCR
            if not day_so_ai or day_so_ai not in cac_chu_so_ocr:
                du_lieu_da_loc[truong] = None
                cac_truong_bi_loai.append(truong)
        else:
            # Tách các từ trong giá trị AI sau khi bỏ dấu
            cac_tu_ai = _tach_tu(gia_tri)
            # Phải có ít nhất một từ và mọi từ đều có trong OCR
            if not cac_tu_ai or not all(tu in cac_tu_ocr for tu in cac_tu_ai):
                du_lieu_da_loc[truong] = None
                cac_truong_bi_loai.append(truong)
    # Nếu có trường bị loại thì trả cảnh báo nêu tên trường
    if cac_truong_bi_loai:
        return (
            du_lieu_da_loc,
            "Đã loại các trường không bám văn bản OCR: "
            + ", ".join(cac_truong_bi_loai)
            + ".",
        )
    # Không có trường nào bị loại
    return du_lieu_da_loc, None


# G6.05: kiểm tra một object có đúng schema 8 trường CCCD hay không
def _kiem_tra_schema_cccd(du_lieu):
    """Trả (True, None) nếu hợp lệ, ngược lại (False, lý do tiếng Việt)."""
    # Phải là object JSON (dict)
    if not isinstance(du_lieu, dict):
        return False, "JSON trả về không phải đối tượng (cần {...})."
    # Tập khóa thực tế AI trả về
    cac_khoa = set(du_lieu.keys())
    # Tìm các trường bắt buộc bị thiếu
    thieu = [truong for truong in TRUONG_CCCD if truong not in cac_khoa]
    # Thiếu trường thì báo tên trường bị thiếu
    if thieu:
        return False, "Thiếu trường: " + ", ".join(thieu) + "."
    # Tìm các khóa lạ ngoài 8 trường
    khoa_la = sorted(str(khoa) for khoa in cac_khoa if khoa not in TRUONG_CCCD)
    # Có khóa lạ thì từ chối
    if khoa_la:
        return False, "Có trường lạ: " + ", ".join(khoa_la) + "."
    # Duyệt từng trường để kiểm tra kiểu và ràng buộc
    for truong in TRUONG_CCCD:
        # Lấy giá trị của trường
        gia_tri = du_lieu[truong]
        # None luôn được phép (AI không chắc/không có)
        if gia_tri is None:
            continue
        # Ngoài None chỉ chấp nhận chuỗi
        if not isinstance(gia_tri, str):
            return False, f"Trường {truong} phải là chuỗi hoặc null."
        # Số CCCD phải đúng 12 chữ số ASCII
        if truong == "so_cccd":
            if not re.fullmatch(r"[0-9]{12}", gia_tri):
                return False, "Trường so_cccd phải gồm đúng 12 chữ số."
        # Ba trường ngày phải đúng dạng dd/mm/yyyy
        elif truong in ("ngay_sinh", "ngay_cap", "ngay_het_han"):
            if not re.fullmatch(MAU_NGAY, gia_tri):
                return False, f"Trường {truong} phải đúng định dạng dd/mm/yyyy."
        # Giới tính chỉ nhận đúng Nam hoặc Nữ (có dấu)
        elif truong == "gioi_tinh":
            if gia_tri not in ("Nam", "Nữ"):
                return False, "Trường gioi_tinh chỉ nhận Nam hoặc Nữ."
        # Các trường chữ còn lại không được rỗng
        else:
            if len(gia_tri) < 1:
                return False, f"Trường {truong} không được rỗng."
    # Mọi kiểm tra đều đạt
    return True, None


# G6.05: tạo danh sách đoạn văn bản có thể chứa JSON (bóc code fence/chữ thừa)
def _cac_ung_vien_json(chuoi):
    """Trả danh sách ứng viên theo thứ tự: các khối ```...``` rồi cả chuỗi."""
    # Danh sách kết quả theo thứ tự thử
    ket_qua = []
    # Bóc từng khối mã markdown ```json ... ``` hoặc ``` ... ```
    for khop in _MAU_CODE_FENCE.finditer(chuoi):
        # Lấy nội dung bên trong khối mã và bỏ khoảng trắng hai đầu
        noi_dung = khop.group(1).strip()
        # Chỉ thêm khối không rỗng
        if noi_dung:
            ket_qua.append(noi_dung)
    # Thêm toàn bộ chuỗi gốc (bỏ BOM/khoảng trắng hai đầu) làm ứng viên cuối
    ket_qua.append(chuoi.strip())
    # Nếu còn dấu ``` lẻ (ví dụ thiếu dấu đóng) thì thử bỏ các dòng fence
    if "```" in chuoi:
        # Bỏ các dòng bắt đầu bằng ``` và mọi dấu ``` còn lại
        bo_fence = re.sub(r"```[^\r\n]*", "", chuoi).replace("```", "").strip()
        # Chỉ thêm nếu còn nội dung
        if bo_fence:
            ket_qua.append(bo_fence)
    # Trả các ứng viên theo thứ tự ưu tiên
    return ket_qua


# G6.05: thử đọc một JSON object từ một đoạn văn bản, chịu được chữ thừa
def _thu_doc_mot_doi_tuong(van_ban):
    """Trả (dict|None, ly_do|None, co_phai_json_khac_object).

    Ưu tiên đọc toàn bộ chuỗi; nếu có chữ thừa trước/sau thì dò từng dấu {
    bằng JSONDecoder.raw_decode để lấy object JSON hợp lệ đầu tiên.
    """
    # Bỏ khoảng trắng hai đầu
    van_ban = van_ban.strip()
    # Chuỗi rỗng thì chưa có kết quả
    if not van_ban:
        return None, None, False
    # Thử đọc toàn bộ đoạn là một JSON hoàn chỉnh
    try:
        gia_tri = json.loads(van_ban)
    except json.JSONDecodeError:
        # Toàn bộ không phải JSON; sẽ dò object bên trong bên dưới
        gia_tri = None
    else:
        # JSON hợp lệ và là object thì nhận luôn
        if isinstance(gia_tri, dict):
            return gia_tri, None, False
        # JSON hợp lệ nhưng không phải object (mảng, số, chuỗi...) thì từ chối
        return None, "JSON trả về không phải đối tượng (cần {...}).", True
    # Tạo bộ giải mã để đọc từ vị trí bất kỳ (bỏ chữ thừa trước JSON)
    bo_giai_ma = json.JSONDecoder()
    # Duyệt từng dấu { có thể là điểm bắt đầu object
    for khop in re.finditer(r"\{", van_ban):
        # Thử giải mã object bắt đầu tại vị trí dấu {
        try:
            gia_tri, _vi_tri_ket_thuc = bo_giai_ma.raw_decode(van_ban, khop.start())
        except json.JSONDecodeError:
            # Vị trí này không phải JSON hợp lệ; thử dấu { tiếp theo
            continue
        # Chỉ nhận nếu kết quả là object JSON
        if isinstance(gia_tri, dict):
            return gia_tri, None, False
    # Không tìm thấy object JSON hợp lệ
    return None, None, False


# G6.05: đọc JSON AI trả về một cách an toàn
def doc_json_an_toan(chuoi):
    """Tách và kiểm tra JSON CCCD; trả (du_lieu, ly_do).

    - Hợp lệ: (dict đủ 8 trường đúng schema, None).
    - Lỗi: (None, "lý do tiếng Việt dễ hiểu").
    - Chịu được code fence ```...``` và chữ thừa trước/sau JSON.
    - Không đoán/sửa dữ liệu và không đưa nội dung gốc vào lý do lỗi.
    """
    # Chỉ nhận chuỗi
    if not isinstance(chuoi, str):
        return None, "Dữ liệu AI trả về không phải chuỗi."
    # Bỏ ký tự BOM (nếu có) và khoảng trắng hai đầu
    chuoi_sach = chuoi.replace("\ufeff", "").strip()
    # Chuỗi rỗng thì báo lỗi dễ hiểu
    if not chuoi_sach:
        return None, "AI trả về chuỗi rỗng."
    # Thử lần lượt từng ứng viên (khối mã trước, rồi cả chuỗi)
    for ung_vien in _cac_ung_vien_json(chuoi_sach):
        # Thử đọc một object JSON từ ứng viên
        du_lieu, ly_do_doc, la_json_khac_object = _thu_doc_mot_doi_tuong(ung_vien)
        # Chưa đọc được object
        if du_lieu is None:
            # Nếu chắc chắn là JSON hợp lệ nhưng không phải object thì báo ngay
            if la_json_khac_object and ly_do_doc:
                return None, ly_do_doc
            # Còn lại thử ứng viên kế tiếp
            continue
        # Kiểm tra đúng schema 8 trường CCCD
        hop_le, ly_do_schema = _kiem_tra_schema_cccd(du_lieu)
        # Sai schema thì trả lỗi, không tự sửa
        if not hop_le:
            return None, ly_do_schema
        # Hợp lệ: trả dữ liệu và không có lỗi
        return du_lieu, None
    # Hết ứng viên mà không đọc được JSON hợp lệ
    return None, "Không đọc được JSON hợp lệ từ phản hồi AI."


# G6.03/G6.04/G6.05: hàm chính gọi AI chuẩn hóa văn bản OCR
def chuan_hoa_bang_ai(van_ban_ocr):
    """Chuẩn hóa một văn bản OCR bằng AI; trả (du_lieu, ly_do).

    Quy ước kiểu trả về:
    - `du_lieu` khác None thì DÙNG ĐƯỢC. Khi đó `ly_do` là None nếu mọi trường
      đều bám văn bản OCR, hoặc là chuỗi cảnh báo nêu tên các trường đã bị
      đặt None vì không bám văn bản OCR (các trường còn lại vẫn dùng được).
    - `du_lieu` là None thì KHÔNG gọi được kết quả AI; `ly_do` là lý do tiếng
      Việt dễ hiểu. Pipeline tiếp tục dùng kết quả OCR, không sập.
    Không dùng dict {"loi": ...}; không in/ghi API key hay nội dung OCR.
    """
    # Bọc toàn bộ để mọi lỗi bất ngờ đều trả tuple lỗi thay vì làm sập
    try:
        # Văn bản OCR phải là chuỗi có nội dung
        if not isinstance(van_ban_ocr, str) or not van_ban_ocr.strip():
            return None, "Văn bản OCR không hợp lệ hoặc đang trống."
        # Đọc cấu hình từ .env/biến môi trường
        cau_hinh, ly_do_cau_hinh = doc_cau_hinh_ai()
        # Cấu hình sai thì trả lý do luôn, không gọi mạng
        if cau_hinh is None:
            return None, ly_do_cau_hinh
        # Giới hạn số lần gọi HTTP trong lần chạy này
        toi_da = cau_hinh["toi_da_moi_lan_chay"]
        # Số lần đã thử lại sau lần gọi đầu (0..3)
        so_lan_thu_lai = 0
        # Vòng lặp gọi HTTP cho tới khi thành công hoặc hết lượt thử lại
        while True:
            # Kiểm tra giới hạn và đánh dấu một lượt gửi HTTP (kể cả thử lại)
            if not _xin_luot_goi_ai(toi_da):
                # Ghi log INFO đúng một lần khi đạt giới hạn
                _bao_gioi_han_goi_ai()
                # Trả lý do giới hạn để pipeline tiếp tục dùng OCR
                return None, "Đã đạt giới hạn gọi AI trong lần chạy này."
            # Gửi một lần gọi chat completions
            noi_dung, ly_do_goi, co_the_thu_lai = _goi_chat_completions(
                cau_hinh, van_ban_ocr
            )
            # Thành công thì thoát vòng lặp để đọc JSON
            if noi_dung is not None:
                break
            # Lỗi không thể thử lại hoặc đã dùng hết 3 lần thử lại
            if not co_the_thu_lai or so_lan_thu_lai >= SO_LAN_THU_LAI_TOI_DA:
                # Nếu đã thử lại ít nhất 1 lần thì nói rõ trong thông báo
                if so_lan_thu_lai > 0:
                    ly_do_goi = f"Đã thử lại {so_lan_thu_lai} lần nhưng vẫn lỗi: {ly_do_goi}"
                # Trả lỗi; không kèm key hay nội dung OCR
                return None, ly_do_goi
            # Trước khi chờ thử lại, kiểm tra còn lượt gọi không
            if not _con_luot_goi_ai(toi_da):
                # Đã hết giới hạn thì không chờ vô ích, ghi log và dừng
                _bao_gioi_han_goi_ai()
                return None, "Đã đạt giới hạn gọi AI trong lần chạy này."
            # Chờ tăng dần 1s, 2s, 4s trước lần thử lại kế tiếp
            time.sleep(CHO_THU_LAI_GIAY[so_lan_thu_lai])
            # Tăng số lần thử lại đã dùng
            so_lan_thu_lai += 1
        # Đọc JSON AI trả về bằng hàm an toàn, không tự sửa
        du_lieu, ly_do_json = doc_json_an_toan(noi_dung)
        # AI trả không đúng JSON/schema thì coi như lỗi bước AI
        if du_lieu is None:
            return None, "AI trả về JSON không hợp lệ: " + str(ly_do_json)
        # Kiểm tra mọi giá trị AI trả về có bám văn bản OCR hay không
        du_lieu_da_loc, ly_do_bam = kiem_tra_bam_van_ban_ocr(du_lieu, van_ban_ocr)
        # Không tạo được bản sao dữ liệu thì coi như lỗi
        if du_lieu_da_loc is None:
            return None, ly_do_bam or "Dữ liệu AI không hợp lệ."
        # Thành công: có thể kèm cảnh báo các trường đã bị loại
        return du_lieu_da_loc, ly_do_bam
    # Mọi lỗi bất ngờ đều được bắt để không làm sập chương trình
    except Exception:
        return (
            None,
            "Đã xảy ra lỗi không mong muốn khi gọi AI; bỏ qua bước AI và dùng kết quả OCR.",
        )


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


# Dữ liệu giả cố định dùng cho tự kiểm tra offline và --thu-api
VAN_BAN_OCR_GIA = (
    "Số / No.: 001088245328\n"
    "Họ và tên / Full name: Nguyễn Văn A\n"
    "Ngày sinh / Date of birth: 05/03/1990   Giới tính / Sex: Nam\n"
    "Quê quán / Place of origin: Phường Mẫu, Hà Nội\n"
    "Nơi thường trú / Place of residence: Số 1 đường Giả, Hà Nội\n"
    "Ngày cấp / Date of issue: 01/02/2021\n"
)

# Kết quả JSON giả đúng schema và bám văn bản OCR giả ở trên
DU_LIEU_CCCD_GIA = {
    "so_cccd": "001088245328",
    "ho_ten": "Nguyễn Văn A",
    "ngay_sinh": "05/03/1990",
    "gioi_tinh": "Nam",
    "que_quan": "Phường Mẫu, Hà Nội",
    "noi_thuong_tru": "Số 1 đường Giả, Hà Nội",
    "ngay_cap": "01/02/2021",
    "ngay_het_han": None,
}


# Lớp giả lập phản hồi HTTP cho kiểm thử offline (không gọi mạng thật)
class _PhanHoiGia:
    """Đối tượng có read/enter/exit giống phản hồi urlopen."""

    # Lưu nội dung byte giả
    def __init__(self, than_byte):
        self.than_byte = than_byte

    # Trả chính đối tượng khi dùng trong with
    def __enter__(self):
        return self

    # Không nuốt lỗi khi thoát with
    def __exit__(self, loai_loi, gia_tri_loi, vet_loi):
        return False

    # Trả nội dung byte giả
    def read(self):
        return self.than_byte


# Tạo body phản hồi chat completions giả chứa nội dung AI cho trước
def _than_phan_hoi_thanh_cong(noi_dung_ai):
    """Đóng gói nội dung AI vào đúng cấu trúc choices[0].message.content."""
    # Tạo JSON rồi mã hóa UTF-8 giống phản hồi HTTP thật
    goi = {"choices": [{"message": {"content": noi_dung_ai}}]}
    # Trả byte UTF-8
    return json.dumps(goi, ensure_ascii=False).encode("utf-8")


# Tạo đối tượng HTTPError giả với mã trạng thái cho trước
def _tao_loi_http(ma_http):
    """Trả HTTPError giả để kiểm thử các nhánh lỗi HTTP."""
    # URL giả, mã lỗi, thông điệp, header rỗng, body rỗng
    return HTTPError("https://vi-du.invalid/chat/completions", ma_http, "loi gia", {}, None)


# G6.03–G6.05: bộ tự kiểm tra offline (không đọc .env thật, không gọi mạng)
def _tu_kiem_tra_offline():
    """Chạy các ca kiểm thử offline; trả danh sách (tên, đạt) để in kết quả."""
    # Import thư viện giả lập chỉ dùng trong tự kiểm tra
    from unittest.mock import patch

    # Module hiện tại (để vá load_dotenv/urlopen đúng chỗ)
    module_hien_tai = sys.modules[__name__]
    # Danh sách kết quả kiểm tra
    ket_qua = []
    # Biến môi trường giả an toàn tuyệt đối: key giả, chỉ báo lỗi
    khoa_gia = "khoa-gia-BI-MAT-12345"
    # Cấu hình giả cơ bản cho model giả
    moi_truong_goc = {"MODEL_NAME": "model-gia", "API_KEY": khoa_gia}
    # Đoạn OCR giả ngắn để kiểm tra rò rỉ nội dung
    doan_ocr_gia = "Nguyễn Văn A"
    # Văn bản OCR giả cố định dùng cho các ca (định nghĩa trước hàm có tham số mặc định)
    van_ban_ocr_gia_dung = VAN_BAN_OCR_GIA

    # Hàm gọi chuan_hoa_bang_ai với môi trường/urlopen/sleep giả
    def goi_ai_gia(moi_truong, urlopen_gia, van_ban=van_ban_ocr_gia_dung, sleep_gia=None):
        # Đặt lại bộ đếm trước mỗi ca độc lập
        dat_lai_bo_dem_ai()
        # Bảng biến môi trường truyền cho hàm (không đọc .env thật)
        with patch.dict(os.environ, moi_truong, clear=True):
            # Thay load_dotenv bằng hàm rỗng để chắc chắn không đọc .env
            with patch.object(module_hien_tai, "load_dotenv", lambda *a, **k: False):
                # Thay urlopen bằng hàm giả (không gọi mạng)
                with patch.object(module_hien_tai, "urlopen", urlopen_gia):
                    # Ghi lại các lần sleep nếu cần và không chờ thật
                    cac_lan_cho = []
                    # Hàm sleep giả mặc định ghi lại thời gian chờ
                    def sleep_ghi_lai(giay):
                        cac_lan_cho.append(giay)
                    # Dùng hàm ghi lại nếu người gọi không truyền hàm riêng
                    with patch.object(module_hien_tai.time, "sleep", sleep_gia or sleep_ghi_lai):
                        # Gọi hàm chính và trả kèm danh sách thời gian chờ
                        du_lieu, ly_do = chuan_hoa_bang_ai(van_ban)
                        # Trả kết quả, lý do và các lần chờ để kiểm tra
                        return du_lieu, ly_do, cac_lan_cho

    # Hàm tạo urlopen giả luôn thành công với nội dung AI cho trước
    def tao_urlopen_thanh_cong(noi_dung_ai):
        # Danh sách yêu cầu đã nhận (kèm timeout) để kiểm tra header/body
        cac_yeu_cau = []
        # Hàm giả thay urlopen
        def urlopen_gia(yeu_cau, timeout=None):
            # Ghi lại yêu cầu và timeout để kiểm tra sau
            cac_yeu_cau.append((yeu_cau, timeout))
            # Trả phản hồi giả chứa nội dung AI
            return _PhanHoiGia(_than_phan_hoi_thanh_cong(noi_dung_ai))
        # Trả hàm giả và danh sách yêu cầu
        return urlopen_gia, cac_yeu_cau

    # Hàm tạo urlopen giả chạy theo danh sách hành động (phản hồi/lỗi)
    def tao_urlopen_theo_danh_sach(danh_sach_hanh_dong):
        # Danh sách yêu cầu đã nhận
        cac_yeu_cau = []
        # Hàm giả lần lượt thực hiện hành động
        def urlopen_gia(yeu_cau, timeout=None):
            # Ghi lại yêu cầu và timeout
            cac_yeu_cau.append((yeu_cau, timeout))
            # Lấy hành động kế tiếp; hết thì lặp lại hành động cuối
            hanh_dong = danh_sach_hanh_dong[min(len(cac_yeu_cau) - 1, len(danh_sach_hanh_dong) - 1)]
            # Nếu hành động là Exception thì ném ra như lỗi thật
            if isinstance(hanh_dong, BaseException):
                raise hanh_dong
            # Còn lại là nội dung AI thành công
            return _PhanHoiGia(_than_phan_hoi_thanh_cong(hanh_dong))
        # Trả hàm giả và danh sách yêu cầu
        return urlopen_gia, cac_yeu_cau

    # Hàm ghi tên kiểm tra vào danh sách kết quả
    def kiem_tra(ten, dat_yeu_cau):
        # Thêm kết quả (tên, đúng/sai)
        ket_qua.append((ten, bool(dat_yeu_cau)))

    # ------------------------------------------------------------
    # A. doc_json_an_toan
    # ------------------------------------------------------------
    # Chuỗi JSON sạch của dữ liệu giả
    chuoi_json_sach = json.dumps(DU_LIEU_CCCD_GIA, ensure_ascii=False)
    # JSON sạch phải đọc được đúng dữ liệu
    du_lieu, ly_do = doc_json_an_toan(chuoi_json_sach)
    kiem_tra("doc_json_an_toan: JSON sạch", du_lieu == DU_LIEU_CCCD_GIA and ly_do is None)
    # JSON bọc code fence ```json ... ```
    chuoi_fence = "```json\n" + chuoi_json_sach + "\n```"
    du_lieu, ly_do = doc_json_an_toan(chuoi_fence)
    kiem_tra("doc_json_an_toan: bóc code fence", du_lieu == DU_LIEU_CCCD_GIA and ly_do is None)
    # JSON có chữ thừa trước/sau
    chuoi_thua = "Kết quả đây:\n" + chuoi_json_sach + "\nXong."
    du_lieu, ly_do = doc_json_an_toan(chuoi_thua)
    kiem_tra("doc_json_an_toan: chữ thừa trước/sau", du_lieu == DU_LIEU_CCCD_GIA and ly_do is None)
    # JSON hỏng
    du_lieu, ly_do = doc_json_an_toan('{"so_cccd": "001088245328", ')
    kiem_tra("doc_json_an_toan: JSON hỏng trả None + lý do", du_lieu is None and bool(ly_do))
    # JSON mảng không phải object
    du_lieu, ly_do = doc_json_an_toan("[1, 2, 3]")
    kiem_tra("doc_json_an_toan: JSON mảng bị từ chối", du_lieu is None and bool(ly_do))
    # Thiếu trường bắt buộc
    thieu_truong = dict(DU_LIEU_CCCD_GIA)
    del thieu_truong["ho_ten"]
    du_lieu, ly_do = doc_json_an_toan(json.dumps(thieu_truong, ensure_ascii=False))
    kiem_tra("doc_json_an_toan: thiếu trường bị từ chối", du_lieu is None and "ho_ten" in (ly_do or ""))
    # Thừa trường lạ
    thua_truong = dict(DU_LIEU_CCCD_GIA)
    thua_truong["quoc_tich"] = "Việt Nam"
    du_lieu, ly_do = doc_json_an_toan(json.dumps(thua_truong, ensure_ascii=False))
    kiem_tra("doc_json_an_toan: khóa lạ bị từ chối", du_lieu is None and "quoc_tich" in (ly_do or ""))
    # Sai kiểu / sai ràng buộc từng trường
    cac_ca_sai_schema = [
        ("sai kiểu số CCCD", {**DU_LIEU_CCCD_GIA, "so_cccd": 1088245328}),
        ("so CCCD thiếu số", {**DU_LIEU_CCCD_GIA, "so_cccd": "00108824532"}),
        ("ngày sai mẫu", {**DU_LIEU_CCCD_GIA, "ngay_sinh": "05-03-1990"}),
        ("giới tính lạ", {**DU_LIEU_CCCD_GIA, "gioi_tinh": "Nūr"}),
        ("họ tên rỗng", {**DU_LIEU_CCCD_GIA, "ho_ten": ""}),
    ]
    # Duyệt từng ca sai schema
    for ten_ca, du_lieu_sai in cac_ca_sai_schema:
        du_lieu, ly_do = doc_json_an_toan(json.dumps(du_lieu_sai, ensure_ascii=False))
        kiem_tra("doc_json_an_toan: " + ten_ca, du_lieu is None and bool(ly_do))
    # Đầu vào không phải chuỗi/rỗng
    du_lieu_1, ly_do_1 = doc_json_an_toan(None)
    du_lieu_2, ly_do_2 = doc_json_an_toan("   ")
    kiem_tra("doc_json_an_toan: đầu vào rỗng/None bị từ chối", du_lieu_1 is None and du_lieu_2 is None and bool(ly_do_1) and bool(ly_do_2))

    # ------------------------------------------------------------
    # B. kiem_tra_bam_van_ban_ocr
    # ------------------------------------------------------------
    # Dữ liệu chỉ có ho_ten đúng schema để kiểm tra riêng
    du_lieu_ten = {truong: None for truong in TRUONG_CCCD}
    # OCR viết hoa không dấu "CÔNG" (thực tế có dấu sai), AI sửa dấu thành "CỘNG" → nhận
    du_lieu_ten["ho_ten"] = "CỘNG"
    da_loc, canh_bao = kiem_tra_bam_van_ban_ocr(du_lieu_ten, "CÔNG")
    kiem_tra("bám OCR: chỉ sửa dấu (CÔNG → CỘNG) được nhận", da_loc["ho_ten"] == "CỘNG" and canh_bao is None)
    # OCR "Nguyễn Văn A", AI tự thêm "An" → trường ho_ten bị loại
    du_lieu_ten["ho_ten"] = "Nguyễn Văn An"
    da_loc, canh_bao = kiem_tra_bam_van_ban_ocr(du_lieu_ten, doan_ocr_gia)
    kiem_tra(
        "bám OCR: AI thêm từ mới bị loại",
        da_loc["ho_ten"] is None and "ho_ten" in (canh_bao or "") and "An" not in (canh_bao or ""),
    )
    # Dấu câu/xuống dòng khác nhau nhưng cùng bộ từ vẫn nhận
    du_lieu_dia_chi = {truong: None for truong in TRUONG_CCCD}
    du_lieu_dia_chi["que_quan"] = "Phường Mẫu, Hà Nội"
    du_lieu_dia_chi["noi_thuong_tru"] = "Số 1 đường Giả, Hà Nội"
    da_loc, canh_bao = kiem_tra_bam_van_ban_ocr(
        du_lieu_dia_chi,
        "Que quan: Phuong Mau\nHa Noi; Noi thuong tru: So 1 duong Gia Ha Noi",
    )
    kiem_tra("bám OCR: địa chỉ khác dấu câu/xuống dòng vẫn nhận", da_loc == du_lieu_dia_chi and canh_bao is None)
    # OCR "12031990" viết liền, AI trả "12/03/1990" → nhận
    du_lieu_ngay = {truong: None for truong in TRUONG_CCCD}
    du_lieu_ngay["ngay_sinh"] = "12/03/1990"
    da_loc, canh_bao = kiem_tra_bam_van_ban_ocr(du_lieu_ngay, "12031990")
    kiem_tra("bám OCR: OCR 12031990 nhận ngày 12/03/1990", da_loc["ngay_sinh"] == "12/03/1990" and canh_bao is None)
    # OCR "12031990", AI trả "12/03/1991" (sai năm) → loại ngày sinh
    du_lieu_ngay["ngay_sinh"] = "12/03/1991"
    da_loc, canh_bao = kiem_tra_bam_van_ban_ocr(du_lieu_ngay, "12031990")
    kiem_tra("bám OCR: ngày không có trong OCR bị loại", da_loc["ngay_sinh"] is None and "ngay_sinh" in (canh_bao or ""))
    # Giới tính Nữ không có trong OCR chỉ có "Nam" → loại
    du_lieu_gioi = {truong: None for truong in TRUONG_CCCD}
    du_lieu_gioi["gioi_tinh"] = "Nữ"
    da_loc, canh_bao = kiem_tra_bam_van_ban_ocr(du_lieu_gioi, "Giới tính: Nam")
    kiem_tra("bám OCR: giới tính không có trong OCR bị loại", da_loc["gioi_tinh"] is None and "gioi_tinh" in (canh_bao or ""))

    # ------------------------------------------------------------
    # C. đọc cấu hình doc_cau_hinh_ai
    # ------------------------------------------------------------
    # Mặc định: thiếu MODEL_NAME thì lỗi
    cau_hinh, ly_do = doc_cau_hinh_ai({})
    kiem_tra("cấu hình: thiếu MODEL_NAME báo lỗi", cau_hinh is None and "MODEL_NAME" in (ly_do or ""))
    # Mặc định khi chỉ có MODEL_NAME: provider gemini, URL, timeout 30, giới hạn 50
    cau_hinh, ly_do = doc_cau_hinh_ai({"MODEL_NAME": "model-gia"})
    kiem_tra(
        "cấu hình: mặc định gemini/30s/50/JSON tắt/key rỗng",
        cau_hinh is not None
        and ly_do is None
        and cau_hinh["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        and cau_hinh["timeout_giay"] == 30.0
        and cau_hinh["toi_da_moi_lan_chay"] == 50
        and cau_hinh["bat_json_mode"] is False
        and cau_hinh["api_key"] == "",
    )
    # Provider deepseek không đặt AI_BASE_URL dùng đúng endpoint chính thức
    cau_hinh, ly_do = doc_cau_hinh_ai({"MODEL_NAME": "model-gia", "AI_PROVIDER": "deepseek"})
    kiem_tra(
        "cấu hình: deepseek dùng đúng địa chỉ mặc định",
        cau_hinh is not None and cau_hinh["url"] == "https://api.deepseek.com/chat/completions",
    )
    # AI_BASE_URL riêng chưa có /chat/completions thì tự nối thêm
    cau_hinh, ly_do = doc_cau_hinh_ai({"MODEL_NAME": "model-gia", "AI_BASE_URL": "http://localhost:11434/v1/"})
    kiem_tra(
        "cấu hình: AI_BASE_URL localhost được nối /chat/completions",
        cau_hinh is not None and cau_hinh["url"] == "http://localhost:11434/v1/chat/completions",
    )
    # AI_BASE_URL đã có /chat/completions thì giữ nguyên
    cau_hinh, ly_do = doc_cau_hinh_ai(
        {"MODEL_NAME": "model-gia", "AI_BASE_URL": "https://may-cuc-bo.invalid/v1/chat/completions"}
    )
    kiem_tra(
        "cấu hình: AI_BASE_URL có sẵn /chat/completions được giữ nguyên",
        cau_hinh is not None and cau_hinh["url"] == "https://may-cuc-bo.invalid/v1/chat/completions",
    )
    # API_KEY rỗng + http tới máy khác (không phải localhost) vẫn được phép
    cau_hinh, ly_do = doc_cau_hinh_ai({"MODEL_NAME": "model-gia", "AI_BASE_URL": "http://192.168.1.10:8000/v1"})
    kiem_tra("cấu hình: http thường không key được phép", cau_hinh is not None and ly_do is None)
    # API_KEY có giá trị + http tới máy không phải localhost/127.0.0.1 → từ chối
    cau_hinh, ly_do = doc_cau_hinh_ai(
        {"MODEL_NAME": "model-gia", "AI_BASE_URL": "http://192.168.1.10:8000/v1", "API_KEY": khoa_gia}
    )
    kiem_tra(
        "cấu hình: từ chối gửi key qua http tới máy khác",
        cau_hinh is None and "http://" in (ly_do or "") and khoa_gia not in (ly_do or ""),
    )
    # API_KEY có giá trị + http tới 127.0.0.1 vẫn được phép
    cau_hinh, ly_do = doc_cau_hinh_ai(
        {"MODEL_NAME": "model-gia", "AI_BASE_URL": "http://127.0.0.1:8080/v1", "API_KEY": khoa_gia}
    )
    kiem_tra("cấu hình: http 127.0.0.1 có key được phép", cau_hinh is not None and ly_do is None)
    # Provider lạ khi không có AI_BASE_URL → lỗi
    cau_hinh, ly_do = doc_cau_hinh_ai({"MODEL_NAME": "model-gia", "AI_PROVIDER": "khong-ho-tro"})
    kiem_tra("cấu hình: provider lạ báo lỗi", cau_hinh is None and "AI_PROVIDER" in (ly_do or ""))
    # Provider lạ nhưng có AI_BASE_URL riêng vẫn dùng được
    cau_hinh, ly_do = doc_cau_hinh_ai(
        {"MODEL_NAME": "model-gia", "AI_PROVIDER": "khong-ho-tro", "AI_BASE_URL": "http://localhost:1234/v1"}
    )
    kiem_tra("cấu hình: có AI_BASE_URL thì không phụ thuộc provider", cau_hinh is not None and ly_do is None)
    # AI_TIMEOUT_GIAY không hợp lệ
    for timeout_sai in ("abc", "0", "-5", "nan", "inf"):
        cau_hinh, ly_do = doc_cau_hinh_ai({"MODEL_NAME": "model-gia", "AI_TIMEOUT_GIAY": timeout_sai})
        kiem_tra(
            "cấu hình: AI_TIMEOUT_GIAY sai (" + timeout_sai + ")",
            cau_hinh is None and ly_do == "AI_TIMEOUT_GIAY phải là số dương (giây).",
        )
    # AI_TOI_DA_MOI_LAN_CHAY không hợp lệ
    for toi_da_sai in ("-1", "abc", "1.5"):
        cau_hinh, ly_do = doc_cau_hinh_ai({"MODEL_NAME": "model-gia", "AI_TOI_DA_MOI_LAN_CHAY": toi_da_sai})
        kiem_tra(
            "cấu hình: AI_TOI_DA_MOI_LAN_CHAY sai (" + toi_da_sai + ")",
            cau_hinh is None and ly_do == "AI_TOI_DA_MOI_LAN_CHAY phải là số nguyên không âm.",
        )
    # AI_JSON_MODE giá trị lạ
    cau_hinh, ly_do = doc_cau_hinh_ai({"MODEL_NAME": "model-gia", "AI_JSON_MODE": "2"})
    kiem_tra("cấu hình: AI_JSON_MODE sai báo lỗi", cau_hinh is None and "AI_JSON_MODE" in (ly_do or ""))
    # G0.07: bắt buộc API_KEY thì thiếu key với dịch vụ cloud báo lỗi dễ hiểu
    cau_hinh, ly_do = doc_cau_hinh_ai(
        {"MODEL_NAME": "model-gia", "AI_PROVIDER": "gemini"},
        bat_buoc_api_key=True,
    )
    kiem_tra(
        "cấu hình G0.07: bắt buộc key, thiếu key cloud báo lỗi dễ hiểu",
        cau_hinh is None and "Thiếu API_KEY" in (ly_do or "") and ".env" in (ly_do or ""),
    )
    # G0.07: bắt buộc API_KEY, model cục bộ vẫn được để trống key
    cau_hinh, ly_do = doc_cau_hinh_ai(
        {"MODEL_NAME": "model-gia", "AI_BASE_URL": "http://localhost:11434/v1"},
        bat_buoc_api_key=True,
    )
    kiem_tra(
        "cấu hình G0.07: model cục bộ được phép thiếu key dù bắt buộc key",
        cau_hinh is not None and ly_do is None and cau_hinh["api_key"] == "",
    )
    # G0.07: bắt buộc API_KEY, có key cloud thì hợp lệ
    cau_hinh, ly_do = doc_cau_hinh_ai(
        {"MODEL_NAME": "model-gia", "API_KEY": khoa_gia},
        bat_buoc_api_key=True,
    )
    kiem_tra(
        "cấu hình G0.07: cloud có key hợp lệ khi bắt buộc key",
        cau_hinh is not None and ly_do is None and cau_hinh["api_key"] == khoa_gia,
    )

    # ------------------------------------------------------------
    # D. gọi AI: body, header, JSON mode, timeout, kết quả
    # ------------------------------------------------------------
    # Trường hợp mặc định: không JSON mode, không key
    urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(chuoi_json_sach)
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia"}, urlopen_gia)
    # Đọc lại body đã gửi
    than_da_gui = json.loads(cac_yeu_cau[0][0].data.decode("utf-8")) if cac_yeu_cau else {}
    kiem_tra(
        "gọi AI: thành công trả (dict, None)",
        du_lieu == DU_LIEU_CCCD_GIA and ly_do is None and len(cac_yeu_cau) == 1,
    )
    kiem_tra(
        "gọi AI: body mặc định chỉ model/messages/temperature 0.1",
        set(than_da_gui.keys()) == {"model", "messages", "temperature"}
        and than_da_gui.get("temperature") == 0.1
        and than_da_gui.get("model") == "model-gia"
        and than_da_gui.get("messages", [{}])[0].get("content") == PROMPT_HE_THONG_CCCD
        and than_da_gui.get("messages", [{}, {}])[1].get("content") == VAN_BAN_OCR_GIA,
    )
    kiem_tra(
        "gọi AI: mặc định không gửi response_format/thinking/stream",
        "response_format" not in than_da_gui
        and "thinking" not in than_da_gui
        and "stream" not in than_da_gui,
    )
    kiem_tra(
        "gọi AI: API_KEY rỗng thì không gửi header Authorization",
        bool(cac_yeu_cau) and cac_yeu_cau[0][0].get_header("Authorization") is None,
    )
    kiem_tra("gọi AI: timeout mặc định 30 giây truyền cho urlopen", bool(cac_yeu_cau) and cac_yeu_cau[0][1] == 30.0)
    # Bật AI_JSON_MODE=1, có API_KEY, timeout tùy chỉnh 12.5 giây
    urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(chuoi_json_sach)
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia(
        {"MODEL_NAME": "model-gia", "API_KEY": khoa_gia, "AI_JSON_MODE": "1", "AI_TIMEOUT_GIAY": "12.5"},
        urlopen_gia,
    )
    than_da_gui = json.loads(cac_yeu_cau[0][0].data.decode("utf-8")) if cac_yeu_cau else {}
    kiem_tra(
        "gọi AI: AI_JSON_MODE=1 gửi đúng response_format json_object",
        du_lieu == DU_LIEU_CCCD_GIA
        and ly_do is None
        and than_da_gui.get("response_format") == {"type": "json_object"},
    )
    kiem_tra(
        "gọi AI: có key thì gửi Authorization Bearer (không lộ khi thành công)",
        bool(cac_yeu_cau)
        and cac_yeu_cau[0][0].get_header("Authorization") == "Bearer " + khoa_gia
        and khoa_gia not in str(ly_do),
    )
    kiem_tra(
        "gọi AI: AI_TIMEOUT_GIAY tùy chỉnh được truyền đúng",
        bool(cac_yeu_cau) and cac_yeu_cau[0][1] == 12.5,
    )
    # AI trả JSON hợp lệ nhưng một trường không bám OCR → trả dữ liệu đã lọc + cảnh báo
    du_lieu_them_chu = dict(DU_LIEU_CCCD_GIA)
    du_lieu_them_chu["ho_ten"] = "Nguyễn Văn An"
    urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(json.dumps(du_lieu_them_chu, ensure_ascii=False))
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia"}, urlopen_gia)
    kiem_tra(
        "gọi AI: du_lieu khác None + ly_do cảnh báo trường bị loại",
        du_lieu is not None
        and du_lieu.get("ho_ten") is None
        and du_lieu.get("so_cccd") == DU_LIEU_CCCD_GIA["so_cccd"]
        and "ho_ten" in (ly_do or "")
        and "An" not in (ly_do or ""),
    )
    # Phản hồi HTTP không đúng JSON chat completions
    def urlopen_than_hong(yeu_cau, timeout=None):
        # Trả body không phải JSON
        return _PhanHoiGia(b"khong phai json")
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia"}, urlopen_than_hong)
    kiem_tra("gọi AI: phản hồi hỏng trả (None, lý do)", du_lieu is None and bool(ly_do))
    # AI trả nội dung không phải JSON đúng schema → lỗi, không sửa/đoán
    urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong("Xin lỗi, tôi không biết.")
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia"}, urlopen_gia)
    kiem_tra(
        "gọi AI: nội dung AI không phải JSON trả (None, lý do)",
        du_lieu is None and bool(ly_do) and len(cac_yeu_cau) == 1,
    )
    # AI trả JSON sai schema → lỗi, không thử lại
    du_lieu_sai_schema = dict(DU_LIEU_CCCD_GIA)
    du_lieu_sai_schema["so_cccd"] = "123"
    urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(json.dumps(du_lieu_sai_schema, ensure_ascii=False))
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia"}, urlopen_gia)
    kiem_tra(
        "gọi AI: JSON sai schema trả (None, lý do)",
        du_lieu is None and "so_cccd" in (ly_do or "") and len(cac_yeu_cau) == 1,
    )

    # ------------------------------------------------------------
    # E. thử lại và thông báo lỗi
    # ------------------------------------------------------------
    # 429 một lần rồi thành công: gọi 2 lần, chờ 1 giây
    urlopen_gia, cac_yeu_cau = tao_urlopen_theo_danh_sach([_tao_loi_http(429), chuoi_json_sach])
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia", "API_KEY": khoa_gia}, urlopen_gia)
    kiem_tra(
        "thử lại: 429 rồi thành công (2 lần gọi, chờ 1s)",
        du_lieu == DU_LIEU_CCCD_GIA and ly_do is None and len(cac_yeu_cau) == 2 and cac_lan_cho == [1],
    )
    # 3 lỗi 5xx rồi thành công ở lần thứ 4: chờ 1s, 2s, 4s
    urlopen_gia, cac_yeu_cau = tao_urlopen_theo_danh_sach(
        [_tao_loi_http(500), _tao_loi_http(502), _tao_loi_http(503), chuoi_json_sach]
    )
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia"}, urlopen_gia)
    kiem_tra(
        "thử lại: 3 lỗi 5xx rồi thành công (chờ 1,2,4s)",
        du_lieu == DU_LIEU_CCCD_GIA and ly_do is None and len(cac_yeu_cau) == 4 and cac_lan_cho == [1, 2, 4],
    )
    # 429 kéo dài: tổng 4 lần gọi, báo hết hạn mức dễ hiểu, không lộ key
    urlopen_gia, cac_yeu_cau = tao_urlopen_theo_danh_sach([_tao_loi_http(429)])
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia", "API_KEY": khoa_gia}, urlopen_gia)
    kiem_tra(
        "thử lại: 429 kéo dài báo hết hạn mức sau 4 lần",
        du_lieu is None
        and "hết hạn mức" in (ly_do or "")
        and len(cac_yeu_cau) == 4
        and cac_lan_cho == [1, 2, 4]
        and khoa_gia not in (ly_do or ""),
    )
    # Các lỗi HTTP không thử lại và có thông báo tiếng Việt phù hợp
    cac_ca_khong_thu_lai = [
        (401, "API_KEY không hợp lệ"),
        (403, "API_KEY không hợp lệ"),
        (402, "số dư"),
        (404, "Không tìm thấy"),
        (400, "không hợp lệ"),
    ]
    for ma_http, tu_khoa in cac_ca_khong_thu_lai:
        urlopen_gia, cac_yeu_cau = tao_urlopen_theo_danh_sach([_tao_loi_http(ma_http)])
        du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia", "API_KEY": khoa_gia}, urlopen_gia)
        kiem_tra(
            "lỗi HTTP " + str(ma_http) + ": không thử lại, thông báo dễ hiểu",
            du_lieu is None
            and tu_khoa in (ly_do or "")
            and len(cac_yeu_cau) == 1
            and cac_lan_cho == []
            and khoa_gia not in (ly_do or ""),
        )
    # Mất mạng kéo dài: thử lại 4 lần rồi báo mất mạng
    urlopen_gia, cac_yeu_cau = tao_urlopen_theo_danh_sach([URLError("mất mạng giả")])
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia(
        {"MODEL_NAME": "model-gia", "AI_TIMEOUT_GIAY": "7"},
        urlopen_gia,
        van_ban="Nguyễn Văn A",
    )
    kiem_tra(
        "lỗi mạng: thử lại 4 lần rồi báo mất mạng",
        du_lieu is None
        and "mất mạng" in (ly_do or "").lower()
        and len(cac_yeu_cau) == 4
        and cac_lan_cho == [1, 2, 4]
        and "Nguyễn" not in (ly_do or ""),
    )
    # Timeout một lần rồi thành công: chờ 1s, gọi 2 lần
    urlopen_gia, cac_yeu_cau = tao_urlopen_theo_danh_sach([TimeoutError("hết giờ"), chuoi_json_sach])
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia(
        {"MODEL_NAME": "model-gia", "AI_TIMEOUT_GIAY": "7.5"}, urlopen_gia
    )
    kiem_tra(
        "timeout: thử lại rồi thành công, timeout tùy chỉnh 7.5s",
        du_lieu == DU_LIEU_CCCD_GIA and len(cac_yeu_cau) == 2 and cac_lan_cho == [1]
        and cac_yeu_cau[0][1] == 7.5,
    )
    # Timeout kéo dài: thông báo quá thời gian chờ rõ ràng
    urlopen_gia, cac_yeu_cau = tao_urlopen_theo_danh_sach([TimeoutError("hết giờ")])
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia(
        {"MODEL_NAME": "model-gia", "AI_TIMEOUT_GIAY": "7"}, urlopen_gia
    )
    kiem_tra(
        "timeout: báo quá thời gian chờ sau 4 lần",
        du_lieu is None and "thời gian chờ" in (ly_do or "") and len(cac_yeu_cau) == 4,
    )
    # Lỗi bất ngờ có kèm key/OCR trong thông điệp: không được lọt ra lý do
    def urlopen_no_bat_ngo(yeu_cau, timeout=None):
        raise RuntimeError("loi co " + khoa_gia + " va " + doan_ocr_gia)
    du_lieu, ly_do, cac_lan_cho = goi_ai_gia({"MODEL_NAME": "model-gia", "API_KEY": khoa_gia}, urlopen_no_bat_ngo)
    kiem_tra(
        "lỗi bất ngờ: không làm sập, không lộ key/OCR",
        du_lieu is None
        and bool(ly_do)
        and khoa_gia not in (ly_do or "")
        and doan_ocr_gia not in (ly_do or ""),
    )

    # ------------------------------------------------------------
    # F. giới hạn gọi AI trong một lần chạy
    # ------------------------------------------------------------
    # Giới hạn 0: không gửi HTTP nào, ghi log INFO đúng một lần
    with patch.object(module_hien_tai.logger, "info") as log_info_gia:
        urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(chuoi_json_sach)
        du_lieu, ly_do, cac_lan_cho = goi_ai_gia(
            {"MODEL_NAME": "model-gia", "AI_TOI_DA_MOI_LAN_CHAY": "0"}, urlopen_gia
        )
    kiem_tra(
        "giới hạn 0: không gọi HTTP, báo giới hạn, log INFO một lần",
        du_lieu is None
        and "giới hạn" in (ly_do or "")
        and len(cac_yeu_cau) == 0
        and log_info_gia.call_count == 1
        and log_info_gia.call_args[0][0] == "đã đạt giới hạn gọi AI",
    )
    # Giới hạn 1 + lỗi 500: lần thử lại bị chặn, chỉ 1 request, không chờ
    with patch.object(module_hien_tai.logger, "info") as log_info_gia:
        urlopen_gia, cac_yeu_cau = tao_urlopen_theo_danh_sach([_tao_loi_http(500)])
        du_lieu, ly_do, cac_lan_cho = goi_ai_gia(
            {"MODEL_NAME": "model-gia", "AI_TOI_DA_MOI_LAN_CHAY": "1"}, urlopen_gia
        )
    kiem_tra(
        "giới hạn tính cả thử lại: 500 lần đầu, thử lại bị chặn",
        du_lieu is None
        and "giới hạn" in (ly_do or "")
        and len(cac_yeu_cau) == 1
        and cac_lan_cho == []
        and log_info_gia.call_count == 1,
    )
    # Giới hạn 2: gọi thành công 2 lần, lần 3 bị chặn; log chỉ 1 lần
    with patch.object(module_hien_tai.logger, "info") as log_info_gia:
        urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(chuoi_json_sach)
        # Gọi trong cùng một lượt (không đặt lại bộ đếm giữa 3 lần)
        with patch.dict(os.environ, {"MODEL_NAME": "model-gia", "AI_TOI_DA_MOI_LAN_CHAY": "2"}, clear=True):
            with patch.object(module_hien_tai, "load_dotenv", lambda *a, **k: False):
                with patch.object(module_hien_tai, "urlopen", urlopen_gia):
                    with patch.object(module_hien_tai.time, "sleep", lambda giay: None):
                        # Đặt lại bộ đếm đầu lượt
                        dat_lai_bo_dem_ai()
                        # Hai lần đầu thành công (mỗi lần 1 request)
                        kq_1 = chuan_hoa_bang_ai(VAN_BAN_OCR_GIA)
                        kq_2 = chuan_hoa_bang_ai(VAN_BAN_OCR_GIA)
                        # Lần 3 vượt giới hạn, không thêm request
                        kq_3 = chuan_hoa_bang_ai(VAN_BAN_OCR_GIA)
                        # Lần 4 vẫn bị chặn, log không lặp lại
                        kq_4 = chuan_hoa_bang_ai(VAN_BAN_OCR_GIA)
    kiem_tra(
        "giới hạn 2: 2 request được gửi, lần 3-4 trả giới hạn, log 1 lần",
        kq_1[0] == DU_LIEU_CCCD_GIA
        and kq_2[0] == DU_LIEU_CCCD_GIA
        and kq_3[0] is None
        and "giới hạn" in (kq_3[1] or "")
        and kq_4[0] is None
        and len(cac_yeu_cau) == 2
        and log_info_gia.call_count == 1
        and lay_so_lan_goi_ai() == 2,
    )
    # dat_lai_bo_dem_ai đưa bộ đếm đọc được về 0
    with patch.object(module_hien_tai.logger, "info") as log_info_gia:
        urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(chuoi_json_sach)
        with patch.dict(os.environ, {"MODEL_NAME": "model-gia", "AI_TOI_DA_MOI_LAN_CHAY": "1"}, clear=True):
            with patch.object(module_hien_tai, "load_dotenv", lambda *a, **k: False):
                with patch.object(module_hien_tai, "urlopen", urlopen_gia):
                    with patch.object(module_hien_tai.time, "sleep", lambda giay: None):
                        # Lần đầu dùng hết 1 lượt
                        dat_lai_bo_dem_ai()
                        kq_1 = chuan_hoa_bang_ai(VAN_BAN_OCR_GIA)
                        # Lần hai bị chặn
                        kq_2 = chuan_hoa_bang_ai(VAN_BAN_OCR_GIA)
                        # Đặt lại bộ đếm như khi người dùng bấm "Bắt đầu trích xuất" lần mới
                        dat_lai_bo_dem_ai()
                        kq_3 = chuan_hoa_bang_ai(VAN_BAN_OCR_GIA)
    kiem_tra(
        "giới hạn: dat_lai_bo_dem_ai cho phép gọi lại",
        kq_1[0] == DU_LIEU_CCCD_GIA
        and kq_2[0] is None
        and "giới hạn" in (kq_2[1] or "")
        and kq_3[0] == DU_LIEU_CCCD_GIA
        and len(cac_yeu_cau) == 2
        and log_info_gia.call_count == 1
        and lay_so_lan_goi_ai() == 1,
    )
    # Đặt lại bộ đếm lần nữa để chắc chắn hàm đọc trả về 0
    dat_lai_bo_dem_ai()
    # Ghi kết quả kiểm tra bộ đếm sau khi đặt lại
    kiem_tra("bộ đếm: dat_lai_bo_dem_ai đưa số lần gọi về 0", lay_so_lan_goi_ai() == 0)
    # Mặc định không đặt AI_TOI_DA_MOI_LAN_CHAY: chỉ 50 lần gọi được gửi, lần 51 bị chặn
    with patch.object(module_hien_tai.logger, "info") as log_info_gia:
        urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(chuoi_json_sach)
        with patch.dict(os.environ, {"MODEL_NAME": "model-gia"}, clear=True):
            with patch.object(module_hien_tai, "load_dotenv", lambda *a, **k: False):
                with patch.object(module_hien_tai, "urlopen", urlopen_gia):
                    with patch.object(module_hien_tai.time, "sleep", lambda giay: None):
                        # Đặt lại bộ đếm đầu lượt
                        dat_lai_bo_dem_ai()
                        # Gọi 51 lần liên tiếp trong cùng một lượt
                        cac_ket_qua_mac_dinh = [chuan_hoa_bang_ai(VAN_BAN_OCR_GIA) for _ in range(51)]
    kiem_tra(
        "giới hạn mặc định: 50 lần thành công, lần 51 bị chặn, log 1 lần",
        all(kq[0] == DU_LIEU_CCCD_GIA for kq in cac_ket_qua_mac_dinh[:50])
        and cac_ket_qua_mac_dinh[50][0] is None
        and "giới hạn" in (cac_ket_qua_mac_dinh[50][1] or "")
        and len(cac_yeu_cau) == 50
        and log_info_gia.call_count == 1
        and log_info_gia.call_args[0][0] == "đã đạt giới hạn gọi AI",
    )
    # Văn bản OCR rỗng/None: báo lỗi ngay, không gọi HTTP
    urlopen_gia, cac_yeu_cau = tao_urlopen_thanh_cong(chuoi_json_sach)
    du_lieu_rong, ly_do_rong, _ = goi_ai_gia({"MODEL_NAME": "model-gia"}, urlopen_gia, van_ban="  ")
    kiem_tra(
        "đầu vào rỗng: trả (None, lý do), không gọi HTTP",
        du_lieu_rong is None and bool(ly_do_rong) and len(cac_yeu_cau) == 0,
    )
    # Luôn đặt lại bộ đếm sau khi xong tự kiểm tra
    dat_lai_bo_dem_ai()
    # Trả danh sách kết quả
    return ket_qua


# G6.03: chạy thử API thật bằng văn bản giả cố định (chỉ khi có cờ --thu-api)
def _chay_thu_api():
    """Gọi chuan_hoa_bang_ai với văn bản giả; chỉ in kết quả/lý do, không in key."""
    # Gọi hàm chính với dữ liệu giả; hàm tự đọc .env
    du_lieu, ly_do = chuan_hoa_bang_ai(VAN_BAN_OCR_GIA)
    # Nếu không có dữ liệu thì in lý do tiếng Việt và thoát mã lỗi
    if du_lieu is None:
        print("Gọi thử AI thất bại:", ly_do)
        raise SystemExit(1)
    # In kết quả dữ liệu giả đã chuẩn hóa
    print("Gọi thử AI thành công (dữ liệu giả):")
    print(json.dumps(du_lieu, ensure_ascii=False, indent=2))
    # Nếu có cảnh báo trường bị loại thì in rõ
    if ly_do:
        print("Cảnh báo:", ly_do)


# Chạy thử khi gọi file trực tiếp bằng dòng lệnh
if __name__ == "__main__":
    # Nếu có cờ --thu-api thì gọi API thật với dữ liệu giả rồi dừng
    if "--thu-api" in sys.argv:
        _chay_thu_api()
    else:
        # In tiêu đề cho phần JSON schema
        print("=== G6.01 — JSON_SCHEMA_CCCD ===")
        # In schema dạng JSON tiếng Việt dễ đọc
        print(json.dumps(JSON_SCHEMA_CCCD, ensure_ascii=False, indent=2))
        # In tiêu đề cho phần prompt hệ thống
        print("\n=== G6.02 — PROMPT_HE_THONG_CCCD ===")
        # In toàn bộ prompt hệ thống để kiểm tra nội dung
        print(PROMPT_HE_THONG_CCCD)
        # In tiêu đề cho phần tự kiểm tra schema/prompt
        print("\n=== TỰ KIỂM TRA G6.01–G6.02 ===")
        # Duyệt từng phép kiểm tra và in kết quả
        for ten_kiem_tra, dat_yeu_cau in kiem_tra_thiet_ke():
            # In OK hoặc LỖI tương ứng
            print(f"[{'OK' if dat_yeu_cau else 'LỖI'}] {ten_kiem_tra}")
        # Chạy bộ tự kiểm tra offline G6.03–G6.05
        print("\n=== TỰ KIỂM TRA OFFLINE G6.03–G6.05 ===")
        # Danh sách kết quả offline
        ket_qua_offline = _tu_kiem_tra_offline()
        # In từng dòng kết quả
        for ten_kiem_tra, dat_yeu_cau in ket_qua_offline:
            # In OK hoặc LỖI tương ứng
            print(f"[{'OK' if dat_yeu_cau else 'LỖI'}] {ten_kiem_tra}")
        # Tổng hợp mọi phép kiểm tra
        tat_ca_dat = all(dat for _, dat in kiem_tra_thiet_ke()) and all(
            dat for _, dat in ket_qua_offline
        )
        # Nếu có phép kiểm tra không đạt thì thoát mã 1
        if not tat_ca_dat:
            raise SystemExit(1)
        # Thông báo hoàn tất khi mọi phép kiểm tra đều đạt
        print("Tất cả kiểm tra G6.01–G6.05: OK")
